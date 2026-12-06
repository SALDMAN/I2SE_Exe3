# Elevator Simulation Phase 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a real-time Python elevator simulation with a pygame GUI and a headless mode, using a deliberately simple round-robin allocator behind a pluggable interface.

**Architecture:** A pure-Python engine (no pygame import) advances in fixed 50 ms steps. A call generator and the GUI both feed calls into the engine, which asks an `Allocator` for an elevator and hands the call to that elevator's first-in-first-out queue. The GUI, a pacing helper and a click-to-add helper sit on top of the engine; the engine never knows about them.

**Tech Stack:** Python 3.11+, `pygame-ce`, `pytest`. Windows, run with the `py` launcher.

**Spec:** `docs/superpowers/specs/2026-12-06-elevator-simulation-design.md`, plus `docs/SRS.md` and `docs/Software_Components.md` (requirement IDs FR-xx and NFR-xx below refer to the SRS).

## Global Constraints

- Python 3.11 or later; GUI library is `pygame-ce` (plain `pygame` does not install on Python 3.14). Code uses `import pygame`.
- Tests use pytest, run headless, and never wait on the wall clock. `pytest.ini` already sets `pythonpath = src`.
- All internal times are integer milliseconds. Seconds in JSON are converted once with round-half-up: `floor(x * 1000 + 0.5)`. Python's `round()` is wrong here (banker's rounding).
- Floors are integers `0` to `floors - 1`; floor 0 is the lobby.
- Defaults: seed 42, 16 floors, 3.0 m floor height, 4 elevators, 2.0 m/s top speed, 1.0 m/s^2, start floor 0, doors open 2.0 s and close 2.0 s, minimum dwell 2.0 s, 1.0 s per passenger transfer, 4.0 calls per minute, run duration 3600 s, speed 1.0, step 50 ms, allocator `round_robin`.
- Waiting time = arrival time (doors finish opening at the destination) minus call time.
- The engine package must not import pygame and must not import a concrete allocator.
- Result CSV header and format: `id,call_time,src,dst,elevator_id,arrival_time,waiting_time`; times in seconds with one decimal place.
- Commit each task straight to `main`. Do not push; the user pushes when they ask.
- The user checks the GUI by running it; the plan only adds an automated smoke test for it.

## Review Focus

Behaviours the spec implies but a straight reading would miss. Each has a test in the task that owns the code.

- A run with zero calls: mean and maximum must not divide by zero, and the CSV is the header only (Task 7, Task 8).
- A huge speed setting (for example 100x) or a slow frame: the GUI must cap steps per frame and drop the excess instead of freezing (Task 9).
- Pause then resume: the simulation clock must not jump by the paused time (Task 9).
- A JSON file with a wrong type, an unknown key, or a start floor outside the building: the error names the field (Task 2).
- Clicking a floor and choosing the same floor as destination: not allowed, and "random" never picks the source (Task 9).

## File Structure

```
requirements.txt
config/simulation.json
src/elevator_sim/
  __init__.py  __main__.py  cli.py
  models.py        # Call, ElevatorSnapshot, ServedCall
  config.py        # SimulationConfig, ConfigError, default_config, load_config
  motion.py        # MotionModel
  generator.py     # CallGenerator
  elevator.py      # Elevator state machine
  building.py      # Building
  engine.py        # SimulationEngine
  metrics.py       # MetricsCollector
  output.py        # write_csv
  pacing.py        # Pacer (real-time pacing, no pygame)
  gui_layout.py    # floor/pixel geometry (no pygame)
  call_picker.py   # click-to-add state machine (no pygame)
  gui.py           # pygame window and loop
  allocation/__init__.py  base.py  round_robin.py
tests/unit/  tests/scenarios/
```

---

### Task 1: Scaffolding

**Files:**
- Create: `requirements.txt`, `config/simulation.json`, `src/elevator_sim/__init__.py`, `src/elevator_sim/allocation/__init__.py`
- Delete: every old stub in `tests/unit/` and `tests/scenarios/` except `tests/unit/test_motion_model.py`; delete `tests/scenarios/__pycache__` and `tests/unit/__pycache__` leftovers

