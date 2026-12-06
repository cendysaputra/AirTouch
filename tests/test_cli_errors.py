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
