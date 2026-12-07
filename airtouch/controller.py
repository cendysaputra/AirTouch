"""Turn gesture actions into real mouse and keyboard input.

:class:`PyAutoGuiController` drives the operating system through pyautogui.
:class:`DryRunController` only prints what it would do, which is handy for a
first test on a new machine and for running without a display.
"""

from __future__ import annotations

import contextlib
import sys
from collections.abc import Callable

Hotkey = tuple[str, ...]


def current_platform(name: str | None = None) -> str:
    """Return ``"windows"``, ``"mac"`` or ``"linux"``."""
    name = name or sys.platform
    if name.startswith("win"):
        return "windows"
    if name == "darwin":
        return "mac"
    return "linux"


def swipe_hotkey(action: str, direction: str, platform: str | None = None) -> Hotkey:
    """Keys to press for a swipe.

    ``action`` is ``"tab"``, ``"app"`` or ``"desktop"``; ``direction`` is
    ``"next"`` or ``"previous"``.
    """
    plat = platform or current_platform()
    forward = direction == "next"
    if direction not in ("next", "previous"):
        raise ValueError(f"Unknown swipe direction: {direction}")

    if action == "tab":
        # Ctrl+Tab works in Chrome, Edge, Firefox, Safari and VS Code on every OS.
        return ("ctrl", "tab") if forward else ("ctrl", "shift", "tab")
    if action == "app":
        if plat == "mac":
            return ("command", "tab") if forward else ("command", "shift", "tab")
        return ("alt", "tab") if forward else ("alt", "shift", "tab")
    if action == "desktop":
        arrow = "right" if forward else "left"
        if plat == "mac":
            return ("ctrl", arrow)
        if plat == "windows":
            return ("ctrl", "win", arrow)
        return ("ctrl", "alt", arrow)
    raise ValueError(f"Unknown swipe action: {action}")


def vertical_swipe_hotkey(direction: str, platform: str | None = None) -> Hotkey:
    """Keys for a palm swipe up (overview) or down (show desktop / app windows)."""
    plat = platform or current_platform()
    if direction == "up":
        return {"windows": ("win", "tab"), "mac": ("ctrl", "up")}.get(plat, ("winleft",))
    if direction == "down":
        return {"windows": ("win", "d"), "mac": ("ctrl", "down")}.get(plat, ("winleft", "d"))
    raise ValueError(f"Unknown vertical swipe direction: {direction}")


def adjust_keys(action: str, direction: int, platform: str | None = None) -> Hotkey:
    """Keys for one three-finger step. ``action`` is ``"zoom"`` or ``"volume"``."""
    plat = platform or current_platform()
    up = direction > 0
    if action == "zoom":
        modifier = "command" if plat == "mac" else "ctrl"
        # Ctrl+= zooms in without needing Shift on most keyboard layouts.
        return (modifier, "=") if up else (modifier, "-")
    if action == "volume":
        return ("volumeup",) if up else ("volumedown",)
    raise ValueError(f"Unknown three-finger action: {action}")


def menu_hotkey(command: str, platform: str | None = None) -> Hotkey:
    """Keys for a gesture-menu command (everything except ``"open"``)."""
    plat = platform or current_platform()
    mac = plat == "mac"
    mod = "command" if mac else "ctrl"
    keys: dict[str, Hotkey] = {
        # Ctrl/Cmd+W closes a browser tab, an editor tab and a File Explorer window.
        "close_tab": (mod, "w"),
        "new_tab": (mod, "t"),
        "reopen_tab": (mod, "shift", "t"),
        "close_window": ("command", "shift", "w") if mac else ("alt", "f4"),
        "back": ("command", "[") if mac else ("alt", "left"),
        "forward": ("command", "]") if mac else ("alt", "right"),
        "reload": ("command", "r") if mac else ("f5",),
        "copy": (mod, "c"),
        "paste": (mod, "v"),
        "undo": (mod, "z"),
        "enter": ("enter",),
        "escape": ("esc",),
        "show_desktop": vertical_swipe_hotkey("down", plat),
        "task_view": vertical_swipe_hotkey("up", plat),
    }
    if plat == "windows":
        keys |= {"minimize": ("win", "down"), "maximize": ("win", "up"), "file_manager": ("win", "e")}
    elif mac:
        keys |= {
            "minimize": ("command", "m"),
            "maximize": ("ctrl", "command", "f"),  # full screen on and off
            "file_manager": ("command", "option", "space"),  # a Finder window
        }
    else:
        keys |= {
            "minimize": ("winleft", "h"),
            "maximize": ("winleft", "up"),
            "file_manager": ("winleft", "e"),
        }
    try:
        return keys[command]
    except KeyError:
        raise ValueError(f"Unknown menu command: {command}") from None