**Interfaces:**
- Produces: importable package `elevator_sim`; `config/simulation.json` holding the full default parameters in the SRS 4.1 shape (keys `seed`, `building.floors`, `building.floor_height_m`, `elevators.count`, `elevators.max_speed_mps`, `elevators.acceleration_mps2`, `elevators.start_floor`, `doors.open_s`, `doors.close_s`, `doors.min_dwell_s`, `doors.transfer_per_passenger_s`, `traffic.calls_per_minute`, `run.duration_s`, `run.speed`, `allocator.method`).

- [ ] **Step 1:** Write `requirements.txt` with `pygame-ce` and `pytest`; run `py -m pip install -r requirements.txt`.
- [ ] **Step 2:** Create the empty package files and `config/simulation.json` with the defaults from Global Constraints.
- [ ] **Step 3:** Delete the old skipped stub test files named above. Keep `tests/unit/test_motion_model.py` for Task 3.
- [ ] **Step 4:** Run `py -c "import elevator_sim, pygame; print('ok')"` with `PYTHONPATH=src`. Expected: prints `ok` (a pygame banner line is fine).
- [ ] **Step 5:** Commit: `git add -A && git commit -m "chore: scaffold package and requirements"`.

---

### Task 2: Models and config

**Files:**
- Create: `src/elevator_sim/models.py`, `src/elevator_sim/config.py`
- Test: `tests/unit/test_config.py`

**Interfaces:**
- Produces in `models.py`:
  - `@dataclass(frozen=True) Call(id: int, time_ms: int, src: int, dst: int)`
  - `@dataclass(frozen=True) ServedCall(call: Call, elevator_id: int, arrival_ms: int, waiting_ms: int)`
  - `@dataclass(frozen=True) ElevatorSnapshot(id: int, floor: int, position: float, state: str, doors_open: bool, carrying: bool, current: Call | None, queue: tuple[Call, ...])`. `position` is fractional floors. `state` is one of `"idle"`, `"to_pickup"`, `"boarding"`, `"to_destination"`, `"arriving"`.
- Produces in `config.py`:
  - `class ConfigError(ValueError)`
  - `@dataclass(frozen=True) SimulationConfig` with fields `seed: int, floors: int, floor_height_m: float, elevator_count: int, max_speed_mps: float, acceleration_mps2: float, start_floor: int, open_ms: int, close_ms: int, min_dwell_ms: int, transfer_ms: int, calls_per_minute: float, duration_ms: int, speed: float, step_ms: int = 50, allocator_method: str = "round_robin"`
  - `default_config() -> SimulationConfig`
  - `load_config(path: str | None) -> SimulationConfig` (`None` gives defaults; a file overrides only the keys it contains)

- [ ] **Step 1: Write failing tests** in `tests/unit/test_config.py`:
  - `test_defaults`: `default_config()` has `floors == 16`, `elevator_count == 4`, `open_ms == 2000`, `min_dwell_ms == 2000`, `transfer_ms == 1000`, `duration_ms == 3_600_000`, `step_ms == 50`.
  - `test_shipped_json_equals_defaults`: `load_config("config/simulation.json") == default_config()`.
  - `test_partial_json_overrides_only_given_keys` (write `{"building": {"floors": 8}}` to `tmp_path`): `floors == 8`, `elevator_count == 4`.
  - `test_seconds_round_half_up`: `{"doors": {"min_dwell_s": 0.0025}}` gives `min_dwell_ms == 3`.
  - `test_errors_name_the_field`, parametrised; each expects `ConfigError` whose message contains the dotted name: `building.floors = 1` (needs at least 2), `elevators.count = 0`, `doors.open_s = -1`, `elevators.start_floor = 16`, `traffic.calls_per_minute = "fast"` (wrong type), `run.speed = 0`, and an unknown key `building.colour` (message contains `building.colour`).
  - `test_zero_calls_per_minute_is_allowed`.
  - `test_invalid_json_text_raises_config_error`.
