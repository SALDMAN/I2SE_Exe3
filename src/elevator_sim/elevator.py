"""One elevator: serves its own queue first-in-first-out, one passenger at a time."""
from __future__ import annotations

from collections import deque

from .config import SimulationConfig
from .models import Call, ElevatorSnapshot, ServedCall
from .motion import MotionModel

# Event names fired when a phase ends.
_BOARDED, _ARRIVED, _DONE = "boarded", "arrived", "done"


class Elevator:
    def __init__(self, elevator_id: int, cfg: SimulationConfig, motion: MotionModel) -> None:
        self.id = elevator_id
        self._cfg = cfg
        self._motion = motion
        self._floor = cfg.start_floor
        self._queue: deque[Call] = deque()
        self._current: Call | None = None
        self._carrying = False
        # Plan of the current call: (state, duration_ms, doors_open, event, from_floor, to_floor)
        self._plan: deque[tuple] = deque()
        self._phase: tuple | None = None
        self._phase_start = 0
        self._now = 0

    def is_idle(self) -> bool:
        return self._phase is None

    def assign(self, call: Call, now_ms: int) -> None:
        self._now = max(self._now, now_ms)
        self._queue.append(call)
        if self._phase is None:
            self._start_next(now_ms)

    def update(self, now_ms: int) -> list[ServedCall]:
        served: list[ServedCall] = []
        while self._phase is not None:
            end = self._phase_start + self._phase[1]
            if end > now_ms:
                break
            self._finish_phase(end, served)
        self._now = now_ms
        return served

    def snapshot(self) -> ElevatorSnapshot:
        position = float(self._floor)
        state, doors = "idle", False
        if self._phase is not None:
            state, duration, doors, _, src, dst = self._phase
            if src != dst:
                covered = self._motion.progress(abs(dst - src), self._now - self._phase_start)
                position = src + covered * (1 if dst > src else -1)
        return ElevatorSnapshot(
            id=self.id, floor=self._floor, position=position, state=state,
            doors_open=doors, carrying=self._carrying, current=self._current,
            queue=tuple(self._queue),
        )

    # -- internals -------------------------------------------------------
    def _start_next(self, at_ms: int) -> None:
        if not self._queue:
            self._phase = None
            self._current = None
            return
        call = self._queue.popleft()
        self._current = call
        c, m = self._cfg, self._motion
        f = self._floor
        plan: list[tuple] = []
        if call.src != f:
            plan.append(("to_pickup", m.travel_ms(abs(call.src - f)), False, None, f, call.src))
        s = call.src
        plan += [
            ("boarding", c.open_ms, True, None, s, s),
            ("boarding", m.dwell_ms(1), True, _BOARDED, s, s),
            ("boarding", c.close_ms, True, None, s, s),
        ]
        if call.dst != s:
            plan.append(("to_destination", m.travel_ms(abs(call.dst - s)), False, None, s, call.dst))
        d = call.dst
        plan += [
            ("arriving", c.open_ms, True, _ARRIVED, d, d),
            ("arriving", m.dwell_ms(1), True, None, d, d),
            ("arriving", c.close_ms, True, _DONE, d, d),
        ]
        self._plan = deque(plan)
        self._begin_phase(at_ms)

    def _begin_phase(self, at_ms: int) -> None:
        self._phase = self._plan.popleft()
        self._phase_start = at_ms

    def _finish_phase(self, end_ms: int, served: list[ServedCall]) -> None:
        _, _, _, event, _, to_floor = self._phase
        self._floor = to_floor
        if event == _BOARDED:
            self._carrying = True
        elif event == _ARRIVED:
            self._carrying = False
            call = self._current
            served.append(ServedCall(call, self.id, end_ms, end_ms - call.time_ms))
        if self._plan:
            self._begin_phase(end_ms)
        else:
            self._phase = None
            self._current = None
            self._start_next(end_ms)
