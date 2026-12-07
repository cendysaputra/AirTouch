"""Draws the preview: hand skeleton, active region and a status bar."""

from __future__ import annotations

from collections.abc import Sequence

import cv2

from airtouch import landmarks as lm
from airtouch.config import MENU_COMMANDS, Config
from airtouch.gestures import GestureSnapshot, MenuState, Pose
from airtouch.texts import text

# BGR colours
WHITE = (255, 255, 255)
GREY = (160, 160, 160)
DARK = (30, 30, 30)
GREEN = (80, 200, 120)
CYAN = (230, 200, 60)
ORANGE = (40, 150, 255)
RED = (70, 70, 230)
YELLOW = (60, 220, 240)

POSE_LABELS = {pose: text(f"pose.{pose.value}") for pose in Pose if pose is not Pose.NONE}

# Short names for menu entries, drawn around the hand (English; see texts.py).
COMMAND_LABELS = {command: text(f"cmd.{command}") for command in MENU_COMMANDS}

HELP_TEXT = text("help")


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


def draw_menu(
    frame, menu: MenuState, entries: dict[str, str], select_distance: float, lang: str = "en"
) -> None:
    """Draw a gesture menu: four entries around where it opened, the held one with a ring.

    ``entries`` maps "left"/"right"/"up"/"down" to command names.
    """
    height, width = frame.shape[:2]
    ax, ay = menu.anchor
    centre = (int(ax * width), int(ay * height))
    reach = int(select_distance * 1.6 * height)
    hand = (int((ax + menu.offset[0]) * width), int((ay + menu.offset[1]) * height))
    cv2.circle(frame, centre, int(select_distance * height), GREY, 1, cv2.LINE_AA)
    cv2.line(frame, centre, hand, WHITE, 1, cv2.LINE_AA)
    offsets = {"left": (-reach, 0), "right": (reach, 0), "up": (0, -reach), "down": (0, reach)}
    for direction, (ox, oy) in offsets.items():
        label = text(f"cmd.{entries.get(direction, 'none')}", lang)
        if not label:
            continue
        chosen = direction == menu.choice
        if chosen and menu.done:
            color = GREEN
        elif chosen:
            color = RED if menu.danger else YELLOW
        else:
            color = WHITE
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        x = min(max(centre[0] + ox - tw // 2, 2), width - tw - 2)
        y = min(max(centre[1] + oy + th // 2, th + 40), height - 32)
        cv2.rectangle(frame, (x - 4, y - th - 4), (x + tw + 4, y + 5), DARK, -1)
        cv2.putText(
            frame, label, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2 if chosen else 1, cv2.LINE_AA
        )
        if chosen and not menu.done and menu.progress > 0:
            sweep = int(360 * menu.progress)
            ring_at = (x + tw // 2, y - th // 2)
            cv2.ellipse(frame, ring_at, (tw // 2 + 10, 16), -90, 0, sweep, color, 2, cv2.LINE_AA)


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
    lang: str = "en",
    help_text: str | None = None,
) -> None:
    height, width = frame.shape[:2]
    cv2.rectangle(frame, (0, 0), (width, 34), DARK, -1)

    if snapshot.paused:
        state, state_color = text("status.paused", lang), RED
    elif not snapshot.hand_visible:
        state, state_color = text("status.no_hand", lang), GREY
    else:
        state, state_color = text("status.active", lang), GREEN

    pose_label = text(f"pose.{snapshot.pose.value}", lang) if snapshot.pose is not Pose.NONE else ""
    if snapshot.dragging:
        detail = text("status.dragging", lang)
    elif snapshot.pinching == "right":
        detail = text("status.right_click", lang)
    elif snapshot.pinching:
        detail = text("status.pinch", lang)
    elif snapshot.menu is not None and snapshot.menu.choice and not snapshot.menu.done:
        label = text(f"cmd.{snapshot.menu.command}", lang)
        detail = text("status.hold", lang, label=label) if label else pose_label
    else:
        detail = pose_label

    cv2.putText(frame, state, (10, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.6, state_color, 2, cv2.LINE_AA)
    (state_w, _), _ = cv2.getTextSize(state, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
    if snapshot.hand_visible:
        cv2.putText(
            frame, detail, (max(120, state_w + 20), 23), cv2.FONT_HERSHEY_SIMPLEX, 0.55, WHITE, 1, cv2.LINE_AA
        )
    fps_text = f"{fps:4.1f} fps"
    cv2.putText(frame, fps_text, (width - 90, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.5, GREY, 1, cv2.LINE_AA)

    # Progress bar while a fist is held for pause/resume.
    if snapshot.pause_progress > 0:
        bar_w = int((width - 20) * snapshot.pause_progress)
        cv2.rectangle(frame, (10, 38), (10 + bar_w, 44), RED if not snapshot.paused else GREEN, -1)

    cv2.rectangle(frame, (0, height - 26), (width, height), DARK, -1)
    footer = message or (help_text if help_text is not None else text("help", lang))
    cv2.putText(frame, footer, (10, height - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.45, WHITE, 1, cv2.LINE_AA)


def guide_keys(cfg: Config) -> list[str]:
    """Lines of the gesture guide for the gestures that are switched on."""
    keys = ["guide.point"]
    if cfg.click_enabled:
        keys.append("guide.pinch")
    if cfg.dwell_click_enabled:
        keys.append("guide.dwell")
    if cfg.drag_enabled:
        keys.append("guide.drag")
    if cfg.right_click_enabled and cfg.click_enabled:
        keys.append("guide.right")
    if cfg.scroll_enabled:
        keys.append("guide.scroll")
    if cfg.three_finger_enabled:
        keys.append("guide.three")
    if cfg.menu_enabled:
        keys += ["guide.rock", "guide.pinky"]
    if cfg.swipe_enabled:
        keys.append("guide.palm")
    if cfg.pause_gesture_enabled:
        keys.append("guide.fist")
    return keys


def _shade(frame, x0: int, y0: int, x1: int, y1: int, alpha: float = 0.65) -> None:
    """Darken a box so text on top of the camera image stays readable."""
    height, width = frame.shape[:2]
    x0, x1 = max(0, x0), min(width, x1)
    y0, y1 = max(0, y0), min(height, y1)
    if x1 <= x0 or y1 <= y0:
        return
    box = frame[y0:y1, x0:x1]
    box[:] = (box * (1.0 - alpha)).astype(box.dtype)


def draw_guide(frame, keys: Sequence[str], lang: str = "en") -> None:
    """A cheat sheet of the gestures in the top-right corner."""
    width = frame.shape[1]
    lines = [text("guide.title", lang)] + [text(k, lang) for k in keys]
    scale, step = 0.4, 16
    text_w = max(cv2.getTextSize(line, cv2.FONT_HERSHEY_SIMPLEX, scale, 1)[0][0] for line in lines)
    x0 = max(0, width - text_w - 16)
    y0 = 40
    _shade(frame, x0, y0, width - 2, y0 + step * len(lines) + 8)
    for i, line in enumerate(lines):
        color = YELLOW if i == 0 else WHITE
        y = y0 + 16 + i * step
        cv2.putText(frame, line, (x0 + 6, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, 1, cv2.LINE_AA)


def draw_practice(
    frame, step_key: str | None, number: int, total: int, progress: float = 0.0, lang: str = "en"
) -> None:
    """The current practice step, in a box above the footer."""
    height, width = frame.shape[:2]
    y0 = height - 80
    _shade(frame, 0, y0, width, height - 26, alpha=0.75)
    if step_key is None:
        cv2.putText(
            frame,
            text("practice.done", lang),
            (10, y0 + 32),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            GREEN,
            1,
            cv2.LINE_AA,
        )
        return
    title = text("practice.title", lang, n=number, total=total)
    cv2.putText(frame, title, (10, y0 + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, YELLOW, 1, cv2.LINE_AA)
    cv2.putText(
        frame, text(step_key, lang), (10, y0 + 40), cv2.FONT_HERSHEY_SIMPLEX, 0.5, WHITE, 1, cv2.LINE_AA
    )
    if progress > 0:
        cv2.rectangle(frame, (10, y0 + 48), (10 + int((width - 20) * progress), y0 + 51), GREEN, -1)


def render(
    frame,
    hand: Sequence[Sequence[float]] | None,
    snapshot: GestureSnapshot,
    region: tuple[float, float, float, float],
    fps: float,
    message: str = "",
    menus: dict[str, dict[str, str]] | None = None,
    menu_select_distance: float = 0.08,
    lang: str = "en",
    guide: Sequence[str] | None = None,
    practice: tuple[str | None, int, int, float] | None = None,
):
    """Draw everything on ``frame`` (BGR, modified in place) and return it.

    ``menus`` maps "window"/"nav" to their entries, for drawing an open menu.
    ``guide`` is the list of guide lines to show (None hides the guide), and
    ``practice`` the current practice step as (text key, number, total, progress).
    """
    draw_region(frame, region, snapshot.paused)
    if hand is not None:
        draw_hand(frame, hand, snapshot)
    if guide is not None:
        draw_guide(frame, guide, lang)
    if snapshot.menu is not None and menus is not None:
        draw_menu(frame, snapshot.menu, menus.get(snapshot.menu.menu, {}), menu_select_distance, lang)
    help_text = None
    if practice is not None:
        draw_practice(frame, *practice, lang=lang)
        help_text = text("help.practice", lang)
    draw_status(frame, snapshot, fps, message, lang, help_text)
    return frame
