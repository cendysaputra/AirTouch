# Configuration

Settings come from four layers. Each one overrides the one before it:

1. The defaults in `airtouch/config.py`
2. A built-in profile: `--profile precise|fast|trackpad|accessible|laptop`
3. A JSON file: `--config my.json` (only the keys you write are changed)
4. Command-line flags such as `--margin 0.2`

```bash
python -m airtouch --show-config                  # print the final settings
python -m airtouch --save-config airtouch.json    # write them to a file
python -m airtouch --profile trackpad --config airtouch.json
```

A config file only needs the settings you change:

```json
{
  "camera_index": 1,
  "swipe_action": "app",
  "invert_scroll": true
}
```

Unknown keys and wrong types are reported with a clear error instead of being
ignored, so typos don't fail silently.

## Profiles

| Profile | For | Changes |
| --- | --- | --- |
| `default` | Everyone | Nothing |
| `precise` | Small buttons, design work | Steadier cursor, slower pose switching |
| `fast` | Big or multiple screens | Less hand travel, snappier cursor |
| `beginner` | First days with AirTouch | Calmest cursor, slower poses, longer menu holds, swipes off, guide on |
| `classic` | The feel of AirTouch 0.2 | No precision gain or stabilizer, margin 0.15 |
| `trackpad` | Precise long moves | Relative cursor, `relative_gain` 1.8 |
| `accessible` | Hard to pinch | Dwell click on; drag, swipes and three-finger off |
| `laptop` | Battery and busy rooms | 20 fps cap, ignores far-away hands |

## All settings

### Camera and tracking

| Setting | Default | Meaning |
| --- | --- | --- |
| `camera_index` | `0` | Which webcam (`--list-cameras` shows them) |
| `frame_width`, `frame_height` | `640`, `480` | Requested camera resolution. Higher costs CPU without helping much |
| `mirror` | `true` | Flip the image so moving right moves the cursor right |
| `show_preview` | `true` | Show the preview window |
| `preview_on_top` | `true` | Keep the preview above other windows, so the gesture menus stay visible (Windows and some Linux desktops) |
| `show_guide` | `true` | Show the gesture cheat sheet in the preview at start. `h` toggles it, `--no-guide` hides it |
| `language` | `"en"` | Language of the preview texts: `en` or `id` (Bahasa Indonesia). `--lang id` |
| `max_fps` | `30.0` | Process at most this many frames per second. `0` = no limit |
| `model_path` | `""` | Path to `hand_landmarker.task`. Empty = download and cache |
| `min_detection_confidence` | `0.6` | MediaPipe: how sure it must be to find a new hand |
| `min_presence_confidence` | `0.6` | MediaPipe: how sure it must be that the hand is still there |
| `min_tracking_confidence` | `0.6` | MediaPipe: how sure it must be to keep tracking |
| `hand` | `"any"` | `"any"` (biggest hand), `"left"` or `"right"` |
| `min_hand_size` | `0.0` | Ignore smaller hands (fraction of frame height). `0.08` suits a laptop |

### Cursor

| Setting | Default | Meaning |
| --- | --- | --- |
| `cursor_mode` | `"absolute"` | `"absolute"`: point at the screen. `"relative"`: trackpad |
| `relative_gain` | `1.5` | Relative mode speed. 1.0 = active region width moves one screen width |
| `active_region_margin` | `0.2` | Ignored part of each frame edge. Higher = less hand travel |
| `active_region_shift_y` | `-0.08` | Moves the region up so the wrist stays in frame when pointing low |
| `smoothing_min_cutoff` | `1.0` | One Euro filter. Lower = steadier but laggier |
| `smoothing_beta` | `8.0` | How quickly the filter loosens when the hand moves fast |
| `smoothing_d_cutoff` | `1.0` | Smoothing of the speed estimate. Rarely needs changing |
| `cursor_deadzone_px` | `2` | Movements up to this many pixels are ignored |
| `cursor_stabilizer` | `0.004` | Soft dead zone (fraction of the active region): hand tremor smaller than this never moves the cursor. `0` = off |
| `precision_gain` | `0.45` | Share of a *slow* hand movement the cursor follows, for careful aiming. Fast moves always get the full movement. `1.0` = off |
| `precision_slow_speed` | `0.25` | Hand speed (active regions per second) up to which `precision_gain` applies fully |
| `precision_fast_speed` | `1.0` | Hand speed from which the cursor follows the hand 1:1 |
| `precision_max_offset` | `0.1` | Absolute mode: how far the cursor may trail the hand after slow moves before it is pulled along |

### Poses

| Setting | Default | Meaning |
| --- | --- | --- |
| `finger_extend_ratio` | `1.15` | How straight a finger must be to count as "up" |
| `pose_stable_frames` | `3` | Frames a pose must be seen before the mode changes |

### Click and drag

