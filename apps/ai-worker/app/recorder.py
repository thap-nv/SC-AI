"""Records what each camera worker saw, overlay included, as short H.264 segments for the replay screen.

Frames go to ffmpeg as they are processed, stamped with the wall clock, so the video keeps real time even when
frames are dropped. A segment is uploaded as recordings/{camera_id}/{start_ms}_{end_ms}.mp4, the times of its
first and last frame, so two cameras on any workers line up by those times. Segments older than the keep time
are deleted by the camera's own worker.
"""
import logging
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import cv2

log = logging.getLogger("worker.recorder")

PREFIX = "recordings"
PRUNE_EVERY_S = 600.0


def segment_key(camera_id: str, started_at: float, ended_at: float) -> str:
    return f"{PREFIX}/{camera_id}/{int(started_at * 1000)}_{int(ended_at * 1000)}.mp4"


def segment_end(key: str) -> float | None:
    """When the segment's last frame was seen, from its key. None for a key that is not a segment."""
    try:
        return int(key.rsplit("/", 1)[-1].removesuffix(".mp4").split("_")[1]) / 1000.0
    except (IndexError, ValueError):
        return None


class Recorder:
    def __init__(self, camera_id: str, store, segment_s: float, keep_hours: float, width: int):
        self.camera_id = camera_id
        self.store = store
        self.segment_s = segment_s
        self.keep_s = keep_hours * 3600.0
        self.width = width
        self.process: subprocess.Popen | None = None
        self.path: Path | None = None
        self.size: tuple[int, int] | None = None
        self.started_at = 0.0
        self.last_at = 0.0
        self.pruned_at = float("-inf")
        # Set when ffmpeg is missing, so a worker without it stops trying on every frame.
        self.off = False
        self.folder = Path(tempfile.gettempdir()) / "safety-recordings" / camera_id

    def add(self, frame, at: float) -> None:
        if self.off:
            return
        height, width = frame.shape[:2]
        if width > self.width:
            frame = cv2.resize(frame, (self.width, round(height * self.width / width / 2) * 2), interpolation=cv2.INTER_AREA)
        size = (frame.shape[1], frame.shape[0])
        if self.process is not None and (size != self.size or at - self.started_at >= self.segment_s):
            self.finish()
        if self.process is None and not self._start(size, at):
            return
        try:
            self.process.stdin.write(frame.tobytes())
            self.last_at = at
        except (BrokenPipeError, OSError):
            log.warning("recording stopped: ffmpeg exited", extra={"camera_id": self.camera_id})
            self._drop()
        if time.monotonic() - self.pruned_at >= PRUNE_EVERY_S:
            self.pruned_at = time.monotonic()
            threading.Thread(target=self._prune, daemon=True).start()

    def finish(self) -> None:
        """Closes the open segment and uploads it in the background. A camera going offline ends one too."""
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
            "-use_wallclock_as_timestamps", "1",
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{size[0]}x{size[1]}", "-i", "-",
            "-fps_mode", "vfr", "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", "-pix_fmt", "yuv420p",
            "-threads", "1", "-movflags", "+faststart", str(self.path),
        ]
        try:
            self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        except OSError:
            log.warning("recording off: ffmpeg not found", extra={"camera_id": self.camera_id})
            self.process, self.path, self.off = None, None, True
            return False
        self.size, self.started_at, self.last_at = size, at, at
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
            self.store.put_bytes(segment_key(self.camera_id, started_at, ended_at), path.read_bytes(), "video/mp4")
        except Exception:
            log.warning("recording upload failed", exc_info=True, extra={"camera_id": self.camera_id})
            process.kill()
        finally:
            path.unlink(missing_ok=True)

    def _prune(self) -> None:
        cutoff = time.time() - self.keep_s
        try:
            old = [key for key in self.store.list_keys(f"{PREFIX}/{self.camera_id}/") if (segment_end(key) or cutoff) < cutoff]
            for key in old:
                self.store.remove(key)
        except Exception:
            log.warning("recording cleanup failed", extra={"camera_id": self.camera_id})
