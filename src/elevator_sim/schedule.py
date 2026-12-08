"""Passengers and their daily schedules: move, delay, move, delay, ..., move."""
from __future__ import annotations

import random
from dataclasses import dataclass

from .config import DELAY_JITTER_PERCENT, ConfigError, SimulationConfig, effective_delay_ms


@dataclass(frozen=True)
class Passenger:
    id: int
    floors: tuple[int, ...]  # floors[0] == floors[-1] == 0; consecutive floors differ
    delays_ms: tuple[int, ...]  # delays_ms[i] is the wait before move i (floors[i] -> floors[i+1])


def generate_passengers(cfg: SimulationConfig) -> list[Passenger]:
    rng = random.Random(cfg.seed + 2)
    if cfg.floors == 2 and cfg.moves > 2:
        raise ConfigError("building.floors: 2 floors allow only passengers.moves = 2")
    people: list[Passenger] = []
    delay = effective_delay_ms(cfg)
    lo, hi = delay * (100 - DELAY_JITTER_PERCENT) // 100, delay * (100 + DELAY_JITTER_PERCENT) // 100
    for pid in range(cfg.passenger_count):
        moves = cfg.moves
        floors = [0]
        for _ in range(moves - 1):
            f = rng.randint(1, cfg.floors - 1)
            while f == floors[-1]:
                f = rng.randint(1, cfg.floors - 1)
            floors.append(f)
        floors.append(0)
        delays = [rng.randint(0, cfg.max_start_delay_ms)]
        delays += [rng.randint(lo, hi) for _ in range(moves - 1)]
        people.append(Passenger(pid, tuple(floors), tuple(delays)))
    return people


class Population:
    """Tracks where each passenger is in their schedule and when the next move is due."""

    def __init__(self, passengers: list[Passenger]) -> None:
        self._by_id = {p.id: p for p in passengers}
        self._next_ms: dict[int, int | None] = {p.id: p.delays_ms[0] for p in passengers}
        self._leg: dict[int, int] = {p.id: 0 for p in passengers}
        self._finished: set[int] = set()

    @property
    def total(self) -> int:
        return len(self._by_id)

    @property
    def finished_count(self) -> int:
        return len(self._finished)

    def resting_by_floor(self) -> dict[int, int]:
        """Passengers on a floor between moves (not waiting for or riding a car), including finished ones."""
        out: dict[int, int] = {}
        for pid, p in self._by_id.items():
            if pid in self._finished:
                floor = p.floors[-1]
            elif self._next_ms[pid] is not None:
                floor = p.floors[self._leg[pid]]
            else:
                continue  # their move has started: waiting for a car or riding
            out[floor] = out.get(floor, 0) + 1
        return out

    def all_finished(self) -> bool:
        return len(self._finished) == len(self._by_id)

    def due(self, now_ms: int) -> list[tuple[int, int, int, int, int]]:
        """Moves starting at or before now, as (time_ms, passenger_id, leg, src, dst); each once."""
        out = []
        for pid, t in self._next_ms.items():
            if t is not None and t <= now_ms:
                leg, floors = self._leg[pid], self._by_id[pid].floors
                out.append((t, pid, leg, floors[leg], floors[leg + 1]))
                self._next_ms[pid] = None
        return sorted(out)

    def on_arrived(self, passenger_id: int, leg: int, arrival_ms: int) -> None:
        p = self._by_id.get(passenger_id)
        if p is None or leg != self._leg[passenger_id]:
            return
        if leg + 1 < len(p.delays_ms):
            self._leg[passenger_id] = leg + 1
            self._next_ms[passenger_id] = arrival_ms + p.delays_ms[leg + 1]
        else:
            self._finished.add(passenger_id)
