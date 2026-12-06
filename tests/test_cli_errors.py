"""``airtouch`` should explain startup problems instead of printing a traceback."""

import pytest

from airtouch import app


def fail_with(exc):
    def run(*args, **kwargs):
        raise exc

    return run


@pytest.mark.parametrize(
    ("module", "package"),
    [("mediapipe", "mediapipe"), ("cv2", "opencv-contrib-python"), ("pyautogui", "pyautogui")],
)
def test_missing_package_says_what_to_install(monkeypatch, capsys, module, package):
    monkeypatch.setattr(
        app, "run", fail_with(ModuleNotFoundError(f"No module named '{module}'", name=module))
    )
    assert app.main(["--no-preview"]) == 1
    err = capsys.readouterr().err
    assert f"'{package}' package is not installed" in err
    assert "pip install -r requirements.txt" in err


def test_broken_native_library_points_to_troubleshooting(monkeypatch, capsys):
    error = ImportError("libEGL.so.1: cannot open shared object file")
    monkeypatch.setattr(app, "run", fail_with(error))
    assert app.main(["--no-preview"]) == 1
    err = capsys.readouterr().err
    assert "libEGL.so.1" in err
    assert "troubleshooting" in err


def test_ctrl_c_during_startup_exits_quietly(monkeypatch, capsys):
    monkeypatch.setattr(app, "run", fail_with(KeyboardInterrupt()))
    assert app.main(["--no-preview"]) == 130
    assert "stopped" in capsys.readouterr().err


def test_unwritable_log_file_is_reported(tmp_path, capsys):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    assert app.main(["--log-file", str(blocker / "airtouch.log"), "--show-config"]) == 2
    assert "Can't write the log file" in capsys.readouterr().err


def test_unwritable_settings_file_is_reported(tmp_path, capsys):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    assert app.main(["--save-config", str(blocker / "settings.json")]) == 1
    assert "Can't save settings" in capsys.readouterr().err


def test_bad_model_file_is_reported(tmp_path, capsys, monkeypatch):
    from airtouch import hand_tracker

    bogus = tmp_path / "hand_landmarker.task"
    bogus.write_text("not a model")

    def run(cfg, **kwargs):
        hand_tracker.ensure_model(cfg.model_path)

    monkeypatch.setattr(app, "run", run)
    assert app.main(["--model", str(bogus), "--no-preview"]) == 1
    assert "is not a MediaPipe hand model" in capsys.readouterr().err


def test_dry_run_actions_reach_the_log_file(tmp_path):
    from airtouch.log import setup_logging

    log_file = tmp_path / "airtouch.log"
    setup_logging("info", log_file)
    controller = app.create_controller(dry_run=True)
    controller.click("left")
    controller.hotkey(("ctrl", "tab"))
    setup_logging("info")  # closes the file handler
    text = log_file.read_text(encoding="utf-8")
    assert "[dry-run] left click" in text
    assert "ctrl+tab" in text


def test_verbose_without_dry_run_is_pointed_out(capsys):
    assert app.main(["--verbose", "--show-config"]) == 0
    assert "--verbose only adds cursor moves to --dry-run" in capsys.readouterr().err
    assert app.main(["--verbose", "--dry-run", "--show-config"]) == 0
    assert "--verbose only" not in capsys.readouterr().err


def test_windows_dll_error_points_to_the_vc_runtime(monkeypatch, capsys):
    error = ImportError("DLL load failed while importing cv2: The specified module could not be found.")
    monkeypatch.setattr(app, "run", fail_with(error))
    assert app.main(["--no-preview"]) == 1
    assert "Visual C++ Redistributable" in capsys.readouterr().err
