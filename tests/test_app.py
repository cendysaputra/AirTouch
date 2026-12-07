import pytest

from airtouch.app import ActionRunner, build_parser, config_from_args, create_mapper, main
from airtouch.config import Config
from airtouch.controller import (
    DryRunController,
    adjust_keys,
    scroll_units_per_notch,
    swipe_hotkey,
    vertical_swipe_hotkey,
)
from airtouch.filters import CursorMapper, RelativeCursorMapper
from airtouch.gestures import Click, HScroll, MouseDown, MouseUp, MoveCursor, PauseChanged, Scroll, Swipe


def make_runner(cfg=None):
    cfg = cfg or Config()
    controller = DryRunController(screen=(1000, 800), log=lambda _: None)
    mapper = CursorMapper(1000, 800, margin=0.0, min_cutoff=1000.0, beta=0.0, deadzone_px=0)
    return ActionRunner(cfg, controller, mapper, log=lambda _: None), controller


def test_runner_applies_every_action():
    runner, controller = make_runner(Config(swipe_action="tab"))
    runner.run(
        [
            MoveCursor(0.5, 0.5, reset=True),
            Click("left"),
            MouseDown("left"),
            MouseUp("left"),
            Scroll(3),
            HScroll(-2),
            Swipe("next"),
            Click("right"),
        ],
        t=1.0,
    )
    assert controller.events == [
        ("move", 500, 400),
        ("click", "left"),
        ("down", "left"),
        ("up", "left"),
        ("scroll", 3),
        ("hscroll", -2),
        ("hotkey", ("ctrl", "tab")),
        ("click", "right"),
    ]


def test_runner_skips_repeated_positions():
    runner, controller = make_runner()
    runner.run([MoveCursor(0.5, 0.5, reset=True)], 1.0)
    runner.run([MoveCursor(0.5, 0.5)], 1.1)
    assert [e for e in controller.events if e[0] == "move"] == [("move", 500, 400)]


def test_runner_logs_pause():
    messages = []
    controller = DryRunController(log=lambda _: None)
    mapper = CursorMapper(1920, 1080)
    runner = ActionRunner(Config(), controller, mapper, log=messages.append)
    runner.run([PauseChanged(True)], 0.0)
    assert messages == ["AirTouch paused."]


@pytest.mark.parametrize(
    "action, direction, platform, keys",
    [
        ("tab", "next", "windows", ("ctrl", "tab")),
        ("tab", "previous", "mac", ("ctrl", "shift", "tab")),
        ("app", "next", "windows", ("alt", "tab")),
        ("app", "next", "mac", ("command", "tab")),
        ("app", "previous", "linux", ("alt", "shift", "tab")),
        ("desktop", "next", "windows", ("ctrl", "win", "right")),
        ("desktop", "previous", "mac", ("ctrl", "left")),
        ("desktop", "next", "linux", ("ctrl", "alt", "right")),
    ],
)
def test_swipe_hotkeys(action, direction, platform, keys):
    assert swipe_hotkey(action, direction, platform) == keys


@pytest.mark.parametrize(
    "direction, platform, keys",
    [
        ("up", "windows", ("win", "tab")),
        ("down", "windows", ("win", "d")),
        ("up", "mac", ("ctrl", "up")),
        ("down", "mac", ("ctrl", "down")),
        ("up", "linux", ("winleft",)),
        ("down", "linux", ("winleft", "d")),
    ],
)
def test_vertical_swipe_hotkeys(direction, platform, keys):
    assert vertical_swipe_hotkey(direction, platform) == keys


def test_runner_sends_vertical_swipes():
    runner, controller = make_runner()
    runner.run([Swipe("up")], 0.0)
    assert controller.events[-1][0] == "hotkey"


def test_swipe_hotkey_rejects_unknown_values():
    with pytest.raises(ValueError):
        swipe_hotkey("window", "next", "linux")
    with pytest.raises(ValueError):
        swipe_hotkey("tab", "up", "linux")


@pytest.mark.parametrize(
    "action, direction, platform, keys",
    [
        ("zoom", 1, "windows", ("ctrl", "=")),
        ("zoom", -1, "mac", ("command", "-")),
        ("volume", 1, "windows", ("volumeup",)),
        ("volume", -1, "mac", ("volumedown",)),
    ],
)
def test_adjust_keys(action, direction, platform, keys):
    assert adjust_keys(action, direction, platform) == keys


