"""Command line entry point and main capture loop."""

from __future__ import annotations

import argparse
import sys
import time
from collections.abc import Sequence

from airtouch import __version__
from airtouch.config import SCROLL_MODES, SWIPE_ACTIONS, Config, ConfigError
from airtouch.controller import (
    Controller,
    DryRunController,
    FailSafeTriggered,
    PyAutoGuiController,
    current_platform,
    swipe_hotkey,
)
from airtouch.filters import CursorMapper
from airtouch.gestures import (
    Action,
    Click,
    GestureEngine,
    MouseDown,
    MouseUp,
    MoveCursor,
    PauseChanged,
    Scroll,
    Swipe,
)

WINDOW_NAME = "AirTouch"
MESSAGE_SECONDS = 2.5


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="airtouch",
        description="Control your computer with hand gestures through a webcam.",
    )
    parser.add_argument("--version", action="version", version=f"AirTouch {__version__}")
    parser.add_argument("--config", metavar="FILE", help="load settings from a JSON file")
    parser.add_argument(
        "--save-config", metavar="FILE", help="write the current settings to a JSON file and exit"
    )
    parser.add_argument("--camera", type=int, metavar="N", help="webcam index (default 0)")
    parser.add_argument("--width", type=int, help="camera frame width (default 640)")
    parser.add_argument("--height", type=int, help="camera frame height (default 480)")
    parser.add_argument(
        "--model", metavar="FILE", help="path to hand_landmarker.task (downloaded if omitted)"
    )
    parser.add_argument("--no-preview", action="store_true", help="run without the preview window")
    parser.add_argument("--no-mirror", action="store_true", help="don't mirror the camera image")
    parser.add_argument("--dry-run", action="store_true", help="print actions instead of moving the mouse")
    parser.add_argument("--verbose", action="store_true", help="with --dry-run, also print cursor moves")
    parser.add_argument("--margin", type=float, help="active region margin 0..0.45 (higher = more sensitive)")
    parser.add_argument(
        "--smoothing", type=float, help="cursor filter cutoff (lower = smoother, higher = snappier)"
    )
    parser.add_argument("--swipe", choices=SWIPE_ACTIONS, help="what a palm swipe switches")
    parser.add_argument("--no-swipe", action="store_true", help="disable palm swipes")
    parser.add_argument("--scroll-mode", choices=SCROLL_MODES, help="joystick or drag scrolling")
    parser.add_argument("--invert-scroll", action="store_true", help="flip the scroll direction")
    parser.add_argument(
        "--start-paused", action="store_true", help="start paused (make a fist or press p to resume)"
    )
    return parser


def config_from_args(args: argparse.Namespace) -> Config:
    cfg = Config.load(args.config) if args.config else Config()
    return cfg.updated(
        camera_index=args.camera,
        frame_width=args.width,
        frame_height=args.height,
        model_path=args.model,
        show_preview=False if args.no_preview else None,
        mirror=False if args.no_mirror else None,
        active_region_margin=args.margin,
        smoothing_min_cutoff=args.smoothing,
        swipe_action=args.swipe,
        swipe_enabled=False if args.no_swipe else None,
        scroll_mode=args.scroll_mode,
        invert_scroll=True if args.invert_scroll else None,
        start_paused=True if args.start_paused else None,
    )


def open_camera(cfg: Config):
    import cv2

    if current_platform() == "windows":
        cap = cv2.VideoCapture(cfg.camera_index, cv2.CAP_DSHOW)  # opens much faster than MSMF
    else:
        cap = cv2.VideoCapture(cfg.camera_index)
    if not cap.isOpened():
        raise RuntimeError(
            f"Cannot open camera {cfg.camera_index}. Try --camera 1, close other apps using "
            "the webcam, and check the camera permission for your terminal."
        )
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, cfg.frame_width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cfg.frame_height)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return cap


class ActionRunner:
    """Applies engine actions to a controller."""

    def __init__(self, cfg: Config, controller: Controller, mapper: CursorMapper, log=print) -> None:
        self.cfg = cfg
        self.controller = controller
        self.mapper = mapper
        self.log = log
        self._last_pos: tuple | None = None

    def forget_position(self) -> None:
        self._last_pos = None

    def run(self, actions: Sequence[Action], t: float) -> None:
        for action in actions:
            if isinstance(action, MoveCursor):
                pos = self.mapper.map(action.x, action.y, t, reset=action.reset)
                if pos != self._last_pos:
                    self.controller.move(*pos)
                    self._last_pos = pos
            elif isinstance(action, Click):
                self.controller.click(action.button)
            elif isinstance(action, MouseDown):
                self.controller.mouse_down(action.button)
            elif isinstance(action, MouseUp):
                self.controller.mouse_up(action.button)
            elif isinstance(action, Scroll):
                self.controller.scroll(action.clicks)
            elif isinstance(action, Swipe):
                self.controller.hotkey(swipe_hotkey(self.cfg.swipe_action, action.direction))
            elif isinstance(action, PauseChanged):
                if action.paused:
                    self.controller.release_all()
                self._last_pos = None
                self.log("AirTouch paused." if action.paused else "AirTouch resumed.")


