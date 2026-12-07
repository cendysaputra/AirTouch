# Gestures

AirTouch watches one hand and recognises a few poses. A pose must be seen for
`pose_stable_frames` frames in a row (3 by default) before the mode changes,
so a hand passing through a pose on its way to another doesn't trigger it.

All distances are measured in *hand sizes* (wrist to the middle-finger knuckle),
so the gestures work the same close to the camera and further away.

## Overview

| Pose | How | Action |
| --- | --- | --- |
| Point | Index up, others folded | Move the cursor |
| Pinch (tap) | Thumb tip touches index tip, then opens | Left click |
| Pinch (hold) | Keep thumb and index together for 0.45 s, then move | Drag and drop |
| Thumb + middle | Thumb tip touches middle tip, index folded | Right click |
| Two fingers | Index + middle up | Scroll (up/down and sideways) |
| Three fingers | Index + middle + ring up | Zoom or volume |
| Open palm | All fingers up, move quickly | Swipe left/right/up/down |
| Rock 🤘 | Index + pinky up, move the hand, hold | Window menu: close tab, new tab, maximize, minimize |
| Pinky 🤙 | Only the pinky up (thumb may stick out), move, hold | Navigation menu: back, forward, open, reopen tab |
| Fist | All fingers folded, held for 1 s | Pause / resume |
| Point, held still | Optional, off by default | Dwell click |

## Moving the cursor

Only the middle part of the camera image (the *active region*, drawn as a box in
the preview) maps to the screen. With the default `cursor_mode: "absolute"` the
box corners are the screen corners: point where you want the cursor to be.

With `cursor_mode: "relative"` (or `--profile trackpad`) the hand works like a
trackpad. Moving it moves the cursor by the same amount times `relative_gain`.
Take the hand out of view and bring it back somewhere else to "lift your
finger" and re-centre.

## Click, right click and drag

- A click fires when the fingers **open again**, not when they touch. This
  avoids double clicks while the fingers settle.
- As thumb and index close in, the cursor freezes (`cursor_freeze_threshold`),
  so the click lands where you aimed and not a few pixels off.
- Holding the pinch for `drag_hold_seconds` presses the mouse button. Move the
  hand to drag, open the fingers to drop. A drag survives short tracking
  dropouts (`hand_lost_grace_seconds`).
- Curling the hand into a fist during a pinch cancels it without clicking.
- `click_enabled`, `drag_enabled` and `right_click_enabled` turn each part off.

## Scroll

Show two fingers (index + middle). Where the hand is when the pose starts is the
reference point.

- `scroll_mode: "joystick"` (default): the further you move from the reference,
  the faster it scrolls. Inside `scroll_deadzone` nothing happens.
- `scroll_mode: "drag"`: the page follows the hand, like dragging it with a
  finger on a phone.
- Moving sideways scrolls horizontally (`horizontal_scroll_enabled`). Only the
  dominant direction is used, so a slightly diagonal hand doesn't do both.
- `invert_scroll` flips the direction; `scroll_enabled: false` turns it off.

## Three fingers: zoom or volume

Show index, middle and ring fingers, then raise or lower the hand. Each step
past `three_finger_deadzone` sends one key press, repeated every
`three_finger_repeat_seconds` while you hold the hand there.

| `three_finger_action` | Up | Down |
| --- | --- | --- |
| `"zoom"` (default) | Ctrl/Cmd + `=` | Ctrl/Cmd + `-` |
| `"volume"` | Volume up | Volume down |

Zoom works in browsers, editors and most document viewers.

## Palm swipes

Open the whole hand and move it quickly. A swipe must travel `swipe_distance`
(fraction of the frame) within `swipe_window_seconds`. After a swipe there is a
`swipe_cooldown_seconds` pause so the hand can come back without swiping again.

Left / right (`swipe_action`):

| Setting | Windows | macOS | Linux |
| --- | --- | --- | --- |
| `"tab"` | Ctrl+Tab / Ctrl+Shift+Tab | same | same |
| `"app"` | Alt+Tab | Cmd+Tab | Alt+Tab |
| `"desktop"` | Ctrl+Win+Arrow | Ctrl+Arrow | Ctrl+Alt+Arrow |

