import os

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
pygame = pytest.importorskip("pygame", reason="pygame-ce is not installed")

from dataclasses import replace  # noqa: E402

from elevator_sim.config import default_config  # noqa: E402
from elevator_sim.gui import Gui, run_gui  # noqa: E402

CFG = replace(default_config(), calls_per_minute=0.0)


def click(gui, pos):
    gui.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1))


def test_run_gui_for_a_few_frames_writes_csv(tmp_path):
    out = tmp_path / "r.csv"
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


def test_escape_cancels_then_quits(tmp_path):
    gui = Gui(CFG, str(tmp_path / "r.csv"))
    esc = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)
    click(gui, gui.floor_click_pos(2))
    gui.handle_event(esc)
    assert gui.picker.source is None and not gui.quit_requested
    gui.handle_event(esc)
    assert gui.quit_requested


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
