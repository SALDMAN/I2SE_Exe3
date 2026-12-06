# Elevator Simulation: Software Requirements Specification

Date: 2026-12-06. Course: Introduction to Software Engineering, Ariel University (Ex3).
Design source: `docs/superpowers/specs/2026-12-06-elevator-simulation-design.md`.

## 1. Introduction

### 1.1 Purpose

This document specifies a real-time elevator simulation. A building has several elevators. Calls arrive over time, and each call is assigned to an elevator at the moment it arrives. The objective is to minimise the overall waiting time of passengers.

The work has two phases. Phase 1 builds the simulation with a deliberately simple allocation algorithm. Phase 2, later, adds a smarter algorithm that replaces the simple one without changing the simulation.

### 1.2 Scope

In scope: a desktop simulation in Python, a GUI showing the building and elevators, an automatic random call generator, click-to-add calls, a headless mode, and a CSV log of results.

Out of scope: any hardware (no ESP32, firmware, WiFi or Bluetooth), a web version, emergency modes, elevator failures, safety logic and machine-learning traffic prediction.

### 1.3 Definitions

| Term | Meaning |
| --- | --- |
| Call | One passenger request: call time, source floor and destination floor. The destination is known at call time. |
| Waiting time | Arrival time at the destination (doors finish opening there) minus the call time. This is the assignment's "time between calling and getting to the destination". |
| Elevator | One car, identified by an integer id starting at 0. |
| Allocator | The component that chooses an elevator for a call. |
| Simulation clock | The time inside the simulation, in integer milliseconds. |
| Headless | Running the simulation without opening a window. |

## 2. Overall description

The program simulates a building, its elevators and passengers on one computer. Users are the operator who runs and watches the simulation and the grader who reviews it. Passengers are generated automatically or added by the operator with a click.

### 2.1 Optimisation problem

Given a set of elevators E and calls c_i = (t_i, s_i, d_i) revealed one at a time, choose an elevator a(i) in E for each call so as to minimise the sum of (arrival_i minus t_i) over all calls i = 1 to N. Here arrival_i is the time the doors finish opening at floor d_i, and N is the number of calls.

Constraints:

- **Online:** a(i) is chosen at time t_i using only calls with time up to t_i.
- **Fixed assignment:** once chosen, a(i) does not change.
- **Order:** a passenger boards at s_i, after t_i, and leaves at d_i.
- **Physics:** travel respects maximum speed and acceleration. Each stop costs door and passenger transfer time.
- **Completeness:** every call is eventually served.

Because the problem is online, no algorithm can guarantee the best result in hindsight. Phase 2 compares algorithms on identical call lists produced by the same seed.

## 3. Functional requirements

Priority: Must is needed for acceptance in phase 1. Could is planned for phase 2.

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-01 | Load all parameters from defaults in code, optionally overridden by a JSON file. Reject invalid values with a message that names the field. | Must |
| FR-02 | Generate random calls automatically at a configurable rate. The same seed and config give the same sequence. Source and destination floors are uniform random and never equal. | Must |
| FR-03 | Let the user add a call by clicking a floor in the GUI. The user chooses the destination: a specific floor or a random one. | Must |
| FR-04 | Simulate a multi-floor building with several elevators, including movement with acceleration, doors, boarding and leaving. | Must |
| FR-05 | Run in real time: the simulation clock follows the wall clock multiplied by a speed setting (default 1x). | Must |
| FR-06 | Assign an elevator to each call at its arrival, without knowledge of future calls, through the Allocator interface. | Must |
| FR-07 | Phase 1 allocator: calls go to elevators in turn (round robin). Each elevator serves its own queue in arrival order, one passenger at a time. | Must |
| FR-08 | Show in the GUI: floors, elevators and their positions, door state, waiting passengers, assignments, the simulation clock. | Must |
| FR-09 | Show live metrics: calls served, calls pending, mean and maximum waiting time. | Must |
| FR-10 | Provide a headless mode that runs a configured duration without a window. | Must |
| FR-11 | At the end of a run, serve remaining calls (no new calls), then write a CSV log of all served calls. | Must |
| FR-12 | Replace the allocator by implementing one interface, with no change to the simulation engine. | Must |
| FR-13 | Start, pause and change the speed of the simulation from the GUI. | Should |
| FR-14 | Compare allocators on the same seeds and report mean, 95th percentile and maximum waiting time. | Could (phase 2) |
| FR-15 | A smarter allocator that lowers total waiting time compared with the phase 1 baseline. | Could (phase 2) |

