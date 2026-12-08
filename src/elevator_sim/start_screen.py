"""The start screen: choose the algorithm, set the parameters, start a run, read the last results."""
from __future__ import annotations

import pygame

from .allocation import algorithm_options
from .settings_form import FIELDS, FormError, StartForm

BG = (24, 26, 32)
TEXT = (225, 228, 235)
DIM = (140, 146, 160)
BOX = (44, 48, 60)
BOX_FOCUS = (70, 90, 140)
BUTTON = (60, 66, 82)
CHOSEN = (70, 120, 90)
START = (70, 120, 90)
ERROR = (230, 110, 110)
NOTE = (230, 170, 70)
ALLOWED = "0123456789.-"
ROW_H, FIELD_X, FIELD_Y = 38, 40, 130
LABEL_W, BOX_W = 280, 150
RESULT_X = 660


class StartScreen:
    def __init__(
        self,
        screen: pygame.Surface,
        form: StartForm,
        last_summary: dict | None = None,
        last_csv: str | None = None,
    ) -> None:
        self.screen = screen
        self.form = form
        self.last_summary = last_summary
        self.last_csv = last_csv
        self.start_requested = False
        self.quit_requested = False
        self.error: str | None = None
        self.focus: str | None = None
        self._fresh = False  # the first typed character replaces the whole field
        self._font = pygame.font.Font(None, 26)
        self._small = pygame.font.Font(None, 20)

    # -- geometry ----------------------------------------------------------
    def field_rects(self) -> dict[str, pygame.Rect]:
        return {
            f.key: pygame.Rect(FIELD_X + LABEL_W, FIELD_Y + i * ROW_H, BOX_W, 30)
            for i, f in enumerate(FIELDS)
        }

    def algorithm_rects(self) -> dict[str, pygame.Rect]:
        return {
            o.key: pygame.Rect(FIELD_X + i * 170, 70, 160, 36)
            for i, o in enumerate(algorithm_options())
        }

    def parking_rect(self) -> pygame.Rect:
        return pygame.Rect(FIELD_X, FIELD_Y + len(FIELDS) * ROW_H + 6, 240, 30)

    def delay_hint(self) -> str | None:
        return "ignored in rush hours" if self.form.rush else None

    def pattern_rect(self) -> pygame.Rect:
        return pygame.Rect(FIELD_X + 250, FIELD_Y + len(FIELDS) * ROW_H + 6, 190, 30)

    def reassign_rect(self) -> pygame.Rect:
        return pygame.Rect(FIELD_X + 450, FIELD_Y + len(FIELDS) * ROW_H + 6, 190, 30)

    def start_rect(self) -> pygame.Rect:
        return pygame.Rect(FIELD_X, FIELD_Y + len(FIELDS) * ROW_H + 56, 200, 44)

    # -- input -------------------------------------------------------------
    def _focus(self, key: str | None) -> None:
        self.focus, self._fresh = key, key is not None

    def _start(self) -> None:
        try:
            self.form.build()
        except FormError as e:
            self.error = str(e)
            return
        self.error = None
        self.start_requested = True

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.quit_requested = True
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for option in algorithm_options():
                if option.available and self.algorithm_rects()[option.key].collidepoint(event.pos):
                    self.form.algorithm = option.key
            for key, rect in self.field_rects().items():
                if rect.collidepoint(event.pos):
                    self._focus(key)
                    return
            if self.reassign_rect().collidepoint(event.pos):
                self.form.reassign = not self.form.reassign
                self._focus(None)
            elif self.pattern_rect().collidepoint(event.pos):
                self.form.rush = not self.form.rush
                self._focus(None)
            elif self.parking_rect().collidepoint(event.pos):
                self.form.parking = not self.form.parking
                self._focus(None)
            elif self.start_rect().collidepoint(event.pos):
                self._start()
            else:
                self._focus(None)
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.quit_requested = True
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self._start()
            elif event.key == pygame.K_TAB:
                keys = [f.key for f in FIELDS]
                i = keys.index(self.focus) + 1 if self.focus in keys else 0
                self._focus(keys[i % len(keys)])
            elif self.focus is not None and event.key == pygame.K_BACKSPACE:
                self.form.set_value(self.focus, self.form.values[self.focus][:-1])
                self._fresh = False
            elif self.focus is not None and event.unicode and event.unicode in ALLOWED:
                old = "" if self._fresh else self.form.values[self.focus]
                self.form.set_value(self.focus, old + event.unicode)
                self._fresh = False

    # -- drawing -----------------------------------------------------------
    def _text(self, s: str, pos: tuple[int, int], color=TEXT, small=False) -> None:
        self.screen.blit((self._small if small else self._font).render(s, True, color), pos)

    def draw(self) -> None:
        self.screen = pygame.display.get_surface() or self.screen
        self.screen.fill(BG)
        self._text("Elevator simulation", (FIELD_X, 20))
        self._text("Algorithm", (FIELD_X, 46), DIM, small=True)
        for option in algorithm_options():
            rect = self.algorithm_rects()[option.key]
            chosen = option.key == self.form.algorithm
            pygame.draw.rect(self.screen, CHOSEN if chosen else BUTTON, rect, border_radius=4)
            label = option.label if option.available else f"{option.label} (not yet)"
            color = TEXT if option.available else DIM
            img = self._small.render(label, True, color)
            self.screen.blit(img, img.get_rect(center=rect.center))
        for f in FIELDS:
            rect = self.field_rects()[f.key]
            self._text(f.label, (FIELD_X, rect.y + 6))
            pygame.draw.rect(self.screen, BOX_FOCUS if f.key == self.focus else BOX, rect, border_radius=4)
            self._text(self.form.values[f.key], (rect.x + 8, rect.y + 6))
        note = self.delay_hint() or self.form.delay_note()
        if note:
            self._text(note, (FIELD_X + LABEL_W + BOX_W + 14, self.field_rects()["delay_s"].y + 8), NOTE, small=True)
        park = self.parking_rect()
        pygame.draw.rect(self.screen, CHOSEN if self.form.parking else BUTTON, park, border_radius=4)
        label = "Park idle cars at lobby: " + ("on" if self.form.parking else "off")
        img = self._small.render(label, True, TEXT)
        self.screen.blit(img, img.get_rect(center=park.center))
        pat = self.pattern_rect()
        pygame.draw.rect(self.screen, CHOSEN if self.form.rush else BUTTON, pat, border_radius=4)
        label = "Traffic: " + ("rush hours" if self.form.rush else "burst")
        img = self._small.render(label, True, TEXT)
        self.screen.blit(img, img.get_rect(center=pat.center))
        rea = self.reassign_rect()
        pygame.draw.rect(self.screen, CHOSEN if self.form.reassign else BUTTON, rea, border_radius=4)
        label = "Re-assign calls: " + ("on" if self.form.reassign else "off")
        img = self._small.render(label, True, TEXT)
        self.screen.blit(img, img.get_rect(center=rea.center))
        start = self.start_rect()
        pygame.draw.rect(self.screen, START, start, border_radius=6)
        img = self._font.render("Start", True, TEXT)
        self.screen.blit(img, img.get_rect(center=start.center))
        if self.error:
            self._text(self.error, (FIELD_X, start.bottom + 14), ERROR, small=True)
        self._text("Click a field and type. Tab: next field. Enter: start. Esc: quit.", (FIELD_X, 690), DIM, small=True)
        self._draw_results()
        pygame.display.flip()

    def result_lines(self) -> list[str]:
        """The text of the last-run panel (empty without a previous run)."""
        s = self.last_summary
        if s is None:
            return []
        mean = s["passenger_mean_ms"]
        lines = [
            "Average wait per passenger: " + ("n/a" if mean is None else f"{mean / 1000:.1f} s"),
            f"Mean wait per call: {s['mean_ms'] / 1000:.1f} s",
            f"95th percentile wait: {s.get('p95_ms', 0) / 1000:.1f} s",
            f"Max wait: {s['max_ms'] / 1000:.1f} s",
            f"Calls served: {s['count']}",
            f"Passengers finished: {s['passengers_finished']}/{s['passenger_total']}",
        ]
        if self.last_csv:
            lines += ["Saved to:", self.last_csv]
        return lines

    def _draw_results(self) -> None:
        self._text("Last run", (RESULT_X, 46))
        lines = self.result_lines()
        if not lines:
            self._text("No run yet.", (RESULT_X, 80), DIM, small=True)
            return
        for i, line in enumerate(lines):
            self._text(line, (RESULT_X, 80 + i * 30), TEXT if i == 0 else DIM, small=i > 0)
