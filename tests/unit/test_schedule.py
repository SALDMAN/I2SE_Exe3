from dataclasses import replace

import pytest

from elevator_sim.config import default_config, effective_delay_ms
from elevator_sim.schedule import Passenger, Population, generate_passengers


def cfg(**kw):
    return replace(default_config(), **kw)


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
@pytest.mark.parametrize("extra", [{}, {"moves": 6, "delay_ms": 720_000}, {"delay_ms": 0}])
def test_schedules_are_valid(seed, extra):
    c = cfg(seed=seed, passenger_count=200, **extra)
    d = effective_delay_ms(c)
    people = generate_passengers(c)
    assert len(people) == 200
    for p in people:
        assert p.floors[0] == 0 and p.floors[-1] == 0
        assert all(a != b for a, b in zip(p.floors, p.floors[1:]))
        assert all(0 <= f < c.floors for f in p.floors)
        moves = len(p.floors) - 1
        assert moves == c.moves
        assert len(p.delays_ms) == moves
        assert 0 <= p.delays_ms[0] <= c.max_start_delay_ms
        assert all(d * 95 // 100 <= g <= d * 105 // 100 for g in p.delays_ms[1:])
        assert sum(p.delays_ms) <= c.duration_ms * 95 // 100
    assert [p.id for p in people] == list(range(200))


def test_passengers_do_not_depend_on_the_algorithm():
    assert generate_passengers(cfg()) == generate_passengers(cfg(allocator_method="smart"))


def test_every_default_schedule_fits_in_the_default_day():
    c = default_config()
    for p in generate_passengers(replace(c, passenger_count=500)):
        # delays alone leave at least 5 minutes of the hour for travelling and waiting
        assert sum(p.delays_ms) <= c.duration_ms - 300_000


def test_same_seed_same_schedules():
    assert generate_passengers(cfg(seed=7)) == generate_passengers(cfg(seed=7))


def test_different_seed_differs():
    assert generate_passengers(cfg(seed=7)) != generate_passengers(cfg(seed=8))


def test_two_floor_building_with_two_moves():
    people = generate_passengers(cfg(floors=2, moves=2, passenger_count=50))
    assert all(p.floors == (0, 1, 0) for p in people)


def test_zero_passengers():
    assert generate_passengers(cfg(passenger_count=0)) == []


def test_population_due_and_arrival():
    pop = Population([Passenger(0, (0, 5, 0), (1000, 7000))])
    assert pop.total == 1 and pop.finished_count == 0
    assert pop.due(999) == []
    assert pop.due(1000) == [(1000, 0, 0, 0, 5)]
    assert pop.due(2000) == []  # not repeated
    pop.on_arrived(0, 0, 17500)
    assert pop.due(24499) == []
    assert pop.due(24500) == [(24500, 0, 1, 5, 0)]
    assert not pop.all_finished()
    pop.on_arrived(0, 1, 40000)
    assert pop.all_finished()
    assert pop.finished_count == 1


def test_population_orders_by_time_then_id_and_ignores_unknown_ids():
    pop = Population([Passenger(1, (0, 2, 0), (0, 5)), Passenger(0, (0, 3, 0), (0, 5))])
    assert [d[1] for d in pop.due(0)] == [0, 1]
    pop.on_arrived(99, 0, 100)  # unknown id: no error


def test_two_floors_with_more_than_two_moves_is_refused_not_hung():
    from elevator_sim.config import ConfigError

    with pytest.raises(ConfigError):
        generate_passengers(cfg(floors=2, moves=3, passenger_count=5))


D = 3_600_000


@pytest.mark.parametrize("moves", [2, 3, 6])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_rush_schedules_follow_the_day_windows(moves, seed):
    c = cfg(seed=seed, passenger_count=100, moves=moves, pattern="rush")
    people = generate_passengers(c)
    assert len(people) == 100
    for p in people:
        assert p.floors[0] == 0 and p.floors[-1] == 0
        assert all(a != b for a, b in zip(p.floors, p.floors[1:]))
        assert p.at_ms is not None and len(p.at_ms) == moves == len(p.delays_ms)
        assert list(p.at_ms) == sorted(p.at_ms)
        assert 0 <= p.at_ms[0] <= D * 20 // 100
        assert D * 78 // 100 <= p.at_ms[-1] <= D * 95 // 100
        assert all(D * 40 // 100 <= t <= D * 55 // 100 for t in p.at_ms[1:-1])
        assert sum(p.delays_ms) == p.at_ms[-1]


def test_rush_is_seeded_and_differs_across_seeds():
    a = generate_passengers(cfg(pattern="rush", seed=5))
    assert a == generate_passengers(cfg(pattern="rush", seed=5))
    assert a != generate_passengers(cfg(pattern="rush", seed=6))


def test_burst_schedules_have_no_absolute_times():
    assert all(p.at_ms is None for p in generate_passengers(cfg()))


def test_population_calls_at_the_later_of_scheduled_time_and_arrival():
    people = [Passenger(0, (0, 5, 0), (0, 50_000), at_ms=(1_000, 150_000))]
    pop = Population(people)
    assert pop.due(999) == []
    [(t, pid, leg, src, dst)] = pop.due(1_000)
    assert (t, leg, src, dst) == (1_000, 0, 0, 5)
    pop.on_arrived(0, 0, 200_000)  # arrived after the scheduled 150 000: calls at once
    assert pop.due(199_999) == [] and [x[0] for x in pop.due(200_000)] == [200_000]
    people = [Passenger(0, (0, 5, 0), (0, 50_000), at_ms=(1_000, 150_000))]
    pop = Population(people)
    pop.due(1_000)
    pop.on_arrived(0, 0, 100_000)  # early: waits for the scheduled time
    assert pop.due(149_999) == [] and [x[0] for x in pop.due(150_000)] == [150_000]
