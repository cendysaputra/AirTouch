import json

import pytest

from airtouch.config import Config, ConfigError


def test_defaults_are_valid():
    assert Config().validate()


def test_save_and_load_roundtrip(tmp_path):
    cfg = Config(camera_index=2, swipe_action="app", smoothing_beta=4.5)
    path = cfg.save(tmp_path / "airtouch.json")
    loaded = Config.load(path)
    assert loaded == cfg


def test_unknown_key_is_rejected():
    with pytest.raises(ConfigError, match="Unknown setting"):
        Config.from_dict({"camera": 1})


@pytest.mark.parametrize(
    "data",
    [
        {"camera_index": "one"},
        {"camera_index": 1.5},
        {"mirror": "yes"},
        {"scroll_speed": True},
        {"swipe_action": 3},
    ],
)
def test_wrong_types_are_rejected(data):
    with pytest.raises(ConfigError):
        Config.from_dict(data)


def test_ints_are_accepted_for_floats():
    assert Config.from_dict({"scroll_speed": 30}).scroll_speed == 30.0


@pytest.mark.parametrize(
    "changes",
    [
        {"scroll_mode": "wheel"},
        {"swipe_action": "window"},
        {"pinch_threshold": 0.4, "pinch_release_threshold": 0.3},
        {"active_region_margin": 0.5},
        {"active_region_shift_y": -0.5},
        {"finger_extend_ratio": 0.9},
        {"pose_stable_frames": 0},
        {"precision_gain": 0.0},
        {"precision_gain": 1.5},
        {"precision_slow_speed": 1.0, "precision_fast_speed": 0.5},
        {"precision_max_offset": 0.5},
        {"cursor_stabilizer": -0.01},
    ],
)
def test_invalid_values_are_rejected(changes):
    with pytest.raises(ConfigError):
        Config(**changes).validate()


def test_updated_skips_none():
    cfg = Config().updated(camera_index=None, swipe_action="desktop")
    assert cfg.camera_index == 0
    assert cfg.swipe_action == "desktop"


def test_bad_json(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ConfigError, match="not valid JSON"):
        Config.load(path)


def test_missing_file(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        Config.load(tmp_path / "missing.json")


def test_saved_file_is_plain_json(tmp_path):
    path = Config().save(tmp_path / "c.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["swipe_action"] == "tab"


@pytest.mark.parametrize(
    ("key", "suggestion"),
    [("margin", "active_region_margin"), ("swipe_actoin", "swipe_action"), ("camera", "camera_index")],
)
def test_unknown_setting_suggests_the_closest_name(key, suggestion):
    with pytest.raises(ConfigError, match=f"did you mean {suggestion}"):
        Config.from_dict({key: 1})


def test_unknown_setting_without_a_close_match_is_listed_plainly():
    with pytest.raises(ConfigError) as info:
        Config.from_dict({"zzz": 1})
    assert "did you mean" not in str(info.value)
