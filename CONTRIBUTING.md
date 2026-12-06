# Contributing to AirTouch

Thanks for helping! Bug reports, gesture ideas and pull requests are all welcome.

## Set up

```bash
git clone https://github.com/cendysaputra/AirTouch.git
cd AirTouch
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pip install -e .
pre-commit install               # optional, runs ruff on every commit
```

## Before you open a pull request

```bash
make check        # or: ruff check airtouch tests && ruff format --check airtouch tests && mypy && pytest
```

- Keep the gesture logic in `airtouch/gestures.py` free of camera, OpenCV and
  pyautogui calls, so it stays testable with synthetic hands.
- Add or update tests in `tests/`. `tests/synthetic.py` builds hands in any pose.
- New settings go in `airtouch/config.py` with a default, a validation rule and
  a row in `docs/configuration.md`.
- Update `CHANGELOG.md` under *Unreleased*.

## Testing on real hardware

Unit tests can't tell you how a gesture feels. When you change thresholds or
filters, try them with a webcam:

```bash
python -m airtouch --dry-run      # prints actions, doesn't touch the mouse
python -m airtouch                # the real thing
```

Mention your OS, webcam and lighting in the pull request.

## Reporting bugs

Open an issue with the bug report template. Include the command you ran, your
OS and Python version, and the full error output.

## License

By contributing you agree that your contributions are licensed under the
[MIT License](LICENSE).