- [ ] **Step 2:** Run `py -m pytest tests/unit/test_config.py -v`. Expected: FAIL (import error).
- [ ] **Step 3:** Implement `models.py` and `config.py` as specified. Validate with an explicit table mapping each JSON path to its field, type, and rule.
- [ ] **Step 4:** Run the same command. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: models and config loading`.

---

### Task 3: Motion model

**Files:**
- Create: `src/elevator_sim/motion.py`
- Modify: `tests/unit/test_motion_model.py` (replace its contents)

**Interfaces:**
- Consumes: `SimulationConfig` (Task 2).
- Produces: `class MotionModel` with `__init__(self, cfg: SimulationConfig)`, `travel_ms(self, floors: int) -> int`, `dwell_ms(self, transfers: int) -> int` (`max(min_dwell_ms, transfers * transfer_ms)`), `progress(self, floors: int, elapsed_ms: int) -> float` (floors covered after `elapsed_ms` of a `floors`-floor trip, clamped to `0..floors`).

- [ ] **Step 1: Write failing tests** with default config: `travel_ms` is `0, 3464, 5000, 9500, 24500` for `0, 1, 2, 5, 15` floors; `dwell_ms(0) == 2000`, `dwell_ms(1) == 2000`, `dwell_ms(5) == 5000`; `progress(5, 0) == 0.0`; `progress(5, 9500) == 5.0`; `progress(5, 99999) == 5.0`; `progress(5, 2000)` is within `0.001` of `2/3`; `progress(1, 1732)` is within `0.01` of `0.5`; `progress` never decreases as `elapsed_ms` grows (check every 100 ms for a 5-floor trip).
- [ ] **Step 2:** Run `py -m pytest tests/unit/test_motion_model.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement with a trapezoid speed profile: ramp distance `v^2 / a`; if the trip is shorter than that, use the triangular profile.
- [ ] **Step 4:** Run the test. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: motion model`.

---

### Task 4: Call generator

**Files:**
- Create: `src/elevator_sim/generator.py`
- Test: `tests/unit/test_generator.py`

**Interfaces:**
- Consumes: `SimulationConfig`.
- Produces: `class CallGenerator` with `__init__(self, cfg)`, `due(self, now_ms: int) -> list[tuple[int, int, int]]` (tuples `(time_ms, src, dst)` with `time_ms <= now_ms`, ascending, each returned once), `stop(self) -> None` (no further calls).

- [ ] **Step 1: Write failing tests:**
  - `test_same_seed_same_calls` and `test_different_seed_different_calls` (collect everything from `due(600_000)`).
  - `test_times_non_decreasing_and_floors_valid`: `src != dst`, both within `0..floors-1`.
  - `test_rate_roughly_matches`: seed 1, `calls_per_minute = 4`, `due(36_000_000)` returns between 2160 and 2640 calls.
  - `test_each_call_returned_once`: `due(1000)` then `due(1000)` again returns nothing new.
  - `test_zero_rate_makes_no_calls`.
  - `test_stop_ends_calls`: after `stop()`, `due(10**9)` is empty.
- [ ] **Step 2:** Run the file. Expected: FAIL.
- [ ] **Step 3:** Implement with `random.Random(cfg.seed)`, exponential inter-arrival times (`expovariate(rate_per_ms)`), uniform source, and a destination drawn uniformly from the other floors.
- [ ] **Step 4:** Run the file. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: seeded call generator`.

---

### Task 5: Allocator interface and round robin

**Files:**
- Create: `src/elevator_sim/allocation/base.py`, `src/elevator_sim/allocation/round_robin.py`; modify `src/elevator_sim/allocation/__init__.py`
- Test: `tests/unit/test_round_robin.py`

**Interfaces:**
- Consumes: `Call`, `ElevatorSnapshot`.
- Produces: `class Allocator(ABC)` with abstract `allocate(self, call: Call, elevators: list[ElevatorSnapshot], now_ms: int) -> int` (returns an elevator id) and `reset(self) -> None` (default no-op); `class RoundRobinAllocator(Allocator)`; `create_allocator(name: str) -> Allocator` in `allocation/__init__.py` (raises `ValueError` containing the name for an unknown method).

