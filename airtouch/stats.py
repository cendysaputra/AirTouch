"""Counts what happened during a session, for a short summary on exit."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field

from airtouch.gestures import (
    Action,
    Adjust,
    Click,
    HScroll,
    MouseDown,
    PauseChanged,
    Scroll,
    Swipe,
)


@dataclass
class SessionStats:
    frames: int = 0
    frames_with_hand: int = 0
    started_at: float | None = None
    ended_at: float | None = None
    events: Counter[str] = field(default_factory=Counter)

    def record_frame(self, t: float, hand_visible: bool) -> None:
        if self.started_at is None:
            self.started_at = t
        self.ended_at = t
        self.frames += 1
        if hand_visible:
            self.frames_with_hand += 1

    def record_actions(self, actions: Iterable[Action]) -> None:
        for action in actions:
            if isinstance(action, Click):
                self.events[f"{action.button} clicks"] += 1
            elif isinstance(action, MouseDown):
                self.events["drags"] += 1
            elif isinstance(action, Scroll):
                self.events["scroll notches"] += abs(action.clicks)
            elif isinstance(action, HScroll):
                self.events["sideways scroll notches"] += abs(action.clicks)
            elif isinstance(action, Swipe):
                self.events["swipes"] += 1
            elif isinstance(action, Adjust):
                self.events["zoom/volume steps"] += 1
            elif isinstance(action, PauseChanged) and action.paused:
                self.events["pauses"] += 1

    @property
    def duration(self) -> float:
        if self.started_at is None or self.ended_at is None:
            return 0.0
        return max(0.0, self.ended_at - self.started_at)

    @property
    def average_fps(self) -> float:
        return (self.frames - 1) / self.duration if self.duration > 0 and self.frames > 1 else 0.0

    @property
    def hand_visible_ratio(self) -> float:
        return self.frames_with_hand / self.frames if self.frames else 0.0

    def summary(self) -> str:
        minutes, seconds = divmod(int(self.duration), 60)
        parts = [
            f"Session: {minutes}m {seconds:02d}s, {self.frames} frames ({self.average_fps:.1f} fps)",
            f"hand visible {self.hand_visible_ratio:.0%} of the time",
        ]
        if self.events:
            parts.append(", ".join(f"{count} {name}" for name, count in sorted(self.events.items())))
        return "; ".join(parts) + "."
