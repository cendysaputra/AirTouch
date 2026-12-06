"""Frame timing helpers: a smoothed FPS counter and a frame-rate limiter."""

from __future__ import annotations

import time
from collections.abc import Callable


class FpsCounter:
    """Exponentially smoothed frames-per-second estimate."""

    def __init__(self, smoothing: float = 0.1) -> None:
        if not 0.0 < smoothing <= 1.0:
            raise ValueError("smoothing must be in (0, 1]")
        self.smoothing = smoothing
        self.fps = 0.0
        self._last: float | None = None

    def tick(self, t: float) -> float:
        """Record a frame at time ``t`` (seconds) and return the current FPS."""
        if self._last is not None:
            dt = t - self._last
            if dt > 0:
                instant = 1.0 / dt
                if self.fps == 0.0:
                    self.fps = instant
                else:
                    self.fps += (instant - self.fps) * self.smoothing
        self._last = t
        return self.fps


class FrameLimiter:
    """Sleeps so a loop runs at most ``max_fps`` times per second.

    Processing fewer frames saves a lot of CPU (and battery) on laptops, and
    hand tracking still feels smooth at 20-30 fps. ``max_fps <= 0`` disables
    the limit.
    """

    def __init__(
        self,
        max_fps: float,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.max_fps = max_fps
        self._clock = clock
        self._sleep = sleep
        self._next: float | None = None

    @property
    def interval(self) -> float:
        return 1.0 / self.max_fps if self.max_fps > 0 else 0.0

    def wait(self) -> float:
        """Block until the next frame is due and return how long it slept."""
        if self.max_fps <= 0:
            return 0.0
        now = self._clock()
        if self._next is None or now - self._next > self.interval:
            # First frame, or we fell far behind: don't try to catch up.
            self._next = now + self.interval
            return 0.0
        delay = self._next - now
        self._next += self.interval
        if delay > 0:
            self._sleep(delay)
            return delay
        return 0.0
