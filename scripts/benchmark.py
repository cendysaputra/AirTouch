"""Measure how fast the gesture logic runs, without a camera or MediaPipe.

Usage (from the repository root):

    python scripts/benchmark.py            # 20 000 frames
    python scripts/benchmark.py --frames 100000

The numbers show the cost of AirTouch's own Python code per frame. Hand
tracking by MediaPipe is not included, and it is by far the larger part.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from airtouch.config import Config
from airtouch.filters import CursorMapper, RelativeCursorMapper
from airtouch.gestures import GestureEngine
from tests import synthetic as syn


def gesture_frames(count: int) -> list:
    """A loop of realistic poses: pointing around, pinches, scrolling, palm, fist."""
    cycle = []
    for i in range(30):
        cycle.append(syn.point(cx=0.4 + i * 0.006, cy=0.75))
    cycle += [syn.pinch_index()] * 4 + [syn.point()] * 6
    cycle += [syn.two_fingers(cy=0.8 - i * 0.004) for i in range(20)]
    cycle += [syn.three_fingers()] * 10
    cycle += [syn.palm(cx=0.5 + i * 0.01) for i in range(10)]
    cycle += [syn.fist()] * 10
    cycle += [None] * 5
    return [cycle[i % len(cycle)] for i in range(count)]


def bench_engine(frames: list, config: Config) -> tuple[float, int]:
    engine = GestureEngine(config)
    actions = 0
    t = 0.0
    start = time.perf_counter()
    for hand in frames:
        t += 1.0 / 30.0
        actions += len(engine.update(hand, t, 4.0 / 3.0))
    return time.perf_counter() - start, actions


def bench_mapper(mapper: CursorMapper, count: int) -> float:
    start = time.perf_counter()
    for i in range(count):
        mapper.map(0.3 + (i % 100) * 0.004, 0.5, i / 30.0)
    return time.perf_counter() - start


def report(name: str, seconds: float, count: int) -> None:
    per_frame_us = seconds / count * 1e6
    print(f"{name:<28} {per_frame_us:8.1f} µs/frame   ({count / seconds:,.0f} frames/s)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--frames", type=int, default=20_000)
    args = parser.parse_args()
    if args.frames <= 0:
        parser.error("--frames must be positive")

    frames = gesture_frames(args.frames)
    print(f"Python {sys.version.split()[0]}, {args.frames:,} frames\n")

    seconds, actions = bench_engine(frames, Config())
    report("GestureEngine (defaults)", seconds, args.frames)
    seconds, _ = bench_engine(frames, Config(dwell_click_enabled=True))
    report("GestureEngine (dwell on)", seconds, args.frames)
    report("CursorMapper", bench_mapper(CursorMapper(1920, 1080), args.frames), args.frames)
    report("RelativeCursorMapper", bench_mapper(RelativeCursorMapper(1920, 1080), args.frames), args.frames)

    print(f"\n{actions:,} actions emitted. At 30 fps a frame has a budget of 33 ms.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
