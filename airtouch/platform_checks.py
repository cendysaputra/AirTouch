"""Startup checks that explain the most common "nothing happens" problems."""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping

from airtouch.controller import current_platform


def mac_accessibility_trusted() -> bool | None:
    """True/False on macOS when the answer is known, None if it can't be checked."""
    try:
        import ctypes
        import ctypes.util

        path = ctypes.util.find_library("ApplicationServices")
        if not path:
            return None
        lib = ctypes.cdll.LoadLibrary(path)
        lib.AXIsProcessTrusted.restype = ctypes.c_bool
        return bool(lib.AXIsProcessTrusted())
    except Exception:
        return None


def check_environment(
    platform: str | None = None,
    env: Mapping[str, str] | None = None,
    accessibility_check: Callable[[], bool | None] = mac_accessibility_trusted,
    three_finger_action: str = "zoom",
) -> list[str]:
    """Return human-readable warnings about the desktop environment."""
    plat = platform or current_platform()
    env = os.environ if env is None else env
    warnings: list[str] = []

    if plat == "linux":
        if env.get("XDG_SESSION_TYPE", "").lower() == "wayland" or (
            env.get("WAYLAND_DISPLAY") and not env.get("DISPLAY")
        ):
            warnings.append(
                "You're in a Wayland session. Wayland blocks synthetic mouse input, so the cursor "
                "probably won't move. Log out and pick an X11 session (e.g. 'Ubuntu on Xorg')."
            )
        elif not env.get("DISPLAY"):
            warnings.append("No DISPLAY is set. Run AirTouch from a desktop session, not over SSH.")
        if three_finger_action == "volume":
            warnings.append(
                "pyautogui has no volume keys on Linux, so the three-finger gesture won't change the "
                "volume. Use three_finger_action 'zoom' or set a system shortcut instead."
            )
    elif plat == "mac" and accessibility_check() is False:
        warnings.append(
            "Your terminal doesn't have Accessibility permission, so macOS will ignore mouse input. "
            "Allow it in System Settings > Privacy & Security > Accessibility, then restart the terminal."
        )
    return warnings