def windows_window_command(command: str) -> bool:
    """Minimize or maximize/restore the active window on Windows.

    Win+Down only restores a maximized window (it needs a second press to
    minimize), so we ask Windows directly. Returns False when there is no
    active window, so the caller can fall back to the hotkey.
    """
    import ctypes

    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return False
    sw_maximize, sw_minimize, sw_restore = 3, 6, 9
    if command == "minimize":
        user32.ShowWindow(hwnd, sw_minimize)
    elif command == "maximize":
        user32.ShowWindow(hwnd, sw_restore if user32.IsZoomed(hwnd) else sw_maximize)
    else:
        return False
    return True


def run_menu_command(controller: Controller, command: str, platform: str | None = None) -> None:
    """Carry out a gesture-menu command on ``controller``."""
    if command == "none":
        return
    if command == "open":
        # Opens the file, folder or link under the cursor.
        controller.double_click()
        return
    if command in ("minimize", "maximize") and controller.window_command(command):
        return
    controller.hotkey(menu_hotkey(command, platform))


def scroll_units_per_notch(platform: str | None = None) -> int:
    """pyautogui scroll units for one wheel notch.

    On Windows pyautogui sends raw wheel deltas, where one notch is 120.
    On macOS and Linux one unit is already one notch (line).
    """
    return 120 if (platform or current_platform()) == "windows" else 1


def windows_hscroll(wheel_units: int) -> None:
    """Horizontal wheel on Windows (positive = right).

    pyautogui 0.9.54 sends a *vertical* wheel event for ``hscroll`` on
    Windows, so we call ``mouse_event`` with ``MOUSEEVENTF_HWHEEL`` ourselves.
    """
    import ctypes

    mouseeventf_hwheel = 0x01000
    ctypes.windll.user32.mouse_event(mouseeventf_hwheel, 0, 0, int(wheel_units), 0)  # type: ignore[attr-defined]


def mac_hscroll(lines: int) -> None:
    """Horizontal scroll on macOS (positive = right).

    pyautogui 0.9.54 gets the sign wrong for small leftward scrolls on macOS
    (``-1 * clicks % 10`` is positive), so scrolling left went right.
    """
    import Quartz  # installed with pyautogui on macOS (pyobjc)

    remaining = int(lines)
    while remaining:
        step = max(-10, min(10, remaining))
        event = Quartz.CGEventCreateScrollWheelEvent(None, Quartz.kCGScrollEventUnitLine, 2, 0, step)
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)
        remaining -= step


class Controller:
    """Interface for anything that can move the mouse and press keys."""

    def screen_size(self) -> tuple[int, int]:
        raise NotImplementedError

    def move(self, x: int, y: int) -> None:
        raise NotImplementedError

    def click(self, button: str = "left") -> None:
        raise NotImplementedError

    def mouse_down(self, button: str = "left") -> None:
        raise NotImplementedError

    def mouse_up(self, button: str = "left") -> None:
        raise NotImplementedError

    def scroll(self, notches: int) -> None:
        raise NotImplementedError

    def hscroll(self, notches: int) -> None:
        raise NotImplementedError

    def hotkey(self, keys: Hotkey) -> None:
        raise NotImplementedError

    def double_click(self, button: str = "left") -> None:
        self.click(button)
        self.click(button)

    def window_command(self, command: str) -> bool:
        """Minimize or maximize the active window natively. False = use the hotkey."""
        return False

    def release_all(self) -> None:
        """Make sure no button is left pressed (called on pause and exit)."""


class FailSafeTriggered(RuntimeError):
    """The user pushed the real mouse into a screen corner."""


