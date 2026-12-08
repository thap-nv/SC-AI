import logging
import threading
import time
from pathlib import Path

import cv2
import numpy as np

from app.drawing import synthetic_frame

log = logging.getLogger("worker.source")


def fit(frame, width: int, height: int):
    """The frame scaled to fit width x height with its shape kept, centred on black.

    A 16:9 source fills it exactly. A portrait phone video stretched to 16:9 came out three times
    too wide, and the hand-wash model found no hands in it at all; padded, it found them in 42 of 198 reads.
    """
    gain = min(width / frame.shape[1], height / frame.shape[0])
    size = (max(1, round(frame.shape[1] * gain)), max(1, round(frame.shape[0] * gain)))
    if size == (width, height):
        return cv2.resize(frame, size)
    canvas = np.zeros((height, width, 3), dtype=frame.dtype)
    left, top = (width - size[0]) // 2, (height - size[1]) // 2
    canvas[top : top + size[1], left : left + size[0]] = cv2.resize(frame, size)
    return canvas


class LoopClock:
    """The clock the uploaded videos of one factory play on, so they start over together.

    Clips filmed at the same time by two cameras are of different lengths: the sample sink clip runs
    64.3 s, the door clip 59.1 s. Each looping on its own, the two videos drifted 5 s further apart every
    round and the door camera judged people against washes from another round. Now the first clip to end
    starts every clip of the factory over, so all of them play only the time every camera filmed.
    Thread safe: every camera has its own thread.
    """

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.started = time.monotonic()
        self.round = 0
        self.members: set[str] = set()

    def join(self, camera_id: str) -> tuple[float, int]:
        """The clock's start and round. The first clip in starts the clock; later ones join it where it is."""
        with self.lock:
            if not self.members:
                self.started = time.monotonic()
                self.round += 1
            self.members.add(camera_id)
            return self.started, self.round

    def leave(self, camera_id: str) -> None:
        with self.lock:
            self.members.discard(camera_id)

    def now(self) -> tuple[float, int]:
        with self.lock:
            return self.started, self.round

    def restart(self, seen_round: int) -> tuple[float, int]:
        """Starts every clip over, unless another clip already did in this round."""
        with self.lock:
            if self.round == seen_round:
                self.started = time.monotonic()
                self.round += 1
            return self.started, self.round


CLOCKS: dict[str, LoopClock] = {}
CLOCKS_LOCK = threading.Lock()


def loop_clock(factory_id: str) -> LoopClock:
    with CLOCKS_LOCK:
        return CLOCKS.setdefault(factory_id, LoopClock())