- [ ] **Step 1: Write failing tests:** with four snapshots (ids 0 to 3), five calls give `[0, 1, 2, 3, 0]`; `reset()` returns the next answer to `0`; one elevator always gives its id; with snapshot ids `[5, 7]` the answers are `5, 7, 5` (it returns the snapshot's `id`, not an index); `create_allocator("round_robin")` is a `RoundRobinAllocator`; `create_allocator("nope")` raises `ValueError` mentioning `nope`.
- [ ] **Step 2:** Run the file. Expected: FAIL.
- [ ] **Step 3:** Implement. Keep the registry as a small dict in `allocation/__init__.py`.
- [ ] **Step 4:** Run the file. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: allocator interface and round robin`.

---

### Task 6: Elevator state machine

**Files:**
- Create: `src/elevator_sim/elevator.py`
- Test: `tests/unit/test_elevator.py`

**Interfaces:**
- Consumes: `Call`, `ServedCall`, `ElevatorSnapshot`, `SimulationConfig`, `MotionModel`.
- Produces: `class Elevator` with `__init__(self, elevator_id: int, cfg: SimulationConfig, motion: MotionModel)`, `assign(self, call: Call, now_ms: int) -> None`, `update(self, now_ms: int) -> list[ServedCall]`, `snapshot(self) -> ElevatorSnapshot`, `is_idle(self) -> bool`.
- Behaviour: serves its queue first-in-first-out, one passenger at a time. Idle with a new call: starts at `now_ms`. Pickup: if already at the source floor, go straight to boarding (travel 0). Boarding = open (`open_ms`) + dwell (`dwell_ms(1)`) + close (`close_ms`). Then travel to the destination. Arrival = doors finish opening; the `ServedCall` carries `arrival_ms` equal to that phase end exactly (not `now_ms`), and is returned once. After arrival: dwell, close, then the next call from that exact moment, or idle at the destination floor. `update` may be called with a large jump and must process every phase transition in order. `snapshot().position` is fractional while travelling.

- [ ] **Step 1: Write failing tests** (default config, elevator id 0 at floor 0):
  - `test_hand_scenario`: `assign(Call(0, 0, 0, 5), 0)`; `update(17499) == []`; `update(17500)` returns one `ServedCall` with `arrival_ms == 17500` and `waiting_ms == 17500`.
  - `test_idle_after_door_cycle`: not idle at 21499, idle at 21500, `snapshot().floor == 5`.
  - `test_doors_and_state_during_trip`: at 1000 `state == "boarding"` and `doors_open`; at 7000 `state == "to_destination"`, `not doors_open`, `carrying`, and `snapshot().position` within `0.01` of `1/6`.
  - `test_two_calls_in_order`: assign `Call(0, 0, 0, 5)` and `Call(1, 0, 5, 0)` at 0; `update(100_000)` returns both, in that order, with `arrival_ms` `17500` and `39000`.
  - `test_pickup_on_current_floor_skips_travel`: from floor 0, `Call(0, 0, 0, 1)` arrives at `6000 + 3464 + 2000 = 11464`.
  - `test_large_jump_equals_small_steps`: updating once at 100000 gives the same `ServedCall`s as updating every 50 ms.
  - `test_snapshot_lists_queue_and_current`.
- [ ] **Step 2:** Run the file. Expected: FAIL.
- [ ] **Step 3:** Implement as a phase list with a `phase_end_ms` and a loop in `update` that consumes phases while `phase_end_ms <= now_ms`.
- [ ] **Step 4:** Run the file. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: elevator state machine`.

---

### Task 7: Building, metrics and engine

**Files:**
- Create: `src/elevator_sim/building.py`, `src/elevator_sim/metrics.py`, `src/elevator_sim/engine.py`
- Test: `tests/unit/test_metrics.py`, `tests/scenarios/test_engine.py`

**Interfaces:**
- Consumes: Tasks 2 to 6.
- Produces:
  - `class Building`: `__init__(self, cfg, motion)`, `snapshots(self) -> list[ElevatorSnapshot]`, `assign(self, elevator_id: int, call: Call, now_ms: int) -> None`, `update(self, now_ms: int) -> list[ServedCall]`, `all_idle(self) -> bool`.
  - `class MetricsCollector`: `on_served(self, served: ServedCall) -> None`, `summary(self) -> dict` with integer keys `count`, `mean_ms`, `max_ms` (all `0` when `count == 0`).
  - `class SimulationEngine`: `__init__(self, cfg, allocator: Allocator, generator: CallGenerator | None = None)` (default generator is `CallGenerator(cfg)`); property `now_ms: int` (starts at 0); `add_call(self, src: int, dst: int) -> Call` (call time = `now_ms`, ids count from 0 in order of arrival, allocates and assigns at once; raises `ValueError` if `src == dst` or a floor is out of range); `step(self) -> None` (take due calls, update the building, then advance `now_ms` by `step_ms`); `run_until(self, end_ms: int) -> None`; `drain(self) -> None` (stop the generator, step until every elevator is idle and nothing is pending; raise `RuntimeError` if more than 24 simulated hours pass); `served(self) -> list[ServedCall]` (in order of arrival); `snapshots(self)`; `pending_count(self) -> int`; attribute `metrics: MetricsCollector`.
  - If the allocator returns an id that no elevator has, `add_call` raises `ValueError` containing that id.

- [ ] **Step 1: Write failing tests.** In `test_metrics.py`: empty summary is `{"count": 0, "mean_ms": 0, "max_ms": 0}`; after two `ServedCall`s with waiting 1000 and 3000: `count 2`, `mean_ms 2000`, `max_ms 3000`. In `test_engine.py` (config from `default_config()` with `calls_per_minute = 0` unless stated, using `dataclasses.replace`):
  - `test_hand_scenario_end_to_end`: `add_call(0, 5)`, `run_until(30_000)`, `drain()`; one served call with `arrival_ms == 17500`, `waiting_ms == 17500`; `metrics.summary() == {"count": 1, "mean_ms": 17500, "max_ms": 17500}`.
  - `test_round_robin_assignment`: five `add_call`s give `elevator_id` `[0, 1, 2, 3, 0]` after `drain()`.
  - `test_add_call_validation`: `add_call(3, 3)` and `add_call(0, 16)` raise `ValueError`.
  - `test_zero_calls_drain`: `drain()` with no calls leaves `served() == []` and summary count 0.
  - `test_invariants_over_seeds` for seeds 1 to 5 with 4 calls per minute for 10 minutes then `drain()`: every call id served exactly once; `arrival_ms >= call.time_ms`; `now_ms` never decreases; every snapshot `position` stays within `0..15`; all elevators idle afterwards.
  - `test_determinism`: two engines with the same seed give equal `served()` lists.
  - `test_custom_allocator_plugs_in`: a test-only `Allocator` that always returns the last snapshot's id sends every call to elevator 3, with no engine change.
  - `test_bad_allocator_id_raises`: allocator returning 99 makes `add_call` raise `ValueError` containing `99`.
  - `test_engine_does_not_import_pygame`: run `py -c "import sys, elevator_sim.engine; assert 'pygame' not in sys.modules"` in a subprocess with `PYTHONPATH=src`.
- [ ] **Step 2:** Run both files. Expected: FAIL.
- [ ] **Step 3:** Implement the three modules.
- [ ] **Step 4:** Run `py -m pytest tests -v`. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: building, metrics and simulation engine`.

---

### Task 8: CSV output, command line and headless run

**Files:**
- Create: `src/elevator_sim/output.py`, `src/elevator_sim/cli.py`, `src/elevator_sim/__main__.py`
- Test: `tests/unit/test_output.py`, `tests/scenarios/test_cli.py`

**Interfaces:**
- Produces: `write_csv(served: list[ServedCall], path: str) -> None` (header plus one row per call, ordered by `id`, `\n` line endings, times as `f"{ms / 1000:.1f}"`); `cli.main(argv: list[str] | None = None) -> int` with options `--headless`, `--config PATH`, `--out PATH` (default `results.csv`), `--duration-s N` (overrides the config duration), `--seed N`. Without `--headless` it calls `gui.run_gui` (Task 10). Exit code `0` on success, `2` on a `ConfigError` or unknown allocator, with the message printed to stderr. A headless run is: build engine, `run_until(duration_ms)`, `drain()`, write the CSV, print the metrics summary.

- [ ] **Step 1: Write failing tests:**
  - `test_csv_exact_text`: the hand-scenario `ServedCall` gives exactly `"id,call_time,src,dst,elevator_id,arrival_time,waiting_time\n0,0.0,0,5,0,17.5,17.5\n"`.
  - `test_csv_empty_is_header_only` and `test_csv_ordered_by_id`.
  - `test_headless_run_writes_csv`: `main(["--headless", "--duration-s", "600", "--out", str(tmp)])` returns `0` and the file has a header plus at least one row.
  - `test_headless_same_seed_identical_bytes`: two runs with `--seed 7` give byte-identical files.
  - `test_bad_config_returns_2`: a JSON file with `"building": {"floors": 1}` returns `2` and stderr names `building.floors`.
  - `test_unknown_allocator_returns_2`.
  - `test_one_hour_headless_under_30_seconds`: default config, `time.perf_counter` difference under 30 (NFR-03).
- [ ] **Step 2:** Run both files. Expected: FAIL.
- [ ] **Step 3:** Implement. Use `argparse`. `__main__.py` is `raise SystemExit(main())`.
- [ ] **Step 4:** Run `py -m pytest tests -v`. Expected: PASS. Then run `py -m elevator_sim --headless --duration-s 600 --out %TEMP%\r.csv`. Expected: prints a summary line and exits 0.
- [ ] **Step 5:** Commit: `feat: CSV output and headless command line`.

---

### Task 9: GUI helpers (no pygame)

**Files:**
- Create: `src/elevator_sim/pacing.py`, `src/elevator_sim/gui_layout.py`, `src/elevator_sim/call_picker.py`
- Test: `tests/unit/test_pacing.py`, `tests/unit/test_gui_layout.py`, `tests/unit/test_call_picker.py`

**Interfaces:**
- `class Pacer`: `__init__(self, step_ms: int = 50, speed: float = 1.0, max_steps_per_frame: int = 200)`; `advance(self, wall_dt_s: float) -> int` (engine steps to run this frame); `set_speed(self, speed: float) -> None`; `set_paused(self, paused: bool) -> None`. Leftover time that does not fill a step carries over; when the cap is hit, the rest is dropped.
- `gui_layout`: `floor_row_top(floor: int, floors: int, area_height: int) -> int` (floor 0 at the bottom; row height `area_height // floors`); `y_to_floor(y: int, floors: int, area_height: int) -> int | None` (`None` outside the area).
- `class CallPicker`: `__init__(self, floors: int, rng: random.Random)`; `click_floor(self, floor: int) -> None` (sets or changes the source); `destinations(self) -> list[int]` (every floor except the source; empty when no source); `choose(self, dst: int) -> tuple[int, int] | None` (returns `(src, dst)` and resets; `None` if `dst` is not allowed); `choose_random(self) -> tuple[int, int] | None`; `cancel(self) -> None`; property `source: int | None`.

- [ ] **Step 1: Write failing tests.**
  - Pacer: `advance(0.1) == 2`; `advance(0.01) == 0` then `advance(0.04) == 1`; paused gives `0` for `advance(1.0)`, and after resume `advance(0.05) == 1` (no jump); at `speed=100`, `advance(1.0) == 200` and the next `advance(0.0) == 0`; `set_speed(2.0)` then `advance(0.05) == 2`.
  - Layout with 16 floors and area height 800: `floor_row_top(0, 16, 800) == 750`, `floor_row_top(15, 16, 800) == 0`; `y_to_floor(760, 16, 800) == 0`, `y_to_floor(10, 16, 800) == 15`, `y_to_floor(-1, 16, 800) is None`, `y_to_floor(800, 16, 800) is None`.
  - Picker: `click_floor(3)` then `destinations()` has 15 entries and no 3; `choose(7) == (3, 7)` and then `source is None`; `choose(3)` is `None` and the source stays; `choose_random()` over 200 tries never returns `dst == 3`; `cancel()` clears the source; a second `click_floor(5)` changes the source to 5; `choose(7)` with no source is `None`.
- [ ] **Step 2:** Run the three files. Expected: FAIL.
- [ ] **Step 3:** Implement the three modules.
- [ ] **Step 4:** Run the three files. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: GUI pacing, layout and click-to-add helpers`.

---

### Task 10: pygame GUI

**Files:**
- Create: `src/elevator_sim/gui.py`
- Test: `tests/scenarios/test_gui_smoke.py`

**Interfaces:**
- Consumes: engine, `Pacer`, `gui_layout`, `CallPicker`, `write_csv`.
- Produces: `run_gui(cfg: SimulationConfig, out_path: str = "results.csv", max_frames: int | None = None) -> None`. `max_frames` lets tests stop after a few frames. On quit (window closed or Escape): `engine.drain()` with no waiting, then `write_csv`.
- Screen content (from `docs/SRS.md` FR-03, FR-05, FR-08, FR-09, FR-13): a vertical building with one row per floor and one column per elevator; elevators drawn at fractional `position` with door state; waiting passengers at their source floor showing destination and assigned elevator; a side panel with the clock, speed, calls served, calls pending, mean and maximum waiting time. Left-click a floor opens a small choice listing destination floors plus a "random" entry (via `CallPicker`); Space pauses; Up and Down arrows change the speed (0.5x steps, minimum 0.5x, maximum 20x). Layout and styling are the builder's choice.

- [ ] **Step 1: Write the failing smoke test:** with `os.environ["SDL_VIDEODRIVER"] = "dummy"`, `run_gui(cfg, out_path=str(tmp_path / "r.csv"), max_frames=20)` returns without error and the CSV file exists (header at least). Skip the test with a clear reason if `pygame` cannot be imported.
- [ ] **Step 2:** Run it. Expected: FAIL (module missing).
- [ ] **Step 3:** Implement `gui.py`. Each frame: read wall time, `steps = pacer.advance(dt)`, call `engine.step()` that many times, then draw. Real-time pacing must use the `Pacer`, never `sleep` for simulation timing.
- [ ] **Step 4:** Run `py -m pytest tests -v`. Expected: PASS. Then `py -m elevator_sim` and walk through `docs/gui-checklist.md` by hand. The user does this check and reports anything that looks or feels wrong.
- [ ] **Step 5:** Commit: `feat: pygame GUI`.

---

### Task 11: Documentation and final check

**Files:**
- Modify: `README.md` (Setup and run section, status line), `docs/gui-checklist.md` (add the Up/Down speed and Escape items if the GUI uses them)

- [ ] **Step 1:** Replace the README "Setup and run" text with exact commands: `py -m pip install -r requirements.txt`, `py -m elevator_sim` (GUI), `py -m elevator_sim --headless --duration-s 600 --out results.csv`, `py -m pytest`. Change the status line to "phase 1 simulation working".
- [ ] **Step 2:** From a fresh clone in a temp folder, follow only the README commands. Expected: tests pass, headless run writes `results.csv`, GUI opens.
- [ ] **Step 3:** Run `py -m pytest -q` in the repo. Expected: all pass, none skipped except the GUI smoke test when pygame is missing.
- [ ] **Step 4:** Commit: `docs: setup and run instructions`.

---

## Self-review notes

- **Spec coverage:** FR-01 Task 2; FR-02 Task 4; FR-03, FR-05, FR-08, FR-09, FR-13 Tasks 9 and 10; FR-04 Tasks 3 and 6; FR-06 and FR-12 Tasks 5 and 7; FR-07 Tasks 5 and 6; FR-10 and FR-11 Tasks 7 and 8; NFR-01 and NFR-02 Tasks 7 to 10 (determinism tested; 30 FPS is checked by hand); NFR-03 Task 8; NFR-04 Task 7; NFR-05 Task 1; NFR-06 Task 7 (pygame import test); NFR-07 is not tested directly (builder may add an 8-elevator, 64-floor run in Task 7). Phase 2 is out of scope.
- **Names match across tasks:** `Call`, `ServedCall`, `ElevatorSnapshot`, `SimulationConfig` fields, `Allocator.allocate`, `create_allocator`, `Pacer.advance`, `CallPicker` methods.
- **Known limit:** a call generated between steps is assigned at the next step boundary (up to 49 ms later), so waiting time can include that small quantisation. This is deterministic.
