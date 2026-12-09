# Elevator Simulation: Software Requirements Specification

Date: 2026-12-06, updated 2026-12-07 for passengers. Course: Introduction to Software Engineering, Ariel University (Ex3).
Design sources: `docs/superpowers/specs/2026-12-06-elevator-simulation-design.md` and `docs/superpowers/specs/2026-12-07-passengers-design.md`.

## 1. Introduction

### 1.1 Purpose

This document specifies a real-time elevator simulation. A building has several elevators. Passengers follow daily schedules through the building, and each time a passenger starts a move, a call is made and assigned to an elevator at that moment. Elevators carry several passengers at once. The objective is to minimise the overall waiting time of passengers.

The work has two phases. Phase 1 builds the simulation with a deliberately simple allocation algorithm (round robin). Phase 2, later, adds a smarter algorithm that replaces the simple one without changing the simulation.

### 1.2 Scope

In scope: a desktop simulation in Python, a GUI showing the building, elevators and passengers, passengers with random schedules, click-to-add calls, an optional random call generator, a headless mode, and a CSV log of results.

Out of scope: any hardware (no ESP32, firmware, WiFi or Bluetooth), a web version, emergency modes, elevator failures, safety logic and machine-learning traffic prediction.

### 1.3 Definitions

| Term | Meaning |
| --- | --- |
| Passenger | A person with a schedule. Passengers are numbered from 0. |
| Schedule | `move, delay, move, delay, ..., move`. It starts and ends at floor 0. A delay starts only when the previous move has finished, and a move starts only when the previous delay has finished. |
| Day | The simulated time of one run: 1 hour by default (`run.duration_s`). Every schedule starts at the start of the day. |
| Call | One move of a passenger: call time, source floor and destination floor. The destination is known at call time. |
| Rider | A passenger inside an elevator. |
| Waiting time | Arrival time at the destination (doors finish opening there) minus the call time. This is the assignment's "time between calling and getting to the destination". |
| Elevator | One car, identified by an integer id starting at 0. It carries at most 5 riders by default. |
| Allocator | The component that chooses an elevator for a call. |
| Simulation clock | The time inside the simulation, in integer milliseconds. |
| Headless | Running the simulation without opening a window. |

## 2. Overall description

The program simulates a building, its elevators and its passengers on one computer. Users are the operator who runs and watches the simulation and the grader who reviews it. Passengers come from generated schedules, and the operator can add one-off calls with a click.

### 2.1 Optimisation problem

Given a set of elevators E and calls c_i = (t_i, s_i, d_i) revealed one at a time, choose an elevator a(i) in E for each call so as to minimise the sum of (arrival_i minus t_i) over all calls i = 1 to N. Here arrival_i is the time the doors finish opening at floor d_i, and N is the number of calls.

Constraints:

- **Online:** a(i) is chosen at time t_i using only calls with time up to t_i.
- **Assignment:** the allocator chooses an elevator when the call arrives. The passenger is then served by whichever elevator that has a stop at their floor and is going their way picks them up first. This may be a different elevator from a(i).
- **Order:** a passenger boards at s_i, after t_i, and leaves at d_i.
- **Capacity:** an elevator never carries more than its capacity.
- **Physics:** travel respects maximum speed and acceleration. Each stop costs door and passenger transfer time.
- **Completeness:** every call is eventually served and every schedule is finished.

Because the problem is online, no algorithm can guarantee the best result in hindsight. Phase 2 compares algorithms on identical passenger lists produced by the same seed.

## 3. Functional requirements

