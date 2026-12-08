import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.database import Base, SessionLocal
from app.gate import match_plate, normalize_plate, plate_distance, valid_plate
from app.main import app
from app.models import Camera, Factory, GateEvent, Incident, Vehicle
from app.seed import seed
from app.services import delete_camera_data
from app.timeutils import FACTORY_TZ

EXAMPLES = json.loads((Path(__file__).parent / "plate_examples.json").read_text(encoding="utf-8"))
WORKER = {"X-Internal-Token": "test-internal"}


@pytest.mark.parametrize("example", EXAMPLES["normalize"], ids=lambda example: example["note"])
def test_plates_are_normalised(example):
    assert normalize_plate(example["read"]) == example["plate"]
    assert valid_plate(example["plate"]) is example["valid"]


@pytest.mark.parametrize("example", EXAMPLES["distance"], ids=lambda example: f"{example['a']}-{example['b']}")
def test_plate_distance(example):
    assert plate_distance(example["a"], example["b"]) == example["distance"]


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr("app.gate.put_bytes", lambda key, data, content_type: key)
    monkeypatch.setattr("app.services.put_bytes", lambda key, data, content_type: key)
    with TestClient(app) as client:
        db = SessionLocal()
        db.query(GateEvent).delete()
        db.query(Incident).filter(Incident.event_type == "VEHICLE_NOT_REGISTERED").delete()
        db.commit()
        db.close()
        yield client


