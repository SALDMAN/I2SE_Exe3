# Start Screen, Algorithm Choice and Schedule Parameters Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A pygame start screen where the user picks the algorithm and sets simulation parameters, runs, and returns to the start screen with results; schedules use one delay value with ±5% jitter and always fit 95% of the day.

**Architecture:** Schedule parameters and the fit rule live in `config.py` (pure, testable). A pure `settings_form.py` turns typed text into a validated `SimulationConfig`. A pygame `start_screen.py` draws the form and results; `run_gui` becomes a loop start screen → run → start screen. The engine gains a per-passenger average.

**Tech Stack:** Python 3.11+, pygame-ce, pytest (all existing, no new dependencies).

**Spec:** `docs/superpowers/specs/2026-12-08-start-screen-design.md`

## Global Constraints

- Delay between moves: one base value; each gap varies by up to 5% either side (`DELAY_JITTER_PERCENT = 5`).
- Every schedule's last planned call is at most 95% of the day (`END_MARGIN_PERCENT = 5`); if tasks × delay do not fit, the delay is shrunk silently (rounded down to whole ms) and the start screen shows the delay actually used. Sizing uses the worst case: max start offset plus `moves - 1` gaps at the top of the jitter band.
- A day too short to fit even the start offset inside 95% is rejected with a message.
- Limits: passengers 0 or 10 to 500; tasks (moves) at least 2; delay at least 0 s; floors 2 to 64; day length positive seconds; elevators 1 to 10; passengers per elevator 1 to 20; seed any integer. 2 floors allow only 2 tasks.
- Algorithms: "stupid" = existing round robin (key `round_robin`); "smart" is listed but disabled until registered (key `smart`).
- Average waiting time per passenger: scheduled passengers only (not clicked/random calls), mean of each passenger's summed waits, from the drained result; "n/a" with 0 passengers. The per-call mean and max are still shown.
- Run ends by itself at end of day; Escape in a run ends it early the same way (no longer quits); Escape on the start screen or closing the window quits. Settings stay filled in on return.
- Each GUI run writes a new CSV `results_<algorithm key>_<YYYYmmdd-HHMMSS>.csv` unless `--out` was given. Headless keeps `--out` (default `results.csv`).
- Passenger generation depends only on seed and parameters, never on the algorithm.
- JSON keys `passengers.min_moves`, `max_moves`, `min_delay_s`, `max_delay_s` are removed; `passengers.moves` and `passengers.delay_s` replace them.
- Run tests with `py -m pytest`.

## Review Focus

- 2 floors with 3 or more tasks: refused with a message naming the fields (config and form).
- Day too short for the start offset (e.g. 10 s with the default 10 s offset): refused, not a crash.
- Delay 0: valid; all gaps are 0 and the run completes.
- Text fields left empty, non-numeric or out of range: Start does nothing and the message names the field.
- 0 scheduled passengers: results show "n/a" for the per-passenger average, not a crash or 0.
- Same seed and parameters produce identical passengers regardless of the algorithm key.
- Smart is selected or clicked while unavailable: cannot start.

---

### Task 1: Schedule model, fit rule and validation in config

**Files:**
- Modify: `src/elevator_sim/config.py`, `src/elevator_sim/schedule.py`, `config/simulation.json`
- Test: `tests/unit/test_config.py`, `tests/unit/test_schedule.py`

**Interfaces:**
- Produces in `config.py`:
  - `DELAY_JITTER_PERCENT = 5`, `END_MARGIN_PERCENT = 5`
  - `SimulationConfig` loses `min_moves`, `max_moves`, `min_delay_ms`, `max_delay_ms`; gains `moves: int = 4` and `delay_ms: int = 300_000`
  - `effective_delay_ms(cfg: SimulationConfig) -> int`
  - `validate_config(cfg: SimulationConfig) -> None` (raises `ConfigError`)
- `load_config` accepts `passengers.moves` (int, min 2) and `passengers.delay_s` (num, min 0, converted to ms) and calls `validate_config` at the end, replacing its inline checks.
- `generate_passengers(cfg)` signature unchanged.

