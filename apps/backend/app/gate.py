"""Vehicles at the gate: a plate read by the worker against the list of registered vehicles.

The worker only reads. It sends one gate event per visit, and what the visit means is decided here, so a vehicle
added, blocked or expired counts from the next visit on. A plate one character off a registered one is never let
through by itself: it waits for the guard, as a plate nobody could read does.
"""

import base64
import logging
import re
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models import Camera, GateEvent, Incident, Rule, Vehicle, Zone
from app.schemas import GateEventOut, IncidentCreate
from app.services import close_incident, create_worker_incident, review_incident
from app.storage import put_bytes
from app.timeutils import FACTORY_TZ, ensure_utc
from app.validators import REVIEW_TRANSITIONS

log = logging.getLogger("api.gate")

GATE_CONDITION = "PLATE_NOT_ALLOWED"

# From here to plate_distance this is the same as in apps/ai-worker/app/gate.py. tests/plate_examples.json is the same
# file on both sides and holds both to it.
TO_DIGIT = {"O": "0", "D": "0", "Q": "0", "I": "1", "Z": "2", "S": "5", "G": "6", "B": "8"}
# No Vietnamese series letter looks like a 1.
TO_LETTER = {"0": "D", "2": "Z", "5": "S", "6": "G", "8": "B"}
PLATE_FORMATS = (re.compile(r"[0-9]{2}[A-Z]{1,2}[0-9]{4,5}"), re.compile(r"[0-9]{2}[A-Z][0-9]{5,6}"))


def normalize_plate(text: str) -> str:
    """Upper case without dots, dashes and spaces, and look-alikes put right by their place in the plate.

    A plate starts with two digits and a letter and ends with four digits. One that starts with two letters is a
    military or foreign plate and is left as it is, or BB-82-345 would turn into 88B2345 of somebody else.
    """
    plate = re.sub(r"[\s.\-]", "", text or "").upper().replace("Đ", "D")
    if len(plate) < 7 or plate[:2].isalpha():
        return plate
    head = "".join(TO_DIGIT.get(char, char) for char in plate[:2])
    tail = "".join(TO_DIGIT.get(char, char) for char in plate[-4:])
    return head + TO_LETTER.get(plate[2], plate[2]) + plate[3:-4] + tail


def valid_plate(plate: str) -> bool:
    return any(pattern.fullmatch(plate) for pattern in PLATE_FORMATS)


def plate_distance(a: str, b: str) -> int:
    """Characters to change, add or drop to turn one plate into the other."""
    row = list(range(len(b) + 1))
    for i, char in enumerate(a, start=1):
        previous, row[0] = row[0], i
        for j, other in enumerate(b, start=1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (char != other))
    return row[-1]


def checked_plate(text: str) -> str:
    """A plate typed by a person, normalised, or a 400."""
    plate = normalize_plate(text)
    if not valid_plate(plate):
        raise HTTPException(status_code=400, detail="Not a Vietnamese plate number. Write it like 51C-123.45")
    return plate


def expired(vehicle: Vehicle, today: date | None = None) -> bool:
    """The last valid day still counts, in factory time."""
    return vehicle.valid_until is not None and vehicle.valid_until < (today or datetime.now(FACTORY_TZ).date())


def match_plate(db: Session, factory_id: str, plate: str | None, typed: bool = False) -> tuple[str, str | None, Vehicle | None]:
    """(result, reason, vehicle). typed is a plate a person entered: it is not second-guessed for being one off."""
    if not plate:
        return "REVIEW", "UNREADABLE", None
    vehicles = db.query(Vehicle).filter(Vehicle.factory_id == factory_id)
    vehicle = vehicles.filter(Vehicle.plate == plate).first()
    if vehicle is not None:
        if vehicle.blocked:
            return "NOT_ALLOWED", "BLOCKED", vehicle
        if expired(vehicle):
            return "NOT_ALLOWED", "EXPIRED", vehicle
        return "MATCHED", None, vehicle
    if not typed and any(plate_distance(plate, other.plate) == 1 for other in vehicles.all()):
        return "REVIEW", "NEAR_MATCH", None
    return "NOT_ALLOWED", "NOT_REGISTERED", None


