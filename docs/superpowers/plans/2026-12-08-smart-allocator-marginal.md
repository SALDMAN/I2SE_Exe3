# Smart Allocator Step 2 (least added waiting time) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A `smart` allocator that gives each call to the elevator where the total waiting time of everyone on it grows least, found by replaying the car's future with the real elevator rules; step 1 stays as `smart_eta`.

**Architecture:** Extend `ElevatorSnapshot` with where/when the car next settles. A pure `CarReplay` mirrors `elevator.py` and returns arrival times per call. `MarginalCostAllocator` compares replays with and without the new call. The registry exposes three algorithms.

**Tech Stack:** Python 3.11+, pytest (existing).

**Spec:** `docs/superpowers/specs/2026-12-08-smart-allocator-marginal-design.md`

## Global Constraints

- Keys and labels: `round_robin` "Stupid", `smart_eta` "Smart v1", `smart` "Smart v2" (`MarginalCostAllocator` in `allocation/marginal.py`; `EtaAllocator` stays in `allocation/eta.py`).
- Cost = `(arrival_new - call.time_ms) + sum(arrival_with[id] - arrival_without[id] for existing ids)`; lowest wins, ties to the lowest elevator id.
- Replay rules (from `elevator.py`): stop direction = the car's direction, or with no riders the direction of the earliest assigned call at the floor; boardable = waiting calls at the floor going the stop direction, up to `capacity - riders not leaving here`; riders get out when the opening phase ends (arrival time = that moment), then boarders get on; dwell `max(min_dwell_ms, moved * transfer_ms)` only if `moved > 0`, then `close_ms`; next target = nearest stop ahead in the car's direction, else the nearest overall (ties to the lower floor), turning round; queued sources are targets only while the car has a free place; travel time `MotionModel.travel_ms(floors)`.
- Snapshot fields `settle_floor`, `settle_in_ms`, `opening_in_ms` have defaults, so hand-built snapshots keep working.
- A 500-passenger headless run with `smart` stays under 30 s.
- Run tests with `py -m pytest`.

## Review Focus

- Car in each phase (idle, moving, doors opening, dwelling, closing): snapshot fields and replay agree with the real engine.
- Full car (capacity riders) with queued calls: replay does not board past capacity.
- A car with nothing to do and only the new call: cost equals the new passenger's own wait.
- Replay always terminates and the allocator always returns a snapshot id (fuzz).
- Hand-built snapshots without the new fields: valid id, no crash.
- Same seed and parameters give the same choices (deterministic).

---

### Task 1: Snapshot extension

**Files:**
- Modify: `src/elevator_sim/models.py`, `src/elevator_sim/elevator.py`
- Test: `tests/unit/test_elevator.py` (or a new `tests/unit/test_snapshot_settle.py`)

**Interfaces:**
- Produces on `ElevatorSnapshot`: `settle_floor: int | None = None`, `settle_in_ms: int = 0`, `opening_in_ms: int | None = None`.
- `Elevator.snapshot()` sets them as the spec's "Snapshot extension" describes: idle gives `(floor, 0, None)`; moving gives the trip target and the time left; opening gives `opening_in_ms` = time left (and `settle_floor` = the floor); dwell or closing gives the floor and the time left including the queued phases.

