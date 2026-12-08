import pytest

from elevator_sim.config import default_config
from elevator_sim.motion import MotionModel

M = MotionModel(default_config())


@pytest.mark.parametrize(
    "floors,expected", [(0, 0), (1, 3464), (2, 5000), (5, 9500), (15, 24500)]
)
def test_travel_ms(floors, expected):
    assert M.travel_ms(floors) == expected


@pytest.mark.parametrize("transfers,expected", [(0, 2000), (1, 2000), (5, 5000)])
def test_dwell_ms(transfers, expected):
    assert M.dwell_ms(transfers) == expected


def test_progress_endpoints_and_clamp():
    assert M.progress(5, 0) == 0.0
    assert M.progress(5, 9500) == 5.0
    assert M.progress(5, 99999) == 5.0


def test_progress_values():
    assert M.progress(5, 2000) == pytest.approx(2 / 3, abs=0.001)
    assert M.progress(1, 1732) == pytest.approx(0.5, abs=0.01)


def test_progress_never_decreases():
    values = [M.progress(5, t) for t in range(0, 9600, 100)]
    assert values == sorted(values)


def test_brake_onset_ms():
    m = MotionModel(default_config())
    assert m.brake_onset_ms(1) == 1732  # triangular: half the trip
    assert m.brake_onset_ms(2) == 3000  # trapezoid: trip time minus the 2 s braking ramp
    assert m.brake_onset_ms(8) == 12000


def test_first_brakable_stop_up_and_down():
    assert M.first_brakable_stop(0, 10, 0) == 1
    assert M.first_brakable_stop(10, 0, 0) == 9


def test_first_brakable_stop_moves_farther_as_the_trip_goes_on():
    assert M.first_brakable_stop(0, 10, 5000) == 4


def test_first_brakable_stop_is_none_once_braking_has_begun():
    assert M.first_brakable_stop(0, 10, 14000) is None
    assert M.first_brakable_stop(0, 1, 0) is None  # the only floor is the target itself
