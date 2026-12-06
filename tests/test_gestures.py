import pytest

from airtouch import landmarks as lm
from airtouch.config import Config
from airtouch.gestures import (
    Adjust,
    Click,
    GestureEngine,
    HScroll,
    MouseDown,
    MouseUp,
    MoveCursor,
    PauseChanged,
    Pose,
    Scroll,
    Swipe,
    classify_pose,
)
from tests import synthetic as syn

DT = 1.0 / 30.0  # 30 fps
ASPECT = 1.0


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def tick(self) -> float:
        self.t += DT
        return self.t


def feed(engine: GestureEngine, clock: Clock, hand, frames: int) -> list:
    actions: list = []
    for _ in range(frames):
        actions += engine.update(hand, clock.tick(), ASPECT)
    return actions


def of_type(actions, kind):
    return [a for a in actions if isinstance(a, kind)]


@pytest.fixture
def engine() -> GestureEngine:
    return GestureEngine(Config())


@pytest.fixture
def clock() -> Clock:
    return Clock()


# --- Pose classification -----------------------------------------------------


@pytest.mark.parametrize(
    "builder, expected",
    [
        (syn.point, Pose.POINT),
        (syn.two_fingers, Pose.SCROLL),
        (syn.three_fingers, Pose.THREE),
        (syn.palm, Pose.PALM),
        (syn.fist, Pose.FIST),
        (syn.pinch_index, Pose.POINT),
    ],
)
def test_classify_pose(builder, expected):
    hand = builder()
    fingers = lm.finger_states(hand, 1.15, ASPECT)
    reach = lm.index_reach(hand, ASPECT)
    assert classify_pose(fingers, reach, 1.2) == expected


def test_pose_is_scale_independent():
    for scale in (0.5, 1.0, 1.6):
        hand = syn.point(scale=scale)
        fingers = lm.finger_states(hand, 1.15, ASPECT)
        assert classify_pose(fingers, lm.index_reach(hand, ASPECT), 1.2) == Pose.POINT


def test_wrong_landmark_count_raises(engine):
    with pytest.raises(ValueError):
        engine.update([(0.0, 0.0, 0.0)] * 5, 0.0)


def test_pose_needs_stable_frames(engine, clock):
    feed(engine, clock, syn.point(), 1)
    assert engine.snapshot.pose == Pose.NONE
    feed(engine, clock, syn.point(), 2)
    assert engine.snapshot.pose == Pose.POINT


# --- Cursor ------------------------------------------------------------------


def test_point_moves_cursor_with_index_tip(engine, clock):
    hand = syn.point(cx=0.4, cy=0.7)
    actions = feed(engine, clock, hand, 4)
    moves = of_type(actions, MoveCursor)
    assert moves, "pointing should move the cursor"
    assert moves[0].reset is True
    assert moves[-1].x == pytest.approx(hand[lm.INDEX_TIP][0])
    assert moves[-1].y == pytest.approx(hand[lm.INDEX_TIP][1])
    assert all(not m.reset for m in moves[1:])


def test_small_background_hands_are_ignored(clock):
    engine = GestureEngine(Config(min_hand_size=0.1))
    far = feed(engine, clock, syn.point(scale=0.3), 6)
    assert not far
    assert not engine.snapshot.hand_visible
    near = feed(engine, clock, syn.point(), 6)
    assert of_type(near, MoveCursor)


def test_min_hand_size_is_off_by_default(engine, clock):
    assert of_type(feed(engine, clock, syn.point(scale=0.3), 6), MoveCursor)


def test_cursor_restarts_after_another_pose(engine, clock):
    # Regression: after scrolling (or a pinch) the next cursor move did not ask
    # for a reset, so the relative mapper replayed the hand movement made in
    # between and the cursor jumped.
    feed(engine, clock, syn.point(), 5)
    feed(engine, clock, syn.two_fingers(cy=0.6), 8)
    moves = of_type(feed(engine, clock, syn.point(cy=0.6), 5), MoveCursor)
    assert moves[0].reset
    assert not any(m.reset for m in moves[1:])


