# Elevator Simulation: Statement of Work

Date: 2026-12-06. Course: Introduction to Software Engineering, Ariel University (Ex3).

## 1. Objective and scope

The team will build a real-time elevator simulation in Python. A GUI shows a building with several elevators running automatically, carrying passengers who follow random daily schedules, with calls also added by clicking. Each call is assigned to an elevator the moment it is made. The objective is to minimise the passengers' total waiting time, meaning the time from the call until arrival at the destination.

The client is the course staff of Introduction to Software Engineering, Ariel University (Ex3).

**Included:** problem definition, design, simulator with GUI, passengers with random schedules, elevators that carry several riders, click-to-add calls, a simple first allocation algorithm, headless mode, CSV result log, tests, and a short results summary.

**Excluded:** any hardware (ESP32, firmware, wireless links), a web version, emergency modes, safety logic, failure modelling, and machine-learning traffic prediction.

An earlier plan included an ESP32 implementation. That was a misunderstanding and has been dropped.

## 2. Phases

| Phase | Goal |
| --- | --- |
| Phase 1 | A working simulation with a deliberately simple algorithm: calls go to elevators in turn, and elevators carry up to 5 passengers, picking up and dropping off along their path. |
| Phase 2 | A smarter allocation algorithm, plugged into the same simulation, to reduce waiting time compared with phase 1. |

Phase 2 starts only after phase 1 is accepted. Phase 1 must make replacing the algorithm easy.

## 3. Work breakdown and deliverables

| # | Task | Deliverable | Stage |
| --- | --- | --- | --- |
| 1 | Define the problem and requirements | `docs/SRS.md` | 1 |
| 2 | Design | `docs/Software_Components.md` | 1 |
| 3 | Project set-up | Repository layout, README, config file, test runner | 1 |
| 4 | Core simulator (no GUI) | Config, call generator, motion model, elevators, engine, metrics | 2 |
| 5 | Phase 1 allocator | Allocator interface and round-robin algorithm | 2 |
| 6 | Result output and headless mode | CSV log and command-line runner | 2 |
| 7 | GUI | Window with building, elevators, passengers, metrics, click-to-add call | 3 |
| 8 | Testing | Automated tests and the GUI checklist | 2 to 4 |
| 9 | Phase 1 wrap-up | Updated README and a short phase 1 summary | 4 |
| 10 | Phase 2 | Smarter allocator and a comparison against the baseline | 5 |

## 4. Schedule and roles

**Schedule: to be filled in.** The assignment states no due date to the author, and the team has not yet given one. Stages run in order. Stage dates go here once the deadline is known.

| Stage | Content | Target date |
| --- | --- | --- |
| 1 | Documents and project set-up | _to be filled in_ |
| 2 | Core simulator, allocator interface, phase 1 allocator, headless mode | _to be filled in_ |
| 3 | GUI | _to be filled in_ |
| 4 | Testing, polish, phase 1 acceptance | _to be filled in_ |
| 5 | Phase 2: smarter algorithm | _to be filled in_ |

**Roles: to be filled in.** The team size is not yet known. Suggested areas to divide: simulation engine, allocation algorithms, GUI, and testing and documentation. One person may hold several areas.

| Area | Name |
| --- | --- |
| Simulation engine | _to be filled in_ |
| Allocation algorithms | _to be filled in_ |
| GUI | _to be filled in_ |
| Testing and documentation | _to be filled in_ |

## 5. Acceptance criteria

Phase 1 is accepted when:

- All "Must" requirements in `docs/SRS.md` pass their tests.
- A clean clone runs the simulation by following the README.
- Every generated or clicked call is served and appears in the CSV log with an elevator id and a waiting time.
- The same seed and config give identical results.
- The hand-computed scenario in the SRS (arrival at 17.5 s) passes.
- A different allocator can be plugged in by implementing one interface, with no change to the engine.
- The GUI checklist in `docs/gui-checklist.md` is complete.

Phase 2 is accepted when the smarter algorithm is compared with the baseline on the same seeds, and the results are reported honestly, including any case where it does not win.

## 6. Risks and dependencies

| Risk | Effect | Response |
| --- | --- | --- |
| The GUI takes too long | Core work slips | Build the headless engine first; keep the GUI simple |
| Real-time pacing makes tests slow or unrepeatable | Flaky tests | Fixed time steps; tests run headless with no waiting |
| The baseline queues grow without limit at high passenger counts | Very long waiting times | Report the passenger count with results; treat counts of hundreds as a stress test |
| The motion model is wrong | All timings wrong | Hand-computed scenario in the SRS as a test from the start |
| pygame does not support the newest Python | GUI will not start | Check the version before stage 3; use a supported Python if needed |
| Team size and deadline unknown | Schedule is a guess | Fill in the placeholders as soon as they are known |

Dependencies: Python 3.11 or later, pygame, pytest, and the team's git repository.
