# AirTouch — Project Plan

AirTouch lets you control a PC or laptop with hand gestures, using nothing but the
built-in webcam. A hand-landmark model reads 21 points on your hand every frame,
a gesture engine turns those points into intentions (move, click, drag, scroll,
switch), and a controller turns intentions into real mouse and keyboard events.

## Goals

- Works with an ordinary laptop webcam, no extra hardware.
- Runs on Windows, macOS and Linux (X11).
- Cursor that feels steady: no jitter when the hand is still, no lag when it moves.
- Few false clicks: every gesture is debounced, has hysteresis and a cooldown.
- Easy to pause or quit at any moment (keyboard and gesture).
- Every sensitivity value is configurable from a JSON file or the command line.
- Gesture logic is pure Python and covered by unit tests that run without a camera.

## Non-goals (for v1)

- Two-hand gestures, custom gesture training, or sign-language recognition.
  (Two hands are tracked only to pick which one to follow.)
- Wayland support on Linux (pyautogui needs X11).
- A packaged installer (.exe / .app). Running from source is enough for now.

## Tech stack

| Part | Choice | Why |
| --- | --- | --- |
| Language | Python 3.10+ | Best ecosystem for vision + desktop automation |
| Hand tracking | MediaPipe Tasks `HandLandmarker` | 21 landmarks, fast on CPU, actively maintained API |
| Camera + preview | OpenCV | Capture, mirroring, drawing the overlay |
| Mouse / keyboard | pyautogui | One API for Windows, macOS and Linux |
| Tests | pytest | Synthetic landmarks, no webcam needed |

## Gestures

| Gesture | Hand pose | Action |
| --- | --- | --- |
| Point | Index finger up, other fingers folded | Move the cursor (follows the index fingertip) |
| Pinch (thumb + index) | Tap thumb tip to index tip | Left click |
| Pinch and hold | Keep thumb + index together | Drag (mouse down, move, release to drop) |
| Pinch (thumb + middle) | Tap thumb tip to middle tip | Right click |
| Two fingers | Index + middle up | Scroll: move the hand up/down or sideways from where the pose started |
| Three fingers | Index + middle + ring up | Zoom (or volume): raise or lower the hand |
| Open palm swipe | All four fingers up, swipe left/right | Previous / next tab (or app, or desktop) |
| Open palm swipe up/down | All four fingers up, swipe up/down | Task View / show desktop (Mission Control on macOS) |
| Fist hold | Make a fist for 1 second | Pause / resume AirTouch |
| Hold still (optional) | Pointing finger held still | Dwell click, for people who can't pinch |

## Architecture

```
webcam ──► HandTracker ──► GestureEngine ──► actions ──► App loop ──► Controller ──► OS
 (OpenCV)   (MediaPipe)     (pure logic)                  │            (pyautogui)
                                                          ├─► CursorMapper (region map + One Euro filter)
                                                          └─► Overlay (preview window / HUD)
```

| Module | Responsibility |
| --- | --- |
| `airtouch/config.py` | Settings dataclass, JSON load/save, validation |
| `airtouch/landmarks.py` | Landmark indices, hand skeleton, geometry helpers, finger states |
| `airtouch/filters.py` | One Euro filter and `CursorMapper` (active region, smoothing, dead zone) |
| `airtouch/gestures.py` | `GestureEngine`: pose detection, pinch/drag/scroll/swipe/pause state machines |
| `airtouch/hand_tracker.py` | MediaPipe wrapper, model download and caching |
| `airtouch/controller.py` | pyautogui controller, dry-run controller, per-OS hotkeys and scroll units |
| `airtouch/overlay.py` | Draws the skeleton, active region and status HUD on the preview |
| `airtouch/app.py` | Command line interface and the main capture loop |
| `airtouch/camera.py` | Webcam with auto-reconnect, camera listing |
| `airtouch/profiles.py` | Built-in presets (precise, fast, trackpad, accessible, laptop) |
| `airtouch/timing.py` | FPS counter and frame limiter |
| `airtouch/stats.py` | Session summary on exit |
| `airtouch/platform_checks.py` | Wayland and macOS permission warnings |
| `tests/` | Unit tests with synthetic hands |
| `docs/` | Gestures, configuration, tuning, troubleshooting, architecture |

## How false clicks and jitter are handled

1. **Scale-free measurements.** Every distance is divided by the hand size
   (wrist to middle-finger knuckle), so the same thresholds work near or far
   from the camera.
2. **Pose stability.** A pose must hold for a few frames before the mode changes.
3. **Hysteresis.** A pinch starts below one threshold and only ends above a
   larger one, so it doesn't flicker at the boundary.
4. **Click on release.** A short pinch clicks when the fingers separate; a long
   pinch becomes a drag. Making a fist never clicks.
5. **Cursor freeze.** The cursor stops moving as the fingers close in for a
   pinch, so clicks land where you aimed.
6. **One Euro filter.** Strong smoothing when the hand is slow, little lag when
   it is fast, plus a small pixel dead zone.
7. **Cooldowns.** Clicks, swipes and the pause gesture each have a cooldown.
8. **Active region.** Only the middle of the camera frame maps to the screen,
   so you can reach every edge without your hand leaving the frame.

## Milestones

- [x] M1 — Plan, README, MIT license
- [x] M2 — Config, geometry helpers, filters
- [x] M3 — Gesture engine with unit tests
- [x] M4 — Hand tracker, controller, overlay, main loop
- [x] M5 — CLI flags, dry-run mode, docs for setup and tuning
- [x] M5b — v0.2.0: horizontal scroll, three-finger zoom/volume, vertical swipes,
  dwell click, relative cursor, hand selection, profiles, FPS cap, CI and docs
- [x] M5c — v0.2.1: robustness pass (camera dropouts, native horizontal scroll, model
  download checks, dependency pins, friendly startup errors, `--check`, end-to-end tests,
  fresh-install CI on three OSes)
- [x] M5d — v0.3.0: calmer cursor (precision gain, stabilizer), gesture menus for
  tabs and windows, on-screen gesture guide, practice mode, Indonesian texts,
  `beginner` profile
- [ ] M6 — Try it on real hardware on Windows, macOS and Linux and tune defaults
- [ ] M7 — Optional: calibration wizard, tray icon
- [ ] M8 — Optional: packaged builds (PyInstaller)
- [ ] M9 — Optional: record and replay landmark sessions to tune gestures offline

## Testing strategy

- Unit tests build synthetic 21-point hands (finger up/down, pinch, palm, fist)
  and feed them to the engine with fake timestamps.
- The filter tests check that jitter is reduced and steady motion is tracked.
- End-to-end tests replace only the webcam and MediaPipe with fakes that play a
  scripted hand, then run the real app loop, gesture engine and action runner
  against a dry-run controller. Every gesture, command-line option and profile
  is covered this way.
- CI does a fresh `pip install -r requirements.txt` on Windows, macOS and Linux
  and runs the real hand model on blank frames (`scripts/smoke_install.py`).
- `--check` tests a real machine: packages, model, webcam and mouse access.
- `--dry-run` runs the full camera loop and prints actions instead of moving the
  mouse, which is the safest way to test gestures on a new machine.
- Real-camera testing (M6) has to happen on a machine with a webcam.

## Risks

- Lighting and background affect tracking quality: the README has tips.
- macOS needs Camera and Accessibility permission for the terminal app.
- Linux Wayland sessions block synthetic input; use an X11 session.
- MediaPipe wheels lag behind the newest Python releases; use a supported Python.
