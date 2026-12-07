"""End-to-end: the preview window keeps answering while the camera is away."""

from __future__ import annotations

import pytest

pytest.importorskip("numpy")
pytest.importorskip("cv2")

from airtouch import app
from airtouch.config import Config
from airtouch.controller import DryRunController
from tests import synthetic as syn
from tests.fakes import DROP, FakeCamera, FakeClock, FakeTracker, frames


class FakeWindow:
    """Stands in for OpenCV's HighGUI; ``keys`` are pressed one per waitKey call."""

    def __init__(self, monkeypatch, keys=(), closed_after=None):
        import cv2

        self.keys = list(keys)
        self.polls = 0
        self.closed_after = closed_after
        for name in ("namedWindow", "imshow", "destroyAllWindows"):
            monkeypatch.setattr(cv2, name, lambda *a, **k: None)
        monkeypatch.setattr(cv2, "waitKey", self.wait_key)
        monkeypatch.setattr(cv2, "getWindowProperty", self.visible)

    def wait_key(self, delay):
        self.polls += 1
        return self.keys.pop(0) if self.keys else -1

    def visible(self, name, prop):
        return 0.0 if self.closed_after is not None and self.polls > self.closed_after else 1.0


def run_with_preview(script):
    camera = FakeCamera(script, FakeClock())
    controller = DryRunController(log=lambda m: None)
    cfg = Config().updated(show_preview=True, mirror=False, max_fps=0.0)
    code = app.run(cfg, controller=controller, tracker=FakeTracker(camera), camera=camera, clock=camera.clock)
    return code, camera, controller


def test_q_quits_while_the_camera_sends_nothing(monkeypatch):
    # The camera drops out after a few frames and never recovers; q is
    # pressed during the dropout and must still be seen.
    window = FakeWindow(monkeypatch, keys=[-1, -1, -1, ord("q")])
    code, camera, _ = run_with_preview(frames(syn.point(), 2) + [DROP] * 200)
    assert code == 0
    assert len(camera.script) > 150  # stopped long before the script ran out
    assert window.polls == 4


def test_closing_the_window_quits_during_a_dropout(monkeypatch):
    FakeWindow(monkeypatch, closed_after=3)
    _, camera, _ = run_with_preview(frames(syn.point(), 2) + [DROP] * 200)
    assert len(camera.script) > 150


def test_space_pauses_during_a_dropout(monkeypatch):
    FakeWindow(monkeypatch, keys=[-1, ord(" ")])
    script = frames(syn.point(), 1) + [DROP] * 3 + frames(syn.point(), 6) + frames(syn.pinch_index(), 4)
    _, _, controller = run_with_preview(script + frames(syn.point(), 8))
    assert [e for e in controller.events if e[0] == "click"] == []


def test_q_quits_with_frames(monkeypatch):
    FakeWindow(monkeypatch, keys=[-1, -1, 27])
    _, camera, _ = run_with_preview(frames(syn.point(), 50))
    assert len(camera.script) == 47


def test_practice_mode_shows_steps_and_n_skips(monkeypatch):
    from airtouch.tutorial import Tutorial

    FakeWindow(monkeypatch, keys=[ord("n"), ord("h"), -1, ord("h")])
    created = []
    original = Tutorial.for_config

    def for_config(cfg):
        created.append(original(cfg))
        return created[-1]

    monkeypatch.setattr(Tutorial, "for_config", staticmethod(for_config))
    camera = FakeCamera(frames(syn.point(), 60), FakeClock())
    controller = DryRunController(log=lambda m: None)
    cfg = Config().updated(show_preview=True, mirror=False, max_fps=0.0)
    code = app.run(
        cfg,
        controller=controller,
        tracker=FakeTracker(camera),
        camera=camera,
        clock=camera.clock,
        practice=True,
    )
    assert code == 0
    tutorial = created[0]
    # "hand" was skipped with n, then a second of pointing finished "move".
    assert tutorial.index >= 2
