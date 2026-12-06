import math

import pytest

from airtouch import landmarks as lm
from tests import synthetic as syn


def test_distance_uses_aspect_ratio():
    a, b = (0.0, 0.0, 0.0), (0.3, 0.4, 0.0)
    assert lm.distance(a, b) == pytest.approx(0.5)
    assert lm.distance(a, b, aspect=2.0) == pytest.approx(math.hypot(0.6, 0.4))


def test_hand_size_is_wrist_to_middle_knuckle():
    hand = syn.point(scale=1.0)
    assert lm.hand_size(hand) == pytest.approx(lm.distance(hand[lm.WRIST], hand[lm.MIDDLE_MCP]))


def test_normalized_distance_does_not_depend_on_scale():
    near = syn.pinch_index(scale=1.5)
    far = syn.pinch_index(scale=0.6)
    assert lm.normalized_distance(near, lm.THUMB_TIP, lm.INDEX_TIP) == pytest.approx(
        lm.normalized_distance(far, lm.THUMB_TIP, lm.INDEX_TIP)
    )


def test_finger_states_for_poses():
    assert lm.finger_states(syn.point(), 1.15).long_fingers == (True, False, False, False)
    assert lm.finger_states(syn.two_fingers(), 1.15).long_fingers == (True, True, False, False)
    assert lm.finger_states(syn.palm(), 1.15).as_tuple() == (True, True, True, True, True)
    assert lm.finger_states(syn.fist(), 1.15).as_tuple() == (False,) * 5


def test_finger_states_survive_rotation():
    """Distances don't care how the hand is turned."""

    def rotate(hand, degrees):
        a = math.radians(degrees)
        cx, cy = hand[lm.WRIST][0], hand[lm.WRIST][1]
        out = []
        for x, y, z in hand:
            dx, dy = x - cx, y - cy
            rx = cx + dx * math.cos(a) - dy * math.sin(a)
            ry = cy + dx * math.sin(a) + dy * math.cos(a)
            out.append((rx, ry, z))
        return out

    for degrees in (-60, -30, 30, 60, 90):
        states = lm.finger_states(rotate(syn.point(), degrees), 1.15)
        assert states.long_fingers == (True, False, False, False)


def test_index_reach_separates_fist_from_pinch():
    assert lm.index_reach(syn.fist()) < 1.2
    assert lm.index_reach(syn.pinch_index()) > 1.2


def test_palm_center_and_midpoint():
    hand = syn.palm(cx=0.4, cy=0.7)
    x, y = lm.palm_center(hand)
    assert x == pytest.approx(0.4, abs=0.01)
    assert 0.5 < y < 0.7
    assert lm.midpoint((0.0, 0.0, 0.0), (1.0, 0.5, 0.0)) == (0.5, 0.25)


def test_validate_rejects_wrong_count():
    with pytest.raises(ValueError):
        lm.validate([(0.0, 0.0, 0.0)] * 20)


def test_skeleton_uses_every_landmark():
    used = {i for pair in lm.HAND_CONNECTIONS for i in pair}
    assert used == set(range(lm.NUM_LANDMARKS))
