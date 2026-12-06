import pytest

from airtouch.gestures import Adjust, Click, HScroll, MouseDown, MoveCursor, PauseChanged, Scroll, Swipe
from airtouch.stats import SessionStats


def test_empty_session_summary():
    stats = SessionStats()
    assert stats.duration == 0.0
    assert stats.average_fps == 0.0
    assert stats.hand_visible_ratio == 0.0
    assert "0 frames" in stats.summary()


def test_frames_and_fps():
    stats = SessionStats()
    for i in range(31):
        stats.record_frame(10.0 + i / 30.0, hand_visible=i % 2 == 0)
    assert stats.frames == 31
    assert stats.duration == pytest.approx(1.0)
    assert stats.average_fps == pytest.approx(30.0)
    assert stats.hand_visible_ratio == pytest.approx(16 / 31)


def test_actions_are_counted():
    stats = SessionStats()
    stats.record_actions(
        [
            Click("left"),
            Click("left"),
            Click("right"),
            MouseDown("left"),
            Scroll(-3),
            Scroll(2),
            HScroll(1),
            Swipe("next"),
            Adjust("up"),
            PauseChanged(True),
            PauseChanged(False),
            MoveCursor(0.5, 0.5),
        ]
    )
    assert stats.events == {
        "left clicks": 2,
        "right clicks": 1,
        "drags": 1,
        "scroll notches": 5,
        "sideways scroll notches": 1,
        "swipes": 1,
        "zoom/volume steps": 1,
        "pauses": 1,
    }
    assert "2 left clicks" in stats.summary()