- [ ] **Step 1: Write failing tests** using a one-elevator `SimulationEngine` with `CFG0` (no passengers, no random calls), call 0 to 5 added at t=0 (this is the hand scenario: doors open 0 to 2 s, dwell 2 to 4 s, close 4 to 6 s, travel 6 s to 15.5 s, open to 17.5 s). Snapshot checks after `run_until(t)`: at t=1000, `opening_in_ms == 1000` and `settle_floor == 0`; at t=3000 (dwell) `opening_in_ms is None`, `settle_floor == 0`, `settle_in_ms == 3000`; at t=7000 (moving) `settle_floor == 5`, `settle_in_ms == 8500`; before any call the snapshot has `settle_floor == 0` (the start floor), `settle_in_ms == 0`, `opening_in_ms is None`.
- [ ] **Step 2: Run to verify they fail**: `py -m pytest tests/unit -k settle -v`. Expected: FAIL.
- [ ] **Step 3: Implement** the three fields and their computation in `Elevator.snapshot()`; no change to behaviour.
- [ ] **Step 4: Run the full suite**: `py -m pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit**: `git add -A && git commit -m "feat: snapshot says where and when the car next settles"`

---

### Task 2: CarReplay

**Files:**
- Create: `src/elevator_sim/allocation/replay.py`
- Test: `tests/scenarios/test_replay.py` (create)

**Interfaces:**
- Consumes: `ElevatorSnapshot` fields from Task 1, `MotionModel`, `SimulationConfig`.
- Produces: `CarReplay(cfg: SimulationConfig)` with `arrivals(e: ElevatorSnapshot, now_ms: int, extra: Call | None = None) -> dict[int, int]` mapping call id to arrival time (ms) at its destination, for every rider, every queued call and the extra call.

- [ ] **Step 1: Write failing fidelity tests** (the real engine is the truth). Helper: one-elevator engine on `CFG0`; take `snap = engine.snapshots()[0]`, `replay.arrivals(snap, engine.now_ms, extra=call)`, then `engine.add_call(...)`, `engine.drain()`, and compare with `{s.call.id: s.arrival_ms for s in engine.served()}`. Cases (assertion: dictionaries equal):
  - empty engine, extra call 0 to 5 (arrival 17500).
  - empty engine, extra call 3 to 8 (the idle car must first travel to floor 3).
  - after call A (0 to 5) was added at t=0 (car is opening its doors), extra call B (2 to 9): replay equals the engine for both A and B.
  - after call A (0 to 5), run to t=7000 (car moving), extra call B (3 to 8) is added: replay with `extra=B` equals the engine only if the engine does not shorten the trip; if the engine's mid-trip stop changes the result, assert instead that the replay's arrival for B is within one door cycle (`open_ms + min_dwell_ms + close_ms`) above the engine's and not below it. Record which case it is in a comment.
  - a car with 5 riders (add five 0 to 10 calls at t=0, run until they are all aboard and moving), extra call 5 to 7 going up: B boards only after riders get out at 10 (replay arrival for B greater than the arrival of the riders).
  - no extra call on an empty car returns `{}`.
- [ ] **Step 2: Run to verify they fail**: `py -m pytest tests/scenarios/test_replay.py -v`. Expected: FAIL (import error).
- [ ] **Step 3: Implement `CarReplay`** following the Global Constraints' replay rules: start from the snapshot (opening: finish the stop at `now + opening_in_ms`; otherwise settled at `settle_floor` at `now + settle_in_ms`; snapshots without the new fields: settled at `round(position)` now), then loop "open for a stop or move to the next target" until nothing is left, with an iteration guard.
- [ ] **Step 4: Run to verify they pass**: `py -m pytest tests/scenarios/test_replay.py -v`.
- [ ] **Step 5: Commit**: `git add -A && git commit -m "feat: replay a car's future with the real elevator rules"`

---

### Task 3: MarginalCostAllocator and registration

**Files:**
- Create: `src/elevator_sim/allocation/marginal.py`
- Modify: `src/elevator_sim/allocation/__init__.py`
- Test: `tests/unit/test_marginal_allocator.py` (create), `tests/unit/test_algorithms.py`, `tests/unit/test_eta_allocator.py`, `tests/unit/test_settings_form.py`, `tests/scenarios/test_start_screen.py`, `tests/scenarios/test_cli.py`, `tests/scenarios/test_smart_vs_round_robin.py`

**Interfaces:**
- Consumes: `CarReplay` (Task 2).
- Produces: `MarginalCostAllocator(cfg)` implementing `Allocator.allocate(call, elevators, now_ms) -> int`. `create_allocator("smart", cfg)` returns it; `create_allocator("smart_eta", cfg)` returns the old `EtaAllocator`. `algorithm_options()` returns, in order, `("round_robin", "Stupid", True)`, `("smart_eta", "Smart v1", True)`, `("smart", "Smart v2", True)`.

- [ ] **Step 1: Write failing tests** in `test_marginal_allocator.py`, with hand-built snapshots (helper as in `test_eta_allocator.py`):
  - two idle cars at floors 0 and 8, call 7 to 3: returns the car at 8.
  - a single car, and a call from its own floor: returns its id.
  - delay to others counts: car A at floor 0, direction +1, four riders going to floor 20, versus idle car B at floor 7, call 3 to 4: returns B.
  - a car with nothing to do and the new call has cost equal to the passenger's own wait (replay `arrivals` minus call time), checked by calling the allocator's cost helper `cost(call, snapshot, now_ms) -> int` (public name).
  - ties go to the lowest id; `create_allocator("smart")` without a config raises `ValueError` mentioning `smart`.
  - a fuzz test over 2000 random hand-built snapshot sets (1 to 5 cars, random floors, directions, riders, queues, with and without the new snapshot fields): the returned id is always one of the snapshot ids.
  - Update the existing tests for the new keys: `test_eta_allocator.py` builds `create_allocator("smart_eta", CFG)`; `test_algorithms.py` expects the three options above; `test_settings_form.py` and `test_start_screen.py` use `smart` or `smart_eta` where they used `smart` and click the algorithm buttons by key (three buttons now); `test_cli.py` runs `--algorithm smart` and `--algorithm smart_eta`; `test_smart_vs_round_robin.py` still compares `smart` (now v2) with round robin and additionally keeps a v1 run for reporting only.
- [ ] **Step 2: Run to verify they fail**: `py -m pytest tests/unit/test_marginal_allocator.py -v`. Expected: FAIL (import error).
- [ ] **Step 3: Implement** `MarginalCostAllocator` (two replays per car per call, cost as in the Global Constraints; `cost` as a public method) and the registry (`smart_eta` factory builds `EtaAllocator`, `smart` builds `MarginalCostAllocator`; labels as above). The start screen draws as many algorithm buttons as options (they already iterate `algorithm_options()`; check the three fit the window).
- [ ] **Step 4: Run the full suite**: `py -m pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit**: `git add -A && git commit -m "feat: smart v2 allocator, least added waiting time; step 1 becomes smart_eta"`

