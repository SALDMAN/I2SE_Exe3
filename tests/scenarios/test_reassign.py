from dataclasses import replace

from elevator_sim.allocation.base import Allocator
from elevator_sim.allocation.marginal import MarginalCostAllocator
from elevator_sim.config import default_config
from elevator_sim.engine import SimulationEngine
from elevator_sim.models import Call, ElevatorSnapshot

CFG = replace(default_config(), elevator_count=2, calls_per_minute=0.0, passenger_count=0, reassign=True)


class AllToZero(Allocator):
    """Everything goes to car 0; when asked, hands over the calls named in `moves` (once)."""

    def __init__(self, moves):
        self.moves = moves

    def allocate(self, call, elevators, now_ms):
        return 0

    def reassign(self, elevators, now_ms):
        moves, self.moves = self.moves, []
        return moves


def test_a_waiting_call_is_served_by_the_car_it_was_handed_to():
    e = SimulationEngine(CFG, AllToZero([(1, 1)]))
    e.add_call(5, 9)
    e.add_call(6, 2)
    e.run_until(6000)
    e.drain()
    by_call = {s.call.id: s.elevator_id for s in e.served()}
    assert by_call == {0: 0, 1: 1}


def test_a_passenger_already_riding_is_not_moved():
    e = SimulationEngine(CFG, AllToZero([]))
    e.add_call(0, 5)
    e.run_until(8000)  # the passenger is aboard car 0 and travelling
    e._allocator.moves = [(0, 1)]
    e.run_until(11000)
    e.drain()
    assert [s.elevator_id for s in e.served()] == [0]


def test_reassignment_is_off_by_default():
    assert default_config().reassign is False
    e = SimulationEngine(replace(CFG, reassign=False), AllToZero([(1, 1)]))
    e.add_call(5, 9)
    e.add_call(6, 2)
    e.run_until(6000)
    e.drain()
    assert {s.call.id: s.elevator_id for s in e.served()} == {0: 0, 1: 0}


def snap(i, floor, riders=(), queue=(), direction=0):
    return ElevatorSnapshot(
        id=i, floor=floor, position=float(floor), state="idle", doors_open=False,
        direction=direction, capacity=5, riders=tuple(riders), queue=tuple(queue),
    )


def test_allocator_moves_a_call_to_a_clearly_better_car():
    far = Call(1, 0, 12, 14, 1, 0)
    riders = [Call(20 + i, 0, 0, 3, 20 + i, 0) for i in range(3)]
    busy = snap(0, 0, riders=riders, queue=[far], direction=1)
    free = snap(1, 12)
    moves = MarginalCostAllocator(CFG).reassign([busy, free], 1000)
    assert moves == [(1, 1)]


def test_allocator_leaves_a_call_alone_when_no_car_is_clearly_better():
    call = Call(1, 0, 5, 7, 1, 0)
    same = [snap(0, 4, queue=[call]), snap(1, 4)]
    assert MarginalCostAllocator(CFG).reassign(same, 1000) == []
