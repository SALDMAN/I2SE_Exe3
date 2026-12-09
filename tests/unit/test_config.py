import json
from dataclasses import replace

import pytest

from elevator_sim.config import (
    ConfigError, default_config, effective_delay_ms, load_config, validate_config,
)


def write(tmp_path, data):
    p = tmp_path / "c.json"
    p.write_text(json.dumps(data) if not isinstance(data, str) else data)
    return str(p)


def test_defaults():
    c = default_config()
    assert c.floors == 16
    assert c.elevator_count == 4
    assert c.open_ms == 2000
    assert c.min_dwell_ms == 2000
    assert c.transfer_ms == 1000
    assert c.duration_ms == 3_600_000  # one day is one hour
    assert c.calls_per_minute == 0.0  # random calls are off; passengers drive the run
    assert c.step_ms == 50


def test_shipped_json_equals_defaults():
    assert load_config("config/simulation.json") == default_config()


def test_none_path_gives_defaults():
    assert load_config(None) == default_config()


def test_partial_json_overrides_only_given_keys(tmp_path):
    c = load_config(write(tmp_path, {"building": {"floors": 8}}))
    assert c.floors == 8
    assert c.elevator_count == 4


def test_seconds_round_half_up(tmp_path):
    c = load_config(write(tmp_path, {"doors": {"min_dwell_s": 0.0025}}))
    assert c.min_dwell_ms == 3


@pytest.mark.parametrize(
    "data,field",
    [
        ({"building": {"floors": 1}}, "building.floors"),
        ({"elevators": {"count": 0}}, "elevators.count"),
        ({"doors": {"open_s": -1}}, "doors.open_s"),
        ({"elevators": {"start_floor": 16}}, "elevators.start_floor"),
        ({"traffic": {"calls_per_minute": "fast"}}, "traffic.calls_per_minute"),
        ({"run": {"speed": 0}}, "run.speed"),
        ({"building": {"colour": "red"}}, "building.colour"),
    ],
)
def test_errors_name_the_field(tmp_path, data, field):
    with pytest.raises(ConfigError) as e:
        load_config(write(tmp_path, data))
    assert field in str(e.value)


def test_zero_calls_per_minute_is_allowed(tmp_path):
    c = load_config(write(tmp_path, {"traffic": {"calls_per_minute": 0}}))
    assert c.calls_per_minute == 0


def test_passenger_defaults():
    c = default_config()
    assert (c.elevator_capacity, c.passenger_count) == (5, 50)
    assert (c.moves, c.delay_ms, c.max_start_delay_ms) == (4, 300_000, 10_000)


@pytest.mark.parametrize("count", [0, 10, 500, 20000])
def test_passenger_count_allowed_values(tmp_path, count):
    assert load_config(write(tmp_path, {"passengers": {"count": count}})).passenger_count == count


@pytest.mark.parametrize(
    "data,field",
    [
        ({"passengers": {"count": 5}}, "passengers.count"),
        ({"passengers": {"count": 20001}}, "passengers.count"),
        ({"elevators": {"capacity": 0}}, "elevators.capacity"),
        ({"passengers": {"moves": 1}}, "passengers.moves"),
        ({"passengers": {"delay_s": -1}}, "passengers.delay_s"),
        ({"passengers": {"min_moves": 2}}, "passengers.min_moves"),
        ({"passengers": {"max_delay_s": 10}}, "passengers.max_delay_s"),
        ({"building": {"floors": 2}, "passengers": {"moves": 3}}, "building.floors"),
        ({"passengers": {"colour": 1}}, "passengers.colour"),
    ],
)
def test_passenger_errors_name_the_field(tmp_path, data, field):
    with pytest.raises(ConfigError) as e:
        load_config(write(tmp_path, data))
    assert field in str(e.value)


def test_invalid_json_text_raises_config_error(tmp_path):
    with pytest.raises(ConfigError):
        load_config(write(tmp_path, "{not json"))


def test_validate_config_two_floors_allow_only_two_moves():
    base = replace(default_config(), floors=2)
    validate_config(replace(base, moves=2))
    with pytest.raises(ConfigError) as e:
        validate_config(replace(base, moves=3))
    assert "building.floors" in str(e.value)


def test_effective_delay_unchanged_when_it_fits():
    assert effective_delay_ms(default_config()) == 300_000


def test_effective_delay_shrinks_to_fit_the_day():
    c = replace(default_config(), moves=6, delay_ms=720_000)
    d = effective_delay_ms(c)
    assert d < 720_000
    assert 10_000 + 5 * (d * 105 // 100) <= 3_420_000


def test_day_too_short_for_the_start_offset_is_rejected():
    with pytest.raises(ConfigError):
        effective_delay_ms(replace(default_config(), duration_ms=10_000))


def test_zero_delay_is_valid():
    assert effective_delay_ms(replace(default_config(), delay_ms=0)) == 0


def test_no_passengers_means_no_schedule_to_fit():
    c = replace(default_config(), passenger_count=0, duration_ms=2000)
    assert effective_delay_ms(c) == c.delay_ms
    validate_config(c)


def test_parking_defaults_to_none_and_accepts_lobby(tmp_path):
    assert default_config().parking == "none"
    assert load_config(write(tmp_path, {"elevators": {"parking": "lobby"}})).parking == "lobby"


def test_parking_rejects_other_values(tmp_path):
    with pytest.raises(ConfigError) as e:
        load_config(write(tmp_path, {"elevators": {"parking": "roof"}}))
    assert "elevators.parking" in str(e.value)


def test_pattern_defaults_to_burst_and_accepts_rush(tmp_path):
    assert default_config().pattern == "burst"
    assert load_config(write(tmp_path, {"passengers": {"pattern": "rush"}})).pattern == "rush"


def test_pattern_rejects_other_values(tmp_path):
    with pytest.raises(ConfigError) as e:
        load_config(write(tmp_path, {"passengers": {"pattern": "night"}}))
    assert "passengers.pattern" in str(e.value)


def test_reassign_flag(tmp_path):
    assert load_config(write(tmp_path, {"allocator": {"reassign": True}})).reassign is True
    with pytest.raises(ConfigError) as e:
        load_config(write(tmp_path, {"allocator": {"reassign": "yes"}}))
    assert "allocator.reassign" in str(e.value)


def test_rush_days_are_not_rejected_for_the_burst_start_offset():
    c = replace(default_config(), pattern="rush", duration_ms=5_000)
    assert effective_delay_ms(c) == c.delay_ms
    validate_config(c)


def test_shipped_config_file_loads_and_lists_every_setting():
    import pathlib

    path = pathlib.Path(__file__).resolve().parents[2] / "config" / "simulation.json"
    data = json.loads(path.read_text())
    assert data["elevators"]["parking"] == "none"
    assert data["passengers"]["pattern"] == "burst"
    assert data["allocator"]["reassign"] is False
    assert load_config(str(path)) == default_config()
