"""Click-to-add-call state machine (no pygame)."""
from __future__ import annotations

import random


class CallPicker:
    def __init__(self, floors: int, rng: random.Random) -> None:
        self._floors = floors
        self._rng = rng
        self._source: int | None = None

    @property
    def source(self) -> int | None:
        return self._source

    def click_floor(self, floor: int) -> None:
        if not 0 <= floor < self._floors:
            raise ValueError(f"floor {floor} is outside the building")
        self._source = floor

    def destinations(self) -> list[int]:
        if self._source is None:
            return []
        return [f for f in range(self._floors) if f != self._source]

    def choose(self, dst: int) -> tuple[int, int] | None:
        if self._source is None or dst not in self.destinations():
            return None
        call = (self._source, dst)
        self._source = None
        return call

    def choose_random(self) -> tuple[int, int] | None:
        if self._source is None:
            return None
        return self.choose(self._rng.choice(self.destinations()))

    def cancel(self) -> None:
        self._source = None