class PyAutoGuiController(Controller):
    def __init__(
        self,
        platform: str | None = None,
        native_hscroll: Callable[[int], None] | None = None,
        native_window: Callable[[str], bool] | None = None,
    ) -> None:
        try:
            import pyautogui  # imported lazily: it needs a display to load
        except Exception as exc:  # pragma: no cover - depends on the machine
            raise RuntimeError(
                "pyautogui could not start. On Linux use an X11 session; "
                "on macOS allow Accessibility for your terminal. "
                f"Details: {exc}"
            ) from exc

        self._pg = pyautogui
        # Fail-safe: slamming the real mouse into a corner stops AirTouch.
        pyautogui.FAILSAFE = True
        # pyautogui sleeps 0.1 s after every call by default, which makes the
        # cursor laggy. We pace calls ourselves through the camera frame rate.
        pyautogui.PAUSE = 0
        self._platform = platform or current_platform()
        self._units = scroll_units_per_notch(self._platform)
        self._pressed: list[str] = []
        if native_hscroll is None:
            native_hscroll = {"windows": windows_hscroll, "mac": mac_hscroll}.get(self._platform)
        self._native_hscroll = native_hscroll
        if native_window is None and self._platform == "windows":
            native_window = windows_window_command
        self._native_window = native_window

    def _guard(self, fn: Callable[[], None]) -> None:
        try:
            fn()
        except self._pg.FailSafeException as exc:
            raise FailSafeTriggered(str(exc)) from exc

    def screen_size(self) -> tuple[int, int]:
        width, height = self._pg.size()
        return int(width), int(height)

    def move(self, x: int, y: int) -> None:
        self._guard(lambda: self._pg.moveTo(x, y, _pause=False))

    def click(self, button: str = "left") -> None:
        self._guard(lambda: self._pg.click(button=button, _pause=False))

    def mouse_down(self, button: str = "left") -> None:
        self._guard(lambda: self._pg.mouseDown(button=button, _pause=False))
        if button not in self._pressed:
            self._pressed.append(button)

    def mouse_up(self, button: str = "left") -> None:
        if button in self._pressed:
            self._pressed.remove(button)
        self._guard(lambda: self._pg.mouseUp(button=button, _pause=False))

    def scroll(self, notches: int) -> None:
        if notches:
            self._guard(lambda: self._pg.scroll(int(notches) * self._units, _pause=False))

    def hscroll(self, notches: int) -> None:
        if not notches:
            return
        amount = int(notches) * self._units
        if self._native_hscroll is not None:
            native = self._native_hscroll
            # Check the fail-safe first, like pyautogui does for its own calls.
            self._guard(lambda: self._pg.failSafeCheck())
            native(amount)
        else:
            self._guard(lambda: self._pg.hscroll(amount, _pause=False))

    def hotkey(self, keys: Hotkey) -> None:
        self._guard(lambda: self._pg.hotkey(*keys, interval=0.02, _pause=False))

    def double_click(self, button: str = "left") -> None:
        self._guard(lambda: self._pg.doubleClick(button=button, _pause=False))

    def window_command(self, command: str) -> bool:
        if self._native_window is None:
            return False
        self._guard(lambda: self._pg.failSafeCheck())
        try:
            return self._native_window(command)
        except Exception:  # pragma: no cover - depends on the machine
            return False

    def release_all(self) -> None:
        for button in list(self._pressed):
            # Never let cleanup fail, even when the fail-safe trips.
            with contextlib.suppress(Exception):
                self._pg.mouseUp(button=button, _pause=False)
        self._pressed.clear()


class DryRunController(Controller):
    """Prints actions instead of performing them."""

    def __init__(
        self,
        screen: tuple[int, int] = (1920, 1080),
        log: Callable[[str], None] = print,
        log_moves: bool = False,
    ) -> None:
        self._screen = screen
        self._log = log
        self._log_moves = log_moves
        self.events: list[tuple] = []

    def screen_size(self) -> tuple[int, int]:
        return self._screen

    def move(self, x: int, y: int) -> None:
        self.events.append(("move", x, y))
        if self._log_moves:
            self._log(f"[dry-run] move to ({x}, {y})")

    def click(self, button: str = "left") -> None:
        self.events.append(("click", button))
        self._log(f"[dry-run] {button} click")

    def mouse_down(self, button: str = "left") -> None:
        self.events.append(("down", button))
        self._log(f"[dry-run] {button} button down (drag start)")

    def mouse_up(self, button: str = "left") -> None:
        self.events.append(("up", button))
        self._log(f"[dry-run] {button} button up (drop)")

    def scroll(self, notches: int) -> None:
        self.events.append(("scroll", notches))
        self._log(f"[dry-run] scroll {'up' if notches > 0 else 'down'} {abs(notches)}")

    def hscroll(self, notches: int) -> None:
        self.events.append(("hscroll", notches))
        self._log(f"[dry-run] scroll {'right' if notches > 0 else 'left'} {abs(notches)}")

    def hotkey(self, keys: Hotkey) -> None:
        self.events.append(("hotkey", keys))
        self._log(f"[dry-run] hotkey {'+'.join(keys)}")

    def double_click(self, button: str = "left") -> None:
        self.events.append(("double_click", button))
        self._log(f"[dry-run] {button} double click")
