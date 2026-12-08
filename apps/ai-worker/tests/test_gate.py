import json
import threading
from pathlib import Path

import numpy as np
import pytest

import app.runtime as runtime
from app.config import Settings
from app.detectors import _model_canvas
from app.drawing import annotate
from app.gate import (
    READS_NEEDED,
    VISIT_GAP_S,
    DemoGateReader,
    GateTracker,
    NoGateReader,
    OnnxGateReader,
    PlateRead,
    build_gate_reader,
    decode_plates,
    normalize_plate,
    plate_distance,
    show_plate,
    valid_plate,
)
from app.runtime import CameraLoop
from app.scenes import GATE_GONE, GATE_PLATES, GATE_TRUCK_S, scripted_objects, scripted_truck

EXAMPLES = json.loads((Path(__file__).parent / "plate_examples.json").read_text(encoding="utf-8"))
LANE = {"id": "lane", "name": "Stop line", "zone_type": "GATE_LANE", "polygon": [[0.22, 0.30], [0.78, 0.30], [0.86, 0.96], [0.14, 0.96]]}
RULE = {
    "id": "rule-gate",
    "zone_id": "lane",
    "name": "Registered vehicles only",
    "event_type": "VEHICLE_NOT_REGISTERED",
    "condition_type": "PLATE_NOT_ALLOWED",
    "min_duration_ms": 3000,
    "cooldown_ms": 120000,
    "grace_ms": 1000,
    "severity": "HIGH",
    "enabled": True,
}
CAMERA = {
    "id": "cam-gate",
    "factory_id": "f-1",
    "code": "CAM-GATE-01",
    "name": "Gate",
    "stream_type": "FILE",
    "stream_url": "",
    "enabled": True,
    "ai_fps": 10,
    "assigned_worker": None,
    "simulate_pending": False,
    "zones": [LANE],
    "rules": [RULE],
}
BOX = [600.0, 500.0, 720.0, 560.0]
MIN = {"lane": 3.0}


@pytest.mark.parametrize("example", EXAMPLES["normalize"], ids=lambda example: example["note"])
def test_plates_are_normalised(example):
    assert normalize_plate(example["read"]) == example["plate"]
    assert valid_plate(example["plate"]) is example["valid"]


@pytest.mark.parametrize("example", EXAMPLES["distance"], ids=lambda example: f"{example['a']}-{example['b']}")
def test_plate_distance(example):
    assert plate_distance(example["a"], example["b"]) == example["distance"]


def test_plates_are_shown_as_painted():
    assert [show_plate(plate) for plate in ("51C12345", "51C1234", "51LD12345", "59X123456", "TM1234")] == ["51C-123.45", "51C-1234", "51LD-123.45", "59X1-234.56", "TM1234"]


class Drive:
    """Feeds a tracker reads every 0.2 s and answers for the backend. sent is (plate, visit id) per call."""

    def __init__(self, fail: int = 0):
        self.tracker, self.now, self.sent, self.fail, self.tries = GateTracker(), 1000.0, [], fail, 0

    def hold(self, seconds: float, text: str | None = None, confidence: float = 0.95, vehicle: bool = False):
        for _ in range(round(seconds / 0.2)):
            if vehicle:
                self.tracker.see_vehicle("lane", [400.0, 200.0, 800.0, 650.0], "truck", self.now)
            if text is not None:
                self.tracker.see_plate("lane", PlateRead(text, confidence, BOX), self.now)
            self.tracker.end_gone(self.now)
            for visit in self.tracker.to_send(self.now, MIN):
                visit.tried_at = self.now
                self.tries += 1
                if self.fail:
                    self.fail -= 1
                    continue
                visit.sent = visit.plate
                self.sent.append((visit.plate, visit.id))
            self.now += 0.2
        return self


def test_a_plate_settles_on_three_agreeing_reads_and_is_sent_once():
    drive = Drive().hold(0.2 * (READS_NEEDED - 1), "51C12345")
    assert drive.sent == []
    drive.hold(5, "51C12345").hold(VISIT_GAP_S + 0.5)
    assert [plate for plate, _ in drive.sent] == ["51C12345"]
    assert drive.tracker.visits == {} and drive.tracker.unsent == []