- [ ] **Step 1: Write failing tests**
  - `test_config.py`: defaults are `moves == 4` and `delay_ms == 300_000`; the old keys are rejected as unknown; `passengers.moves: 1` is rejected naming `passengers.moves`.
  - `test_config.py`: `validate_config` raises `ConfigError` mentioning `building.floors` for `floors=2, moves=3`, and accepts `floors=2, moves=2`.
  - `test_config.py`: `effective_delay_ms` returns the entered delay when it fits (defaults) and a smaller value when not: `moves=6, delay_ms=720_000, duration_ms=3_600_000` gives a delay `d` with `10_000 + 5 * (d * 105 // 100) <= 3_420_000` and `d < 720_000`. `duration_ms=10_000` raises `ConfigError`. `delay_ms=0` returns 0.
  - `test_schedule.py` (replace the old min/max-range assertions): for several seeds and settings (including a shrunk case), every passenger has `moves` moves, `floors[0] == floors[-1] == 0`, consecutive floors differ, the first delay is within `0..max_start_delay_ms`, every later delay is within `d * 95 // 100 .. d * 105 // 100` for `d = effective_delay_ms(cfg)`, and `sum(delays)` is at most `duration_ms * 95 // 100`. A test that `generate_passengers(cfg) == generate_passengers(replace(cfg, allocator_method="smart"))`.

- [ ] **Step 2: Run to verify they fail**
  Run: `py -m pytest tests/unit/test_config.py tests/unit/test_schedule.py -v`. Expected: FAIL.

- [ ] **Step 3: Implement**
  - `effective_delay_ms`: `limit = duration_ms * (100 - END_MARGIN_PERCENT) // 100`; if `limit < max_start_delay_ms` raise `ConfigError("run.duration_s: too short for the schedule start offset")`; `per_gap = (limit - max_start_delay_ms) // (moves - 1)`; `fit = per_gap * 100 // (100 + DELAY_JITTER_PERCENT)`; return `min(delay_ms, fit)`.
  - `validate_config`: move the existing post-load checks here (passenger count, start floor), add the 2-floor rule (`ConfigError` naming `building.floors` and `passengers.moves`) and call `effective_delay_ms`.
  - `generate_passengers`: `moves = cfg.moves`; first delay `rng.randint(0, cfg.max_start_delay_ms)`; later gaps `rng.randint(d * 95 // 100, d * 105 // 100)` with `d = effective_delay_ms(cfg)`.
  - Update `config/simulation.json` to `"moves": 4, "delay_s": 300` and remove the old keys; update the field lists in the existing config tests that referenced them.

- [ ] **Step 4: Run the full suite**
  Run: `py -m pytest -q`. Expected: all pass (fix any other test that used the removed fields).

- [ ] **Step 5: Commit**
  `git add -A && git commit -m "feat: one delay with 5% jitter; schedules fit 95% of the day"`

---

### Task 2: Per-passenger average and run summary

**Files:**
- Modify: `src/elevator_sim/metrics.py`, `src/elevator_sim/engine.py`, `src/elevator_sim/cli.py`
- Test: `tests/unit/test_metrics.py`, `tests/scenarios/test_engine.py`

**Interfaces:**
- Produces in `metrics.py`: `passenger_mean_wait_ms(served: list[ServedCall], scheduled_total: int) -> int | None` (sum of waits per passenger id `< scheduled_total`, mean over `scheduled_total`; `None` when `scheduled_total == 0`; a scheduled passenger with no served call counts as 0).
- Produces on `SimulationEngine`: `run_summary() -> dict` with keys `count`, `mean_ms`, `max_ms` (from `metrics.summary()`), `passengers_finished`, `passenger_total`, `passenger_mean_ms` (int or `None`).
- `cli.run_headless` returns `engine.run_summary()` (same keys it returned before, plus `passenger_mean_ms`).

- [ ] **Step 1: Write failing tests**
  - `test_metrics.py`: served calls for passenger 0 with waits 10 000 and 20 000 ms, passenger 1 with 30 000, and a one-off call with passenger id 5 and scheduled_total 2 gives `passenger_mean_ms == 30_000`; `scheduled_total=0` gives `None`; a scheduled passenger with no calls lowers the mean.
  - `test_engine.py`: after `run_until` and `drain` on a small seeded run, `run_summary()["passenger_mean_ms"]` equals the value computed from `engine.served()` and `passengers_finished == passenger_total`; with `passenger_count=0` it is `None`.

- [ ] **Step 2: Run to verify they fail**
  Run: `py -m pytest tests/unit/test_metrics.py tests/scenarios/test_engine.py -v`. Expected: FAIL.

- [ ] **Step 3: Implement** the function and method above; `run_headless` uses `run_summary()`.

- [ ] **Step 4: Run the full suite**
  Run: `py -m pytest -q`. Expected: all pass.

- [ ] **Step 5: Commit**
  `git add -A && git commit -m "feat: average waiting time per passenger and a run summary"`

---

### Task 3: Algorithm options

**Files:**
- Modify: `src/elevator_sim/allocation/__init__.py`
- Test: `tests/unit/test_algorithms.py` (create)

