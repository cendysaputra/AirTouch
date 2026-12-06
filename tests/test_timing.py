import pytest

from airtouch.timing import FpsCounter, FrameLimiter


class FakeClock:
    def __init__(self) -> None:
        self.t = 0.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.t += seconds


def test_fps_counter_converges_to_frame_rate():
    counter = FpsCounter(smoothing=0.2)
    assert counter.tick(0.0) == 0.0
    for i in range(1, 100):
        fps = counter.tick(i / 30.0)
    assert fps == pytest.approx(30.0, rel=1e-3)


def test_fps_counter_ignores_non_increasing_time():
    counter = FpsCounter()
    counter.tick(1.0)
    counter.tick(1.1)
    assert counter.tick(1.1) == pytest.approx(10.0)


def test_fps_counter_rejects_bad_smoothing():
    with pytest.raises(ValueError):
        FpsCounter(smoothing=0.0)


def test_limiter_sleeps_to_cap_frame_rate():
    clock = FakeClock()
    limiter = FrameLimiter(20, clock=clock, sleep=clock.sleep)
    for _ in range(11):
        limiter.wait()
        clock.t += 0.01  # 10 ms of work per frame
    # 11 frames at 20 fps span 0.5 s.
    assert clock.t == pytest.approx(0.51, abs=1e-6)


def test_limiter_does_not_sleep_when_work_is_slow():
    clock = FakeClock()
    limiter = FrameLimiter(30, clock=clock, sleep=clock.sleep)
    for _ in range(5):
        limiter.wait()
        clock.t += 0.2
    assert clock.slept == []


def test_limiter_disabled():
    clock = FakeClock()
    limiter = FrameLimiter(0, clock=clock, sleep=clock.sleep)
    assert limiter.interval == 0.0
    assert limiter.wait() == 0.0
    assert clock.slept == []
