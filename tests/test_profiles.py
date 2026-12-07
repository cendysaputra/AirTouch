import json

import pytest

from airtouch.app import build_parser, config_from_args, main
from airtouch.config import Config, ConfigError
from airtouch.profiles import PROFILES, apply_profile, profile_names


@pytest.mark.parametrize("name", profile_names())
def test_every_profile_is_valid(name):
    cfg = apply_profile(Config(), name)
    for key, value in PROFILES[name].items():
        assert getattr(cfg, key) == value


def test_unknown_profile_is_an_error():
    with pytest.raises(ConfigError, match="Unknown profile"):
        apply_profile(Config(), "turbo")


def test_profile_flag():
    cfg = config_from_args(build_parser().parse_args(["--profile", "trackpad"]))
    assert cfg.cursor_mode == "relative"


def test_config_file_wins_over_profile_but_keeps_the_rest(tmp_path):
    path = tmp_path / "mine.json"
    path.write_text(json.dumps({"relative_gain": 3.0}))
    cfg = config_from_args(build_parser().parse_args(["--profile", "trackpad", "--config", str(path)]))
    assert cfg.cursor_mode == "relative"  # from the profile
    assert cfg.relative_gain == 3.0  # from the file


def test_cli_flags_win_over_profile():
    args = build_parser().parse_args(["--profile", "trackpad", "--cursor-mode", "absolute"])
    assert config_from_args(args).cursor_mode == "absolute"


def test_show_config_prints_final_settings(capsys):
    assert main(["--profile", "laptop", "--show-config"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["max_fps"] == 20.0
    assert Config.from_dict(data) == apply_profile(Config(), "laptop")


def test_config_file_must_be_an_object(tmp_path):
    path = tmp_path / "list.json"
    path.write_text("[1, 2]")
    with pytest.raises(ConfigError, match="JSON object"):
        Config.load(path)


def test_classic_profile_turns_the_cursor_helpers_off():
    cfg = apply_profile(Config(), "classic")
    assert cfg.precision_gain == 1.0
    assert cfg.cursor_stabilizer == 0.0
    assert cfg.active_region_margin == 0.15


def test_precise_profile_is_calmer_than_the_default():
    assert apply_profile(Config(), "precise").precision_gain < Config().precision_gain
