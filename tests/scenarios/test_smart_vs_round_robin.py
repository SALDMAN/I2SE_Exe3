import time
from dataclasses import replace

import pytest

from elevator_sim.allocation import create_allocator
from elevator_sim.config import default_config
from elevator_sim.engine import SimulationEngine


def run(method: str, seed: int, passengers: int = 100, check_capacity: bool = False) -> dict:
    cfg = replace(default_config(), seed=seed, passenger_count=passengers, allocator_method=method)
    engine = SimulationEngine(cfg, create_allocator(method, cfg))
    while engine.now_ms < cfg.duration_ms:
        engine.step()
        if check_capacity and engine.now_ms % 5000 == 0:
            assert all(len(s.riders) <= s.capacity for s in engine.snapshots())
    engine.drain()
    return engine.run_summary()


@pytest.mark.parametrize("passengers", [100, 200])
@pytest.mark.parametrize("seed", [42, 7])
def test_smart_beats_round_robin_on_average_wait_per_passenger(seed, passengers):
    smart = run("smart", seed, passengers, check_capacity=True)
    baseline = run("round_robin", seed, passengers)
    assert smart["passengers_finished"] == smart["passenger_total"] == passengers
    assert baseline["passengers_finished"] == passengers
    assert smart["passenger_mean_ms"] < baseline["passenger_mean_ms"], (
        f"smart {smart['passenger_mean_ms']} ms vs round robin {baseline['passenger_mean_ms']} ms"
    )


def test_smart_v1_still_runs_and_finishes_everyone():
    summary = run("smart_eta", 42)
    assert summary["passengers_finished"] == summary["passenger_total"] == 100


def test_a_500_passenger_smart_run_stays_under_60_seconds():
    started = time.time()
    summary = run("smart", 42, passengers=500)
    assert summary["passengers_finished"] == 500
    assert time.time() - started < 60
