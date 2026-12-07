# Passengers and Shared Elevators Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace single-call traffic with passengers who follow daily schedules, and let each elevator carry up to 5 riders, picking up and dropping off along its path.

**Architecture:** Passengers (`schedule.py`) turn schedule moves into calls. A shared `Floors` object holds waiting calls, so any elevator that stops at a floor can board anyone waiting there who goes its way. The elevator becomes a path-following state machine; the building processes elevator events in time order. The allocator interface and round robin are unchanged.

**Tech Stack:** Python 3.11+ (`py` launcher on this machine), pygame-ce, pytest. Run tests with `py -m pytest`.

**Spec:** `docs/superpowers/specs/2026-12-07-passengers-design.md` (extends `2026-12-06-elevator-simulation-design.md`). Code: `src/elevator_sim/`.

## Global Constraints

- All times are integer milliseconds; floors are ints from 0 (lobby). Fixed 50 ms engine steps, same seed gives byte-identical CSV.
- The engine must not import pygame or a concrete allocator. The allocator interface `allocate(call, snapshots, now_ms) -> int` does not change.
- Waiting time = door-opening finished at the destination minus call time.
- Capacity default 5; passengers 0 (off) or 10 to 500, default 50; first-move delay 0 to 10 s; later delays 5 to 60 s; 2 to 6 moves; schedules start and end at floor 0; day length 300 s.
- Idle elevators never move. An elevator never carries more than its capacity.
- Existing hand scenario stays valid: one call 0 to 5 arrives at 17 500 ms.

## Plan decisions (author's calls, recorded in the design or made here)

