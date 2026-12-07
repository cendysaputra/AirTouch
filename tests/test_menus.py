"""Gesture menus: rock pose = window menu, pinky = navigation menu."""

import pytest

from airtouch import landmarks as lm
from airtouch.config import Config, ConfigError, menu_command
from airtouch.gestures import Click, GestureEngine, MenuCommand, MoveCursor, Pose, classify_pose
from tests import synthetic as syn

DT = 1.0 / 30.0


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def tick(self) -> float:
        self.t += DT
        return self.t


def feed(engine, clock, hand, seconds: float) -> list:
    actions: list = []
    for _ in range(round(seconds / DT)):
        actions += engine.update(hand, clock.tick(), 1.0)
    return actions


def commands(actions):
    return [(a.menu, a.command) for a in actions if isinstance(a, MenuCommand)]


@pytest.fixture
def engine():
    return GestureEngine(Config())


@pytest.fixture
def clock():
    return Clock()


def test_rock_and_pinky_poses_are_recognised():
    rock = lm.finger_states(syn.rock(), 1.15)
    pinky = lm.finger_states(syn.pinky(), 1.15)
    assert classify_pose(rock, lm.index_reach(syn.rock()), 1.2) == Pose.ROCK
    assert classify_pose(pinky, lm.index_reach(syn.pinky()), 1.2) == Pose.PINKY


def test_holding_the_rock_pose_still_does_nothing(engine, clock):
    assert commands(feed(engine, clock, syn.rock(), 3.0)) == []
    menu = engine.snapshot.menu
    assert menu is not None and menu.menu == "window" and menu.choice is None


def test_rock_left_and_hold_closes_the_tab_after_the_long_hold(engine, clock):
    feed(engine, clock, syn.rock(cx=0.5), 0.3)
    # Picked but not held long enough: the close needs menu_danger_seconds.
    actions = feed(engine, clock, syn.rock(cx=0.38), 0.9)
    assert commands(actions) == []
    assert engine.snapshot.menu.danger
    assert 0.5 < engine.snapshot.menu.progress < 1.0
    actions = feed(engine, clock, syn.rock(cx=0.38), 0.5)
    assert commands(actions) == [("window", "close_tab")]


def test_close_runs_only_once_per_hold(engine, clock):
    feed(engine, clock, syn.rock(cx=0.5), 0.3)
    actions = feed(engine, clock, syn.rock(cx=0.38), 4.0)
    assert commands(actions) == [("window", "close_tab")]


def test_back_to_centre_rearms_the_menu(engine, clock):
    feed(engine, clock, syn.pinky(cx=0.5), 0.3)
    first = feed(engine, clock, syn.pinky(cx=0.38), 0.9)
    feed(engine, clock, syn.pinky(cx=0.5), 0.3)
    second = feed(engine, clock, syn.pinky(cx=0.38), 0.9)
    assert commands(first + second) == [("nav", "back"), ("nav", "back")]


@pytest.mark.parametrize(
    "dx, dy, expected",
    [
        (0.12, 0.0, ("window", "new_tab")),
        (0.0, -0.12, ("window", "maximize")),
        (0.0, 0.12, ("window", "minimize")),
    ],
)
def test_window_menu_directions(engine, clock, dx, dy, expected):
    feed(engine, clock, syn.rock(cx=0.5, cy=0.7), 0.3)
    actions = feed(engine, clock, syn.rock(cx=0.5 + dx, cy=0.7 + dy), 1.0)
    assert commands(actions) == [expected]


@pytest.mark.parametrize(
    "dx, dy, expected",
    [
        (0.12, 0.0, ("nav", "forward")),
        (0.0, -0.12, ("nav", "open")),
        (0.0, 0.12, ("nav", "reopen_tab")),
    ],
)
def test_nav_menu_directions(engine, clock, dx, dy, expected):
    feed(engine, clock, syn.pinky(cx=0.5, cy=0.7), 0.3)
    actions = feed(engine, clock, syn.pinky(cx=0.5 + dx, cy=0.7 + dy), 1.0)
    assert commands(actions) == [expected]


def test_leaving_the_pose_cancels(engine, clock):
    feed(engine, clock, syn.rock(cx=0.5), 0.3)
    feed(engine, clock, syn.rock(cx=0.38), 0.8)
    actions = feed(engine, clock, syn.point(cx=0.38), 1.0)
    assert commands(actions) == []
    assert engine.snapshot.menu is None


def test_small_wobble_does_not_pick_an_entry(engine, clock):
    feed(engine, clock, syn.rock(cx=0.5), 0.3)
    assert commands(feed(engine, clock, syn.rock(cx=0.46, cy=0.82), 3.0)) == []


def test_menus_never_click_or_move_the_cursor(engine, clock):
    feed(engine, clock, syn.point(), 0.3)
    actions = feed(engine, clock, syn.rock(cx=0.5), 0.3) + feed(engine, clock, syn.rock(cx=0.62), 1.0)
    assert not [a for a in actions if isinstance(a, Click)]
    # Only cursor moves from the pointing frames before the pose settled.
    assert len([a for a in actions if isinstance(a, MoveCursor)]) <= 3


def test_menus_can_be_switched_off(clock):
    engine = GestureEngine(Config(menu_enabled=False))
    feed(engine, clock, syn.rock(cx=0.5), 0.3)
    assert commands(feed(engine, clock, syn.rock(cx=0.38), 2.0)) == []
    assert engine.snapshot.menu is None


def test_menu_entries_are_configurable(clock):
    engine = GestureEngine(Config(window_menu_left="close_window", nav_menu_up="none"))
    feed(engine, clock, syn.rock(cx=0.5), 0.3)
    assert commands(feed(engine, clock, syn.rock(cx=0.38), 1.5)) == [("window", "close_window")]
    feed(engine, clock, syn.pinky(cx=0.5, cy=0.7), 0.3)
    assert commands(feed(engine, clock, syn.pinky(cx=0.5, cy=0.58), 1.5)) == []


def test_menu_hold_times_follow_the_settings(clock):
    engine = GestureEngine(Config(menu_confirm_seconds=0.2, menu_danger_seconds=0.3))
    feed(engine, clock, syn.rock(cx=0.5), 0.3)
    assert commands(feed(engine, clock, syn.rock(cx=0.38), 0.45)) == [("window", "close_tab")]


def test_menus_are_ignored_while_paused(clock):
    engine = GestureEngine(Config(start_paused=True))
    feed(engine, clock, syn.rock(cx=0.5), 0.3)
    assert commands(feed(engine, clock, syn.rock(cx=0.38), 2.0)) == []


def test_menu_command_lookup_and_validation():
    cfg = Config()
    assert menu_command(cfg, "window", "left") == "close_tab"
    assert menu_command(cfg, "nav", "up") == "open"
    with pytest.raises(ConfigError):
        Config(window_menu_up="explode").validate()
    with pytest.raises(ConfigError):
        Config(menu_confirm_seconds=1.0, menu_danger_seconds=0.5).validate()
