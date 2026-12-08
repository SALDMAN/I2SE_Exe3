"""One elevator: carries several riders along a path, picking up and dropping off on the way."""
from __future__ import annotations

from collections import deque

from .config import SimulationConfig
from .floors import Floors
from .models import Call, ElevatorSnapshot, ServedCall
from .motion import MotionModel

# A phase is (state, duration_ms, doors_open, from_floor, to_floor, event_on_end).
_ARRIVED, _OPENED, _CLOSED = "arrived", "opened", "closed"


def _sign(x: int) -> int:
    return (x > 0) - (x < 0)


class Elevator:
    def __init__(
        self, elevator_id: int, cfg: SimulationConfig, motion: MotionModel, floors: Floors
    ) -> None:
        self.id = elevator_id
        self._cfg = cfg
        self._motion = motion
        self._floors = floors
        self._capacity = cfg.elevator_capacity
        self._floor = cfg.start_floor
        self._direction = 0
        self._riders: list[Call] = []
        self._assigned: list[Call] = []  # assigned to this elevator and still waiting
        self._phase: tuple | None = None
        self._parking = False  # the current trip is a parking trip to the lobby
        self._plan: deque[tuple] = deque()  # phases queued behind the current one
        self._phase_start = 0
        self._now = 0

    # -- public ----------------------------------------------------------
    def is_idle(self) -> bool:
        return self._phase is None

    def release(self, call_id: int) -> Call | None:
        """Hand back an assigned call that is still waiting (it is being given to another car)."""
        for c in self._assigned:
            if c.id == call_id and self._floors.is_waiting(c):
                self._assigned.remove(c)
                return c
        return None

    def assign(self, call: Call, now_ms: int) -> None:
        self._floors.add(call)
        self.adopt(call, now_ms)

    def adopt(self, call: Call, now_ms: int) -> None:
        self._assigned.append(call)
        self._now = max(self._now, now_ms)
        if self._phase is None:
            self._at_floor(now_ms)
        elif self._phase[0] == "moving":
            before = self._phase
            self._stop_mid_trip(call, now_ms)
            if self._parking:
                if self._phase is not before or call.src == before[4]:
                    self._parking = False  # picked up on the way, or a lobby call: no stop needed
                elif self._phase is before:
                    self._retarget_parking(now_ms)

    def _stop_mid_trip(self, call: Call, now_ms: int) -> None:
        """Shorten the current trip to stop at this pickup floor, if the car can still brake for it."""
        _, _, _, start, target, _ = self._phase
        f, d = call.src, _sign(target - start)
        if len(self._riders) >= self._capacity:
            return
        if self._riders and _sign(call.dst - call.src) != d:
            return  # it would not board: the car is going the other way
        if not ((f - start) * d > 0 and (target - f) * d > 0):
            return  # not strictly between where the trip began and where it ends
        elapsed = now_ms - self._phase_start
        if elapsed > self._motion.brake_onset_ms(abs(f - start)):
            return  # too late to stop there; served on a later pass
        self._phase = ("moving", self._motion.travel_ms(abs(f - start)), False, start, f, _ARRIVED)

    def _retarget_parking(self, now_ms: int) -> None:
        """A call came in during a parking trip: stop at the first floor the car can brake for."""
        _, _, _, start, target, _ = self._phase
        f = self._motion.first_brakable_stop(start, target, now_ms - self._phase_start)
        if f is not None:
            self._phase = ("moving", self._motion.travel_ms(abs(f - start)), False, start, f, _ARRIVED)
            self._parking = False

    def next_event_ms(self) -> int | None:
        if self._phase is None:
            return None
        return self._phase_start + self._phase[1]

    def advance(self) -> list[ServedCall]:
        """Finish the current phase at its end time and start whatever comes next."""
        _, duration, _, _, to_floor, event = self._phase
        end = self._phase_start + duration
        self._floor = to_floor
        served = self._open_done(end) if event == _OPENED else []
        if self._plan:
            self._phase = self._plan.popleft()
            self._phase_start = end
        else:
            self._at_floor(end)
        return served

    def update(self, now_ms: int) -> list[ServedCall]:
        served: list[ServedCall] = []
        while self._phase is not None and self._phase_start + self._phase[1] <= now_ms:
            served += self.advance()
        self._now = now_ms
        return served

    def snapshot(self) -> ElevatorSnapshot:
        position = float(self._floor)
        state, doors = "idle", False
        if self._phase is not None:
            state, _, doors, src, dst, _ = self._phase
            if src != dst:
                covered = self._motion.progress(abs(dst - src), self._now - self._phase_start)
                position = src + covered * _sign(dst - src)
        self._prune()
        settle_floor, settle_in, opening_in = self._floor, 0, None
        trip_from, trip_elapsed = None, 0
        if self._phase is not None:
            remaining = self._phase_start + self._phase[1] - self._now
            last = self._plan[-1] if self._plan else self._phase
            settle_floor = last[4]
            settle_in = remaining + sum(p[1] for p in self._plan)
            if self._phase[5] == _OPENED:
                opening_in = remaining
            if self._phase[0] == "moving":
                trip_from, trip_elapsed = self._phase[3], self._now - self._phase_start
        return ElevatorSnapshot(
            id=self.id, floor=self._floor, position=position, state=state,
            doors_open=doors, direction=self._direction, capacity=self._capacity,
            riders=tuple(self._riders), queue=tuple(self._assigned),
            settle_floor=settle_floor, settle_in_ms=settle_in, opening_in_ms=opening_in,
            trip_from_floor=trip_from, trip_elapsed_ms=trip_elapsed,
            parking=self._parking and self._phase is not None and self._phase[0] == "moving",
        )

    # -- decisions -------------------------------------------------------
    def _prune(self) -> None:
        self._assigned = [c for c in self._assigned if self._floors.is_waiting(c)]

    def _stop_direction(self, f: int) -> int:
        """Direction to board in at floor f; with an empty car, follow the earliest assigned call here."""
        if not self._riders:
            mine = sorted((c for c in self._assigned if c.src == f), key=lambda c: (c.time_ms, c.id))
            if mine:
                self._direction = _sign(mine[0].dst - mine[0].src)
        return self._direction

    def _boardable(self, f: int, d: int) -> list[Call]:
        slots = self._capacity - sum(1 for r in self._riders if r.dst != f)
        if slots <= 0 or d == 0:
            return []
        return [c for c in self._floors.waiting_at(f) if _sign(c.dst - c.src) == d][:slots]

    def _next_target(self) -> int | None:
        f = self._floor
        targets = {r.dst for r in self._riders}
        if len(self._riders) < self._capacity:
            targets |= {c.src for c in self._assigned}
        targets.discard(f)
        if not targets:
            return None
        ahead = [t for t in targets if (t - f) * self._direction > 0]
        if ahead:
            return min(ahead, key=lambda t: abs(t - f))
        target = min(targets, key=lambda t: (abs(t - f), t))
        self._direction = _sign(target - f)
        return target

    # -- phases ----------------------------------------------------------
    def _at_floor(self, at: int) -> None:
        """Settled on a floor with doors closed: open for a stop here, or head for the next one."""
        self._prune()
        self._parking = False
        f = self._floor
        d = self._stop_direction(f)
        if any(r.dst == f for r in self._riders) or self._boardable(f, d):
            self._phase = ("doors", self._cfg.open_ms, True, f, f, _OPENED)
            self._phase_start = at
            return
        target = self._next_target()
        if target is None:
            if self._cfg.parking == "lobby" and f != 0:
                self._direction = _sign(0 - f)
                self._parking = True
                self._phase = ("moving", self._motion.travel_ms(f), False, f, 0, _ARRIVED)
                self._phase_start = at
            else:
                self._phase = None
            return
        duration = self._motion.travel_ms(abs(target - f))
        self._phase = ("moving", duration, False, f, target, _ARRIVED)
        self._phase_start = at

    def _open_done(self, t: int) -> list[ServedCall]:
        """Doors finished opening at t: riders get out, then waiting passengers board."""
        f = self._floor
        out = [r for r in self._riders if r.dst == f]
        self._riders = [r for r in self._riders if r.dst != f]
        served = [ServedCall(c, self.id, t, t - c.time_ms) for c in out]
        self._prune()
        boarders = self._boardable(f, self._stop_direction(f))
        for c in boarders:
            self._floors.take(c)
            self._riders.append(c)
        self._prune()
        moved = len(out) + len(boarders)
        c = self._cfg
        if moved > 0:
            self._plan.append(("doors", self._motion.dwell_ms(moved), True, f, f, None))
        self._plan.append(("doors", c.close_ms, True, f, f, _CLOSED))
        return served
