import os

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
pygame = pytest.importorskip("pygame", reason="pygame-ce is not installed")

from elevator_sim.config import default_config  # noqa: E402
from elevator_sim.gui import HEIGHT, WIDTH  # noqa: E402
from elevator_sim.settings_form import StartForm  # noqa: E402
from elevator_sim.start_screen import StartScreen  # noqa: E402


def make(summary=None, csv=None):
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    return StartScreen(screen, StartForm(default_config()), summary, csv)


def click(ss, pos):
    ss.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1))


def key(ss, k, ch=""):
    ss.handle_event(pygame.event.Event(pygame.KEYDOWN, key=k, unicode=ch))


def test_typing_replaces_the_focused_field():
    ss = make()
    click(ss, ss.field_rects()["passengers"].center)
    for ch in "120":
        key(ss, getattr(pygame, f"K_{ch}"), ch)
    assert ss.form.values["passengers"] == "120"
    key(ss, pygame.K_BACKSPACE)
    assert ss.form.values["passengers"] == "12"


def test_typing_without_focus_changes_nothing():
    ss = make()
    key(ss, pygame.K_5, "5")
    assert ss.form.values["passengers"] == "50"


def test_start_with_defaults_requests_a_run():
    ss = make()
    click(ss, ss.start_rect().center)
    assert ss.start_requested and ss.error is None


def test_start_with_a_bad_value_shows_the_error_and_does_not_start():
    ss = make()
    ss.form.set_value("passengers", "9")
    key(ss, pygame.K_RETURN)
    assert not ss.start_requested
    assert ss.error and "assengers" in ss.error
    ss.draw()


def test_clicking_an_algorithm_selects_it():
    ss = make()
    rects = ss.algorithm_rects()
    for key in ("smart", "smart_eta"):
        click(ss, rects[key].center)
        assert ss.form.algorithm == key
    click(ss, rects["round_robin"].center)
    assert ss.form.algorithm == "round_robin"


def test_escape_quits():
    ss = make()
    key(ss, pygame.K_ESCAPE)
    assert ss.quit_requested


def test_draws_with_and_without_results():
    make().draw()
    summary = {"count": 5, "mean_ms": 1000, "max_ms": 4000, "passengers_finished": 3,
               "passenger_total": 3, "passenger_mean_ms": 2500}
    make(summary, "results_round_robin_x.csv").draw()
    make({**summary, "passenger_mean_ms": None, "passenger_total": 0}, "r.csv").draw()


def test_results_panel_lists_the_95th_percentile():
    summary = {"count": 5, "mean_ms": 1000, "max_ms": 4000, "p95_ms": 3500, "passengers_finished": 3,
               "passenger_total": 3, "passenger_mean_ms": 2500}
    ss = make(summary, "r.csv")
    ss.draw()
    assert any("95th" in line and "3.5" in line for line in ss.result_lines())


def test_clicking_the_parking_toggle_flips_it():
    ss = make()
    before = ss.form.parking
    click(ss, ss.parking_rect().center)
    assert ss.form.parking is (not before)
    click(ss, ss.parking_rect().center)
    assert ss.form.parking is before
    ss.draw()


def test_clicking_the_traffic_toggle_flips_it():
    ss = make()
    assert ss.form.rush is False
    click(ss, ss.pattern_rect().center)
    assert ss.form.rush is True
    ss.draw()
    click(ss, ss.pattern_rect().center)
    assert ss.form.rush is False
    assert not ss.pattern_rect().colliderect(ss.parking_rect())


def test_delay_field_notes_that_rush_hours_ignore_it():
    ss = make()
    assert ss.delay_hint() is None
    ss.form.rush = True
    assert "rush" in ss.delay_hint()
    ss.draw()


def test_clicking_the_reassign_toggle_flips_it():
    ss = make()
    assert ss.form.reassign is False
    click(ss, ss.reassign_rect().center)
    assert ss.form.reassign is True
    ss.draw()
    for other in (ss.parking_rect(), ss.pattern_rect()):
        assert not ss.reassign_rect().colliderect(other)


def test_toggles_stay_clear_of_the_results_column():
    ss = make()
    for rect in (ss.parking_rect(), ss.pattern_rect(), ss.reassign_rect()):
        assert rect.right <= 650


def test_all_controls_fit_the_window_with_ten_fields():
    ss = make()
    ss.draw()
    rects = list(ss.field_rects().values())
    assert len(rects) == 10
    assert ss.start_rect().bottom < 650
    assert all(r.bottom < ss.parking_rect().top for r in rects)
