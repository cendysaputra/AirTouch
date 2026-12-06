import pytest

from airtouch.camera import Camera, CameraError, CameraInfo, list_cameras


class Frame:
    def __init__(self, width=640, height=480):
        self.shape = (height, width, 3)


class FakeCapture:
    def __init__(self, frames, opened=True):
        self.frames = list(frames)
        self.opened = opened
        self.released = False
        self.settings = {}

    def isOpened(self):
        return self.opened

    def read(self):
        if not self.frames:
            return False, None
        frame = self.frames.pop(0)
        return (frame is not None), frame

    def set(self, prop, value):
        self.settings[prop] = value

    def release(self):
        self.released = True


def test_open_failure_has_helpful_message():
    cam = Camera(factory=lambda i: FakeCapture([], opened=False))
    with pytest.raises(CameraError, match="--list-cameras"):
        cam.open()


def test_reads_frames():
    cam = Camera(factory=lambda i: FakeCapture([Frame(), Frame()]), sleep=lambda s: None)
    with cam:
        assert cam.read() is not None
        assert cam.read() is not None


def test_reconnects_after_failed_reads():
    captures = [FakeCapture([None] * 3), FakeCapture([Frame()])]
    opened = []

    def factory(index):
        cap = captures.pop(0)
        opened.append(cap)
        return cap

    cam = Camera(factory=factory, reconnect_after=3, sleep=lambda s: None).open()
    assert [cam.read() for _ in range(3)] == [None, None, None]
    assert cam.reconnects == 1
    assert opened[0].released
    assert cam.read() is not None


def test_gives_up_after_max_reconnects():
    cam = Camera(
        factory=lambda i: FakeCapture([None] * 100),
        reconnect_after=2,
        max_reconnects=2,
        sleep=lambda s: None,
    ).open()
    with pytest.raises(CameraError, match="stopped"):
        for _ in range(20):
            cam.read()


def test_failed_reconnect_keeps_retrying_instead_of_crashing():
    # Regression: after one reopen attempt failed, the next read() called
    # open() directly and crashed the app with CameraError.
    captures = [
        FakeCapture([None] * 2),  # the device stops sending frames
        FakeCapture([], opened=False),  # first reconnect: device not back yet
        FakeCapture([Frame()]),  # second reconnect: works again
    ]
    cam = Camera(factory=lambda i: captures.pop(0), reconnect_after=2, sleep=lambda s: None).open()
    results = [cam.read() for _ in range(5)]
    assert results[:4] == [None, None, None, None]
    assert results[4] is not None
    assert cam.reconnects == 2


def test_gives_up_with_helpful_message_when_device_never_returns():
    captures = iter([FakeCapture([None] * 2)])

    def factory(index):
        return next(captures, None) or FakeCapture([], opened=False)

    cam = Camera(factory=factory, reconnect_after=2, max_reconnects=3, sleep=lambda s: None).open()
    with pytest.raises(CameraError, match="plugged in"):
        for _ in range(50):
            cam.read()
    assert cam.reconnects == 3


def test_list_cameras_reports_working_devices():
    devices = {0: FakeCapture([Frame(1280, 720)]), 1: FakeCapture([], opened=False), 2: FakeCapture([None])}
    found = list_cameras(max_index=4, factory=lambda i: devices.get(i))
    assert found == [CameraInfo(0, 1280, 720)]
    assert all(cap.released for cap in devices.values())
