# Tuning guide

Every webcam, room and hand is a little different. Start with a dry run so
nothing on your computer is clicked while you experiment:

```bash
python -m airtouch --dry-run --log-level debug
```

Change one thing at a time, and keep what helps in a config file
(`--save-config`, then edit it).

## The cursor

Since 0.3 the cursor has two helpers that are on by default:

- **Precision:** while your hand moves slowly, the cursor moves only
  `precision_gain` (0.45) of the way, so small targets are easy to hit. Quick
  moves get the full movement, so the corners stay in reach with a big
  `active_region_margin`. `--precision 0.3` is calmer, `--precision 1` turns it
  off.
- **Stabilizer:** hand tremor smaller than `cursor_stabilizer` never reaches
  the cursor.

`--profile classic` brings back the cursor of 0.2 (no precision, no stabilizer,
margin 0.15).

| Symptom | Try |
| --- | --- |
| Too sensitive, the cursor jumps around | `--precision 0.3` (or 0.25), or `--profile precise` |
| Feels sluggish when aiming | `--precision 0.6`, or `precision_slow_speed` 0.15 |
| Cursor ends up away from the fingertip | `precision_max_offset` 0.05 |
| Shaky when the hand is still | `cursor_stabilizer` 0.006, `smoothing_min_cutoff` 0.6, or `--profile precise` |
| Feels late on quick moves | `smoothing_beta` 12, or `smoothing_min_cutoff` 1.5 |
| Can't reach the screen edges | `active_region_margin` 0.25, or move the hand faster toward the edge |
| Hard to hit small things | lower `--precision` first; `active_region_margin` 0.15 costs more hand travel |
| Wrist leaves the frame when pointing at the taskbar | `active_region_shift_y` -0.12 |
| Small "drift" while holding still | `cursor_deadzone_px` 3 or 4 |

A rule of thumb for the One Euro filter: first set `smoothing_beta` to 0 and
lower `smoothing_min_cutoff` until the still hand stops shaking. Then raise
`smoothing_beta` until quick moves stop lagging.

## Clicks

The status bar in the preview shows the current pose and pinch state, and the
pinch line turns cyan (cursor frozen), yellow (pinching) and orange (dragging).

| Symptom | Try |
| --- | --- |
| Clicks when you didn't mean to | `pinch_threshold` 0.2, `pinch_min_frames` 3 |
| Pinches are missed | `pinch_threshold` 0.3 and `pinch_release_threshold` 0.4 |
| Click turns into a drag | `drag_hold_seconds` 0.6 |
| Drag drops by itself | `hand_lost_grace_seconds` 0.4, better light |
| Cursor jumps right before a click | `cursor_freeze_threshold` 0.5 |

## Poses

| Symptom | Try |
| --- | --- |
| Modes flicker | `pose_stable_frames` 4 or 5 |
| Fingers count as up when bent | `finger_extend_ratio` 1.2 |
| Fingers count as down when up | `finger_extend_ratio` 1.1 |
| Someone behind you takes over | `hand` `"right"` (or `"left"`) and `min_hand_size` 0.08 |

## Scroll and swipes

| Symptom | Try |
| --- | --- |
| Scrolls too fast | `scroll_speed` 30, or `scroll_mode` `"drag"` |
| Scrolls while holding still | `scroll_deadzone` 0.06 |
| Swipes trigger by accident | `swipe_distance` 0.25, `swipe_window_seconds` 0.3 |
| Swipes are missed | `swipe_distance` 0.14, `swipe_window_seconds` 0.45 |

## Performance

Hand tracking is the heavy part. If the fan spins up or the preview stutters:

- `max_fps` 20 (or `--profile laptop`) processes a third fewer frames than the
  default 30, and hand tracking cost grows with every frame processed. Cursor
  movement still feels smooth at 20.
- Keep `frame_width`/`frame_height` at 640x480. Higher resolutions cost CPU and
  don't make tracking more accurate.
- `--no-preview` saves the drawing and window work.
- `python scripts/benchmark.py` measures how fast AirTouch's own gesture logic
  runs on your machine, without a camera. It takes microseconds per frame, so
  if things are slow, the camera or MediaPipe is the bottleneck, not the
  gesture code.

## Light and camera

- Light your hand from the front. A bright window behind you makes the hand
  dark and tracking unstable.
- Plain backgrounds help. So do sleeves that don't match your skin tone.
- Keep the hand 40 to 80 cm from the camera, palm facing it.
