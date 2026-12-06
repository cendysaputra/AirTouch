"""End-to-end: clicks and drags through the whole app loop."""

from __future__ import annotations

import pytest

pytest.importorskip("numpy")
pytest.importorskip("cv2")

from airtouch.config import Config
from tests import synthetic as syn
from tests.fakes import DROP, frames, kinds, run_script, seconds


def clicks(controller):
    return [e for e in controller.events if e[0] == "click"]


def test_pinch_tap_is_one_left_click():
    script = frames(syn.point(), 8) + frames(syn.pinch_index(), 4) + frames(syn.point(), 8)
    controller, _, _ = run_script(script)
    assert clicks(controller) == [("click", "left")]


def test_thumb_to_middle_is_a_right_click():
    script = frames(syn.fist(), 4) + frames(syn.pinch_middle(), 4) + frames(syn.make_hand(middle=True), 6)
    controller, _, _ = run_script(script)
    assert clicks(controller) == [("click", "right")]


def test_pinch_hold_drags_and_drops():
    script = (
        frames(syn.point(), 8)
        + seconds(syn.pinch_index(), 0.8)
        + [syn.pinch_index(cx=0.5 + i * 0.01) for i in range(10)]
        + frames(syn.point(cx=0.6), 6)
    )
    controller, _, _ = run_script(script)
    events = kinds(controller)
    assert "down" in events and "up" in events
    assert events.index("down") < events.index("up")
    assert "move" in events[events.index("down") : events.index("up")], "the cursor moves while dragging"
    assert clicks(controller) == [], "ending a drag is not a click"


def test_drag_is_released_when_the_camera_stops_sending_frames():
    # Regression: frames that never arrived were skipped without telling the
    # engine, so the mouse button stayed down for as long as the camera was away.
    script = frames(syn.point(), 8) + seconds(syn.pinch_index(), 0.8) + [DROP] * 30
    controller, _, _ = run_script(script)
    events = kinds(controller)
    assert events.count("down") == 1
    assert events[-1] == "up"


def test_dwell_click_profile_clicks_without_pinching():
    script = frames(syn.point(cx=0.4), 5) + seconds(syn.point(cx=0.5), 1.6)
    controller, _, _ = run_script(script, Config(dwell_click_enabled=True, dwell_seconds=1.0))
    assert clicks(controller) == [("click", "left")]


def test_fist_never_clicks():
    script = frames(syn.point(), 8) + seconds(syn.fist(), 0.6) + frames(syn.point(), 8)
    controller, _, _ = run_script(script)
    assert clicks(controller) == []
