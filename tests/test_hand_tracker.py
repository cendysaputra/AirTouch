import io
import zipfile

import pytest

from airtouch import hand_tracker as ht


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def model_bytes(payload: bytes = b"weights") -> bytes:
    """A tiny stand-in for a .task bundle, which is a zip archive.

    The entry gets a fixed timestamp so two calls give the same bytes even when
    they straddle the zip format's two-second clock tick.
    """
    buf = io.BytesIO()
    entry = zipfile.ZipInfo("hand_landmarks_detector.tflite", date_time=(2026, 1, 1, 0, 0, 0))
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(entry, payload)
    return buf.getvalue()


@pytest.fixture
def cache(monkeypatch, tmp_path):
    monkeypatch.setattr(ht, "default_cache_dir", lambda: tmp_path / "cache")
    return tmp_path / "cache"


def test_explicit_model_path_is_used(tmp_path):
    model = tmp_path / "my.task"
    model.write_bytes(model_bytes())
    assert ht.ensure_model(str(model)) == model


def test_missing_explicit_model_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        ht.ensure_model(str(tmp_path / "nope.task"))


def test_downloads_once_and_caches(monkeypatch, cache):
    calls = []

    def fake_urlopen(url, timeout):
        calls.append(url)
        return FakeResponse(model_bytes())

    monkeypatch.setattr(ht.urllib.request, "urlopen", fake_urlopen)
    first = ht.ensure_model(log=lambda _: None)
    second = ht.ensure_model(log=lambda _: None)
    assert first == second == cache / ht.MODEL_FILENAME
    assert first.read_bytes() == model_bytes()
    assert calls == [ht.MODEL_URL]


def test_failed_download_leaves_no_partial_file(monkeypatch, cache):
    def broken(url, timeout):
        raise OSError("network down")

    monkeypatch.setattr(ht.urllib.request, "urlopen", broken)
    with pytest.raises(RuntimeError, match="--model"):
        ht.ensure_model(log=lambda _: None)
    assert list(cache.iterdir()) == []


def test_empty_download_is_rejected(monkeypatch, cache):
    monkeypatch.setattr(ht.urllib.request, "urlopen", lambda url, timeout: FakeResponse(b""))
    with pytest.raises(RuntimeError):
        ht.ensure_model(log=lambda _: None)
    assert not (cache / ht.MODEL_FILENAME).exists()


def test_explicit_model_that_is_not_a_model_is_explained(tmp_path):
    bogus = tmp_path / "hand_landmarker.task"
    bogus.write_text("<html>Sign in to the Wi-Fi</html>")
    with pytest.raises(ValueError, match="not a MediaPipe hand model"):
        ht.ensure_model(str(bogus))


def test_damaged_cached_model_is_downloaded_again(monkeypatch, cache):
    cache.mkdir(parents=True)
    (cache / ht.MODEL_FILENAME).write_bytes(b"half a file")
    monkeypatch.setattr(ht.urllib.request, "urlopen", lambda url, timeout: FakeResponse(model_bytes()))
    messages = []
    path = ht.ensure_model(log=messages.append)
    assert ht.is_model_file(path)
    assert any("damaged" in m for m in messages)


def test_captive_portal_page_is_not_saved_as_the_model(monkeypatch, cache):
    page = b"<html><body>Please log in to continue</body></html>"
    monkeypatch.setattr(ht.urllib.request, "urlopen", lambda url, timeout: FakeResponse(page))
    with pytest.raises(RuntimeError, match="login page"):
        ht.ensure_model(log=lambda _: None)
    assert not (cache / ht.MODEL_FILENAME).exists()
    assert list(cache.iterdir()) == []


@pytest.mark.parametrize(
    ("platform", "advice"),
    [("darwin", "Install Certificates.command"), ("linux", "system date")],
)
def test_certificate_errors_come_with_advice(monkeypatch, cache, platform, advice):
    def ssl_failure(url, timeout):
        raise OSError("<urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed>")

    monkeypatch.setattr(ht.urllib.request, "urlopen", ssl_failure)
    monkeypatch.setattr(ht.sys, "platform", platform)
    with pytest.raises(RuntimeError, match=advice):
        ht.ensure_model(log=lambda _: None)


@pytest.mark.parametrize("platform", ["win32", "darwin", "linux"])
def test_default_cache_dir_per_platform(monkeypatch, platform):
    monkeypatch.setattr(ht.sys, "platform", platform)
    path = ht.default_cache_dir()
    assert path.name == "airtouch"


def _result(label, scale=1.0):
    from tests.synthetic import point

    return ht.HandResult(point(scale=scale), label, 0.9)


def test_select_hand_any_prefers_the_biggest_hand():
    small, big = _result("Left", 0.5), _result("Right", 1.0)
    assert ht.select_hand([small, big]) is big
    assert ht.select_hand([]) is None


def test_select_hand_by_label_on_mirrored_frames():
    left, right = _result("Left"), _result("Right", 0.5)
    assert ht.select_hand([left, right], "right") is right
    assert ht.select_hand([left, right], "left") is left
    assert ht.select_hand([left], "right") is None


def test_select_hand_swaps_labels_without_mirroring():
    left = _result("Left")
    assert ht.select_hand([left], "right", mirrored=False) is left
    assert ht.select_hand([left], "left", mirrored=False) is None


def test_select_hand_rejects_unknown_preference():
    with pytest.raises(ValueError):
        ht.select_hand([], "both")


def test_tracker_loads_the_model_from_memory(monkeypatch, tmp_path):
    """Paths like C:\\Users\\José\\... break MediaPipe's file loader on Windows."""
    import sys
    import types

    model = tmp_path / "Jos\u00e9" / "hand_landmarker.task"
    model.parent.mkdir()
    model.write_bytes(model_bytes())
    seen = {}

    class BaseOptions:
        def __init__(self, **kwargs):
            seen.update(kwargs)

    class HandLandmarker:
        @staticmethod
        def create_from_options(options):
            return HandLandmarker()

        def close(self):
            pass

    vision = types.SimpleNamespace(
        HandLandmarkerOptions=lambda **kw: kw,
        RunningMode=types.SimpleNamespace(VIDEO="video"),
        HandLandmarker=HandLandmarker,
    )
    modules = {
        "mediapipe": types.ModuleType("mediapipe"),
        "mediapipe.tasks": types.ModuleType("mediapipe.tasks"),
        "mediapipe.tasks.python": types.SimpleNamespace(vision=vision),
        "mediapipe.tasks.python.core": types.ModuleType("mediapipe.tasks.python.core"),
        "mediapipe.tasks.python.core.base_options": types.SimpleNamespace(BaseOptions=BaseOptions),
    }
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)

    with ht.HandTracker(str(model)):
        pass
    assert seen == {"model_asset_buffer": model_bytes()}


@pytest.mark.parametrize(
    ("error", "platform", "advice"),
    [
        ("libEGL.so.1: cannot open shared object file: No such file or directory", "linux", "libegl1"),
        ("[WinError 126] The specified module could not be found", "win32", "Visual C++"),
        ("something else", "darwin", "pip install -r requirements.txt"),
    ],
)
def test_missing_system_library_is_explained(monkeypatch, error, platform, advice):
    monkeypatch.setattr(ht.sys, "platform", platform)
    message = ht.native_library_message(OSError(error))
    assert error in message
    assert advice in message