def test_cursor_restarts_after_a_pinch_freeze(engine, clock):
    feed(engine, clock, syn.point(), 5)
    feed(engine, clock, syn.pinch_index(), 4)
    moves = of_type(feed(engine, clock, syn.point(cx=0.55), 4), MoveCursor)
    assert moves and moves[0].reset


def test_other_poses_do_not_move_cursor(engine, clock):
    for builder in (syn.two_fingers, syn.palm, syn.fist):
        e = GestureEngine(Config())
        assert not of_type(feed(e, clock, builder(), 6), MoveCursor)


def test_cursor_freezes_while_pinching(engine, clock):
    feed(engine, clock, syn.point(), 4)
    actions = feed(engine, clock, syn.pinch_index(), 3)
    assert not of_type(actions, MoveCursor)
    assert engine.snapshot.cursor_frozen


# --- Click and drag -----------------------------------------------------------


def test_quick_pinch_clicks_once_on_release(engine, clock):
    feed(engine, clock, syn.point(), 4)
    during = feed(engine, clock, syn.pinch_index(), 4)
    assert not of_type(during, Click), "click fires on release, not on press"
    after = feed(engine, clock, syn.point(), 3)
    clicks = of_type(after, Click)
    assert clicks == [Click("left")]


def test_single_frame_pinch_glitch_does_not_click(engine, clock):
    cfg = Config(pinch_min_frames=2)
    engine = GestureEngine(cfg)
    feed(engine, clock, syn.point(), 4)
    feed(engine, clock, syn.pinch_index(), 1)
    after = feed(engine, clock, syn.point(), 3)
    assert not of_type(after, Click)


def test_long_pinch_drags(engine, clock):
    feed(engine, clock, syn.point(), 4)
    hold = feed(engine, clock, syn.pinch_index(), 20)  # ~0.66 s
    assert of_type(hold, MouseDown) == [MouseDown("left")]
    assert engine.snapshot.dragging
    moved = feed(engine, clock, syn.pinch_index(cx=0.6), 3)
    assert of_type(moved, MoveCursor), "cursor follows the hand while dragging"
    release = feed(engine, clock, syn.point(cx=0.6), 2)
    assert of_type(release, MouseUp) == [MouseUp("left")]
    assert not of_type(release, Click), "ending a drag must not click"


def test_click_cooldown(clock):
    engine = GestureEngine(Config(click_cooldown_seconds=1.0, pose_stable_frames=1))
    clicks = []
    for _ in range(3):
        clicks += of_type(feed(engine, clock, syn.pinch_index(), 3), Click)
        clicks += of_type(feed(engine, clock, syn.point(), 3), Click)
    assert len(clicks) == 1


def test_right_click(engine, clock):
    feed(engine, clock, syn.fist(), 2)
    feed(engine, clock, syn.pinch_middle(), 3)
    after = feed(engine, clock, syn.make_hand(index=False, middle=True), 3)
    assert of_type(after, Click) == [Click("right")]


def test_right_click_can_be_disabled(clock):
    engine = GestureEngine(Config(right_click_enabled=False))
    feed(engine, clock, syn.pinch_middle(), 3)
    after = feed(engine, clock, syn.make_hand(middle=True), 3)
    assert not of_type(after, Click)


def test_click_can_be_disabled_while_drag_still_works(clock):
    engine = GestureEngine(Config(click_enabled=False))
    feed(engine, clock, syn.point(), 4)
    feed(engine, clock, syn.pinch_index(), 4)
    assert not of_type(feed(engine, clock, syn.point(), 3), Click)
    hold = feed(engine, clock, syn.pinch_index(), 20)
    assert of_type(hold, MouseDown) == [MouseDown("left")]


def test_drag_can_be_disabled(clock):
    engine = GestureEngine(Config(drag_enabled=False))
    feed(engine, clock, syn.point(), 4)
    hold = feed(engine, clock, syn.pinch_index(), 20)
    assert not of_type(hold, MouseDown)
    assert not engine.snapshot.dragging
    # A long pinch is then just a slow click.
    assert of_type(feed(engine, clock, syn.point(), 3), Click) == [Click("left")]


