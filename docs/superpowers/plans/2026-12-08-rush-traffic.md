# Rush-hour Traffic Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans or superpowers:subagent-driven-development.

**Goal:** A `rush` pattern with morning, lunch and evening peaks, switchable from config, CLI and start screen.

**Spec:** `docs/superpowers/specs/2026-12-08-rush-traffic-design.md`

## Global Constraints

- `passengers.pattern` in `{"burst", "rush"}`, default `"burst"` (`SimulationConfig.pattern`); error names `passengers.pattern`.
- Windows (fractions of `duration_ms`): morning 0.00 to 0.20, lunch 0.40 to 0.55, evening 0.78 to 0.95; triangular within each; last scheduled call at most 95% of the day.
- Calls are due at `max(arrival, scheduled)`.
- Run tests with `py -m pytest`.

## Review Focus

- `moves = 2`, `moves = 3` (one middle call), large `moves` (many middle calls, sorted); very short days; `passenger_count = 0`.
- A passenger who arrives after their next scheduled time (heavy load): the call happens at once, never in the past.

### Task 1: Config, schedules and population

**Files:** `src/elevator_sim/config.py`, `src/elevator_sim/schedule.py`; tests `tests/unit/test_config.py`, `tests/unit/test_schedule.py`.

**Interfaces:** `SimulationConfig.pattern: str = "burst"`; JSON `passengers.pattern`; `Passenger.at_ms: tuple[int, ...] | None = None`.

- [ ] Failing tests: config accepts both patterns and rejects `"x"`; for `rush`, over several seeds and `moves` 2, 3, 6: `at_ms` has `moves` entries, is sorted, first in the morning window, last in the evening window, middle ones in the lunch window, all within `duration_ms * 95 // 100`, floors start and end at 0 with consecutive floors different; the same seed gives equal passengers and a different seed a different list; `burst` output is unchanged (`at_ms is None`); `Population` with `at_ms`: first call due at `at_ms[0]`, and after an arrival at 100 000 ms with the next scheduled time 50 000 the next call is due at 100 000, with scheduled 150 000 it is due at 150 000.
- [ ] Verify fail; implement; full suite; commit.

### Task 2: CLI, start screen, compare

**Files:** `src/elevator_sim/cli.py`, `src/elevator_sim/settings_form.py`, `src/elevator_sim/start_screen.py`; tests.

- [ ] Failing tests: `--pattern rush` changes a headless run and `--pattern x` exits 2 naming `--pattern`; `--compare --pattern rush` runs; `StartForm.rush` bool builds `pattern`; the start screen toggle flips it and draws.
- [ ] Verify fail; implement; full suite; commit.

### Task 3: Measurement and docs

- [ ] Measure (`--compare --pattern rush`, with `--parking none` and `lobby`, passengers 50 to 300, seeds 42 and 7); put the results table and a short reading in the README; update SRS config block, Software_Components, GUI checklist; full suite; commit.