def run(cfg: Config, dry_run: bool = False, verbose: bool = False) -> int:
    import cv2

    from airtouch import overlay
    from airtouch.hand_tracker import HandTracker

    controller: Controller = DryRunController(log_moves=verbose) if dry_run else PyAutoGuiController()

    screen_w, screen_h = controller.screen_size()
    mapper = CursorMapper(
        screen_w,
        screen_h,
        margin=cfg.active_region_margin,
        shift_y=cfg.active_region_shift_y,
        min_cutoff=cfg.smoothing_min_cutoff,
        beta=cfg.smoothing_beta,
        d_cutoff=cfg.smoothing_d_cutoff,
        deadzone_px=cfg.cursor_deadzone_px,
    )
    engine = GestureEngine(cfg)
    runner = ActionRunner(cfg, controller, mapper)

    cap = open_camera(cfg)
    tracker = HandTracker(
        cfg.model_path,
        cfg.min_detection_confidence,
        cfg.min_presence_confidence,
        cfg.min_tracking_confidence,
    )

    print(f"AirTouch {__version__} running on screen {screen_w}x{screen_h}{' (dry run)' if dry_run else ''}.")
    if cfg.show_preview:
        print("Preview window: p or space = pause, q or Esc = quit.")
    else:
        print("No preview window: press Ctrl+C here to quit. Hold a fist to pause.")
    print("Emergency stop: push the real mouse into a screen corner.")

    fps = 0.0
    last_frame_t = time.monotonic()
    failed_reads = 0
    message, message_until = "", 0.0
    window_seen = False
    if cfg.show_preview:
        cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)

    try:
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                failed_reads += 1
                if failed_reads > 60:
                    raise RuntimeError("The camera stopped sending frames.")
                time.sleep(0.01)
                continue
            failed_reads = 0

            if cfg.mirror:
                frame = cv2.flip(frame, 1)
            height, width = frame.shape[:2]
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = tracker.process(rgb)
            now = time.monotonic()

            hand = result.landmarks if result else None
            actions: list[Action] = engine.update(hand, now, width / float(height))
            try:
                runner.run(actions, now)
            except FailSafeTriggered:
                # The real mouse is in a corner: release buttons and pause.
                # The engine's actions are dropped on purpose, since any mouse
                # call would trip the fail-safe again.
                controller.release_all()
                engine.set_paused(True)
                runner.forget_position()
                message = "Fail-safe: mouse hit a corner. Paused (fist or p to resume)."
                message_until = now + 5.0
                print("Fail-safe triggered: AirTouch paused.")

            for action in actions:
                if isinstance(action, Swipe):
                    message = f"Swipe: {action.direction} {cfg.swipe_action}"
                    message_until = now + MESSAGE_SECONDS

            dt = now - last_frame_t
            last_frame_t = now
            if dt > 0:
                fps = (1.0 / dt) if fps == 0 else fps * 0.9 + (1.0 / dt) * 0.1

            if not cfg.show_preview:
                continue

            shown = message if now < message_until else ""
            overlay.render(frame, hand, engine.snapshot, mapper.active_region, fps, shown)
            cv2.imshow(WINDOW_NAME, frame)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if key in (ord("p"), ord(" ")):
                runner.run(engine.toggle_pause(), now)
            # Quit when the window is closed with its close button. Some
            # OpenCV builds report 0 before the first paint, so only react
            # after the window has been seen once.
            visible = cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) >= 1
            if visible:
                window_seen = True
            elif window_seen:
                break
    except KeyboardInterrupt:
        pass
    finally:
        controller.release_all()
        cap.release()
        tracker.close()
        if cfg.show_preview:
            cv2.destroyAllWindows()
    print("AirTouch stopped.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        cfg = config_from_args(args)
    except ConfigError as exc:
        print(exc, file=sys.stderr)
        return 2

    if args.save_config:
        path = cfg.save(args.save_config)
        print(f"Settings written to {path}")
        return 0

    try:
        return run(cfg, dry_run=args.dry_run, verbose=args.verbose)
    except (RuntimeError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
