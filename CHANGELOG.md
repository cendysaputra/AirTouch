# Changelog

All notable changes to AirTouch are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.0] - 2026-12-06

### Added
- Gestures: horizontal scrolling (move the two-finger pose sideways), three fingers to zoom
  or change the volume, palm swipe up/down for Task View / Mission Control and show desktop,
  and an optional dwell click (hold the pointing finger still) for people who can't pinch.
- Relative "trackpad" cursor mode (`cursor_mode`, `relative_gain`, `--cursor-mode`).
- Choose which hand to follow (`hand`, `--hand left|right`); the biggest hand wins otherwise.
- `min_hand_size` to ignore hands in the background.
- Switches to turn click, drag and scroll off individually.
- Built-in profiles: `precise`, `fast`, `trackpad`, `accessible`, `laptop` (`--profile`).
- `--show-config` prints the final settings; config files only need the keys they change.
- Frame-rate cap (`max_fps`, `--max-fps`) to save CPU and battery.
- Session summary on exit (duration, fps, clicks, scrolls, swipes).
- Camera auto-reconnect and `--list-cameras`.
- Logging with `--log-level` and `--log-file`.
- Startup warnings for Wayland, missing display and missing macOS Accessibility permission.
- Preview: dwell progress ring and a label for the three-finger pose.
- Documentation in `docs/`: gestures, configuration, tuning, troubleshooting, architecture.
- `scripts/benchmark.py` to time the gesture logic without a camera.
- `pyproject.toml` with an `airtouch` console command (`pip install -e .`).
- CI on Windows, macOS and Linux: ruff, mypy and the test suite.
- Development tooling: `requirements-dev.txt`, `Makefile`, pre-commit hooks, `.editorconfig`,
  issue and pull request templates, Dependabot.
- Many more tests (209 in total): landmarks, controller, camera, model download, overlay,
  profiles, timing and statistics.

### Changed
- Code modernised for Python 3.10+ type hints, formatted with ruff and type checked with mypy.
- Model download progress goes through the logger.

## [0.1.0] - 2026-12-06

### Added
- Hand tracking with the MediaPipe Tasks hand landmarker; model downloaded and cached on first run.
- Gestures: point to move, pinch to click, pinch and hold to drag, thumb + middle for right click,
  two fingers to scroll, palm swipe to switch tabs/apps/desktops, fist hold to pause.
- One Euro filter cursor smoothing, active region mapping and dead zone.
- Preview window with hand skeleton, active region and status bar.
- JSON configuration, command line flags and a dry-run mode.
- Unit tests with synthetic hands.

[Unreleased]: https://github.com/cendysaputra/AirTouch/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/cendysaputra/AirTouch/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/cendysaputra/AirTouch/commits/main
