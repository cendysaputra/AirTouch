import io

import pytest

from airtouch import hand_tracker as ht


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


@pytest.fixture
def cache(monkeypatch, tmp_path):
    monkeypatch.setattr(ht, "default_cache_dir", lambda: tmp_path / "cache")
    return tmp_path / "cache"


def test_explicit_model_path_is_used(tmp_path):
    model = tmp_path / "my.task"
    model.write_bytes(b"model")
    assert ht.ensure_model(str(model)) == model


def test_missing_explicit_model_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        ht.ensure_model(str(tmp_path / "nope.task"))


def test_downloads_once_and_caches(monkeypatch, cache):
    calls = []

    def fake_urlopen(url, timeout):
        calls.append(url)
        return FakeResponse(b"x" * 100)

    monkeypatch.setattr(ht.urllib.request, "urlopen", fake_urlopen)
    first = ht.ensure_model(log=lambda _: None)
    second = ht.ensure_model(log=lambda _: None)
    assert first == second == cache / ht.MODEL_FILENAME
    assert first.read_bytes() == b"x" * 100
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


@pytest.mark.parametrize("platform", ["win32", "darwin", "linux"])
def test_default_cache_dir_per_platform(monkeypatch, platform):
    monkeypatch.setattr(ht.sys, "platform", platform)
    path = ht.default_cache_dir()
    assert path.name == "airtouch"
