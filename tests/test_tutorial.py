"""Practice mode steps and the preview texts."""

import pytest

from airtouch.config import Config, ConfigError
from airtouch.gestures import (
    Click,
    GestureSnapshot,
    MenuCommand,
    MouseDown,
    MoveCursor,
    PauseChanged,
    Scroll,
)
from airtouch.texts import STRINGS, text
from airtouch.tutorial import Tutorial, build_steps

SEEN = GestureSnapshot(hand_visible=True)
GONE = GestureSnapshot()

# One action per step, in order.
STEP_ACTIONS = {
    "click": [Click("left")],
    "drag": [MouseDown("left")],
    "right_click": [Click("right")],
    "scroll": [Scroll(1)],
    "window_menu": [MenuCommand("window", "new_tab")],
    "nav_menu": [MenuCommand("nav", "back")],
    "pause": [PauseChanged(True)],
    "resume": [PauseChanged(False)],
}


def hold(tutorial, actions, snapshot, start, seconds):
    t = start
    while t < start + seconds:
        t += 1 / 30
        tutorial.update(actions, snapshot, t)
    return t


def test_default_steps():
    keys = [s.key for s in build_steps(Config())]
    assert keys == ["hand", "move", *STEP_ACTIONS]


def test_switched_off_gestures_are_not_practised():
    cfg = Config(drag_enabled=False, menu_enabled=False, right_click_enabled=False)
    keys = [s.key for s in build_steps(cfg)]
    assert "drag" not in keys and "window_menu" not in keys and "right_click" not in keys


def test_walk_through_every_step():
    tutorial = Tutorial.for_config(Config())
    t = hold(tutorial, [], SEEN, 0.0, 1.2)
    assert tutorial.current.key == "move"
    t = hold(tutorial, [MoveCursor(0.5, 0.5)], SEEN, t, 1.2)
    for key, actions in STEP_ACTIONS.items():
        assert tutorial.current.key == key
        # Unrelated actions don't count.
        tutorial.update([Scroll(1)] if key != "scroll" else [Click("left")], SEEN, t)
        assert tutorial.current.key == key
        t += 0.1
        assert tutorial.update(actions, SEEN, t) is True
    assert tutorial.done
    assert tutorial.current is None
    assert tutorial.update([Click("left")], SEEN, t + 1) is False


def test_hand_step_needs_a_steady_second():
    tutorial = Tutorial.for_config(Config())
    t = hold(tutorial, [], SEEN, 0.0, 0.6)
    assert 0.4 < tutorial.progress < 1.0
    t = hold(tutorial, [], GONE, t, 0.1)  # the hand flickers away: start over
    assert tutorial.progress == 0.0
    hold(tutorial, [], SEEN, t, 1.1)
    assert tutorial.current.key == "move"


def test_skip():
    tutorial = Tutorial.for_config(Config())
    for _ in range(len(tutorial.steps) + 3):
        tutorial.skip()
    assert tutorial.done


def test_every_text_exists_in_both_languages_and_is_ascii():
    assert set(STRINGS["en"]) == set(STRINGS["id"])
    for table in STRINGS.values():
        for value in table.values():
            assert value.isascii(), value


def test_every_step_has_text():
    for step in build_steps(Config()):
        assert text(f"step.{step.key}", "en") != f"step.{step.key}"


def test_text_falls_back_and_formats():
    assert text("practice.title", "id", n=2, total=9).startswith("LATIHAN 2/9")
    assert text("cmd.back", "xx") == "Back"
    assert text("no.such.key") == "no.such.key"


def test_language_is_validated():
    assert Config(language="id").validate().language == "id"
    with pytest.raises(ConfigError):
        Config(language="fr").validate()
