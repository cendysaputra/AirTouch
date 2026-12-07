"""Settings for AirTouch.

All tunable values live in :class:`Config`. They can be saved to and loaded from
a JSON file, and the most common ones can be overridden on the command line.
"""

from __future__ import annotations

import difflib
import json
from collections.abc import Iterable
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any

SCROLL_MODES = ("joystick", "drag")
SWIPE_ACTIONS = ("tab", "app", "desktop")
THREE_FINGER_ACTIONS = ("zoom", "volume")
CURSOR_MODES = ("absolute", "relative")
HAND_PREFERENCES = ("any", "left", "right")
LANGUAGES = ("en", "id")
# What a direction of a gesture menu can do. See docs/gestures.md.
MENU_COMMANDS = (
    "none",
    "close_tab",
    "new_tab",
    "reopen_tab",
    "close_window",
    "minimize",
    "maximize",
    "back",
    "forward",
    "reload",
    "open",
    "show_desktop",
    "task_view",
    "file_manager",
    "copy",
    "paste",
    "undo",
    "enter",
    "escape",
)
# Commands that can lose work: they need the longer menu_danger_seconds hold.
DANGEROUS_COMMANDS = frozenset({"close_tab", "close_window"})
MENU_DIRECTIONS = ("left", "right", "up", "down")


class ConfigError(ValueError):
    """Raised when a configuration file or value is invalid."""


def _with_suggestion(key: str, known: Iterable[str]) -> str:
    """``"margn"`` -> ``"margn (did you mean active_margin?)"`` when a setting is close."""
    names = list(known)
    match = difflib.get_close_matches(key, names, n=1, cutoff=0.6)
    if not match:
        match = [name for name in names if str(key) in name.split("_")][:1]
    return f"{key} (did you mean {match[0]}?)" if match else str(key)


