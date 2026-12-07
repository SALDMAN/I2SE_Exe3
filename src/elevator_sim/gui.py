"""pygame window: building, elevators, waiting passengers, live metrics, click-to-add."""
from __future__ import annotations

import random

import pygame

from .allocation import create_allocator
from .call_picker import CallPicker
from .config import SimulationConfig
from .engine import SimulationEngine
from .gui_layout import floor_row_top, y_to_floor
from .output import write_csv
from .pacing import Pacer

WIDTH, HEIGHT = 1000, 720
TOP, AREA_H = 8, 704  # building area: y from TOP to TOP + AREA_H
BUILD_W = 620
LABEL_W = 50
PANEL_X = 640
MENU_Y = 330
SPEED_MIN, SPEED_MAX, SPEED_STEP = 0.5, 20.0, 0.5

BG = (24, 26, 32)
LINE = (52, 56, 66)
TEXT = (225, 228, 235)
DIM = (140, 146, 160)
CAR_CLOSED = (80, 130, 220)
CAR_OPEN = (110, 200, 120)
CAR_CARRY = (230, 170, 70)
WAITING = (200, 120, 200)
RESTING = (80, 150, 255)
RIDER = (30, 30, 40)
MAX_FIGURES = 8
BUTTON = (60, 66, 82)
BUTTON_RANDOM = (70, 120, 90)
BUTTON_CANCEL = (120, 70, 70)


