from dataclasses import replace

from elevator_sim.allocation.base import Allocator
from elevator_sim.allocation.replay import CarReplay
from elevator_sim.config import default_config
from elevator_sim.engine import SimulationEngine

CFG0 = replace(default_config(), elevator_count=1, calls_per_minute=0.0, passenger_count=0)


class Recorder(Allocator):
    def __init__(self):
        self.seen = []

    def allocate(self, call, elevators, now_ms):
        self.seen.append((call, elevators, now_ms))
        return 0


def predicted_and_actual(script):
    """script(engine) adds calls (and may run the clock); the replay is taken at the LAST add_call."""
    rec = Recorder()
    engine = SimulationEngine(CFG0, rec)
    script(engine)
    call, snaps, now = rec.seen[-1]
    predicted = CarReplay(CFG0).arrivals(snaps[0], now, extra=call)
    engine.drain()
    actual = {s.call.id: s.arrival_ms for s in engine.served()}
    return predicted, actual


def test_one_call_from_the_car_floor():
    predicted, actual = predicted_and_actual(lambda e: e.add_call(0, 5))
    assert actual == {0: 17500}
    assert predicted == actual


def test_one_call_the_idle_car_must_travel_to():
    predicted, actual = predicted_and_actual(lambda e: e.add_call(3, 8))
    assert predicted == actual


def test_second_call_added_while_the_doors_are_opening():
    def script(e):
        e.add_call(0, 5)
        e.add_call(2, 9)

    predicted, actual = predicted_and_actual(script)
    assert set(actual) == {0, 1}
    assert predicted == actual


def test_call_added_mid_trip_is_picked_up_on_the_way():
    def script(e):
        e.add_call(0, 5)
        e.run_until(7000)  # the car is moving; floor 3 is between its start and its target
        e.add_call(3, 8)

    predicted, actual = predicted_and_actual(script)
    assert set(actual) == {0, 1}
    assert predicted == actual


def test_call_added_mid_trip_too_late_to_brake_is_served_later():
    def script(e):
        e.add_call(0, 5)
        e.run_until(12000)  # past the point where the car could still brake for floor 3
        e.add_call(3, 8)

    predicted, actual = predicted_and_actual(script)
    assert predicted == actual


def test_a_full_car_does_not_board_past_capacity():
    def script(e):
        for _ in range(5):
            e.add_call(0, 10)
        e.run_until(9000)  # all five aboard and moving
        e.add_call(5, 7)

    predicted, actual = predicted_and_actual(script)
    assert predicted == actual
    assert actual[5] > max(actual[i] for i in range(5))  # boards only after the riders get out


def test_nothing_to_do_gives_nothing():
    rec = Recorder()
    engine = SimulationEngine(CFG0, rec)
    assert CarReplay(CFG0).arrivals(engine.snapshots()[0], 0) == {}


def test_replay_matches_the_engine_on_random_single_car_scenarios():
    import random

    for trial in range(50):
        rng = random.Random(trial)
        cfg = replace(CFG0, elevator_capacity=rng.randint(1, 5))
        rec = Recorder()
        engine = SimulationEngine(cfg, rec)
        for _ in range(rng.randint(1, 12)):
            engine.run_until(engine.now_ms + rng.randint(0, 12_000))
            src, dst = rng.sample(range(cfg.floors), 2)
            engine.add_call(src, dst)
        call, snaps, now = rec.seen[-1]
        predicted = CarReplay(cfg).arrivals(snaps[0], now, extra=call)
        engine.drain()
        actual = {s.call.id: s.arrival_ms for s in engine.served()}
        assert predicted, trial
        assert {i: actual[i] for i in predicted} == predicted, f"trial {trial}"


def test_replay_matches_the_engine_with_lobby_parking():
    import random

    mid_parking = 0
    for trial in range(60):
        rng = random.Random(1000 + trial)
        cfg = replace(CFG0, elevator_capacity=rng.randint(1, 5), parking="lobby")
        rec = Recorder()
        engine = SimulationEngine(cfg, rec)
        for _ in range(rng.randint(1, 4)):
            engine.run_until(engine.now_ms + rng.randint(0, 20_000))
            src, dst = rng.sample(range(cfg.floors), 2)
            engine.add_call(src, dst)
        for _ in range(5000):  # let the car finish its work and set off for the lobby
            if engine.snapshots()[0].parking:
                break
            engine.step()
        for _ in range(rng.randint(0, 200)):
            if engine.snapshots()[0].parking:
                engine.step()
        src, dst = rng.sample(range(cfg.floors), 2)
        engine.add_call(src, dst)
        call, snaps, now = rec.seen[-1]
        mid_parking += snaps[0].parking
        predicted = CarReplay(cfg).arrivals(snaps[0], now, extra=call)
        engine.drain()
        actual = {s.call.id: s.arrival_ms for s in engine.served()}
        assert {i: actual[i] for i in predicted} == predicted, f"trial {trial}"
    assert mid_parking >= 40  # the scenarios really do catch cars mid parking trip


def test_a_lobby_call_does_not_make_a_parking_car_stop_on_the_way():
    cfg = replace(CFG0, parking="lobby")
    rec = Recorder()
    engine = SimulationEngine(cfg, rec)
    engine.add_call(9, 10)
    for _ in range(5000):
        if engine.snapshots()[0].parking:
            break
        engine.step()
    for _ in range(40):  # two seconds into the parking trip
        engine.step()
    engine.add_call(0, 5)
    call, snaps, now = rec.seen[-1]
    predicted = CarReplay(cfg).arrivals(snaps[0], now, extra=call)
    floors = set()
    for _ in range(40000):
        floors.add(engine.snapshots()[0].floor)
        if len(engine.served()) == 2:
            break
        engine.step()
    assert floors <= {10, 0, 5}  # straight to the lobby: no stop in between
    engine.drain()
    actual = {s.call.id: s.arrival_ms for s in engine.served()}
    assert {i: actual[i] for i in predicted} == predicted
