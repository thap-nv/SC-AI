import threading

import numpy as np
import pytest

import app.cane as cane
import app.runtime as runtime
from app.cane import CLASSES, INDEX, OUTSIDE, CaneMonitor, CaneSegmenter, ClassMap, DemoCaneSegmenter, NoCaneSegmenter, build_cane_segmenter, zone_crop
from app.config import Settings
from app.drawing import CANE_COLORS, annotate
from app.runtime import CameraLoop
from app.scenes import CANE_PERIOD_S, scripted_objects

TABLE = {"id": "table", "name": "Feeder table", "zone_type": "CANE_TABLE", "polygon": [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]]}


def _rule(rule_id, event_type, condition, severity, duration_ms, cooldown_ms, grace_ms, extensions):
    return {
        "id": rule_id,
        "zone_id": "table",
        "name": rule_id,
        "event_type": event_type,
        "condition_type": condition,
        "min_duration_ms": duration_ms,
        "cooldown_ms": cooldown_ms,
        "grace_ms": grace_ms,
        "severity": severity,
        "enabled": True,
        "extensions": extensions,
    }


RULES = [
    _rule("impurity", "CANE_IMPURITY_HIGH", "CANE_IMPURITY_RATE", "MEDIUM", 2000, 30000, 1000, {"max_rate": 0.02}),
    _rule("nonsugar", "CANE_NONSUGAR_HIGH", "CANE_NONSUGAR_RATE", "MEDIUM", 2000, 30000, 1000, {"max_rate": 0.07}),
    _rule("foreign", "CANE_FOREIGN_OBJECT", "CANE_FOREIGN_OBJECT", "CRITICAL", 400, 10000, 300, {}),
]
CAMERA = {
    "id": "cam-cane",
    "factory_id": "f-1",
    "code": "CAM-CANE-01",
    "name": "Cane",
    "stream_type": "FILE",
    "stream_url": "",
    "enabled": True,
    "ai_fps": 5,
    "assigned_worker": None,
    "simulate_pending": False,
    "zones": [TABLE],
    "rules": RULES,
}


def _map(**shares):
    """A map of 100 x 100 pixels in rows of each class, the rest cane."""
    labels = np.full(10000, INDEX["cane"], np.uint8)
    start = 0
    for name, share in shares.items():
        labels[start : start + round(share * 10000)] = INDEX[name]
        start += round(share * 10000)
    return ClassMap(labels.reshape(100, 100), 200, 100)


def test_shares_are_of_the_material_and_wait_for_two_seconds():
    monitor = CaneMonitor()
    class_map = _map(belt=0.5, root=0.01, soil=0.04, leaf=0.1, top=0.05)
    states = [monitor.observe("table", class_map, 100 + step * 0.2) for step in range(11)]
    assert [state.rates is None for state in states] == [True] * 10 + [False]
    assert states[-1].rates == pytest.approx({"impurity": 0.1, "nonsugar": 0.3})
    assert states[-1].shares["cane"] == pytest.approx(0.6) and "belt" not in states[-1].shares
    assert states[-1].material == pytest.approx(0.5)


def test_an_empty_table_has_no_shares_even_with_scraps_on_it():
    monitor = CaneMonitor()
    for step in range(20):
        state = monitor.observe("table", _map(belt=0.85, soil=0.15), step * 0.2)
    assert state.rates is None and state.material == pytest.approx(0.15)


def test_the_window_holds_the_last_five_seconds_and_pixels_outside_do_not_count():
    monitor = CaneMonitor()
    for step in range(25):
        monitor.observe("table", _map(soil=0.2), step * 0.2)
    clean = _map()
    clean.labels[:50] = OUTSIDE
    for step in range(25, 52):
        state = monitor.observe("table", clean, step * 0.2)
    assert state.rates["impurity"] == 0 and state.material == 1
    monitor.forget(set())
    assert monitor.observe("table", clean, 11).rates is None


def test_specks_are_left_out_and_the_biggest_stone_gives_the_box():
    class_map = _map()
    class_map.labels[10:22, 10:22] = INDEX["stone"]
    monitor = CaneMonitor(min_object_px=150)
    assert monitor.observe("table", class_map, 0).objects == {}
    class_map.labels[50:70, 30:60] = INDEX["stone"]
    assert monitor.observe("table", class_map, 0).objects == {"stone": [230, 150, 260, 170]}


class Session:
    """Stands in for cane.onnx with its classes in another order: the left half of what it sees is stone."""

    names = {index: name for index, name in enumerate(reversed(CLASSES))}

    def get_inputs(self):
        return [type("Input", (), {"name": "image", "shape": [1, 3, 384, 640]})()]

    def get_modelmeta(self):
        return type("Meta", (), {"custom_metadata_map": {"names": str(self.names)}})()

    def run(self, _, feeds):
        tensor = feeds["image"]
        assert tensor.shape == (1, 3, 384, 640) and tensor.dtype == np.float32
        logits = np.zeros((1, 8, 384, 640), np.float32)
        logits[0, list(self.names.values()).index("cane")] = 4
        logits[0, list(self.names.values()).index("stone"), :, :320] = 8
        return [logits]


