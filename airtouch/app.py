"""Command line entry point and main capture loop."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable, Sequence
from typing import Any

from airtouch import __version__
from airtouch.camera import Camera, CameraError, list_cameras
from airtouch.config import (
    CURSOR_MODES,
    HAND_PREFERENCES,
    LANGUAGES,
    SCROLL_MODES,
    SWIPE_ACTIONS,
    Config,
    ConfigError,
    menu_command,
)
from airtouch.controller import (
    Controller,
    DryRunController,
    FailSafeTriggered,
    PyAutoGuiController,
    adjust_keys,
    run_menu_command,
    swipe_hotkey,
    vertical_swipe_hotkey,
)
from airtouch.filters import CursorMapper, RelativeCursorMapper
from airtouch.gestures import (
    Action,
    Adjust,
    Click,
    GestureEngine,
    HScroll,
    MenuCommand,
    MouseDown,
    MouseUp,
    MoveCursor,
    PauseChanged,
    Scroll,
    Swipe,
)
from airtouch.log import LEVELS, get_logger, setup_logging
from airtouch.platform_checks import check_environment
from airtouch.profiles import apply_profile, profile_names
from airtouch.stats import SessionStats
from airtouch.texts import text
from airtouch.timing import FpsCounter, FrameLimiter
from airtouch.tutorial import Tutorial

log = get_logger()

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
        "--profile", choices=profile_names(), help="start from a preset (config file and flags still win)"
    )
    parser.add_argument(
        "--show-config", action="store_true", help="print the final settings as JSON and exit"
    )
    parser.add_argument(
        "--save-config", metavar="FILE", help="write the current settings to a JSON file and exit"
    )
    parser.add_argument("--camera", type=int, metavar="N", help="webcam index (default 0)")
    parser.add_argument("--list-cameras", action="store_true", help="list working webcams and exit")
    parser.add_argument(
        "--check", action="store_true", help="check packages, hand model, camera and mouse access, then exit"
    )
    parser.add_argument("--width", type=int, help="camera frame width (default 640)")
    parser.add_argument("--height", type=int, help="camera frame height (default 480)")
    parser.add_argument(
        "--model", metavar="FILE", help="path to hand_landmarker.task (downloaded if omitted)"
    )
    parser.add_argument("--hand", choices=HAND_PREFERENCES, help="which hand to follow (default any)")
    parser.add_argument("--max-fps", type=float, help="process at most N frames per second (0 = no limit)")
    parser.add_argument("--no-preview", action="store_true", help="run without the preview window")
    parser.add_argument("--no-mirror", action="store_true", help="don't mirror the camera image")
    parser.add_argument("--dry-run", action="store_true", help="print actions instead of moving the mouse")
    parser.add_argument(
        "--practice",
        action="store_true",
        help="guided practice of every gesture; nothing is really clicked (n skips a step)",
    )
    parser.add_argument("--lang", choices=LANGUAGES, help="language of the preview: en or id (Indonesian)")
    parser.add_argument("--no-guide", action="store_true", help="hide the gesture guide in the preview")
    parser.add_argument("--verbose", action="store_true", help="with --dry-run, also print cursor moves")
    parser.add_argument("--margin", type=float, help="active region margin 0..0.45 (higher = more sensitive)")
    parser.add_argument(
        "--smoothing", type=float, help="cursor filter cutoff (lower = smoother, higher = snappier)"
    )
    parser.add_argument(
        "--precision",
        type=float,
        metavar="GAIN",
        help="cursor gain for slow, careful moves 0.05..1 (lower = calmer, 1 = off; default 0.45)",
    )
    parser.add_argument(
        "--cursor-mode", choices=CURSOR_MODES, help="absolute (point at the screen) or relative (trackpad)"
    )
    parser.add_argument("--swipe", choices=SWIPE_ACTIONS, help="what a palm swipe switches")
    parser.add_argument("--no-swipe", action="store_true", help="disable palm swipes")
    parser.add_argument("--scroll-mode", choices=SCROLL_MODES, help="joystick or drag scrolling")
    parser.add_argument("--invert-scroll", action="store_true", help="flip the scroll direction")
    parser.add_argument(
        "--log-level", choices=LEVELS, default="info", help="how much to print (default info)"
    )
    parser.add_argument("--log-file", metavar="FILE", help="also write a timestamped log to this file")
    parser.add_argument(
        "--start-paused", action="store_true", help="start paused (make a fist or press p to resume)"
    )
    return parser


def config_from_args(args: argparse.Namespace) -> Config:
    cfg = apply_profile(Config(), args.profile) if args.profile else Config()
    if args.config:
        cfg = Config.load(args.config, base=cfg)
    return cfg.updated(
        camera_index=args.camera,
        frame_width=args.width,
        frame_height=args.height,
        model_path=args.model,
        hand=args.hand,
        max_fps=args.max_fps,
        mirror=False if args.no_mirror else None,
        active_region_margin=args.margin,
        smoothing_min_cutoff=args.smoothing,
        precision_gain=args.precision,
        cursor_mode=args.cursor_mode,
        swipe_action=args.swipe,
        swipe_enabled=False if args.no_swipe else None,
        scroll_mode=args.scroll_mode,
        invert_scroll=True if args.invert_scroll else None,
        start_paused=True if args.start_paused else None,
        language=args.lang,
        show_guide=False if args.no_guide else None,
        show_preview=False if args.no_preview else None,
    )


def create_mapper(cfg: Config, screen_width: int, screen_height: int) -> CursorMapper:
    """Build the cursor mapper for ``cfg.cursor_mode``."""
    if cfg.cursor_mode == "relative":
        return RelativeCursorMapper(
            screen_width,
            screen_height,
            margin=cfg.active_region_margin,
            shift_y=cfg.active_region_shift_y,
            min_cutoff=cfg.smoothing_min_cutoff,
            beta=cfg.smoothing_beta,
            d_cutoff=cfg.smoothing_d_cutoff,
            deadzone_px=cfg.cursor_deadzone_px,
            gain=cfg.relative_gain,
            stabilizer=cfg.cursor_stabilizer,
            precision_gain=cfg.precision_gain,
            precision_slow_speed=cfg.precision_slow_speed,
            precision_fast_speed=cfg.precision_fast_speed,
        )
    return CursorMapper(
        screen_width,
        screen_height,
        margin=cfg.active_region_margin,
        shift_y=cfg.active_region_shift_y,
        min_cutoff=cfg.smoothing_min_cutoff,
        beta=cfg.smoothing_beta,
        d_cutoff=cfg.smoothing_d_cutoff,
        deadzone_px=cfg.cursor_deadzone_px,
        stabilizer=cfg.cursor_stabilizer,
        precision_gain=cfg.precision_gain,
        precision_slow_speed=cfg.precision_slow_speed,
        precision_fast_speed=cfg.precision_fast_speed,
        precision_max_offset=cfg.precision_max_offset,
    )


def create_camera(cfg: Config) -> Camera:
    return Camera(cfg.camera_index, cfg.frame_width, cfg.frame_height).open()


class ActionRunner:
    """Applies engine actions to a controller."""

    def __init__(
        self,
        cfg: Config,
        controller: Controller,
        mapper: CursorMapper,
        log: Callable[[str], None] | None = None,
    ) -> None:
        self.cfg = cfg
        self.controller = controller
        self.mapper = mapper
        self.log = log or get_logger().info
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
            elif isinstance(action, HScroll):
                self.controller.hscroll(action.clicks)
            elif isinstance(action, Adjust):
                self.controller.hotkey(adjust_keys(self.cfg.three_finger_action, action.direction))
            elif isinstance(action, Swipe):
                if action.direction in ("up", "down"):
                    self.controller.hotkey(vertical_swipe_hotkey(action.direction))
                else:
                    self.controller.hotkey(swipe_hotkey(self.cfg.swipe_action, action.direction))
            elif isinstance(action, MenuCommand):
                run_menu_command(self.controller, action.command)
                if action.command == "open":
                    self._last_pos = None
            elif isinstance(action, PauseChanged):
                if action.paused:
                    self.controller.release_all()
                self._last_pos = None
                self.log("AirTouch paused." if action.paused else "AirTouch resumed.")


def guide_keys_for(cfg: Config) -> list[str]:
    from airtouch.overlay import guide_keys

    return guide_keys(cfg)


def practice_state(tutorial: Tutorial | None) -> tuple[str | None, int, int, float] | None:
    """What the overlay needs to show the practice step, or None outside practice."""
    if tutorial is None:
        return None
    step = tutorial.current
    key = f"step.{step.key}" if step is not None else None
    return key, tutorial.index + 1, len(tutorial.steps), tutorial.progress


def _log_step(tutorial: Tutorial, lang: str) -> None:
    step = tutorial.current
    if step is None:
        log.info(text("practice.done", lang))
    else:
        log.info(f"[{tutorial.index + 1}/{len(tutorial.steps)}] {text(f'step.{step.key}', lang)}")


def keep_on_top(cv2: Any) -> bool:
    """Keep the preview above other windows, where OpenCV supports it."""
    prop = getattr(cv2, "WND_PROP_TOPMOST", None)
    if prop is None:
        return False
    try:
        cv2.setWindowProperty(WINDOW_NAME, prop, 1)
    except Exception:  # some builds (e.g. GTK) don't support it
        return False
    return True


def menu_entries(cfg: Config) -> dict[str, dict[str, str]]:
    """Both gesture menus as ``{menu: {direction: command}}``."""
    return {
        menu: {d: menu_command(cfg, menu, d) for d in ("left", "right", "up", "down")}
        for menu in ("window", "nav")
    }


def action_message(action: MenuCommand, cfg: Config | None = None) -> str:
    """What the footer says after a menu command, with an undo hint for closing a tab."""
    lang = cfg.language if cfg is not None else "en"
    label = text(f"cmd.{action.command}", lang)
    if action.command == "close_tab" and cfg is not None:
        for menu, pose in (("nav", "pinky"), ("window", "rock")):
            for direction in ("left", "right", "up", "down"):
                if menu_command(cfg, menu, direction) == "reopen_tab":
                    label = text(
                        "msg.undo_hint",
                        lang,
                        label=label,
                        pose=text(f"pose_name.{pose}", lang),
                        direction=text(f"dir.{direction}", lang),
                    )
                    return text("msg.menu", lang, label=label)
    return text("msg.menu", lang, label=label)


def poll_preview(cv2: Any, window_seen: bool) -> tuple[str, bool]:
    """Handle preview-window events: returns ``(command, window_seen)``.

    ``command`` is ``"quit"``, ``"pause"``, ``"guide"``, ``"skip"`` or ``""``.

    q or Esc quits, p or Space toggles pause, h shows or hides the gesture
    guide and n skips a practice step. Closing the window with its
    close button quits too; some OpenCV builds report it as invisible before
    the first paint, so that only counts once the window has been seen.
    """
    key = cv2.waitKey(1) & 0xFF
    if key in (ord("q"), 27):
        return "quit", window_seen
    if key in (ord("p"), ord(" ")):
        return "pause", window_seen
    if key == ord("h"):
        return "guide", window_seen
    if key == ord("n"):
        return "skip", window_seen
    if cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) >= 1:
        return "", True
    return ("quit" if window_seen else ""), window_seen


def create_controller(dry_run: bool, verbose: bool = False) -> Controller:
    """The real mouse and keyboard, or a stand-in that logs what it would do.

    Dry-run output goes through the AirTouch logger, so ``--log-file`` keeps it.
    """
    if dry_run:
        return DryRunController(log=log.info, log_moves=verbose)
    return PyAutoGuiController()


def run(
    cfg: Config,
    dry_run: bool = False,
    verbose: bool = False,
    *,
    controller: Controller | None = None,
    tracker: Any = None,
    camera: Any = None,
    clock: Callable[[], float] = time.monotonic,
    practice: bool = False,
) -> int:
    """Run the capture loop until the user quits.

    ``controller``, ``tracker`` and ``camera`` can be passed in (tests use
    fakes); otherwise the real ones are created. Whatever was created is
    always closed again, even when startup fails half way.

    ``practice`` runs the guided practice: the steps are shown in the
    preview and nothing reaches the real mouse or keyboard.
    """
    import cv2

    from airtouch import overlay
    from airtouch.hand_tracker import HandTracker, select_hand

    if practice:
        dry_run = True
    if controller is None:
        if not dry_run:
            for warning in check_environment(three_finger_action=cfg.three_finger_action):
                log.warning(f"Warning: {warning}")
        controller = create_controller(dry_run, verbose)

    screen_w, screen_h = controller.screen_size()
    mapper = create_mapper(cfg, screen_w, screen_h)
    engine = GestureEngine(cfg)
    runner = ActionRunner(cfg, controller, mapper)
    window_open = False

    try:
        if tracker is None:
            tracker = HandTracker(
                cfg.model_path,
                cfg.min_detection_confidence,
                cfg.min_presence_confidence,
                cfg.min_tracking_confidence,
                # Watching two hands lets us skip the one that isn't wanted.
                num_hands=1 if cfg.hand == "any" else 2,
            )
        if camera is None:
            camera = create_camera(cfg)

        log.info(
            f"AirTouch {__version__} running on screen {screen_w}x{screen_h}"
            f"{' (dry run)' if dry_run else ''}."
        )
        if cfg.show_preview:
            log.info("Preview window: p or space = pause, q or Esc = quit.")
        else:
            log.info("No preview window: press Ctrl+C here to quit. Hold a fist to pause.")
        log.info("Emergency stop: push the real mouse into a screen corner.")

        menus = menu_entries(cfg)
        guide = guide_keys_for(cfg)
        show_guide = cfg.show_guide
        tutorial = Tutorial.for_config(cfg) if practice else None
        if tutorial is not None:
            log.info("Practice mode: nothing is really clicked. n skips a step, q quits.")
            _log_step(tutorial, cfg.language)
        fps_counter = FpsCounter()
        stats = SessionStats()
        limiter = FrameLimiter(cfg.max_fps)
        message, message_until = "", 0.0
        window_seen = False
        if cfg.show_preview:
            cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
            window_open = True
            if cfg.preview_on_top:
                keep_on_top(cv2)

        try:
            while True:
                limiter.wait()
                frame = camera.read()
                if frame is None:
                    # No frame (camera hiccup or reconnect): tell the engine the
                    # hand is gone, so a drag can't stay pressed while the
                    # camera is away.
                    now = clock()
                    try:
                        runner.run(engine.update(None, now), now)
                    except FailSafeTriggered:
                        controller.release_all()
                    # Keep the preview window alive meanwhile: without waitKey
                    # it stops repainting ("Not Responding" on Windows) and
                    # q, Esc and the close button do nothing.
                    if cfg.show_preview:
                        command, window_seen = poll_preview(cv2, window_seen)
                        if command == "quit":
                            break
                        if command == "pause":
                            runner.run(engine.toggle_pause(), now)
                        elif command == "guide":
                            show_guide = not show_guide
                        elif command == "skip" and tutorial is not None:
                            tutorial.skip()
                            _log_step(tutorial, cfg.language)
                    continue

                if cfg.mirror:
                    frame = cv2.flip(frame, 1)
                height, width = frame.shape[:2]
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                result = select_hand(tracker.process_all(rgb), cfg.hand, mirrored=cfg.mirror)
                now = clock()

                hand = result.landmarks if result else None
                actions: list[Action] = engine.update(hand, now, width / float(height))
                stats.record_frame(now, hand is not None)
                stats.record_actions(actions)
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
                    log.warning("Fail-safe triggered: AirTouch paused.")

                for action in actions:
                    if isinstance(action, Swipe):
                        target = cfg.swipe_action if action.direction in ("next", "previous") else ""
                        message = f"Swipe: {action.direction} {target}".strip()
                        message_until = now + MESSAGE_SECONDS
                    elif isinstance(action, MenuCommand):
                        message = action_message(action, cfg)
                        message_until = now + MESSAGE_SECONDS
                        log.info(message)

                if tutorial is not None and tutorial.update(actions, engine.snapshot, now):
                    message = text("practice.nice", cfg.language)
                    message_until = now + MESSAGE_SECONDS
                    _log_step(tutorial, cfg.language)

                fps = fps_counter.tick(now)

                if not cfg.show_preview:
                    continue

                shown = message if now < message_until else ""
                overlay.render(
                    frame,
                    hand,
                    engine.snapshot,
                    mapper.active_region,
                    fps,
                    shown,
                    menus=menus,
                    menu_select_distance=cfg.menu_select_distance,
                    lang=cfg.language,
                    guide=guide if show_guide else None,
                    practice=practice_state(tutorial),
                )
                cv2.imshow(WINDOW_NAME, frame)
                command, window_seen = poll_preview(cv2, window_seen)
                if command == "quit":
                    break
                if command == "pause":
                    runner.run(engine.toggle_pause(), now)
                elif command == "guide":
                    show_guide = not show_guide
                elif command == "skip" and tutorial is not None:
                    tutorial.skip()
                    _log_step(tutorial, cfg.language)
        except KeyboardInterrupt:
            pass
        log.info(stats.summary())
    finally:
        controller.release_all()
        if camera is not None:
            camera.release()
        if tracker is not None:
            tracker.close()
        if window_open:
            cv2.destroyAllWindows()
    log.info("AirTouch stopped.")
    return 0


# Import name -> the package that provides it.
PACKAGES = {
    "mediapipe": "mediapipe",
    "cv2": "opencv-contrib-python",
    "pyautogui": "pyautogui",
    "numpy": "numpy",
}


def import_error_message(exc: ImportError) -> str:
    """Explain a failed import in terms of what to install or fix."""
    top = (exc.name or "").split(".")[0]
    if isinstance(exc, ModuleNotFoundError) and top in PACKAGES:
        return (
            f"The '{PACKAGES[top]}' package is not installed for this Python ({sys.executable}).\n"
            "Activate the AirTouch virtual environment and run: pip install -r requirements.txt"
        )
    if "DLL load failed" in str(exc):
        return (
            f"A library AirTouch needs could not be loaded: {exc}\n"
            "Install the latest Microsoft Visual C++ Redistributable (x64) from Microsoft, "
            "then start AirTouch again."
        )
    return (
        f"A library AirTouch needs could not be loaded: {exc}\n"
        "Reinstall with 'pip install -r requirements.txt'; docs/troubleshooting.md lists "
        "the system packages some platforms also need."
    )


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        cfg = config_from_args(args)
    except ConfigError as exc:
        print(exc, file=sys.stderr)
        return 2

    try:
        setup_logging(args.log_level, args.log_file)
    except OSError as exc:
        print(f"Can't write the log file {args.log_file}: {exc.strerror or exc}", file=sys.stderr)
        return 2

    if args.verbose and not args.dry_run:
        log.warning("Note: --verbose only adds cursor moves to --dry-run output, so it does nothing here.")

    if args.check:
        from airtouch import doctor

        text, code = doctor.report(doctor.run_checks(cfg))
        print(text)
        return code

    if args.list_cameras:
        cameras = list_cameras()
        if not cameras:
            log.info("No working camera found.")
            return 1
        for info in cameras:
            log.info(f"Camera {info.index}: {info.width}x{info.height}")
        return 0

    if args.show_config:
        print(json.dumps(cfg.to_dict(), indent=2))
        return 0

    if args.save_config:
        try:
            path = cfg.save(args.save_config)
        except OSError as exc:
            log.error(f"Can't save settings to {args.save_config}: {exc.strerror or exc}")
            return 1
        log.info(f"Settings written to {path}")
        return 0

    try:
        return run(cfg, dry_run=args.dry_run, verbose=args.verbose, practice=args.practice)
    except KeyboardInterrupt:
        # Ctrl+C before the camera loop started, e.g. during the model download.
        log.info("AirTouch stopped.")
        return 130
    except ImportError as exc:
        log.error(f"Error: {import_error_message(exc)}")
        return 1
    except (CameraError, RuntimeError, FileNotFoundError) as exc:
        log.error(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
