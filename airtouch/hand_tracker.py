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
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from airtouch.landmarks import hand_size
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


class ModelError(ValueError, RuntimeError):
    """The model file given with --model can't be used.

    A ``RuntimeError`` too, so the command line reports it like any other
    startup problem instead of printing a traceback.
    """


def is_model_file(path: Path) -> bool:
    """True if ``path`` looks like a MediaPipe ``.task`` bundle (a zip archive).

    Catches the usual broken downloads: an HTML login page from a hotel or
    office Wi-Fi portal, or a file cut short when the connection dropped.
    """
    try:
        return path.is_file() and zipfile.is_zipfile(path)
    except OSError:
        return False


def _certificate_hint(exc: BaseException) -> str:
    """Extra advice when Python can't check HTTPS certificates.

    Python from python.org on macOS ships without root certificates until
    "Install Certificates.command" has been run, so every download fails.
    """
    if "CERTIFICATE_VERIFY_FAILED" not in str(exc):
        return ""
    if sys.platform == "darwin":
        return (
            "Python can't verify HTTPS certificates. Open the Python folder in Applications\n"
            "and double-click 'Install Certificates.command', then try again.\n"
        )
    return "Python can't verify HTTPS certificates. Check the system date and any proxy settings.\n"


def ensure_model(model_path: str = "", url: str = MODEL_URL, log: LogFn | None = None) -> Path:
    """Return a path to the hand model, downloading it if needed."""
    log = log or _logger.info
    if model_path:
        path = Path(model_path).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"Model file not found: {path}")
        if not is_model_file(path):
            raise ModelError(
                f"{path} is not a MediaPipe hand model. Download hand_landmarker.task from\n"
                f"  {url}\n"
                "or leave out --model to let AirTouch download it."
            )
        return path

    path = default_cache_dir() / MODEL_FILENAME
    if is_model_file(path):
        return path
    if path.exists():
        log(f"The cached hand model at {path} is damaged, downloading it again.")
        path.unlink()

    path.parent.mkdir(parents=True, exist_ok=True)
    log(f"Downloading hand model (about 8 MB) to {path} ...")
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), suffix=".part")
    os.close(fd)
    try:
        with urllib.request.urlopen(url, timeout=60) as response, open(tmp_name, "wb") as out:
            shutil.copyfileobj(response, out)
        if os.path.getsize(tmp_name) == 0:
            raise OSError("downloaded file is empty")
        if not zipfile.is_zipfile(tmp_name):
            raise OSError(
                "the download is not a model file (a Wi-Fi login page or a proxy may have answered instead)"
            )
        os.replace(tmp_name, path)
    except Exception as exc:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)
        raise RuntimeError(
            "Could not download the hand model. Download it manually from\n"
            f"  {url}\n"
            "and run AirTouch with --model path/to/hand_landmarker.task\n"
            f"{_certificate_hint(exc)}"
            f"Details: {exc}"
        ) from exc
    log("Model ready.")
    return path


def native_library_message(exc: BaseException) -> str:
    """Explain a system library that MediaPipe needs but can't load."""
    text = str(exc)
    if "libEGL" in text or "libGLES" in text or "libGL." in text:
        hint = (
            "MediaPipe needs the OpenGL/EGL system libraries. On Debian or Ubuntu run:\n"
            "  sudo apt install libegl1 libgles2 libgl1\n"
            "On Fedora: sudo dnf install mesa-libEGL mesa-libGLES"
        )
    elif sys.platform.startswith("win"):
        hint = (
            "Install the latest Microsoft Visual C++ Redistributable (x64) from Microsoft, "
            "then start AirTouch again."
        )
    else:
        hint = "Reinstall with 'pip install -r requirements.txt' and see docs/troubleshooting.md."
    return f"MediaPipe could not load a system library: {text}\n{hint}"


@dataclass
class HandResult:
    landmarks: list[Point]  # 21 points, normalised image coordinates
    handedness: str  # "Left" or "Right" as reported by MediaPipe
    score: float


HAND_PREFERENCES = ("any", "left", "right")


def _swap(label: str) -> str:
    return {"Left": "Right", "Right": "Left"}.get(label, label)


def select_hand(
    results: list[HandResult], preferred: str = "any", mirrored: bool = True
) -> HandResult | None:
    """Pick the hand to follow from everything that was detected.

    MediaPipe labels hands assuming a mirrored (selfie) image, so the labels
    are swapped when the frame is not mirrored. Among the candidates the
    biggest hand wins, since it is usually the one closest to the camera.
    """
    if preferred not in HAND_PREFERENCES:
        raise ValueError(f"preferred must be one of {HAND_PREFERENCES}")
    candidates = list(results)
    if preferred != "any":
        wanted = preferred.capitalize()
        candidates = [r for r in candidates if (r.handedness if mirrored else _swap(r.handedness)) == wanted]
    if not candidates:
        return None
    return max(candidates, key=lambda r: hand_size(r.landmarks))


class HandTracker:
    """Detects hands per frame in video mode."""

    def __init__(
        self,
        model_path: str = "",
        min_detection_confidence: float = 0.6,
        min_presence_confidence: float = 0.6,
        min_tracking_confidence: float = 0.6,
        log: LogFn | None = None,
        num_hands: int = 1,
    ) -> None:
        model = ensure_model(model_path, log=log)
        try:
            import mediapipe as mp
            from mediapipe.tasks.python import vision
            from mediapipe.tasks.python.core.base_options import BaseOptions
        except OSError as exc:
            raise RuntimeError(native_library_message(exc)) from exc

        self._mp = mp
        # Hand MediaPipe the bytes rather than the path: its native loader can't
        # open paths with non-ASCII characters on Windows (e.g. a user folder named José).
        options = vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_buffer=model.read_bytes()),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=max(1, int(num_hands)),
            min_hand_detection_confidence=min_detection_confidence,
            min_hand_presence_confidence=min_presence_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )
        try:
            self._landmarker = vision.HandLandmarker.create_from_options(options)
        except OSError as exc:
            raise RuntimeError(native_library_message(exc)) from exc
        self._start = time.monotonic()
        self._last_ts = -1

    def _timestamp_ms(self) -> int:
        # VIDEO mode needs strictly increasing timestamps.
        ts = int((time.monotonic() - self._start) * 1000)
        if ts <= self._last_ts:
            ts = self._last_ts + 1
        self._last_ts = ts
        return ts

    def process_all(self, rgb_frame) -> list[HandResult]:
        """Detect every hand in an RGB ``numpy`` image (height x width x 3, uint8)."""
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb_frame)
        result = self._landmarker.detect_for_video(image, self._timestamp_ms())
        hands: list[HandResult] = []
        for i, hand_landmarks in enumerate(result.hand_landmarks or []):
            points = [(p.x, p.y, p.z) for p in hand_landmarks]
            label, score = "Unknown", 0.0
            if result.handedness and len(result.handedness) > i and result.handedness[i]:
                category = result.handedness[i][0]
                label = category.category_name or "Unknown"
                score = float(category.score or 0.0)
            hands.append(HandResult(points, label, score))
        return hands

    def process(self, rgb_frame) -> HandResult | None:
        """Detect hands and return the first one, or None."""
        hands = self.process_all(rgb_frame)
        return hands[0] if hands else None

    def close(self) -> None:
        self._landmarker.close()

    def __enter__(self) -> HandTracker:
        return self

    def __exit__(self, *exc) -> None:
        self.close()
