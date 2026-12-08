import random

import pytest

from elevator_sim.allocation import create_allocator
from elevator_sim.allocation.marginal import MarginalCostAllocator
from elevator_sim.allocation.replay import CarReplay
from elevator_sim.config import default_config
from elevator_sim.models import Call, ElevatorSnapshot

CFG = default_config()


def snap(i, floor, direction=0, riders=(), queue=(), position=None, **extra):
    return ElevatorSnapshot(
        id=i, floor=floor, position=float(floor if position is None else position),
        state="idle" if not riders and not queue else "moving", doors_open=False,
        direction=direction, capacity=5, riders=tuple(riders), queue=tuple(queue), **extra,
    )


def rider(dst, cid):
    return Call(cid, 0, 0, dst, cid, 0)


def pick(elevators, src, dst):
    return MarginalCostAllocator(CFG).allocate(Call(99, 0, src, dst), elevators, 0)


def test_nearer_idle_car_wins():
    assert pick([snap(0, 0), snap(1, 8)], 7, 3) == 1


def test_single_car_and_call_from_its_own_floor():
    assert pick([snap(4, 5)], 5, 9) == 4


def test_delay_to_riders_already_aboard_counts():
    busy = snap(0, 0, direction=1, riders=[rider(20, i) for i in range(4)])
    assert pick([busy, snap(1, 7)], 3, 4) == 1


def test_cost_with_nothing_else_to_do_is_the_passengers_own_wait():
    call = Call(99, 0, 3, 8)
    car = snap(0, 0)
    alloc = MarginalCostAllocator(CFG)
    own = CarReplay(CFG).arrivals(car, 0, call)[99] - call.time_ms
    assert alloc.cost(call, car, 0) == own


def test_ties_go_to_the_lowest_id():
    assert pick([snap(2, 3), snap(0, 3), snap(1, 3)], 6, 8) == 0


def test_create_smart_needs_the_config():
    with pytest.raises(ValueError, match="smart"):
        create_allocator("smart")
    assert isinstance(create_allocator("smart", CFG), MarginalCostAllocator)


def test_always_returns_a_snapshot_id_even_on_hand_built_snapshots():
    rng = random.Random(5)
    alloc = MarginalCostAllocator(CFG)
    for _ in range(2000):
        cars = []
        for i in rng.sample(range(8), rng.randint(1, 5)):
            floor = rng.randint(0, 15)
            riders = [Call(1000 + 10 * i + k, 0, 0, rng.randint(0, 15), 1, 0) for k in range(rng.randint(0, 5))]
            riders = [r for r in riders if r.dst != r.src]
            queue = []
            for k in range(rng.randint(0, 4)):
                src, dst = rng.sample(range(16), 2)
                queue.append(Call(2000 + 10 * i + k, 0, src, dst, 2, 0))
            extra = {}
            if rng.random() < 0.5:
                extra = dict(settle_floor=floor, settle_in_ms=rng.randint(0, 8000))
            cars.append(snap(i, floor, rng.choice([-1, 0, 1]), riders, queue, **extra))
        src, dst = rng.sample(range(16), 2)
        assert alloc.allocate(Call(99, 0, src, dst), cars, 0) in {c.id for c in cars}
