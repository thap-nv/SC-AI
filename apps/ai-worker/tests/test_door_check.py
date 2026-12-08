import threading

import numpy as np

from app.config import Settings
from app.door_check import TAPS, Stay, TapBoard, WashLedger, WashRecord, door_verdicts
from app.drawing import track_tag
from app.handwash import Wash
from app.runtime import CameraLoop
from app.tracker import PersonTracker

CLEAN = {"id": "clean", "name": "Clean area door", "zone_type": "DOOR", "polygon": [[0.0, 0.5], [0.4, 0.5], [0.4, 1.0], [0.0, 1.0]]}
OTHER = {"id": "other", "name": "Other door", "zone_type": "DOOR", "polygon": [[0.6, 0.5], [1.0, 0.5], [1.0, 1.0], [0.6, 1.0]]}
TIMING = {"min_duration_ms": 500, "cooldown_ms": 30000, "grace_ms": 1000, "enabled": True}
WRONG_RULE = {"id": "rule-door", "zone_id": "clean", "name": "Clean door after washing", "event_type": "WRONG_DOOR_AFTER_WASH", "condition_type": "WRONG_DOOR_AFTER_WASH", "severity": "HIGH", **TIMING}
INCOMPLETE_RULE = {"id": "rule-full", "zone_id": "clean", "name": "Full wash before the clean area", "event_type": "ENTERED_AFTER_INCOMPLETE_WASH", "condition_type": "DOOR_AFTER_INCOMPLETE_WASH", "severity": "HIGH", **TIMING}
CAMERA = {
    "id": "cam-door",
    "factory_id": "f-1",
    "code": "CAM-DOOR-01",
    "name": "Door",
    "stream_type": "FILE",
    "stream_url": "",
    "enabled": True,
    "ai_fps": 5,
    "zones": [CLEAN, OTHER],
    "rules": [WRONG_RULE, INCOMPLETE_RULE],
}
FRAME = np.zeros((720, 1280, 3), dtype=np.uint8)


class FakeApi:
    def __init__(self):
        self.opened: list[dict] = []
        self.closed: list[tuple[str, str]] = []

    def open_incident(self, payload: dict) -> dict:
        self.opened.append(payload)
        return {"id": f"inc-{len(self.opened)}", "reason": "created"}

    def close_incident(self, incident_id: str, ended_at: str) -> None:
        self.closed.append((incident_id, ended_at))


def person(box, track_id="7"):
    x1, y1, x2, y2 = box
    return {"track_id": track_id, "class_name": "person", "confidence": 0.9, "bbox_xyxy": [x1 * 1280, y1 * 720, x2 * 1280, y2 * 720], "bbox_norm": box, "checks": []}


AT_CLEAN = (0.1, 0.3, 0.3, 0.8)
AT_OTHER = (0.7, 0.3, 0.9, 0.8)
HALLWAY = (0.45, 0.1, 0.55, 0.4)


def door_loop() -> tuple[CameraLoop, FakeApi, WashLedger]:
    loop = CameraLoop("cam-door", Settings(ai_mode="DEMO"), threading.Event())
    api, ledger = FakeApi(), WashLedger()
    loop.api, loop.ledger, loop.tracker = api, ledger, PersonTracker()
    return loop, api, ledger


def walk(loop: CameraLoop, box, start: float, seconds: float, camera=CAMERA) -> list[dict]:
    tracks = []
    for tick in range(int(seconds / 0.2)):
        tracks = loop._doors(camera, FRAME, [person(box)], start + tick * 0.2)
    return tracks


def test_a_crossing_takes_the_oldest_wash_not_yet_taken_within_the_window():
    ledger = WashLedger()
    ledger.publish(WashRecord("f-1", "sink", "w-old", 10.0))
    ledger.publish(WashRecord("f-1", "sink", "w-new", 14.0))
    ledger.publish(WashRecord("f-2", "sink", "w-elsewhere", 12.0))
    assert ledger.take("f-1", 9.0, 30.0) is None  # every wash ended after the crossing
    assert ledger.take("f-1", 20.0, 30.0).wash_id == "w-old"
    assert ledger.take("f-1", 20.0, 30.0).wash_id == "w-new"
    assert ledger.take("f-1", 20.0, 30.0) is None
    ledger.publish(WashRecord("f-1", "sink", "w-late", 100.0))
    assert ledger.take("f-1", 140.0, 30.0) is None  # too long ago


def test_with_stays_a_crossing_takes_the_wash_at_its_tap_that_overlaps_most():
    ledger = WashLedger()
    ledger.publish(WashRecord("f-1", "sink", "w-tap1", 20.0, seen_s=10.0, station="Tap 1", started_at=10.0))
    ledger.publish(WashRecord("f-1", "sink", "w-tap2-early", 12.0, seen_s=8.0, station="Tap 2", started_at=4.0))
    ledger.publish(WashRecord("f-1", "sink", "w-tap2", 21.0, seen_s=10.0, station="tap 2 ", started_at=11.0))
    stood = [Stay("Tap 2", 10.0, 21.0)]
    assert ledger.take("f-1", 25.0, 30.0, stood).wash_id == "w-tap2"
    assert ledger.take("f-1", 25.0, 30.0, [Stay("Tap 3", 10.0, 21.0)]) is None
    # One floor zone on the door camera: its name need not match the sink camera's.
    assert ledger.take("f-1", 25.0, 30.0, [Stay("At the sink", 10.0, 21.0)], any_station=True).wash_id == "w-tap1"
    assert ledger.take("f-1", 25.0, 30.0, [Stay("Tap 2", 30.0, 40.0)]) is None  # not there while it ran