def test_reads_put_right_by_place_count_together_and_weak_or_wild_ones_do_not_settle():
    drive = Drive()
    for text in ("6OC67890", "60C6789O", "60C67890"):
        drive.hold(0.2, text)
    assert [plate for plate, _ in drive.sent] == ["60C67890"]
    assert Drive().hold(2, "51C12345", confidence=0.8).sent == []
    wild = Drive()
    for index in range(10):
        wild.hold(0.2, f"51C1234{index}")
    assert wild.sent == []


def test_an_unclear_plate_is_sent_after_the_minimum_and_once_more_when_it_settles():
    drive = Drive().hold(2.8, "61C24", 0.6, vehicle=True)
    assert drive.sent == []
    drive.hold(1, "61C24", 0.6, vehicle=True)
    assert [plate for plate, _ in drive.sent] == [""]
    drive.hold(1, "61C24680", vehicle=True)
    assert [plate for plate, _ in drive.sent] == ["", "61C24680"]
    assert len({visit_id for _, visit_id in drive.sent}) == 1


def test_a_vehicle_passing_without_a_plate_is_reported_only_if_it_stays():
    assert Drive().hold(2, vehicle=True).hold(3).sent == []
    assert [plate for plate, _ in Drive().hold(4, vehicle=True).sent] == [""]


def test_two_vehicles_without_a_gap_are_two_visits():
    drive = Drive().hold(3, "51C12345", vehicle=True).hold(3, "60C67890", vehicle=True)
    assert [plate for plate, _ in drive.sent] == ["51C12345", "60C67890"]
    assert len({visit_id for _, visit_id in drive.sent}) == 2
    # The same plate misread for a while is not another vehicle.
    assert [plate for plate, _ in Drive().hold(3, "51C12345").hold(2, "51C12346").sent] == ["51C12345"]


def test_a_short_loss_keeps_the_visit_and_a_restart_ends_it():
    drive = Drive().hold(2, "51C12345").hold(1.2).hold(2, "51C12345")
    assert len(drive.sent) == 1
    drive.tracker.finish_all()
    drive.hold(2, "51C12345")
    assert len({visit_id for _, visit_id in drive.sent}) == 2


def test_a_visit_the_backend_missed_is_tried_again_once_a_second_even_after_it_ended():
    drive = Drive(fail=3).hold(1, "51C12345").hold(8)
    assert [plate for plate, _ in drive.sent] == ["51C12345"]
    assert drive.tries == 4
    down = Drive(fail=10**6).hold(1, "51C12345").hold(10)
    assert down.tries <= 12 and len(down.tracker.unsent) == 1
    down.tracker.forget(set())
    assert down.tracker.unsent == []


def test_plate_rows_are_read_back_into_the_image():
    canvas, transform = _model_canvas(np.zeros((360, 720, 3), np.uint8), 512, 512, True)
    gain, _, pad_x, pad_y = transform
    rows = [[0, 100 * gain + pad_x, 200 * gain + pad_y, 220 * gain + pad_x, 260 * gain + pad_y, 0, 0.9], [0, 10, 10, 60, 40, 0, 0.2], [0, -20, 130, 40, 160, 0, 0.8]]
    (score, box), (_, edge) = decode_plates(np.array(rows, np.float32), 720, 360, *transform, threshold=0.4)
    assert score == pytest.approx(0.9) and box == pytest.approx([100, 200, 220, 260], abs=0.01)
    assert edge[0] == 0.0
    assert decode_plates(np.zeros((0, 7), np.float32), 720, 360, *transform, threshold=0.4) == []


