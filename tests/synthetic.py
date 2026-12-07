"""Build synthetic 21-point hands for tests.

The hand is upright with the palm facing the camera: the wrist sits at the
bottom and fingers point up (smaller ``y``). Coordinates are normalised image
coordinates, like MediaPipe's output, and tests use ``aspect=1.0``.
"""

from __future__ import annotations

Point = tuple[float, float, float]

# Knuckle x positions for index, middle, ring, pinky relative to the wrist.
_FINGER_X = {"index": -0.08, "middle": -0.027, "ring": 0.027, "pinky": 0.08}


def make_hand(
    index: bool = False,
    middle: bool = False,
    ring: bool = False,
    pinky: bool = False,
    thumb: bool = False,
    pinch: str = "",
    cx: float = 0.5,
    cy: float = 0.8,
    scale: float = 1.0,
) -> list[Point]:
    """Return 21 landmarks.

    ``pinch`` can be ``"index"`` or ``"middle"``: the thumb tip is then placed
    on that fingertip (the finger stays out, like a real pinch).
    """
    s = scale
    pts: list[Point] = [(0.0, 0.0, 0.0)] * 21
    pts[0] = (cx, cy, 0.0)  # wrist

    finger_ids = {
        "index": (5, 6, 7, 8),
        "middle": (9, 10, 11, 12),
        "ring": (13, 14, 15, 16),
        "pinky": (17, 18, 19, 20),
    }
    states = {"index": index, "middle": middle, "ring": ring, "pinky": pinky}
    for name, (mcp, pip, dip, tip) in finger_ids.items():
        x = cx + _FINGER_X[name] * s
        pts[mcp] = (x, cy - 0.20 * s, 0.0)
        if states[name] or pinch == name:
            # Extended: joints keep going up, away from the wrist.
            pts[pip] = (x, cy - 0.28 * s, 0.0)
            pts[dip] = (x, cy - 0.33 * s, 0.0)
            pts[tip] = (x, cy - 0.38 * s, 0.0)
        else:
            # Folded: the finger curls back down toward the palm.
            pts[pip] = (x, cy - 0.26 * s, 0.0)
            pts[dip] = (x, cy - 0.20 * s, 0.0)
            pts[tip] = (x, cy - 0.16 * s, 0.0)

    # Thumb on the index side (smaller x).
    pts[1] = (cx - 0.05 * s, cy - 0.04 * s, 0.0)
    pts[2] = (cx - 0.09 * s, cy - 0.08 * s, 0.0)
    pts[3] = (cx - 0.14 * s, cy - 0.11 * s, 0.0)
    if pinch:
        target = pts[8] if pinch == "index" else pts[12]
        pts[4] = (target[0] + 0.005 * s, target[1] + 0.005 * s, 0.0)
        pts[3] = (target[0] - 0.03 * s, target[1] + 0.06 * s, 0.0)
    elif thumb:
        pts[4] = (cx - 0.19 * s, cy - 0.15 * s, 0.0)
    else:
        # Tucked across the palm.
        pts[4] = (cx - 0.02 * s, cy - 0.12 * s, 0.0)
    return pts


def point(**kw) -> list[Point]:
    return make_hand(index=True, **kw)


def two_fingers(**kw) -> list[Point]:
    return make_hand(index=True, middle=True, **kw)


def three_fingers(**kw) -> list[Point]:
    return make_hand(index=True, middle=True, ring=True, **kw)


def palm(**kw) -> list[Point]:
    return make_hand(index=True, middle=True, ring=True, pinky=True, thumb=True, **kw)


def fist(**kw) -> list[Point]:
    return make_hand(**kw)


def pinch_index(**kw) -> list[Point]:
    return make_hand(pinch="index", **kw)


def pinch_middle(**kw) -> list[Point]:
    return make_hand(pinch="middle", **kw)


def rock(**kw) -> list[Point]:
    """Index and pinky up: opens the window menu."""
    return make_hand(index=True, pinky=True, **kw)


def pinky(**kw) -> list[Point]:
    """Pinky up, with the thumb out like a "call me" hand: opens the navigation menu."""
    return make_hand(pinky=True, thumb=True, **kw)
