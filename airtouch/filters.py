"""Cursor smoothing and mapping.

The One Euro filter (Casiez, Roussel and Vogel, CHI 2012) is a low-pass filter
whose cutoff frequency rises with speed: slow, shaky movements are smoothed
heavily while fast movements stay responsive.
"""

from __future__ import annotations

import math
from typing import Optional, Tuple


def _alpha(cutoff: float, dt: float) -> float:
    tau = 1.0 / (2.0 * math.pi * cutoff)
    return 1.0 / (1.0 + tau / dt)


class OneEuroFilter:
    """One Euro filter for a single scalar signal."""

    def __init__(self, min_cutoff: float = 1.0, beta: float = 0.0, d_cutoff: float = 1.0) -> None:
        if min_cutoff <= 0 or d_cutoff <= 0:
            raise ValueError("cutoff frequencies must be positive")
        if beta < 0:
            raise ValueError("beta must be 0 or more")
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self._x: Optional[float] = None
        self._dx: float = 0.0
        self._t: Optional[float] = None

    def reset(self) -> None:
        self._x = None
        self._dx = 0.0
        self._t = None

    def __call__(self, x: float, t: float) -> float:
        if self._x is None or self._t is None:
            self._x, self._dx, self._t = x, 0.0, t
            return x

        dt = t - self._t
        if dt <= 0:
            # Same or older timestamp: keep the previous estimate.
            return self._x

        dx = (x - self._x) / dt
        a_d = _alpha(self.d_cutoff, dt)
        self._dx = a_d * dx + (1.0 - a_d) * self._dx

        cutoff = self.min_cutoff + self.beta * abs(self._dx)
        a = _alpha(cutoff, dt)
        self._x = a * x + (1.0 - a) * self._x
        self._t = t
        return self._x


class CursorMapper:
    """Maps a point in the camera frame to a smoothed screen position.

    Only the "active region" (the frame minus ``margin`` on every side) maps to
    the screen. Positions outside it are clamped to the screen edge.
    ``shift_y`` moves the region up (negative) or down, so the hand can reach
    the bottom of the screen without the wrist leaving the camera frame. It is
    limited to the margin so the region never leaves the frame.
    """

    def __init__(
        self,
        screen_width: int,
        screen_height: int,
        margin: float = 0.15,
        shift_y: float = 0.0,
        min_cutoff: float = 1.0,
        beta: float = 8.0,
        d_cutoff: float = 1.0,
        deadzone_px: int = 2,
    ) -> None:
        if screen_width < 4 or screen_height < 4:
            raise ValueError("screen size is too small")
        if not 0.0 <= margin < 0.5:
            raise ValueError("margin must be between 0 and 0.5")
        self.screen_width = int(screen_width)
        self.screen_height = int(screen_height)
        self.margin = margin
        # The region must stay inside the frame, so the shift is limited to the margin.
        self.shift_y = max(-margin, min(margin, shift_y))
        self.deadzone_px = max(0, int(deadzone_px))
        self._fx = OneEuroFilter(min_cutoff, beta, d_cutoff)
        self._fy = OneEuroFilter(min_cutoff, beta, d_cutoff)
        self._last: Optional[Tuple[int, int]] = None

    @property
    def active_region(self) -> Tuple[float, float, float, float]:
        """(left, top, right, bottom) in normalised frame coordinates."""
        m, s = self.margin, self.shift_y
        return (m, m + s, 1.0 - m, 1.0 - m + s)

    def region_to_unit(self, x: float, y: float) -> Tuple[float, float]:
        """Map frame coordinates to 0..1 inside the active region, clamped."""
        left, top, _, _ = self.active_region
        span = 1.0 - 2.0 * self.margin
        u = (x - left) / span
        v = (y - top) / span
        return min(max(u, 0.0), 1.0), min(max(v, 0.0), 1.0)

    def reset(self) -> None:
        self._fx.reset()
        self._fy.reset()
        self._last = None

    def map(self, x: float, y: float, t: float, reset: bool = False) -> Tuple[int, int]:
        """Return the screen pixel for a frame point at time ``t`` (seconds)."""
        if reset:
            self.reset()
        u, v = self.region_to_unit(x, y)
        su = self._fx(u, t)
        sv = self._fy(v, t)

        # Stay one pixel away from the corners so pyautogui's fail-safe only
        # triggers when the real mouse is pushed into a corner.
        px = int(round(su * (self.screen_width - 1)))
        py = int(round(sv * (self.screen_height - 1)))
        px = min(max(px, 1), self.screen_width - 2)
        py = min(max(py, 1), self.screen_height - 2)

        if self._last is not None and self.deadzone_px > 0:
            lx, ly = self._last
            if abs(px - lx) <= self.deadzone_px and abs(py - ly) <= self.deadzone_px:
                return self._last
        self._last = (px, py)
        return self._last