def test_verdicts_name_a_wrong_door_once_and_an_incomplete_wash_only_at_its_door():
    full, short = WashRecord("f-1", "sink", "w", 0.0), WashRecord("f-1", "sink", "w", 0.0, ["thumbs"])
    rules = [WRONG_RULE, {**WRONG_RULE, "id": "rule-door-2", "zone_id": "side"}, INCOMPLETE_RULE]
    assert door_verdicts(rules, "clean", full) == []
    assert [(rule["id"], reason) for rule, reason in door_verdicts(rules, "other", short)] == [("rule-door", "wrong door")]
    assert [(rule["id"], reason) for rule, reason in door_verdicts(rules, "clean", short)] == [("rule-full", "incomplete wash")]
    # No wash is no wrong door, and not a full wash.
    assert [(rule["id"], reason) for rule, reason in door_verdicts(rules, "clean", None)] == [("rule-full", "no wash")]
    assert door_verdicts(rules, "other", None) == []


def test_washing_then_going_through_the_other_door_is_reported():
    loop, api, ledger = door_loop()
    ledger.publish(WashRecord("f-1", "cam-wash", "w-1", 995.0))
    walk(loop, HALLWAY, 1000.0, 1.0)
    tracks = walk(loop, AT_OTHER, 1001.0, 5.0)
    assert len(api.opened) == 1
    incident = api.opened[0]
    assert (incident["event_type"], incident["zone_id"], incident["rule_id"], incident["track_id"]) == ("WRONG_DOOR_AFTER_WASH", "other", "rule-door", "7")
    assert api.closed[0][0] == "inc-1" and incident["started_at"] < api.closed[0][1]
    assert tracks[0]["checks"][-1] == {"item": "door", "text": "Wrong door: Other door", "state": "violation"}


def test_an_incomplete_wash_then_the_clean_door_is_reported_and_a_full_one_is_not():
    loop, api, ledger = door_loop()
    ledger.publish(WashRecord("f-1", "cam-wash", "w-1", 995.0, ["thumbs_left", "fingertips"]))
    walk(loop, HALLWAY, 999.0, 1.0)
    walk(loop, AT_CLEAN, 1000.0, 5.0)
    assert [incident["event_type"] for incident in api.opened] == ["ENTERED_AFTER_INCOMPLETE_WASH"]

    loop, api, ledger = door_loop()
    ledger.publish(WashRecord("f-1", "cam-wash", "w-1", 995.0))
    walk(loop, HALLWAY, 999.0, 1.0)
    tracks = walk(loop, AT_CLEAN, 1000.0, 5.0)
    assert api.opened == []
    assert tracks[0]["checks"][-1]["state"] == "ok"


def test_a_wash_ending_just_after_the_step_through_is_still_matched():
    """The sink camera only reports a wash once the hands have been gone for the gap."""
    loop, api, ledger = door_loop()
    walk(loop, HALLWAY, 999.0, 1.0)
    walk(loop, AT_OTHER, 1000.0, 1.0)
    assert api.opened == []
    ledger.publish(WashRecord("f-1", "cam-wash", "w-1", 999.5))
    walk(loop, AT_OTHER, 1001.0, 3.0)
    assert len(api.opened) == 1


def test_through_a_door_needing_no_wash_without_one_or_only_past_a_door_raises_nothing():
    loop, api, ledger = door_loop()
    walk(loop, HALLWAY, 999.0, 1.0)
    tracks = walk(loop, AT_OTHER, 1000.0, 5.0)
    assert api.opened == []
    # Not a violation, but still labelled: everyone through a door shows what was found.
    assert tracks[0]["checks"][-1] == {"item": "door", "text": "No wash needed, Other door", "state": "ok"}
    ledger.publish(WashRecord("f-1", "cam-wash", "w-1", 1010.0))
    # Feet in the door for less than the rule's minimum is someone walking past it.
    loop._doors(CAMERA, FRAME, [person(HALLWAY, "8")], 1010.8)
    loop._doors(CAMERA, FRAME, [person(AT_OTHER, "8")], 1011.0)
    walk(loop, HALLWAY, 1011.2, 5.0)
    assert api.opened == [] and not ledger.records[0].taken


def test_walking_into_the_clean_area_without_washing_is_reported():
    loop, api, ledger = door_loop()
    walk(loop, HALLWAY, 999.0, 1.0)
    tracks = walk(loop, AT_CLEAN, 1000.0, 5.0)
    assert [(incident["event_type"], incident["rule_id"], incident["track_id"]) for incident in api.opened] == [("ENTERED_AFTER_INCOMPLETE_WASH", "rule-full", "7")]
    assert tracks[0]["checks"][-1] == {"item": "door", "text": "Entered without washing", "state": "violation"}