1. A trip goes to the nearest stop in the direction of travel and is not changed mid-flight. A stop added during a trip is served on a later pass (stricter than the design's braking rule).
2. `run.duration_s` is the day length (default changes 3600 to 300). There is no separate `day_s`.
3. The config accepts `passengers.count` of 0 or 10 to 500.
4. `ServedCall.elevator_id` is the elevator that delivered the passenger. Round robin is verified through the allocator's decisions.
5. Boarding is decided when the open phase ends. If nobody gets out or on, there is no dwell, only the close phase.
6. A building with 2 floors gets schedules of exactly 2 moves (0 to 1 to 0).
7. The random call generator stays but is off by default (`calls_per_minute` 0.0). A `--passengers N` command-line option is added.

## Review Focus

Each line is pinned by a test in the task named.

1. Lobby burst (50 to 500 passengers call near t=0): capacity overflow must not deadlock; every passenger finishes (Task 3).
2. Full elevator with pickups: no endless returning to a stop it cannot use (Task 2).
3. A passenger taken by a different elevator: the first one's stale stop is skipped (Task 2).
4. A 2-floor building cannot produce a schedule with two equal consecutive floors (Task 1).
5. Elevators finishing events at the same millisecond, and one big time jump versus many small steps, give identical results (Task 2).
6. 500 passengers in an overloaded building finish a headless run under 30 s, including the drain (Task 3).
7. Closing the GUI mid-day still serves everyone and writes the CSV (Task 4).

---

### Task 1: Passenger schedules and config

**Files:**
- Create: `src/elevator_sim/schedule.py`, `tests/unit/test_schedule.py`
- Modify: `src/elevator_sim/models.py` (Call), `src/elevator_sim/config.py`, `config/simulation.json`, `tests/unit/test_config.py`, `.gitignore` (add `*.egg-info/` and `results.csv`)

**Interfaces:**
- Produces: `Call(id, time_ms, src, dst, passenger_id: int = -1, leg: int = 0)`.
- Produces config fields (appended with defaults): `elevator_capacity=5, passenger_count=50, min_moves=2, max_moves=6, min_delay_ms=5000, max_delay_ms=60000, max_start_delay_ms=10000`. JSON keys: `elevators.capacity`, `passengers.{count,min_moves,max_moves,min_delay_s,max_delay_s,max_start_delay_s}`. Defaults of `calls_per_minute` and `duration_s` do not change in this task.
- Produces in `schedule.py`:
  - `@dataclass(frozen=True) class Passenger: id: int; floors: tuple[int, ...]; delays_ms: tuple[int, ...]`. `floors[0] == floors[-1] == 0`, consecutive floors differ, `len(delays_ms) == len(floors) - 1`, `delays_ms[i]` is the wait before move `i` (move `i` goes `floors[i]` to `floors[i+1]`).
  - `generate_passengers(cfg: SimulationConfig) -> list[Passenger]` (seeded with `random.Random(cfg.seed + 2)`).
  - `class Population`: `__init__(passengers)`, `due(now_ms) -> list[tuple[int, int, int, int, int]]` giving `(time_ms, passenger_id, leg, src, dst)` sorted by `(time_ms, passenger_id)`, each move returned once; `on_arrived(passenger_id, leg, arrival_ms)` sets the next move's start to `arrival_ms + delays_ms[leg + 1]` (ignores unknown ids); `all_finished() -> bool`; properties `total`, `finished_count`.

- [ ] **Step 1: Write failing tests** in `tests/unit/test_schedule.py` and `test_config.py`:
  - `test_schedules_are_valid`: for seeds 1 to 5 with 200 passengers, every schedule starts and ends at 0, consecutive floors differ, floors in range, moves in `[min_moves, max_moves]`, `delays_ms[0]` in `[0, 10000]`, other delays in `[5000, 60000]`.
  - `test_same_seed_same_schedules`, `test_different_seed_differs`.
  - `test_two_floor_building_gets_two_moves`: `floors=2` gives `floors == (0, 1, 0)` for all.
  - `test_population_due_and_arrival`: passenger `floors=(0,5,0)`, `delays_ms=(1000, 7000)`: `due(999) == []`; `due(1000) == [(1000, 0, 0, 0, 5)]`; `due(2000) == []` (not repeated); after `on_arrived(0, 0, 17500)`, `due(24499) == []` and `due(24500) == [(24500, 0, 1, 5, 0)]`; after `on_arrived(0, 1, 40000)`, `all_finished()` is True and `finished_count == 1`.
  - Config tests: `passengers.count` 5 and 501 raise `ConfigError` naming `passengers.count`; 0 and 10 load; `elevators.capacity: 0` names `elevators.capacity`; `max_moves` below `min_moves` names `passengers.max_moves`; `max_delay_s` below `min_delay_s` names `passengers.max_delay_s`; unknown key under `passengers` names it.
- [ ] **Step 2:** Run `py -m pytest tests/unit/test_schedule.py tests/unit/test_config.py -v`. Expected: FAIL (missing module and fields).
- [ ] **Step 3: Implement** the interfaces above. Config follows the existing table-driven `_SPEC`; add the cross-field and count checks after the changes are applied, with the dotted field name in the message. Schedule generation: moves `m = randint(min_moves, max_moves)` (forced to 2 when `floors == 2`); the `m - 1` middle floors are drawn uniformly from `1..floors-1`, each different from the previous one; the first delay is `randint(0, max_start_delay_ms)`, the rest `randint(min_delay_ms, max_delay_ms)`. Update `config/simulation.json` to the new shape (keep the old defaults for `traffic` and `run`).
- [ ] **Step 4:** Run `py -m pytest -q`. Expected: all tests pass (97 existing plus the new ones).
- [ ] **Step 5: Commit** `feat: passenger schedules, population and new config fields`.

---

### Task 2: Multi-rider elevator and shared floors

**Files:**
- Create: `src/elevator_sim/floors.py`
- Modify: `src/elevator_sim/elevator.py` (rewrite), `src/elevator_sim/building.py`, `src/elevator_sim/models.py` (snapshot), `src/elevator_sim/gui.py` (minimal), `tests/unit/test_elevator.py` (rewrite), `tests/unit/test_round_robin.py`, `tests/scenarios/test_engine.py`

**Interfaces:**
- Consumes: Task 1 config (`elevator_capacity`), `Call`.
- Produces `Floors`: `add(call)`, `is_waiting(call) -> bool`, `waiting_at(floor) -> list[Call]` (sorted by `(time_ms, id)`), `take(call)`, `counts() -> dict[int, int]`.
- Produces `ElevatorSnapshot(id, floor, position, state, doors_open, direction, capacity, riders, queue)`; `state` is `idle | moving | doors`; `direction` is +1, -1 or 0 (never moved); `riders` and `queue` are `tuple[Call, ...]` (`queue` is assigned calls still waiting on a floor). The fields `carrying` and `current` are removed.
- Produces `Elevator(id, cfg, motion, floors)` with `is_idle()`, `assign(call, now_ms)` (registers the call on `floors`), `next_event_ms() -> int | None`, `advance() -> list[ServedCall]` (finishes the current phase at its end time), `update(now_ms) -> list[ServedCall]` (calls `advance` while `next_event_ms() <= now_ms`), `snapshot()`.
- Produces `Building`: owns one `Floors`, `update(now)` repeatedly advances the elevator with the earliest `next_event_ms() <= now` (ties: lowest id) until none is due; `waiting_counts() -> dict[int, int]`.

**Elevator rules** (`f` is the current floor, `d` the direction; this is the algorithm the tests do not determine):
- State: floor, direction (starts 0), `riders`, `assigned` (assigned and still waiting), the current phase and the phases queued behind it. Phases: travel (doors closed), open, dwell, close (doors open).
- `_at_floor(at)`: settled at `f`, doors closed. Drop from `assigned` any call no longer waiting. If some rider has `dst == f`, or `_boardable(f, _stop_direction(f))` is non-empty, start the open phase (end event OPENED). Otherwise `_depart(at)`.
- `_stop_direction(f)`: if there are riders, `d` unchanged. Otherwise the earliest assigned waiting call on `f` (by `time_ms`, then id) sets `d = sign(dst - src)`. If there is none, `d` is unchanged.
- `_boardable(f, d)`: calls waiting on `f` (assigned to any elevator) with `sign(dst - src) == d`, in `(time_ms, id)` order, at most `capacity - (riders not leaving at f)`.
- OPENED at time `t`: riders with `dst == f` get out and yield `ServedCall(call, id, t, t - call.time_ms)`. Re-run `_stop_direction`, board `_boardable` (`floors.take`, remove from `assigned`, add to `riders`). With `n` people moved, queue a dwell of `dwell_ms(n)` only if `n > 0`, then a close of `close_ms`. When the close ends, run `_at_floor`.
- `_depart(at)`: `_next_target()`; `None` means idle (no phase, stay put). Otherwise a travel phase of `travel_ms(|target - f|)`; when it ends the floor becomes the target and `_at_floor` runs.
- `_next_target()`: targets are the riders' destinations plus the source floors of assigned waiting calls (the latter only while `len(riders) < capacity`), without `f`. If any target is ahead in direction `d`, take the nearest and keep `d`. Otherwise, if any remain, set `d` toward the nearest (tie: lower floor) and take it. Otherwise `None`.
- `assign` while idle calls `_at_floor(now_ms)`; while busy it only records the call. `snapshot().position` interpolates with `MotionModel.progress` during travel and equals the floor otherwise.

- [ ] **Step 1: Write failing tests** in `tests/unit/test_elevator.py` (helper `make()` builds `Elevator(0, CFG, MotionModel(CFG), Floors())`; for two-elevator tests use `Building`):
  - Keep as they are: `test_hand_scenario`, `test_idle_after_door_cycle`, `test_pickup_on_current_floor_skips_travel` (11464), `test_pickup_requires_travel` (19500), `test_waiting_time_counts_from_call_time`, `test_large_jump_equals_small_steps`.
  - `test_two_calls_share_one_trip`: calls 0 (0 to 5) and 1 (5 to 0) at t=0, arrivals `[(0, 17500), (1, 33000)]`.
  - `test_boards_waiting_passenger_on_the_way`: calls 0 (0 to 10) and 1 (4 to 8) at t=0, arrivals `[(1, 30000), (0, 41000)]`.
  - `test_reverses_at_pickup`: one call 8 to 2 from floor 0 arrives at 33000.
  - `test_never_more_than_capacity`: six calls 0 to 5 on one elevator; stepping 50 ms, `len(snapshot().riders) <= 5` always; all six served; call 5 arrives after call 0; and the run ends (no endless loop) with the elevator idle.
  - `test_stale_stop_is_skipped`: `Building` with 2 elevators, call Q (3 to 7) to elevator 0 and call P (3 to 9) to elevator 1 at t=0; both are served by elevator 0, and elevator 1 ends idle at floor 3 with no further movement.
  - `test_idle_elevator_does_not_move`: after the hand scenario completes, 100 s of further updates leave `floor == 5`, `position == 5.0`, `state == "idle"`.
  - `test_state_and_snapshot_during_trip`: at 1000 `state == "doors"` and `doors_open`; at 7000 `state == "moving"`, not `doors_open`, `riders` has one call, `direction == 1`, `abs(position - 1/6) < 0.01`.
  - `test_snapshot_lists_riders_and_queue`: calls 0 (0 to 5), 1 (5 to 0) assigned at 0: `riders == ()` and `queue == (call0, call1)`; after `update(2000)`: `riders == (call0,)`, `queue == (call1,)`.
- [ ] **Step 2:** Update the other tests to the new shapes so the suite compiles: `test_round_robin.py` builds snapshots with the new fields; `test_engine.py` sets `CFG0 = replace(default_config(), calls_per_minute=0.0, passenger_count=0)` and changes `test_round_robin_assignment` to record the allocator's returned ids with a spy (`[0, 1, 2, 3, 0]`). Run `py -m pytest tests/unit/test_elevator.py -v`. Expected: the new elevator tests FAIL.
- [ ] **Step 3: Implement** `floors.py`, the `ElevatorSnapshot` change, the elevator rewrite following the rules above, and the `Building` changes. In `gui.py` change only the uses of `s.current`, `s.carrying` and the old state names so the GUI still runs: waiting labels come from `s.queue`; the car color is orange when `s.riders` is non-empty.
- [ ] **Step 4:** Run `py -m pytest -q`. Expected: all tests pass, including `test_call_after_elevator_went_idle_between_steps_is_not_served_early`.
- [ ] **Step 5: Commit** `feat: elevators carry several riders and pick up along their path`.

---

### Task 3: Engine with passengers, CSV and command line

**Files:**
- Modify: `src/elevator_sim/engine.py`, `src/elevator_sim/config.py` (defaults), `src/elevator_sim/output.py`, `src/elevator_sim/cli.py`, `config/simulation.json`, `tests/scenarios/test_engine.py`, `tests/scenarios/test_cli.py`, `tests/unit/test_output.py`, `tests/scenarios/test_gui_smoke.py` (fixture only)
- Create: `tests/scenarios/test_passengers.py`

**Interfaces:**
- Consumes: Task 1 `Population`, `generate_passengers`; Task 2 `Building.waiting_counts`.
- Produces `SimulationEngine(cfg, allocator, generator=None, passengers: list[Passenger] | None = None)`; the default is `generate_passengers(cfg)`. New: `passenger_total`, `passengers_finished` (properties), `waiting_by_floor() -> dict[int, int]`.
- Defaults change: `calls_per_minute=0.0`, `duration_ms=300_000`.
- `step()` order: `_sync()`, then submit due calls (generator first, then `Population.due`, merged by `(time_ms, source, passenger_id)`), then advance the clock. `_sync()` also calls `population.on_arrived(call.passenger_id, call.leg, arrival_ms)`. Scheduled calls carry `passenger_id` and `leg`; calls from `add_call` and the generator get `passenger_id` values from a separate range starting at `passenger_total`, with `leg=0`.
- `drain()` stops the generator and steps until the building is idle and `Population.all_finished()`.
- CSV header `id,call_time,src,dst,elevator_id,arrival_time,waiting_time,passenger_id,leg`. CLI gains `--passengers N` (validated like the config; the message names `passengers.count`) and the headless summary line also prints how many passengers finished.

- [ ] **Step 1: Write failing tests** in `tests/scenarios/test_passengers.py` (use `SimulationEngine` and `main` directly):
  - `test_two_passenger_hand_scenario`: `elevator_count=1`, `calls_per_minute=0`, passengers `Passenger(0, (0,5,0), (0,10000))` and `Passenger(1, (0,5,0), (0,10000))`; `write_csv` rows are exactly `0,0.0,0,5,0,17.5,17.5,0,0` / `1,0.0,0,5,0,17.5,17.5,1,0` / `2,27.5,5,0,0,45.0,17.5,0,1` / `3,27.5,5,0,0,45.0,17.5,1,1`.
  - `test_schedule_order_and_completion` (seeds 1 to 3, 20 passengers): for every passenger the legs are 0..m-1 in order, the first source is 0, the last destination is 0, leg 0 `time_ms == delays_ms[0]`, and each next leg's `time_ms == previous arrival + delays_ms[leg]` exactly. `passengers_finished == passenger_total` after `drain()`.
  - `test_no_elevator_over_capacity`: 100 passengers, default and `elevator_capacity=2`; at every step no snapshot has more riders than `capacity`.
  - `test_lobby_burst_finishes`: 500 passengers, 1 elevator, 2 floors; `drain()` ends with everyone finished and all idle.
  - `test_drain_finishes_pending_schedules`: `run_until(1000)` then `drain()`; all finished.
  - `test_idle_elevators_stay_put`: after `drain()`, 60 s of extra steps change no elevator `position`.
  - `test_determinism_with_passengers`: same seed gives equal `served()` lists.
  - `test_headless_500_passengers_under_30_seconds` via `main(["--headless", "--passengers", "500", "--out", ...])` with `time.perf_counter()`.
  - `test_passengers_option_validated`: `--passengers 5` returns 2 and prints `passengers.count`.
  - In `test_output.py`: the header has the two new columns and rows end with `passenger_id,leg`.
- [ ] **Step 2:** Update existing tests that relied on the old defaults: `test_gui_smoke.py` `CFG` also sets `passenger_count=0`; `test_cli.py` zero-calls test sets `passengers.count` to 0 as well; the one-hour test passes `--duration-s 3600` with `traffic.calls_per_minute` 4 in a config file. Run `py -m pytest tests/scenarios -q`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement** the engine, defaults, CSV, CLI and `config/simulation.json` as described.
- [ ] **Step 4:** Run `py -m pytest -q`. Expected: all tests pass.
- [ ] **Step 5: Commit** `feat: passengers drive the simulation; CSV gains passenger id and leg`.

---

### Task 4: GUI shows passengers

**Files:**
- Modify: `src/elevator_sim/gui.py`, `tests/scenarios/test_gui_smoke.py`, `docs/gui-checklist.md`

**Interfaces:**
- Consumes: `engine.waiting_by_floor()`, `engine.passenger_total`, `engine.passengers_finished`, snapshot `riders`, `capacity`, `direction`.

- [ ] **Step 1: Write failing tests** in `test_gui_smoke.py`:
  - `test_gui_draws_riders_and_waiting_passengers`: default config (50 passengers), `run_frame(0.05)` repeatedly until some snapshot has riders and some floor has waiting passengers (limit 3000 frames), drawing every frame without error.
  - `test_panel_shows_passenger_progress`: after `finish()`, `engine.passengers_finished == engine.passenger_total`.
  - `test_close_mid_day_serves_everyone`: run a few frames, `finish()`, the CSV has 50 passengers' legs (every passenger's last leg present) and ends with the header plus rows.
  - `test_64_floors_8_elevators_500_passengers_draws`: one `run_frame(0.1)` plus `finish()` does not crash.
