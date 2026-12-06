# Architecture

```
webcam ─► Camera ─► HandTracker ─► select_hand ─► GestureEngine ─► actions ─► ActionRunner ─► Controller
          (OpenCV)   (MediaPipe)                   (pure Python)               (+ CursorMapper)  (pyautogui)
                                                         │
                                                         └─► GestureSnapshot ─► overlay (preview)
```

The main idea: **everything that decides what a gesture means is plain Python
with no camera, MediaPipe or pyautogui involved.** That is what makes it
testable with synthetic hands and keeps the hardware parts thin.

## Modules

| Module | Role |
| --- | --- |
| `app.py` | Command line, settings layering, the main loop, `ActionRunner` |
| `camera.py` | Opens the webcam, reconnects when it stops sending frames, lists cameras |
| `hand_tracker.py` | Downloads/caches the MediaPipe model, runs the hand landmarker, picks a hand |
| `landmarks.py` | Landmark indices and scale-free geometry (finger states, hand size, reach) |
| `gestures.py` | `GestureEngine`: poses, pinch/click/drag, scroll, three fingers, swipes, pause, dwell |
| `filters.py` | One Euro filter, absolute and relative cursor mappers |
| `controller.py` | `Controller` interface, pyautogui and dry-run versions, per-OS shortcuts |
| `overlay.py` | Draws the skeleton, active region, status bar and progress indicators |
| `config.py` | `Config` dataclass, validation, JSON load/save |
| `profiles.py` | Built-in presets |
| `timing.py` | FPS counter and frame-rate limiter |
| `stats.py` | Session summary printed on exit |
| `platform_checks.py` | Warnings for Wayland, missing display, macOS Accessibility |
| `log.py` | Logging setup |

## One frame

1. `FrameLimiter.wait()` sleeps if we are ahead of `max_fps`.
2. `Camera.read()` returns a BGR frame (or `None` while reconnecting).
3. The frame is mirrored and converted to RGB; `HandTracker.process_all()`
   returns every detected hand and `select_hand()` picks one.
4. `GestureEngine.update(hand, t, aspect)` returns a list of **actions**:
   `MoveCursor`, `Click`, `MouseDown`, `MouseUp`, `Scroll`, `HScroll`,
   `Adjust`, `Swipe`, `PauseChanged`. It also updates `engine.snapshot`, which
   the overlay draws.
5. `ActionRunner.run()` turns actions into controller calls. `MoveCursor`
   carries a point in camera coordinates; the `CursorMapper` turns it into a
   smoothed screen pixel.

## Inside the gesture engine

- **Scale-free:** every distance is divided by the hand size (wrist to middle
  knuckle), so thresholds don't change with the distance to the camera.
- **Stable poses:** a raw pose must repeat for `pose_stable_frames` frames.
- **Hysteresis:** a pinch starts below `pinch_threshold` and ends above
  `pinch_release_threshold`, so it doesn't flicker at the boundary.
- **Clicks on release:** a click is emitted when the fingers open, and only if
  the pinch lasted `pinch_min_frames` and wasn't a drag.
- **State resets:** `_reset_tracking()` forgets the hand entirely (lost hand),
  `_reset_interaction()` only cancels gestures in progress (pause), so a fist
  that is still held doesn't toggle the pause twice.
- **Time comes from the caller:** `update()` takes `t`, so tests control time
  exactly and nothing depends on the wall clock.

## Safety

- pyautogui's fail-safe stays on. When the real mouse hits a corner,
  `FailSafeTriggered` is raised, all buttons are released and the engine
  pauses. The cursor mappers never move the cursor into a corner themselves.
- Every exit path calls `Controller.release_all()`, so a drag can't leave the
  mouse button stuck.
- `--dry-run` swaps in `DryRunController`, which only logs.

## Tests

`tests/synthetic.py` builds 21-point hands for each pose, at any position and
scale. Tests feed them to the engine frame by frame with a fake clock. Camera,
pyautogui and the model download are tested with fakes. Only `test_overlay.py`
needs OpenCV and it is skipped when OpenCV isn't installed.
