"""Hand landmark detection with MediaPipe.

Uses the MediaPipe Tasks ``HandLandmarker`` (the API that replaced the legacy
``mp.solutions.hands``). The model file (about 8 MB) is downloaded on the first
run and cached in the user's cache folder.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from airtouch.log import get_logger

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/latest/hand_landmarker.task"
)
MODEL_FILENAME = "hand_landmarker.task"

Point = tuple[float, float, float]
LogFn = Callable[[str], None]

_logger = get_logger("tracker")


def default_cache_dir() -> Path:
    """Per-user cache folder for downloaded models."""
    if sys.platform.startswith("win"):
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Caches"
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return base / "airtouch"


def ensure_model(model_path: str = "", url: str = MODEL_URL, log: LogFn | None = None) -> Path:
    """Return a path to the hand model, downloading it if needed."""
    log = log or _logger.info
    if model_path:
        path = Path(model_path).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"Model file not found: {path}")
        return path

    path = default_cache_dir() / MODEL_FILENAME
    if path.is_file() and path.stat().st_size > 0:
        return path

    path.parent.mkdir(parents=True, exist_ok=True)
    log(f"Downloading hand model (about 8 MB) to {path} ...")
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), suffix=".part")
    os.close(fd)
    try:
        with urllib.request.urlopen(url, timeout=60) as response, open(tmp_name, "wb") as out:
            shutil.copyfileobj(response, out)
        if os.path.getsize(tmp_name) == 0:
            raise OSError("downloaded file is empty")
        os.replace(tmp_name, path)
    except Exception as exc:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)
        raise RuntimeError(
            "Could not download the hand model. Download it manually from\n"
            f"  {url}\n"
            "and run AirTouch with --model path/to/hand_landmarker.task\n"
            f"Details: {exc}"
        ) from exc
    log("Model ready.")
    return path


@dataclass
class HandResult:
    landmarks: list[Point]  # 21 points, normalised image coordinates
    handedness: str  # "Left" or "Right" as reported by MediaPipe
    score: float


class HandTracker:
    """Detects one hand per frame in video mode."""

    def __init__(
        self,
        model_path: str = "",
        min_detection_confidence: float = 0.6,
        min_presence_confidence: float = 0.6,
        min_tracking_confidence: float = 0.6,
        log: LogFn | None = None,
    ) -> None:
        import mediapipe as mp
        from mediapipe.tasks.python import vision
        from mediapipe.tasks.python.core.base_options import BaseOptions

        self._mp = mp
        model = ensure_model(model_path, log=log)
        options = vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(model)),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=min_detection_confidence,
            min_hand_presence_confidence=min_presence_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )
        self._landmarker = vision.HandLandmarker.create_from_options(options)
        self._start = time.monotonic()
        self._last_ts = -1

    def _timestamp_ms(self) -> int:
        # VIDEO mode needs strictly increasing timestamps.
        ts = int((time.monotonic() - self._start) * 1000)
        if ts <= self._last_ts:
            ts = self._last_ts + 1
        self._last_ts = ts
        return ts

    def process(self, rgb_frame) -> HandResult | None:
        """Detect a hand in an RGB ``numpy`` image (height x width x 3, uint8)."""
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb_frame)
        result = self._landmarker.detect_for_video(image, self._timestamp_ms())
        if not result.hand_landmarks:
            return None
        points = [(p.x, p.y, p.z) for p in result.hand_landmarks[0]]
        label, score = "Unknown", 0.0
        if result.handedness and result.handedness[0]:
            category = result.handedness[0][0]
            label = category.category_name or "Unknown"
            score = float(category.score or 0.0)
        return HandResult(points, label, score)

    def close(self) -> None:
        self._landmarker.close()

    def __enter__(self) -> HandTracker:
        return self

    def __exit__(self, *exc) -> None:
        self.close()
