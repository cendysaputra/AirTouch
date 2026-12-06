# Troubleshooting

Run with `--log-level debug --log-file airtouch.log` when reporting a problem;
the log has the settings, camera and platform warnings in one place.

Start with `python -m airtouch --check`. It tests the packages, the hand model,
the camera and mouse access one by one and says which part fails.

## Camera

| Problem | Fix |
| --- | --- |
| `Cannot open camera 0` | Run `python -m airtouch --list-cameras` and pick one with `--camera N` |
| Camera opens but the preview is black | Another app (Zoom, Teams, the browser) is using it. Close it |
| Preview freezes for a second now and then | AirTouch is reconnecting a camera that stopped sending frames. Try another USB port or a lower resolution |
| Image is mirrored the wrong way | Add `--no-mirror` |
| macOS asks for camera access every time | Grant it to your terminal app in *Privacy & Security → Camera*, then restart the terminal |

## Mouse and keyboard

| Problem | Fix |
| --- | --- |
| macOS: the preview works but the cursor never moves | Give your terminal *Accessibility* permission and restart it. AirTouch prints a warning at start when it's missing |
| Linux: nothing moves | You are on Wayland. Log out and choose an X11 / "Xorg" session |
| Linux: `No module named tkinter` or Xlib errors | `sudo apt install python3-tk python3-dev` |
| Windows: no effect inside some apps | Apps running as administrator ignore input from normal apps. Run the terminal as administrator too |
| AirTouch paused itself | The real mouse hit a screen corner and the fail-safe kicked in. Make a fist or press `p` to resume |
| Swipes do nothing | The shortcut may be different on your system. Try `--swipe app` or check `docs/gestures.md` |

## Gestures

| Problem | Fix |
| --- | --- |
| Cursor shaky | Better light, `--smoothing 0.6`, or `--profile precise` |
| Accidental clicks | `pinch_threshold` 0.2. See [tuning.md](tuning.md) |
| Clicks missed | `pinch_threshold` 0.3 |
| Wrong hand takes control | `--hand right` (or `left`) and `min_hand_size` 0.08 |
| Nothing happens, status says PAUSED | Hold a fist for a second, or press `p` |
| Status says NO HAND with the hand in view | More light, hand 40-80 cm away, palm to the camera. Lower `min_detection_confidence` to 0.5 |

## Install

| Problem | Fix |
| --- | --- |
| `pip install mediapipe` fails | Your Python version has no MediaPipe wheel yet. Python 3.10-3.12 works everywhere; Intel Macs need one of those |
| `import cv2` fails, or `cv2` has no `VideoCapture` | Two OpenCV packages are installed. Run `pip uninstall -y opencv-python opencv-contrib-python` then `pip install -r requirements.txt` |
| Model download fails | Download `hand_landmarker.task` from the URL in the error and pass `--model path/to/hand_landmarker.task` |
| `CERTIFICATE_VERIFY_FAILED` on macOS | Run *Install Certificates.command* from the Python folder in Applications, then start AirTouch again |
| "The cached hand model ... is damaged" | Nothing to do: AirTouch downloads it again. If that keeps failing, you are probably behind a Wi-Fi login page; sign in there first |
| `libEGL.so.1: cannot open shared object file` (Linux) | `sudo apt install libegl1 libgles2 libgl1` |
| `DLL load failed` (Windows) | Install the latest Microsoft Visual C++ Redistributable (x64) |
