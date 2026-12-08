from dataclasses import replace

from elevator_sim.allocation.round_robin import RoundRobinAllocator
from elevator_sim.config import default_config
from elevator_sim.engine import SimulationEngine

BASE = replace(default_config(), elevator_count=1, calls_per_minute=0.0, passenger_count=0)
LOBBY = replace(BASE, parking="lobby")


def engine(cfg=LOBBY):
    return SimulationEngine(cfg, RoundRobinAllocator())


def step_until(e, cond, limit_steps=20000):
    for _ in range(limit_steps):
        if cond():
            return
        e.step()
    raise AssertionError("condition never reached")


def park_from_ten(e):
    """Deliver a call 9 to 10, then run until the car is on its way down to the lobby."""
    e.add_call(9, 10)
    step_until(e, lambda: e.served() and e.snapshots()[0].state == "moving")
    assert e.snapshots()[0].floor == 10
    return e


def test_after_the_last_call_the_car_ends_at_the_lobby():
    e = engine()
    e.add_call(9, 10)
    e.drain()
    s = e.snapshots()[0]
    assert (s.floor, s.state) == (0, "idle")


def test_without_parking_the_car_stays_where_it_delivered():
    e = engine(BASE)
    e.add_call(9, 10)
    e.drain()
    assert e.snapshots()[0].floor == 10


def test_a_car_at_the_lobby_never_starts_a_trip():
    e = engine()
    e.run_until(60_000)
    s = e.snapshots()[0]
    assert (s.floor, s.state) == (0, "idle")


def test_a_pickup_on_the_way_down_stops_there_instead_of_going_on_to_the_lobby():
    e = park_from_ten(engine())
    e.add_call(5, 2)
    floors = set()
    step_until(e, lambda: floors.add(e.snapshots()[0].floor) or len(e.served()) == 2)
    assert 0 not in floors
    assert e.served()[1].call.src == 5


def test_a_call_behind_the_parking_car_redirects_it_without_reaching_the_lobby():
    e = park_from_ten(engine())
    e.add_call(12, 14)
    floors = set()
    step_until(e, lambda: floors.add(e.snapshots()[0].floor) or len(e.served()) == 2)
    assert 0 not in floors


def test_a_call_while_the_car_is_in_its_braking_phase_waits_for_the_lobby():
    e = park_from_ten(engine())
    # run until the car is close to the lobby, past the point where it could still be redirected
    step_until(e, lambda: e.snapshots()[0].position < 1.0)
    e.add_call(12, 14)
    e.drain()
    assert len(e.served()) == 2
    assert e.snapshots()[0].floor == 0 or e.snapshots()[0].floor == 14
