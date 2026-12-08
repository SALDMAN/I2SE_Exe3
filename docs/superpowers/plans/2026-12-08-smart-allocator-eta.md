# Smart Allocator Step 1 (ETA plus load) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Register a `smart` allocator that gives each call to the elevator with the lowest estimated arrival time plus a load penalty, and beat round robin on average wait per passenger.

**Architecture:** A pure `EtaAllocator` in `allocation/eta.py` using `MotionModel` and door timings from the config. `create_allocator` gains an optional config. The start screen's Smart option turns on by registration alone. A headless `--algorithm` flag allows quick comparisons.

**Tech Stack:** Python 3.11+, pytest (existing).

**Spec:** `docs/superpowers/specs/2026-12-08-smart-allocator-eta-design.md`

## Global Constraints

- Key `smart`, label "Smart"; allocator class `EtaAllocator` in `src/elevator_sim/allocation/eta.py`.
- Cost = `travel_ms(round(distance)) + stops_passed * (open_ms + min_dwell_ms + close_ms) + LOAD_PENALTY_MS * (riders + queue)`, `LOAD_PENALTY_MS = 2000`; lowest cost wins, ties to the lowest elevator id.
- The allocator sees only the call, snapshots and the time; deterministic; no engine change.
- Run tests with `py -m pytest`.

## Review Focus

- One elevator only: always returns that elevator.
- Call whose source is the floor the car is on, with doors open or closed: no crash, valid id.
- Car in mid-trip (fractional position) and idle car at the same floor: choice stays valid and deterministic.
- `create_allocator("smart")` without a config: refused with a clear `ValueError`, not an `AttributeError` later.
- The returned id is always one of the snapshot ids, on any input.

---

### Task 1: EtaAllocator and registration

**Files:**
- Create: `src/elevator_sim/allocation/eta.py`
- Modify: `src/elevator_sim/allocation/__init__.py`, `src/elevator_sim/cli.py`, `src/elevator_sim/gui.py`
- Test: `tests/unit/test_eta_allocator.py` (create), `tests/unit/test_algorithms.py`, `tests/unit/test_settings_form.py`, `tests/scenarios/test_start_screen.py`

**Interfaces:**
- Produces: `EtaAllocator(cfg: SimulationConfig)` implementing `Allocator.allocate(call, elevators, now_ms) -> int`; `LOAD_PENALTY_MS = 2000` in `eta.py`.
- Produces: `create_allocator(name: str, cfg: SimulationConfig | None = None) -> Allocator`; for `smart` a missing `cfg` raises `ValueError` mentioning `smart`. `algorithm_options()` now reports smart available.
- `cli.py` and `gui.py` pass `cfg` to `create_allocator`.

- [ ] **Step 1: Write failing tests** in `tests/unit/test_eta_allocator.py`, building `ElevatorSnapshot` by hand (a helper `snap(id, floor, direction=0, riders=(), queue=(), position=None)`; default config; `Call(id, time_ms, src, dst)`):
  - two idle cars at floors 0 and 8, call 7 to 3: returns the car at 8.
  - a car at floor 2 moving up with one rider to 12 versus an idle car at floor 14, call 5 to 9: returns the moving car (arrival on the way beats a far idle car).
  - a car at floor 8, direction +1, rider to 15, versus an idle car at floor 0, call 5 to 2 (down): returns the idle car (the first must finish its sweep up and come back).
  - a car with 5 riders (capacity 5) at floor 4, direction +1, destinations all at 10, versus an idle car at floor 9, call 5 to 8: returns the idle car.
  - stops add time: car A at floor 0, direction +1, riders to 2, 3 and 4, versus car B idle at floor 1, call 5 to 9: returns car B.
  - identical idle cars at the same floor: returns the lowest id.
  - a single elevator: returns its id; a call whose source is the car's own floor returns a valid id.
  - `create_allocator("smart")` without a config raises `ValueError` mentioning `smart`; with `default_config()` returns an `EtaAllocator`.
  - Update existing tests: `algorithm_options()` expects `AlgorithmOption("smart", "Smart", True)`; in `test_algorithms.py` replace the "smart cannot be created" test with the one above; in `test_settings_form.py` change the unavailable-algorithm test to use the key `"nope"` and keep `StartForm(default_config(), algorithm="smart").build()` valid with `allocator_method == "smart"`; in `test_start_screen.py` clicking Smart now selects it (`form.algorithm == "smart"`).
- [ ] **Step 2: Run to verify they fail**: `py -m pytest tests/unit/test_eta_allocator.py -v`. Expected: FAIL (import error).
- [ ] **Step 3: Implement** `EtaAllocator` as in the spec's "The estimate" (stops are rider destinations plus queued sources; the on-the-way test; the sweep-then-return path; fractional position rounded for distance), the factory change (registry values become callables taking the optional config) and the `cli.py` / `gui.py` call sites.
- [ ] **Step 4: Run the full suite**: `py -m pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit**: `git add -A && git commit -m "feat: smart allocator, estimated arrival plus load penalty"`

---

### Task 2: Headless --algorithm flag

**Files:**
- Modify: `src/elevator_sim/cli.py`
- Test: `tests/scenarios/test_cli.py`

**Interfaces:**
- Consumes: `create_allocator`, `algorithm_options` (Task 1).
- Produces: `--algorithm KEY` (default: the config's `allocator.method`); an unknown or unavailable key exits with code 2 and `error: ...`.

- [ ] **Step 1: Write failing tests:** `main(["--headless", "--duration-s", "600", "--algorithm", "smart", "--out", path])` returns 0 and writes the CSV; `--algorithm nope` returns 2 with `nope` on stderr.
- [ ] **Step 2: Run to verify they fail**: `py -m pytest tests/scenarios/test_cli.py -v`.
- [ ] **Step 3: Implement** the flag, applied with `dataclasses.replace(cfg, allocator_method=...)` before `create_allocator`.
- [ ] **Step 4: Run the full suite**: `py -m pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit**: `git add -A && git commit -m "feat: --algorithm option for headless runs"`

---

### Task 3: Acceptance test and docs

**Files:**
- Test: `tests/scenarios/test_smart_vs_round_robin.py` (create)
- Modify: `src/elevator_sim/allocation/eta.py` (only `LOAD_PENALTY_MS`, if needed), `README.md`, `docs/Software_Components.md`, `docs/SRS.md` if it lists the algorithms

- [ ] **Step 1: Write the acceptance tests:** on the default config with `passenger_count=100` and seeds 42 and 7, run the engine headlessly to the end of the day and `drain()` for `round_robin` and for `smart`. Assert: every passenger finishes under both; no elevator ever carries more than its capacity (check the snapshots at each step of a smart run); and the smart `run_summary()["passenger_mean_ms"]` is lower than round robin's for both seeds. Print the two means in the assertion message.
- [ ] **Step 2: Run it**: `py -m pytest tests/scenarios/test_smart_vs_round_robin.py -v`. Expected: PASS. If the mean comparison fails, tune only `LOAD_PENALTY_MS` (try 0, 1000, 4000, 8000) and keep the value that passes both seeds; record the tried values and results in the commit message. If no value passes, stop and report the numbers rather than weakening the test.
- [ ] **Step 3: Update the docs:** README (Smart is available; the `--algorithm` flag; how to compare two runs), Software_Components (`EtaAllocator`, the factory's config argument, the estimate in section 3.2), and the GUI checklist if it mentions Smart being disabled.
- [ ] **Step 4: Run the full suite**: `py -m pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit**: `git add -A && git commit -m "feat: smart beats round robin on the seeded scenario; docs"`
