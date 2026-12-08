from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require
from app.gate import EVENT_JOINS, checked_plate, decide, event_out, load_event
from app.models import Factory, GateEvent, User, Vehicle
from app.schemas import GateDecisionIn, GateEventOut, GateEventPage, VehicleIn, VehicleOut, VehicleUpdate
from app.storage import get_bytes
from app.timeutils import day_bounds

router = APIRouter(prefix="/api", tags=["gate"])


@router.get("/vehicles", response_model=list[VehicleOut])
def list_vehicles(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.query(Vehicle).order_by(Vehicle.plate).all()


def _save(db: Session, vehicle: Vehicle) -> Vehicle:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="This plate is already registered")
    db.refresh(vehicle)
    return vehicle


@router.post("/vehicles", response_model=VehicleOut)
def create_vehicle(body: VehicleIn, db: Session = Depends(get_db), _: User = Depends(require("ADMIN"))):
    factory = db.query(Factory).first()
    if factory is None:
        raise HTTPException(status_code=400, detail="Create a factory before adding a vehicle")
    vehicle = Vehicle(**{**body.model_dump(), "factory_id": factory.id, "plate": checked_plate(body.plate)})
    db.add(vehicle)
    return _save(db, vehicle)


@router.patch("/vehicles/{vehicle_id}", response_model=VehicleOut)
def update_vehicle(vehicle_id: str, body: VehicleUpdate, db: Session = Depends(get_db), _: User = Depends(require("ADMIN"))):
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        # Only the last valid day can be taken away. A null for any other field leaves it as it is.
        if value is None and field != "valid_until":
            continue
        setattr(vehicle, field, checked_plate(value) if field == "plate" else value)
    return _save(db, vehicle)


@router.delete("/vehicles/{vehicle_id}")
def delete_vehicle(vehicle_id: str, db: Session = Depends(get_db), _: User = Depends(require("ADMIN"))):
    """Past visits stay, with the plate as it was read."""
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    db.query(GateEvent).filter(GateEvent.vehicle_id == vehicle.id).update({GateEvent.vehicle_id: None}, synchronize_session=False)
    db.delete(vehicle)
    db.commit()
    return {"deleted": True}


@router.get("/gate-events", response_model=GateEventPage)
def list_gate_events(
    on_date: str | None = None,
    camera_id: str | None = None,
    result: Literal["MATCHED", "NOT_ALLOWED", "REVIEW"] | None = None,
    pending: bool | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """pending is a plate the camera could not settle and the guard has not decided yet."""
    query = db.query(GateEvent)
    if on_date:
        start, end = day_bounds(on_date)
        query = query.filter(GateEvent.seen_at >= start, GateEvent.seen_at < end)
    if camera_id:
        query = query.filter(GateEvent.camera_id == camera_id)
    if result:
        query = query.filter(GateEvent.result == result)
    if pending is not None:
        waiting = (GateEvent.result == "REVIEW") & GateEvent.decision.is_(None)
        query = query.filter(waiting if pending else ~waiting)
    rows = query.options(*EVENT_JOINS).order_by(GateEvent.seen_at.desc()).offset(offset).limit(limit).all()
    return GateEventPage(items=[event_out(row) for row in rows], total=query.count())


@router.get("/gate-events/{event_id}/image")
def gate_image(event_id: str, kind: Literal["snapshot", "plate"] = "snapshot", db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    event = load_event(db, event_id)
    key = event.plate_key if kind == "plate" else event.snapshot_key
    data = get_bytes(key) if key else None
    if data is None:
        raise HTTPException(status_code=404, detail="No image for this vehicle")
    return Response(content=data, media_type="image/jpeg")


@router.post("/gate-events/{event_id}/decide", response_model=GateEventOut)
def decide_gate_event(event_id: str, body: GateDecisionIn, db: Session = Depends(get_db), user: User = Depends(require("ADMIN", "SAFETY_MANAGER"))):
    decide(db, load_event(db, event_id), user, body.decision, body.plate, body.comment)
    return event_out(load_event(db, event_id))
