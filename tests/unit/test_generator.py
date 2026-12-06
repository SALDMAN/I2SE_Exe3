from dataclasses import replace

from elevator_sim.config import default_config
from elevator_sim.generator import CallGenerator


def calls(seed=42, rate=4.0, until=600_000):
    cfg = replace(default_config(), seed=seed, calls_per_minute=rate)
    return CallGenerator(cfg).due(until)


def test_same_seed_same_calls():
    assert calls(7) == calls(7)
    assert len(calls(7)) > 0


def test_different_seed_different_calls():
    assert calls(7) != calls(8)


def test_times_non_decreasing_and_floors_valid():
    out = calls()
    assert [c[0] for c in out] == sorted(c[0] for c in out)
    for t, src, dst in out:
        assert src != dst
        assert 0 <= src < 16 and 0 <= dst < 16


def test_rate_roughly_matches():
    assert 2160 <= len(calls(seed=1, until=36_000_000)) <= 2640


def test_each_call_returned_once():
    g = CallGenerator(replace(default_config(), calls_per_minute=60.0))
    first = g.due(60_000)
    assert first
    assert g.due(60_000) == []


def test_calls_not_before_their_time():
    g = CallGenerator(replace(default_config(), calls_per_minute=60.0))
    assert all(t <= 5000 for t, _, _ in g.due(5000))


def test_zero_rate_makes_no_calls():
    assert calls(rate=0.0, until=10**9) == []


def test_stop_ends_calls():
    g = CallGenerator(default_config())
    g.stop()
    assert g.due(10**9) == []