def test_the_nearest_plate_in_the_zone_is_read_from_the_area_round_it():
    seen = []

    class Detector:
        def detect(self, image):
            seen.append(image.shape)
            return [(0.9, [200.0, 200.0, 240.0, 220.0]), (0.6, [300.0, 300.0, 420.0, 360.0]), (0.9, [0.0, 0.0, 300.0, 40.0])]

    class Reader:
        def read(self, crop):
            return f"{crop.shape[1]}x{crop.shape[0]}", 0.9

    found = OnnxGateReader(Detector(), Reader()).read(np.zeros((720, 1280, 3), np.uint8), [LANE, {"id": "paused", "polygon": None}], 0.0, False)
    # 0.14 to 0.86 of the width and 0.30 to 0.96 of the height, with the margin.
    assert seen == [(540, 1049, 3)] or seen == [(540, 1050, 3)]
    assert set(found) == {"lane"}
    assert found["lane"].text == "120x60"
    assert found["lane"].box == pytest.approx([115 + 300, 180 + 300, 115 + 420, 180 + 360], abs=1)


def test_demo_drives_trucks_up_to_the_line_and_no_people():
    plates = set()
    for tick in range(int(3 * GATE_TRUCK_S * 5)):
        now = tick / 5
        objects = scripted_objects([LANE], now, False)
        assert all(item["class_name"] == "vehicle" for item in objects)
        truck = scripted_truck(LANE, now, False)
        assert (truck is None) == (now % GATE_TRUCK_S >= GATE_GONE) == (objects == [])
        if truck and truck["standing"]:
            plates.add(truck["plate"])
    assert plates == {plate for plate, _ in GATE_PLATES}
    held = scripted_truck(LANE, 11.0, True)
    assert held["standing"] and valid_plate(held["plate"]) and held["plate"] not in plates


def test_the_reader_follows_the_mode_and_the_files():
    assert isinstance(build_gate_reader("DEMO", "/nowhere", "cpu"), DemoGateReader)
    assert isinstance(build_gate_reader("REAL", "/nowhere", "cpu"), NoGateReader)


class Backend:
    """Answers as the backend does, for a list of 51C12345 and 61C24680."""

    def __init__(self):
        self.events, self.beats, self.down = [], [], False

    def gate_event(self, payload):
        if self.down:
            raise RuntimeError("backend is down")
        self.events.append(payload)
        plate = payload["plate"]
        result, reason = ("REVIEW", "UNREADABLE") if plate is None else ("MATCHED", None) if plate in {"51C12345", "61C24680"} else ("NOT_ALLOWED", "NOT_REGISTERED")
        return {"outcome": "created", "event": {"id": f"e{len(self.events)}", "result": result, "reason": reason, "company": None}}

    def heartbeat(self, camera_id, payload):
        self.beats.append(payload)

    def ack_simulate(self, camera_id):
        pass

    def open_incident(self, payload):
        raise AssertionError("the backend opens gate incidents, not the worker")


class Clock:
    def __init__(self, now):
        self.now = now

    def time(self):
        return self.now

    monotonic = perf_counter = time


def _loop(monkeypatch, mode="DEMO", start=36000.0, **settings):
    clock = Clock(start)
    monkeypatch.setattr(runtime, "time", clock)
    loop = CameraLoop("cam-gate", Settings(ai_mode=mode, model_path="/nowhere", heartbeat_every_s=0.0, **settings), threading.Event())
    loop.api, loop.store.put_bytes = Backend(), lambda *args, **kwargs: None
    return loop, clock


def _run(loop, clock, seconds, camera=CAMERA):
    for _ in range(round(seconds * 10)):
        loop._step(dict(camera))
        clock.now += 0.1


def test_demo_loop_reports_each_truck_and_keeps_tracks_for_people_and_vehicles(monkeypatch):
    loop, clock = _loop(monkeypatch)
    _run(loop, clock, 3 * GATE_TRUCK_S)
    assert [item["plate"] for item in loop.api.events] == ["51C12345", "60C67890", None]
    assert loop.api.events[2]["plate_read"] == "61C24"
    first = loop.api.events[0]
    assert (first["zone_id"], first["rule_id"], first["vehicle_type"], first["ai_mode"]) == ("lane", "rule-gate", "truck", "DEMO")
    assert first["snapshot_base64"] and first["plate_base64"]
    lives = [beat["gate"] for beat in loop.api.beats]
    assert all(live["ready"] for live in lives)
    results = {(visit["plate"], visit["result"]) for live in lives for visit in live["visits"] if visit["result"]}
    assert results == {("51C12345", "MATCHED"), ("60C67890", "NOT_ALLOWED"), (None, "REVIEW")}
    assert {track["class_name"] for beat in loop.api.beats for track in beat["tracks"]} == {"vehicle"}
    checks = {(check["text"], check["state"]) for beat in loop.api.beats for track in beat["tracks"] for check in track["checks"]}
    assert {("51C-123.45: registered", "ok"), ("60C-678.90: not registered", "violation"), ("Plate not readable: ask the guard", "unknown")} <= checks
    # The same muddy truck again within the cooldown is not put to the guard twice. The backend knows the others.
    _run(loop, clock, 3 * GATE_TRUCK_S)
    assert [item["plate"] for item in loop.api.events[3:]] == ["51C12345", "60C67890"]


