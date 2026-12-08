# Compare Runner and Clean-ups Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task.

**Goal:** A `--compare` mode that prints a table of all algorithms over a grid of scenarios, with p95 and gains, plus small clean-ups.

**Architecture:** `metrics.py` gains a percentile function; `engine.run_summary()` gains `p95_ms`; a new `compare.py` runs the grid and formats rows; `cli.py` dispatches `--compare`.

**Tech Stack:** Python 3.11+, pytest (existing).

**Spec:** `docs/superpowers/specs/2026-12-08-compare-runner-design.md`

## Global Constraints

- Percentile = nearest rank (smallest value with at least q% of values at or below it), 0 for an empty list.
- Gain = `(baseline - x) / baseline` on average wait per passenger; baseline `round_robin` always run.
- `--compare` is headless only; errors exit 2 with `error: ...` naming the option.
- Run tests with `py -m pytest`.

## Review Focus

- `--passengers-list` with 0 or invalid values; empty lists; unknown algorithm key.
- A scenario where the baseline has 0 average wait (no division by zero).
- p95 with 1 call, 20 calls, 0 calls.

---

### Task 1: p95 in the summary

**Files:** `src/elevator_sim/metrics.py`, `src/elevator_sim/engine.py`, `src/elevator_sim/start_screen.py`; tests `tests/unit/test_metrics.py`, `tests/scenarios/test_engine.py`, `tests/scenarios/test_start_screen.py`.

**Interfaces:** Produces `percentile_ms(values: list[int], q: float) -> int` in `metrics.py`; `run_summary()` gains `"p95_ms"` computed from served waiting times; the start screen shows `95th percentile wait: N s`.

- [ ] Step 1: failing tests: `percentile_ms([], 95) == 0`; `percentile_ms([5], 95) == 5`; for values 1..20 (ms), q=95 gives 19; q=100 gives 20; a drained engine's `run_summary()["p95_ms"]` equals `percentile_ms([s.waiting_ms for s in served], 95)`; start screen draws a summary containing `p95_ms`.
- [ ] Step 2: run to verify they fail. Step 3: implement. Step 4: `py -m pytest -q` all pass. Step 5: commit.

### Task 2: Compare runner

**Files:** create `src/elevator_sim/compare.py`; modify `src/elevator_sim/cli.py`; tests `tests/scenarios/test_compare.py`.

**Interfaces:** Produces `run_compare(cfg, algorithms, seeds, passenger_counts, elevator_counts) -> list[dict]` (one dict per row with keys `passengers, elevators, seed, algorithm, avg_passenger_wait_s, mean_call_wait_s, p95_call_wait_s, max_call_wait_s, finished, total, wall_s, gain_pct`; `gain_pct` is `None` for the baseline and when the baseline average is 0), `format_table(rows) -> str`, `write_compare_csv(rows, path)`. CLI flags as in the spec.

- [ ] Step 1: failing tests: two scenarios (e.g. passengers 10 and 20, seeds 1, 4 elevators, duration 600 s) give rows for round_robin, smart_eta and smart each with the right keys, `gain_pct is None` for the baseline, finished == total; `format_table` has a header and one line per row plus an average-gain line; `main(["--compare", "--passengers-list", "10", "--seeds", "1", "--duration-s", "600", "--out", csv])` returns 0, prints the table, writes the CSV with the header; errors: `--algorithms nope`, `--passengers-list a,b`, `--seeds ""` return 2 naming the option.
- [ ] Step 2: verify fail. Step 3: implement. Step 4: full suite. Step 5: commit.

### Task 3: Clean-ups

**Files:** `src/elevator_sim/cli.py`, `src/elevator_sim/models.py`, `src/elevator_sim/gui.py`, `docs/Software_Components.md`, `tests/scenarios/test_smart_vs_round_robin.py`, `tests/scenarios/test_replay.py`.

- [ ] Step 1: failing tests: `--help` output mentions `smart_eta`; a seeded randomized fidelity test in `test_replay.py` (50 trials, one-car engine with the Recorder allocator, 1 to 12 random calls at random gaps of 0 to 12 s, random capacity 1 to 5; replay at the last `add_call` equals the engine's arrivals for every call delivered after that moment); a GUI test that `Gui.finish()` draws a "Finishing" message before draining (monkeypatch `engine.drain` to assert a flag set by the draw).
- [ ] Step 2: verify fail. Step 3: implement: help text; comment in `models.py` ("while the doors are opening, `settle_in_ms` is only the time until they finish opening; use `opening_in_ms`"); the Finishing message and display flip before `drain()`; raise the 500-passenger limit to 60 s; docs list the five snapshot fields last and mark them optional. Step 4: full suite. Step 5: commit.
