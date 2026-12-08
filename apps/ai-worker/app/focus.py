"""A clip of each door violation for its incident: the whole way from the sink, or from where the person was first
seen, through the door, with everyone else blurred so the one at fault is all there is to follow.

It is cut from the replay frames, drawn once they have waited the recording delay, so by then the verdict is known
and the clip starts well before the door. A clip ends once its person has not been seen for END_GAP_S; it is
encoded and uploaded as incidents/{incident_id}/clip.mp4 in the background, then attached to the incident.
"""
import logging
from collections.abc import Callable

import cv2
import numpy as np

from app.drawing import annotate
from app.recorder import Recorder

log = logging.getLogger("worker.focus")

END_GAP_S = 3.0
# Room kept sharp around the person, as a share of their box.
PAD = 0.15
WIDTH = 960


def focus(image: np.ndarray, track: dict) -> np.ndarray:
    """The frame blurred past recognising anyone, but for the person of track, drawn with their box and label."""
    height, width = image.shape[:2]
    small = cv2.resize(image, (max(1, width // 24), max(1, height // 24)), interpolation=cv2.INTER_AREA)
    canvas = cv2.GaussianBlur(cv2.resize(small, (width, height), interpolation=cv2.INTER_LINEAR), (0, 0), 3)
    x1, y1, x2, y2 = [int(v) for v in track.get("draw_box") or track["bbox_xyxy"]]
    pad_x, pad_y = int((x2 - x1) * PAD), int((y2 - y1) * PAD)
    x1, y1, x2, y2 = max(0, x1 - pad_x), max(0, y1 - pad_y), min(width, x2 + pad_x), min(height, y2 + pad_y)
    canvas[y1:y2, x1:x2] = image[y1:y2, x1:x2]
    return annotate(canvas, [], [track])


class Clip(Recorder):
    """One incident's clip: a single video, uploaded under the incident and attached to it."""

    def __init__(self, incident_id: str, store, done: Callable[[str, str], None]):
        super().__init__(f"incident-{incident_id}", store, float("inf"), 0, WIDTH)
        self.incident_id = incident_id
        self.done = done
        self.seen_at = float("-inf")

    def _key(self, started_at: float, ended_at: float) -> str:
        return f"incidents/{self.incident_id}/clip.mp4"

    def _uploaded(self, key: str) -> None:
        try:
            self.done(self.incident_id, key)
        except Exception:
            log.warning("clip could not be attached", exc_info=True, extra={"incident_id": self.incident_id})

    def _prune(self) -> None:
        pass


class FocusClips:
    def __init__(self, store, attach: Callable[[str, str], None]):
        self.store = store
        self.attach = attach
        self.clips: dict[str, Clip] = {}

    def add(self, image: np.ndarray, at: float, tracks: list[dict], incidents: dict[str, str]) -> None:
        """A replay frame seen at at, with its tracks as drawn. incidents: track id -> the incident raised on them.
        Each one shown in violation with an incident of their own adds a frame to that incident's clip."""
        for track in tracks:
            incident_id = incidents.get(track["track_id"])
            if incident_id is None or not any(check.get("item") == "door" and check.get("state") == "violation" for check in track.get("checks") or []):
                continue
            clip = self.clips.get(incident_id)
            if clip is None:
                clip = self.clips[incident_id] = Clip(incident_id, self.store, self.attach)
            clip.add(focus(image, track), at)
            clip.seen_at = at
        for incident_id, clip in list(self.clips.items()):
            if at - clip.seen_at > END_GAP_S:
                self.clips.pop(incident_id).finish()

    def finish(self) -> None:
        for clip in self.clips.values():
            clip.finish()
        self.clips.clear()
