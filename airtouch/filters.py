"""Cursor smoothing and mapping.

The One Euro filter (Casiez, Roussel and Vogel, CHI 2012) is a low-pass filter
whose cutoff frequency rises with speed: slow, shaky movements are smoothed
heavily while fast movements stay responsive.
"""

from __future__ import annotations

import math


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
        self._x: float | None = None
        self._dx: float = 0.0
        self._t: float | None = None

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


class Stabilizer:
    """A soft dead zone for a 2D point (a "rubber band").

    The output stays put while the input wanders inside ``radius`` of it. When
    the input moves further, the output follows, trailing by ``radius``. Hand
    tremor smaller than the radius never reaches the cursor, while a real move
    passes through with only ``radius`` of lag. ``radius`` 0 turns it off.
    """

    def __init__(self, radius: float = 0.0) -> None:
        if radius < 0:
            raise ValueError("radius must be 0 or more")
        self.radius = radius
        self._out: tuple[float, float] | None = None

    def reset(self) -> None:
        self._out = None

    def __call__(self, x: float, y: float) -> tuple[float, float]:
        if self._out is None or self.radius <= 0:
            self._out = (x, y)
            return self._out
        ox, oy = self._out
        dx, dy = x - ox, y - oy
        dist = math.hypot(dx, dy)
        if dist <= self.radius:
            return self._out
        k = (dist - self.radius) / dist
        self._out = (ox + dx * k, oy + dy * k)
        return self._out


def speed_gain(speed: float, low_gain: float, slow_speed: float, fast_speed: float) -> float:
    """Pointer acceleration curve.

    Below ``slow_speed`` the gain is ``low_gain`` (fine control), above
    ``fast_speed`` it is 1.0 (full speed), with a straight line in between.
    """
    if low_gain >= 1.0 or fast_speed <= slow_speed:
        return 1.0
    w = min(max((speed - slow_speed) / (fast_speed - slow_speed), 0.0), 1.0)
    return low_gain + (1.0 - low_gain) * w


class PrecisionGain:
    """Slow hand = fine cursor, fast hand = full reach, for absolute pointing.

    Plain absolute pointing has one fixed gain, set by the active region: a
    small region means little hand travel but a twitchy cursor, a big region
    means a calm cursor but a long reach to the screen corners. This keeps the
    small region (short reach) and lowers the gain only while the hand moves
    slowly, which is when you aim at something small.

    Slow moves therefore leave the cursor a little behind the hand. That gap
    (the *offset*) is never larger than ``max_offset`` and closes again during
    fast moves, so the cursor stays roughly under the hand and the screen edges
    are always reachable. A still hand never drifts. Works in units of the
    active region (0..1 on each axis).
    """

    def __init__(
        self,
        low_gain: float = 1.0,
        slow_speed: float = 0.25,
        fast_speed: float = 1.0,
        max_offset: float = 0.1,
        resync_rate: float = 4.0,
    ) -> None:
        if not 0.0 < low_gain <= 1.0:
            raise ValueError("low_gain must be between 0 and 1")
        if slow_speed < 0 or fast_speed <= slow_speed:
            raise ValueError("fast_speed must be larger than slow_speed")
        if max_offset < 0 or resync_rate < 0:
            raise ValueError("max_offset and resync_rate must be 0 or more")
        self.low_gain = low_gain
        self.slow_speed = slow_speed
        self.fast_speed = fast_speed
        self.max_offset = max_offset
        self.resync_rate = resync_rate
        self._pos: tuple[float, float] | None = None
        self._prev: tuple[float, float] | None = None
        self._t: float | None = None

    @property
    def enabled(self) -> bool:
        return self.low_gain < 1.0

    def reset(self) -> None:
        self._pos = None
        self._prev = None
        self._t = None

    def __call__(self, u: float, v: float, t: float) -> tuple[float, float]:
        """Return the cursor position (0..1) for the hand at ``(u, v)``."""
        if not self.enabled:
            return _clamp01(u), _clamp01(v)
        if self._pos is None or self._prev is None or self._t is None:
            self._pos, self._prev, self._t = (_clamp01(u), _clamp01(v)), (u, v), t
            return self._pos

        dt = t - self._t
        du, dv = u - self._prev[0], v - self._prev[1]
        self._prev, self._t = (u, v), max(t, self._t)
        if dt <= 0:
            return self._pos

        speed = math.hypot(du, dv) / dt
        gain = speed_gain(speed, self.low_gain, self.slow_speed, self.fast_speed)
        px, py = self._pos[0] + du * gain, self._pos[1] + dv * gain

        # During fast moves, pull the cursor back under the hand.
        catch_up = (gain - self.low_gain) / (1.0 - self.low_gain)
        if catch_up > 0:
            k = min(1.0, catch_up * self.resync_rate * dt)
            px += (u - px) * k
            py += (v - py) * k

        # Never let the cursor fall further behind than max_offset.
        ex, ey = u - px, v - py
        gap = math.hypot(ex, ey)
        if gap > self.max_offset:
            k = (gap - self.max_offset) / gap
            px += ex * k
            py += ey * k

        self._pos = (_clamp01(px), _clamp01(py))
        return self._pos