def test_with_the_sink_in_view_one_never_at_it_walks_in_without_washing_whatever_washes_ended():
    loop, api, ledger = door_loop()
    camera = {**CAMERA, "zones": [CLEAN, OTHER, SINK]}
    ledger.publish(WashRecord("f-1", "cam-wash", "w-1", 999.5, station="Sink", started_at=995.0))
    walk(loop, HALLWAY, 999.0, 1.0, camera)
    walk(loop, AT_CLEAN, 1000.0, 5.0, camera)
    assert [incident["event_type"] for incident in api.opened] == ["ENTERED_AFTER_INCOMPLETE_WASH"]
    assert not ledger.records[0].taken  # left for the washer


def test_stepping_into_a_door_and_back_into_the_room_is_not_going_through_it():
    loop, api, ledger = door_loop()
    walk(loop, HALLWAY, 999.0, 1.0)
    walk(loop, AT_CLEAN, 1000.0, 1.0)
    walk(loop, HALLWAY, 1001.0, 4.0)
    assert api.opened == []
    # Back in the room, their next step through counts.
    walk(loop, AT_CLEAN, 1005.0, 5.0)
    assert len(api.opened) == 1


def test_one_stepping_into_a_door_as_the_video_ends_went_through_it():
    loop, api, ledger = door_loop()
    walk(loop, HALLWAY, 999.0, 1.0)
    walk(loop, AT_CLEAN, 1000.0, 0.4)  # under the rule's 0.5 s when the clip starts over
    assert api.opened == []
    loop._end_scene(CAMERA, 1000.4)
    assert [payload["rule_id"] for payload in api.opened] == ["rule-full"]


def test_one_in_a_door_when_a_video_played_once_ends_went_through_it():
    loop, api, ledger = door_loop()
    walk(loop, HALLWAY, 999.0, 1.0)
    walk(loop, AT_CLEAN, 1000.0, 0.4)
    assert api.opened == []

    class Ended:
        def read(self, camera, store, settings):
            return None, "offline"

        def take_ended(self):
            return True

    loop.source = Ended()
    loop._heartbeat = lambda *args, **kwargs: None
    loop._step(CAMERA)
    assert [payload["rule_id"] for payload in api.opened] == ["rule-full"]


def test_feet_read_out_of_a_door_just_before_the_video_ends_still_went_through_it():
    loop, api, ledger = door_loop()
    walk(loop, HALLWAY, 999.0, 1.0)
    walk(loop, AT_CLEAN, 1000.0, 0.3)
    walk(loop, HALLWAY, 1000.3, 0.2)
    loop._end_scene(CAMERA, 1000.5)
    assert [payload["rule_id"] for payload in api.opened] == ["rule-full"]


def test_one_out_of_a_door_for_long_before_the_video_ends_did_not_go_through_it():
    loop, api, ledger = door_loop()
    walk(loop, HALLWAY, 999.0, 1.0)
    walk(loop, AT_CLEAN, 1000.0, 0.3)
    walk(loop, HALLWAY, 1000.3, 3.0)
    loop._end_scene(CAMERA, 1003.3)
    assert api.opened == []


def test_a_crossing_still_waiting_for_its_wash_when_the_video_ends_is_judged_not_lost():
    loop, api, ledger = door_loop()
    ledger.publish(WashRecord("f-1", "cam-wash", "w-1", 995.0, ["palms"]))
    walk(loop, HALLWAY, 999.0, 1.0)
    walk(loop, AT_CLEAN, 1000.0, 1.0)
    assert api.opened == []
    loop._end_scene(CAMERA, 1001.0)
    assert len(api.opened) == 1 and ledger.records[0].taken


def test_one_out_of_every_door_as_the_video_ends_went_through_none():
    loop, api, ledger = door_loop()
    walk(loop, HALLWAY, 999.0, 1.0)
    loop._end_scene(CAMERA, 1000.0)
    assert api.opened == []


def test_only_the_first_door_a_person_goes_through_counts():
    loop, api, ledger = door_loop()
    ledger.publish(WashRecord("f-1", "cam-wash", "w-1", 995.0))
    ledger.publish(WashRecord("f-1", "cam-wash", "w-2", 996.0))
    walk(loop, HALLWAY, 999.0, 1.0)
    walk(loop, AT_CLEAN, 1000.0, 4.0)
    walk(loop, AT_OTHER, 1004.0, 4.0)
    assert api.opened == [] and not ledger.records[1].taken


def test_a_person_first_seen_in_a_door_came_from_the_other_side_and_takes_no_wash():
    loop, api, ledger = door_loop()
    ledger.publish(WashRecord("f-1", "cam-wash", "w-1", 995.0))
    walk(loop, AT_OTHER, 1000.0, 5.0)
    walk(loop, HALLWAY, 1005.0, 1.0)
    assert api.opened == [] and not ledger.records[0].taken
    # Once seen in the room, their next time in a door counts.
    walk(loop, AT_OTHER, 1006.0, 5.0)
    assert len(api.opened) == 1


SINK = {"id": "sink", "name": "Sink", "zone_type": "HANDWASH_STATION", "polygon": [[0.4, 0.0], [0.6, 0.0], [0.6, 0.3], [0.4, 0.3]]}
AT_SINK = (0.45, 0.05, 0.55, 0.25)