| Setting | Default | Meaning |
| --- | --- | --- |
| `pinch_threshold` | `0.25` | Thumb-finger distance (hand sizes) that starts a pinch |
| `pinch_release_threshold` | `0.35` | Distance that ends a pinch. Must be above `pinch_threshold` |
| `cursor_freeze_threshold` | `0.42` | Cursor freezes when the fingers get this close |
| `pinch_min_index_reach` | `1.2` | Finger must be this far out, so a fist never clicks |
| `pinch_min_frames` | `2` | A pinch shorter than this is treated as noise |
| `click_enabled` | `true` | Allow left click |
| `drag_enabled` | `true` | Allow drag |
| `drag_hold_seconds` | `0.45` | Pinch longer than this to start a drag |
| `click_cooldown_seconds` | `0.2` | Minimum time between clicks |
| `right_click_enabled` | `true` | Allow thumb + middle right click |
| `hand_lost_grace_seconds` | `0.25` | Keep a drag alive through short tracking dropouts |
| `dwell_click_enabled` | `false` | Click by holding the pointing finger still |
| `dwell_seconds` | `1.2` | How long to hold still |
| `dwell_radius` | `0.015` | How still is still (fraction of the frame) |

### Scroll

| Setting | Default | Meaning |
| --- | --- | --- |
| `scroll_enabled` | `true` | Allow two-finger scrolling |
| `scroll_mode` | `"joystick"` | `"joystick"` or `"drag"` |
| `scroll_speed` | `60.0` | Joystick: notches per second per unit of offset |
| `scroll_drag_gain` | `40.0` | Drag: notches per full frame height of movement |
| `scroll_deadzone` | `0.04` | Joystick: offset that is ignored |
| `invert_scroll` | `false` | Flip the direction |
| `horizontal_scroll_enabled` | `true` | Sideways movement scrolls horizontally |

### Swipes

| Setting | Default | Meaning |
| --- | --- | --- |
| `swipe_enabled` | `true` | Allow palm swipes |
| `swipe_action` | `"tab"` | Left/right switches `"tab"`, `"app"` or `"desktop"` |
| `swipe_distance` | `0.18` | Travel needed (fraction of the frame) |
| `swipe_window_seconds` | `0.35` | ...within this time |
| `swipe_cooldown_seconds` | `0.9` | Pause after a swipe |
| `swipe_invert` | `false` | Swap left and right |
| `swipe_vertical_enabled` | `false` | Allow up/down swipes. Off by default: lowering an open hand looks like a swipe down |

### Three fingers

| Setting | Default | Meaning |
| --- | --- | --- |
| `three_finger_enabled` | `true` | Allow the three-finger gesture |
| `three_finger_action` | `"zoom"` | `"zoom"` or `"volume"` |
| `three_finger_deadzone` | `0.06` | Movement that is ignored |
| `three_finger_repeat_seconds` | `0.3` | Time between steps while held |

### Gesture menus

The rock pose (index + pinky) opens the window menu, the pinky alone (or a
"call me" hand) the navigation menu. Each direction can run any of: `"none"`,
`"close_tab"`, `"new_tab"`, `"reopen_tab"`, `"close_window"`, `"minimize"`,
`"maximize"`, `"back"`, `"forward"`, `"reload"`, `"open"` (double click),
`"show_desktop"`, `"task_view"`, `"file_manager"`, `"copy"`, `"paste"`,
`"undo"`, `"enter"` and `"escape"`. See [gestures](gestures.md#gesture-menus).

| Setting | Default | Meaning |
| --- | --- | --- |
| `menu_enabled` | `true` | Turn both menus on or off |
| `menu_select_distance` | `0.08` | How far (fraction of the frame) to move the hand to pick an entry |
| `menu_confirm_seconds` | `0.6` | How long to hold an entry before it runs |
| `menu_danger_seconds` | `1.2` | Longer hold for `close_tab` and `close_window` |
| `window_menu_left` | `"close_tab"` | Rock pose, hand to the left |
| `window_menu_right` | `"new_tab"` | Rock pose, hand to the right |
| `window_menu_up` | `"maximize"` | Rock pose, hand up (maximize or restore) |
| `window_menu_down` | `"minimize"` | Rock pose, hand down |
| `nav_menu_left` | `"back"` | Pinky, hand to the left |
| `nav_menu_right` | `"forward"` | Pinky, hand to the right |
| `nav_menu_up` | `"open"` | Pinky, hand up: double click what is under the cursor |
| `nav_menu_down` | `"reopen_tab"` | Pinky, hand down: undo a closed tab |

### Pause

| Setting | Default | Meaning |
| --- | --- | --- |
| `pause_gesture_enabled` | `true` | Allow the fist to pause / resume |
| `pause_hold_seconds` | `1.0` | How long to hold the fist |
| `start_paused` | `false` | Start paused |
