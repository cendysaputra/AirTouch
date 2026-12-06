# Changelog

All notable changes to AirTouch are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- `pyproject.toml` with an `airtouch` console command (`pip install -e .`).
- CI on Windows, macOS and Linux: ruff, mypy and the test suite.
- Development tooling: `requirements-dev.txt`, `Makefile`, pre-commit hooks, `.editorconfig`.
- Contributing guide.

### Changed
- Code modernised for Python 3.10+ type hints and formatted with ruff.

## [0.1.0] - 2026-12-06

### Added
- Hand tracking with the MediaPipe Tasks hand landmarker; model downloaded and cached on first run.
- Gestures: point to move, pinch to click, pinch and hold to drag, thumb + middle for right click,
  two fingers to scroll, palm swipe to switch tabs/apps/desktops, fist hold to pause.
- One Euro filter cursor smoothing, active region mapping and dead zone.
- Preview window with hand skeleton, active region and status bar.
- JSON configuration, command line flags and a dry-run mode.
- Unit tests with synthetic hands.

[Unreleased]: https://github.com/cendysaputra/AirTouch/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/cendysaputra/AirTouch/commits/main
