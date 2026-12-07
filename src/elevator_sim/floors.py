"""Passengers waiting on floors, shared by every elevator in the building."""
from __future__ import annotations

from .models import Call


class Floors:
    def __init__(self) -> None:
        self._waiting: dict[int, dict[int, Call]] = {}  # floor -> call id -> call

    def add(self, call: Call) -> None:
        self._waiting.setdefault(call.src, {})[call.id] = call

    def is_waiting(self, call: Call) -> bool:
        return call.id in self._waiting.get(call.src, {})

    def waiting_at(self, floor: int) -> list[Call]:
        return sorted(self._waiting.get(floor, {}).values(), key=lambda c: (c.time_ms, c.id))

    def take(self, call: Call) -> None:
        del self._waiting[call.src][call.id]
        if not self._waiting[call.src]:
            del self._waiting[call.src]

    def counts(self) -> dict[int, int]:
        return {f: len(calls) for f, calls in self._waiting.items()}
