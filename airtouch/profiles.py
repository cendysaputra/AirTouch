"""Built-in setting presets.

A profile is a small set of changes on top of the defaults. Settings from a
``--config`` file and command-line flags are applied after the profile, so
they always win.
"""

from __future__ import annotations

from typing import Any

from airtouch.config import Config, ConfigError

PROFILES: dict[str, dict[str, Any]] = {
    # The defaults, listed so "--profile default" works.
    "default": {},
    # Steadier cursor for small targets, at the cost of a little lag.
    "precise": {
        "smoothing_min_cutoff": 0.6,
        "smoothing_beta": 5.0,
        "cursor_deadzone_px": 3,
        "cursor_stabilizer": 0.006,
        "precision_gain": 0.3,
        "pose_stable_frames": 4,
    },
    # Less hand travel and a snappier cursor for big screens.
    "fast": {
        "active_region_margin": 0.25,
        "smoothing_min_cutoff": 1.5,
        "smoothing_beta": 12.0,
        "cursor_stabilizer": 0.002,
        "precision_gain": 0.7,
        "pose_stable_frames": 2,
    },
    # The cursor of AirTouch 0.2: plain pointing, no precision or stabilizer.
    "classic": {
        "active_region_margin": 0.15,
        "cursor_stabilizer": 0.0,
        "precision_gain": 1.0,
    },
    # First days with AirTouch: calm cursor, slower gestures, no palm swipes
    # (an open hand shown to the camera would switch tabs), guide on.
    "beginner": {
        "precision_gain": 0.35,
        "cursor_stabilizer": 0.005,
        "smoothing_min_cutoff": 0.8,
        "pose_stable_frames": 4,
        "drag_hold_seconds": 0.6,
        "menu_confirm_seconds": 0.8,
        "menu_danger_seconds": 1.5,
        "swipe_enabled": False,
        "show_guide": True,
    },
    # Works like a trackpad: lift the hand out of view to re-centre.
    "trackpad": {
        "cursor_mode": "relative",
        "relative_gain": 1.8,
    },
    # Click by holding still instead of pinching; fewer accidental gestures.
    "accessible": {
        "dwell_click_enabled": True,
        "dwell_seconds": 1.0,
        "drag_enabled": False,
        "swipe_enabled": False,
        "three_finger_enabled": False,
        "smoothing_min_cutoff": 0.7,
    },
    # Lighter on CPU and battery, ignores people in the background.
    "laptop": {
        "max_fps": 20.0,
        "min_hand_size": 0.08,
        "frame_width": 640,
        "frame_height": 480,
    },
}


def profile_names() -> list[str]:
    return list(PROFILES)


def apply_profile(config: Config, name: str) -> Config:
    """Return ``config`` with the named profile applied."""
    try:
        changes = PROFILES[name]
    except KeyError:
        raise ConfigError(f"Unknown profile {name!r}. Choose from: {', '.join(PROFILES)}") from None
    return config.updated(**changes)
