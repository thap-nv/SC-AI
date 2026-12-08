import numpy as np

from app import sources
from app.sources import FrameSource, LoopClock, fit


class _Video:
    """A 30 fps clip of 90 frames whose pixels hold the frame number."""

    def __init__(self):
        self.next = 0

    def get(self, prop):
        return 30.0

    def grab(self):
        if self.next >= 90:
            return False
        self.next += 1
        return True

    def read(self):
        if self.next >= 90:
            return False, None
        frame = np.full((2, 2, 3), self.next, dtype=np.uint8)
        self.next += 1
        return True, frame


def _source_at(clock: list[float], monkeypatch) -> FrameSource:
    monkeypatch.setattr(sources.time, "monotonic", lambda: clock[0])
    source = FrameSource("cam")
    source.capture = _Video()
    return source


def test_a_slow_loop_skips_frames_so_the_video_keeps_its_own_speed(monkeypatch):
    clock = [100.0]
    source = _source_at(clock, monkeypatch)
    seen = []
    for step in range(5):
        clock[0] = 100.0 + step * 0.1  # the loop runs at 10 fps, the video at 30
        seen.append(int(source._frame_due()[0, 0, 0]))
    assert seen == [0, 3, 6, 9, 12]


def test_a_fast_loop_gets_the_same_frame_until_the_next_is_due(monkeypatch):
    clock = [100.0]
    source = _source_at(clock, monkeypatch)
    seen = []
    for step in range(4):
        clock[0] = 100.0 + step * 0.02  # 50 fps loop
        seen.append(int(source._frame_due()[0, 0, 0]))
    assert seen == [0, 0, 1, 1]


def test_a_video_that_starts_over_says_so_once(monkeypatch):
    clock = [100.0]
    source = _source_at(clock, monkeypatch)
    source.capture.isOpened = lambda: True
    source.capture.set = lambda prop, value: setattr(source.capture, "next", 0)
    source.kind, source.key = "file", "videos/clip.mp4"
    for step in range(30):
        clock[0] = 100.0 + step * 0.1
        source._read_file("videos/clip.mp4", None)
    clock[0] = 102.9  # frame 87 of 90
    assert int(source._read_file("videos/clip.mp4", None)[0, 0, 0]) == 87
    assert source.take_rewound() is False
    clock[0] = 103.5  # past the end
    assert int(source._read_file("videos/clip.mp4", None)[0, 0, 0]) == 0
    assert source.take_rewound() is True
    assert source.take_rewound() is False


def test_a_video_played_once_stops_at_its_end_and_stays_stopped(monkeypatch):
    clock = [100.0]
    source = _source_at(clock, monkeypatch)
    source.loop = False
    source.capture.isOpened = lambda: True
    source.capture.release = lambda: None
    source.kind, source.key = "file", "videos/clip.mp4"
    for step in range(30):
        clock[0] = 100.0 + step * 0.1
        source._read_file("videos/clip.mp4", None)
    clock[0] = 102.9  # frame 87 of 90
    assert int(source._read_file("videos/clip.mp4", None)[0, 0, 0]) == 87
    clock[0] = 103.5  # past the end
    assert source._read_file("videos/clip.mp4", None) is None
    assert source.take_rewound() is False
    assert source.take_ended() is True
    assert source.take_ended() is False
    clock[0] = 104.0  # not opened and played again
    assert source._read_file("videos/clip.mp4", None) is None
    assert source.capture is None


def test_after_a_stall_the_video_carries_on_instead_of_racing_ahead(monkeypatch):
    clock = [100.0]
    source = _source_at(clock, monkeypatch)
    source._frame_due()
    clock[0] = 110.0
    assert int(source._frame_due()[0, 0, 0]) == 1


class _Clip(_Video):
    """A 30 fps clip of a given number of frames."""

    def __init__(self, frames: int):
        super().__init__()
        self.frames = frames

    def grab(self):
        if self.next >= self.frames:
            return False
        self.next += 1
        return True

    def read(self):
        if self.next >= self.frames:
            return False, None
        return super().read()

    def isOpened(self):
        return True

    def set(self, prop, value):
        self.next = int(value)


def _on_clock(camera_id: str, frames: int, clock: LoopClock) -> FrameSource:
    source = FrameSource(camera_id)
    source.capture = _Clip(frames)
    source.kind, source.key = "file", "videos/clip.mp4"
    source.clock = clock
    source.started, source.round = clock.join(camera_id)
    return source


def test_clips_of_one_factory_start_over_together_when_the_shortest_ends(monkeypatch):
    """A 60-frame door clip and a 90-frame sink clip: the sink clip starts over with the door clip."""
    now = [100.0]
    monkeypatch.setattr(sources.time, "monotonic", lambda: now[0])
    clock = LoopClock()
    door, sink = _on_clock("door", 60, clock), _on_clock("sink", 90, clock)
    for step in range(20):
        now[0] = 100.0 + step * 0.1
        door._read_file("videos/clip.mp4", None)
        sink._read_file("videos/clip.mp4", None)
    now[0] = 102.1  # frame 63: past the door clip's end
    assert int(door._read_file("videos/clip.mp4", None)[0, 0, 0]) == 0
    assert int(sink._read_file("videos/clip.mp4", None)[0, 0, 0]) == 0
    assert door.take_rewound() and sink.take_rewound()
    now[0] = 102.6
    assert int(door._read_file("videos/clip.mp4", None)[0, 0, 0]) == int(sink._read_file("videos/clip.mp4", None)[0, 0, 0]) == 15


def test_a_clip_on_a_factory_clock_jumps_back_into_step_after_a_stall(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(sources.time, "monotonic", lambda: now[0])
    source = _on_clock("cam", 90, LoopClock())
    source._frame_due()
    now[0] = 102.5
    assert int(source._frame_due()[0, 0, 0]) == 75


def test_a_wide_frame_fills_the_output():
    frame = np.full((1080, 1920, 3), 200, dtype=np.uint8)
    out = fit(frame, 1280, 720)
    assert out.shape == (720, 1280, 3)
    assert (out == 200).all()


def test_a_portrait_frame_keeps_its_shape_between_black_bars():
    frame = np.full((1280, 720, 3), 200, dtype=np.uint8)
    out = fit(frame, 1280, 720)
    assert out.shape == (720, 1280, 3)
    # 720x1280 scaled to 405x720, centred: 437 black columns on each side.
    assert (out[:, :437] == 0).all() and (out[:, -438:] == 0).all()
    assert (out[:, 437:842] == 200).all()