## 4. Data

### 4.1 Parameters

Floors are numbered 0 (lobby) to floors minus 1. Times are in seconds and distances in metres. Internally the simulation uses integer milliseconds. Defaults are the author's choices, listed in the design document.

```json
{
  "seed": 42,
  "building": { "floors": 16, "floor_height_m": 3.0 },
  "elevators": {
    "count": 4,
    "max_speed_mps": 2.0,
    "acceleration_mps2": 1.0,
    "start_floor": 0
  },
  "doors": {
    "open_s": 2.0,
    "close_s": 2.0,
    "min_dwell_s": 2.0,
    "transfer_per_passenger_s": 1.0
  },
  "traffic": { "calls_per_minute": 4.0 },
  "run": { "duration_s": 3600, "speed": 1.0 },
  "allocator": { "method": "round_robin" }
}
```

On load, seconds are converted once to integer milliseconds by rounding half up.

### 4.2 Call

A call has an id, a time, a source floor and a destination floor. The id is a running counter in order of arrival. Rules: times do not decrease, floors are within the building, and the source differs from the destination.

### 4.3 Result log (CSV)

One row per served call, written at the end of a run.

```csv
id,call_time,src,dst,elevator_id,arrival_time,waiting_time
0,0.0,0,5,0,17.5,17.5
```

All times are in seconds with one decimal place. `arrival_time` is when the doors finish opening at the destination.

## 5. Non-functional requirements

The numeric limits are proposed targets, to be confirmed by measurement.

| ID | Area | Requirement |
| --- | --- | --- |
| NFR-01 | Responsiveness | The GUI stays responsive and redraws at least 30 frames per second at 1x speed with default parameters. |
| NFR-02 | Determinism | The same config and seed give identical results, in headless mode and in the GUI. The simulation advances in fixed time steps. |
| NFR-03 | Speed | A one-hour simulated run completes headless in under 30 seconds. |
| NFR-04 | Maintainability | A new allocator is added by implementing one interface. The engine does not import any concrete allocator. |
| NFR-05 | Portability | Runs on Windows with Python 3.11 or later. Linux and macOS should work but are not tested. |
| NFR-06 | Separation | The engine does not depend on pygame, so tests and headless runs work without a display. |
| NFR-07 | Scale | Supports at least 8 elevators and 64 floors. |

## 6. Verification

### 6.1 Hand-computed scenario

Setup: one idle elevator at floor 0 with doors closed, default parameters, one call at time 0 from floor 0 to floor 5.

- Doors open: 2.0 s.
- Passenger boards: dwell is max(min_dwell 2.0 s, 1 passenger x 1.0 s) = 2.0 s.
- Doors close: 2.0 s. Leaves floor 0 at 6.0 s.
- Travel of 5 floors is 15 m. Accelerating to 2 m/s takes 2 s and covers 2 m, and braking is the same, so 4 m in 4 s. The remaining 11 m at 2 m/s takes 5.5 s. Total 9.5 s, arriving at 15.5 s.
- Doors open at floor 5: 2.0 s, finishing at 17.5 s.

Expected: arrival time 17.5 s, waiting time 17.5 s.

### 6.2 Other checks

| Requirements | Verified by |
| --- | --- |
| FR-01, FR-02 | Unit tests: validation, seeded generation, same seed gives same list |
| FR-04, FR-06, FR-11 | Hand scenario and invariant tests across seeds: every call served once, time never decreases, elevators stay in the building |
| FR-07 | Unit test: 5 calls with 4 elevators go to elevators 0, 1, 2, 3, 0; each elevator serves its calls in arrival order |
| FR-12, NFR-04 | A test allocator defined in the tests runs without changing the engine |
| NFR-02 | Run twice, compare CSV files byte for byte |
| NFR-03 | Timed headless run |
| FR-03, FR-05, FR-08, FR-09, FR-13, NFR-01 | GUI demonstration checklist in `docs/gui-checklist.md` |

### 6.3 Assumptions

- One call is one passenger.
- In phase 1 each elevator carries one passenger at a time, so capacity limits do not apply.
- The call rate must stay below what the elevators can serve, or the baseline's queues grow without limit. The default is 4 calls per minute with 4 elevators.
- No elevator failures or emergency modes are modelled.
