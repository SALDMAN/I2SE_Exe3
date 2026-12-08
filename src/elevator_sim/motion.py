"""Travel and door timing for one elevator."""
from __future__ import annotations

import math

from .config import SimulationConfig


def _round_ms(seconds: float) -> int:
    return math.floor(seconds * 1000 + 0.5)


class MotionModel:
    """Trapezoid speed profile; short trips never reach top speed."""

    def __init__(self, cfg: SimulationConfig) -> None:
        self._h = cfg.floor_height_m
        self._v = cfg.max_speed_mps
        self._a = cfg.acceleration_mps2
        self._min_dwell = cfg.min_dwell_ms
        self._transfer = cfg.transfer_ms

    def _total_s(self, d: float) -> float:
        if d <= 0:
            return 0.0
        if d <= self._v**2 / self._a:
            return 2 * math.sqrt(d / self._a)
        return 2 * self._v / self._a + (d - self._v**2 / self._a) / self._v

    def travel_ms(self, floors: int) -> int:
        return _round_ms(self._total_s(floors * self._h))

    def brake_onset_ms(self, floors: int) -> int:
        """Time into a trip of this length when braking starts.

        A shorter trip follows exactly the same position-time curve as a longer one until
        its own braking begins, so a car may be re-targeted to a nearer stop until then.
        """
        d = floors * self._h
        total = self._total_s(d)
        onset = total / 2 if d <= self._v**2 / self._a else total - self._v / self._a
        return math.floor(onset * 1000)

    def first_brakable_stop(self, start: int, target: int, elapsed_ms: int) -> int | None:
        """The first floor after `start` (toward `target`, short of it) the car can still stop at.

        A floor qualifies while the trip has not yet reached the point where braking for it
        would begin. None means the car has to go on to its target.
        """
        step = 1 if target > start else -1
        for k in range(1, abs(target - start)):
            if elapsed_ms <= self.brake_onset_ms(k):
                return start + step * k
        return None

    def dwell_ms(self, transfers: int) -> int:
        return max(self._min_dwell, transfers * self._transfer)

    def progress(self, floors: int, elapsed_ms: int) -> float:
        """Floors covered after elapsed_ms of a trip of the given length."""
        d = floors * self._h
        total = self._total_s(d)
        t = elapsed_ms / 1000
        if t <= 0 or d <= 0:
            return 0.0
        if t >= total:
            return float(floors)
        a, v = self._a, self._v
        if d <= v**2 / a:  # triangular
            dist = 0.5 * a * t * t if t <= total / 2 else d - 0.5 * a * (total - t) ** 2
        else:
            t_ramp = v / a
            if t <= t_ramp:
                dist = 0.5 * a * t * t
            elif t <= total - t_ramp:
                dist = v * v / (2 * a) + v * (t - t_ramp)
            else:
                dist = d - 0.5 * a * (total - t) ** 2
        return dist / self._h