def test_with_the_sink_in_view_only_the_one_who_stood_at_it_takes_the_wash():
    loop, api, ledger = door_loop()
    camera = {**CAMERA, "zones": [CLEAN, OTHER, SINK]}
    ledger.publish(WashRecord("f-1", "cam-wash", "w-1", 1004.0))
    # The washer stands at the sink, then walks out; a passer-by goes through the other door first.
    plan = [(1000.0, 4.0, AT_SINK, HALLWAY), (1004.0, 1.0, HALLWAY, AT_OTHER), (1005.0, 3.0, HALLWAY, AT_OTHER), (1008.0, 5.0, AT_OTHER, AT_OTHER)]
    for start, seconds, washer, passer in plan:
        for tick in range(int(seconds / 0.2)):
            loop._doors(camera, FRAME, [person(washer, "7"), person(passer, "8")], start + tick * 0.2)
    assert [incident["track_id"] for incident in api.opened] == ["7"]


def test_brushing_past_the_sink_is_not_standing_at_it():
    loop, api, ledger = door_loop()
    camera = {**CAMERA, "zones": [CLEAN, OTHER, SINK]}
    ledger.publish(WashRecord("f-1", "cam-wash", "w-1", 999.0))
    walk(loop, AT_SINK, 999.0, 1.0, camera)
    walk(loop, HALLWAY, 1000.0, 1.0, camera)
    walk(loop, AT_OTHER, 1001.0, 5.0, camera)
    assert api.opened == [] and not ledger.records[0].taken


TAP_1 = {"id": "tap-1", "name": "Tap 1", "zone_type": "HANDWASH_STATION", "polygon": [[0.3, 0.0], [0.5, 0.0], [0.5, 0.3], [0.3, 0.3]]}
TAP_2 = {"id": "tap-2", "name": "Tap 2", "zone_type": "HANDWASH_STATION", "polygon": [[0.5, 0.0], [0.7, 0.0], [0.7, 0.3], [0.5, 0.3]]}
AT_TAP_1 = (0.35, 0.05, 0.45, 0.25)
AT_TAP_2 = (0.55, 0.05, 0.65, 0.25)


def test_washers_at_two_taps_take_their_own_wash_whoever_walks_out_first():
    loop, api, ledger = door_loop()
    camera = {**CAMERA, "zones": [CLEAN, OTHER, TAP_1, TAP_2]}
    # Both wash 1000-1010, the full wash at tap 1 ending last; the one at tap 2 missed thumbs and walks out first.
    ledger.publish(WashRecord("f-1", "cam-wash", "w-tap2", 1010.0, ["thumbs"], 9.0, station="Tap 2", started_at=1001.0))
    ledger.publish(WashRecord("f-1", "cam-wash", "w-tap1", 1010.5, [], 9.5, station="Tap 1", started_at=1001.0))
    plan = [(1000.0, 10.6, AT_TAP_1, AT_TAP_2), (1010.6, 1.0, HALLWAY, HALLWAY), (1011.6, 3.0, HALLWAY, AT_CLEAN), (1014.6, 5.0, AT_CLEAN, AT_CLEAN)]
    for start, seconds, at_1, at_2 in plan:
        for tick in range(int(seconds / 0.2)):
            loop._doors(camera, FRAME, [person(at_1, "1"), person(at_2, "2")], start + tick * 0.2)
    assert [(incident["track_id"], incident["event_type"]) for incident in api.opened] == [("2", "ENTERED_AFTER_INCOMPLETE_WASH")]
    assert all(record.taken for record in ledger.records)


def test_a_rules_window_overrides_the_setting():
    loop, api, ledger = door_loop()
    camera = {**CAMERA, "rules": [{**WRONG_RULE, "extensions": {"window_s": 5}}]}
    ledger.publish(WashRecord("f-1", "cam-wash", "w-1", 990.0))
    walk(loop, HALLWAY, 999.0, 1.0, camera)
    walk(loop, AT_OTHER, 1000.0, 5.0, camera)
    assert api.opened == []


def test_a_camera_without_door_rules_keeps_its_tracks_as_they_are():
    loop, api, ledger = door_loop()
    tracks = [person(AT_OTHER)]
    assert loop._doors({**CAMERA, "rules": []}, FRAME, tracks, 0.0) is tracks


def test_every_wash_that_ends_at_a_sink_goes_in_the_ledger():
    loop, api, ledger = door_loop()
    wash = Wash("w-9", 980.0, 990.0, 990.0, seen_s=10.0)
    loop._report_wash({**CAMERA, "id": "cam-wash"}, {"id": "sink", "name": "Tap 3"}, wash, [], set())
    assert [(record.camera_id, record.wash_id, record.started_at, record.ended_at, record.missing, record.station) for record in ledger.records] == [("cam-wash", "w-9", 980.0, 990.0, [], "Tap 3")]


def run(loop: CameraLoop, camera: dict, plan: list[tuple[float, float, dict]]) -> None:
    """Each step: from start for seconds, the boxes of the people in view by track id."""
    for start, seconds, boxes in plan:
        for tick in range(int(seconds / 0.2)):
            loop._doors(camera, FRAME, [person(box, track_id) for track_id, box in boxes.items()], start + tick * 0.2)


