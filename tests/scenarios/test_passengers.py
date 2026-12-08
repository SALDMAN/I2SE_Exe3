import json
import time
from dataclasses import replace

import pytest

from elevator_sim.allocation.round_robin import RoundRobinAllocator
from elevator_sim.cli import main
from elevator_sim.config import default_config
from elevator_sim.engine import SimulationEngine
from elevator_sim.output import write_csv
from elevator_sim.schedule import Passenger, generate_passengers


def engine(passengers=None, **kw):
    cfg = replace(default_config(), calls_per_minute=0.0, **kw)
    return SimulationEngine(cfg, RoundRobinAllocator(), passengers=passengers)


def test_two_passenger_hand_scenario(tmp_path):
    people = [Passenger(0, (0, 5, 0), (0, 10000)), Passenger(1, (0, 5, 0), (0, 10000))]
    e = engine(people, elevator_count=1)
    e.run_until(1000)
    e.drain()
    out = tmp_path / "r.csv"
    write_csv(e.served(), str(out))
    assert out.read_text().splitlines()[1:] == [
        "0,0.0,0,5,0,17.5,17.5,0,0",
        "1,0.0,0,5,0,17.5,17.5,1,0",
        "2,27.5,5,0,0,45.0,17.5,0,1",
        "3,27.5,5,0,0,45.0,17.5,1,1",
    ]


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_schedule_order_and_completion(seed):
    e = engine(seed=seed, passenger_count=20)
    plan = {p.id: p for p in generate_passengers(e.cfg)}
    e.run_until(300_000)
    e.drain()
    assert e.passengers_finished == e.passenger_total == 20
    legs: dict[int, list] = {}
    for s in e.served():
        legs.setdefault(s.call.passenger_id, []).append(s)
    for pid, p in plan.items():
        rows = sorted(legs[pid], key=lambda s: s.call.leg)
        assert [s.call.leg for s in rows] == list(range(len(p.floors) - 1))
        assert rows[0].call.src == 0 and rows[-1].call.dst == 0
        assert rows[0].call.time_ms == p.delays_ms[0]
        for prev, nxt in zip(rows, rows[1:]):
            assert nxt.call.src == prev.call.dst
            assert nxt.call.time_ms == prev.arrival_ms + p.delays_ms[nxt.call.leg]


@pytest.mark.parametrize("capacity", [5, 2])
def test_no_elevator_over_capacity(capacity):
    e = engine(passenger_count=100, elevator_capacity=capacity)
    while e.now_ms < 300_000:
        e.step()
        assert all(len(s.riders) <= capacity for s in e.snapshots())
    e.drain()
    assert e.passengers_finished == 100


def test_lobby_burst_finishes():
    e = engine(passenger_count=500, elevator_count=1, floors=2, moves=2)
    e.drain()
    assert e.passengers_finished == 500
    assert all(s.state == "idle" for s in e.snapshots())


def test_drain_finishes_pending_schedules():
    e = engine(passenger_count=30)
    e.run_until(1000)
    assert e.passengers_finished < 30
    e.drain()
    assert e.passengers_finished == 30
    assert e.pending_count() == 0


def test_idle_elevators_stay_put():
    e = engine(passenger_count=20)
    e.drain()
    before = [s.position for s in e.snapshots()]
    for _ in range(1200):  # 60 s
        e.step()
    assert [s.position for s in e.snapshots()] == before


def test_determinism_with_passengers():
    runs = []
    for _ in range(2):
        e = engine(seed=5, passenger_count=40)
        e.run_until(300_000)
        e.drain()
        runs.append(e.served())
    assert runs[0] == runs[1] and runs[0]


def test_click_calls_get_ids_after_scheduled_passengers():
    e = engine(passenger_count=10)
    call = e.add_call(0, 3)
    assert call.passenger_id == 10 and call.leg == 0
    e.drain()
    assert e.passengers_finished == 10  # a clicked call is not a scheduled passenger


def test_waiting_by_floor_counts_waiting_passengers():
    e = engine(passenger_count=0, elevator_count=1)
    e.add_call(3, 5)
    e.add_call(3, 0)
    assert e.waiting_by_floor() == {3: 2}


def test_headless_500_passengers_under_30_seconds(tmp_path):
    start = time.perf_counter()
    assert main(["--headless", "--passengers", "500", "--out", str(tmp_path / "r.csv")]) == 0
    assert time.perf_counter() - start < 30


