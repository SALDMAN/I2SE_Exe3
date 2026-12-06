"""Seeded random call generator (Poisson arrivals, uniform floors)."""
from __future__ import annotations

import random

from .config import SimulationConfig


class CallGenerator:
    def __init__(self, cfg: SimulationConfig) -> None:
        self._rng = random.Random(cfg.seed)
        self._floors = cfg.floors
        self._rate_per_ms = cfg.calls_per_minute / 60_000
        self._stopped = False
        self._next: tuple[int, int, int] | None = None
        self._last_ms = 0
        if self._rate_per_ms > 0:
            self._next = self._make()

    def _make(self) -> tuple[int, int, int]:
        self._last_ms += int(self._rng.expovariate(self._rate_per_ms))
        src = self._rng.randrange(self._floors)
        dst = self._rng.randrange(self._floors - 1)
        if dst >= src:
            dst += 1
        return (self._last_ms, src, dst)

    def due(self, now_ms: int) -> list[tuple[int, int, int]]:
        out: list[tuple[int, int, int]] = []
        while not self._stopped and self._next is not None and self._next[0] <= now_ms:
            out.append(self._next)
            self._next = self._make()
        return out

    def stop(self) -> None:
        self._stopped = True
