import shutil
import subprocess
import time

import numpy as np
import pytest

from app import recorder
from app.recorder import Recorder, segment_end, segment_key


class Store:
    def __init__(self, keys=()):
        self.objects = {key: b"" for key in keys}

    def put_bytes(self, key, data, content_type):
        self.objects[key] = data

    def list_keys(self, prefix):
        return [key for key in self.objects if key.startswith(prefix)]

    def remove(self, key):
        del self.objects[key]


def test_a_segment_key_holds_its_first_and_last_frame_times():
    key = segment_key("cam-1", 1700000000.25, 1700000059.8)
    assert key == "recordings/cam-1/1700000000250_1700000059800.mp4"
    assert segment_end(key) == 1700000059.8
    assert segment_end("recordings/cam-1/notes.txt") is None


def test_segments_past_the_keep_time_are_deleted_and_newer_ones_kept():
    now = time.time()
    old, fresh, other = segment_key("cam-1", now - 90000, now - 89940), segment_key("cam-1", now - 3600, now - 3540), segment_key("cam-2", now - 90000, now - 89940)
    store = Store([old, fresh, other, "recordings/cam-1/odd.mp4"])
    Recorder("cam-1", store, 60, 24, 960)._prune()
    assert sorted(store.objects) == sorted([fresh, other, "recordings/cam-1/odd.mp4"])


def test_without_ffmpeg_recording_turns_itself_off(monkeypatch):
    calls = []

    def missing(*args, **kwargs):
        calls.append(args)
        raise FileNotFoundError("ffmpeg")

    monkeypatch.setattr(recorder.subprocess, "Popen", missing)
    rec = Recorder("cam-1", Store(), 60, 24, 960)
    frame = np.zeros((720, 1280, 3), np.uint8)
    rec.add(frame, 100.0)
    rec.add(frame, 100.2)
    assert len(calls) == 1 and rec.off


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg is not installed")
def test_frames_become_segments_cut_by_length_and_uploaded(tmp_path):
    store = Store()
    rec = Recorder("cam-1", store, 0.9, 24, 320)
    rec.folder = tmp_path
    frame = np.zeros((360, 640, 3), np.uint8)
    start = time.time()
    for index in range(8):
        frame[:] = index * 30
        rec.add(frame, start + index * 0.2)
        time.sleep(0.2)
    rec.finish()
    deadline = time.time() + 30
    while len(store.objects) < 2 and time.time() < deadline:
        time.sleep(0.1)
    keys = sorted(store.objects)
    assert len(keys) == 2
    assert keys[0] == segment_key("cam-1", start, start + 4 * 0.2)
    assert keys[1] == segment_key("cam-1", start + 5 * 0.2, start + 7 * 0.2)
    path = tmp_path / "check.mp4"
    path.write_bytes(store.objects[keys[0]])
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    assert probe.stdout.strip() == "h264,320,180"
