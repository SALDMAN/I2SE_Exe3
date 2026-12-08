from dataclasses import replace

import pytest

from elevator_sim.config import default_config
from elevator_sim.settings_form import FIELDS, FormError, StartForm

LABEL = {f.key: f.label for f in FIELDS}


def form(**values):
    f = StartForm(default_config())
    for k, v in values.items():
        f.set_value(k, v)
    return f


def test_field_order_and_keys():
    assert [f.key for f in FIELDS] == [
        "passengers", "moves", "delay_s", "floors", "day_s", "elevators", "capacity", "speed_mps", "accel_mps2", "seed",
    ]


def test_defaults_round_trip():
    assert StartForm(default_config()).build() == default_config()


@pytest.mark.parametrize(
    "key,text",
    [
        ("passengers", "9"), ("passengers", "20001"), ("moves", "1"), ("delay_s", "-1"),
        ("floors", "65"), ("floors", "1"), ("elevators", "31"), ("elevators", "0"),
        ("capacity", "21"), ("capacity", "0"), ("seed", "abc"), ("day_s", ""), ("day_s", "0"),
        ("moves", "2.5"),
    ],
)
def test_bad_values_name_the_field(key, text):
    with pytest.raises(FormError) as e:
        form(**{key: text}).build()
    assert LABEL[key] in str(e.value)


def test_two_floors_allow_only_two_tasks():
    with pytest.raises(FormError):
        form(floors="2", moves="3").build()
    assert form(floors="2", moves="2").build().floors == 2


def test_a_day_too_short_is_refused():
    with pytest.raises(FormError):
        form(day_s="10").build()


def test_zero_delay_builds():
    assert form(delay_s="0").build().delay_ms == 0


def test_unavailable_algorithm_cannot_build():
    f = StartForm(default_config(), algorithm="nope")
    with pytest.raises(FormError):
        f.build()


def test_smart_builds():
    assert StartForm(default_config(), algorithm="smart").build().allocator_method == "smart"


def test_typed_values_reach_the_config():
    c = form(
        passengers="120", moves="3", delay_s="90.5", floors="20", day_s="1800",
        elevators="6", capacity="8", seed="7",
    ).build()
    assert (c.passenger_count, c.moves, c.delay_ms, c.floors) == (120, 3, 90_500, 20)
    assert (c.duration_ms, c.elevator_count, c.elevator_capacity, c.seed) == (1_800_000, 6, 8, 7)
    assert c.allocator_method == "round_robin"


def test_delay_note():
    assert StartForm(default_config()).delay_note() is None
    note = form(moves="6", delay_s="720").delay_note()
    assert note is not None and "delay used" in note
    assert form(passengers="3").delay_note() is None


def test_tasks_per_schedule_has_an_upper_limit():
    with pytest.raises(FormError) as e:
        form(moves="101").build()
    assert LABEL["moves"] in str(e.value)
    assert form(moves="100").build().moves == 100


def test_parking_toggle_builds_into_the_config():
    f = StartForm(default_config())
    assert f.build().parking == default_config().parking
    f.parking = True
    assert f.build().parking == "lobby"
    f.parking = False
    assert f.build().parking == "none"


def test_rush_toggle_builds_into_the_config():
    f = StartForm(default_config())
    assert f.build().pattern == "burst"
    f.rush = True
    assert f.build().pattern == "rush"


def test_reassign_toggle_builds_into_the_config():
    f = StartForm(default_config())
    assert f.build().reassign is False
    f.reassign = True
    assert f.build().reassign is True


def test_speed_and_acceleration_fields_build_into_the_config():
    f = StartForm(default_config())
    assert f.values["speed_mps"] == "2" and f.values["accel_mps2"] == "1"
    f.set_value("speed_mps", "3.5")
    f.set_value("accel_mps2", "0.5")
    cfg = f.build()
    assert (cfg.max_speed_mps, cfg.acceleration_mps2) == (3.5, 0.5)


@pytest.mark.parametrize("key,bad", [("speed_mps", "0"), ("speed_mps", "11"), ("accel_mps2", "0"), ("accel_mps2", "x")])
def test_speed_and_acceleration_are_validated_by_name(key, bad):
    f = StartForm(default_config())
    f.set_value(key, bad)
    with pytest.raises(FormError) as e:
        f.build()
    assert {"speed_mps": "speed", "accel_mps2": "acceleration"}[key] in str(e.value).lower()


def test_the_largest_allowed_passengers_and_elevators_build():
    cfg = form(passengers="20000", elevators="30").build()
    assert (cfg.passenger_count, cfg.elevator_count) == (20000, 30)