def record_visit(db: Session, body) -> tuple[GateEvent, str]:
    """One event per visit. Returns it with created, updated, duplicate or cooldown.

    The worker sends a visit again when the first try timed out, and when a plate it could not read at first became
    clear. On a video that loops the same vehicle comes by again and again: within the rule's cooldown it is the
    event already there, unless the list now says something else about it.
    """
    camera, zone, rule = db.get(Camera, body.camera_id), db.get(Zone, body.zone_id), db.get(Rule, body.rule_id)
    if camera is None or zone is None or rule is None or rule.condition_type != GATE_CONDITION or zone.camera_id != camera.id:
        raise HTTPException(status_code=404, detail="Gate rule not found")
    plate = normalize_plate(body.plate or "")
    plate = plate if valid_plate(plate) else None
    result, reason, vehicle = match_plate(db, camera.factory_id, plate)
    read = {
        "plate_read": (body.plate_read or "")[:32],
        "plate": plate,
        "confidence": body.confidence,
        "vehicle_type": body.vehicle_type or None,
        "result": result,
        "reason": reason,
        "vehicle_id": vehicle.id if vehicle else None,
        "seen_at": ensure_utc(body.seen_at),
    }
    event = db.query(GateEvent).filter(GateEvent.camera_id == camera.id, GateEvent.visit_id == body.visit_id).first()
    if event is not None:
        if plate is None or event.plate is not None or event.decision is not None:
            outcome = "duplicate"
        else:
            # Only while the guard has not decided: a decision made in this moment wins over the late read.
            open_event = db.query(GateEvent).filter(GateEvent.id == event.id, GateEvent.decision.is_(None))
            outcome = "updated" if open_event.update(read, synchronize_session=False) else "duplicate"
            db.commit()
            db.refresh(event)
    else:
        event = _seen_lately(db, camera.id, plate, result, reason, rule.cooldown_ms)
        outcome = "cooldown"
        if event is None:
            event = GateEvent(factory_id=camera.factory_id, camera_id=camera.id, zone_id=zone.id, visit_id=body.visit_id, ai_mode=body.ai_mode, **read)
            db.add(event)
            try:
                db.commit()
            except IntegrityError:
                # The worker gave up waiting and sent the visit again while the first call was still at it.
                db.rollback()
                event = db.query(GateEvent).filter(GateEvent.camera_id == camera.id, GateEvent.visit_id == body.visit_id).one()
                return event, "duplicate"
            outcome = "created"
    if outcome in {"created", "updated"}:
        _store_images(db, event, body)
    if event.result == "NOT_ALLOWED" and event.incident_id is None and event.decision is None:
        _raise_incident(db, event, rule, body)
    return event, outcome


def _seen_lately(db: Session, camera_id: str, plate: str | None, result: str, reason: str | None, cooldown_ms: int) -> GateEvent | None:
    if not plate or not cooldown_ms:
        return None
    since = datetime.now(timezone.utc) - timedelta(milliseconds=cooldown_ms)
    last = db.query(GateEvent).filter(GateEvent.camera_id == camera_id, GateEvent.plate == plate).order_by(GateEvent.created_at.desc()).first()
    if last is None or ensure_utc(last.created_at) < since or (last.result, last.reason) != (result, reason):
        return None
    return last


