import sys
import types

import pytest

from airtouch.controller import (
    DryRunController,
    FailSafeTriggered,
    PyAutoGuiController,
    current_platform,
)


class FakePyAutoGui(types.ModuleType):
    """Records calls instead of moving the real mouse."""

    class FailSafeException(Exception):
        pass

    def __init__(self):
        super().__init__("pyautogui")
        self.calls = []
        self.FAILSAFE = False
        self.PAUSE = 0.1
        self.fail = False

    def _record(self, name, *args, **kwargs):
        if self.fail:
            raise self.FailSafeException("corner")
        self.calls.append((name, args, kwargs))

    def size(self):
        return (2560, 1440)

    def moveTo(self, *a, **k):
        self._record("moveTo", *a, **k)

    def click(self, *a, **k):
        self._record("click", *a, **k)

    def mouseDown(self, *a, **k):
        self._record("mouseDown", *a, **k)

    def mouseUp(self, *a, **k):
        self._record("mouseUp", *a, **k)

    def scroll(self, *a, **k):
        self._record("scroll", *a, **k)

    def hscroll(self, *a, **k):
        self._record("hscroll", *a, **k)

    def hotkey(self, *a, **k):
        self._record("hotkey", *a, **k)

    def doubleClick(self, *a, **k):
        self._record("doubleClick", *a, **k)

    def failSafeCheck(self):
        if self.fail:
            raise self.FailSafeException("corner")


@pytest.fixture
def fake_pg(monkeypatch):
    fake = FakePyAutoGui()
    monkeypatch.setitem(sys.modules, "pyautogui", fake)
    return fake


def test_setup_turns_on_failsafe_and_removes_pause(fake_pg):
    PyAutoGuiController(platform="linux")
    assert fake_pg.FAILSAFE is True
    assert fake_pg.PAUSE == 0


def test_calls_skip_pyautogui_pause(fake_pg):
    c = PyAutoGuiController(platform="linux")
    assert c.screen_size() == (2560, 1440)
    c.move(10, 20)
    c.click("right")
    c.hotkey(("ctrl", "tab"))
    names = [name for name, _, _ in fake_pg.calls]
    assert names == ["moveTo", "click", "hotkey"]
    assert all(kwargs.get("_pause") is False for _, _, kwargs in fake_pg.calls)
    assert fake_pg.calls[2][1] == ("ctrl", "tab")


@pytest.mark.parametrize("platform, expected", [("windows", 360), ("mac", 3), ("linux", 3)])
def test_scroll_converts_notches(fake_pg, platform, expected):
    c = PyAutoGuiController(platform=platform)
    c.scroll(3)
    c.scroll(0)
    assert fake_pg.calls == [("scroll", (expected,), {"_pause": False})]


def test_hscroll_on_linux_uses_pyautogui(fake_pg):
    PyAutoGuiController(platform="linux").hscroll(-2)
    assert fake_pg.calls == [("hscroll", (-2,), {"_pause": False})]


def test_hscroll_on_windows_sends_a_real_horizontal_wheel_event(fake_pg):
    # Regression: pyautogui.hscroll sends a vertical wheel event on Windows.
    sent = []
    PyAutoGuiController(platform="windows", native_hscroll=sent.append).hscroll(-1)
    assert sent == [-120]
    assert not [c for c in fake_pg.calls if c[0] in ("hscroll", "scroll")]


def test_hscroll_on_mac_keeps_the_sign(fake_pg):
    # Regression: pyautogui turned small leftward scrolls into rightward ones on macOS.
    sent = []
    controller = PyAutoGuiController(platform="mac", native_hscroll=sent.append)
    controller.hscroll(-1)
    controller.hscroll(3)
    assert sent == [-1, 3]


def test_native_hscroll_respects_the_failsafe(fake_pg):
    sent = []
    controller = PyAutoGuiController(platform="windows", native_hscroll=sent.append)
    fake_pg.fail = True
    with pytest.raises(FailSafeTriggered):
        controller.hscroll(1)
    assert sent == []


def test_default_native_hscroll_per_platform(fake_pg):
    from airtouch import controller as ctl

    assert PyAutoGuiController(platform="windows")._native_hscroll is ctl.windows_hscroll
    assert PyAutoGuiController(platform="mac")._native_hscroll is ctl.mac_hscroll
    assert PyAutoGuiController(platform="linux")._native_hscroll is None


