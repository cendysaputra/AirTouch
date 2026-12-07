"""Gesture recognition.

:class:`GestureEngine` is pure logic: it takes hand landmarks and a timestamp
for each frame and returns a list of actions (move the cursor, click, scroll,
...). It never touches the mouse itself, which keeps it easy to test.

Gestures
--------
* POINT  (index up)                 -> move the cursor with the index fingertip
* pinch thumb + index               -> left click on release, drag when held
* pinch thumb + middle              -> right click on release
* SCROLL (index + middle up)        -> scroll by moving the hand up/down (or sideways)
* THREE  (index + middle + ring up) -> raise/lower the hand to zoom or change volume
* PALM   (four fingers up) + swipe  -> previous / next tab, app or desktop;
                                       up = overview, down = show desktop
* ROCK   (index + pinky up) + move  -> window menu: close tab, new tab, maximize, minimize
* PINKY  (pinky up, "call me")      -> navigation menu: back, forward, open, reopen tab
* FIST   held                       -> pause / resume
* POINT  held still (optional)      -> dwell click, for people who can't pinch
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum

from airtouch import landmarks as lm
from airtouch.config import DANGEROUS_COMMANDS, Config, menu_command


class Pose(str, Enum):
    NONE = "none"
    POINT = "point"
    SCROLL = "scroll"
    THREE = "three"
    PALM = "palm"
    FIST = "fist"
    ROCK = "rock"  # index + pinky up: window menu
    PINKY = "pinky"  # pinky up (thumb free, so "call me" works too): navigation menu


MENU_POSES = {Pose.ROCK: "window", Pose.PINKY: "nav"}


# --- Actions ----------------------------------------------------------------


@dataclass(frozen=True)
class MoveCursor:
    x: float  # normalised frame coordinates (0..1)
    y: float
    reset: bool = False  # True when the cursor should jump instead of glide


@dataclass(frozen=True)
class Click:
    button: str = "left"


@dataclass(frozen=True)
class MouseDown:
    button: str = "left"


@dataclass(frozen=True)
class MouseUp:
    button: str = "left"


@dataclass(frozen=True)
class Scroll:
    clicks: int  # positive = scroll up, negative = scroll down


@dataclass(frozen=True)
class HScroll:
    clicks: int  # positive = scroll right, negative = scroll left


@dataclass(frozen=True)
class Adjust:
    """One step of the three-finger gesture: +1 = zoom in / volume up."""

    direction: int


@dataclass(frozen=True)
class Swipe:
    direction: str  # "next", "previous", "up" or "down"


@dataclass(frozen=True)
class PauseChanged:
    paused: bool


@dataclass(frozen=True)
class MenuCommand:
    """An entry of a gesture menu was held long enough."""

    menu: str  # "window" or "nav"
    command: str  # one of config.MENU_COMMANDS


Action = (
    MoveCursor | Click | MouseDown | MouseUp | Scroll | HScroll | Adjust | Swipe | PauseChanged | MenuCommand
)


@dataclass(frozen=True)
class MenuState:
    """An open gesture menu, for the overlay."""

    menu: str  # "window" or "nav"
    anchor: tuple[float, float]  # where the menu opened (frame coordinates)
    offset: tuple[float, float]  # hand position relative to the anchor
    choice: str | None = None  # "left", "right", "up", "down" or None (centre)
    command: str = "none"
    progress: float = 0.0  # 0..1 while an entry is held
    danger: bool = False  # the chosen entry closes something
    done: bool = False  # the chosen entry just ran; back to the centre to re-arm


@dataclass(frozen=True)
class GestureSnapshot:
    """What the engine currently sees, for the on-screen overlay."""

    hand_visible: bool = False
    pose: Pose = Pose.NONE
    fingers: tuple[bool, bool, bool, bool, bool] = (False, False, False, False, False)
    pinch_ratio: float = float("inf")
    pinching: str | None = None
    dragging: bool = False
    cursor_frozen: bool = False
    paused: bool = False
    pause_progress: float = 0.0  # 0..1 while a fist is being held
    dwell_progress: float = 0.0  # 0..1 while the pointing finger holds still
    menu: MenuState | None = None


def classify_pose(fingers: lm.FingerStates, index_reach: float, min_reach: float) -> Pose:
    """Turn finger states into a pose. The thumb is ignored on purpose."""
    index, middle, ring, pinky = fingers.long_fingers
    if index and middle and ring and pinky:
        return Pose.PALM
    if index and middle and not ring and not pinky:
        return Pose.SCROLL
    if index and middle and ring and not pinky:
        return Pose.THREE
    if index and not middle and not ring and not pinky:
        return Pose.POINT
    if index and not middle and not ring and pinky:
        return Pose.ROCK
    if not index and not middle and not ring and pinky:
        return Pose.PINKY
    if not (index or middle or ring or pinky) and index_reach < min_reach:
        return Pose.FIST
    return Pose.NONE


class GestureEngine:
    # Per-hand state, (re)initialised by _reset_tracking / _reset_interaction.
    _pose: Pose
    _candidate: Pose
    _candidate_count: int
    _fist_start: float | None
    _fist_fired: bool
    _last_t: float | None
    _pinch_button: str | None
    _pinch_start_t: float
    _pinch_frames: int
    _dragging: bool
    _scroll_ref: tuple[float, float] | None
    _scroll_last: tuple[float, float] | None
    _scroll_accum: list[float]
    _swipe_history: deque[tuple[float, float, float]]
    _cursor_reset: bool
    _three_ref: float | None
    _dwell_anchor: tuple[float, float] | None
    _dwell_start: float
    _dwell_fired: bool
    _three_next_t: float
    _menu: str | None
    _menu_anchor: tuple[float, float]
    _menu_choice: str | None
    _menu_choice_t: float
    _menu_done: bool

    def __init__(self, config: Config | None = None) -> None:
        self.config = (config or Config()).validate()
        self._paused = self.config.start_paused
        self._reset_tracking()
        self._last_click_t = float("-inf")
        self._swipe_ready_t = float("-inf")
        self._last_seen_t: float | None = None
        self._snapshot = GestureSnapshot(paused=self._paused)

    # --- Public API --------------------------------------------------------

    @property
    def paused(self) -> bool:
        return self._paused

    @property
    def snapshot(self) -> GestureSnapshot:
        return self._snapshot

    def set_paused(self, paused: bool) -> list[Action]:
        """Pause or resume. Releases any drag in progress."""
        if paused == self._paused:
            return []
        actions: list[Action] = []
        if self._dragging:
            actions.append(MouseUp("left"))
        self._paused = paused
        # Keep the pose and the fist timer, so a fist that is still held
        # doesn't toggle the pause again right away.
        self._reset_interaction()
        actions.append(PauseChanged(paused))
        self._snapshot = GestureSnapshot(paused=self._paused)
        return actions

    def toggle_pause(self) -> list[Action]:
        return self.set_paused(not self._paused)

    def update(
        self,
        hand: lm.Landmarks | None,
        t: float,
        aspect: float = 4.0 / 3.0,
    ) -> list[Action]:
        """Process one frame. ``hand`` is None when no hand was detected."""
        if hand is None:
            return self._on_no_hand(t)

        lm.validate(hand)
        cfg = self.config
        if cfg.min_hand_size > 0 and lm.hand_size(hand, aspect) < cfg.min_hand_size:
            # Too far away to be the user's hand.
            return self._on_no_hand(t)
        self._last_seen_t = t
        dt = 0.0 if self._last_t is None else max(0.0, t - self._last_t)
        self._last_t = t

        fingers = lm.finger_states(hand, cfg.finger_extend_ratio, aspect)
        reach_index = lm.index_reach(hand, aspect)
        raw_pose = classify_pose(fingers, reach_index, cfg.pinch_min_index_reach)
        pose = self._stabilize(raw_pose)

        actions: list[Action] = []
        actions += self._update_pause_gesture(pose, t)

        pinch_ratio = lm.normalized_distance(hand, lm.THUMB_TIP, lm.INDEX_TIP, aspect)
        if self._paused:
            self._snapshot = GestureSnapshot(
                hand_visible=True,
                pose=pose,
                fingers=fingers.as_tuple(),
                pinch_ratio=pinch_ratio,
                paused=True,
                pause_progress=self._pause_progress(t),
            )
            return actions

        actions += self._update_pinch(hand, pose, t, aspect, pinch_ratio)
        actions += self._update_scroll(hand, pose, dt)
        actions += self._update_three(hand, pose, t)
        actions += self._update_swipe(hand, pose, t)
        menu_actions, menu_state = self._update_menu(hand, pose, t)
        actions += menu_actions

        cursor_frozen = not self._dragging and (
            self._pinch_button is not None
            or (pose == Pose.POINT and pinch_ratio < cfg.cursor_freeze_threshold)
        )
        if self._dragging:
            x, y = lm.midpoint(hand[lm.THUMB_TIP], hand[lm.INDEX_TIP])
            actions.append(MoveCursor(x, y, reset=self._cursor_reset))
            self._cursor_reset = False
        elif pose == Pose.POINT and not cursor_frozen:
            tip = hand[lm.INDEX_TIP]
            actions.append(MoveCursor(tip[0], tip[1], reset=self._cursor_reset))
            self._cursor_reset = False
        else:
            # The cursor isn't following the hand this frame (pinch, scroll,
            # swipe, ...). The next move starts fresh, so the hand movement made
            # in between is not replayed: in relative mode the cursor would
            # otherwise jump by however far the hand moved while scrolling.
            self._cursor_reset = True

        dwell_progress = 0.0
        if cfg.dwell_click_enabled and pose == Pose.POINT and not cursor_frozen and not self._dragging:
            dwell_actions, dwell_progress = self._update_dwell(hand, t, aspect)
            actions += dwell_actions
        else:
            self._dwell_anchor = None

        self._snapshot = GestureSnapshot(
            hand_visible=True,
            pose=pose,
            fingers=fingers.as_tuple(),
            pinch_ratio=pinch_ratio,
            pinching=self._pinch_button,
            dragging=self._dragging,
            cursor_frozen=cursor_frozen,
            paused=False,
            pause_progress=self._pause_progress(t),
            dwell_progress=dwell_progress,
            menu=menu_state,
        )
        return actions

    # --- Internals ---------------------------------------------------------

    def _reset_tracking(self) -> None:
        """Forget everything about the current hand."""
        self._pose = Pose.NONE
        self._candidate = Pose.NONE
        self._candidate_count = 0
        self._fist_start = None
        self._fist_fired = False
        self._last_t = None
        self._reset_interaction()

    def _reset_interaction(self) -> None:
        """Cancel pinch, drag, scroll and swipe in progress."""
        self._pinch_button = None
        self._pinch_start_t = 0.0
        self._pinch_frames = 0
        self._dragging = False
        self._scroll_ref = None
        self._scroll_last = None
        self._scroll_accum = [0.0, 0.0]
        self._swipe_history = deque()
        self._three_ref = None
        self._three_next_t = 0.0
        self._dwell_anchor = None
        self._dwell_start = 0.0
        self._dwell_fired = False
        self._cursor_reset = True
        self._menu = None
        self._menu_anchor = (0.0, 0.0)
        self._menu_choice = None
        self._menu_choice_t = 0.0
        self._menu_done = False

    def _on_no_hand(self, t: float) -> list[Action]:
        grace = self.config.hand_lost_grace_seconds
        if self._last_seen_t is not None and t - self._last_seen_t < grace:
            # Short dropout: keep the current state (and any drag) alive.
            return []
        actions: list[Action] = []
        if self._dragging:
            actions.append(MouseUp("left"))
        self._reset_tracking()
        self._last_seen_t = None
        self._snapshot = GestureSnapshot(paused=self._paused)
        return actions

    def _stabilize(self, raw: Pose) -> Pose:
        if raw == self._candidate:
            self._candidate_count += 1
        else:
            self._candidate = raw
            self._candidate_count = 1
        if self._candidate_count >= self.config.pose_stable_frames:
            self._pose = raw
        return self._pose

    def _pause_progress(self, t: float) -> float:
        if self._fist_start is None or self._fist_fired:
            return 0.0
        return min(1.0, (t - self._fist_start) / self.config.pause_hold_seconds)

    def _update_pause_gesture(self, pose: Pose, t: float) -> list[Action]:
        cfg = self.config
        if not cfg.pause_gesture_enabled or self._pinch_button is not None or self._dragging:
            self._fist_start = None
            return []
        if pose != Pose.FIST:
            self._fist_start = None
            self._fist_fired = False
            return []
        if self._fist_start is None:
            self._fist_start = t
            return []
        if not self._fist_fired and t - self._fist_start >= cfg.pause_hold_seconds:
            self._fist_fired = True
            return self.set_paused(not self._paused)
        return []

    def _update_pinch(
        self,
        hand: lm.Landmarks,
        pose: Pose,
        t: float,
        aspect: float,
        index_ratio: float,
    ) -> list[Action]:
        cfg = self.config
        actions: list[Action] = []
        index_reach = lm.index_reach(hand, aspect)
        middle_reach = _finger_reach(hand, lm.MIDDLE_MCP, lm.MIDDLE_TIP, aspect)
        middle_ratio = lm.normalized_distance(hand, lm.THUMB_TIP, lm.MIDDLE_TIP, aspect)

        if self._pinch_button is None:
            if pose in (Pose.SCROLL, Pose.PALM, Pose.ROCK, Pose.PINKY):
                return actions
            if not (cfg.click_enabled or cfg.drag_enabled):
                return actions
            if index_ratio < cfg.pinch_threshold and index_reach >= cfg.pinch_min_index_reach:
                self._start_pinch("left", t)
            elif (
                cfg.right_click_enabled
                and middle_ratio < cfg.pinch_threshold
                and index_ratio > cfg.pinch_release_threshold
                and middle_reach >= cfg.pinch_min_index_reach
            ):
                self._start_pinch("right", t)
            return actions

        button = self._pinch_button
        ratio = index_ratio if button == "left" else middle_ratio
        reach = index_reach if button == "left" else middle_reach

        if ratio > cfg.pinch_release_threshold:
            # Fingers separated: this is a deliberate release.
            if self._dragging:
                actions.append(MouseUp("left"))
                self._dragging = False
            elif (
                cfg.click_enabled
                and reach >= cfg.pinch_min_index_reach
                and self._pinch_frames >= cfg.pinch_min_frames
                and t - self._last_click_t >= cfg.click_cooldown_seconds
            ):
                actions.append(Click(button))
                self._last_click_t = t
            self._end_pinch()
            return actions

        self._pinch_frames += 1
        if reach < cfg.pinch_min_index_reach:
            # The hand curled into a fist: cancel without clicking.
            if self._dragging:
                actions.append(MouseUp("left"))
                self._dragging = False
            self._end_pinch()
        elif (
            button == "left"
            and cfg.drag_enabled
            and not self._dragging
            and self._pinch_frames >= cfg.pinch_min_frames
            and t - self._pinch_start_t >= cfg.drag_hold_seconds
        ):
            actions.append(MouseDown("left"))
            self._dragging = True
        return actions

    def _start_pinch(self, button: str, t: float) -> None:
        self._pinch_button = button
        self._pinch_start_t = t
        self._pinch_frames = 1

    def _end_pinch(self) -> None:
        self._pinch_button = None
        self._pinch_frames = 0

    def _update_scroll(self, hand: lm.Landmarks, pose: Pose, dt: float) -> list[Action]:
        cfg = self.config
        if not cfg.scroll_enabled or pose != Pose.SCROLL or self._pinch_button is not None or self._dragging:
            self._scroll_ref = None
            self._scroll_last = None
            self._scroll_accum = [0.0, 0.0]
            return []

        x, y = lm.midpoint(hand[lm.INDEX_TIP], hand[lm.MIDDLE_TIP])
        if self._scroll_ref is None or self._scroll_last is None:
            self._scroll_ref = (x, y)
            self._scroll_last = (x, y)
            self._scroll_accum = [0.0, 0.0]
            return []

        # Positive = up / right, in "frame units" (fraction of the frame size).
        if cfg.scroll_mode == "joystick":
            # The offset from where the pose started sets the scroll speed.
            offset = (x - self._scroll_ref[0], self._scroll_ref[1] - y)
        else:
            # "drag": the page follows the hand, like a touch screen.
            offset = (self._scroll_last[0] - x, y - self._scroll_last[1])
        self._scroll_last = (x, y)

        # Scroll along the dominant axis only, so a slightly diagonal hand
        # doesn't scroll both ways at once.
        axis = 1
        if cfg.horizontal_scroll_enabled and abs(offset[0]) > abs(offset[1]):
            axis = 0
        amount = offset[axis]
        if cfg.scroll_mode == "joystick":
            excess = abs(amount) - cfg.scroll_deadzone
            if excess > 0:
                direction = 1.0 if amount > 0 else -1.0
                self._scroll_accum[axis] += direction * cfg.scroll_speed * excess * dt
        else:
            self._scroll_accum[axis] += amount * cfg.scroll_drag_gain

        clicks = int(self._scroll_accum[axis])
        if clicks == 0:
            return []
        self._scroll_accum[axis] -= clicks
        if cfg.invert_scroll:
            clicks = -clicks
        return [Scroll(clicks) if axis == 1 else HScroll(clicks)]

    def _update_dwell(self, hand: lm.Landmarks, t: float, aspect: float) -> tuple[list[Action], float]:
        """Click when the fingertip stays inside a small circle for long enough."""
        cfg = self.config
        tip = (hand[lm.INDEX_TIP][0], hand[lm.INDEX_TIP][1])
        anchor = self._dwell_anchor
        if anchor is None or lm.distance((*anchor, 0.0), (*tip, 0.0), aspect) > cfg.dwell_radius:
            # Moved: start a new dwell here. A click is only possible again after moving.
            self._dwell_anchor = tip
            self._dwell_start = t
            self._dwell_fired = False
            return [], 0.0
        if self._dwell_fired:
            return [], 0.0
        progress = min(1.0, (t - self._dwell_start) / cfg.dwell_seconds)
        if progress >= 1.0 and t - self._last_click_t >= cfg.click_cooldown_seconds:
            self._dwell_fired = True
            self._last_click_t = t
            return [Click("left")], 0.0
        return [], progress

    def _update_three(self, hand: lm.Landmarks, pose: Pose, t: float) -> list[Action]:
        cfg = self.config
        if not cfg.three_finger_enabled or pose != Pose.THREE or self._pinch_button is not None:
            self._three_ref = None
            return []

        y = (hand[lm.INDEX_TIP][1] + hand[lm.MIDDLE_TIP][1] + hand[lm.RING_TIP][1]) / 3.0
        if self._three_ref is None:
            self._three_ref = y
            self._three_next_t = t
            return []

        offset = self._three_ref - y  # positive when the hand is raised
        if abs(offset) < cfg.three_finger_deadzone or t < self._three_next_t:
            return []
        self._three_next_t = t + cfg.three_finger_repeat_seconds
        return [Adjust(1 if offset > 0 else -1)]

    def _update_swipe(self, hand: lm.Landmarks, pose: Pose, t: float) -> list[Action]:
        cfg = self.config
        if not cfg.swipe_enabled or pose != Pose.PALM or self._pinch_button is not None:
            self._swipe_history.clear()
            return []

        cx, cy = lm.palm_center(hand)
        history = self._swipe_history
        history.append((t, cx, cy))
        while history and t - history[0][0] > cfg.swipe_window_seconds:
            history.popleft()
        if t < self._swipe_ready_t or len(history) < 2:
            return []

        _, x0, y0 = history[0]
        dx, dy = cx - x0, cy - y0
        if abs(dx) >= cfg.swipe_distance and abs(dx) > 2.0 * abs(dy):
            direction = "next" if dx > 0 else "previous"
            if cfg.swipe_invert:
                direction = "previous" if direction == "next" else "next"
            self._swipe_ready_t = t + cfg.swipe_cooldown_seconds
            history.clear()
            return [Swipe(direction)]
        if cfg.swipe_vertical_enabled and abs(dy) >= cfg.swipe_distance and abs(dy) > 2.0 * abs(dx):
            self._swipe_ready_t = t + cfg.swipe_cooldown_seconds
            history.clear()
            return [Swipe("up" if dy < 0 else "down")]
        return []

    def _update_menu(self, hand: lm.Landmarks, pose: Pose, t: float) -> tuple[list[Action], MenuState | None]:
        """Window and navigation menus: pick an entry by moving, run it by holding."""
        cfg = self.config
        menu = MENU_POSES.get(pose)
        if not cfg.menu_enabled or menu is None or self._pinch_button is not None or self._dragging:
            self._menu = None
            return [], None

        cx, cy = lm.palm_center(hand)
        if self._menu != menu:
            # The menu opens where the hand is now.
            self._menu = menu
            self._menu_anchor = (cx, cy)
            self._menu_choice = None
            self._menu_done = False
        ax, ay = self._menu_anchor
        dx, dy = cx - ax, cy - ay

        choice: str | None = None
        horizontal = ("right" if dx > 0 else "left") if abs(dx) >= abs(dy) else None
        if max(abs(dx), abs(dy)) >= cfg.menu_select_distance:
            choice = horizontal or ("down" if dy > 0 else "up")
        elif max(abs(dx), abs(dy)) < cfg.menu_select_distance / 2:
            # Back in the centre: the next entry may run again.
            self._menu_done = False

        if choice != self._menu_choice:
            self._menu_choice = choice
            self._menu_choice_t = t
        command = menu_command(cfg, menu, choice) if choice else "none"
        danger = command in DANGEROUS_COMMANDS

        def state(progress: float = 0.0) -> MenuState:
            return MenuState(menu, (ax, ay), (dx, dy), choice, command, progress, danger, self._menu_done)

        if choice is None or command == "none" or self._menu_done:
            return [], state()
        hold = cfg.menu_danger_seconds if danger else cfg.menu_confirm_seconds
        progress = min(1.0, (t - self._menu_choice_t) / hold)
        if progress < 1.0:
            return [], state(progress)
        self._menu_done = True
        return [MenuCommand(menu, command)], state(1.0)


def _finger_reach(hand: lm.Landmarks, mcp: int, tip: int, aspect: float) -> float:
    wrist = hand[lm.WRIST]
    knuckle = max(lm.distance(wrist, hand[mcp], aspect), 1e-6)
    return lm.distance(wrist, hand[tip], aspect) / knuckle
