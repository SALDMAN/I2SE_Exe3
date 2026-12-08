import pytest

from elevator_sim.allocation import create_allocator
from elevator_sim.allocation.eta import EtaAllocator
from elevator_sim.config import default_config
from elevator_sim.models import Call, ElevatorSnapshot

CFG = default_config()


def snap(i, floor, direction=0, riders=(), queue=(), position=None):
    return ElevatorSnapshot(
        id=i, floor=floor, position=float(floor if position is None else position),
        state="idle" if not riders and not queue else "moving", doors_open=False,
        direction=direction, capacity=5, riders=tuple(riders), queue=tuple(queue),
    )


def rider(dst, src=0, cid=100):
    return Call(cid, 0, src, dst, cid, 0)


def pick(elevators, src, dst):
    return EtaAllocator(CFG).allocate(Call(1, 0, src, dst), elevators, 0)


def test_nearer_idle_car_wins():
    assert pick([snap(0, 0), snap(1, 8)], 7, 3) == 1


def test_a_car_arriving_on_the_way_beats_a_far_idle_car():
    moving = snap(0, 2, direction=1, riders=[rider(12)])
    assert pick([moving, snap(1, 14)], 5, 9) == 0


def test_a_car_moving_away_must_finish_its_sweep_first():
    away = snap(0, 8, direction=1, riders=[rider(15)])
    assert pick([away, snap(1, 0)], 5, 2) == 1


def test_a_full_car_loses_to_a_near_idle_car():
    full = snap(0, 4, direction=1, riders=[rider(10, cid=100 + i) for i in range(5)])
    assert pick([full, snap(1, 9)], 5, 8) == 1


def test_stops_on_the_way_add_time():
    busy = snap(0, 0, direction=1, riders=[rider(2, cid=1), rider(3, cid=2), rider(4, cid=3)])
    assert pick([busy, snap(1, 1)], 5, 9) == 1


def test_ties_go_to_the_lowest_id():
    assert pick([snap(2, 3), snap(0, 3), snap(1, 3)], 6, 8) == 0


def test_single_elevator_and_call_from_its_own_floor():
    assert pick([snap(4, 5)], 5, 9) == 4
    assert pick([snap(0, 5, direction=1, riders=[rider(9)])], 5, 9) == 0


def test_mid_trip_position_is_handled_and_deterministic():
    cars = [snap(0, 3, direction=1, riders=[rider(10)], position=3.6), snap(1, 6)]
    assert pick(cars, 6, 2) == pick(cars, 6, 2) in (0, 1)


def test_a_car_just_short_of_the_floor_still_arrives_on_the_way():
    # position 3.6 rounds to floor 4, the caller's floor; the car is still heading there
    near = snap(0, 3, direction=1, riders=[rider(10)], position=3.6)
    assert pick([near, snap(1, 9)], 4, 8) == 0


def test_a_busy_car_already_at_the_callers_floor_going_the_same_way_takes_it():
    here = snap(0, 4, direction=1, riders=[rider(9)])
    assert pick([here, snap(1, 0)], 4, 8) == 0


def test_a_busy_car_at_the_callers_floor_going_the_other_way_does_not():
    here = snap(0, 4, direction=1, riders=[rider(12)])
    assert pick([here, snap(1, 0)], 4, 1) == 1


def test_create_smart_eta_needs_the_config():
    with pytest.raises(ValueError, match="smart_eta"):
        create_allocator("smart_eta")
    assert isinstance(create_allocator("smart_eta", CFG), EtaAllocator)