def test_one_who_came_in_through_a_door_then_washed_is_checked_at_the_next_door():
    loop, api, ledger = door_loop()
    camera = {**CAMERA, "zones": [CLEAN, OTHER, SINK]}
    run(loop, camera, [(999.0, 1.0, {"7": HALLWAY}), (1000.0, 2.0, {"7": AT_OTHER}), (1002.0, 1.0, {"7": HALLWAY}), (1003.0, 6.0, {"7": AT_SINK})])
    assert api.opened == []
    ledger.publish(WashRecord("f-1", "cam-wash", "w-1", 1009.0, ["thumbs_left"], seen_s=5.0, station="Sink", started_at=1003.5))
    run(loop, camera, [(1009.0, 1.0, {"7": HALLWAY}), (1010.0, 5.0, {"7": AT_CLEAN})])
    assert [(incident["event_type"], incident["track_id"]) for incident in api.opened] == [("ENTERED_AFTER_INCOMPLETE_WASH", "7")]


def test_one_who_walked_away_from_the_sink_while_the_wash_ran_did_not_wash():
    """Someone standing in front of the washer a few seconds and leaving first does not take the wash."""
    loop, api, ledger = door_loop()
    camera = {**CAMERA, "zones": [CLEAN, OTHER, SINK]}
    ledger.publish(WashRecord("f-1", "cam-wash", "w-1", 1010.0, seen_s=9.0, station="Sink", started_at=1001.0))
    plan = [
        (999.0, 1.0, {"7": HALLWAY, "8": HALLWAY}),
        (1000.0, 3.0, {"7": AT_SINK, "8": HALLWAY}),
        (1003.0, 3.0, {"7": AT_SINK, "8": AT_SINK}),
        (1006.0, 5.0, {"7": AT_SINK, "8": HALLWAY}),
        (1011.0, 4.0, {"7": HALLWAY, "8": AT_OTHER}),
        (1015.0, 5.0, {"7": AT_OTHER}),
    ]
    run(loop, camera, plan)
    assert [incident["track_id"] for incident in api.opened] == ["7"]


def test_a_washer_hidden_a_moment_keeps_their_time_at_the_sink():
    """Hidden behind someone as the wash ends and found again away from the sink: still the washer."""
    loop, api, ledger = door_loop()
    camera = {**CAMERA, "zones": [CLEAN, OTHER, SINK]}
    ledger.publish(WashRecord("f-1", "cam-wash", "w-1", 1008.0, seen_s=7.0, station="Sink", started_at=1001.0))
    plan = [
        (999.0, 1.0, {"7": HALLWAY}),
        (1000.0, 6.0, {"7": AT_SINK}),
        (1006.0, 3.0, {"8": HALLWAY}),
        (1009.0, 1.0, {"7": HALLWAY}),
        (1010.0, 5.0, {"7": AT_OTHER}),
    ]
    run(loop, camera, plan)
    assert [incident["track_id"] for incident in api.opened] == ["7"]


def test_a_washer_found_again_under_a_new_id_keeps_the_wash_from_the_one_in_front():
    """The tracker gives the washer's id to the person in front, who walks out; the washer comes back as 9."""
    loop, api, ledger = door_loop()
    camera = {**CAMERA, "zones": [CLEAN, OTHER, SINK]}
    ledger.publish(WashRecord("f-1", "cam-wash", "w-1", 1008.0, ["thumbs"], 7.0, station="Sink", started_at=1001.0))
    plan = [
        (999.0, 1.0, {"7": HALLWAY}),
        (1000.0, 6.0, {"7": AT_SINK}),
        (1006.0, 3.0, {"7": AT_SINK, "9": AT_SINK}),
        (1009.0, 1.0, {"7": HALLWAY, "9": AT_SINK}),
        (1010.0, 1.0, {"7": AT_OTHER, "9": HALLWAY}),
        (1011.0, 5.0, {"7": AT_OTHER, "9": AT_CLEAN}),
    ]
    run(loop, camera, plan)
    assert [(incident["track_id"], incident["event_type"]) for incident in api.opened] == [("9", "ENTERED_AFTER_INCOMPLETE_WASH")]


def test_a_crossing_takes_no_wash_its_person_left_before_it_ended():
    wash = WashRecord("f-1", "sink", "w", 20.0, seen_s=10.0, station="Tap 1", started_at=10.0)
    assert wash.at_end([Stay("Tap 1", 10.0, 19.0, left_at=19.2)], False)
    assert wash.at_end([Stay("Tap 1", 10.0, 14.0)], False)  # hidden since, never seen away
    assert not wash.at_end([Stay("Tap 1", 10.0, 14.0, left_at=14.2)], False)
    assert not wash.at_end([Stay("Tap 1", 25.0, 30.0)], False)  # came after it


def test_the_tap_board_names_who_stands_longest_at_that_tap_while_the_door_camera_sees_them():
    board = TapBoard()
    board.post("cam-door", "f-1", [("8", "Tap 1", 1003.0), ("7", "Tap 1", 1000.0), ("9", "Tap 2", 999.0)], False, 1010.0)
    assert board.who("f-1", "tap 1", 1010.5) == "7"
    assert board.who("f-1", "Tap 2", 1010.5) == "9"
    assert board.who("f-1", "Tap 3", 1010.5) is None
    assert board.who("f-2", "Tap 1", 1010.5) is None
    # A door camera that stopped posting tells nothing.
    assert board.who("f-1", "Tap 1", 1012.0) is None
    # With a single tap zone on the door camera, the names need not match.
    board.post("cam-door", "f-1", [("7", "Sink", 1000.0)], True, 1013.0)
    assert board.who("f-1", "Tap 4", 1013.0) == "7"


