"""Keep the docs in step with the code, so the README never lies to a new user."""

import re
from dataclasses import fields
from pathlib import Path

from airtouch.app import build_parser
from airtouch.config import Config
from airtouch.profiles import profile_names

ROOT = Path(__file__).resolve().parent.parent


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def test_every_setting_is_documented():
    documented = set(re.findall(r"`([a-z0-9_]+)`", _read("docs/configuration.md")))
    missing = {f.name for f in fields(Config)} - documented
    assert missing == set(), f"document these in docs/configuration.md: {sorted(missing)}"


def test_every_documented_setting_exists():
    table_names = set(re.findall(r"^\|\s*`([a-z0-9_]+)`", _read("docs/configuration.md"), re.M))
    known = {f.name for f in fields(Config)} | set(profile_names())
    assert table_names - known == set()


def test_every_command_line_option_is_in_the_readme():
    readme = _read("README.md")
    options = {opt for action in build_parser()._actions for opt in action.option_strings}
    missing = {opt for opt in options if opt.startswith("--") and opt not in readme}
    assert missing == set(), f"mention these in README.md: {sorted(missing)}"


def test_every_profile_is_in_the_readme():
    readme = _read("README.md")
    assert [name for name in profile_names() if f"`{name}`" not in readme] == []
