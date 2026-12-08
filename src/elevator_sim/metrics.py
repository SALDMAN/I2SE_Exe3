"""Running waiting-time statistics."""
from __future__ import annotations

import math

from .models import ServedCall


class MetricsCollector:
    def __init__(self) -> None:
        self._count = 0
        self._sum = 0
        self._max = 0

    def on_served(self, served: ServedCall) -> None:
        self._count += 1
        self._sum += served.waiting_ms
        self._max = max(self._max, served.waiting_ms)

    def summary(self) -> dict:
        mean = (self._sum + self._count // 2) // self._count if self._count else 0
        return {"count": self._count, "mean_ms": mean, "max_ms": self._max}


def passenger_mean_wait_ms(served: list[ServedCall], scheduled_total: int) -> int | None:
    """Mean over scheduled passengers (ids below scheduled_total) of their summed waiting times."""
    if scheduled_total == 0:
        return None
    total = sum(s.waiting_ms for s in served if s.call.passenger_id < scheduled_total)
    return (total + scheduled_total // 2) // scheduled_total


def percentile_ms(values: list[int], q: float) -> int:
    """Nearest-rank percentile: the smallest value with at least q% of the values at or below it."""
    if not values:
        return 0
    rank = max(1, math.ceil(round(q * len(values) / 100, 9)))
    return sorted(values)[rank - 1]