- [ ] **Step 2:** Run `py -m pytest tests/scenarios/test_gui_smoke.py -v`. Expected: the new tests FAIL (or error on missing panel data).
- [ ] **Step 3: Implement**: per floor draw up to 8 small circles for waiting passengers plus `+k` text and keep the `to X (Ey)` labels (from snapshots' `queue`); in each car draw one dot per rider (up to capacity) and a small up or down marker from `direction`; add `Passengers done/total` to the panel; update the on-screen help text. Update `docs/gui-checklist.md`: waiting passengers, riders in cars, passenger progress, the day ending, and the random-calls item (random calls now come from passengers).
- [ ] **Step 4:** Run `py -m pytest -q`. Expected: all tests pass.
- [ ] **Step 5: Commit** `feat: GUI draws waiting passengers, riders and passenger progress`.

---

### Task 5: Documents

**Files:**
- Modify: `docs/SRS.md`, `docs/Software_Components.md`, `docs/SOW.md` (scope lines only), `README.md`

- [ ] **Step 1:** SRS: add the passenger model (schedules, day, delays, capacity), rewrite FR-02, FR-06 and FR-07 and the "fixed assignment" constraint as in design section 5.3, update 4.1 to the new JSON, 4.3 to the new CSV columns, and replace the hand scenario with both the single-call scenario (17.5 s) and the two-passenger scenario from Task 3 (rows in `test_two_passenger_hand_scenario`); update the verification table.
- [ ] **Step 2:** Software_Components: rewrite to match the code now: `schedule.py`, `floors.py`, the new elevator rules, event-ordered `Building.update`, the `Population`, the real method names (`add_call`, `served`, `Gui`, `pacing`, `gui_layout`, `call_picker`), the snapshot fields, and the testing table.
- [ ] **Step 3:** README: features, status, the `--passengers` option, the CSV columns, and the day (`run.duration_s`). SOW: scope lines mention passengers.
- [ ] **Step 4:** Run `py -m pytest -q` (nothing should change) and check that every command in the README works from the repository root: `py -m elevator_sim --headless --duration-s 300 --passengers 50 --out %TEMP%\r.csv`.
- [ ] **Step 5: Commit** `docs: passengers, shared elevators and updated components`.
