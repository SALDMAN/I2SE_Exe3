import os

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
pygame = pytest.importorskip("pygame", reason="pygame-ce is not installed")

from dataclasses import replace  # noqa: E402

from elevator_sim.config import default_config  # noqa: E402
from elevator_sim.gui import Gui, run_gui  # noqa: E402

CFG = replace(default_config(), calls_per_minute=0.0, passenger_count=0)


def click(gui, pos):
    gui.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1))


def test_run_gui_for_a_few_frames_writes_csv(tmp_path):
    out = tmp_path / "r.csv"
    pygame.init()
    pygame.event.clear()
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, unicode=""))
    run_gui(default_config(), out_path=str(out), max_frames=20)
    assert out.read_text().startswith("id,call_time")


def test_click_floor_then_destination_adds_a_call(tmp_path):
    gui = Gui(CFG, str(tmp_path / "r.csv"))
    click(gui, gui.floor_click_pos(3))
    assert gui.picker.source == 3
    buttons = dict((a, r) for r, a in gui.menu_buttons())
    assert 3 not in buttons and 7 in buttons
    click(gui, buttons[7].center)
    assert gui.engine.pending_count() == 1
    assert gui.picker.source is None
    gui.finish()
    assert (tmp_path / "r.csv").read_text().count("\n") == 2


def test_random_button_adds_a_call(tmp_path):
    gui = Gui(CFG, str(tmp_path / "r.csv"))
    click(gui, gui.floor_click_pos(0))
    buttons = dict((a, r) for r, a in gui.menu_buttons())
    click(gui, buttons["random"].center)
    assert gui.engine.pending_count() == 1
    gui.finish()


def test_escape_cancels_then_ends_the_run(tmp_path):
    gui = Gui(CFG, str(tmp_path / "r.csv"))
    esc = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)
    click(gui, gui.floor_click_pos(2))
    gui.handle_event(esc)
    assert gui.picker.source is None and not gui.end_requested
    gui.handle_event(esc)
    assert gui.end_requested and not gui.quit_requested


def test_space_pauses_the_clock(tmp_path):
    gui = Gui(CFG, str(tmp_path / "r.csv"))
    gui.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
    gui.run_frame(1.0)
    assert gui.engine.now_ms == 0
    gui.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
    gui.run_frame(1.0)
    assert gui.engine.now_ms > 0


def test_speed_keys_are_clamped(tmp_path):
    gui = Gui(CFG, str(tmp_path / "r.csv"))
    up = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_UP)
    down = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN)
    for _ in range(100):
        gui.handle_event(up)
    assert gui.speed == 20.0
    for _ in range(100):
        gui.handle_event(down)
    assert gui.speed == 0.5


def test_menu_fits_the_window_at_64_floors_and_8_elevators(tmp_path):
    cfg = replace(CFG, floors=64, elevator_count=8)
    gui = Gui(cfg, str(tmp_path / "r.csv"))
    window = pygame.Rect(0, 0, 1000, 720)
    for floor in (0, 31, 63):
        click(gui, gui.floor_click_pos(floor))
        buttons = gui.menu_buttons()
        assert all(window.contains(r) for r, _ in buttons)
        actions = [a for _, a in buttons]
        assert "random" in actions and "cancel" in actions
        assert sorted(a for a in actions if isinstance(a, int)) == [f for f in range(64) if f != floor]
        gui.picker.cancel()
    gui.run_frame(0.1)  # drawing at this size must not crash


def test_gui_draws_riders_and_waiting_passengers(tmp_path):
    gui = Gui(replace(default_config(), calls_per_minute=0.0), str(tmp_path / "r.csv"))
    seen_riders = seen_waiting = False
    for _ in range(3000):
        gui.run_frame(0.05)
        seen_riders |= any(s.riders for s in gui.engine.snapshots())
        seen_waiting |= bool(gui.engine.waiting_by_floor())
        if seen_riders and seen_waiting:
            break
    assert seen_riders and seen_waiting
    gui.finish()


def test_close_mid_day_serves_everyone_and_writes_csv(tmp_path):
    out = tmp_path / "r.csv"
    gui = Gui(default_config(), str(out))
    for _ in range(40):
        gui.run_frame(0.05)
    gui.finish()
    assert gui.engine.passengers_finished == gui.engine.passenger_total == 50
    rows = out.read_text().splitlines()
    assert rows[0].endswith("passenger_id,leg")
    last_legs = {}
    for r in rows[1:]:
        f = r.split(",")
        last_legs[f[7]] = max(last_legs.get(f[7], 0), int(f[8]))
    assert len(last_legs) == 50