def test_failsafe_is_translated(fake_pg):
    c = PyAutoGuiController(platform="linux")
    fake_pg.fail = True
    with pytest.raises(FailSafeTriggered):
        c.move(0, 0)


def test_release_all_lets_go_of_held_buttons_even_in_failsafe(fake_pg):
    c = PyAutoGuiController(platform="linux")
    c.mouse_down("left")
    fake_pg.fail = True
    c.release_all()  # must not raise
    fake_pg.fail = False
    c.release_all()  # nothing left to release
    assert [n for n, _, _ in fake_pg.calls] == ["mouseDown"]


def test_dry_run_records_and_logs():
    lines = []
    c = DryRunController(screen=(800, 600), log=lines.append)
    c.move(1, 2)
    c.click()
    c.mouse_down()
    c.mouse_up()
    c.scroll(-2)
    c.hotkey(("alt", "tab"))
    assert c.screen_size() == (800, 600)
    assert c.events[0] == ("move", 1, 2)
    assert "scroll down 2" in lines[-2]
    assert lines[-1].endswith("alt+tab")
    assert not any("move" in line for line in lines), "moves are only logged with log_moves"


@pytest.mark.parametrize(
    "name, expected", [("win32", "windows"), ("darwin", "mac"), ("linux", "linux"), ("freebsd13", "linux")]
)
def test_current_platform(name, expected):
    assert current_platform(name) == expected


# --- Gesture-menu commands --------------------------------------------------

from airtouch.config import MENU_COMMANDS  # noqa: E402
from airtouch.controller import menu_hotkey, run_menu_command  # noqa: E402


@pytest.mark.parametrize("platform", ["windows", "mac", "linux"])
@pytest.mark.parametrize("command", [c for c in MENU_COMMANDS if c not in ("none", "open")])
def test_every_menu_command_has_keys_on_every_platform(command, platform):
    keys = menu_hotkey(command, platform)
    assert keys and all(isinstance(k, str) and k for k in keys)


def test_menu_hotkeys_follow_the_platform():
    assert menu_hotkey("close_tab", "windows") == ("ctrl", "w")
    assert menu_hotkey("close_tab", "mac") == ("command", "w")
    assert menu_hotkey("close_window", "windows") == ("alt", "f4")
    assert menu_hotkey("back", "linux") == ("alt", "left")
    assert menu_hotkey("minimize", "mac") == ("command", "m")
    with pytest.raises(ValueError):
        menu_hotkey("explode", "windows")


def test_open_is_a_double_click():
    dry = DryRunController(log=lambda _: None)
    run_menu_command(dry, "open", "windows")
    assert dry.events == [("double_click", "left")]


def test_none_does_nothing():
    dry = DryRunController(log=lambda _: None)
    run_menu_command(dry, "none", "windows")
    assert dry.events == []


def test_minimize_uses_the_native_window_call_when_there_is_one(fake_pg):
    seen = []
    ctl = PyAutoGuiController(platform="windows", native_window=lambda c: seen.append(c) or True)
    run_menu_command(ctl, "minimize", "windows")
    assert seen == ["minimize"]
    assert not [c for c in fake_pg.calls if c[0] == "hotkey"]


def test_minimize_falls_back_to_the_hotkey(fake_pg):
    ctl = PyAutoGuiController(platform="windows", native_window=lambda c: False)
    run_menu_command(ctl, "minimize", "windows")
    assert fake_pg.calls[-1][1] == ("win", "down")


def test_linux_has_no_native_window_call(fake_pg):
    ctl = PyAutoGuiController(platform="linux")
    assert ctl.window_command("minimize") is False


def test_double_click_goes_through_pyautogui(fake_pg):
    PyAutoGuiController(platform="linux").double_click()
    assert fake_pg.calls[-1] == ("doubleClick", (), {"button": "left", "_pause": False})


def test_native_window_call_respects_the_failsafe(fake_pg):
    ctl = PyAutoGuiController(platform="windows", native_window=lambda c: True)
    fake_pg.fail = True
    with pytest.raises(FailSafeTriggered):
        ctl.window_command("minimize")