def test_a_door_camera_posts_who_stands_at_the_sink_and_not_who_walked_off():
    loop, api, ledger = door_loop()
    camera = {**CAMERA, "zones": [CLEAN, OTHER, SINK]}
    run(loop, camera, [(2000.0, 1.0, {"7": HALLWAY, "8": HALLWAY}), (2001.0, 3.0, {"7": AT_SINK, "8": AT_SINK}), (2004.0, 1.0, {"7": AT_SINK, "8": HALLWAY})])
    assert sorted(track_id for track_id, _, _ in loop.doors.standing(2004.8)) == ["7"]
    assert TAPS.who("f-1", "Tap 9", 2004.8) == "7"
    loop._doors({**CAMERA, "rules": []}, FRAME, [], 2005.0)
    assert TAPS.who("f-1", "Tap 9", 2005.0) is None


def test_the_hands_at_the_sink_carry_the_door_cameras_number_for_the_washer():
    hands = {"track_id": "W1", "class_name": "hands", "wash_s": 6, "person_id": "7", "checks": [{"item": "step1", "state": "ok"}]}
    assert [text for text, _ in track_tag(hands)] == ["#7", "Wash 6s", "1"]
    assert [text for text, _ in track_tag({**hands, "person_id": None})] == ["Wash 6s", "1"]


def test_a_washer_found_again_at_the_tap_under_a_new_id_keeps_their_number():
    """Someone walking past hides the washer; the tracker finds them again as 9. Both videos keep calling them 7."""
    loop, api, ledger = door_loop()
    camera = {**CAMERA, "zones": [CLEAN, OTHER, SINK]}
    run(loop, camera, [(3000.0, 4.0, {"7": AT_SINK}), (3004.0, 2.0, {"8": HALLWAY}), (3006.0, 2.0, {"9": AT_SINK, "8": HALLWAY})])
    tracks = loop._doors(camera, FRAME, [person(AT_SINK, "9")], 3008.0)
    assert [track["track_id"] for track in tracks] == ["7"]
    assert loop.doors.standing(3008.0) == [("7", "Sink", 3000.0)]
    # One walking up to the tap from elsewhere in view keeps their own number.
    run(loop, camera, [(3008.2, 1.0, {"9": AT_SINK, "10": HALLWAY}), (3009.2, 1.0, {"9": AT_SINK, "10": AT_SINK})])
    assert sorted(track_id for track_id, _, _ in loop.doors.standing(3010.0)) == ["10", "7"]