def test_no_pinch_tracking_when_click_and_drag_are_off(clock):
    engine = GestureEngine(Config(click_enabled=False, drag_enabled=False))
    feed(engine, clock, syn.point(), 4)
    feed(engine, clock, syn.pinch_index(), 4)
    assert engine.snapshot.pinching is None


def test_fist_never_clicks(engine, clock):
    feed(engine, clock, syn.point(), 4)
    actions = feed(engine, clock, syn.fist(), 10)
    actions += feed(engine, clock, syn.point(), 4)
    assert not of_type(actions, Click)


def test_pinch_collapsing_into_fist_cancels_without_click(engine, clock):
    feed(engine, clock, syn.point(), 4)
    feed(engine, clock, syn.pinch_index(), 3)
    actions = feed(engine, clock, syn.fist(), 3)
    actions += feed(engine, clock, syn.point(), 3)
    assert not of_type(actions, Click)


# --- Dwell click ---------------------------------------------------------------


def test_dwell_click_fires_once_per_stop(clock):
    engine = GestureEngine(Config(dwell_click_enabled=True, dwell_seconds=1.0))
    actions = feed(engine, clock, syn.point(cx=0.4), 45)  # 1.5 s still
    assert of_type(actions, Click) == [Click("left")]
    more = feed(engine, clock, syn.point(cx=0.4), 45)
    assert not of_type(more, Click), "staying still doesn't click again"

    feed(engine, clock, syn.point(cx=0.55), 3)  # move away
    again = feed(engine, clock, syn.point(cx=0.55), 45)
    assert of_type(again, Click) == [Click("left")]


def test_dwell_progress_is_reported(clock):
    engine = GestureEngine(Config(dwell_click_enabled=True, dwell_seconds=1.0))
    feed(engine, clock, syn.point(), 15)
    assert 0.2 < engine.snapshot.dwell_progress < 0.7


def test_dwell_click_is_off_by_default(clock):
    engine = GestureEngine(Config())
    assert not of_type(feed(engine, clock, syn.point(), 90), Click)


def test_moving_hand_never_dwell_clicks(clock):
    engine = GestureEngine(Config(dwell_click_enabled=True, dwell_seconds=0.5))
    actions = []
    for i in range(90):
        actions += engine.update(syn.point(cx=0.3 + 0.004 * i), clock.tick(), ASPECT)
    assert not of_type(actions, Click)


# --- Scroll -------------------------------------------------------------------


def test_joystick_scroll_up_and_down(clock):
    engine = GestureEngine(Config(scroll_mode="joystick"))
    feed(engine, clock, syn.two_fingers(cy=0.8), 4)  # sets the reference
    up = sum(a.clicks for a in of_type(feed(engine, clock, syn.two_fingers(cy=0.6), 30), Scroll))
    assert up > 0

    engine = GestureEngine(Config(scroll_mode="joystick"))
    feed(engine, clock, syn.two_fingers(cy=0.6), 4)
    down = sum(a.clicks for a in of_type(feed(engine, clock, syn.two_fingers(cy=0.8), 30), Scroll))
    assert down < 0


def test_scroll_can_be_disabled(clock):
    engine = GestureEngine(Config(scroll_enabled=False))
    feed(engine, clock, syn.two_fingers(cy=0.8), 4)
    actions = feed(engine, clock, syn.two_fingers(cy=0.5), 30)
    assert not of_type(actions, Scroll)
    assert not of_type(actions, HScroll)


def test_scroll_deadzone(clock):
    engine = GestureEngine(Config(scroll_deadzone=0.05))
    feed(engine, clock, syn.two_fingers(cy=0.8), 4)
    actions = feed(engine, clock, syn.two_fingers(cy=0.78), 30)
    assert not of_type(actions, Scroll)


def test_invert_scroll(clock):
    engine = GestureEngine(Config(invert_scroll=True))
    feed(engine, clock, syn.two_fingers(cy=0.8), 4)
    total = sum(a.clicks for a in of_type(feed(engine, clock, syn.two_fingers(cy=0.6), 30), Scroll))
    assert total < 0


