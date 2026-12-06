"""``airtouch --check``: a quick health check before the first real session.

Each check answers one question a new user would otherwise find out the hard
way: are the packages installed, does the hand model load, does the camera
deliver frames, and will the desktop accept synthetic mouse input. Nothing
here moves the mouse.
"""

from __future__ import annotations

import importlib
import platform
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from importlib import metadata

from airtouch.config import Config
from airtouch.platform_checks import check_environment

OK = "ok"
WARN = "warn"
FAIL = "fail"


@dataclass
class Check:
    name: str
    status: str  # OK, WARN or FAIL
    detail: str


CheckFn = Callable[[Config], Iterable[Check]]

# (import name, pip package) for everything AirTouch needs at run time.
REQUIRED = (
    ("mediapipe", "mediapipe"),
    ("cv2", "opencv-contrib-python"),
    ("numpy", "numpy"),
    ("pyautogui", "pyautogui"),
)


def _installed(dist: str) -> str | None:
    try:
        return metadata.version(dist)
    except metadata.PackageNotFoundError:
        return None


def check_python(cfg: Config) -> Iterable[Check]:
    version = platform.python_version()
    status = OK if sys.version_info >= (3, 10) else FAIL
    yield Check("Python", status, f"{version} at {sys.executable}")


def check_packages(
    cfg: Config,
    importer: Callable[[str], object] = importlib.import_module,
    installed: Callable[[str], str | None] = _installed,
) -> Iterable[Check]:
    for module, dist in REQUIRED:
        if module == "pyautogui":
            continue  # needs a display to import; checked with the desktop
        try:
            importer(module)
        except ImportError as exc:
            yield Check(dist, FAIL, f"can't import {module}: {exc}. Run: pip install -r requirements.txt")
            continue
        yield Check(dist, OK, installed(dist) or "installed")
    if installed("opencv-python") and installed("opencv-contrib-python"):
        yield Check(
            "OpenCV",
            WARN,
            "both opencv-python and opencv-contrib-python are installed and share the cv2 folder. "
            "Run: pip uninstall -y opencv-python opencv-contrib-python && pip install -r requirements.txt",
        )


def check_model(cfg: Config) -> Iterable[Check]:
    """Download the model if needed and run it once on a blank frame."""
    try:
        import numpy as np

        from airtouch.hand_tracker import HandTracker, ensure_model

        path = ensure_model(cfg.model_path)
        with HandTracker(str(path)) as tracker:
            tracker.process_all(np.zeros((240, 320, 3), dtype=np.uint8))
    except Exception as exc:
        yield Check("Hand model", FAIL, str(exc))
        return
    yield Check("Hand model", OK, f"loads and runs ({path})")


def check_camera(cfg: Config) -> Iterable[Check]:
    try:
        from airtouch.camera import Camera

        camera = Camera(cfg.camera_index, cfg.frame_width, cfg.frame_height).open()
    except Exception as exc:
        yield Check(f"Camera {cfg.camera_index}", FAIL, str(exc))
        return
    try:
        frame = None
        for _ in range(30):  # some webcams need a few reads to warm up
            frame = camera.read()
            if frame is not None:
                break
    except Exception as exc:
        yield Check(f"Camera {cfg.camera_index}", FAIL, str(exc))
        return
    finally:
        camera.release()
    if frame is None:
        yield Check(f"Camera {cfg.camera_index}", FAIL, "opened but sent no picture")
        return
    height, width = frame.shape[:2]
    yield Check(f"Camera {cfg.camera_index}", OK, f"{width}x{height}")


def check_desktop(cfg: Config) -> Iterable[Check]:
    for warning in check_environment(three_finger_action=cfg.three_finger_action):
        yield Check("Desktop", WARN, warning)
    try:
        import pyautogui

        width, height = pyautogui.size()
    except Exception as exc:
        yield Check("Mouse control", FAIL, f"pyautogui could not start: {exc}")
        return
    yield Check("Mouse control", OK, f"primary screen {width}x{height}")


DEFAULT_CHECKS: tuple[CheckFn, ...] = (check_python, check_packages, check_model, check_camera, check_desktop)

_MARKS = {OK: "[ok]  ", WARN: "[warn]", FAIL: "[FAIL]"}


def run_checks(cfg: Config, checks: Iterable[CheckFn] = DEFAULT_CHECKS) -> list[Check]:
    results: list[Check] = []
    for check in checks:
        try:
            results.extend(check(cfg))
        except Exception as exc:  # a broken check shouldn't hide the others
            results.append(Check(getattr(check, "__name__", "check"), FAIL, f"crashed: {exc}"))
    return results


def report(results: Iterable[Check]) -> tuple[str, int]:
    """Text for the terminal and the exit code (1 if anything failed)."""
    results = list(results)
    lines = [f"{_MARKS[r.status]} {r.name}: {r.detail}" for r in results]
    failed = [r for r in results if r.status == FAIL]
    if failed:
        lines.append(f"{len(failed)} problem(s) found. See docs/troubleshooting.md.")
    else:
        lines.append("All set. Start AirTouch with: python -m airtouch")
    return "\n".join(lines), 1 if failed else 0