def test_simulate_brings_an_unregistered_truck(monkeypatch):
    loop, clock = _loop(monkeypatch, start=36000.0 + GATE_GONE)
    camera = {**CAMERA, "simulate_pending": True}
    loop._step(camera)
    _run(loop, clock, 2)
    assert len(loop.api.events) == 1 and loop.api.events[0]["plate"].startswith("88C")


def test_a_backend_that_is_down_does_not_stop_the_loop_and_hears_of_the_truck_later(monkeypatch):
    loop, clock = _loop(monkeypatch)
    loop.api.down = True
    _run(loop, clock, 11)
    assert loop.api.events == [] and loop.frames == 110
    loop.api.down = False
    _run(loop, clock, 1)
    assert [item["plate"] for item in loop.api.events] == ["51C12345"]


def test_without_the_models_a_vehicle_in_the_lane_waits_for_the_guard(monkeypatch):
    loop, clock = _loop(monkeypatch, mode="REAL")
    frame = np.full((720, 1280, 3), 90, np.uint8)
    loop.source.read = lambda *_: (frame, "video")
    loop.detector = type("Truck", (), {"detect": lambda *_: [{"class_name": "vehicle", "class_id": 2, "vehicle_type": "truck", "confidence": 0.9, "bbox_xyxy": [400.0, 150.0, 880.0, 640.0]}]})()
    _run(loop, clock, 5)
    assert [(item["plate"], item["plate_read"], item["model_version"]) for item in loop.api.events] == [(None, "", "unloaded")]
    assert loop.api.beats[-1]["gate"]["ready"] is False


def test_an_unclear_plate_on_a_looping_video_is_reported_once_a_cooldown(monkeypatch):
    loop, clock = _loop(monkeypatch, mode="REAL")
    frame = np.full((720, 1280, 3), 90, np.uint8)
    camera = {**CAMERA, "stream_url": "videos/gate.mp4"}
    loop.source.read = lambda *_: (frame, "video")
    loop.gate_reader = type("Mud", (), {"name": "r", "version": "v", "ready": True, "read": lambda self, *_: {"lane": PlateRead("61C24", 0.6, BOX)}})()
    loop.detector = type("Nobody", (), {"detect": lambda *_: []})()
    times = []
    for _ in range(16):
        before = len(loop.api.events)
        _run(loop, clock, 10, camera)
        times.extend([clock.now] * (len(loop.api.events) - before))
        loop.source.rewound = True
    # 160 s of a 10 s clip: the first play, and once more when the 120 s are over.
    assert len(times) == 2
    assert times[1] - times[0] >= 120


def test_turning_the_rule_off_stops_the_gate(monkeypatch):
    loop, clock = _loop(monkeypatch)
    _run(loop, clock, 1)
    assert loop.gate.visits
    _run(loop, clock, 1, {**CAMERA, "rules": [{**RULE, "enabled": False}]})
    assert loop.gate.visits == {} and loop.api.beats[-1]["gate"] is None


def test_the_overlay_draws_the_plate_in_the_colour_of_the_result():
    image = np.full((720, 1280, 3), 200, np.uint8)
    for state, channel in (("ok", 1), ("violation", 2)):
        drawn = annotate(image, [], [], plates=[{"box": BOX, "text": "51C-123.45: registered", "state": state}])
        assert int(np.argmax(drawn[500, 660])) == channel