class Gui:
    def __init__(self, cfg: SimulationConfig, out_path: str) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Elevator simulation")
        self._font = pygame.font.Font(None, 22)
        self._small = pygame.font.Font(None, 17)
        self.cfg = cfg
        self.out_path = out_path
        self.engine = SimulationEngine(cfg, create_allocator(cfg.allocator_method))
        self.pacer = Pacer(cfg.step_ms, cfg.speed)
        self.picker = CallPicker(cfg.floors, random.Random(cfg.seed + 1))
        self.speed = cfg.speed
        self.paused = False
        self.quit_requested = False
        self._row = AREA_H // cfg.floors
        self._col_w = max(20, min(56, (BUILD_W - LABEL_W - 170) // cfg.elevator_count))

    # -- input -----------------------------------------------------------
    def floor_click_pos(self, floor: int) -> tuple[int, int]:
        """A pixel inside the given floor's row (used by tests and clicks)."""
        y = TOP + floor_row_top(floor, self.cfg.floors, AREA_H) + self._row // 2
        return (LABEL_W + 10, y)

    def menu_buttons(self) -> list[tuple[pygame.Rect, int | str]]:
        """Buttons of the destination menu; empty when no floor is selected."""
        if self.picker.source is None:
            return []
        dests = self.picker.destinations()
        top = MENU_Y + 34
        # Leave room for the Random/Cancel row, then use as many columns as the destinations need.
        rows_fit = max(1, (HEIGHT - top - 40) // 36)
        cols = max(4, -(-len(dests) // rows_fit))
        cell = (WIDTH - PANEL_X - 8) // cols
        buttons: list[tuple[pygame.Rect, int | str]] = []
        for i, dst in enumerate(dests):
            r = pygame.Rect(PANEL_X + (i % cols) * cell, top + (i // cols) * 36, cell - 6, 30)
            buttons.append((r, dst))
        y = top + -(-len(dests) // cols) * 36 + 4
        buttons.append((pygame.Rect(PANEL_X, y, 112, 30), "random"))
        buttons.append((pygame.Rect(PANEL_X + 120, y, 112, 30), "cancel"))
        return buttons

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.quit_requested = True
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                if self.picker.source is not None:
                    self.picker.cancel()
                else:
                    self.quit_requested = True
            elif event.key == pygame.K_SPACE:
                self.paused = not self.paused
                self.pacer.set_paused(self.paused)
            elif event.key in (pygame.K_UP, pygame.K_DOWN):
                step = SPEED_STEP if event.key == pygame.K_UP else -SPEED_STEP
                self.speed = min(SPEED_MAX, max(SPEED_MIN, self.speed + step))
                self.pacer.set_speed(self.speed)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._click(event.pos)

    def _click(self, pos: tuple[int, int]) -> None:
        for rect, action in self.menu_buttons():
            if rect.collidepoint(pos):
                if action == "cancel":
                    self.picker.cancel()
                else:
                    call = self.picker.choose_random() if action == "random" else self.picker.choose(action)
                    if call is not None:
                        self.engine.add_call(*call)
                return
        x, y = pos
        if 0 <= x < BUILD_W:
            floor = y_to_floor(y - TOP, self.cfg.floors, AREA_H)
            if floor is not None:
                self.picker.click_floor(floor)

    # -- frame -----------------------------------------------------------
    def run_frame(self, dt_s: float) -> None:
        for _ in range(self.pacer.advance(dt_s)):
            self.engine.step()
        self.draw()

    def finish(self) -> None:
        """Serve the remaining calls (no waiting), then write the CSV."""
        try:
            self.engine.drain()
        finally:
            write_csv(self.engine.served(), self.out_path)

    # -- drawing ---------------------------------------------------------
    def _text(self, s: str, pos: tuple[int, int], color=TEXT, small=False) -> None:
        self.screen.blit((self._small if small else self._font).render(s, True, color), pos)

    def draw(self) -> None:
        cfg, row = self.cfg, self._row
        self.screen.fill(BG)
        for f in range(cfg.floors):
            y = TOP + floor_row_top(f, cfg.floors, AREA_H)
            pygame.draw.line(self.screen, LINE, (0, y), (BUILD_W, y))
            self._text(str(f), (8, y + row // 2 - 7), DIM)
            if f == self.picker.source:
                pygame.draw.rect(self.screen, (50, 60, 90), (0, y + 1, BUILD_W, row - 1), 2)
        snaps = self.engine.snapshots()
        waiting: dict[int, list[str]] = {}
        for s in snaps:
            for c in s.queue:
                waiting.setdefault(c.src, []).append(f"to {c.dst} (E{s.id})")
        label_x = LABEL_W + cfg.elevator_count * self._col_w + 14
        tall = row >= 24  # two dot lines per floor (waiting above, resting below) when rows are tall enough
        for f, (n_wait, n_rest) in self.floor_totals().items():
            y = TOP + floor_row_top(f, cfg.floors, AREA_H)
            cy = y + row // 2
            wy, ry = (cy - 6, cy + 6) if tall else (cy, cy)
            rx = label_x + 5 if tall else label_x + 5 + MAX_FIGURES * 12 + 40
            for i in range(min(n_wait, MAX_FIGURES)):  # waiting for a car
                pygame.draw.circle(self.screen, WAITING, (label_x + 5 + i * 12, wy), 4)
            if n_wait > MAX_FIGURES:
                self._text(f"+{n_wait - MAX_FIGURES}", (label_x + 5 + MAX_FIGURES * 12, wy - 6), DIM, small=True)
            for i in range(min(n_rest, MAX_FIGURES)):  # on the floor, not waiting for a car (blue)
                pygame.draw.circle(self.screen, RESTING, (rx + i * 12, ry), 4)
            if n_rest > MAX_FIGURES:
                self._text(f"+{n_rest - MAX_FIGURES}", (rx + MAX_FIGURES * 12, ry - 6), DIM, small=True)
            self._text(f"{n_wait + n_rest} here", (BUILD_W - 62, cy - 7), TEXT, small=True)
        for f, items in waiting.items():
            y = TOP + floor_row_top(f, cfg.floors, AREA_H)
            if row >= 24:  # assignment labels only when the rows are tall enough to read
                shown = items[:1] + ([f"+{len(items) - 1} more"] if len(items) > 1 else [])
                for i, t in enumerate(shown):
                    self._text(t, (label_x + MAX_FIGURES * 12 + 34, y + 2 + i * 15), DIM, small=True)
        for s in snaps:
            x = LABEL_W + s.id * self._col_w
            top = TOP + (cfg.floors - 1 - s.position) * row
            color = CAR_OPEN if s.doors_open else (CAR_CARRY if s.riders else CAR_CLOSED)
            pygame.draw.rect(self.screen, color, (x + 3, top + 2, self._col_w - 6, row - 4), border_radius=4)
            if row >= 16:
                self._text(f"E{s.id}", (x + 6, top + 3), BG, small=True)
            for i in range(len(s.riders)):  # one dot per rider, up to the capacity
                pygame.draw.circle(self.screen, RIDER, (x + 9 + i * 9, top + row - 8), 3)
            if s.direction:
                tip = top + 4 if s.direction > 0 else top + row - 4
                mx = x + self._col_w - 9
                pygame.draw.polygon(
                    self.screen, BG,
                    [(mx, tip), (mx - 4, tip + 6 * -s.direction), (mx + 4, tip + 6 * -s.direction)],
                )
        self._draw_panel()
        pygame.display.flip()

    def floor_totals(self) -> dict[int, tuple[int, int]]:
        """Per floor: (passengers waiting for a car, passengers resting between moves)."""
        waiting, resting = self.engine.waiting_by_floor(), self.engine.resting_by_floor()
        return {f: (waiting.get(f, 0), resting.get(f, 0)) for f in sorted(set(waiting) | set(resting))}

    def panel_lines(self) -> list[str]:
        m = self.engine.metrics.summary()
        secs = self.engine.now_ms // 1000
        return [
            f"Time   {secs // 60:02d}:{secs % 60:02d}",
            f"Speed  {self.speed:g}x" + ("  (paused)" if self.paused else ""),
            f"Passengers {self.engine.passengers_finished}/{self.engine.passenger_total}",
            f"Served {m['count']}",
            f"Pending {self.engine.pending_count()}",
            f"Mean wait {m['mean_ms'] / 1000:.1f} s",
            f"Max wait  {m['max_ms'] / 1000:.1f} s",
        ]

    def _draw_panel(self) -> None:
        for i, line in enumerate(self.panel_lines()):
            self._text(line, (PANEL_X, 16 + i * 24))
        self._text("Click a floor to add a call. Purple dots wait for a car,", (PANEL_X, 196), DIM, small=True)
        self._text("blue dots rest on the floor; dots in a car are riders.", (PANEL_X, 210), DIM, small=True)
        self._text("Space: pause   Up/Down: speed   Esc: cancel/quit", (PANEL_X, 228), DIM, small=True)
        if self.picker.source is not None:
            self._text(f"Call from floor {self.picker.source} to:", (PANEL_X, MENU_Y), TEXT)
            for rect, action in self.menu_buttons():
                color = BUTTON_RANDOM if action == "random" else BUTTON_CANCEL if action == "cancel" else BUTTON
                pygame.draw.rect(self.screen, color, rect, border_radius=4)
                label = str(action) if isinstance(action, int) else action.capitalize()
                img = self._small.render(label, True, TEXT)
                self.screen.blit(img, img.get_rect(center=rect.center))


def run_gui(cfg: SimulationConfig, out_path: str = "results.csv", max_frames: int | None = None) -> None:
    gui = Gui(cfg, out_path)
    clock = pygame.time.Clock()
    frames = 0
    try:
        while not gui.quit_requested and (max_frames is None or frames < max_frames):
            for event in pygame.event.get():
                gui.handle_event(event)
            gui.run_frame(clock.tick(60) / 1000)
            frames += 1
    finally:
        try:
            gui.finish()
        finally:
            pygame.quit()