def test_adjust_keys_rejects_unknown_action():
    with pytest.raises(ValueError):
        adjust_keys("brightness", 1, "linux")


def test_scroll_units():
    assert scroll_units_per_notch("windows") == 120
    assert scroll_units_per_notch("mac") == 1
    assert scroll_units_per_notch("linux") == 1


def test_cli_flags_override_config(tmp_path):
    path = Config(camera_index=3, swipe_action="app").save(tmp_path / "c.json")
    args = build_parser().parse_args(
        ["--config", str(path), "--camera", "1", "--no-preview", "--margin", "0.2", "--invert-scroll"]
    )
    cfg = config_from_args(args)
    assert cfg.camera_index == 1
    assert cfg.swipe_action == "app"  # kept from the file
    assert cfg.show_preview is False
    assert cfg.active_region_margin == 0.2
    assert cfg.invert_scroll is True


def test_save_config_command(tmp_path, capsys):
    target = tmp_path / "out.json"
    assert main(["--save-config", str(target), "--swipe", "desktop"]) == 0
    assert Config.load(target).swipe_action == "desktop"


def test_invalid_cli_value_returns_error(capsys):
    assert main(["--margin", "0.9", "--save-config", "x.json"]) == 2
    assert "active_region_margin" in capsys.readouterr().err


def test_list_cameras_command(monkeypatch, caplog):
    from airtouch import app
    from airtouch.camera import CameraInfo

    monkeypatch.setattr(app, "list_cameras", lambda: [CameraInfo(0, 640, 480), CameraInfo(2, 1280, 720)])
    assert main(["--list-cameras"]) == 0


def test_list_cameras_when_none_found(monkeypatch):
    from airtouch import app

    monkeypatch.setattr(app, "list_cameras", lambda: [])
    assert main(["--list-cameras"]) == 1


def test_create_mapper_follows_cursor_mode():
    absolute = create_mapper(Config(), 800, 600)
    assert type(absolute) is CursorMapper
    relative = create_mapper(Config(cursor_mode="relative", relative_gain=2.5), 800, 600)
    assert isinstance(relative, RelativeCursorMapper)
    assert relative.gain == 2.5


def test_cursor_mode_flag():
    cfg = config_from_args(build_parser().parse_args(["--cursor-mode", "relative"]))
    assert cfg.cursor_mode == "relative"


def test_keep_on_top_sets_the_topmost_property_when_opencv_has_it():
    from airtouch.app import WINDOW_NAME, keep_on_top

    class Cv2:
        WND_PROP_TOPMOST = 5

        def __init__(self):
            self.calls = []

        def setWindowProperty(self, *args):
            self.calls.append(args)

    cv2 = Cv2()
    assert keep_on_top(cv2) is True
    assert cv2.calls == [(WINDOW_NAME, 5, 1)]
    assert keep_on_top(object()) is False


def test_keep_on_top_survives_builds_without_support():
    from airtouch.app import keep_on_top

    class Cv2:
        WND_PROP_TOPMOST = 5

        def setWindowProperty(self, *args):
            raise RuntimeError("not supported")

    assert keep_on_top(Cv2()) is False


def test_close_message_says_how_to_undo():
    from airtouch.app import action_message
    from airtouch.config import Config
    from airtouch.gestures import MenuCommand

    text = action_message(MenuCommand("window", "close_tab"), Config())
    assert "pinky menu down" in text
    plain = action_message(MenuCommand("window", "close_tab"), Config(nav_menu_down="none"))
    assert "reopens" not in plain
    assert action_message(MenuCommand("nav", "back")) == "Menu: Back"


def test_practice_never_uses_the_real_mouse(monkeypatch):
    from airtouch import app
    from airtouch.config import Config

    seen = []

    def create_controller(dry_run, verbose=False):
        seen.append(dry_run)
        raise RuntimeError("stop here")

    monkeypatch.setattr(app, "create_controller", create_controller)
    with pytest.raises(RuntimeError):
        app.run(Config(), practice=True)
    assert seen == [True]
