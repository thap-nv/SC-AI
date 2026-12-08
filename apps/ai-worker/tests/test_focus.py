import numpy as np

from app import focus as focus_module
from app.focus import FocusClips, focus

VIOLATION = {"item": "door", "text": "Entered without washing", "state": "violation"}


def track(track_id, box, checks=()):
    return {"track_id": track_id, "class_name": "person", "confidence": 0.9, "bbox_xyxy": list(box), "checks": list(checks)}


def test_everyone_but_the_person_at_fault_is_blurred():
    rng = np.random.default_rng(0)
    image = rng.integers(0, 255, (360, 640, 3), dtype=np.uint8)
    out = focus(image, track("7", (100, 100, 200, 300), [VIOLATION]))
    # Inside the box, away from its outline and label, the frame is as it was; far from it, smoothed out.
    assert np.array_equal(out[180:240, 130:170], image[180:240, 130:170])
    assert out[20:80, 400:600].std() < image[20:80, 400:600].std() / 4


class FakeClip:
    made: list["FakeClip"] = []

    def __init__(self, incident_id, store, done):
        self.incident_id, self.done, self.frames, self.finished = incident_id, done, [], False
        self.seen_at = float("-inf")
        FakeClip.made.append(self)

    def add(self, frame, at):
        self.frames.append(at)

    def finish(self):
        self.finished = True
        self.done(self.incident_id, f"incidents/{self.incident_id}/clip.mp4")


def test_a_clip_follows_the_one_in_violation_and_ends_once_they_are_gone(monkeypatch):
    FakeClip.made = []
    monkeypatch.setattr(focus_module, "Clip", FakeClip)
    attached = []
    clips = FocusClips(None, lambda incident_id, key: attached.append((incident_id, key)))
    image = np.zeros((360, 640, 3), np.uint8)
    incidents = {"7": "inc-1", "8": "inc-2"}
    bystander = track("9", (300, 100, 400, 300))
    for tick in range(10):
        # 8 has an incident but is not shown in violation on these frames: no clip for them.
        clips.add(image, 100.0 + tick * 0.1, [track("7", (100, 100, 200, 300), [VIOLATION]), track("8", (400, 100, 500, 300)), bystander], incidents)
    assert [clip.incident_id for clip in FakeClip.made] == ["inc-1"] and len(FakeClip.made[0].frames) == 10
    clips.add(image, 102.0, [bystander], incidents)
    assert attached == []
    clips.add(image, 104.0, [bystander], incidents)
    assert FakeClip.made[0].finished and attached == [("inc-1", "incidents/inc-1/clip.mp4")] and clips.clips == {}