def auth(api, username):
    token = api.post("/api/auth/login", json={"username": username, "password": f"{username}123"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def gate_camera(api, code="CAM-GATE-01"):
    return next(item for item in api.get("/api/internal/cameras", headers=WORKER).json() if item["code"] == code)


def visit(api, visit_id, plate, camera=None, **extra):
    camera = camera or gate_camera(api)
    body = {
        "camera_id": camera["id"],
        "zone_id": camera["rules"][0]["zone_id"],
        "rule_id": camera["rules"][0]["id"],
        "visit_id": visit_id,
        "plate_read": plate or "",
        "plate": plate,
        "confidence": 0.93,
        "vehicle_type": "truck",
        "seen_at": datetime.now(timezone.utc).isoformat(),
        "snapshot_base64": "/9j/",
        "plate_base64": "/9j/",
        **extra,
    }
    response = api.post("/api/internal/gate-events", headers=WORKER, json=body)
    assert response.status_code == 200, response.text
    return response.json()


def gate_incidents(api):
    return api.get("/api/incidents?event_type=VEHICLE_NOT_REGISTERED", headers=auth(api, "viewer")).json()["items"]


def test_the_list_decides_and_only_a_vehicle_not_allowed_is_an_incident(api):
    registered = visit(api, "v1", "51C12345")
    assert registered["outcome"] == "created"
    assert (registered["event"]["result"], registered["event"]["reason"], registered["event"]["company"]) == ("MATCHED", None, "Song Be Sugarcane Transport")
    assert registered["event"]["has_snapshot"] and registered["event"]["has_plate"]
    assert gate_incidents(api) == []
    # One character off a registered plate is never let through by itself.
    near = visit(api, "v2", "51C12346")["event"]
    assert (near["result"], near["reason"], near["vehicle_id"], near["incident_id"]) == ("REVIEW", "NEAR_MATCH", None, None)
    unclear = visit(api, "v3", None, plate_read="61C24")["event"]
    assert (unclear["result"], unclear["reason"], unclear["plate_read"], unclear["incident_id"]) == ("REVIEW", "UNREADABLE", "61C24", None)
    assert gate_incidents(api) == []
    stranger = visit(api, "v4", "60C67890")["event"]
    assert (stranger["result"], stranger["reason"]) == ("NOT_ALLOWED", "NOT_REGISTERED")
    old = visit(api, "v5", "29H55566")["event"]
    assert (old["result"], old["reason"], old["company"]) == ("NOT_ALLOWED", "EXPIRED", "Red River Logistics")
    incidents = {item["track_id"]: item for item in gate_incidents(api)}
    assert set(incidents) == {"plate-60C67890", "plate-29H55566"}
    incident = incidents["plate-60C67890"]
    assert incident["id"] == stranger["incident_id"]
    assert (incident["severity"], incident["status"]) == ("HIGH", "NEW") and incident["ended_at"]


def test_a_vehicle_is_valid_through_its_last_day_and_not_once_blocked():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()
    factory = Factory(name="F", code="f")
    db.add(factory)
    db.flush()
    today = datetime.now(FACTORY_TZ).date()
    vehicle = Vehicle(factory_id=factory.id, plate="51C12345", valid_until=today)
    db.add(vehicle)
    db.commit()
    assert match_plate(db, factory.id, "51C12345")[0] == "MATCHED"
    vehicle.valid_until = today - timedelta(days=1)
    db.commit()
    assert match_plate(db, factory.id, "51C12345")[:2] == ("NOT_ALLOWED", "EXPIRED")
    vehicle.valid_until, vehicle.blocked = None, True
    db.commit()
    assert match_plate(db, factory.id, "51C12345")[:2] == ("NOT_ALLOWED", "BLOCKED")
    # Another factory's list does not count.
    assert match_plate(db, "other", "51C12345")[:2] == ("NOT_ALLOWED", "NOT_REGISTERED")
    db.close()


def test_a_visit_sent_twice_is_one_event_and_a_plate_read_late_updates_it(api):
    first = visit(api, "v1", None)["event"]
    assert visit(api, "v1", None)["outcome"] == "duplicate"
    updated = visit(api, "v1", "60C67890")
    assert (updated["outcome"], updated["event"]["id"], updated["event"]["result"]) == ("updated", first["id"], "NOT_ALLOWED")
    assert updated["event"]["incident_id"]
    # Settled once: a later call for the same visit changes nothing.
    again = visit(api, "v1", "51C12345")
    assert (again["outcome"], again["event"]["plate"]) == ("duplicate", "60C67890")
    assert api.get("/api/gate-events", headers=auth(api, "viewer")).json()["total"] == 1
    assert len(gate_incidents(api)) == 1


def test_a_looping_video_gives_one_event_a_cooldown_until_the_list_changes(api):
    admin = auth(api, "admin")
    first = visit(api, "loop1", "60C67890")["event"]
    second = visit(api, "loop2", "60C67890")
    assert (second["outcome"], second["event"]["id"]) == ("cooldown", first["id"])
    assert len(gate_incidents(api)) == 1
    added = api.post("/api/vehicles", headers=admin, json={"plate": "60C-678.90", "company": "New haulier"}).json()
    now_listed = visit(api, "loop3", "60C67890")
    assert (now_listed["outcome"], now_listed["event"]["result"]) == ("created", "MATCHED")
    # Blocked a moment after it was let in, it must not ride on the earlier match.
    assert api.patch(f"/api/vehicles/{added['id']}", headers=admin, json={"blocked": True}).status_code == 200
    blocked = visit(api, "loop4", "60C67890")["event"]
    assert (blocked["result"], blocked["reason"]) == ("NOT_ALLOWED", "BLOCKED")
    db = SessionLocal()
    db.query(GateEvent).update({GateEvent.created_at: datetime.now(timezone.utc) - timedelta(seconds=121)})
    db.commit()
    db.close()
    assert visit(api, "loop5", "60C67890")["outcome"] == "created"
    # Deleting the vehicle keeps its visits.
    total = api.get("/api/gate-events", headers=admin).json()["total"]
    assert api.delete(f"/api/vehicles/{added['id']}", headers=admin).status_code == 200
    page = api.get("/api/gate-events", headers=admin).json()
    assert page["total"] == total and all(item["vehicle_id"] is None for item in page["items"])


def test_the_guard_corrects_a_plate_once_and_a_viewer_cannot(api):
    safety, viewer = auth(api, "safety"), auth(api, "viewer")
    unclear = visit(api, "v1", None, plate_read="61C24")["event"]
    url = f"/api/gate-events/{unclear['id']}/decide"
    assert api.get("/api/gate-events?pending=true", headers=viewer).json()["total"] == 1
    assert api.post(url, headers=viewer, json={"decision": "APPROVED"}).status_code == 403
    assert api.post(url, headers=safety, json={"decision": "MAYBE"}).status_code == 422
    assert api.post(url, headers=safety, json={"decision": "APPROVED", "plate": "61C-24"}).status_code == 400
    done = api.post(url, headers=safety, json={"decision": "APPROVED", "plate": "61C-246.80", "comment": "Mud on the plate"})
    assert done.status_code == 200, done.text
    body = done.json()
    assert (body["plate"], body["result"], body["company"], body["decision"], body["decided_by"]) == ("61C24680", "MATCHED", "Binh Duong Haulage", "APPROVED", "Safety Manager")
    assert api.post(url, headers=safety, json={"decision": "REJECTED"}).status_code == 409
    assert api.get("/api/gate-events?pending=true", headers=viewer).json()["total"] == 0
    # The worker reads the plate a moment later: the guard's decision stands.
    late = visit(api, "v1", "60C67890")
    assert (late["outcome"], late["event"]["plate"]) == ("duplicate", "61C24680")
    matched = visit(api, "v2", "51C12345")["event"]
    assert api.post(f"/api/gate-events/{matched['id']}/decide", headers=safety, json={"decision": "REJECTED"}).status_code == 409


def test_the_decision_reviews_the_incident_if_nobody_has(api):
    safety = auth(api, "safety")
    let_in = visit(api, "v1", "60C67890")["event"]
    turned_away = visit(api, "v2", "29H55566")["event"]
    reviewed = visit(api, "v3", "77C77777")["event"]
    assert api.post(f"/api/incidents/{reviewed['incident_id']}/false-positive", headers=safety, json={}).status_code == 200
    for item, decision in ((let_in, "APPROVED"), (turned_away, "REJECTED"), (reviewed, "REJECTED")):
        assert api.post(f"/api/gate-events/{item['id']}/decide", headers=safety, json={"decision": decision}).status_code == 200
    status = {item["id"]: item["status"] for item in gate_incidents(api)}
    assert status == {let_in["incident_id"]: "RESOLVED", turned_away["incident_id"]: "CONFIRMED", reviewed["incident_id"]: "FALSE_POSITIVE"}


def test_vehicles_are_read_by_all_and_written_by_the_admin(api):
    admin, safety, viewer = auth(api, "admin"), auth(api, "safety"), auth(api, "viewer")
    assert {item["plate"] for item in api.get("/api/vehicles", headers=viewer).json()} == {"51C12345", "61C24680", "29H55566"}
    new = {"plate": "70c-111.22", "company": "Tay Ninh Farm", "valid_until": "2030-01-31"}
    assert api.post("/api/vehicles", headers=safety, json=new).status_code == 403
    created = api.post("/api/vehicles", headers=admin, json=new)
    assert created.status_code == 200, created.text
    assert (created.json()["plate"], created.json()["valid_until"]) == ("70C11122", "2030-01-31")
    assert api.post("/api/vehicles", headers=admin, json={"plate": "70C 11122"}).status_code == 409
    assert api.post("/api/vehicles", headers=admin, json={"plate": "TM-12-34"}).status_code == 400
    url = f"/api/vehicles/{created.json()['id']}"
    assert api.patch(url, headers=viewer, json={"blocked": True}).status_code == 403
    assert api.patch(url, headers=admin, json={"plate": "51C-123.45"}).status_code == 409
    changed = api.patch(url, headers=admin, json={"valid_until": None, "note": "Season contract"}).json()
    assert (changed["plate"], changed["valid_until"], changed["note"], changed["company"]) == ("70C11122", None, "Season contract", "Tay Ninh Farm")
    assert api.delete(url, headers=safety).status_code == 403
    assert api.delete(url, headers=admin).status_code == 200


def test_gate_events_are_filtered_paged_and_need_the_worker_token(api, monkeypatch):
    viewer = auth(api, "viewer")
    camera = gate_camera(api)
    for index, plate in enumerate(("51C12345", "60C67890", None)):
        visit(api, f"v{index}", plate)
    assert api.get("/api/gate-events?result=MATCHED", headers=viewer).json()["total"] == 1
    assert api.get("/api/gate-events?result=WRONG", headers=viewer).status_code == 422
    assert api.get("/api/gate-events?pending=false", headers=viewer).json()["total"] == 2
    page = api.get("/api/gate-events?limit=1&offset=1", headers=viewer).json()
    assert (page["total"], len(page["items"])) == (3, 1)
    today = datetime.now(FACTORY_TZ).date()
    assert api.get(f"/api/gate-events?on_date={today}&camera_id={camera['id']}", headers=viewer).json()["total"] == 3
    assert api.get(f"/api/gate-events?on_date={today - timedelta(days=2)}", headers=viewer).json()["total"] == 0
    monkeypatch.setattr("app.routers.gate.get_bytes", lambda key: key.encode())
    event_id = page["items"][0]["id"]
    assert api.get(f"/api/gate-events/{event_id}/image?kind=plate", headers=viewer).content == f"gate/{event_id}/plate.jpg".encode()
    assert api.get(f"/api/gate-events/{event_id}/image", headers=viewer).content == f"gate/{event_id}/snapshot.jpg".encode()
    assert api.post("/api/internal/gate-events", headers={"X-Internal-Token": "nope"}, json={}).status_code in {401, 422}
    workshop = gate_camera(api, "CAM-WORKSHOP-01")
    body = {"camera_id": workshop["id"], "zone_id": workshop["rules"][0]["zone_id"], "rule_id": workshop["rules"][0]["id"], "visit_id": "x", "seen_at": "2026-12-08T00:00:00Z"}
    assert api.post("/api/internal/gate-events", headers=WORKER, json=body).status_code == 404


def test_a_gate_camera_and_zone_with_visits_can_be_deleted():
    """Foreign keys are on, as in Postgres: SQLite does not check them by default."""
    engine = create_engine("sqlite+pysqlite:///:memory:")
    event.listen(engine, "connect", lambda connection, _: connection.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()
    seed(db)
    camera = db.query(Camera).filter(Camera.code == "CAM-GATE-01").one()
    incident = Incident(factory_id=camera.factory_id, camera_id=camera.id, zone_id=camera.zones[0].id, rule_id=camera.rules[0].id, event_type="VEHICLE_NOT_REGISTERED", severity="HIGH", started_at=datetime.now(timezone.utc))
    db.add(incident)
    db.flush()
    db.add(GateEvent(factory_id=camera.factory_id, camera_id=camera.id, zone_id=camera.zones[0].id, vehicle_id=db.query(Vehicle).first().id, incident_id=incident.id, visit_id="v", result="NOT_ALLOWED", seen_at=datetime.now(timezone.utc)))
    db.commit()
    delete_camera_data(db, camera)
    db.commit()
    assert db.query(GateEvent).count() == 0
    assert db.query(Vehicle).count() == 3
    db.close()


def test_deleting_the_zone_or_rule_keeps_the_visits(api):
    admin = auth(api, "admin")
    camera = api.post("/api/cameras", headers=admin, json={"code": "CAM-GATE-09", "name": "Back gate", "area": "Back", "stream_type": "FILE"}).json()
    zone = api.post("/api/zones", headers=admin, json={"camera_id": camera["id"], "name": "Lane", "zone_type": "GATE_LANE", "polygon": [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9]]}).json()
    rule = {"zone_id": zone["id"], "name": "Back gate", "event_type": "VEHICLE_NOT_REGISTERED", "condition_type": "PLATE_NOT_ALLOWED", "min_duration_ms": 3000, "cooldown_ms": 0, "severity": "HIGH"}
    assert api.post("/api/rules", headers=admin, json=rule).status_code == 200
    back = gate_camera(api, "CAM-GATE-09")
    # A cooldown of 0 turns the limit off: every visit is an event.
    assert [visit(api, f"b{index}", "77C77777", camera=back)["outcome"] for index in range(2)] == ["created", "created"]
    assert api.delete(f"/api/zones/{zone['id']}", headers=admin).status_code == 200
    page = api.get(f"/api/gate-events?camera_id={camera['id']}", headers=admin).json()
    assert page["total"] == 2 and all(item["zone_id"] is None for item in page["items"])
    assert api.delete(f"/api/cameras/{camera['id']}", headers=admin).status_code == 200
    assert api.get(f"/api/gate-events?camera_id={camera['id']}", headers=admin).json()["total"] == 0