def _raise_incident(db: Session, event: GateEvent, rule: Rule, body) -> None:
    """Opened and closed at once, as a finished hand wash is: the alert is about the visit, not how long it lasts."""
    incident, _ = create_worker_incident(
        db,
        IncidentCreate(
            factory_id=event.factory_id,
            camera_id=event.camera_id,
            zone_id=event.zone_id,
            rule_id=rule.id,
            event_type=rule.event_type,
            severity=rule.severity,
            track_id=f"plate-{event.plate}",
            confidence=event.confidence or 0,
            started_at=event.seen_at,
            model_name=body.model_name,
            model_version=body.model_version,
            ai_mode=body.ai_mode,
            snapshot_base64=body.snapshot_base64,
            crop_base64=body.plate_base64,
        ),
    )
    if incident.ended_at is None:
        close_incident(db, incident.id, event.seen_at)
    event.incident_id = incident.id
    db.commit()


def _store_images(db: Session, event: GateEvent, body) -> None:
    for field, encoded, name in (("snapshot_key", body.snapshot_base64, "snapshot"), ("plate_key", body.plate_base64, "plate")):
        if not encoded:
            continue
        key = f"gate/{event.id}/{name}.jpg"
        try:
            put_bytes(key, base64.b64decode(encoded), "image/jpeg")
        except Exception:
            log.warning("gate image upload failed")
            continue
        setattr(event, field, key)
    db.commit()


def decide(db: Session, event: GateEvent, user, decision: str, plate: str | None, comment: str) -> GateEvent:
    """The guard lets a vehicle in or turns it away, with the plate put right if they typed one."""
    if event.result == "MATCHED" and event.decision is None:
        raise HTTPException(status_code=409, detail="This vehicle matched the list. There is nothing to decide")
    values = {"decision": decision, "decided_by": user.id, "decided_at": datetime.now(timezone.utc), "comment": comment or ""}
    if plate and plate.strip():
        corrected = checked_plate(plate)
        result, reason, vehicle = match_plate(db, event.factory_id, corrected, typed=True)
        values.update(plate=corrected, result=result, reason=reason, vehicle_id=vehicle.id if vehicle else None)
    # One statement, so of two guards deciding at once the second gets the 409.
    if not db.query(GateEvent).filter(GateEvent.id == event.id, GateEvent.decision.is_(None)).update(values, synchronize_session=False):
        db.rollback()
        raise HTTPException(status_code=409, detail="This vehicle has already been decided")
    db.commit()
    db.refresh(event)
    incident = db.get(Incident, event.incident_id) if event.incident_id else None
    status = "RESOLVED" if decision == "APPROVED" else "CONFIRMED"
    if incident is not None and status in REVIEW_TRANSITIONS.get(incident.status, set()):
        review_incident(db, incident, user, status, comment or f"Gate: {decision.lower()}")
    return event


def load_event(db: Session, event_id: str) -> GateEvent:
    event = db.query(GateEvent).options(*EVENT_JOINS).filter(GateEvent.id == event_id).first()
    if event is None:
        raise HTTPException(status_code=404, detail="Gate event not found")
    return event


EVENT_JOINS = (joinedload(GateEvent.camera), joinedload(GateEvent.vehicle), joinedload(GateEvent.decider))


def event_out(event: GateEvent) -> GateEventOut:
    return GateEventOut(
        id=event.id,
        camera_id=event.camera_id,
        camera_name=event.camera.name if event.camera else None,
        zone_id=event.zone_id,
        vehicle_id=event.vehicle_id,
        company=event.vehicle.company if event.vehicle else None,
        incident_id=event.incident_id,
        visit_id=event.visit_id,
        plate_read=event.plate_read,
        plate=event.plate,
        confidence=event.confidence,
        vehicle_type=event.vehicle_type,
        result=event.result,
        reason=event.reason,
        decision=event.decision,
        decided_by=event.decider.full_name if event.decider else None,
        decided_at=event.decided_at,
        comment=event.comment,
        has_snapshot=bool(event.snapshot_key),
        has_plate=bool(event.plate_key),
        seen_at=event.seen_at,
        ai_mode=event.ai_mode,
    )
