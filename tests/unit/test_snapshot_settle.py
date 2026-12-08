from dataclasses import replace

from elevator_sim.allocation.base import Allocator
from elevator_sim.config import default_config
from elevator_sim.engine import SimulationEngine

CFG0 = replace(default_config(), elevator_count=1, calls_per_minute=0.0, passenger_count=0)


class Recorder(Allocator):
    """Returns elevator 0 and keeps what the engine showed it, exactly as a real allocator sees it."""

    def __init__(self):
        self.seen = []

    def allocate(self, call, elevators, now_ms):
        self.seen.append((call, elevators, now_ms))
        return 0


def snapshot_at(t_ms):
    """The car's snapshot at t_ms, with call 0 to 5 added at t=0 (the hand scenario)."""
    rec = Recorder()
    engine = SimulationEngine(CFG0, rec)
    engine.add_call(0, 5)
    engine.run_until(t_ms)
    engine.add_call(9, 10)  # only used to capture the snapshot at t_ms
    return rec.seen[-1][1][0]


def test_before_any_call_the_snapshot_is_idle():
    rec = Recorder()
    SimulationEngine(CFG0, rec).add_call(0, 5)
    s = rec.seen[0][1][0]
    assert (s.settle_floor, s.settle_in_ms, s.opening_in_ms) == (0, 0, None)


def test_doors_opening():
    s = snapshot_at(1000)  # doors open from 0 to 2000
    assert (s.opening_in_ms, s.settle_floor) == (1000, 0)


def test_dwell_counts_the_queued_closing_phase():
    s = snapshot_at(3000)  # dwell 2000 to 4000, then close 4000 to 6000
    assert (s.opening_in_ms, s.settle_floor, s.settle_in_ms) == (None, 0, 3000)


def test_moving_car_settles_at_its_target():
    s = snapshot_at(7000)  # travel 6000 to 15500
    assert (s.opening_in_ms, s.settle_floor, s.settle_in_ms) == (None, 5, 8500)


def test_moving_car_reports_where_its_trip_began_and_how_long_ago():
    s = snapshot_at(7000)  # the trip began at floor 0 at 6000
    assert (s.trip_from_floor, s.trip_elapsed_ms) == (0, 1000)


def test_a_car_that_is_not_moving_has_no_trip():
    assert snapshot_at(3000).trip_from_floor is None


def test_parking_flag_is_set_only_during_a_parking_trip():
    cfg = replace(CFG0, parking="lobby")
    rec = Recorder()
    engine = SimulationEngine(cfg, rec)
    engine.add_call(9, 10)
    seen = set()
    for _ in range(4000):
        engine.step()
        s = engine.snapshots()[0]
        seen.add((s.state, s.parking))
    assert ("moving", True) in seen and ("moving", False) in seen
    assert all(not p for state, p in seen if state != "moving")