@dataclass
class Config:
    # --- Camera -------------------------------------------------------------
    camera_index: int = 0
    frame_width: int = 640
    frame_height: int = 480
    mirror: bool = True
    show_preview: bool = True
    # Keep the preview window above other windows, so you can see the gesture
    # menus while you work in another app (Windows and some Linux desktops).
    preview_on_top: bool = True
    # Show the gesture cheat sheet in the preview (h toggles it).
    show_guide: bool = True
    # Language of the words in the preview: "en" or "id" (Bahasa Indonesia).
    language: str = "en"
    # Process at most this many frames per second to save CPU. 0 = no limit.
    max_fps: float = 30.0

    # --- Hand tracking ------------------------------------------------------
    model_path: str = ""  # empty = download to the user cache on first run
    min_detection_confidence: float = 0.6
    min_presence_confidence: float = 0.6
    min_tracking_confidence: float = 0.6
    # Which hand controls the computer. "any" follows the biggest (closest)
    # hand; "left"/"right" ignore the other hand, so it can rest on the desk.
    hand: str = "any"

    # --- Cursor -------------------------------------------------------------
    # "absolute": the active region maps onto the screen (point where you want).
    # "relative": works like a trackpad; the hand moves the cursor by a delta.
    cursor_mode: str = "absolute"
    # Relative mode only: 1.0 = crossing the active region crosses the screen.
    relative_gain: float = 1.5
    # Fraction of the frame ignored on every side. The remaining box maps to
    # the full screen, so a bigger margin means less hand travel.
    active_region_margin: float = 0.2
    # Moves the active region up (negative) so pointing at the bottom of the
    # screen doesn't push the wrist out of the frame. Limited to the margin.
    active_region_shift_y: float = -0.08
    # One Euro filter: lower min_cutoff = steadier but laggier cursor,
    # higher beta = filter loosens faster when the hand moves quickly.
    smoothing_min_cutoff: float = 1.0
    smoothing_beta: float = 8.0
    smoothing_d_cutoff: float = 1.0
    cursor_deadzone_px: int = 2
    # Soft dead zone, as a fraction of the active region: hand tremor smaller
    # than this never moves the cursor; real moves pass through. 0 = off.
    cursor_stabilizer: float = 0.004
    # Precision: while the hand moves slowly the cursor moves only this much
    # of the hand's movement (fine aiming); fast moves get the full movement,
    # so the screen corners stay in reach. 1.0 = off (plain pointing).
    precision_gain: float = 0.45
    # Hand speeds, in active regions per second, where precision starts to
    # fade out (slow) and is fully off (fast).
    precision_slow_speed: float = 0.25
    precision_fast_speed: float = 1.0
    # Absolute mode: how far (fraction of the active region) the cursor may
    # lag behind the hand after slow moves before it is pulled along.
    precision_max_offset: float = 0.1

    # --- Pose detection -----------------------------------------------------
    # Ignore hands smaller than this (wrist to middle knuckle, as a fraction of
    # the frame height), e.g. people walking by in the background. 0 = off;
    # 0.08 suits someone sitting at a laptop.
    min_hand_size: float = 0.0
    # A finger counts as extended when wrist->tip is this many times longer
    # than wrist->middle joint.
    finger_extend_ratio: float = 1.15
    # Frames a pose must be seen before the mode switches.
    pose_stable_frames: int = 3

    # --- Pinch, click and drag ---------------------------------------------
    # Distances are measured in "hand sizes" (wrist to middle knuckle).
    pinch_threshold: float = 0.25
    pinch_release_threshold: float = 0.35
    cursor_freeze_threshold: float = 0.42
    # Index fingertip must reach at least this far from the wrist (relative to
    # the index knuckle) for a pinch to count. Stops a fist from clicking.
    pinch_min_index_reach: float = 1.2
    # A pinch must be seen for this many frames before it can click.
    pinch_min_frames: int = 2
    # Switch single gestures off, e.g. to only use AirTouch for scrolling.
    click_enabled: bool = True
    drag_enabled: bool = True
    drag_hold_seconds: float = 0.45
    click_cooldown_seconds: float = 0.2
    right_click_enabled: bool = True
    # Keep a drag alive through short tracking dropouts.
    hand_lost_grace_seconds: float = 0.25

    # --- Dwell click (accessibility) -----------------------------------------
    # Hold the pointing finger still to click, for people who can't pinch.
    dwell_click_enabled: bool = False
    dwell_seconds: float = 1.2
    dwell_radius: float = 0.015  # how still is "still", as a fraction of the frame

    # --- Scroll -------------------------------------------------------------
    scroll_enabled: bool = True
    scroll_mode: str = "joystick"
    scroll_speed: float = 60.0  # joystick: notches per second per unit offset
    scroll_drag_gain: float = 40.0  # drag: notches per full frame height
    scroll_deadzone: float = 0.04  # fraction of frame height
    invert_scroll: bool = False
    # Moving the two-finger pose sideways scrolls horizontally.
    horizontal_scroll_enabled: bool = True

    # --- Swipe --------------------------------------------------------------
    swipe_enabled: bool = True
    swipe_action: str = "tab"
    swipe_distance: float = 0.18  # fraction of frame width
    swipe_window_seconds: float = 0.35
    swipe_cooldown_seconds: float = 0.9
    swipe_invert: bool = False
    # Palm swipe up = overview (Task View / Mission Control),
    # palm swipe down = show desktop / app windows.
    # Off by default: dropping an open hand to rest looks exactly like a swipe
    # down and would hide every window.
    swipe_vertical_enabled: bool = False

    # --- Three fingers (index + middle + ring) -----------------------------
    # Raise or lower the hand from where the pose started to zoom in/out
    # (works in browsers and editors) or change the volume (Windows, macOS).
    three_finger_enabled: bool = True
    three_finger_action: str = "zoom"
    three_finger_deadzone: float = 0.06  # fraction of frame height
    three_finger_repeat_seconds: float = 0.3

    # --- Gesture menus -----------------------------------------------------
    # Rock pose (index + pinky up) opens the window menu, pinky alone (or a
    # "call me" hand) the navigation menu. Move the hand left, right, up or
    # down to pick an entry and hold it there until the ring fills.
    menu_enabled: bool = True
    # How far the hand must move from where the menu opened to pick an entry
    # (fraction of the frame).
    menu_select_distance: float = 0.08
    # How long to hold an entry before it runs.
    menu_confirm_seconds: float = 0.6
    # Closing a tab or window needs a longer hold, so it can't happen by accident.
    menu_danger_seconds: float = 1.2
    window_menu_left: str = "close_tab"
    window_menu_right: str = "new_tab"
    window_menu_up: str = "maximize"
    window_menu_down: str = "minimize"
    nav_menu_left: str = "back"
    nav_menu_right: str = "forward"
    nav_menu_up: str = "open"
    nav_menu_down: str = "reopen_tab"

    # --- Pause --------------------------------------------------------------
    pause_gesture_enabled: bool = True
    pause_hold_seconds: float = 1.0
    start_paused: bool = False

    # -----------------------------------------------------------------------
    def validate(self) -> Config:
        """Check every value and raise :class:`ConfigError` on the first problem."""
        problems: list[str] = []

        def check(condition: bool, message: str) -> None:
            if not condition:
                problems.append(message)

        check(self.camera_index >= 0, "camera_index must be 0 or more")
        check(self.language in LANGUAGES, f"language must be one of {LANGUAGES}")
        check(self.frame_width > 0 and self.frame_height > 0, "frame size must be positive")
        check(self.max_fps >= 0, "max_fps must be 0 (no limit) or more")
        check(0.0 <= self.min_detection_confidence <= 1.0, "min_detection_confidence must be 0..1")
        check(0.0 <= self.min_presence_confidence <= 1.0, "min_presence_confidence must be 0..1")
        check(0.0 <= self.min_tracking_confidence <= 1.0, "min_tracking_confidence must be 0..1")
        check(self.hand in HAND_PREFERENCES, f"hand must be one of {HAND_PREFERENCES}")
        check(self.cursor_mode in CURSOR_MODES, f"cursor_mode must be one of {CURSOR_MODES}")
        check(self.relative_gain > 0, "relative_gain must be positive")
        check(0.0 <= self.active_region_margin < 0.45, "active_region_margin must be 0..0.45")
        check(abs(self.active_region_shift_y) < 0.45, "active_region_shift_y must be -0.45..0.45")
        check(self.smoothing_min_cutoff > 0, "smoothing_min_cutoff must be positive")
        check(self.smoothing_beta >= 0, "smoothing_beta must be 0 or more")
        check(self.smoothing_d_cutoff > 0, "smoothing_d_cutoff must be positive")
        check(self.cursor_deadzone_px >= 0, "cursor_deadzone_px must be 0 or more")
        check(0.0 <= self.cursor_stabilizer < 0.1, "cursor_stabilizer must be 0..0.1")
        check(0.05 <= self.precision_gain <= 1.0, "precision_gain must be 0.05..1 (1 = off)")
        check(self.precision_slow_speed >= 0, "precision_slow_speed must be 0 or more")
        check(
            self.precision_fast_speed > self.precision_slow_speed,
            "precision_fast_speed must be larger than precision_slow_speed",
        )
        check(0.0 <= self.precision_max_offset <= 0.3, "precision_max_offset must be 0..0.3")
        check(0.0 <= self.min_hand_size < 0.5, "min_hand_size must be 0..0.5")
        check(self.finger_extend_ratio > 1.0, "finger_extend_ratio must be above 1.0")
        check(self.pose_stable_frames >= 1, "pose_stable_frames must be 1 or more")
        check(self.pinch_threshold > 0, "pinch_threshold must be positive")
        check(
            self.pinch_release_threshold > self.pinch_threshold,
            "pinch_release_threshold must be larger than pinch_threshold",
        )
        check(
            self.cursor_freeze_threshold >= self.pinch_threshold,
            "cursor_freeze_threshold must be at least pinch_threshold",
        )
        check(self.pinch_min_index_reach > 0, "pinch_min_index_reach must be positive")
        check(self.pinch_min_frames >= 1, "pinch_min_frames must be 1 or more")
        check(self.drag_hold_seconds > 0, "drag_hold_seconds must be positive")
        check(self.hand_lost_grace_seconds >= 0, "hand_lost_grace_seconds must be 0 or more")
        check(self.click_cooldown_seconds >= 0, "click_cooldown_seconds must be 0 or more")
        check(self.dwell_seconds > 0, "dwell_seconds must be positive")
        check(0.0 < self.dwell_radius < 0.2, "dwell_radius must be between 0 and 0.2")
        check(self.scroll_mode in SCROLL_MODES, f"scroll_mode must be one of {SCROLL_MODES}")
        check(self.scroll_speed > 0, "scroll_speed must be positive")
        check(self.scroll_drag_gain > 0, "scroll_drag_gain must be positive")
        check(0.0 <= self.scroll_deadzone < 0.5, "scroll_deadzone must be 0..0.5")
        check(self.swipe_action in SWIPE_ACTIONS, f"swipe_action must be one of {SWIPE_ACTIONS}")
        check(0.0 < self.swipe_distance < 1.0, "swipe_distance must be between 0 and 1")
        check(self.swipe_window_seconds > 0, "swipe_window_seconds must be positive")
        check(self.swipe_cooldown_seconds >= 0, "swipe_cooldown_seconds must be 0 or more")
        check(
            self.three_finger_action in THREE_FINGER_ACTIONS,
            f"three_finger_action must be one of {THREE_FINGER_ACTIONS}",
        )
        check(0.0 <= self.three_finger_deadzone < 0.5, "three_finger_deadzone must be 0..0.5")
        check(self.three_finger_repeat_seconds > 0, "three_finger_repeat_seconds must be positive")
        check(self.pause_hold_seconds > 0, "pause_hold_seconds must be positive")
        check(0.02 <= self.menu_select_distance < 0.4, "menu_select_distance must be 0.02..0.4")
        check(self.menu_confirm_seconds > 0, "menu_confirm_seconds must be positive")
        check(
            self.menu_danger_seconds >= self.menu_confirm_seconds,
            "menu_danger_seconds must be at least menu_confirm_seconds",
        )
        for menu in ("window", "nav"):
            for direction in MENU_DIRECTIONS:
                name = f"{menu}_menu_{direction}"
                check(getattr(self, name) in MENU_COMMANDS, f"{name} must be one of {MENU_COMMANDS}")

        if problems:
            raise ConfigError("Invalid configuration:\n  - " + "\n  - ".join(problems))
        return self

    # -----------------------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Config:
        if not isinstance(data, dict):
            raise ConfigError("Configuration must be a JSON object")

        known = {f.name: f for f in fields(cls)}
        unknown = sorted(set(data) - set(known))
        if unknown:
            raise ConfigError("Unknown setting(s): " + ", ".join(_with_suggestion(k, known) for k in unknown))

        values: dict[str, Any] = {}
        defaults = cls()
        for name, value in data.items():
            expected = type(getattr(defaults, name))
            values[name] = _coerce(name, value, expected)
        return cls(**values).validate()

    def save(self, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(self.to_dict(), indent=2) + "\n", encoding="utf-8")
        return target

    @staticmethod
    def read_file(path: str | Path) -> dict[str, Any]:
        """Return the raw settings in a JSON file, without filling in defaults."""
        source = Path(path)
        try:
            data = json.loads(source.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise ConfigError(f"Config file not found: {source}") from exc
        except json.JSONDecodeError as exc:
            raise ConfigError(f"Config file {source} is not valid JSON: {exc}") from exc
        if not isinstance(data, dict):
            raise ConfigError(f"Config file {source} must contain a JSON object")
        return data

    @classmethod
    def load(cls, path: str | Path, base: Config | None = None) -> Config:
        """Load a file. Settings it leaves out come from ``base`` (or the defaults)."""
        data = cls.read_file(path)
        if base is not None:
            data = {**base.to_dict(), **data}
        return cls.from_dict(data)

    def updated(self, **changes: Any) -> Config:
        """Return a validated copy with some values changed (``None`` values are skipped)."""
        data = self.to_dict()
        data.update({k: v for k, v in changes.items() if v is not None})
        return Config.from_dict(data)


def _coerce(name: str, value: Any, expected: type) -> Any:
    """Convert JSON values to the type of the default, with clear errors."""
    if expected is bool:
        if isinstance(value, bool):
            return value
        raise ConfigError(f"{name} must be true or false")
    if expected is int:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or float(value) != int(value):
            raise ConfigError(f"{name} must be a whole number")
        return int(value)
    if expected is float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ConfigError(f"{name} must be a number")
        return float(value)
    if expected is str:
        if not isinstance(value, str):
            raise ConfigError(f"{name} must be text")
        return value
    return value


def menu_command(cfg: Config, menu: str, direction: str) -> str:
    """The command ``cfg`` puts on ``direction`` of ``menu`` ("window" or "nav")."""
    return str(getattr(cfg, f"{menu}_menu_{direction}"))