def test_the_model_is_read_back_into_the_frame_by_the_names_in_the_file(monkeypatch):
    monkeypatch.setattr(cane, "onnx_session", lambda *_: Session())
    # Taller than wide, so the letterbox has bars at the sides.
    zone = {**TABLE, "polygon": [[0.25, 0.0], [0.75, 0.0], [0.75, 1.0], [0.25, 0.5]]}
    class_map = CaneSegmenter("cane.onnx", []).segment(np.zeros((720, 1280, 3), np.uint8), zone, 0, False)
    assert (class_map.left, class_map.top, class_map.labels.shape) == (320, 0, (720, 640))
    assert class_map.labels[100, 300] == INDEX["stone"] and class_map.labels[100, 340] == INDEX["cane"]
    assert class_map.labels[700, 10] == OUTSIDE
    assert set(class_map.confidence) == {"stone", "cane"} and class_map.confidence["stone"] > 0.97
    monkeypatch.setattr(Session, "names", {0: "person"})
    with pytest.raises(ValueError):
        CaneSegmenter("cane.onnx", [])


def test_a_paused_zone_is_not_cut_and_one_over_the_edge_is_held_to_the_frame():
    frame = np.zeros((720, 1280, 3), np.uint8)
    assert zone_crop(frame, {"polygon": None}) is None
    crop, inside, left, top = zone_crop(frame, {"polygon": [[-0.1, 0.5], [0.5, 0.5], [0.5, 1.2], [-0.1, 1.2]]})
    assert (crop.shape[:2], left, top) == ((360, 640), 0, 360) and inside.all()


def test_the_segmenter_follows_the_mode_and_the_file():
    assert isinstance(build_cane_segmenter("DEMO", "/nowhere", "cpu"), DemoCaneSegmenter)
    assert isinstance(build_cane_segmenter("REAL", "/nowhere", "cpu"), NoCaneSegmenter)


class Backend:
    def __init__(self):
        self.opened, self.closed, self.beats = [], [], []

    def open_incident(self, payload):
        self.opened.append(payload)
        return {"incident_id": f"i{len(self.opened)}", "id": f"i{len(self.opened)}", "outcome": "created"}

    def close_incident(self, *args, **kwargs):
        self.closed.append(args)

    def heartbeat(self, camera_id, payload):
        self.beats.append(payload)

    def ack_simulate(self, camera_id):
        pass


class Clock:
    def __init__(self, now):
        self.now = now

    def time(self):
        return self.now

    monotonic = perf_counter = time


class Maps:
    """Gives the map set on it, whatever the frame shows."""

    name, version, ready = "cane-segmenter", "test", True

    def __init__(self):
        self.map = _map()

    def segment(self, *_):
        return self.map


def _loop(monkeypatch, mode="DEMO", start=CANE_PERIOD_S * 800):
    clock = Clock(start)
    monkeypatch.setattr(runtime, "time", clock)
    loop = CameraLoop("cam-cane", Settings(ai_mode=mode, model_path="/nowhere", heartbeat_every_s=0.0), threading.Event())
    loop.api, loop.store.put_bytes = Backend(), lambda *args, **kwargs: None
    return loop, clock


def _fake(monkeypatch):
    loop, clock = _loop(monkeypatch, mode="REAL")
    loop.source.read = lambda *_: (np.full((720, 1280, 3), 90, np.uint8), "video")
    loop.cane_segmenter = Maps()
    return loop, clock


def _run(loop, clock, seconds, camera=CAMERA):
    for _ in range(round(seconds * 5)):
        loop._step(dict(camera))
        clock.now += 0.2


def _events(loop):
    return [item["event_type"] for item in loop.api.opened]


def test_a_share_over_its_limit_alerts_once_and_closes_when_it_is_back_down(monkeypatch):
    loop, clock = _fake(monkeypatch)
    loop.cane_segmenter.map = _map(soil=0.01, leaf=0.05)
    _run(loop, clock, 8)
    assert _events(loop) == []
    loop.cane_segmenter.map = _map(soil=0.2, leaf=0.05)
    _run(loop, clock, 8)
    assert _events(loop) == ["CANE_IMPURITY_HIGH"]
    assert (loop.api.opened[0]["model_name"], loop.api.opened[0]["track_id"]) == ("cane-segmenter", "line-table")
    assert loop.api.closed == []
    loop.cane_segmenter.map = _map()
    _run(loop, clock, 8)
    assert len(loop.api.closed) == 1 and _events(loop) == ["CANE_IMPURITY_HIGH"]


def _with(kind):
    class_map = _map()
    class_map.labels[40:60, 40:60] = INDEX[kind]
    return class_map