def test_64_floors_8_elevators_500_passengers_draws(tmp_path):
    cfg = replace(default_config(), floors=64, elevator_count=8, passenger_count=500)
    gui = Gui(cfg, str(tmp_path / "r.csv"))
    for _ in range(200):
        gui.run_frame(0.1)
    gui.finish()
    assert gui.engine.passengers_finished == 500


def test_panel_shows_passenger_progress(tmp_path):
    gui = Gui(default_config(), str(tmp_path / "r.csv"))
    assert "Passengers 0/50" in gui.panel_lines()
    gui.finish()
    assert "Passengers 50/50" in gui.panel_lines()


def test_gui_stalled_drain_still_writes_csv(monkeypatch, tmp_path):
    import elevator_sim.engine as engine_module

    monkeypatch.setattr(engine_module, "_DRAIN_LIMIT_MS", 1000)
    out = tmp_path / "r.csv"
    pygame.init()
    pygame.event.clear()
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, unicode=""))
    with pytest.raises(RuntimeError):
        run_gui(default_config(), out_path=str(out), max_frames=5)
    assert out.read_text().startswith("id,call_time")


def test_floor_totals_count_waiting_and_resting_passengers(tmp_path):
    gui = Gui(replace(default_config(), calls_per_minute=0.0), str(tmp_path / "r.csv"))
    assert gui.floor_totals() == {0: (0, 50)}  # floor -> (waiting, resting)
    for _ in range(600):
        gui.run_frame(0.05)
    totals = gui.floor_totals()
    assert any(w > 0 for w, _ in totals.values()) and any(r > 0 for _, r in totals.values())
    gui.finish()


def test_escape_ends_the_run_without_quitting(tmp_path):
    gui = Gui(CFG, str(tmp_path / "r.csv"))
    gui.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
    assert gui.end_requested and not gui.quit_requested


def test_window_close_ends_the_run_and_quits(tmp_path):
    gui = Gui(CFG, str(tmp_path / "r.csv"))
    gui.handle_event(pygame.event.Event(pygame.QUIT))
    assert gui.end_requested and gui.quit_requested


def test_run_ends_by_itself_at_the_end_of_the_day(tmp_path):
    gui = Gui(replace(CFG, duration_ms=2000), str(tmp_path / "r.csv"))
    for _ in range(100):
        gui.run_frame(0.1)
        if gui.end_requested:
            break
    assert gui.end_requested


def test_finish_returns_the_run_summary(tmp_path):
    gui = Gui(CFG, str(tmp_path / "r.csv"))
    summary = gui.finish()
    assert summary["passenger_mean_ms"] is None and summary["passenger_total"] == 0


def post(k, ch=""):
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=k, unicode=ch))


def test_run_gui_start_run_end_run_then_quit(tmp_path):
    out = tmp_path / "r.csv"
    pygame.init()
    pygame.event.clear()
    post(pygame.K_RETURN)  # start screen: start
    run_gui(replace(default_config(), passenger_count=0), out_path=str(out), max_frames=3)
    assert out.read_text().startswith("id,call_time")


def test_finish_shows_a_finishing_message_before_it_drains(tmp_path):
    gui = Gui(CFG, str(tmp_path / "r.csv"))
    seen = []
    real = gui.engine.drain
    gui.engine.drain = lambda: (seen.append(gui.finishing), real())[1]
    gui.finish()
    assert seen == [True]


@pytest.mark.parametrize("cars", [10, 20, 30])
def test_every_elevator_column_stays_inside_the_building_area(tmp_path, cars):
    from elevator_sim.gui import BUILD_W, LABEL_W

    pygame.init()
    pygame.display.set_mode((1000, 720))
    gui = Gui(replace(CFG, elevator_count=cars), str(tmp_path / "r.csv"))
    label_x = LABEL_W + cars * gui._col_w + 14
    assert label_x + 5 + 8 * 12 + 30 <= BUILD_W - 62  # figures and +N end before the 'N here' label
    for _ in range(10):
        gui.run_frame(0.5)
    gui.draw()
