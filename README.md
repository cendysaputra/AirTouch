# AirTouch

[![CI](https://github.com/cendysaputra/AirTouch/actions/workflows/ci.yml/badge.svg)](https://github.com/cendysaputra/AirTouch/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Control your PC or laptop with hand gestures, using only your webcam.

AirTouch tracks 21 points on your hand with MediaPipe, recognises a small set of
gestures, and turns them into real mouse and keyboard input: move the cursor,
click, drag, right click, scroll in both directions, zoom, switch tabs, apps
and desktops, and pause, all without touching anything.

> Status: v0.3.0. 453 tests cover the gesture logic and run every gesture,
> option and profile through the whole app loop with synthetic hands, and CI
> installs the real MediaPipe model on Windows, macOS and Linux. It still needs
> tuning on real webcams. See [plan.md](plan.md) for the roadmap.

Documentation: [gestures](docs/gestures.md) · [configuration](docs/configuration.md) ·
[tuning](docs/tuning.md) · [troubleshooting](docs/troubleshooting.md) ·
[architecture](docs/architecture.md) · [platforms](docs/platforms.md)

## Gestures

| Gesture | How | What it does |
| --- | --- | --- |
| ☝️ Point | Index finger up, other fingers folded | Moves the cursor |
| 🤏 Pinch | Tap thumb tip to index tip | Left click |
| 🤏 Pinch and hold | Hold thumb and index together, then move | Drag and drop |
| 🖖 Thumb + middle | Tap thumb tip to middle fingertip, index folded | Right click |
| ✌️ Two fingers | Index + middle up, move the hand up/down or sideways | Scroll vertically / horizontally |
| 🤟 Three fingers | Index + middle + ring up, raise or lower the hand | Zoom in / out (or volume) |
| 🖐️ Palm swipe | Open palm, swipe left or right | Previous / next tab |
| 🖐️ Palm swipe up / down | Open palm, swipe up or down (off by default, `swipe_vertical_enabled`) | Task View / show desktop (Mission Control on macOS) |
| 🤘 Rock + move | Index + pinky up, move the hand and hold | Window menu: ← close tab, → new tab, ↑ maximize, ↓ minimize |
| 🤙 Pinky + move | Only the pinky up, move the hand and hold | Navigation menu: ← back, → forward, ↑ open (double click), ↓ reopen closed tab |
| ✊ Fist hold | Make a fist for about 1 second | Pause / resume |
| ☝️ Hold still | Optional (`--profile accessible`) | Dwell click, no pinch needed |

All the details are in [docs/gestures.md](docs/gestures.md).

Tips:

- Keep your hand 40–80 cm from the camera, palm facing it.
- Only the middle part of the camera frame maps to the screen, so you can reach
  every screen edge without your hand leaving the frame.
- The cursor freezes for a moment as your fingers close in for a pinch, so the
  click lands where you aimed.

## Requirements

- Python 3.10 or newer, in a version that has MediaPipe wheels
  (check [mediapipe on PyPI](https://pypi.org/project/mediapipe/) if `pip install` fails).
  Intel Macs need Python 3.10–3.12: newer MediaPipe releases only ship Apple Silicon wheels,
  so pip falls back to MediaPipe 0.10.21 there.
- A webcam.
- Windows 10/11, macOS 12+, or Linux with an **X11** session (Wayland blocks synthetic input).
- Internet on the first run, to download the hand model (about 8 MB, cached afterwards).

## Install

```bash
git clone https://github.com/cendysaputra/AirTouch.git
cd AirTouch
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
pip install -r requirements.txt
```

If `import cv2` fails after the install, an older `opencv-python` is probably sitting next to
MediaPipe's own `opencv-contrib-python`. Clean both out and reinstall:

```bash
pip uninstall -y opencv-python opencv-contrib-python
pip install -r requirements.txt
```

### Extra steps per OS

- **macOS:** allow your terminal (Terminal, iTerm, VS Code) under
  *System Settings → Privacy & Security* for both **Camera** and **Accessibility**,
  then restart the terminal.
- **Linux:** log in with an X11 session. On Debian/Ubuntu you may also need
  `sudo apt install python3-tk python3-dev libegl1 libgles2 libgl1`
  (the last three are the OpenGL/EGL libraries MediaPipe loads).
- **Windows:** nothing extra. If the camera opens slowly, try `--camera 1` or
  close other apps that use the webcam.

## Run

```bash
python -m airtouch            # Windows
python3 -m airtouch           # macOS / Linux
```

First time on a new machine? Check the setup first. This downloads the hand
model, opens the camera once and tells you if anything is missing, without
touching the mouse:

```bash
python -m airtouch --check
```

Then start with a dry run. The camera and gestures
work as normal, but actions are only printed in the terminal:

```bash
python -m airtouch --dry-run
```

### New to AirTouch? Start here

Practise the gestures first. Practice mode shows one gesture at a time,
waits until it sees you do it, and never moves the mouse (`n` skips a step):

```bash
python -m airtouch --practice --lang id
```

Then use it for real with the calmest settings:

```bash
python -m airtouch --profile beginner --lang id
```

On Windows, activate the virtual environment first (`.venv\Scripts\activate`).
If the cursor still feels too quick, try `--precision 0.3`; if you have to
reach too far for the corners, try `--margin 0.25`.

A preview window opens with your hand skeleton, the active region and the
current mode. Useful options:

```bash
python -m airtouch --dry-run          # print actions instead of moving the mouse (safe first test)
python -m airtouch --practice         # step-by-step gesture practice, never moves the mouse
python -m airtouch --lang id          # preview texts in Bahasa Indonesia
python -m airtouch --profile beginner # calmest settings for your first days
python -m airtouch --camera 1         # use another webcam
python -m airtouch --no-preview       # run without the preview window
python -m airtouch --swipe app        # palm swipe switches apps instead of tabs
python -m airtouch --precision 0.3    # calmer cursor for slow, careful moves (1 = off)
python -m airtouch --margin 0.25      # bigger margin = less hand movement for the same cursor travel
python -m airtouch --smoothing 0.6    # lower = smoother cursor, higher = snappier
python -m airtouch --profile trackpad  # cursor moves like a trackpad (see profiles below)
python -m airtouch --hand right       # only follow your right hand
python -m airtouch --max-fps 20       # lighter on CPU and battery
python -m airtouch --check            # check packages, model, camera and mouse access
python -m airtouch --list-cameras     # show which webcams work
python -m airtouch --config my.json   # load settings from a JSON file
python -m airtouch --show-config      # print the final settings
python -m airtouch --save-config my.json  # write all current settings to a JSON file and exit
python -m airtouch --help
```

More options:

```bash
python -m airtouch --width 1280 --height 720  # ask the webcam for another resolution
python -m airtouch --no-mirror        # don't flip the image (for a camera facing away from you)
python -m airtouch --cursor-mode relative  # trackpad-style cursor without a profile
python -m airtouch --scroll-mode drag # scroll by dragging two fingers instead of joystick-style
python -m airtouch --invert-scroll    # flip the scroll direction
python -m airtouch --no-swipe         # turn palm swipes off
python -m airtouch --start-paused     # start paused; make a fist or press p to begin
python -m airtouch --no-guide         # hide the gesture cheat sheet at start (h shows it)
python -m airtouch --dry-run --verbose  # dry run that also prints every cursor move
python -m airtouch --log-level debug --log-file airtouch.log  # detailed log for bug reports
python -m airtouch --version
```

### Keys (preview window focused)

| Key | Action |
| --- | --- |
| `p` or `Space` | Pause / resume |
| `h` | Show / hide the gesture guide |
| `n` | Skip the current step in `--practice` |
| `q` or `Esc` | Quit |

Emergency stop: slam the real mouse into any screen corner. pyautogui's
fail-safe triggers and AirTouch pauses itself. In `--no-preview` mode, press
`Ctrl+C` in the terminal to quit.

## Configuration

Start from a profile if one fits:

| Profile | For |
| --- | --- |
| `default` | The standard settings (same as no profile) |
| `beginner` | First days: calmest cursor, longer holds, guide on, swipes off |
| `precise` | Small buttons: steadier, calmer cursor |
| `fast` | Big screens: less hand travel, livelier cursor |
| `classic` | The cursor of AirTouch 0.2 (no precision or stabilizer) |
| `trackpad` | Relative cursor, lift the hand to re-centre |
| `accessible` | Dwell click instead of pinching, fewer gestures |
| `laptop` | 20 fps cap, ignores people in the background |

Every setting lives in `airtouch/config.py` and is listed in
[docs/configuration.md](docs/configuration.md). Save the defaults to a file,
edit what you need, and load it back. A config file only needs the settings you
change:

```bash
python -m airtouch --save-config airtouch.json
python -m airtouch --config airtouch.json
```

The settings you're most likely to tune:

| Setting | Default | Meaning |
| --- | --- | --- |
| `camera_index` | `0` | Which webcam to use |
| `active_region_margin` | `0.2` | Part of each frame edge that is ignored. Higher = less hand travel |
| `precision_gain` | `0.45` | Slow hand moves move the cursor only this much, for careful aiming. `1.0` = off |
| `cursor_stabilizer` | `0.004` | Hand tremor smaller than this never moves the cursor |
| `active_region_shift_y` | `-0.08` | Moves the active region up so your wrist stays in frame when pointing low |
| `smoothing_min_cutoff` | `1.0` | One Euro filter cutoff. Lower = steadier but laggier cursor |
| `smoothing_beta` | `8.0` | How fast the filter loosens up when you move quickly |
| `cursor_deadzone_px` | `2` | Cursor movements smaller than this are ignored |
| `pinch_threshold` | `0.25` | How close thumb and finger must be to count as a pinch |
| `pinch_release_threshold` | `0.35` | How far apart they must be to end a pinch |
| `drag_hold_seconds` | `0.45` | Pinch longer than this to start dragging |
| `scroll_mode` | `"joystick"` | `"joystick"`: offset from start sets scroll speed. `"drag"`: page follows the hand |
| `scroll_speed` | `60.0` | Scroll speed in joystick mode |
| `invert_scroll` | `false` | Flip the scroll direction |
| `swipe_action` | `"tab"` | `"tab"`, `"app"` or `"desktop"` |
| `swipe_distance` | `0.18` | How far (fraction of frame width) a swipe must travel |
| `pause_hold_seconds` | `1.0` | How long to hold a fist to pause / resume |
| `cursor_mode` | `"absolute"` | `"relative"` makes the hand work like a trackpad |
| `hand` | `"any"` | `"left"` or `"right"` to follow only one hand |
| `max_fps` | `30.0` | Frame cap to save CPU. `0` = no limit |

[docs/tuning.md](docs/tuning.md) explains which knob fixes which symptom.

## How it works

```
webcam ─► HandTracker ─► GestureEngine ─► actions ─► Controller ─► mouse & keyboard
          (MediaPipe)    (pure Python)               (pyautogui)
```

- **Scale-free gestures:** distances are measured relative to the size of your
  hand, so thresholds work at any distance from the camera.
- **Steady cursor:** a [One Euro filter](https://gery.casiez.net/1euro/) smooths
  slow movements strongly and fast movements lightly.
- **Few false clicks:** poses must be stable for a few frames, pinches use
  hysteresis, clicks fire on release, and every gesture has a cooldown.

Project layout:

```
airtouch/
  app.py              command line + main loop
  camera.py           webcam with auto-reconnect, camera listing
  config.py           settings, JSON load/save, validation
  controller.py       pyautogui and dry-run controllers, per-OS hotkeys
  filters.py          One Euro filter, absolute and relative cursor mapping
  gestures.py         gesture engine (pose, pinch, drag, scroll, zoom, swipe, pause, dwell)
  hand_tracker.py     MediaPipe wrapper, model download, hand selection
  landmarks.py        landmark indices and geometry helpers
  overlay.py          preview drawing
  platform_checks.py  Wayland / macOS permission warnings
  profiles.py         built-in presets
  stats.py            session summary
  timing.py           FPS counter and frame limiter
docs/                 user and developer documentation
scripts/benchmark.py  speed of the gesture logic, no camera needed
tests/                unit tests with synthetic hands (no webcam needed)
```

More in [docs/architecture.md](docs/architecture.md).

## Development

The tests use synthetic hands, so they need neither a webcam nor MediaPipe:

```bash
pip install pytest
python -m pytest
```

For linting, type checks and the pre-commit hooks:

```bash
pip install -r requirements-dev.txt
make check        # ruff + mypy + pytest
python scripts/benchmark.py
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `Cannot open camera 0` | Try `--camera 1`, close other apps using the webcam, check OS camera permission |
| Cursor too sensitive | `--precision 0.3`, or `--profile precise` |
| Cursor jittery | Lower `--smoothing`, improve lighting, keep the hand inside the box |
| Cursor laggy | Raise `--smoothing` or `smoothing_beta` |
| Too many accidental clicks | Lower `pinch_threshold` (e.g. `0.2`) |
| Clicks not registering | Raise `pinch_threshold` (e.g. `0.3`) and `pinch_release_threshold` |
| Nothing happens on macOS | Grant Accessibility permission to your terminal and restart it |
| Nothing happens on Linux | Switch to an X11 session |
| Model download fails | Download `hand_landmarker.task` manually (URL in `airtouch/hand_tracker.py`) and pass `--model path/to/hand_landmarker.task` |
| Someone else's hand takes over | `--hand right` (or `left`), or `--profile laptop` |

More fixes in [docs/troubleshooting.md](docs/troubleshooting.md).

## License

[MIT](LICENSE) © 2026 Cendy Saputra
