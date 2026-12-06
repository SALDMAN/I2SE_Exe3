# Elevator Simulation: Design

Date: 2026-12-06. Course: Introduction to Software Engineering, Ariel University (Ex3).

This document replaces the earlier plan in the SRS, SOW and Software Components `.docx` files. Those assumed an ESP32 implementation. That was a miscommunication: the project is a software simulation only.

## 1. Intent

The assignment: given a multi-story building with a set of smart elevators, design a system that allocates an elevator to each call. The allocation is online (real time, no knowledge of future calls). The objective is to minimise the overall waiting time, meaning the time from calling an elevator until reaching the destination.

The team will build a real-time simulation on a computer, written mainly in Python. A GUI shows a building and its elevators running automatically. The work has two phases:

1. **Phase 1 (now):** a working simulation with a deliberately simple allocation algorithm.
2. **Phase 2 (later):** a smarter algorithm, plugged into the same simulation, to minimise waiting time.

The reason for this order: the team wants a trustworthy simulation and a baseline to measure against before optimising anything.

## 2. Goals

- A building with floors and several elevators, simulated in real time.
- Calls arrive automatically at random. The user can also click a floor in the GUI to add a call.
- Each call is assigned to an elevator at the moment it arrives, using only information available then.
- The GUI shows the building, the elevators moving, waiting passengers, and the waiting-time results as they happen.
- The allocation algorithm sits behind one interface, so phase 2 replaces it without changing the simulator.
- The waiting time of every call is measured exactly as the assignment defines it.

## 3. Non-goals

- No hardware of any kind. No ESP32, firmware, WiFi, Bluetooth or wireless link.
- No web version. It runs as a desktop program on the computer.
- No smart algorithm in phase 1.
- No emergency modes, elevator failures or safety logic.
- No machine-learning prediction of traffic.

## 4. Anti-goals

Failures even if the program technically runs:

- The simulation is not real time, or the GUI freezes while running.
- The waiting times it reports are not the assignment's definition (call time to arrival at the destination).
- Replacing the algorithm requires editing the simulator.
- The algorithm uses information it should not have, such as future calls.

## 5. Constraints

- Main language: Python. Python 3.11 or later.
- GUI: pygame (see decisions: this was the author's choice, not the user's).
- Runs on the team's computers (Windows at least).
- Tests with pytest.
- Code and documents live in the existing git repository `SALDMAN/I2SE_Exe3`.

## 6. Behaviour

### 6.1 Calls

A call has a time, a source floor and a destination floor. The destination is known at the moment of the call (confirmed by the user). A call's **waiting time** is the arrival time at the destination minus the call time.

Calls come from two sources: a random generator running automatically, and the user clicking in the GUI. Both feed the same input to the allocator.

### 6.2 Phase 1 algorithm (decided by the user)

The deliberately simple rule:

- Calls go to the elevators in turn: call 1 to elevator 0, call 2 to elevator 1, and so on, wrapping around after the last elevator.
- Each elevator serves its own queue strictly in arrival order, one passenger at a time: go to the pickup floor, take the passenger to the destination, then take the next call.
- It never looks at distance or direction.

### 6.3 Phase 2

Out of scope for this build. The only requirement now is that the allocator interface is small enough for a new algorithm to replace round-robin with no change to the simulator.

### 6.4 GUI

The user's picture: a window showing a building with elevators, running by itself. Shown: floors, elevators and their positions, waiting passengers, the simulation clock, and live waiting-time numbers (at least mean and maximum). Controls: add a call by clicking a floor. For a clicked call the user chooses the destination: either a specific floor or a random one (decided by the user). The exact control, such as a second click or a small menu, is left to the builder.

## 7. Decisions

Decided by the user:

- Software simulation only, real time, on the computer.
- Python is the main language.
- GUI shows a building and elevators and runs automatically.
- Random calls and click-to-add calls both exist.
- The destination is known when the call is made, so a call is one record: time, source, destination.
- When adding a call by click, the user chooses a specific destination floor or a random one.
- Phase 1 uses a "stupid" algorithm: round-robin assignment, per-elevator first-in-first-out, one passenger at a time.
- Improvement of the algorithm comes later.
- The three documents (SRS, SOW, Software Components) become Markdown files.

The author's calls (the user can override any of these):

- pygame for the GUI.
- 16 floors and 4 elevators by default, configurable.
- Motion defaults carried over from the earlier draft: 3 m floor height, 2 m/s top speed, 1 m/s^2 acceleration, 2 s door opening, 2 s door closing, 1 s per passenger transfer.
- "Real time" means the simulation clock follows the wall clock multiplied by a speed setting (default 1x). The speed can be raised for testing.
- The random generator draws arrival times at a configurable rate with a seed, and picks source and destination floors uniformly, with source different from destination. Traffic patterns such as morning rush are not in phase 1.
- The simulator engine is separate from the GUI and can also run without a window. This is needed for tests and, in phase 2, for comparing algorithms.
- A CSV log of completed calls (call time, source, destination, elevator, arrival time, waiting time) is written at the end of a run. This is optional output and cheap, and it will help in phase 2.
- Passenger capacity limits do not apply in phase 1, because each elevator carries one passenger at a time.
- Parameters live in one config object with defaults in code, optionally overridden by a JSON file.
- Floors are numbered 0 to 15, with 0 as the lobby. All elevators start at floor 0 with doors closed.
- The default random call rate is 4 calls per minute. Phase 1 serves one passenger at a time per elevator, so a heavy rate makes the queues grow without limit; 4 per minute keeps the four elevators below saturation. The rate is configurable, and a high rate is a useful stress test of the baseline.
- A run ends when the user closes the window, or in headless mode when the configured duration passes. At the end, no new calls are generated, the remaining queue is served (drained), and then the CSV log is written. Closing the window also writes the CSV for all calls served so far.
- The simulation advances in fixed time steps in both the GUI and headless modes, so the same seed and config give the same result in both. Wall-clock jitter only changes how fast the picture updates, never the results.
- The SRS must contain a hand-computed test scenario for the motion model. The author will derive it from the earlier draft: one idle elevator at floor 0, one call from 0 to 5, arrival at 17.5 s with the default motion parameters.
- The documents are written first, then the code plan. The team size and deadline are not yet known, so the SOW will carry clearly marked placeholders for the schedule and work split until the user supplies them.

## 8. Deliverables

- `docs/SRS.md`: requirements, optimisation problem, data and the measurement definition.
- `docs/SOW.md`: scope, phases, work split, schedule, risks, acceptance criteria.
- `docs/Software_Components.md`: structure, classes, the allocator interface, the phase 1 algorithm, testing strategy.
- Working Python simulation with GUI, config and tests (a later plan, after these documents).
- README updated to match.

The old `.docx` files and the earlier `docs/design-review.md` and test stubs describe the abandoned ESP32 plan. They need to be retired once the new documents exist.

## 9. Left to the builder

- Exact module and class layout, as long as the allocator interface and the engine/GUI split hold.
- The elevator motion model details, as long as the test scenario in the SRS is satisfied.
- GUI layout and visual style.
- Which pytest cases to write beyond those the SRS requires.
- How to retire the old files (delete versus archive), subject to the user's wishes.

## 10. Acceptance

- A clean clone runs the simulation by following the README.
- Every call generated or clicked is served, with a recorded waiting time.
- The same seed and config give identical results in headless mode.
- The allocator can be replaced by implementing one interface, with no change to the simulator.
- Automated tests pass.
