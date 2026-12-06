from elevator_sim.config import default_config
from elevator_sim.elevator import Elevator
from elevator_sim.models import Call, ServedCall
from elevator_sim.motion import MotionModel

CFG = default_config()


def make():
    return Elevator(0, CFG, MotionModel(CFG))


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


def test_doors_and_state_during_trip():
    e = make()
    e.assign(Call(0, 0, 0, 5), 0)
    e.update(1000)
    s = e.snapshot()
    assert s.state == "boarding" and s.doors_open
    e.update(7000)
    s = e.snapshot()
    assert s.state == "to_destination"
    assert not s.doors_open
    assert s.carrying
    assert abs(s.position - 1 / 6) < 0.01


def test_two_calls_in_order():
    e = make()
    e.assign(Call(0, 0, 0, 5), 0)
    e.assign(Call(1, 0, 5, 0), 0)
    served = e.update(100_000)
    assert [(s.call.id, s.arrival_ms) for s in served] == [(0, 17500), (1, 39000)]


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


def test_snapshot_lists_queue_and_current():
    e = make()
    first, second = Call(0, 0, 0, 5), Call(1, 0, 5, 0)
    e.assign(first, 0)
    e.assign(second, 0)
    s = e.snapshot()
    assert s.current == first
    assert s.queue == (second,)
