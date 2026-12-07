# Changelog

All notable changes to AirTouch are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.3.0] - 2026-12-07

Easier for people who are new to AirTouch, after the first test on Windows.

### Added
- Gesture menus. Rock pose (index + pinky) opens a window menu: close tab, new
  tab, maximize, minimize. Pinky pose opens a navigation menu: back, forward,
  open (double click), reopen closed tab. Move the hand towards an entry and
  hold it to run it. Close needs a longer hold and runs once per hold.
  Every entry can be changed in the config.
- Native minimize and maximize on Windows, and a preview window that stays on top.
- A gesture cheat sheet in the preview (`h` toggles it, `--no-guide` hides it).
- `--practice`: a step-by-step gesture tour that never moves the mouse.
- `--lang id`: preview texts in Bahasa Indonesia.
- `--precision` and the settings `precision_gain`, `cursor_stabilizer` and friends.
- Profiles `beginner` and `classic`.

### Changed
- The cursor is much calmer. Slow hand moves are scaled down for precise aiming,
  fast moves still reach every screen edge, and a still hand no longer jitters.
- `active_region_margin` defaults to 0.2 (was 0.15), so less hand travel is needed.

### Changed

- CI uses `actions/checkout@v7` and `actions/setup-python@v7`.
- Development tools now need pytest 9.2, ruff 0.17.6 and mypy 2.4.1 or newer,
  and building the package needs setuptools 84.2.1 or newer.
- The package metadata declares its license as the SPDX expression `MIT` with
  `LICENSE` as the license file, replacing the deprecated license table and
  classifier that newer setuptools warns about.

## [0.2.1] - 2026-12-06

A robustness release ahead of the first tests on real hardware.

### Fixed
- Horizontal scrolling scrolled vertically on Windows and always went the same way on macOS
  (pyautogui bugs); AirTouch now sends native scroll events on both.
- A drag stayed pressed when the camera stopped sending frames.
- The camera reconnect could crash instead of retrying; a camera that never comes back now
  ends with a clear message.
- Resources (camera, tracker, window) leaked when startup failed half way.
- In relative cursor mode the cursor jumped after scrolling or pinching.
- Lowering an open hand triggered a vertical swipe and hid every window. Vertical swipes are
  now opt-in (`swipe_vertical_enabled`).
- `requirements.txt` asked for `opencv-python` next to MediaPipe's own `opencv-contrib-python`,
  which can break `import cv2`.
- A damaged or half-downloaded hand model was cached forever; it is now detected and
  downloaded again, and a Wi-Fi login page is never saved as the model.
- The hand model failed to load from folders with non-ASCII names on Windows.
- The preview window froze and ignored q, Esc and its close button while the camera was away.
- Dry-run output didn't reach `--log-file`.
- A missing system library for MediaPipe (`libEGL.so.1` on a stock Ubuntu install, the
  Visual C++ runtime on Windows) crashed with a traceback; it now says what to install.

### Added
- `airtouch --check` tests packages, the hand model, the camera and mouse access.
- Friendly one-line errors for missing packages, broken native libraries, unwritable log or
  settings files, a bad `--model` file, certificate problems and Ctrl+C during startup.
- Suggestions for misspelled settings in config files.
- Warnings for the volume gesture on Linux and for `--verbose` without `--dry-run`.
- `docs/platforms.md`: multi-monitor, display scaling, permissions, X11 and volume notes.
- End-to-end tests that run every gesture, command-line option and profile through the
  whole app loop, and a CI job that does a fresh install with the real MediaPipe model on
  Windows, macOS and Linux.

### Changed
- Dependency ranges now have upper bounds (`mediapipe<2`, `opencv-contrib-python<6`,
  `pyautogui<0.10`, `numpy<3`).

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

[Unreleased]: https://github.com/cendysaputra/AirTouch/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/cendysaputra/AirTouch/compare/v0.2.1...v0.3.0
[0.2.1]: https://github.com/cendysaputra/AirTouch/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/cendysaputra/AirTouch/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/cendysaputra/AirTouch/commits/main
