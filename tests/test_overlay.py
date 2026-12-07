"""Smoke tests for the preview overlay (skipped when OpenCV is missing)."""

from __future__ import annotations

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")

from airtouch import overlay  # noqa: E402
from airtouch.gestures import GestureSnapshot, MenuState, Pose  # noqa: E402
from tests.synthetic import make_hand  # noqa: E402

REGION = (0.15, 0.1, 0.85, 0.8)


def _frame():
    return np.zeros((240, 320, 3), dtype=np.uint8)


@pytest.mark.parametrize(
    "snapshot",
    [
        GestureSnapshot(),
        GestureSnapshot(hand_visible=True, pose=Pose.POINT),
        GestureSnapshot(hand_visible=True, pose=Pose.POINT, dwell_progress=0.5),
        GestureSnapshot(hand_visible=True, pose=Pose.POINT, pinching="left", cursor_frozen=True),
        GestureSnapshot(hand_visible=True, pose=Pose.POINT, pinching="left", dragging=True),
        GestureSnapshot(hand_visible=True, pose=Pose.THREE),
        GestureSnapshot(hand_visible=True, pose=Pose.FIST, pause_progress=0.4),
        GestureSnapshot(hand_visible=True, paused=True),
    ],
)
def test_render_draws_without_errors(snapshot):
    frame = _frame()
    out = overlay.render(frame, make_hand(index=True), snapshot, REGION, fps=29.7)
    assert out is frame
    assert frame.any()


def test_render_without_hand_still_draws_status():
    frame = _frame()
    overlay.render(frame, None, GestureSnapshot(), REGION, fps=0.0, message="hello")
    assert frame[-10:].any()  # footer bar text


def test_every_pose_has_a_label():
    for pose in Pose:
        if pose is not Pose.NONE:
            assert pose in overlay.POSE_LABELS


MENUS = {
    "window": {"left": "close_tab", "right": "new_tab", "up": "maximize", "down": "minimize"},
    "nav": {"left": "back", "right": "forward", "up": "open", "down": "none"},
}


@pytest.mark.parametrize(
    "menu",
    [
        MenuState("window", (0.5, 0.5), (0.0, 0.0)),
        MenuState("window", (0.5, 0.5), (-0.1, 0.0), "left", "close_tab", 0.5, danger=True),
        MenuState("nav", (0.1, 0.9), (0.0, -0.1), "up", "open", 1.0, done=True),
        MenuState("nav", (0.9, 0.1), (0.0, 0.1), "down", "none"),
    ],
)
def test_menus_draw_without_errors(menu):
    frame = _frame()
    snapshot = GestureSnapshot(hand_visible=True, pose=Pose.ROCK, menu=menu)
    overlay.render(frame, make_hand(index=True, pinky=True), snapshot, REGION, 30.0, menus=MENUS)
    assert frame.any()


def test_every_menu_command_has_a_label():
    from airtouch.config import MENU_COMMANDS

    assert set(MENU_COMMANDS) <= set(overlay.COMMAND_LABELS)


@pytest.mark.parametrize("lang", ["en", "id"])
def test_guide_and_practice_draw_in_both_languages(lang):
    from airtouch.config import Config

    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    snapshot = GestureSnapshot(hand_visible=True, pose=Pose.POINT)
    overlay.render(
        frame,
        make_hand(index=True),
        snapshot,
        REGION,
        30.0,
        lang=lang,
        guide=overlay.guide_keys(Config()),
        practice=("step.click", 3, 10, 0.0),
    )
    assert frame[50:200, -150:].any()  # the guide
    overlay.render(frame, None, GestureSnapshot(), REGION, 30.0, lang=lang, practice=(None, 11, 10, 0.0))


def test_guide_lists_only_switched_on_gestures():
    from airtouch.config import Config

    keys = overlay.guide_keys(Config(menu_enabled=False, swipe_enabled=False, dwell_click_enabled=True))
    assert "guide.rock" not in keys and "guide.palm" not in keys
    assert "guide.dwell" in keys