def test_the_washer_keeps_their_number_when_someone_walking_past_takes_their_id():
    """The man walking out from behind the washer takes id 7 off to the hallway; the washer, still washing, gets 9."""
    loop, api, ledger = door_loop()
    camera = {**CAMERA, "id": "cam-door-swap", "zones": [CLEAN, OTHER, SINK]}
    run(loop, camera, [(4000.0, 4.0, {"7": AT_SINK})])
    TAPS.wash("cam-wash-swap", "f-1", [("Sink", "7")], 4004.0)
    # The sink camera has no door rule: its own pass through the door check must not wipe the hands it posted.
    door_loop()[0]._doors({**CAMERA, "id": "cam-wash-swap", "rules": []}, FRAME, [], 4004.0)
    tracks = loop._doors(camera, FRAME, [person(HALLWAY, "7"), person(AT_SINK, "9")], 4004.0)
    assert {track["bbox_norm"]: track["track_id"] for track in tracks} == {HALLWAY: "9", AT_SINK: "7"}
    run(loop, camera, [(4004.2, 1.0, {"7": AT_OTHER, "9": AT_SINK})])
    assert loop.doors.standing(4005.0) == [("7", "Sink", 4000.0)]
    # The washer's new id is found a second before the old one walks off.
    loop, api, ledger = door_loop()
    run(loop, camera, [(6000.0, 4.0, {"7": AT_SINK}), (6004.0, 1.0, {"7": AT_SINK, "9": AT_SINK})])
    TAPS.wash("cam-wash-swap", "f-1", [("Sink", "7")], 6005.0)
    tracks = loop._doors(camera, FRAME, [person(HALLWAY, "7"), person(AT_SINK, "9")], 6005.0)
    assert {track["bbox_norm"]: track["track_id"] for track in tracks} == {HALLWAY: "9", AT_SINK: "7"}
    assert loop.doors.standing(6005.0) == [("7", "Sink", 6000.0)]
    # With no hands in the sink the washer left: one stepping up as they go keeps their own number.
    loop, api, ledger = door_loop()
    run(loop, camera, [(5000.0, 4.0, {"7": AT_SINK})])
    TAPS.wash("cam-wash-swap", "f-1", [], 5004.0)
    tracks = loop._doors(camera, FRAME, [person(HALLWAY, "7"), person(AT_SINK, "9")], 5004.0)
    assert {track["bbox_norm"]: track["track_id"] for track in tracks} == {HALLWAY: "7", AT_SINK: "9"}
    # The washer's id slid onto the passer and was lost before the washer was found again: the hands keep the number.
    loop, api, ledger = door_loop()
    run(loop, camera, [(7000.0, 4.0, {"7": AT_SINK}), (7004.0, 3.0, {"7": HALLWAY})])
    TAPS.wash("cam-wash-swap", "f-1", [("Sink", "7")], 7008.0)
    tracks = loop._doors(camera, FRAME, [person(AT_SINK, "9")], 7008.0)
    assert [track["track_id"] for track in tracks] == ["7"]
    assert loop.doors.standing(7008.0) == [("7", "Sink", 7000.0)]
    # Hands still numbered as one who is at the tap: the one stepping up beside them keeps their own number.
    loop, api, ledger = door_loop()
    run(loop, camera, [(8000.0, 4.0, {"7": AT_SINK})])
    TAPS.wash("cam-wash-swap", "f-1", [("Sink", "7")], 8004.0)
    tracks = loop._doors(camera, FRAME, [person(AT_SINK, "7"), person(AT_SINK, "9")], 8004.0)
    assert [track["track_id"] for track in tracks] == ["7", "9"]
    # The washer is found again a second after their id walked off: hands still numbered 7 are in the sink.
    loop, api, ledger = door_loop()
    run(loop, camera, [(9000.0, 4.0, {"7": AT_SINK}), (9004.0, 1.0, {"7": HALLWAY})])
    TAPS.wash("cam-wash-swap", "f-1", [("Sink", "7")], 9005.0)
    tracks = loop._doors(camera, FRAME, [person(HALLWAY, "7"), person(AT_SINK, "9")], 9005.0)
    assert {track["bbox_norm"]: track["track_id"] for track in tracks} == {HALLWAY: "9", AT_SINK: "7"}
    assert loop.doors.standing(9005.0) == [("7", "Sink", 9000.0)]
    # A second passer takes the washer's id again, the washer found a second later: still 7.
    run(loop, camera, [(9005.2, 1.0, {"7": HALLWAY, "9": HALLWAY})])
    TAPS.wash("cam-wash-swap", "f-1", [("Sink", "7")], 9006.2)
    tracks = loop._doors(camera, FRAME, [person(HALLWAY, "9"), person(AT_SINK, "11")], 9006.2)
    assert {track["bbox_norm"]: track["track_id"] for track in tracks if track["bbox_norm"] == AT_SINK} == {AT_SINK: "7"}
    assert loop.doors.standing(9006.2) == [("7", "Sink", 9000.0)]
    TAPS.hands.pop("cam-wash-swap", None)


def test_the_washer_keeps_their_number_at_the_sink_while_hidden_or_joined_by_someone():
    board = TapBoard()
    board.post("cam-door", "f-1", [("8", "Tap 1", 1000.0)], False, 1010.0, [("7", "Tap 1", 1005.0)])
    assert board.who("f-1", "Tap 1", 1010.0) == "8"
    assert board.who("f-1", "Tap 1", 1010.0, keep="7") == "7"
    assert board.who("f-1", "Tap 1", 1010.0, keep="6") == "8"
    assert board.who("f-1", "Tap 2", 1010.0, keep="7") is None


def test_a_crossing_takes_the_wash_tagged_with_its_number_and_never_one_tagged_with_another():
    ledger = WashLedger()
    ledger.publish(WashRecord("f-1", "cam-wash", "w-1", 995.0, station="Sink", started_at=990.0, person="8"))
    ledger.publish(WashRecord("f-1", "cam-wash", "w-2", 996.0, ["palms"], station="Sink", started_at=992.0, person="7"))
    stays = [Stay("Sink", 989.0, 997.0)]
    # Stood at the tap through both washes: the number on the hands decides, not the overlap.
    assert ledger.take("f-1", 1000.0, 30.0, stays, person="7").wash_id == "w-2"
    assert ledger.take("f-1", 1000.0, 30.0, stays, person="9") is None
    assert ledger.take("f-1", 1000.0, 30.0, stays, person="8").wash_id == "w-1"
    # A wash not tagged is matched by the time at the tap as before.
    ledger.publish(WashRecord("f-1", "cam-wash", "w-3", 997.0, station="Sink", started_at=993.0))
    assert ledger.take("f-1", 1000.0, 30.0, stays, person="9").wash_id == "w-3"


def test_a_wash_tagged_with_their_number_counts_even_if_the_door_camera_missed_them_at_the_sink():
    loop, api, ledger = door_loop()
    camera = {**CAMERA, "zones": [CLEAN, OTHER, SINK]}
    ledger.publish(WashRecord("f-1", "cam-wash", "w-1", 999.5, station="Sink", started_at=995.0, person="7"))
    walk(loop, HALLWAY, 999.0, 1.0, camera)
    tracks = walk(loop, AT_CLEAN, 1000.0, 5.0, camera)
    assert api.opened == [] and ledger.records[0].taken
    assert tracks[0]["checks"][-1] == {"item": "door", "text": "Washed, Clean area door", "state": "ok"}


