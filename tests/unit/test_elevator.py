from dataclasses import replace

from elevator_sim.building import Building
from elevator_sim.config import default_config
from elevator_sim.elevator import Elevator
from elevator_sim.floors import Floors
from elevator_sim.models import Call, ServedCall
from elevator_sim.motion import MotionModel

CFG = default_config()


def make():
    return Elevator(0, CFG, MotionModel(CFG), Floors())


def arrivals(served):
    return [(s.call.id, s.arrival_ms) for s in served]


def test_hand_scenario():
    e = make()
    call = Call(0, 0, 0, 5)
    e.assign(call, 0)
    assert e.update(17499) == []
    assert e.update(17500) == [ServedCall(call, 0, 17500, 17500)]


def test_idle_after_door_cycle():
    e = make()
    e.assign(Call(0, 0, 0, 5), 0)
    e.update(21499)
    assert not e.is_idle()
    e.update(21500)
    assert e.is_idle()
    assert e.snapshot().floor == 5
    assert e.snapshot().state == "idle"


def test_state_and_snapshot_during_trip():
    e = make()
    e.assign(Call(0, 0, 0, 5), 0)
    e.update(1000)
    s = e.snapshot()
    assert s.state == "doors" and s.doors_open
    e.update(7000)
    s = e.snapshot()
    assert s.state == "moving"
    assert not s.doors_open
    assert len(s.riders) == 1
    assert s.direction == 1
    assert abs(s.position - 1 / 6) < 0.01


def test_two_calls_share_one_trip():
    e = make()
    e.assign(Call(0, 0, 0, 5), 0)
    e.assign(Call(1, 0, 5, 0), 0)
    assert arrivals(e.update(100_000)) == [(0, 17500), (1, 33000)]


def test_boards_waiting_passenger_on_the_way():
    e = make()
    e.assign(Call(0, 0, 0, 10), 0)
    e.assign(Call(1, 0, 4, 8), 0)
    assert arrivals(e.update(200_000)) == [(1, 30000), (0, 41000)]


def test_reverses_at_pickup():
    e = make()
    e.assign(Call(0, 0, 8, 2), 0)
    assert arrivals(e.update(100_000)) == [(0, 33000)]


def test_pickup_on_current_floor_skips_travel():
    e = make()
    e.assign(Call(0, 0, 0, 1), 0)
    assert e.update(100_000)[0].arrival_ms == 11464


def test_pickup_requires_travel():
    e = make()
    e.assign(Call(0, 0, 3, 1), 0)
    s = e.update(100_000)[0]
    assert s.arrival_ms == 19500
    assert s.waiting_ms == 19500


def test_waiting_time_counts_from_call_time():
    e = make()
    e.assign(Call(0, 1000, 0, 5), 1000)
    assert e.update(100_000)[0].waiting_ms == 17500


def test_never_more_than_capacity():
    e = make()
    for i in range(6):
        e.assign(Call(i, 0, 0, 5), 0)
    served = []
    for t in range(0, 200_001, 50):
        served += e.update(t)
        assert len(e.snapshot().riders) <= 5
    assert len(served) == 6
    by_id = {s.call.id: s.arrival_ms for s in served}
    assert by_id[5] > by_id[0]
    assert e.is_idle()


def test_stale_stop_is_skipped():
    b = Building(CFG, MotionModel(CFG))
    b.assign(0, Call(0, 0, 3, 7), 0)  # Q to elevator 0
    b.assign(1, Call(1, 0, 3, 9), 0)  # P to elevator 1, same floor
    served = b.update(200_000)
    assert {s.elevator_id for s in served} == {0}
    assert len(served) == 2
    e1 = b.elevators[1]
    assert e1.is_idle() and e1.snapshot().floor == 3
    before = e1.snapshot().position
    b.update(300_000)
    assert e1.snapshot().position == before


def test_idle_elevator_does_not_move():
    e = make()
    e.assign(Call(0, 0, 0, 5), 0)
    e.update(30_000)
    e.update(130_000)
    s = e.snapshot()
    assert (s.floor, s.position, s.state) == (5, 5.0, "idle")


def test_large_jump_equals_small_steps():
    calls = [Call(0, 0, 0, 5), Call(1, 0, 5, 2), Call(2, 0, 2, 9)]
    a, b = make(), make()
    for c in calls:
        a.assign(c, 0)
        b.assign(c, 0)
    big = a.update(200_000)
    small = []
    for t in range(0, 200_001, 50):
        small += b.update(t)
    assert big == small
    assert len(big) == 3


def test_building_big_jump_equals_small_steps_with_ties():
    cfg = replace(CFG, elevator_count=3)
    calls = [(0, Call(0, 0, 3, 7)), (1, Call(1, 0, 3, 9)), (2, Call(2, 0, 5, 1)), (0, Call(3, 0, 1, 2))]
    big_b, small_b = Building(cfg, MotionModel(cfg)), Building(cfg, MotionModel(cfg))
    for eid, c in calls:
        big_b.assign(eid, c, 0)
        small_b.assign(eid, c, 0)
    big = big_b.update(300_000)
    small = []
    for t in range(0, 300_001, 50):
        small += small_b.update(t)
    assert big == small
    assert len(big) == 4


def test_snapshot_lists_riders_and_queue():
    e = make()
    first, second = Call(0, 0, 0, 5), Call(1, 0, 5, 0)
    e.assign(first, 0)
    e.assign(second, 0)
    s = e.snapshot()
    assert s.riders == () and s.queue == (first, second)
    e.update(2000)
    s = e.snapshot()
    assert s.riders == (first,) and s.queue == (second,)
    assert s.capacity == 5


# --- review fix: a stop assigned during a trip is taken when the car can still brake for it
def test_stop_added_mid_trip_is_taken_when_the_car_can_brake():
    e = make()
    e.assign(Call(0, 0, 0, 15), 0)
    e.update(8000)  # 2 s into the trip: still accelerating, floor 8 is far ahead
    e.assign(Call(1, 8000, 8, 12), 8000)
    assert arrivals(e.update(200_000)) == [(1, 36000), (0, 48500)]


def test_stop_added_after_braking_must_begin_is_deferred():
    e = make()
    e.assign(Call(0, 0, 0, 15), 0)
    e.update(18500)  # the car is already past the point where it could stop at floor 8
    e.assign(Call(1, 18500, 8, 12), 18500)
    served = e.update(300_000)
    assert served[0].call.id == 0 and served[0].arrival_ms == 32500  # delivery unaffected
    assert served[1].call.id == 1 and served[1].arrival_ms > 32500


def test_wrong_direction_passenger_is_not_inserted_mid_trip():
    e = make()
    e.assign(Call(0, 0, 0, 15), 0)
    e.update(8000)
    e.assign(Call(1, 8000, 8, 2), 8000)  # wants to go down; the car is going up
    served = e.update(300_000)
    assert (served[0].call.id, served[0].arrival_ms) == (0, 32500)