def test_drag_scroll_follows_hand(clock):
    engine = GestureEngine(Config(scroll_mode="drag", scroll_drag_gain=40.0))
    feed(engine, clock, syn.two_fingers(cy=0.8), 4)
    actions = []
    y = 0.8
    for _ in range(10):
        y -= 0.02
        actions += engine.update(syn.two_fingers(cy=y), clock.tick(), ASPECT)
    total = sum(a.clicks for a in of_type(actions, Scroll))
    # Hand moved up 0.2 of the frame -> about 8 notches, page follows (scroll down).
    assert total == pytest.approx(-8, abs=1)


def test_sideways_two_fingers_scroll_horizontally(clock):
    engine = GestureEngine(Config())
    feed(engine, clock, syn.two_fingers(cx=0.4), 4)
    actions = feed(engine, clock, syn.two_fingers(cx=0.6), 30)
    assert sum(a.clicks for a in of_type(actions, HScroll)) > 0
    assert not of_type(actions, Scroll)

    engine = GestureEngine(Config())
    feed(engine, clock, syn.two_fingers(cx=0.6), 4)
    left = sum(a.clicks for a in of_type(feed(engine, clock, syn.two_fingers(cx=0.4), 30), HScroll))
    assert left < 0


def test_horizontal_scroll_can_be_disabled(clock):
    engine = GestureEngine(Config(horizontal_scroll_enabled=False))
    feed(engine, clock, syn.two_fingers(cx=0.4), 4)
    assert not of_type(feed(engine, clock, syn.two_fingers(cx=0.6), 30), HScroll)


def test_mostly_vertical_movement_only_scrolls_vertically(clock):
    engine = GestureEngine(Config())
    feed(engine, clock, syn.two_fingers(cx=0.5, cy=0.8), 4)
    actions = feed(engine, clock, syn.two_fingers(cx=0.55, cy=0.6), 30)
    assert of_type(actions, Scroll)
    assert not of_type(actions, HScroll)


# --- Three fingers -------------------------------------------------------------


def test_raising_three_fingers_adjusts_up_with_repeat(clock):
    engine = GestureEngine(Config(three_finger_repeat_seconds=0.3))
    feed(engine, clock, syn.three_fingers(cy=0.8), 4)
    steps = of_type(feed(engine, clock, syn.three_fingers(cy=0.65), 30), Adjust)  # 1 second
    assert steps and all(step.direction == 1 for step in steps)
    assert 3 <= len(steps) <= 4


def test_lowering_three_fingers_adjusts_down(clock):
    engine = GestureEngine(Config())
    feed(engine, clock, syn.three_fingers(cy=0.65), 4)
    steps = of_type(feed(engine, clock, syn.three_fingers(cy=0.8), 10), Adjust)
    assert steps and steps[0] == Adjust(-1)


def test_three_finger_deadzone_and_disable(clock):
    engine = GestureEngine(Config(three_finger_deadzone=0.06))
    feed(engine, clock, syn.three_fingers(cy=0.8), 4)
    assert not of_type(feed(engine, clock, syn.three_fingers(cy=0.77), 20), Adjust)

    engine = GestureEngine(Config(three_finger_enabled=False))
    feed(engine, clock, syn.three_fingers(cy=0.8), 4)
    assert not of_type(feed(engine, clock, syn.three_fingers(cy=0.6), 20), Adjust)


# --- Swipe --------------------------------------------------------------------


def _swipe(engine, clock, start, end, steps=8):
    actions = feed(engine, clock, syn.palm(cx=start), 4)
    for i in range(1, steps + 1):
        x = start + (end - start) * i / steps
        actions += engine.update(syn.palm(cx=x), clock.tick(), ASPECT)
    return of_type(actions, Swipe)


def test_swipe_right_is_next(engine, clock):
    assert _swipe(engine, clock, 0.3, 0.65) == [Swipe("next")]


def test_swipe_left_is_previous(engine, clock):
    assert _swipe(engine, clock, 0.7, 0.35) == [Swipe("previous")]


def test_swipe_invert(clock):
    engine = GestureEngine(Config(swipe_invert=True))
    assert _swipe(engine, clock, 0.3, 0.65) == [Swipe("previous")]


