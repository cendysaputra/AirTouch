"""End-to-end: scrolling, zoom, swipes and pause through the whole app loop.

Each test feeds a synthetic landmark sequence through the camera, tracker,
gesture engine, action runner and a dry-run controller, the same path the
real app takes, and checks what reached the "mouse and keyboard".
"""

from __future__ import annotations

import pytest

pytest.importorskip("numpy")
pytest.importorskip("cv2")

from airtouch.controller import adjust_keys, current_platform, swipe_hotkey
from tests import synthetic as syn
from tests.fakes import frames, run_script, seconds


def of_kind(controller, kind):
    return [e for e in controller.events if e[0] == kind]


def total(controller, kind):
    return sum(e[1] for e in of_kind(controller, kind))


def test_raising_two_fingers_scrolls_up():
    script = frames(syn.two_fingers(cy=0.6), 6) + seconds(syn.two_fingers(cy=0.45), 0.6)
    controller, _, _ = run_script(script)
    assert total(controller, "scroll") > 0
    assert not of_kind(controller, "click")


def test_lowering_two_fingers_scrolls_down():
    script = frames(syn.two_fingers(cy=0.6), 6) + seconds(syn.two_fingers(cy=0.75), 0.6)
    controller, _, _ = run_script(script)
    assert total(controller, "scroll") < 0


def test_inverted_scroll_flips_the_direction():
    script = frames(syn.two_fingers(cy=0.6), 6) + seconds(syn.two_fingers(cy=0.45), 0.6)
    controller, _, _ = run_script(script, invert_scroll=True)
    assert total(controller, "scroll") < 0


def test_holding_two_fingers_still_does_not_scroll():
    controller, _, _ = run_script(seconds(syn.two_fingers(cy=0.6), 1.0))
    assert of_kind(controller, "scroll") == []
    assert of_kind(controller, "hscroll") == []


def test_moving_two_fingers_sideways_scrolls_horizontally():
    script = frames(syn.two_fingers(cx=0.5), 6) + seconds(syn.two_fingers(cx=0.35), 0.6)
    controller, _, _ = run_script(script)
    assert of_kind(controller, "hscroll")


def test_scrolling_can_be_switched_off():
    script = frames(syn.two_fingers(cy=0.6), 6) + seconds(syn.two_fingers(cy=0.45), 0.6)
    controller, _, _ = run_script(script, scroll_enabled=False)
    assert of_kind(controller, "scroll") == []


def test_raising_three_fingers_zooms_in():
    script = frames(syn.three_fingers(cy=0.6), 6) + seconds(syn.three_fingers(cy=0.45), 0.5)
    controller, _, _ = run_script(script)
    hotkeys = of_kind(controller, "hotkey")
    assert hotkeys
    assert all(keys == adjust_keys("zoom", +1, current_platform()) for _, keys in hotkeys)


def test_lowering_three_fingers_zooms_out():
    script = frames(syn.three_fingers(cy=0.6), 6) + seconds(syn.three_fingers(cy=0.75), 0.5)
    controller, _, _ = run_script(script)
    hotkeys = of_kind(controller, "hotkey")
    assert hotkeys
    assert all(keys == adjust_keys("zoom", -1, current_platform()) for _, keys in hotkeys)


def test_fast_palm_swipe_switches_tab_once():
    sweep = [syn.palm(cx=0.7 - i * 0.06) for i in range(6)]
    script = frames(syn.palm(cx=0.7), 6) + sweep + frames(syn.palm(cx=0.4), 10)
    controller, _, _ = run_script(script)
    hotkeys = [keys for _, keys in of_kind(controller, "hotkey")]
    assert len(hotkeys) == 1
    assert hotkeys[0] in (swipe_hotkey("tab", d, current_platform()) for d in ("next", "previous"))


def test_slow_palm_drift_is_not_a_swipe():
    drift = [syn.palm(cx=0.7 - i * 0.005) for i in range(60)]
    controller, _, _ = run_script(drift)
    assert of_kind(controller, "hotkey") == []


def test_lowering_an_open_palm_does_nothing_by_default():
    drop = [syn.palm(cy=0.5 + i * 0.06) for i in range(6)]
    controller, _, _ = run_script(frames(syn.palm(cy=0.5), 6) + drop + frames(syn.palm(cy=0.86), 6))
    assert of_kind(controller, "hotkey") == []


def test_fist_hold_pauses_and_blocks_clicks():
    script = (
        seconds(syn.fist(), 1.4)
        + frames(syn.point(), 8)
        + frames(syn.pinch_index(), 4)
        + frames(syn.point(), 8)
    )
    controller, _, _ = run_script(script)
    assert of_kind(controller, "click") == []


def test_second_fist_hold_resumes():
    script = (
        seconds(syn.fist(), 1.4)
        + frames(syn.point(), 6)
        + seconds(syn.fist(), 1.4)
        + frames(syn.point(), 8)
        + frames(syn.pinch_index(), 4)
        + frames(syn.point(), 8)
    )
    controller, _, _ = run_script(script)
    assert of_kind(controller, "click") == [("click", "left")]


def test_start_paused_ignores_everything_until_resumed():
    script = frames(syn.point(), 8) + frames(syn.pinch_index(), 4) + frames(syn.point(), 8)
    controller, _, _ = run_script(script, start_paused=True)
    assert controller.events == []


def test_rock_pose_held_left_closes_the_tab():
    from airtouch.controller import menu_hotkey

    script = seconds(syn.rock(cx=0.5), 0.3) + seconds(syn.rock(cx=0.38), 1.6)
    controller, _, _ = run_script(script)
    assert of_kind(controller, "hotkey") == [("hotkey", menu_hotkey("close_tab", current_platform()))]
    assert not of_kind(controller, "click")


def test_rock_pose_moved_left_briefly_closes_nothing():
    script = seconds(syn.rock(cx=0.5), 0.3) + seconds(syn.rock(cx=0.38), 0.6) + seconds(syn.rock(cx=0.5), 1.0)
    controller, _, _ = run_script(script)
    assert of_kind(controller, "hotkey") == []


def test_pinky_up_opens_with_a_double_click():
    script = seconds(syn.pinky(cy=0.7), 0.3) + seconds(syn.pinky(cy=0.58), 1.0)
    controller, _, _ = run_script(script)
    assert of_kind(controller, "double_click") == [("double_click", "left")]