Up / down, **off by default** (set `swipe_vertical_enabled: true` to use them).
They are off because dropping an open hand to rest looks exactly like a swipe
down, which would hide every window. When you turn them on, close your hand
before lowering it.

| Swipe | Windows | macOS | Linux |
| --- | --- | --- | --- |
| Up | Win+Tab (Task View) | Ctrl+Up (Mission Control) | Super |
| Down | Win+D (show desktop) | Ctrl+Down (app windows) | Super+D |

`swipe_invert` swaps left and right.

## Gesture menus

Two hand shapes open a small menu instead of doing something straight away.
The menu appears in the preview around your hand, so you always see what each
direction does:

1. Make the shape. The menu opens where your hand is (nothing happens yet).
2. Move the whole hand left, right, up or down, about the width of two fingers
   (`menu_select_distance`). That entry lights up.
3. Hold it there. A ring fills up; when it is full the command runs.
4. To cancel, move back to the middle or change the hand shape.

| | Rock 🤘 (index + pinky): window menu | Pinky 🤙: navigation menu |
| --- | --- | --- |
| Left | Close the tab (Ctrl+W, also closes a File Explorer window) | Back (Alt+Left) |
| Right | New tab (Ctrl+T) | Forward (Alt+Right) |
| Up | Maximize, or restore if already maximized | Open: double click what is under the cursor (a folder, a file) |
| Down | Minimize the active window | Reopen the last closed tab (Ctrl+Shift+T) |

On macOS Cmd replaces Ctrl, and back/forward are Cmd+[ and Cmd+].

Safety:

- Entries run after `menu_confirm_seconds` (0.6 s). Closing needs
  `menu_danger_seconds` (1.2 s) and the ring turns red, so a passing hand
  can't close anything.
- Each entry runs once per hold. Go back to the middle to run it again (handy
  for "back, back, back").
- Closed a tab by mistake? Pinky menu down brings it back.
- The cursor doesn't move while a menu is open, so "open" double clicks where
  you last pointed.

Every direction can be changed, e.g. `"window_menu_left": "close_window"` for
Alt+F4. The full list of commands is in [configuration](configuration.md#gesture-menus).

Minimize and maximize act on the active window. On Windows AirTouch asks the
system directly (Win+Down alone only restores a maximized window); elsewhere
it presses the usual shortcut (Cmd+M, or Super+H on Linux). Maximize on macOS
toggles full screen.

The preview window stays on top of other windows by default
(`preview_on_top`), so you can see the menu while you work. Drag it to a
corner. If you click the preview, it becomes the active window, and minimize
will act on it.

## Gesture guide and practice

New to AirTouch? Two things help.

The preview shows a small cheat sheet of every gesture when it starts. Press
`h` to hide or show it, or start with `--no-guide`. The texts can be in
Bahasa Indonesia with `--lang id` (setting `language`).

`--practice` walks you through the gestures one at a time: show your hand,
move, click, drag, right click, scroll, the window menu, the nav menu, pause
and resume. Each step waits until it sees the gesture, then moves on. Steps
for gestures you turned off are left out. Practice is always a dry run, so the
mouse never moves and no shortcut is pressed. Press `n` to skip a step. With
`--no-preview` the steps are printed in the terminal.

```bash
python -m airtouch --practice --lang id
python -m airtouch --practice --profile beginner
```

`--profile beginner` keeps the guide on and makes everything slower and
calmer: lower precision gain, more stabilizing, poses must be held a little
longer, menu entries need a longer hold, and palm swipes are off.

## Pause

Hold a fist for `pause_hold_seconds`. A bar in the preview shows the progress.
Do it again to resume. You must open the hand in between, so a fist that is
still held doesn't toggle twice. `p` or Space in the preview window does the
same. `--start-paused` starts paused.

## Dwell click (accessibility)

For people who find pinching hard: set `dwell_click_enabled: true` (or use
`--profile accessible`). Hold the pointing finger still, within `dwell_radius`,
for `dwell_seconds` and AirTouch clicks once. A ring around the fingertip fills
up while you wait. Move the hand to arm the next dwell click.

## Which hand

`hand: "any"` follows the biggest (closest) hand. `"left"` or `"right"` follows
only that hand, so the other one can rest on the desk or hold a coffee.
`min_hand_size` ignores small hands, such as people walking by behind you.
