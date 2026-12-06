"""The simulation clock and event loop. Knows nothing about the GUI."""
from __future__ import annotations

from .allocation.base import Allocator
from .building import Building
from .config import SimulationConfig
from .generator import CallGenerator
from .metrics import MetricsCollector
from .models import Call, ElevatorSnapshot, ServedCall
from .motion import MotionModel

_DRAIN_LIMIT_MS = 24 * 3600 * 1000


class SimulationEngine:
    def __init__(
        self,
        cfg: SimulationConfig,
        allocator: Allocator,
        generator: CallGenerator | None = None,
    ) -> None:
        self.cfg = cfg
        self._allocator = allocator
        self._generator = generator if generator is not None else CallGenerator(cfg)
        self._building = Building(cfg, MotionModel(cfg))
        self.metrics = MetricsCollector()
        self._now = 0
        self._next_id = 0
        self._served: list[ServedCall] = []

    @property
    def now_ms(self) -> int:
        return self._now

    def add_call(self, src: int, dst: int) -> Call:
        return self._submit(self._now, src, dst)

    def _submit(self, time_ms: int, src: int, dst: int) -> Call:
        floors = self.cfg.floors
        if src == dst:
            raise ValueError(f"source and destination must differ, got {src}")
        if not (0 <= src < floors and 0 <= dst < floors):
            raise ValueError(f"floors must be within 0..{floors - 1}, got {src} -> {dst}")
        self._sync()  # elevators must be current before the allocator looks at them
        call = Call(self._next_id, time_ms, src, dst)
        snapshots = self._building.snapshots()
        elevator_id = self._allocator.allocate(call, snapshots, self._now)
        if elevator_id not in {s.id for s in snapshots}:
            raise ValueError(f"allocator returned unknown elevator id {elevator_id}")
        self._building.assign(elevator_id, call, self._now)
        self._next_id += 1
        return call

    def step(self) -> None:
        for time_ms, src, dst in self._generator.due(self._now):
            self._submit(time_ms, src, dst)
        self._sync()
        self._now += self.cfg.step_ms

    def _sync(self) -> None:
        """Advance the elevators to now and record any calls they finished."""
        for s in self._building.update(self._now):
            self._served.append(s)
            self.metrics.on_served(s)

    def run_until(self, end_ms: int) -> None:
        while self._now < end_ms:
            self.step()

    def drain(self) -> None:
        self._generator.stop()
        start = self._now
        while not self._building.all_idle():
            self.step()
            if self._now - start > _DRAIN_LIMIT_MS:
                raise RuntimeError("drain did not finish within 24 simulated hours")

    def served(self) -> list[ServedCall]:
        return sorted(self._served, key=lambda s: s.call.id)

    def snapshots(self) -> list[ElevatorSnapshot]:
        return self._building.snapshots()

    def pending_count(self) -> int:
        return self._next_id - len(self._served)
