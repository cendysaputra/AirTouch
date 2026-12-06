"""Guards for the dependency lists, which are easy to let drift apart."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _requirements() -> list[str]:
    lines = (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.lstrip().startswith("#")]


def _pyproject_dependencies() -> list[str]:
    tomllib = pytest.importorskip("tomllib")
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return list(data["project"]["dependencies"])


def _name(requirement: str) -> str:
    for i, ch in enumerate(requirement):
        if ch in "<>=!~[; ":
            return requirement[:i].lower()
    return requirement.lower()


def test_requirements_and_pyproject_agree():
    assert sorted(_requirements()) == sorted(_pyproject_dependencies())


def test_plain_opencv_is_not_installed_next_to_mediapipes_opencv():
    # mediapipe pulls in opencv-contrib-python; opencv-python on top of it
    # gives two packages fighting over the same cv2 folder.
    names = {_name(r) for r in _requirements()}
    assert "opencv-python" not in names
    assert "opencv-contrib-python" in names


def test_every_dependency_has_an_upper_bound():
    for requirement in _requirements():
        assert "<" in requirement, f"{requirement} has no upper bound"
