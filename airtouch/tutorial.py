"""Practice mode: a short guided tour of the gestures.

:class:`Tutorial` is pure logic, like the gesture engine. It watches the
engine's actions and snapshot and moves to the next step once the user has
done what the current step asks. The app runs it with the dry-run controller,
so nothing on the computer is clicked while practising.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import ClassVar

from airtouch.config import Config
from airtouch.gestures import (
    Action,
    Click,
    GestureSnapshot,
    HScroll,
    MenuCommand,
    MouseDown,
    MoveCursor,
    PauseChanged,
    Scroll,
)

Check = Callable[[Sequence[Action], GestureSnapshot, float], bool]


@dataclass(frozen=True)
class Step:
    key: str  # text key is "step.<key>"
    check: Check


def _any(kind: type, test: Callable[[Action], bool] = lambda a: True) -> Check:
    def check(actions: Sequence[Action], snapshot: GestureSnapshot, dt: float) -> bool:
        return any(isinstance(a, kind) and test(a) for a in actions)

    return check


def build_steps(cfg: Config) -> list[Step]:
    """The steps that make sense for ``cfg`` (switched-off gestures are left out)."""

    def hand_seen(actions: Sequence[Action], snapshot: GestureSnapshot, dt: float) -> bool:
        return snapshot.hand_visible

    steps = [Step("hand", hand_seen), Step("move", _any(MoveCursor))]
    if cfg.click_enabled or cfg.dwell_click_enabled:
        steps.append(Step("click", _any(Click, lambda a: getattr(a, "button", "") == "left")))
    if cfg.drag_enabled:
        steps.append(Step("drag", _any(MouseDown)))
    if cfg.right_click_enabled and cfg.click_enabled:
        steps.append(Step("right_click", _any(Click, lambda a: getattr(a, "button", "") == "right")))
    if cfg.scroll_enabled:
        steps.append(Step("scroll", lambda a, s, dt: any(isinstance(x, (Scroll, HScroll)) for x in a)))
    if cfg.menu_enabled:
        steps.append(Step("window_menu", _any(MenuCommand, lambda a: getattr(a, "menu", "") == "window")))
        steps.append(Step("nav_menu", _any(MenuCommand, lambda a: getattr(a, "menu", "") == "nav")))
    if cfg.pause_gesture_enabled:
        steps.append(Step("pause", _any(PauseChanged, lambda a: getattr(a, "paused", False))))
        steps.append(Step("resume", _any(PauseChanged, lambda a: not getattr(a, "paused", True))))
    return steps


class Tutorial:
    """Walks through ``steps``. Some steps must hold for a moment (``hold_seconds``)."""

    # Steps that are done only after being true for this long, so a hand that
    # flickers into view doesn't skip the first step.
    HOLD: ClassVar[dict[str, float]] = {"hand": 1.0, "move": 1.0}

    def __init__(self, steps: Sequence[Step]) -> None:
        self.steps = list(steps)
        self.index = 0
        self._held = 0.0
        self._last_t: float | None = None
        self.just_finished = False  # True on the frame a step was completed

    @classmethod
    def for_config(cls, cfg: Config) -> Tutorial:
        return cls(build_steps(cfg))

    @property
    def done(self) -> bool:
        return self.index >= len(self.steps)

    @property
    def current(self) -> Step | None:
        return None if self.done else self.steps[self.index]

    @property
    def progress(self) -> float:
        """0..1 for a step that has to be held."""
        step = self.current
        if step is None or step.key not in self.HOLD:
            return 0.0
        return min(1.0, self._held / self.HOLD[step.key])

    def skip(self) -> None:
        if not self.done:
            self._advance()

    def update(self, actions: Sequence[Action], snapshot: GestureSnapshot, t: float) -> bool:
        """Feed one frame. Returns True when this frame finished a step."""
        dt = 0.0 if self._last_t is None else max(0.0, t - self._last_t)
        self._last_t = t
        self.just_finished = False
        step = self.current
        if step is None:
            return False
        ok = step.check(actions, snapshot, dt)
        need = self.HOLD.get(step.key)
        if need is None:
            if ok:
                self._advance()
        elif ok:
            self._held += dt
            if self._held >= need:
                self._advance()
        else:
            self._held = 0.0 if step.key == "hand" else self._held
        return self.just_finished

    def _advance(self) -> None:
        self.index += 1
        self._held = 0.0
        self.just_finished = True