class FrameSource:
    def __init__(self, camera_id: str, loop: bool = True):
        self.camera_id = camera_id
        # Whether an uploaded video starts over at its end. Played once, it then reads as offline until another
        # video is set or the worker restarts.
        self.loop = loop
        self.ended_key: str | None = None
        # Set when an uploaded video played once ends, until take_ended() reads it.
        self.ended = False
        self.capture = None
        self.kind = None
        self.key = None
        # Set when an uploaded video starts over, until take_rewound() reads it.
        self.rewound = False
        # The factory's loop clock an uploaded video plays on, and the round of it this video is in.
        self.clock: LoopClock | None = None
        self.round = 0
        self._restart_clock()

    def take_ended(self) -> bool:
        ended, self.ended = self.ended, False
        return ended

    def take_rewound(self) -> bool:
        rewound, self.rewound = self.rewound, False
        return rewound

    def close(self) -> None:
        if self.clock is not None:
            self.clock.leave(self.camera_id)
            self.clock = None
        if self.capture is not None:
            self.capture.release()
        self.capture = None
        self.kind = None
        self.key = None

    def read(self, camera: dict, store, settings) -> tuple[object | None, str]:
        stream_type = (camera.get("stream_type") or "").upper()
        stream_url = camera.get("stream_url") or ""
        frame = None
        try:
            if stream_type == "RTSP" and stream_url:
                frame = self._read_rtsp(stream_url)
            elif stream_type == "FILE" and stream_url:
                frame = self._read_file(stream_url, store, camera.get("factory_id"))
        except Exception:
            log.warning("camera source failed", extra={"camera_id": self.camera_id})
            self.close()
            frame = None
        if frame is None:
            if settings.ai_mode.upper() == "DEMO":
                return synthetic_frame(settings.frame_width, settings.frame_height, camera.get("name") or camera.get("code") or "Camera"), "synthetic"
            return None, "offline"
        return fit(frame, settings.frame_width, settings.frame_height), "video"

    def _read_rtsp(self, url: str):
        if self.kind != "rtsp" or self.key != url or self.capture is None or not self.capture.isOpened():
            self.close()
            self.capture = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
            try:
                self.capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            except Exception:
                pass
            self.kind = "rtsp"
            self.key = url
        if self.capture is None or not self.capture.isOpened():
            self.close()
            return None
        ok, frame = self.capture.read()
        if not ok:
            self.close()
            return None
        return frame

    def _read_file(self, object_key: str, store, factory_id: str | None = None):
        if object_key == self.ended_key:
            return None
        local = Path("/tmp/safety-videos") / f"{self.camera_id}.mp4"
        if self.kind != "file" or self.key != object_key or self.capture is None or not self.capture.isOpened():
            self.close()
            store.download(object_key, local)
            self.capture = cv2.VideoCapture(str(local))
            self.kind = "file"
            self.key = object_key
            self._restart_clock()
            if factory_id:
                self.clock = loop_clock(factory_id)
                self.started, self.round = self.clock.join(self.camera_id)
            log.info("opened uploaded video", extra={"camera_id": self.camera_id})
        if self.capture is None or not self.capture.isOpened():
            log.warning("uploaded video could not be opened", extra={"camera_id": self.camera_id})
            self.close()
            return None
        if self.clock is not None and self.clock.now()[1] != self.round:
            # Another clip of the factory ended: start over with it.
            self._rewind(*self.clock.now())
        frame = self._frame_due()
        if frame is None and not self.loop:
            log.info("uploaded video ended", extra={"camera_id": self.camera_id})
            self.ended_key = object_key
            self.ended = True
            self.close()
            return None
        if frame is None:
            self._rewind(*(self.clock.restart(self.round) if self.clock is not None else (time.monotonic(), 0)))
            frame = self._frame_due()
        if frame is None:
            self.close()
            return None
        return frame

    def _rewind(self, started: float, round_: int) -> None:
        self.capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
        self._restart_clock()
        self.started, self.round = started, round_
        self.rewound = True

    def _restart_clock(self) -> None:
        self.started = time.monotonic()
        self.position = 0
        self.last = None

    def _frame_due(self):
        """The frame a live camera would show now, so the video plays at its own speed like a real camera.

        Read one frame per step, a 30 fps video played at the loop's 16 fps, about half speed, and every
        rule saw actions last twice as long: a rushed hand wash passed the per-step minimum. Frames the
        loop was too slow for are skipped; a loop faster than the video gets the same frame again.
        After a stall of more than 2 s the video carries on from where it was instead of racing ahead,
        unless it plays on a factory's loop clock: then it jumps to where the clock is, to stay in step with
        the other cameras.
        """
        fps = self.capture.get(cv2.CAP_PROP_FPS) or 0.0
        if fps > 0:
            due = int((time.monotonic() - self.started) * fps + 1e-6)
            if due - self.position > 2 * fps:
                if self.clock is not None:
                    self.capture.set(cv2.CAP_PROP_POS_FRAMES, due)
                    self.position = due
                else:
                    self.started = time.monotonic() - self.position / fps
                    due = self.position
            if due < self.position and self.last is not None:
                return self.last
            while self.position < due and self.capture.grab():
                self.position += 1
        ok, frame = self.capture.read()
        if not ok:
            return None
        self.position += 1
        self.last = frame
        return frame
