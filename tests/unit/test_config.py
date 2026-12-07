import json

import pytest

from elevator_sim.config import ConfigError, default_config, load_config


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
    assert (c.min_moves, c.max_moves) == (2, 6)
    assert (c.min_delay_ms, c.max_delay_ms, c.max_start_delay_ms) == (60_000, 600_000, 10_000)


@pytest.mark.parametrize("count", [0, 10, 500])
def test_passenger_count_allowed_values(tmp_path, count):
    assert load_config(write(tmp_path, {"passengers": {"count": count}})).passenger_count == count


@pytest.mark.parametrize(
    "data,field",
    [
        ({"passengers": {"count": 5}}, "passengers.count"),
        ({"passengers": {"count": 501}}, "passengers.count"),
        ({"elevators": {"capacity": 0}}, "elevators.capacity"),
        ({"passengers": {"min_moves": 4, "max_moves": 3}}, "passengers.max_moves"),
        ({"passengers": {"min_delay_s": 30, "max_delay_s": 10}}, "passengers.max_delay_s"),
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
