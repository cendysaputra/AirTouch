"""End-to-end: every command-line option and profile runs a dry-run session.

``main()`` is called exactly as the ``airtouch`` command would call it. Only
the webcam and MediaPipe are swapped for fakes that play a scripted hand.
"""

from __future__ import annotations

import pytest

pytest.importorskip("numpy")
pytest.importorskip("cv2")

from airtouch import app, hand_tracker
from airtouch.profiles import profile_names
from tests import synthetic as syn
from tests.fakes import FakeCamera, FakeClock, FakeTracker, frames, seconds

# A bit of everything: point and move, tap, scroll, palm, fist.
SESSION = (
    [syn.point(cx=0.4 + i * 0.01) for i in range(12)]
    + frames(syn.pinch_index(), 4)
    + frames(syn.point(), 8)
    + frames(syn.two_fingers(cy=0.6), 6)
    + seconds(syn.two_fingers(cy=0.45), 0.4)
    + frames(syn.palm(), 6)
    + seconds(syn.fist(), 0.5)
    + [None] * 4
)

# Options that end the program before a session starts are tested elsewhere.
NOT_A_SESSION = {"--help", "--version", "--show-config", "--save-config", "--list-cameras", "--check"}

SESSION_ARGS = [
    ["--camera", "1"],
    ["--width", "320", "--height", "240"],
    ["--model", "unused-because-the-tracker-is-fake.task"],
    ["--hand", "left"],
    ["--hand", "right"],
    ["--hand", "any"],
    ["--max-fps", "1000"],
    ["--no-mirror"],
    ["--verbose"],
    ["--margin", "0.2"],
    ["--smoothing", "0.6"],
    ["--precision", "0.3"],
    ["--precision", "1"],
    ["--cursor-mode", "relative"],
    ["--cursor-mode", "absolute"],
    ["--swipe", "app"],
    ["--swipe", "desktop"],
    ["--no-swipe"],
    ["--scroll-mode", "drag"],
    ["--invert-scroll"],
    ["--log-level", "debug"],
    ["--log-level", "error"],
    ["--start-paused"],
    ["--practice"],
    ["--practice", "--lang", "id"],
    ["--lang", "id"],
    ["--lang", "en"],
    ["--no-guide"],
    *(["--profile", name] for name in profile_names()),
]


class NoWait:
    def __init__(self, max_fps: float) -> None:
        self.max_fps = max_fps

    def wait(self) -> None:
        pass


@pytest.fixture
def session(monkeypatch, tmp_path):
    """Run ``airtouch --dry-run --no-preview <args>`` over SESSION."""

    def run(args, script=SESSION, label="Left"):
        camera = FakeCamera(script, FakeClock())
        controllers = []
        original = app.create_controller

        def create_controller(dry_run, verbose=False):
            assert dry_run, "the session must not touch the real mouse"
            controllers.append(original(dry_run, verbose))
            return controllers[-1]

        # Run on the fake camera's clock: 30 fps of scripted time, no real
        # waiting. Real frame pacing (--max-fps, the laptop profile's 20 fps
        # cap) would only make the tests slow.
        original_run = app.run
        monkeypatch.setattr(app, "run", lambda cfg, **kw: original_run(cfg, clock=camera.clock, **kw))
        monkeypatch.setattr(app, "FrameLimiter", NoWait)
        monkeypatch.setattr(app, "create_camera", lambda cfg: camera)
        monkeypatch.setattr(hand_tracker, "HandTracker", lambda *a, **k: FakeTracker(camera, label))
        monkeypatch.setattr(app, "create_controller", create_controller)
        code = app.main(["--dry-run", "--no-preview", "--log-file", str(tmp_path / "airtouch.log"), *args])
        return code, controllers[0], camera

    return run


@pytest.mark.parametrize("args", SESSION_ARGS, ids=" ".join)
def test_option_runs_a_dry_run_session(session, args):
    code, _, camera = session(args)
    assert code == 0
    assert camera.released
    assert camera.script == []  # the whole session was played


def test_default_session_moves_clicks_and_scrolls(session):
    code, controller, _ = session([])
    kinds = {event[0] for event in controller.events}
    assert code == 0
    assert {"move", "click", "scroll"} <= kinds


def test_every_option_is_covered():
    tested = {arg for args in SESSION_ARGS for arg in args if arg.startswith("--")}
    tested |= NOT_A_SESSION | {"--dry-run", "--no-preview", "--log-file", "--config"}
    options = {opt for action in app.build_parser()._actions for opt in action.option_strings}
    options.discard("-h")
    assert options - tested == set(), "add the new option to SESSION_ARGS"


def test_config_file_session(session, tmp_path):
    config = tmp_path / "settings.json"
    assert app.main(["--save-config", str(config), "--profile", "precise"]) == 0
    code, controller, _ = session(["--config", str(config)])
    assert code == 0
    assert controller.events
