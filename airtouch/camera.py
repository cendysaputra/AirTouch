"""Webcam access with automatic reconnect.

Laptop webcams sometimes stop delivering frames (another app grabs the camera,
USB hiccups, the lid is closed and opened). :class:`Camera` notices a run of
failed reads and reopens the device instead of quitting.
"""

from __future__ import annotations

import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from airtouch.log import get_logger

log = get_logger("camera")

CaptureFactory = Callable[[int], Any]


def default_capture_factory(index: int) -> Any:
    import cv2

    if sys.platform.startswith("win"):
        return cv2.VideoCapture(index, cv2.CAP_DSHOW)  # opens much faster than MSMF
    return cv2.VideoCapture(index)


class CameraError(RuntimeError):
    pass


@dataclass(frozen=True)
class CameraInfo:
    index: int
    width: int
    height: int


class Camera:
    def __init__(
        self,
        index: int = 0,
        width: int = 640,
        height: int = 480,
        factory: CaptureFactory = default_capture_factory,
        reconnect_after: int = 30,
        max_reconnects: int = 5,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.index = index
        self.width = width
        self.height = height
        self._factory = factory
        self._reconnect_after = reconnect_after
        self._max_reconnects = max_reconnects
        self._sleep = sleep
        self._cap: Any = None
        self._failed_reads = 0
        self._ever_opened = False
        self.reconnects = 0

    def open(self) -> Camera:
        cap = self._factory(self.index)
        if cap is None or not cap.isOpened():
            if cap is not None:
                cap.release()
            raise CameraError(
                f"Cannot open camera {self.index}. Try --camera 1 (or --list-cameras), close other apps "
                "using the webcam, and check the camera permission for your terminal."
            )
        _configure(cap, self.width, self.height)
        self._cap = cap
        self._failed_reads = 0
        self._ever_opened = True
        return self

    def read(self) -> Any | None:
        """Return the next frame, or None if this read failed."""
        if self._cap is None:
            if not self._ever_opened:
                self.open()  # first open: let a clear CameraError reach the user
            else:
                # A reconnect attempt failed earlier: keep retrying instead of crashing.
                self._failed_read()
                return None
        ok, frame = self._cap.read()
        if ok and frame is not None:
            self._failed_reads = 0
            return frame
        self._failed_read()
        return None

    def _failed_read(self) -> None:
        self._failed_reads += 1
        if self._failed_reads >= self._reconnect_after:
            self._reconnect()
        else:
            self._sleep(0.01)

    def _reconnect(self) -> None:
        if self.reconnects >= self._max_reconnects:
            raise CameraError(
                f"Camera {self.index} stopped sending frames and could not be reopened. Check that it "
                "is still plugged in and not used by another app (Zoom, Teams, the browser), then "
                "start AirTouch again."
            )
        self.reconnects += 1
        log.warning(
            "Camera stopped sending frames, reconnecting (%d/%d)...", self.reconnects, self._max_reconnects
        )
        self.release()
        self._sleep(1.0)
        try:
            self.open()
        except CameraError:
            log.warning("Reconnect failed, will retry.")
            self._failed_reads = 0

    def release(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def __enter__(self) -> Camera:
        return self.open()

    def __exit__(self, *exc: object) -> None:
        self.release()


def _configure(cap: Any, width: int, height: int) -> None:
    try:
        import cv2
    except ImportError:  # pragma: no cover - only in tests without OpenCV
        return
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)


def list_cameras(max_index: int = 5, factory: CaptureFactory = default_capture_factory) -> list[CameraInfo]:
    """Try camera indices 0..max_index-1 and return the ones that deliver a frame."""
    found: list[CameraInfo] = []
    for index in range(max_index):
        cap = factory(index)
        try:
            if cap is None or not cap.isOpened():
                continue
            ok, frame = cap.read()
            if ok and frame is not None:
                height, width = frame.shape[:2]
                found.append(CameraInfo(index, int(width), int(height)))
        finally:
            if cap is not None:
                cap.release()
    return found