Priority: Must is needed for acceptance in phase 1. Could is planned for phase 2.

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-01 | Load all parameters from defaults in code, optionally overridden by a JSON file. Reject invalid values with a message that names the field. | Must |
| FR-02 | Generate passenger schedules from a seed: 10 to 20000 passengers (or 0 for none), 2 to 6 moves each, starting and ending at floor 0, with a first-move delay of 0 to 10 s and later delays of 1 to 10 minutes. The same seed and config give the same schedules. Consecutive floors differ. | Must |
| FR-03 | Let the user add a call by clicking a floor in the GUI. The user chooses the destination: a specific floor or a random one. | Must |
| FR-04 | Simulate a multi-floor building with several elevators, including movement with acceleration, doors, boarding and leaving. | Must |
| FR-05 | Run in real time: the simulation clock follows the wall clock multiplied by a speed setting (default 1x). | Must |
| FR-06 | Assign an elevator to each call at its arrival, without knowledge of future calls, through the Allocator interface. | Must |
| FR-07 | Phase 1 allocator: calls go to elevators in turn (round robin). | Must |
| FR-08 | Show in the GUI: floors, elevators and their positions, door state, direction, riders, waiting passengers (purple), resting passengers (blue), the number of passengers on each floor, assignments, the simulation clock. | Must |
| FR-09 | Show live metrics: passengers finished, calls served, calls pending, mean and maximum waiting time. | Must |
| FR-10 | Provide a headless mode that runs a configured duration without a window. | Must |
| FR-11 | At the end of a run, finish every passenger's schedule (no new schedules start), then write a CSV log of all served calls. | Must |
| FR-12 | Replace the allocator by implementing one interface, with no change to the simulation engine. | Must |
| FR-13 | Start, pause and change the speed of the simulation from the GUI. | Should |
| FR-14 | Compare allocators on the same seeds and report mean, 95th percentile and maximum waiting time. | Could (phase 2) |
| FR-15 | A smarter allocator that lowers total waiting time compared with the phase 1 baseline. | Could (phase 2) |
| FR-16 | An elevator carries at most `elevators.capacity` riders (default 5). | Must |
| FR-17 | An elevator stops only at floors where one of its stops is (a rider's destination, or the floor of a waiting passenger assigned to it). At a stop riders get out first, then waiting passengers on that floor who are going in the elevator's direction board, whichever elevator they were assigned to, in order of call time, up to the capacity. | Must |
| FR-18 | An elevator with nothing to do stays where it is and never returns to floor 0 on its own. | Must |
| FR-19 | Optionally generate random one-off calls at a configurable rate (`traffic.calls_per_minute`, default 0 = off). | Could |

## 4. Data

### 4.1 Parameters

Floors are numbered 0 (lobby) to floors minus 1. Times are in seconds and distances in metres. Internally the simulation uses integer milliseconds. Defaults are the author's choices, listed in the design documents.

```json
{
  "seed": 42,
  "building": { "floors": 16, "floor_height_m": 3.0 },
  "elevators": {
    "count": 4,
    "max_speed_mps": 2.0,
    "acceleration_mps2": 1.0,
    "start_floor": 0,
    "capacity": 5,
    "parking": "none"
  },
  "doors": {
    "open_s": 2.0,
    "close_s": 2.0,
    "min_dwell_s": 2.0,
    "transfer_per_passenger_s": 1.0
  },
  "traffic": { "calls_per_minute": 0.0 },
  "passengers": {
    "count": 50,
    "moves": 4,
    "delay_s": 300,
    "max_start_delay_s": 10,
    "pattern": "burst"
  },
  "run": { "duration_s": 3600, "speed": 1.0 },
  "allocator": { "method": "round_robin", "reassign": false }
}
```

On load, seconds are converted once to integer milliseconds by rounding half up. `passengers.count` must be 0 or between 10 and 20000. `passengers.moves` (at least 2; the start screen allows 2 to 100) is the number of moves in every schedule; a building with 2 floors allows only 2. `passengers.delay_s` is the base delay between moves; each gap varies by up to 5% either side. Every schedule is planned to end at least 5% of the day before the day ends: if `moves` and `delay_s` do not fit, the delay is shortened (worst case, rounded down to whole milliseconds), and the start screen and headless run say so. A day too short for the start offset is rejected (unless there are no passengers).

`allocator.reassign` (boolean, default false): when true, every 5 s of simulated time the allocator may hand calls that have not been picked up yet to another elevator.

`passengers.pattern` is `"burst"` (every passenger starts in the first `max_start_delay_s` seconds and moves every `delay_s` seconds, ±5%) or `"rush"` (calls scheduled at times of day: the first in the morning window 0 to 20% of the day, the last in the evening window 78 to 95%, those between in the lunch window 40 to 55%, each window with a triangular peak; `delay_s` is not used; a passenger calls at the later of the scheduled time and the arrival from the previous trip).

`elevators.parking` is `"none"` (an idle car stays where it is) or `"lobby"` (an idle car drives to floor 0; a call that arrives during that trip stops the car at the pickup floor if it is on the way, otherwise at the first floor the car can still brake for).

`run.duration_s` is the length of the day. When the day ends, passengers who are still part-way through their schedule finish it, and then the run is over.

### 4.2 Call

A call has an id, a time, a source floor, a destination floor, a passenger id and a leg number. The id is a running counter in order of arrival. Rules: times do not decrease, floors are within the building, and the source differs from the destination. Calls added by a click or by the optional random generator are one-off passengers: their passenger ids start after the scheduled passengers, and their leg is 0.

### 4.3 Result log (CSV)

One row per served call, written at the end of a run.

```csv
id,call_time,src,dst,elevator_id,arrival_time,waiting_time,passenger_id,leg
0,0.0,0,5,0,17.5,17.5,0,0
```

All times are in seconds with one decimal place. `arrival_time` is when the doors finish opening at the destination. `elevator_id` is the elevator that delivered the passenger. `leg` counts from 0.

## 5. Non-functional requirements

The numeric limits are proposed targets, to be confirmed by measurement.

| ID | Area | Requirement |
| --- | --- | --- |
| NFR-01 | Responsiveness | The GUI stays responsive and redraws at least 30 frames per second at 1x speed with default parameters. |
| NFR-02 | Determinism | The same config and seed give identical results, in headless mode and in the GUI. The simulation advances in fixed time steps. |
| NFR-03 | Speed | A one-hour simulated run completes headless in under 30 seconds. A run with 500 passengers also completes headless in under 30 seconds. |
| NFR-04 | Maintainability | A new allocator is added by implementing one interface. The engine does not import any concrete allocator. |
| NFR-05 | Portability | Runs on Windows with Python 3.11 or later. Linux and macOS should work but are not tested. |
| NFR-06 | Separation | The engine does not depend on pygame, so tests and headless runs work without a display. |
| NFR-07 | Scale | Supports up to 30 elevators, 64 floors and 20000 passengers (the start screen limits). Run time grows faster than linearly with passengers: 500 passengers run in under 30 seconds with every algorithm, 2000 passengers take about 15 seconds with Stupid and several minutes with Smart v2, so very large runs are slow. With more than about 15 elevators the live view draws plain bars without labels. |

## 6. Verification

### 6.1 Hand-computed scenarios

**Scenario A (one call).** One idle elevator at floor 0 with doors closed, default parameters, one call at time 0 from floor 0 to floor 5.

- Doors open: 2.0 s.
- Passenger boards: dwell is max(min_dwell 2.0 s, 1 passenger x 1.0 s) = 2.0 s.
- Doors close: 2.0 s. Leaves floor 0 at 6.0 s.
- Travel of 5 floors is 15 m. Accelerating to 2 m/s takes 2 s and covers 2 m, and braking is the same, so 4 m in 4 s. The remaining 11 m at 2 m/s takes 5.5 s. Total 9.5 s, arriving at 15.5 s.
- Doors open at floor 5: 2.0 s, finishing at 17.5 s.

Expected: arrival time 17.5 s, waiting time 17.5 s.

**Scenario B (two passengers, one elevator).** One elevator, two passengers who both have the schedule `0 -> 5, wait 10 s, 5 -> 0`, with a first-move delay of 0.

- Both call at 0 s. The doors open at floor 0 until 2.0 s. Both board (2 people, dwell max(2.0, 2 x 1.0) = 2.0 s), the doors close at 6.0 s.
- Travel of 5 floors takes 9.5 s, arriving at 15.5 s. Doors open until 17.5 s. Both arrive at 17.5 s with a waiting time of 17.5 s.
- Both get out (dwell 2.0 s) and the doors close at 21.5 s. The elevator is idle on floor 5.
- Each waits 10 s, so both call again at 27.5 s. Doors open until 29.5 s, both board, dwell 2.0 s, doors close at 33.5 s.
- Travel of 5 floors takes 9.5 s, arriving at 43.0 s. Doors open until 45.0 s.

Expected CSV rows:

```csv
0,0.0,0,5,0,17.5,17.5,0,0
1,0.0,0,5,0,17.5,17.5,1,0
2,27.5,5,0,0,45.0,17.5,0,1
3,27.5,5,0,0,45.0,17.5,1,1
```

### 6.2 Other checks

| Requirements | Verified by |
| --- | --- |
| FR-01, FR-02 | Unit tests: validation, seeded schedules, same seed gives same list, 2-floor building |
| FR-04, FR-06, FR-11 | Hand scenarios and invariant tests across seeds: every call served once, time never decreases, elevators stay in the building, every passenger finishes at floor 0 |
| FR-07 | Unit test: 5 calls with 4 elevators are given to elevators 0, 1, 2, 3, 0 |
| FR-16, FR-17, FR-18 | Elevator tests: capacity never exceeded, boarding on the way, reversing at a pickup, a stale stop skipped, an idle elevator not moving |
| FR-12, NFR-04 | A test allocator defined in the tests runs without changing the engine |
| NFR-02 | Run twice, compare results and CSV files byte for byte; one big time jump equals many small steps |
| NFR-03, NFR-07 | Timed headless runs, one hour and 500 passengers |
| FR-03, FR-05, FR-08, FR-09, FR-13, NFR-01 | GUI demonstration checklist in `docs/gui-checklist.md` |

### 6.3 Assumptions

- One call is one passenger making one move.
- Passengers do not interact apart from sharing elevators.
- With the defaults (4 elevators, 16 floors), the default hour-long day with 50 passengers is lightly loaded, because passengers spend most of the day resting between moves. The load rises with the passenger count and falls with longer delays; a very short day, or hundreds of passengers, can overload the building, so queues grow and waiting times become very long. Such runs show the baseline under stress. They are not normal behaviour.
- No elevator failures or emergency modes are modelled.
