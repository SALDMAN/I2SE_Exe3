import pytest

from elevator_sim.allocation import create_allocator
from elevator_sim.allocation.round_robin import RoundRobinAllocator
from elevator_sim.models import Call, ElevatorSnapshot


def snaps(ids):
    return [
        ElevatorSnapshot(i, 0, 0.0, "idle", False, False, None, ()) for i in ids
    ]


CALL = Call(0, 0, 0, 5)


def test_five_calls_four_elevators():
    a = RoundRobinAllocator()
    s = snaps([0, 1, 2, 3])
    assert [a.allocate(CALL, s, 0) for _ in range(5)] == [0, 1, 2, 3, 0]


def test_reset_restarts_at_first():
    a = RoundRobinAllocator()
    s = snaps([0, 1, 2, 3])
    a.allocate(CALL, s, 0)
    a.allocate(CALL, s, 0)
    a.reset()
    assert a.allocate(CALL, s, 0) == 0


def test_single_elevator():
    a = RoundRobinAllocator()
    assert [a.allocate(CALL, snaps([0]), 0) for _ in range(3)] == [0, 0, 0]


def test_returns_snapshot_id_not_index():
    a = RoundRobinAllocator()
    s = snaps([5, 7])
    assert [a.allocate(CALL, s, 0) for _ in range(3)] == [5, 7, 5]


def test_create_allocator():
    assert isinstance(create_allocator("round_robin"), RoundRobinAllocator)


def test_create_allocator_unknown_name():
    with pytest.raises(ValueError, match="nope"):
        create_allocator("nope")