def _clamp01(value: float) -> float:
    return min(max(value, 0.0), 1.0)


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
        stabilizer: float = 0.0,
        precision_gain: float = 1.0,
        precision_slow_speed: float = 0.25,
        precision_fast_speed: float = 1.0,
        precision_max_offset: float = 0.1,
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
        self._stabilizer = Stabilizer(stabilizer)
        self._precision = PrecisionGain(
            precision_gain, precision_slow_speed, precision_fast_speed, precision_max_offset
        )
        self._last: tuple[int, int] | None = None

    @property
    def active_region(self) -> tuple[float, float, float, float]:
        """(left, top, right, bottom) in normalised frame coordinates."""
        m, s = self.margin, self.shift_y
        return (m, m + s, 1.0 - m, 1.0 - m + s)

    def region_to_unit(self, x: float, y: float, slack: float = 0.0) -> tuple[float, float]:
        """Map frame coordinates to 0..1 inside the active region.

        Points outside are clamped to ``-slack .. 1 + slack``.
        """
        left, top, _, _ = self.active_region
        span = 1.0 - 2.0 * self.margin
        u = (x - left) / span
        v = (y - top) / span
        lo, hi = -slack, 1.0 + slack
        return min(max(u, lo), hi), min(max(v, lo), hi)

    def reset(self) -> None:
        self._fx.reset()
        self._fy.reset()
        self._stabilizer.reset()
        self._precision.reset()
        self._last = None

    def map(self, x: float, y: float, t: float, reset: bool = False) -> tuple[int, int]:
        """Return the screen pixel for a frame point at time ``t`` (seconds)."""
        if reset:
            self.reset()
        # With precision on, the hand may go a little past the region so the
        # cursor can still catch up with the screen edge.
        slack = self._precision.max_offset if self._precision.enabled else 0.0
        u, v = self.region_to_unit(x, y, slack)
        fu, fv = self._stabilizer(self._fx(u, t), self._fy(v, t))
        su, sv = self._precision(fu, fv, t)

        # Stay one pixel away from the corners so pyautogui's fail-safe only
        # triggers when the real mouse is pushed into a corner.
        px = round(su * (self.screen_width - 1))
        py = round(sv * (self.screen_height - 1))
        px = min(max(px, 1), self.screen_width - 2)
        py = min(max(py, 1), self.screen_height - 2)

        if self._last is not None and self.deadzone_px > 0:
            lx, ly = self._last
            if abs(px - lx) <= self.deadzone_px and abs(py - ly) <= self.deadzone_px:
                return self._last
        self._last = (px, py)
        return self._last


class RelativeCursorMapper(CursorMapper):
    """Trackpad-style mapping: hand movement moves the cursor by a delta.

    The cursor stays where it is when the hand appears (``reset``), so the hand
    can be lifted and put back somewhere else to "re-centre", like lifting a
    finger off a touchpad. ``gain`` scales movement: at 1.0, moving across the
    whole active region moves the cursor across the whole screen.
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
        gain: float = 1.5,
        stabilizer: float = 0.0,
        precision_gain: float = 1.0,
        precision_slow_speed: float = 0.25,
        precision_fast_speed: float = 1.0,
    ) -> None:
        super().__init__(
            screen_width,
            screen_height,
            margin,
            shift_y,
            min_cutoff,
            beta,
            d_cutoff,
            deadzone_px,
            stabilizer=stabilizer,
            precision_gain=precision_gain,
            precision_slow_speed=precision_slow_speed,
            precision_fast_speed=precision_fast_speed,
        )
        if gain <= 0:
            raise ValueError("gain must be positive")
        self.gain = gain
        self._pos = ((self.screen_width - 1) / 2.0, (self.screen_height - 1) / 2.0)
        self._prev: tuple[float, float] | None = None
        self._prev_t = 0.0

    def reset(self) -> None:
        # Forget the hand, but keep the cursor where it is.
        self._fx.reset()
        self._fy.reset()
        self._stabilizer.reset()
        self._prev = None

    def set_position(self, x: float, y: float) -> None:
        """Continue from ``(x, y)``, e.g. after the real mouse moved."""
        self._pos = (float(x), float(y))
        self._last = None

    def map(self, x: float, y: float, t: float, reset: bool = False) -> tuple[int, int]:
        if reset:
            self.reset()
        span = 1.0 - 2.0 * self.margin
        fu, fv = self._stabilizer(self._fx(x / span, t), self._fy(y / span, t))
        if self._prev is not None:
            du, dv = fu - self._prev[0], fv - self._prev[1]
            # Pointer acceleration: slow moves are scaled down for fine control.
            dt = t - self._prev_t
            speed = math.hypot(du, dv) / dt if dt > 0 else 0.0
            p = self._precision
            gain = self.gain * speed_gain(speed, p.low_gain, p.slow_speed, p.fast_speed)
            nx = self._pos[0] + du * gain * (self.screen_width - 1)
            ny = self._pos[1] + dv * gain * (self.screen_height - 1)
            self._pos = (
                min(max(nx, 1.0), self.screen_width - 2.0),
                min(max(ny, 1.0), self.screen_height - 2.0),
            )
        self._prev = (fu, fv)
        self._prev_t = t

        px, py = round(self._pos[0]), round(self._pos[1])
        if self._last is not None and self.deadzone_px > 0:
            lx, ly = self._last
            if abs(px - lx) <= self.deadzone_px and abs(py - ly) <= self.deadzone_px:
                return self._last
        self._last = (px, py)
        return self._last
