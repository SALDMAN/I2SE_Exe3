import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from elevator_sim.allocation.base import Allocator
from elevator_sim.allocation.round_robin import RoundRobinAllocator
from elevator_sim.config import default_config
from elevator_sim.engine import SimulationEngine

CFG0 = replace(default_config(), calls_per_minute=0.0, passenger_count=0)


def engine(cfg=CFG0, allocator=None):
    return SimulationEngine(cfg, allocator or RoundRobinAllocator())


def test_hand_scenario_end_to_end():
    e = engine()
    e.add_call(0, 5)
    e.run_until(30_000)
    e.drain()
    [s] = e.served()
    assert s.arrival_ms == 17500
    assert s.waiting_ms == 17500
    assert e.metrics.summary() == {"count": 1, "mean_ms": 17500, "max_ms": 17500}


class Recorder(RoundRobinAllocator):
    def __init__(self):
        super().__init__()
        self.chosen = []

    def allocate(self, call, elevators, now_ms):
        eid = super().allocate(call, elevators, now_ms)
        self.chosen.append(eid)
        return eid


def test_round_robin_assignment():
    rec = Recorder()
    e = engine(allocator=rec)
    for _ in range(5):
        e.add_call(0, 5)
    e.drain()
    assert rec.chosen == [0, 1, 2, 3, 0]
    assert len(e.served()) == 5


def test_add_call_uses_current_time_and_counts_ids():
    e = engine()
    e.run_until(1000)
    a, b = e.add_call(0, 3), e.add_call(2, 1)
    assert (a.id, a.time_ms, b.id) == (0, e.now_ms, 1)


def test_add_call_validation():
    e = engine()
    with pytest.raises(ValueError):
        e.add_call(3, 3)
    with pytest.raises(ValueError):
        e.add_call(0, 16)
    with pytest.raises(ValueError):
        e.add_call(-1, 2)


def test_zero_calls_drain():
    e = engine()
    e.drain()
    assert e.served() == []
    assert e.metrics.summary()["count"] == 0
    assert e.pending_count() == 0


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_invariants_over_seeds(seed):
    e = engine(replace(default_config(), seed=seed))
    prev = e.now_ms
    while e.now_ms < 600_000:
        e.step()
        assert e.now_ms >= prev
        prev = e.now_ms
        for s in e.snapshots():
            assert 0 <= s.position <= 15
    e.drain()
    served = e.served()
    assert len(served) > 10
    ids = [s.call.id for s in served]
    assert sorted(ids) == list(range(len(ids)))
    assert all(s.arrival_ms >= s.call.time_ms for s in served)
    assert all(x.state == "idle" for x in e.snapshots())


def test_determinism():
    runs = []
    for _ in range(2):
        e = engine(replace(default_config(), seed=5))
        e.run_until(600_000)
        e.drain()
        runs.append(e.served())
    assert runs[0] == runs[1]
    assert runs[0]


class LastElevator(Allocator):
    def allocate(self, call, elevators, now_ms):
        return elevators[-1].id


def test_custom_allocator_plugs_in():
    e = engine(allocator=LastElevator())
    for _ in range(3):
        e.add_call(0, 4)
    e.drain()
    assert {s.elevator_id for s in e.served()} == {3}


class Bad(Allocator):
    def allocate(self, call, elevators, now_ms):
        return 99


def test_bad_allocator_id_raises():
    with pytest.raises(ValueError, match="99"):
        engine(allocator=Bad()).add_call(0, 5)


def test_engine_does_not_import_pygame():
    src = Path(__file__).resolve().parents[2] / "src"
    code = "import sys, elevator_sim.engine; assert 'pygame' not in sys.modules"
    r = subprocess.run(
        [sys.executable, "-c", code], env={**os.environ, "PYTHONPATH": str(src)}, capture_output=True, text=True
    )
    assert r.returncode == 0, r.stderr


class Spy(RoundRobinAllocator):
    def __init__(self):
        super().__init__()
        self.states = []

    def allocate(self, call, elevators, now_ms):
        self.states.append([s.state for s in elevators])
        return super().allocate(call, elevators, now_ms)


def test_call_after_elevator_went_idle_between_steps_is_not_served_early():
    """Regression: the allocator must see current state and no car may start before the call."""
    spy = Spy()
    e = engine(replace(CFG0, elevator_count=1), spy)
    e.add_call(0, 1)
    e.run_until(15_500)  # the car finished its door cycle at 15464, between steps
    e.add_call(1, 0)
    e.drain()
    assert spy.states[-1] == ["idle"]
    assert e.served()[1].waiting_ms == 11_464


def test_run_summary_after_a_drained_passenger_run():
    from elevator_sim.metrics import passenger_mean_wait_ms

    cfg = replace(CFG0, passenger_count=10, moves=2, delay_ms=60_000, duration_ms=600_000)
    e = engine(cfg)
    e.run_until(cfg.duration_ms)
    e.drain()
    s = e.run_summary()
    assert s["passengers_finished"] == s["passenger_total"] == 10
    assert s["passenger_mean_ms"] == passenger_mean_wait_ms(e.served(), 10)
    assert s["count"] == len(e.served())


def test_run_summary_has_no_passenger_mean_without_passengers():
    assert engine().run_summary()["passenger_mean_ms"] is None


def test_run_summary_has_the_95th_percentile_of_call_waits():
    from elevator_sim.metrics import percentile_ms

    cfg = replace(CFG0, passenger_count=10, moves=2, delay_ms=60_000, duration_ms=600_000)
    e = engine(cfg)
    e.run_until(cfg.duration_ms)
    e.drain()
    assert e.run_summary()["p95_ms"] == percentile_ms([s.waiting_ms for s in e.served()], 95)


def test_a_faster_lift_arrives_sooner():
    def arrival(speed, accel):
        e = engine(replace(CFG0, max_speed_mps=speed, acceleration_mps2=accel))
        e.add_call(0, 10)
        e.drain()
        return e.served()[0].arrival_ms

    slow, fast, snappy = arrival(1.0, 0.5), arrival(4.0, 2.0), arrival(2.0, 4.0)
    assert fast < slow and snappy < arrival(2.0, 1.0)