def test_a_stone_in_one_frame_is_not_reported_and_in_three_it_is_once(monkeypatch):
    loop, clock = _fake(monkeypatch)
    clean = loop.cane_segmenter.map
    for frames, expected in ((1, 0), (3, 1)):
        loop.cane_segmenter.map = _with("stone")
        _run(loop, clock, frames * 0.2)
        loop.cane_segmenter.map = clean
        _run(loop, clock, 2)
        assert len(loop.api.opened) == expected
    assert loop.api.opened[0]["track_id"] == "line-table-stone" and len(loop.api.closed) == 1


def test_metal_after_a_stone_is_its_own_alert_on_a_looping_video_too(monkeypatch):
    loop, clock = _fake(monkeypatch)
    camera = {**CAMERA, "stream_url": "videos/cane.mp4"}
    clean = loop.cane_segmenter.map
    for _ in range(2):
        for kind in ("stone", "metal"):
            loop.cane_segmenter.map = _with(kind)
            _run(loop, clock, 1, camera)
            loop.cane_segmenter.map = clean
            _run(loop, clock, 5, camera)
        loop.source.rewound = True
    # 12 s a play and a cooldown of 10 s: each kind once a play, neither holding back the other.
    assert [item["track_id"].rsplit("-", 1)[1] for item in loop.api.opened] == ["stone", "metal", "stone", "metal"]


def test_a_restart_a_lost_source_and_a_paused_zone_start_the_window_anew(monkeypatch):
    loop, clock = _fake(monkeypatch)
    _run(loop, clock, 3)
    assert loop.api.beats[-1]["cane"]["zones"][0]["rates"] == {"impurity": 0, "nonsugar": 0}
    loop.source.rewound = True
    loop._step(dict(CAMERA))
    loop.source.rewound = False
    assert loop.api.beats[-1]["cane"]["zones"][0]["rates"] is None
    _run(loop, clock, 3)
    loop.cane_segmenter.map = None
    loop._step(dict(CAMERA))
    assert loop.cane.windows == {} and loop.api.beats[-1]["cane"] == {"ready": True, "zones": []}


def test_demo_runs_clean_then_stone_and_metal_then_trash(monkeypatch):
    loop, clock = _loop(monkeypatch)
    looked = []
    detect = loop.detector.detect
    loop.detector.detect = lambda *args: looked.append(1) or detect(*args)
    _run(loop, clock, 15)
    assert _events(loop) == []
    _run(loop, clock, 15)
    assert [item["track_id"] for item in loop.api.opened] == ["line-table-stone", "line-table-metal"]
    _run(loop, clock, 13)
    assert sorted(_events(loop)[2:]) == ["CANE_IMPURITY_HIGH", "CANE_NONSUGAR_HIGH"]
    # Nobody is looked for, and the table is not sent as a person or vehicle.
    assert not looked and all(beat["tracks"] == [] for beat in loop.api.beats)
    assert "class_map" not in str(loop.api.beats[-1]["cane"])


def test_simulate_puts_one_stone_on_clean_cane(monkeypatch):
    loop, clock = _loop(monkeypatch, start=CANE_PERIOD_S * 800 + 5)
    loop._step({**CAMERA, "simulate_pending": True})
    _run(loop, clock, 3)
    assert [item["track_id"] for item in loop.api.opened] == ["line-table-stone"]


def test_nobody_walks_onto_the_feeder_table_in_demo():
    assert all(scripted_objects([TABLE], second, hold) == [] for second in range(0, 60, 3) for hold in (False, True))


def test_without_the_model_nothing_is_measured_and_the_page_is_told(monkeypatch):
    loop, clock = _loop(monkeypatch, mode="REAL")
    loop.source.read = lambda *_: (np.full((720, 1280, 3), 90, np.uint8), "video")
    _run(loop, clock, 5)
    assert loop.api.opened == [] and loop.api.beats[-1]["cane"] == {"ready": False, "zones": []}


def test_turning_the_rules_off_stops_the_measuring(monkeypatch):
    loop, clock = _loop(monkeypatch)
    _run(loop, clock, 1)
    assert loop.cane.windows
    _run(loop, clock, 1, {**CAMERA, "rules": [{**rule, "enabled": False} for rule in RULES]})
    assert loop.cane.windows == {} and loop.api.beats[-1]["cane"] is None


def test_the_overlay_colours_the_trash_and_boxes_the_stone():
    frame = np.full((720, 1280, 3), 90, np.uint8)
    class_map = _map(leaf=0.2)
    class_map.labels[50:80, 40:70] = INDEX["stone"]
    drawn = annotate(frame, [], [], canes=[CaneMonitor().observe("table", class_map, 0)])
    assert drawn[105, 250].tolist() == [(90 + value) // 2 for value in CANE_COLORS["leaf"]]
    # Cane stays as filmed, and so does the frame handed in.
    assert drawn[195, 250].tolist() == [90, 90, 90] and (frame == 90).all()
    assert drawn[144, 250].tolist() != [90, 90, 90]
