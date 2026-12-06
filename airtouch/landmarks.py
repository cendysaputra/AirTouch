"""Hand landmark indices and geometry helpers.

MediaPipe returns 21 landmarks per hand with ``x`` and ``y`` normalised to the
image width and height (0..1, origin at the top left) and a relative ``z``.
All helpers here take a sequence of ``(x, y, z)`` tuples and an ``aspect``
(image width / height) so that distances are measured in the same unit on
both axes.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

Point = tuple[float, float, float]
Landmarks = Sequence[Point]

WRIST = 0
THUMB_CMC, THUMB_MCP, THUMB_IP, THUMB_TIP = 1, 2, 3, 4
INDEX_MCP, INDEX_PIP, INDEX_DIP, INDEX_TIP = 5, 6, 7, 8
MIDDLE_MCP, MIDDLE_PIP, MIDDLE_DIP, MIDDLE_TIP = 9, 10, 11, 12
RING_MCP, RING_PIP, RING_DIP, RING_TIP = 13, 14, 15, 16
PINKY_MCP, PINKY_PIP, PINKY_DIP, PINKY_TIP = 17, 18, 19, 20

NUM_LANDMARKS = 21

# (mcp, pip, tip) for the four long fingers.
FINGERS = {
    "index": (INDEX_MCP, INDEX_PIP, INDEX_TIP),
    "middle": (MIDDLE_MCP, MIDDLE_PIP, MIDDLE_TIP),
    "ring": (RING_MCP, RING_PIP, RING_TIP),
    "pinky": (PINKY_MCP, PINKY_PIP, PINKY_TIP),
}

HAND_CONNECTIONS = (
    (WRIST, THUMB_CMC),
    (THUMB_CMC, THUMB_MCP),
    (THUMB_MCP, THUMB_IP),
    (THUMB_IP, THUMB_TIP),
    (WRIST, INDEX_MCP),
    (INDEX_MCP, INDEX_PIP),
    (INDEX_PIP, INDEX_DIP),
    (INDEX_DIP, INDEX_TIP),
    (INDEX_MCP, MIDDLE_MCP),
    (MIDDLE_MCP, MIDDLE_PIP),
    (MIDDLE_PIP, MIDDLE_DIP),
    (MIDDLE_DIP, MIDDLE_TIP),
    (MIDDLE_MCP, RING_MCP),
    (RING_MCP, RING_PIP),
    (RING_PIP, RING_DIP),
    (RING_DIP, RING_TIP),
    (RING_MCP, PINKY_MCP),
    (WRIST, PINKY_MCP),
    (PINKY_MCP, PINKY_PIP),
    (PINKY_PIP, PINKY_DIP),
    (PINKY_DIP, PINKY_TIP),
)


@dataclass(frozen=True)
class FingerStates:
    thumb: bool
    index: bool
    middle: bool
    ring: bool
    pinky: bool

    def as_tuple(self) -> tuple[bool, bool, bool, bool, bool]:
        return (self.thumb, self.index, self.middle, self.ring, self.pinky)

    @property
    def long_fingers(self) -> tuple[bool, bool, bool, bool]:
        return (self.index, self.middle, self.ring, self.pinky)


def validate(landmarks: Landmarks) -> None:
    if len(landmarks) != NUM_LANDMARKS:
        raise ValueError(f"Expected {NUM_LANDMARKS} landmarks, got {len(landmarks)}")


def distance(a: Point, b: Point, aspect: float = 1.0) -> float:
    """2D distance in units of image height."""
    return math.hypot((a[0] - b[0]) * aspect, a[1] - b[1])


def hand_size(landmarks: Landmarks, aspect: float = 1.0) -> float:
    """Wrist to middle-finger knuckle: a stable scale that ignores finger pose."""
    return max(distance(landmarks[WRIST], landmarks[MIDDLE_MCP], aspect), 1e-6)


def normalized_distance(landmarks: Landmarks, a: int, b: int, aspect: float = 1.0) -> float:
    """Distance between two landmarks measured in hand sizes."""
    return distance(landmarks[a], landmarks[b], aspect) / hand_size(landmarks, aspect)


def is_finger_extended(landmarks: Landmarks, finger: str, ratio: float, aspect: float = 1.0) -> bool:
    """A long finger is extended when its tip is clearly further from the wrist than its middle joint."""
    _, pip, tip = FINGERS[finger]
    wrist = landmarks[WRIST]
    tip_dist = distance(wrist, landmarks[tip], aspect)
    pip_dist = distance(wrist, landmarks[pip], aspect)
    return tip_dist > pip_dist * ratio


def is_thumb_extended(landmarks: Landmarks, aspect: float = 1.0) -> bool:
    """The thumb is out when its tip is further from the pinky knuckle than its IP joint."""
    pinky_mcp = landmarks[PINKY_MCP]
    tip_dist = distance(landmarks[THUMB_TIP], pinky_mcp, aspect)
    ip_dist = distance(landmarks[THUMB_IP], pinky_mcp, aspect)
    return tip_dist > ip_dist * 1.05


def finger_states(landmarks: Landmarks, ratio: float, aspect: float = 1.0) -> FingerStates:
    validate(landmarks)
    return FingerStates(
        thumb=is_thumb_extended(landmarks, aspect),
        index=is_finger_extended(landmarks, "index", ratio, aspect),
        middle=is_finger_extended(landmarks, "middle", ratio, aspect),
        ring=is_finger_extended(landmarks, "ring", ratio, aspect),
        pinky=is_finger_extended(landmarks, "pinky", ratio, aspect),
    )


def index_reach(landmarks: Landmarks, aspect: float = 1.0) -> float:
    """How far the index tip is from the wrist, relative to the index knuckle.

    About 1.0 or less when the finger is curled into a fist, clearly above 1.0
    when the finger is out (including a pinch).
    """
    wrist = landmarks[WRIST]
    knuckle = max(distance(wrist, landmarks[INDEX_MCP], aspect), 1e-6)
    return distance(wrist, landmarks[INDEX_TIP], aspect) / knuckle


def palm_center(landmarks: Landmarks) -> tuple[float, float]:
    """Average of the wrist and the four knuckles, in normalised image coordinates."""
    ids = (WRIST, INDEX_MCP, MIDDLE_MCP, RING_MCP, PINKY_MCP)
    x = sum(landmarks[i][0] for i in ids) / len(ids)
    y = sum(landmarks[i][1] for i in ids) / len(ids)
    return x, y


def midpoint(a: Point, b: Point) -> tuple[float, float]:
    return (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
