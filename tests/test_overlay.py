"""Smoke tests for the preview overlay (skipped when OpenCV is missing)."""

from __future__ import annotations

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")

from airtouch import overlay  # noqa: E402
from airtouch.gestures import GestureSnapshot, Pose  # noqa: E402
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
