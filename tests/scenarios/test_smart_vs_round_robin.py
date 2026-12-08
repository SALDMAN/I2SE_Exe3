from dataclasses import replace

import pytest

from elevator_sim.allocation import create_allocator
from elevator_sim.config import default_config
from elevator_sim.engine import SimulationEngine


def run(method: str, seed: int, check_capacity: bool = False) -> dict:
    cfg = replace(default_config(), seed=seed, passenger_count=100, allocator_method=method)
    engine = SimulationEngine(cfg, create_allocator(method, cfg))
    while engine.now_ms < cfg.duration_ms:
        engine.step()
        if check_capacity and engine.now_ms % 5000 == 0:
            assert all(len(s.riders) <= s.capacity for s in engine.snapshots())
    engine.drain()
    return engine.run_summary()


@pytest.mark.parametrize("seed", [42, 7])
def test_smart_beats_round_robin_on_average_wait_per_passenger(seed):
    smart, baseline = run("smart", seed, check_capacity=True), run("round_robin", seed)
    assert smart["passengers_finished"] == smart["passenger_total"] == 100
    assert baseline["passengers_finished"] == 100
    assert smart["passenger_mean_ms"] < baseline["passenger_mean_ms"], (
        f"smart {smart['passenger_mean_ms']} ms vs round robin {baseline['passenger_mean_ms']} ms"
    )