---

### Task 4: Acceptance, performance and docs

**Files:**
- Test: `tests/scenarios/test_smart_vs_round_robin.py`
- Modify: `src/elevator_sim/allocation/marginal.py` (only the 40-call cap, and only if needed), `README.md`, `docs/Software_Components.md`, `docs/gui-checklist.md`

- [ ] **Step 1: Measure** average wait per passenger for `round_robin`, `smart_eta` and `smart` on passengers 50, 100, 200, 300 with 4 elevators, and 100 with 2 and 200 with 8 elevators, seeds 42 and 7; print the table (a throwaway script is fine) and keep it for the docs.
- [ ] **Step 2: Acceptance tests:** `smart` has a lower `passenger_mean_ms` than `round_robin` for seeds 42 and 7 at 100 passengers and at 200 passengers (4 elevators), all passengers finish, no car exceeds capacity; and a 500-passenger headless `smart` run (default config) finishes in under 30 s of wall time. If an assertion fails, do not weaken it: first apply the performance cap if the failure is time; otherwise report the numbers and stop.
- [ ] **Step 3: Docs:** README (three algorithms, what each does, the measured table with its numbers and the honest verdict), Software_Components (`CarReplay`, `MarginalCostAllocator`, the snapshot fields, section 3.3), GUI checklist (three algorithm buttons).
- [ ] **Step 4: Run the full suite**: `py -m pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit**: `git add -A && git commit -m "feat: smart v2 acceptance and docs"`
