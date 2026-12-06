"""End-to-end: synthetic hands through the whole app loop (camera -> engine -> controller)."""

from __future__ import annotations

import pytest

pytest.importorskip("numpy")
pytest.importorskip("cv2")

from airtouch.config import Config
from tests import synthetic as syn
from tests.fakes import DROP, frames, kinds, run_script


def moves(controller):
    return [(e[1], e[2]) for e in controller.events if e[0] == "move"]


def test_pointing_moves_the_cursor_across_the_screen():
    script = [syn.point(cx=0.3 + i * 0.01, cy=0.8) for i in range(30)]
    controller, camera, tracker = run_script(script)
    xs = [x for x, _ in moves(controller)]
    assert len(xs) > 10
    assert xs[-1] > xs[0], "moving the hand right moves the cursor right"
    assert all(1 <= x <= 1918 for x in xs)
    assert camera.released and tracker.closed


def test_no_hand_means_no_input():
    controller, _, _ = run_script(frames(None, 30))
    assert controller.events == []


def test_cursor_never_reaches_a_failsafe_corner():
    script = [syn.point(cx=0.0, cy=0.2)] * 10 + [syn.point(cx=1.0, cy=1.0)] * 10
    controller, _, _ = run_script(script)
    for x, y in moves(controller):
        assert (x, y) not in {(0, 0), (1919, 0), (0, 1079), (1919, 1079)}


def test_relative_mode_does_not_jump_when_the_hand_returns_elsewhere():
    script = frames(syn.point(cx=0.5), 10) + frames(None, 15) + frames(syn.point(cx=0.2), 10)
    controller, _, _ = run_script(script, Config(cursor_mode="relative"))
    positions = moves(controller)
    assert positions, "the cursor moved"
    xs = [x for x, _ in positions]
    assert max(xs) - min(xs) < 50


def test_camera_dropouts_are_survived():
    script = frames(syn.point(), 5) + [DROP] * 5 + frames(syn.point(cx=0.6), 10)
    controller, _, _ = run_script(script)
    assert "move" in kinds(controller)


def test_hand_selection_ignores_the_other_hand():
    # The fake tracker labels the hand "Right". MediaPipe labels assume a
    # mirrored image and these frames are not mirrored, so it is really the
    # left hand: following the right hand must ignore it.
    ignored, _, _ = run_script(frames(syn.point(), 20), Config(hand="right"))
    assert ignored.events == []
    followed, _, _ = run_script(frames(syn.point(), 20), Config(hand="left"))
    assert followed.events


def test_relative_cursor_stays_put_after_scrolling():
    # Point, then scroll with two fingers while the hand drifts down, then point
    # again: the cursor must continue from where it was, not jump.
    script = (
        frames(syn.point(cy=0.6), 10)
        + [syn.two_fingers(cy=0.6 + i * 0.01) for i in range(15)]
        + frames(syn.point(cy=0.75), 10)
    )
    controller, _, _ = run_script(script, Config(cursor_mode="relative"))
    ys = [y for _, y in moves(controller)]
    assert max(ys) - min(ys) < 40