**Interfaces:**
- Produces: `class AlgorithmOption(NamedTuple)` with `key: str`, `label: str`, `available: bool`; `algorithm_options() -> list[AlgorithmOption]` returning, in order, `("round_robin", "Stupid", True)` and `("smart", "Smart", False)`. `available` is `key in _REGISTRY`, so registering a smart allocator under `smart` later enables it. `create_allocator` is unchanged.

- [ ] **Step 1: Write failing test** that `algorithm_options()` equals the two options above, and that `create_allocator("smart")` still raises `ValueError`.
- [ ] **Step 2: Run to verify it fails**: `py -m pytest tests/unit/test_algorithms.py -v`.
- [ ] **Step 3: Implement** `AlgorithmOption` and `algorithm_options()`.
- [ ] **Step 4: Run to verify it passes**: `py -m pytest tests/unit/test_algorithms.py -v`.
- [ ] **Step 5: Commit**: `git add -A && git commit -m "feat: list algorithms for the start screen"`

---

### Task 4: Settings form (pure logic)

**Files:**
- Create: `src/elevator_sim/settings_form.py`
- Test: `tests/unit/test_settings_form.py`

**Interfaces:**
- Consumes: `SimulationConfig`, `validate_config`, `effective_delay_ms`, `ConfigError`, `check_passenger_count` from `config.py`; `algorithm_options` from `allocation`.
- Produces:
  - `FIELDS: tuple[FieldSpec, ...]` where `FieldSpec` is a frozen dataclass `(key, label, kind, minimum, maximum)`, in this order and with these keys: `passengers` (int, 0..500), `moves` (int, 2..), `delay_s` (num, 0..), `floors` (int, 2..64), `day_s` (num, >0), `elevators` (int, 1..10), `capacity` (int, 1..20), `seed` (int).
  - `class FormError(ValueError)`: message names the field label.
  - `class StartForm`: `__init__(self, base: SimulationConfig, algorithm: str = "round_robin")`; attributes `values: dict[str, str]` (initial text from `base`; seconds shown without a trailing `.0`) and `algorithm: str`; `set_value(key: str, text: str) -> None`; `build() -> SimulationConfig` (parses and range-checks each field, rejects an unavailable algorithm, applies everything onto `base` with `dataclasses.replace`, sets `allocator_method`, runs `validate_config`, wraps `ConfigError` as `FormError`); `delay_note() -> str | None` (text like `"delay used: 120 s"` when `effective_delay_ms` is below the entered delay, else `None`; `None` if the form does not currently build).

- [ ] **Step 1: Write failing tests**
  - Defaults round trip: `StartForm(default_config()).build() == default_config()`.
  - Each of these raises `FormError` whose message contains the field label: `passengers="9"`, `passengers="501"`, `moves="1"`, `delay_s="-1"`, `floors="65"`, `elevators="11"`, `capacity="21"`, `seed="abc"`, `day_s=""`.
  - `floors="2"` with `moves="3"` raises `FormError`; `floors="2", moves="2"` builds.
  - `day_s="10"` raises `FormError` (too short); `delay_s="0"` builds with `delay_ms == 0`.
  - `algorithm="smart"` raises `FormError`.
  - `delay_note()` is `None` for defaults and contains the shrunk delay in seconds for `moves="6", delay_s="720"`.
  - Built config carries the typed values (`elevator_count`, `elevator_capacity`, `floors`, `duration_ms`, `passenger_count`, `moves`, `delay_ms`, `seed`).

- [ ] **Step 2: Run to verify they fail**: `py -m pytest tests/unit/test_settings_form.py -v`.
- [ ] **Step 3: Implement** `settings_form.py` as specified.
- [ ] **Step 4: Run to verify they pass**: `py -m pytest tests/unit/test_settings_form.py -v`.
- [ ] **Step 5: Commit**: `git add -A && git commit -m "feat: settings form with validation"`

---

### Task 5: Start screen, run loop and CLI wiring

**Files:**
- Create: `src/elevator_sim/start_screen.py`
- Modify: `src/elevator_sim/gui.py`, `src/elevator_sim/output.py`, `src/elevator_sim/cli.py`
- Test: `tests/scenarios/test_start_screen.py` (create), `tests/scenarios/test_gui_smoke.py`, `tests/scenarios/test_cli.py`, `tests/unit/test_output.py`

