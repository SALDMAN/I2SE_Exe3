"""The simulation clock and event loop. Knows nothing about the GUI."""
from __future__ import annotations

from .allocation.base import Allocator
from .building import Building
from .config import SimulationConfig
from .generator import CallGenerator
from .metrics import MetricsCollector, passenger_mean_wait_ms, percentile_ms
from .models import Call, ElevatorSnapshot, ServedCall
from .motion import MotionModel
from .schedule import Passenger, Population, generate_passengers

_DRAIN_LIMIT_MS = 24 * 3600 * 1000
REASSIGN_EVERY_MS = 5000  # how often waiting calls are reconsidered (when cfg.reassign)


class SimulationEngine:
    def __init__(
        self,
        cfg: SimulationConfig,
        allocator: Allocator,
        generator: CallGenerator | None = None,
        passengers: list[Passenger] | None = None,
    ) -> None:
        self.cfg = cfg
        self._allocator = allocator
        self._generator = generator if generator is not None else CallGenerator(cfg)
        self._building = Building(cfg, MotionModel(cfg))
        self._population = Population(
            passengers if passengers is not None else generate_passengers(cfg)
        )
        self.metrics = MetricsCollector()
        self._now = 0
        self._next_id = 0
        # Clicked and randomly generated calls are one-off passengers numbered after the scheduled ones.
        self._next_extra_pid = self._population.total
        self._served: list[ServedCall] = []

    @property
    def now_ms(self) -> int:
        return self._now

    @property
    def passenger_total(self) -> int:
        return self._population.total

    @property
    def passengers_finished(self) -> int:
        return self._population.finished_count

    def waiting_by_floor(self) -> dict[int, int]:
        return self._building.waiting_counts()

    def resting_by_floor(self) -> dict[int, int]:
        return self._population.resting_by_floor()

    def add_call(self, src: int, dst: int) -> Call:
        return self._submit(self._now, src, dst)

    def _submit(
        self, time_ms: int, src: int, dst: int, passenger_id: int | None = None, leg: int = 0
    ) -> Call:
        floors = self.cfg.floors
        if src == dst:
            raise ValueError(f"source and destination must differ, got {src}")
        if not (0 <= src < floors and 0 <= dst < floors):
            raise ValueError(f"floors must be within 0..{floors - 1}, got {src} -> {dst}")
        self._sync()  # elevators must be current before the allocator looks at them
        if passenger_id is None:
            passenger_id = self._next_extra_pid
            self._next_extra_pid += 1
        call = Call(self._next_id, time_ms, src, dst, passenger_id, leg)
        snapshots = self._building.snapshots()
        elevator_id = self._allocator.allocate(call, snapshots, self._now)
        if elevator_id not in {s.id for s in snapshots}:
            raise ValueError(f"allocator returned unknown elevator id {elevator_id}")
        self._building.assign(elevator_id, call, self._now)
        self._next_id += 1
        return call

    def step(self) -> None:
        self._sync()  # arrivals up to now decide which passenger moves are due
        due = [(t, 0, -1, -1, src, dst) for t, src, dst in self._generator.due(self._now)]
        due += [(t, 1, pid, leg, src, dst) for t, pid, leg, src, dst in self._population.due(self._now)]
        for time_ms, source, pid, leg, src, dst in sorted(due):
            self._submit(time_ms, src, dst, pid if source == 1 else None, max(leg, 0))
        self._sync()
        if self.cfg.reassign and self._now % REASSIGN_EVERY_MS == 0:
            self._reassign()
        self._now += self.cfg.step_ms

    def _reassign(self) -> None:
        snapshots = self._building.snapshots()
        owner = {c.id: s.id for s in snapshots for c in s.queue}
        for call_id, to_id in self._allocator.reassign(snapshots, self._now):
            if call_id in owner and owner[call_id] != to_id:
                self._building.reassign(call_id, owner[call_id], to_id, self._now)

    def _sync(self) -> None:
        """Advance the elevators to now and record any calls they finished."""
        for s in self._building.update(self._now):
            self._served.append(s)
            self.metrics.on_served(s)
            self._population.on_arrived(s.call.passenger_id, s.call.leg, s.arrival_ms)

    def run_until(self, end_ms: int) -> None:
        while self._now < end_ms:
            self.step()

    def drain(self) -> None:
        """Run until every call is served and every schedule is finished.

        A heavy run may take many simulated hours, so only a stall is an error: calls are
        pending but none has been served for _DRAIN_LIMIT_MS of simulated time.
        """
        self._generator.stop()
        last_count, last_progress = len(self._served), self._now
        while not (self._building.all_idle() and self._population.all_finished()):
            self.step()
            if len(self._served) != last_count or self.pending_count() == 0:
                # progress: a call was served, or nothing is pending (passengers are just resting)
                last_count, last_progress = len(self._served), self._now
            elif self._now - last_progress > _DRAIN_LIMIT_MS:
                raise RuntimeError(
                    f"drain made no progress for {_DRAIN_LIMIT_MS // 1000} simulated seconds"
                )

    def run_summary(self) -> dict:
        return {
            **self.metrics.summary(),
            "p95_ms": percentile_ms([s.waiting_ms for s in self._served], 95),
            "passengers_finished": self.passengers_finished,
            "passenger_total": self.passenger_total,
            "passenger_mean_ms": passenger_mean_wait_ms(self._served, self.passenger_total),
        }

    def served(self) -> list[ServedCall]:
        return sorted(self._served, key=lambda s: s.call.id)

    def snapshots(self) -> list[ElevatorSnapshot]:
        return self._building.snapshots()

    def pending_count(self) -> int:
        return self._next_id - len(self._served)
