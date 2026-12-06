"""Fakes for running the whole app loop without a webcam, MediaPipe or a mouse.

A *script* is a list of steps, one per camera frame. Each step is a hand
(21 landmarks), ``None`` for "no hand in view", or :data:`DROP` for "the
camera delivered no frame". :func:`run_script` feeds the script through
``airtouch.app.run`` with a dry-run controller and returns what it did.
"""

from __future__ import annotations

from typing import Any

from airtouch.config import Config
from airtouch.controller import DryRunController
from airtouch.hand_tracker import HandResult

DROP = object()
FPS = 30.0
FRAME_SIZE = 240  # square frames, so the aspect ratio is 1 like in the unit tests


class FakeClock:
    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


class FakeCamera:
    """Plays the script; raises KeyboardInterrupt (= user quits) at the end."""

    def __init__(self, script: list[Any], clock: FakeClock) -> None:
        import numpy as np

        self._np = np
        self.script = list(script)
        self.clock = clock
        self.current: Any = None
        self.released = False

    def read(self) -> Any:
        if not self.script:
            raise KeyboardInterrupt
        self.current = self.script.pop(0)
        self.clock.t += 1.0 / FPS
        if self.current is DROP:
            return None
        return self._np.zeros((FRAME_SIZE, FRAME_SIZE, 3), dtype=self._np.uint8)

    def release(self) -> None:
        self.released = True


class FakeTracker:
    """Returns the hand of the frame the camera just delivered."""

    def __init__(self, camera: FakeCamera, label: str = "Right") -> None:
        self.camera = camera
        self.label = label
        self.closed = False

    def process_all(self, rgb: Any) -> list[HandResult]:
        hand = self.camera.current
        if hand is None or hand is DROP:
            return []
        return [HandResult(list(hand), self.label, 0.99)]

    def close(self) -> None:
        self.closed = True


def run_script(
    script: list[Any], config: Config | None = None, **overrides: Any
) -> tuple[DryRunController, FakeCamera, FakeTracker]:
    """Run the app loop over ``script`` and return the controller with its events."""
    from airtouch import app

    base = config or Config()
    cfg = base.updated(show_preview=False, mirror=False, max_fps=0.0, **overrides)
    clock = FakeClock()
    camera = FakeCamera(script, clock)
    tracker = FakeTracker(camera)
    controller = DryRunController(log=lambda message: None)
    assert app.run(cfg, controller=controller, tracker=tracker, camera=camera, clock=clock) == 0
    return controller, camera, tracker


def kinds(controller: DryRunController) -> list[str]:
    """Event kinds in order, with repeated cursor moves collapsed."""
    out: list[str] = []
    for event in controller.events:
        if event[0] == "move" and out and out[-1] == "move":
            continue
        out.append(event[0])
    return out


def frames(hand: Any, count: int) -> list[Any]:
    return [hand] * count


def seconds(hand: Any, duration: float) -> list[Any]:
    return [hand] * round(duration * FPS)
