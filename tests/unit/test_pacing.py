import pytest

from elevator_sim.pacing import Pacer


def test_steps_follow_wall_time():
    assert Pacer().advance(0.1) == 2


def test_leftover_time_carries_over():
    p = Pacer()
    assert p.advance(0.01) == 0
    assert p.advance(0.04) == 1


def test_pause_then_resume_does_not_jump():
    p = Pacer()
    p.set_paused(True)
    assert p.advance(1.0) == 0
    p.set_paused(False)
    assert p.advance(0.05) == 1


def test_cap_drops_the_excess():
    p = Pacer(speed=100.0)
    assert p.advance(1.0) == 200
    assert p.advance(0.0) == 0


def test_speed_change():
    p = Pacer()
    p.set_speed(2.0)
    assert p.advance(0.05) == 2


def test_invalid_speed_rejected():
    with pytest.raises(ValueError):
        Pacer().set_speed(0)
