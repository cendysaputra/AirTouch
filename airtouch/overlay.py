"""Draws the preview: hand skeleton, active region and a status bar."""

from __future__ import annotations

from collections.abc import Sequence

import cv2

from airtouch import landmarks as lm
from airtouch.gestures import GestureSnapshot, Pose

# BGR colours
WHITE = (255, 255, 255)
GREY = (160, 160, 160)
DARK = (30, 30, 30)
GREEN = (80, 200, 120)
CYAN = (230, 200, 60)
ORANGE = (40, 150, 255)
RED = (70, 70, 230)
YELLOW = (60, 220, 240)

POSE_LABELS = {
    Pose.NONE: "No gesture",
    Pose.POINT: "Point: move",
    Pose.SCROLL: "Two fingers: scroll",
    Pose.THREE: "Three fingers: adjust",
    Pose.PALM: "Palm: swipe",
    Pose.FIST: "Fist: hold to pause",
}

HELP_TEXT = "p/space: pause   q/esc: quit"


def _px(point: Sequence[float], width: int, height: int) -> tuple[int, int]:
    return int(point[0] * width), int(point[1] * height)


def draw_hand(frame, hand: Sequence[Sequence[float]], snapshot: GestureSnapshot) -> None:
    height, width = frame.shape[:2]
    color = GREY if snapshot.paused else GREEN
    for a, b in lm.HAND_CONNECTIONS:
        cv2.line(frame, _px(hand[a], width, height), _px(hand[b], width, height), color, 2, cv2.LINE_AA)
    for i, point in enumerate(hand):
        radius = 6 if i in (lm.THUMB_TIP, lm.INDEX_TIP, lm.MIDDLE_TIP) else 3
        cv2.circle(frame, _px(point, width, height), radius, WHITE, -1, cv2.LINE_AA)

    if snapshot.paused:
        return

    # Pinch indicator between thumb and index tips.
    thumb = _px(hand[lm.THUMB_TIP], width, height)
    index = _px(hand[lm.INDEX_TIP], width, height)
    if snapshot.dragging:
        pinch_color = ORANGE
    elif snapshot.pinching:
        pinch_color = YELLOW
    elif snapshot.cursor_frozen:
        pinch_color = CYAN
    else:
        pinch_color = None
    if pinch_color is not None:
        cv2.line(frame, thumb, index, pinch_color, 3, cv2.LINE_AA)
        cx, cy = (thumb[0] + index[0]) // 2, (thumb[1] + index[1]) // 2
        cv2.circle(frame, (cx, cy), 10, pinch_color, 2, cv2.LINE_AA)

    # Cursor anchor
    if snapshot.pose == Pose.POINT and not snapshot.cursor_frozen:
        cv2.circle(frame, index, 12, CYAN, 2, cv2.LINE_AA)

    # Dwell click progress: an arc that closes around the fingertip.
    if snapshot.dwell_progress > 0:
        sweep = int(360 * min(1.0, snapshot.dwell_progress))
        cv2.ellipse(frame, index, (18, 18), -90, 0, sweep, YELLOW, 3, cv2.LINE_AA)


def draw_region(frame, region: tuple[float, float, float, float], paused: bool) -> None:
    height, width = frame.shape[:2]
    x0, y0, x1, y1 = region
    color = GREY if paused else CYAN
    cv2.rectangle(frame, (int(x0 * width), int(y0 * height)), (int(x1 * width), int(y1 * height)), color, 1)


def draw_status(
    frame,
    snapshot: GestureSnapshot,
    fps: float,
    message: str = "",
) -> None:
    height, width = frame.shape[:2]
    cv2.rectangle(frame, (0, 0), (width, 34), DARK, -1)

    if snapshot.paused:
        state, state_color = "PAUSED", RED
    elif not snapshot.hand_visible:
        state, state_color = "NO HAND", GREY
    else:
        state, state_color = "ACTIVE", GREEN

    if snapshot.dragging:
        detail = "Dragging"
    elif snapshot.pinching == "right":
        detail = "Right click"
    elif snapshot.pinching:
        detail = "Pinch"
    else:
        detail = POSE_LABELS.get(snapshot.pose, "")

    cv2.putText(frame, state, (10, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.6, state_color, 2, cv2.LINE_AA)
    if snapshot.hand_visible:
        cv2.putText(frame, detail, (120, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.55, WHITE, 1, cv2.LINE_AA)
    fps_text = f"{fps:4.1f} fps"
    cv2.putText(frame, fps_text, (width - 90, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.5, GREY, 1, cv2.LINE_AA)

    # Progress bar while a fist is held for pause/resume.
    if snapshot.pause_progress > 0:
        bar_w = int((width - 20) * snapshot.pause_progress)
        cv2.rectangle(frame, (10, 38), (10 + bar_w, 44), RED if not snapshot.paused else GREEN, -1)

    cv2.rectangle(frame, (0, height - 26), (width, height), DARK, -1)
    footer = message or HELP_TEXT
    cv2.putText(frame, footer, (10, height - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.45, WHITE, 1, cv2.LINE_AA)


def render(
    frame,
    hand: Sequence[Sequence[float]] | None,
    snapshot: GestureSnapshot,
    region: tuple[float, float, float, float],
    fps: float,
    message: str = "",
):
    """Draw everything on ``frame`` (BGR, modified in place) and return it."""
    draw_region(frame, region, snapshot.paused)
    if hand is not None:
        draw_hand(frame, hand, snapshot)
    draw_status(frame, snapshot, fps, message)
    return frame