def test_one_who_went_in_is_followed_no_more_and_their_id_on_someone_else_gets_a_new_number():
    """The man who walked into the clean area and back out took his id to a washer: no mark, a new number for them."""
    loop, api, ledger = door_loop()
    camera = {**CAMERA, "zones": [CLEAN, OTHER, SINK]}
    run(loop, camera, [(999.0, 1.0, {"7": HALLWAY}), (1000.0, 4.0, {"7": AT_CLEAN})])
    assert [incident["track_id"] for incident in api.opened] == ["7"]
    tracks = loop._doors(camera, FRAME, [person(AT_CLEAN, "7")], 1004.0)
    assert tracks[0]["checks"][-1]["text"] == "Entered without washing"
    # Out of every door again: the mark goes, and the tracker's 7 gets a plain number of its own.
    run(loop, camera, [(1004.2, 1.2, {"7": HALLWAY})])
    tracks = loop._doors(camera, FRAME, [person(AT_SINK, "7")], 1005.4)
    new = tracks[0]["track_id"]
    assert new.isdigit() and new != "7" and tracks[0]["checks"] == []
    run(loop, camera, [(1005.6, 6.0, {"7": AT_SINK})])
    assert loop.doors.standing(1011.6)[0][0] == new
    # Their own wash, tagged with that number at the sink, is theirs through the clean area door.
    ledger.publish(WashRecord("f-1", "cam-wash", "w-1", 1011.0, station="Sink", started_at=1006.0, person=new))
    run(loop, camera, [(1011.6, 1.0, {"7": HALLWAY}), (1012.6, 5.0, {"7": AT_CLEAN})])
    assert [incident["track_id"] for incident in api.opened] == ["7"] and ledger.records[0].taken
    assert loop.doors.results[new]["text"] == "Washed, Clean area door"


def test_the_recording_shows_a_violation_from_before_the_door_until_they_are_through_it():
    loop, api, ledger = door_loop()
    tracks = walk(loop, HALLWAY, 999.0, 1.0)
    early = [{**track, "checks": []} for track in tracks]
    at_door = walk(loop, AT_CLEAN, 1000.0, 1.0)
    assert any(check["text"].endswith("checking wash") for check in at_door[0]["checks"])
    walk(loop, AT_CLEAN, 1001.0, 5.0)
    assert [incident["track_id"] for incident in api.opened] == ["7"]
    assert [check["text"] for check in loop._settled(early, 999.5)[0]["checks"] if check["item"] == "door"] == ["Entered without washing"]
    # Going through the door: the verdict in place of "checking", as long as their feet are in it.
    assert loop.verdicts["7"][2] < loop.verdicts["7"][3] - 0.1
    assert [check["text"] for check in loop._settled(at_door, loop.verdicts["7"][3] - 0.1)[0]["checks"] if check["item"] == "door"] == ["Entered without washing"]
    # Frames after the verdict were drawn with it already.
    assert loop._settled(early, 2000.0) == early
    # The incident raised on them gets the clip of these frames.
    assert loop.incident_of == {"7": "inc-1"}


def test_one_coming_back_out_of_the_door_shows_no_verdict_from_their_first_step_out():
    loop, api, ledger = door_loop()
    camera = {**CAMERA, "zones": [CLEAN, OTHER, SINK]}
    run(loop, camera, [(999.0, 1.0, {"7": HALLWAY}), (1000.0, 4.0, {"7": AT_CLEAN})])
    assert loop._doors(camera, FRAME, [person(AT_CLEAN, "7")], 1004.0)[0]["checks"][-1]["text"] == "Entered without washing"
    tracks = loop._doors(camera, FRAME, [person(HALLWAY, "7")], 1004.2)
    assert [check for check in tracks[0]["checks"] if check["item"] == "door"] == []


def test_the_recording_shows_a_new_number_s_verdict_only_from_the_sink_not_on_whoever_had_it_coming_out():
    loop, api, ledger = door_loop()
    camera = {**CAMERA, "zones": [CLEAN, OTHER, SINK]}
    run(loop, camera, [(999.0, 1.0, {"7": HALLWAY}), (1000.0, 4.0, {"7": AT_CLEAN}), (1004.2, 1.2, {"7": HALLWAY})])
    coming_out = loop._doors(camera, FRAME, [person(HALLWAY, "7")], 1005.4)
    new = coming_out[0]["track_id"]
    run(loop, camera, [(1005.6, 6.0, {"7": AT_SINK}), (1011.6, 1.0, {"7": HALLWAY}), (1012.6, 5.0, {"7": AT_CLEAN})])
    assert loop.verdicts[new][0]["text"] == "Entered without washing"
    assert [check for check in loop._settled(coming_out, 1005.4)[0]["checks"] if check["item"] == "door"] == []
    walking = [{**coming_out[0], "checks": []}]
    assert [check["text"] for check in loop._settled(walking, 1011.8)[0]["checks"]] == ["Entered without washing"]


def test_the_recording_drops_checking_from_one_who_stepped_back_out_of_the_door():
    loop, api, ledger = door_loop()
    walk(loop, HALLWAY, 999.0, 1.0)
    at_door = walk(loop, AT_CLEAN, 1000.0, 1.0)
    assert any(check["text"].endswith("checking wash") for check in at_door[0]["checks"])
    walk(loop, HALLWAY, 1001.0, 5.0)
    assert api.opened == []
    assert [check for check in loop._settled(at_door, 1000.8)[0]["checks"] if check["item"] == "door"] == []