def test_passengers_option_validated(tmp_path, capsys):
    assert main(["--headless", "--passengers", "5", "--out", str(tmp_path / "r.csv")]) == 2
    assert "passengers.count" in capsys.readouterr().err


def test_headless_prints_passenger_progress(tmp_path, capsys):
    assert main(["--headless", "--passengers", "10", "--out", str(tmp_path / "r.csv")]) == 0
    assert "10/10 passengers" in capsys.readouterr().out


def test_default_run_is_one_day_of_passengers(tmp_path):
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({}))
    out = tmp_path / "r.csv"
    assert main(["--headless", "--config", str(cfg), "--out", str(out)]) == 0
    assert len(out.read_text().splitlines()) > 50


# --- review fix: a long but steadily progressing drain must finish, and a stall must not lose results
import elevator_sim.engine as engine_module  # noqa: E402


def test_long_drain_with_steady_progress_finishes(monkeypatch):
    monkeypatch.setattr(engine_module, "_DRAIN_LIMIT_MS", 100_000)  # drain takes far longer overall
    e = engine(passenger_count=30)
    e.drain()
    assert e.passengers_finished == 30


def test_stalled_drain_raises(monkeypatch):
    monkeypatch.setattr(engine_module, "_DRAIN_LIMIT_MS", 50)  # no call is served within 50 ms
    e = engine(passenger_count=10)
    with pytest.raises(RuntimeError, match="no progress"):
        e.drain()


def test_cli_reports_a_stalled_drain_and_keeps_the_csv(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(engine_module, "_DRAIN_LIMIT_MS", 1000)
    out = tmp_path / "r.csv"
    assert main(["--headless", "--passengers", "10", "--duration-s", "20", "--out", str(out)]) == 1
    assert "no progress" in capsys.readouterr().err
    assert out.read_text().startswith("id,call_time")


# --- the rule: people only get on or off a car that is stopped at a floor with its doors open
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_riders_only_change_while_the_car_is_stopped_at_a_floor(seed):
    e = engine(seed=seed, passenger_count=50)
    prev = {s.id: s for s in e.snapshots()}
    while e.now_ms < 600_000:
        e.step()
        for s in e.snapshots():
            before = prev[s.id]
            if set(before.riders) != set(s.riders):
                assert before.state != "moving" and s.state != "moving"
                assert s.position == int(s.position)
        prev = {s.id: s for s in e.snapshots()}


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_a_moving_car_never_passes_a_riders_destination(seed):
    import math

    e = engine(seed=seed, passenger_count=50)
    prev = {s.id: s for s in e.snapshots()}
    while e.now_ms < 600_000:
        e.step()
        cur = {s.id: s for s in e.snapshots()}
        for i, c in cur.items():
            lo, hi = sorted((prev[i].position, c.position))
            for floor in range(math.ceil(lo + 1e-9), math.floor(hi - 1e-9) + 1):
                assert all(r.dst != floor for r in c.riders), (e.now_ms, i, floor)
        prev = cur


# --- where is everybody: resting on a floor (between moves), waiting for a car, or riding
def test_everyone_starts_resting_in_the_lobby():
    e = engine(passenger_count=50)
    assert e.resting_by_floor() == {0: 50}
    assert e.waiting_by_floor() == {}


def test_every_passenger_is_in_exactly_one_place():
    e = engine(seed=2, passenger_count=50)
    while e.now_ms < 600_000:
        e.step()
        resting = sum(e.resting_by_floor().values())
        waiting = sum(e.waiting_by_floor().values())
        riding = sum(len(s.riders) for s in e.snapshots())
        assert resting + waiting + riding == 50, e.now_ms


def test_finished_passengers_rest_in_the_lobby():
    e = engine(passenger_count=20)
    e.drain()
    assert e.resting_by_floor() == {0: 20}


def test_resting_passengers_are_not_a_stall(monkeypatch):
    monkeypatch.setattr(engine_module, "_DRAIN_LIMIT_MS", 100_000)
    people = [Passenger(0, (0, 5, 0), (0, 5_000_000))]  # rests 83 minutes, far beyond the limit
    e = engine(people)
    e.drain()
    assert e.passengers_finished == 1
