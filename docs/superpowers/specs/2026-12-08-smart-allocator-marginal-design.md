# Smart allocator, step 2: least added waiting time

Date: 2026-12-08. Builds on `2026-12-08-smart-allocator-eta-design.md` (step 1, kept as "Smart v1"). Goal stated by the owner: upgrade the smart algorithm. The objective is the passengers' total waiting time, call to arrival at the destination.

## Intent

Step 1 only asks "how soon can this car reach the passenger?". It ignores the delay a new call inflicts on passengers already assigned to that car, which is what hurts under load (it gained about 1.6% on average over round robin and nothing when overloaded). Step 2 asks "how much does the total waiting time of everyone on this car grow if it takes this call?" and picks the car where it grows least.

## Goals

1. A new allocator registered as `smart` ("Smart v2"). Step 1 stays available, re-registered as `smart_eta` ("Smart v1"), so all three algorithms can be compared on the start screen and with `--algorithm`.
2. For each call and each elevator: replay that car's remaining stops with the call added and without it, using the real elevator rules and timings. Cost = (new passenger's arrival minus the call time) plus, for every passenger already assigned to the car, (arrival with the call minus arrival without it). The lowest cost wins; ties go to the lowest elevator id.
3. The replay is exact for simple cases: its predicted arrival times equal what the real engine produces (tested against the engine).
4. Smart v2 has lower average wait per passenger than round robin on the seeded test scenarios, and a 500-passenger headless run stays under 30 s.

## Non-goals

- No change to how elevators behave; no moving idle cars; no use of future calls.
- No modelling of other elevators stealing a passenger, or of calls assigned later to the same car (the choice is made once, with what is known).
- No tuning beyond what the acceptance tests require.

## Constraints

- The allocator sees only the call, the snapshots and the time. It needs the config for motion and door timings (as step 1 does).
- Deterministic. `create_allocator(name, cfg)` stays the single factory.
- The replay must follow the elevator rules in `elevator.py`: stop direction, boarding limited to passengers going the car's way and to free places, nearest stop ahead in the car's direction then turn round, riders get out when the doors have finished opening, dwell is `max(min_dwell, moved * transfer)`, then the doors close.

## Design

**Snapshot extension (no behaviour change).** `ElevatorSnapshot` gains three fields with defaults, so existing code and tests keep working: `settle_floor: int | None = None` (the floor where the car will next be settled with doors closed), `settle_in_ms: int = 0` (time until then; for a car in an opening phase, see below), `opening_in_ms: int | None = None` (set only while the doors are still opening: the time until they finish opening). `Elevator.snapshot()` fills them from its current phase and queued phases. For an idle car `settle_floor` is its floor and `settle_in_ms` is 0. For a moving car it is the trip target and the time left. For a car in a dwell or closing phase it is the floor and the time left including the queued phases. While opening, `opening_in_ms` is the time left and the rest follows from the stop's outcome, so it is replayed. Snapshots built by hand without these fields are replayed as settled at `round(position)` now.

**Replay (`CarReplay`).** A pure function of a snapshot, the time and an optional extra call. It returns, for every rider and every queued call (and the extra call), the arrival time at its destination, keyed by call id. It starts where the snapshot says the car will be settled (or, while the doors are opening, finishes that stop first: riders for this floor get out at the end of opening, boarders get on, dwell, close), then repeats the elevator's own decision at each floor: open for a stop here (anyone getting out, or anyone boardable) or move to the next target. It only knows the calls assigned to this car, and it ends when the car has nothing left to do. A guard on the number of iterations prevents any chance of an endless loop.

**Cost.** `cost = (arrival_new - call.time_ms) + sum(arrival_with[id] - arrival_without[id] for id in existing)`.

**Performance.** Each decision replays every car twice. If a 500-passenger headless run takes more than 30 s, cap the replay to the car's nearest 40 queued calls and note it in the docs; do not cap otherwise.

**Start screen and CLI.** Three algorithms: Stupid (`round_robin`), Smart v1 (`smart_eta`), Smart v2 (`smart`).

## Decisions made with the owner

- Build step 2 now, as an upgrade of step 1. Compare by running the same seed with each algorithm.

## Left to the builder

- Internal structure of the replay, helper names, and the exact iteration guard, as long as the interfaces in the plan hold.

## Calls made by me

- Keep step 1 as `smart_eta` instead of deleting it, so the owner can compare v1, v2 and round robin.
- The new passenger's own wait counts in full; passengers' waits before the call are not counted, since they are the same with or without the call.
- Calls that other cars may serve instead (a passing car may take a passenger) are ignored by the replay.
