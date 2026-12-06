"""Running waiting-time statistics."""
from __future__ import annotations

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
