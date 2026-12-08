"""Records what each camera worker saw, overlay included, as short H.264 segments for the replay screen.

A frame waits delay_s before it is drawn and written, so the overlay can show what was only found out later: a
person who goes through a door without a proper wash is red in every frame of the stretch before that door, not
just from the door on. Frames go to ffmpeg at a fixed rate, each one repeated or dropped by when it was seen, so
the video keeps real time even when frames are dropped or come out of the wait all at once. A segment is uploaded as recordings/{camera_id}/{start_ms}_{end_ms}.mp4, the times of its
first and last frame, so two cameras on any workers line up by those times. Segments older than the keep time
are deleted by the camera's own worker.
"""
import logging
import subprocess
import tempfile
import threading
import time
from collections import deque
from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np

log = logging.getLogger("worker.recorder")

PREFIX = "recordings"
PRUNE_EVERY_S = 600.0
# Frames a second in the video. Each processed frame fills the slots from when it was seen to the next one.
RATE = 10
# Longer without a frame and the segment ends; the next one starts with the next frame.
BREAK_S = 5.0


def segment_key(camera_id: str, started_at: float, ended_at: float) -> str:
    return f"{PREFIX}/{camera_id}/{int(started_at * 1000)}_{int(ended_at * 1000)}.mp4"


def segment_end(key: str) -> float | None:
    """When the segment's last frame was seen, from its key. None for a key that is not a segment."""
    try:
        return int(key.rsplit("/", 1)[-1].removesuffix(".mp4").split("_")[1]) / 1000.0
    except (IndexError, ValueError):
        return None


class Recorder:
    def __init__(self, camera_id: str, store, segment_s: float, keep_hours: float, width: int, delay_s: float = 0.0):
        self.camera_id = camera_id
        self.store = store
        self.segment_s = segment_s
        self.keep_s = keep_hours * 3600.0
        self.width = width
        self.delay_s = delay_s
        # Frames still waiting to be drawn: (seen at, JPEG of the frame, what draws the overlay on it).
        self.waiting: deque[tuple[float, np.ndarray, Callable]] = deque()
        self.written = 0
        self.process: subprocess.Popen | None = None
        self.path: Path | None = None
        self.size: tuple[int, int] | None = None
        self.started_at = 0.0
        self.last_at = 0.0
        self.pruned_at = float("-inf")
        # Set when ffmpeg is missing, so a worker without it stops trying on every frame.
        self.off = False
        self.folder = Path(tempfile.gettempdir()) / "safety-recordings" / camera_id

    def add(self, frame, at: float, draw: Callable | None = None) -> None:
        """draw, if given, puts the overlay on the frame once it has waited, with all that is known by then."""
        if self.off:
            return
        if draw is None or self.delay_s <= 0:
            self._write(frame if draw is None else draw(frame), at)
        else:
            ok, encoded = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
            if ok:
                self.waiting.append((at, encoded, draw))
            while self.waiting and at - self.waiting[0][0] >= self.delay_s and not self.off:
                self._release()
        if time.monotonic() - self.pruned_at >= PRUNE_EVERY_S:
            self.pruned_at = time.monotonic()
            threading.Thread(target=self._prune, daemon=True).start()

    def finish(self) -> None:
        """Writes the frames still waiting, then closes the open segment and uploads it in the background. A camera
        going offline ends one too."""
        while self.waiting and not self.off:
            self._release()
        self.waiting.clear()
        self._close()

    def _release(self) -> None:
        at, encoded, draw = self.waiting.popleft()
        self._write(draw(cv2.imdecode(encoded, cv2.IMREAD_COLOR)), at)

    def _write(self, frame, at: float) -> None:
        height, width = frame.shape[:2]
        if width > self.width:
            frame = cv2.resize(frame, (self.width, round(height * self.width / width / 2) * 2), interpolation=cv2.INTER_AREA)
        size = (frame.shape[1], frame.shape[0])
        if self.process is not None and (size != self.size or at - self.started_at >= self.segment_s or at - self.last_at > BREAK_S):
            self._close()
        if self.process is None and not self._start(size, at):
            return
        # The slots up to this frame's time; none when an earlier frame already filled them.
        copies = round((at - self.started_at) * RATE) + 1 - self.written
        if copies <= 0:
            return
        try:
            data = frame.tobytes()
            for _ in range(copies):
                self.process.stdin.write(data)
            self.written += copies
            self.last_at = at
        except (BrokenPipeError, OSError):
            log.warning("recording stopped: ffmpeg exited", extra={"camera_id": self.camera_id})
            self._drop()

    def _close(self) -> None:
        if self.process is None:
            return
        process, path, started_at, ended_at = self.process, self.path, self.started_at, self.last_at
        self.process, self.path = None, None
        threading.Thread(target=self._upload, args=(process, path, started_at, ended_at), daemon=True).start()

    def _start(self, size: tuple[int, int], at: float) -> bool:
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path = self.folder / f"{int(at * 1000)}.mp4"
        command = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{size[0]}x{size[1]}", "-framerate", str(RATE), "-i", "-",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", "-pix_fmt", "yuv420p",
            "-threads", "1", "-movflags", "+faststart", str(self.path),
        ]
        try:
            self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        except OSError:
            log.warning("recording off: ffmpeg not found", extra={"camera_id": self.camera_id})
            self.process, self.path, self.off = None, None, True
            return False
        self.size, self.started_at, self.last_at, self.written = size, at, at, 0
        return True

    def _drop(self) -> None:
        process, path = self.process, self.path
        self.process, self.path = None, None
        if process is not None:
            process.kill()
        if path is not None:
            path.unlink(missing_ok=True)

    def _upload(self, process: subprocess.Popen, path: Path, started_at: float, ended_at: float) -> None:
        try:
            process.stdin.close()
            error = process.stderr.read()
            process.wait(timeout=120)
            if process.returncode != 0 or not path.exists() or ended_at <= started_at:
                if process.returncode != 0:
                    log.warning("recording segment failed: %s", error.decode(errors="replace")[-300:], extra={"camera_id": self.camera_id})
                return
            key = self._key(started_at, ended_at)
            self.store.put_bytes(key, path.read_bytes(), "video/mp4")
            self._uploaded(key)
        except Exception:
            log.warning("recording upload failed", exc_info=True, extra={"camera_id": self.camera_id})
            process.kill()
        finally:
            path.unlink(missing_ok=True)

    def _key(self, started_at: float, ended_at: float) -> str:
        return segment_key(self.camera_id, started_at, ended_at)

    def _uploaded(self, key: str) -> None:
        pass

    def _prune(self) -> None:
        cutoff = time.time() - self.keep_s
        try:
            old = [key for key in self.store.list_keys(f"{PREFIX}/{self.camera_id}/") if (segment_end(key) or cutoff) < cutoff]
            for key in old:
                self.store.remove(key)
        except Exception:
            log.warning("recording cleanup failed", extra={"camera_id": self.camera_id})
