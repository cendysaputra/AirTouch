# AirTouch

Control your PC or laptop with hand gestures, using only your webcam.

AirTouch tracks 21 points on your hand with MediaPipe, recognises a small set of
gestures, and turns them into real mouse and keyboard input: move the cursor,
click, drag, right click, scroll, switch tabs, and pause, all without touching
anything.

> Status: first version (v0.1.0). The gesture logic is covered by 86 unit tests
> and the full pipeline has been run on recorded images, but it still needs
> tuning on real webcams. See [plan.md](plan.md) for the roadmap.

## Gestures

| Gesture | How | What it does |
| --- | --- | --- |
| ☝️ Point | Index finger up, other fingers folded | Moves the cursor |
| 🤏 Pinch | Tap thumb tip to index tip | Left click |
| 🤏 Pinch and hold | Hold thumb and index together, then move | Drag and drop |
| 🖖 Thumb + middle | Tap thumb tip to middle fingertip, index folded | Right click |
| ✌️ Two fingers | Index + middle up, move the hand up or down | Scroll |
| 🖐️ Palm swipe | Open palm, swipe left or right | Previous / next tab |
| ✊ Fist hold | Make a fist for about 1 second | Pause / resume |

Tips:

- Keep your hand 40–80 cm from the camera, palm facing it.
- Only the middle part of the camera frame maps to the screen, so you can reach
  every screen edge without your hand leaving the frame.
- The cursor freezes for a moment as your fingers close in for a pinch, so the
  click lands where you aimed.

## Requirements

- Python 3.10 or newer, in a version that has MediaPipe wheels
  (check [mediapipe on PyPI](https://pypi.org/project/mediapipe/) if `pip install` fails).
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

### Extra steps per OS

- **macOS:** allow your terminal (Terminal, iTerm, VS Code) under
  *System Settings → Privacy & Security* for both **Camera** and **Accessibility**,
  then restart the terminal.
- **Linux:** log in with an X11 session. On Debian/Ubuntu you may also need
  `sudo apt install python3-tk python3-dev`.
- **Windows:** nothing extra. If the camera opens slowly, try `--camera 1` or
  close other apps that use the webcam.

## Run

```bash
python -m airtouch            # Windows
python3 -m airtouch           # macOS / Linux
```

First time on a new machine? Start with a dry run. The camera and gestures
work as normal, but actions are only printed in the terminal:

```bash
python -m airtouch --dry-run
```

A preview window opens with your hand skeleton, the active region and the
current mode. Useful options:

```bash
python -m airtouch --dry-run          # print actions instead of moving the mouse (safe first test)
python -m airtouch --camera 1         # use another webcam
python -m airtouch --no-preview       # run without the preview window
python -m airtouch --swipe app        # palm swipe switches apps instead of tabs
python -m airtouch --margin 0.2       # bigger margin = less hand movement for the same cursor travel
python -m airtouch --smoothing 0.6    # lower = smoother cursor, higher = snappier
python -m airtouch --config my.json   # load settings from a JSON file
python -m airtouch --save-config my.json  # write all current settings to a JSON file and exit
python -m airtouch --help
```

### Keys (preview window focused)

| Key | Action |
| --- | --- |
| `p` or `Space` | Pause / resume |
| `q` or `Esc` | Quit |

Emergency stop: slam the real mouse into any screen corner. pyautogui's
fail-safe triggers and AirTouch pauses itself. In `--no-preview` mode, press
`Ctrl+C` in the terminal to quit.

## Configuration

Every setting lives in `airtouch/config.py`. Save the defaults to a file, edit
what you need, and load it back:

```bash
python -m airtouch --save-config airtouch.json
python -m airtouch --config airtouch.json
```

The settings you're most likely to tune:

| Setting | Default | Meaning |
| --- | --- | --- |
| `camera_index` | `0` | Which webcam to use |
| `active_region_margin` | `0.15` | Part of each frame edge that is ignored. Higher = more sensitive cursor |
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
  app.py           command line + main loop
  config.py        settings, JSON load/save, validation
  controller.py    pyautogui and dry-run controllers, per-OS hotkeys
  filters.py       One Euro filter and cursor mapping
  gestures.py      gesture engine (pose, pinch, drag, scroll, swipe, pause)
  hand_tracker.py  MediaPipe wrapper and model download
  landmarks.py     landmark indices and geometry helpers
  overlay.py       preview drawing
tests/             unit tests with synthetic hands (no webcam needed)
```

## Development

The tests use synthetic hands, so they need neither a webcam nor MediaPipe:

```bash
pip install pytest
python -m pytest
```

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `Cannot open camera 0` | Try `--camera 1`, close other apps using the webcam, check OS camera permission |
| Cursor jittery | Lower `--smoothing`, improve lighting, keep the hand inside the box |
| Cursor laggy | Raise `--smoothing` or `smoothing_beta` |
| Too many accidental clicks | Lower `pinch_threshold` (e.g. `0.2`) |
| Clicks not registering | Raise `pinch_threshold` (e.g. `0.3`) and `pinch_release_threshold` |
| Nothing happens on macOS | Grant Accessibility permission to your terminal and restart it |
| Nothing happens on Linux | Switch to an X11 session |
| Model download fails | Download `hand_landmarker.task` manually (URL in `airtouch/hand_tracker.py`) and pass `--model path/to/hand_landmarker.task` |

## License

[MIT](LICENSE) © 2026 Cendy Saputra
