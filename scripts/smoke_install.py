"""Check that a fresh install of AirTouch's dependencies really works.

CI runs this on Windows, macOS and Linux right after
``pip install -r requirements.txt``. It needs no webcam and no display:

1. imports MediaPipe, OpenCV and numpy (and pyautogui where a display exists),
2. downloads the hand model and runs it on a blank frame,
3. runs the real app loop (real MediaPipe tracker, real OpenCV calls) for
   a few blank frames with a dry-run controller.

Usage (from the repository root): ``python scripts/smoke_install.py``
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from airtouch import app, doctor
from airtouch.config import Config
from airtouch.controller import DryRunController


class BlankCamera:
    """Delivers ``frames`` black frames, then stops the loop like Ctrl+C."""

    def __init__(self, frames: int = 30) -> None:
        import numpy as np

        self._frame = np.zeros((480, 640, 3), dtype=np.uint8)
        self.left = frames

    def read(self):
        if self.left == 0:
            raise KeyboardInterrupt
        self.left -= 1
        return self._frame

    def release(self) -> None:
        pass


def main() -> int:
    cfg = Config().updated(show_preview=False, max_fps=0.0)
    checks = [doctor.check_python, doctor.check_packages, doctor.check_model]
    if not sys.platform.startswith("linux") or os.environ.get("DISPLAY"):
        checks.append(doctor.check_desktop)
    text, code = doctor.report(doctor.run_checks(cfg, checks))
    print(text)
    if code:
        return code

    camera = BlankCamera()
    controller = DryRunController(log=print)
    code = app.run(cfg, controller=controller, camera=camera)
    if code != 0 or camera.left != 0:
        print(f"App loop failed: exit code {code}, {camera.left} frames left")
        return 1
    print("App loop ran 30 frames with the real hand tracker.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
