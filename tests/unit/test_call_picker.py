import random

from elevator_sim.call_picker import CallPicker


def picker():
    return CallPicker(16, random.Random(1))


def test_destinations_exclude_source():
    p = picker()
    p.click_floor(3)
    d = p.destinations()
    assert len(d) == 15 and 3 not in d


def test_choose_returns_call_and_resets():
    p = picker()
    p.click_floor(3)
    assert p.choose(7) == (3, 7)
    assert p.source is None


def test_same_floor_is_refused():
    p = picker()
    p.click_floor(3)
    assert p.choose(3) is None
    assert p.source == 3


def test_random_never_picks_source():
    for _ in range(200):
        p = picker()
        p.click_floor(3)
        src, dst = p.choose_random()
        assert src == 3 and dst != 3 and 0 <= dst < 16


def test_cancel_clears_source():
    p = picker()
    p.click_floor(3)
    p.cancel()
    assert p.source is None


def test_second_click_changes_source():
    p = picker()
    p.click_floor(3)
    p.click_floor(5)
    assert p.choose(7) == (5, 7)


def test_choose_without_source_is_none():
    p = picker()
    assert p.choose(7) is None
    assert p.choose_random() is None
    assert p.destinations() == []