**Interfaces:**
- Consumes: `StartForm`, `FIELDS`, `FormError` (Task 4); `algorithm_options` (Task 3); `engine.run_summary()` (Task 2).
- Produces:
  - `output.result_path(algorithm_key: str, now: datetime) -> str` returning `results_<key>_<YYYYmmdd-HHMMSS>.csv`.
  - `StartScreen(screen: pygame.Surface, form: StartForm, last_summary: dict | None = None, last_csv: str | None = None)` with `handle_event(event)`, `draw()`, and attributes `start_requested: bool`, `quit_requested: bool`, `error: str | None`. Mouse: click a field to focus it, click an algorithm to select it (clicking "Smart" while unavailable does nothing), click Start. Keyboard: typed characters, Backspace and Tab edit the focused field; Enter starts; Escape sets `quit_requested`. Start with an invalid form sets `error` (the `FormError` message) and does not set `start_requested`. `draw()` shows all fields, the algorithm choice (disabled one greyed out), `form.delay_note()`, the error, and the last results: average waiting per passenger (or "n/a"), mean and max wait per call, calls served, passengers finished of total, and the CSV file name.
  - `Gui`: Escape with no open menu sets `end_requested` instead of `quit_requested`; a `QUIT` event sets both; `run_frame` sets `end_requested` when `engine.now_ms >= cfg.duration_ms`; `finish()` still drains and writes the CSV and now returns `engine.run_summary()`; `Gui` no longer calls `pygame.quit()`.
  - `run_gui(cfg, out_path: str | None = None, max_frames: int | None = None)` becomes the loop: start screen (form prefilled from `cfg`, algorithm from `cfg.allocator_method`) → on Start, a `Gui` run with the built config and CSV path `out_path` or `result_path(...)` → `finish()` → back to the start screen with the summary and CSV name. Leaves the loop when the start screen or a run requests quit, or after `max_frames` total frames, always ending with `pygame.quit()` and (if a run was in progress) `finish()`.
  - CLI: `--out` defaults to `None`; headless uses `args.out or "results.csv"`; the GUI passes `args.out` through. Headless prints `note: delay shortened to N s to fit the day` when `effective_delay_ms(cfg) < cfg.delay_ms`.

- [ ] **Step 1: Write failing tests**
  - `test_output.py`: `result_path("round_robin", datetime(2026, 12, 8, 14, 30, 5)) == "results_round_robin_20261208-143005.csv"`.
  - `test_start_screen.py` (dummy SDL driver as in `test_gui_smoke.py`): typing into a focused field changes `form.values`; Start with defaults sets `start_requested` and no `error`; Start with `passengers` set to `"9"` sets `error` containing "assengers" and not `start_requested`; clicking "Smart" leaves the algorithm unchanged; Escape sets `quit_requested`; `draw()` runs with and without a `last_summary`, including `passenger_mean_ms=None` (renders "n/a").
  - `test_gui_smoke.py`: Escape with no menu open sets `end_requested` and leaves `quit_requested` False; `QUIT` sets both; a `Gui` whose config has `duration_ms=1_000` sets `end_requested` after enough frames; `finish()` returns a dict with `passenger_mean_ms`. Update the existing tests whose expectations change (quit on Escape, `run_gui` signature).
  - `test_gui_smoke.py`: `run_gui(cfg, out_path=..., max_frames=N)` with posted events (Enter to start, then Escape to end the run, then Escape to quit) writes the CSV and returns, with `pygame.quit()` run.
  - `test_cli.py`: headless prints the shortened-delay note for `moves=6` and a long delay via a config file; the existing headless tests still pass.

- [ ] **Step 2: Run to verify they fail**: `py -m pytest tests/unit/test_output.py tests/scenarios -v`.
- [ ] **Step 3: Implement** the interfaces above; keep the live view drawing unchanged and update its hint text to "Esc: cancel/end run".
- [ ] **Step 4: Run the full suite**: `py -m pytest -q`. Expected: all pass.
- [ ] **Step 5: Run the app and check by eye** (`py -m elevator_sim`): the start screen appears, a run starts, ends with Escape, and the results show on the start screen. Report what was seen.
- [ ] **Step 6: Commit**: `git add -A && git commit -m "feat: start screen, algorithm choice and run loop"`

---

### Task 6: Documentation

**Files:**
- Modify: `README.md`, `docs/SRS.md`, `docs/Software_Components.md`, `docs/gui-checklist.md`

- [ ] **Step 1:** Update the docs so they match the code. README: new features (start screen, algorithm choice, schedule parameters, 5% rule, per-passenger average, per-run CSV name), the `passengers.moves` / `passengers.delay_s` keys, the Escape behaviour and `--out`. SRS and Software_Components: replace `min_moves`/`max_moves`/`min_delay_*`/`max_delay_*` with `moves`/`delay_*`, add the new components (`settings_form`, `start_screen`). GUI checklist: add start-screen and run-end items.
- [ ] **Step 2:** Run `py -m pytest -q`. Expected: all pass.
- [ ] **Step 3: Commit**: `git add -A && git commit -m "docs: start screen, schedule parameters and results"`
