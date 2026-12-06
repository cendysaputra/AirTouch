import random
import statistics

import pytest

from airtouch.filters import CursorMapper, OneEuroFilter


def test_first_value_passes_through():
    f = OneEuroFilter(min_cutoff=1.0, beta=0.0)
    assert f(0.42, 0.0) == 0.42


def test_reduces_jitter_on_a_still_hand():
    rng = random.Random(7)
    f = OneEuroFilter(min_cutoff=1.0, beta=8.0)
    raw, smooth = [], []
    for i in range(300):
        x = 0.5 + rng.gauss(0.0, 0.004)
        raw.append(x)
        smooth.append(f(x, i / 30.0))
    tail = slice(60, None)
    assert statistics.pstdev(smooth[tail]) < statistics.pstdev(raw[tail]) * 0.4


def test_tracks_steady_motion_with_little_lag():
    f = OneEuroFilter(min_cutoff=1.0, beta=8.0)
    out = 0.0
    for i in range(60):
        t = i / 30.0
        out = f(0.8 * t, t)  # moving at 0.8 units per second
    final = 0.8 * (59 / 30.0)
    assert out == pytest.approx(final, abs=0.03)


def test_same_timestamp_keeps_previous_value():
    f = OneEuroFilter()
    f(0.1, 1.0)
    assert f(0.9, 1.0) == pytest.approx(0.1)


def test_reset():
    f = OneEuroFilter()
    f(0.1, 0.0)
    f.reset()
    assert f(0.9, 0.1) == 0.9


def test_invalid_parameters():
    with pytest.raises(ValueError):
        OneEuroFilter(min_cutoff=0)
    with pytest.raises(ValueError):
        OneEuroFilter(beta=-1)


def make_mapper(**kw):
    params = dict(margin=0.2, min_cutoff=1.0, beta=0.0, deadzone_px=0)
    params.update(kw)
    return CursorMapper(1920, 1080, **params)


def test_active_region_maps_to_full_screen():
    m = make_mapper()
    assert m.active_region == pytest.approx((0.2, 0.2, 0.8, 0.8))
    assert m.region_to_unit(0.2, 0.2) == pytest.approx((0.0, 0.0))
    assert m.region_to_unit(0.8, 0.8) == pytest.approx((1.0, 1.0))
    assert m.region_to_unit(0.5, 0.5) == pytest.approx((0.5, 0.5))


def test_region_can_shift_up():
    m = make_mapper(shift_y=-0.1)
    assert m.active_region == pytest.approx((0.2, 0.1, 0.8, 0.7))
    assert m.region_to_unit(0.5, 0.7) == pytest.approx((0.5, 1.0))
    # The shift is limited to the margin so the region stays inside the frame.
    assert make_mapper(shift_y=-0.3).active_region == pytest.approx((0.2, 0.0, 0.8, 0.6))


def test_points_outside_region_are_clamped_away_from_corners():
    m = make_mapper()
    assert m.map(0.0, 0.0, 0.0) == (1, 1)
    m.reset()
    assert m.map(1.0, 1.0, 0.0) == (1918, 1078)


def test_center_maps_to_screen_center():
    m = make_mapper()
    x, y = m.map(0.5, 0.5, 0.0)
    assert x == pytest.approx(960, abs=1)
    assert y == pytest.approx(540, abs=1)


def test_deadzone_ignores_tiny_moves():
    m = make_mapper(deadzone_px=3, min_cutoff=1000.0)
    first = m.map(0.5, 0.5, 0.0)
    tiny = 2.0 / 1920 * 0.6  # about 2 pixels
    assert m.map(0.5 + tiny, 0.5, 0.1) == first
    moved = m.map(0.6, 0.5, 0.2)
    assert moved != first


def test_reset_jumps_without_smoothing():
    m = make_mapper(min_cutoff=0.1)
    m.map(0.2, 0.2, 0.0)
    m.map(0.8, 0.8, 0.033)  # heavily smoothed, still far from the target
    assert m.map(0.8, 0.8, 0.066, reset=True) == (1918, 1078)


def test_invalid_mapper_parameters():
    with pytest.raises(ValueError):
        CursorMapper(1, 1)
    with pytest.raises(ValueError):
        CursorMapper(800, 600, margin=0.6)


def _relative(**kw):
    from airtouch.filters import RelativeCursorMapper

    params = {"margin": 0.0, "min_cutoff": 1000.0, "beta": 0.0, "deadzone_px": 0, "gain": 1.0}
    params.update(kw)
    return RelativeCursorMapper(1001, 801, **params)


def test_relative_mapper_starts_at_screen_centre_and_ignores_first_position():
    mapper = _relative()
    assert mapper.map(0.9, 0.1, 0.0) == (500, 400)


def test_relative_mapper_moves_by_delta():
    mapper = _relative()
    mapper.map(0.5, 0.5, 0.0)
    x, y = mapper.map(0.6, 0.4, 1.0)
    assert x == pytest.approx(600, abs=2)
    assert y == pytest.approx(320, abs=2)


def test_relative_mapper_reset_keeps_cursor_in_place():
    mapper = _relative()
    mapper.map(0.5, 0.5, 0.0)
    moved = mapper.map(0.7, 0.5, 1.0)
    # The hand reappears far away: the cursor must not jump.
    assert mapper.map(0.1, 0.9, 2.0, reset=True) == moved


def test_relative_mapper_gain_scales_movement():
    slow, fast = _relative(gain=1.0), _relative(gain=2.0)
    for m in (slow, fast):
        m.map(0.5, 0.5, 0.0)
    assert fast.map(0.6, 0.5, 1.0)[0] - 500 == pytest.approx(2 * (slow.map(0.6, 0.5, 1.0)[0] - 500), abs=2)


def test_relative_mapper_clamps_to_screen_and_avoids_corners():
    mapper = _relative(gain=10.0)
    mapper.map(0.5, 0.5, 0.0)
    assert mapper.map(0.0, 0.0, 1.0) == (1, 1)
    assert mapper.map(1.0, 1.0, 2.0) == (999, 799)


def test_relative_mapper_set_position():
    mapper = _relative()
    mapper.set_position(100, 200)
    assert mapper.map(0.5, 0.5, 0.0) == (100, 200)


def test_relative_mapper_rejects_bad_gain():
    with pytest.raises(ValueError):
        _relative(gain=0)
