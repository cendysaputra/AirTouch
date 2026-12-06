# Platform notes

What AirTouch can and can't do on each system, and why. Run
`python -m airtouch --check` first: it tests the camera and mouse access on
your machine and points at the right section here.

## Every platform

- **One screen.** AirTouch moves the cursor over the **primary** monitor only.
  pyautogui reports the size of the primary screen, and the hand's active
  region is mapped onto it. On a multi-monitor setup, make the screen you want
  to control the primary one in the display settings.
- **Emergency stop.** Push the real mouse into any corner of the screen and
  AirTouch pauses (pyautogui's fail-safe). AirTouch itself never moves the
  cursor into the last pixel of a corner, so it can't trigger this by accident.
- **Camera index.** The built-in webcam is usually `0`. If the preview stays
  black, run `python -m airtouch --list-cameras` and pass `--camera N`.

## Windows 10 / 11

- **Display scaling (125 %, 150 %, ...).** pyautogui makes the process
  DPI-aware when it loads, so screen size and cursor position are both in real
  pixels and the cursor lands where you point at any scaling level.
- **Camera.** AirTouch opens the webcam through DirectShow, which starts much
  faster than the default Media Foundation backend. If another app (Teams,
  Zoom, the browser) holds the camera, AirTouch says so instead of showing a
  black window.
- **Horizontal scrolling** uses the native `MOUSEEVENTF_HWHEEL` event, since
  pyautogui's own horizontal scroll scrolls vertically on Windows.
- **Volume and zoom** with three fingers both work.
- Windows on ARM is supported by MediaPipe 1.x wheels.

## macOS

- **Permissions.** Allow the app you start AirTouch from (Terminal, iTerm,
  VS Code) under *System Settings → Privacy & Security* for **Camera** and
  **Accessibility**, then quit and reopen it. Without Accessibility, macOS
  silently ignores the mouse input; AirTouch warns about this at startup.
- **Retina screens.** pyautogui works in points, not pixels, for both the
  screen size and the cursor, so the mapping is consistent on Retina displays.
- **Horizontal scrolling** posts a native Quartz scroll event, because
  pyautogui's own version always scrolls in the same direction.
- **Intel Macs** need Python 3.10–3.12. Newer MediaPipe releases only ship
  Apple Silicon wheels, so pip installs MediaPipe 0.10.21 there.
- **Certificates.** Python from python.org can't download the hand model until
  *Install Certificates.command* (in the Python folder in Applications) has
  been run once. AirTouch's error message says so.

## Linux

- **X11 only.** Wayland doesn't let applications move the mouse or send keys
  for other windows. Pick an X11 session at the login screen ("Ubuntu on
  Xorg"). AirTouch warns at startup when it detects Wayland.
- **No volume keys.** pyautogui has no volume keys under X11, so
  `three_finger_action: "volume"` does nothing; AirTouch warns about it. Zoom
  works.
- **Packages.** On Debian/Ubuntu you may need
  `sudo apt install python3-tk python3-dev` for pyautogui and `libegl1` for
  MediaPipe.

## What has been tested

The gesture logic, the whole app loop (with synthetic hands), every command
line option and every profile are tested on Windows, macOS and Linux in CI. A
fresh `pip install -r requirements.txt` with the real MediaPipe model is
tested on all three as well. Real webcams and real mouse input can't run in
CI, so hand-tracking quality and the native scroll events are only verified by
hand.