def test_slow_palm_drift_is_not_a_swipe(engine, clock):
    assert _swipe(engine, clock, 0.3, 0.65, steps=60) == []


def test_swipe_cooldown(engine, clock):
    first = _swipe(engine, clock, 0.3, 0.65)
    second = _swipe(engine, clock, 0.65, 0.3)
    assert first == [Swipe("next")]
    assert second == [], "a swipe right after another one is ignored"


def _vertical_swipe(engine, clock, start, end, steps=8):
    actions = feed(engine, clock, syn.palm(cy=start), 4)
    for i in range(1, steps + 1):
        y = start + (end - start) * i / steps
        actions += engine.update(syn.palm(cy=y), clock.tick(), ASPECT)
    return of_type(actions, Swipe)


def test_vertical_swipes(clock):
    cfg = Config(swipe_vertical_enabled=True)
    assert _vertical_swipe(GestureEngine(cfg), clock, 0.9, 0.6) == [Swipe("up")]
    assert _vertical_swipe(GestureEngine(cfg), clock, 0.6, 0.9) == [Swipe("down")]


def test_vertical_swipes_are_off_by_default(clock):
    # Lowering an open hand to rest must not trigger "show desktop".
    assert _vertical_swipe(GestureEngine(Config()), clock, 0.6, 0.9) == []
    assert _vertical_swipe(GestureEngine(Config()), clock, 0.9, 0.6) == []


def test_swipe_disabled(clock):
    engine = GestureEngine(Config(swipe_enabled=False))
    assert _swipe(engine, clock, 0.3, 0.65) == []


# --- Pause --------------------------------------------------------------------


def test_fist_hold_toggles_pause(engine, clock):
    actions = feed(engine, clock, syn.fist(), 40)  # ~1.3 s
    assert of_type(actions, PauseChanged) == [PauseChanged(True)]
    assert engine.paused

    # While paused nothing else happens.
    assert not of_type(feed(engine, clock, syn.point(), 10), MoveCursor)

    actions = feed(engine, clock, syn.fist(), 40)
    assert of_type(actions, PauseChanged) == [PauseChanged(False)]
    assert not engine.paused


def test_fist_must_be_released_before_toggling_again(engine, clock):
    actions = feed(engine, clock, syn.fist(), 120)  # 4 seconds
    assert len(of_type(actions, PauseChanged)) == 1


def test_short_fist_does_not_pause(engine, clock):
    actions = feed(engine, clock, syn.fist(), 15)
    assert not of_type(actions, PauseChanged)


def test_pause_gesture_disabled(clock):
    engine = GestureEngine(Config(pause_gesture_enabled=False))
    assert not of_type(feed(engine, clock, syn.fist(), 60), PauseChanged)


def test_start_paused(clock):
    engine = GestureEngine(Config(start_paused=True))
    assert engine.paused
    assert not of_type(feed(engine, clock, syn.point(), 10), MoveCursor)


def test_pausing_releases_drag(engine, clock):
    feed(engine, clock, syn.point(), 4)
    feed(engine, clock, syn.pinch_index(), 20)
    assert engine.snapshot.dragging
    actions = engine.set_paused(True)
    assert actions == [MouseUp("left"), PauseChanged(True)]


# --- Losing the hand ----------------------------------------------------------


def test_lost_hand_releases_drag_after_grace(engine, clock):
    feed(engine, clock, syn.point(), 4)
    feed(engine, clock, syn.pinch_index(), 20)
    assert engine.snapshot.dragging
    short = feed(engine, clock, None, 3)  # 0.1 s dropout
    assert not of_type(short, MouseUp)
    assert engine.snapshot.dragging
    longer = feed(engine, clock, None, 15)
    assert of_type(longer, MouseUp) == [MouseUp("left")]
    assert not engine.snapshot.hand_visible


def test_cursor_resets_after_hand_returns(engine, clock):
    feed(engine, clock, syn.point(), 5)
    feed(engine, clock, None, 20)
    moves = of_type(feed(engine, clock, syn.point(cx=0.3), 5), MoveCursor)
    assert moves and moves[0].reset
