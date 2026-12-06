# Elevator Simulation: Software Components

Date: 2026-12-06. Course: Introduction to Software Engineering, Ariel University (Ex3).
Requirement IDs (FR, NFR) refer to `docs/SRS.md`.

## 1. High-level design

The program is written in Python. The simulation engine is separate from the GUI, so it can run without a window. The engine only knows the `Allocator` interface, so the phase 1 algorithm and any later algorithm are interchangeable.

```
call generator --+
                 +--> engine --> allocator (interface) --> chosen elevator
GUI click -------+       |
                         +--> building (elevators) --> metrics --> GUI, CSV log
```

Proposed libraries: pygame for the GUI, pytest for tests. No other dependencies are needed.

### 1.1 Repository layout

```
config/simulation.json
src/elevator_sim/
  config.py        models.py        generator.py     motion.py
  elevator.py      building.py      engine.py        metrics.py
  output.py        cli.py           gui.py           __main__.py
  allocation/
    base.py        round_robin.py
tests/
  unit/            scenarios/
docs/
README.md
```

The builder may adjust names, as long as the engine and GUI stay separate and the allocator interface stays as described in section 3.

## 2. Low-level design

All internal times are integer milliseconds. Floors are integers starting at 0.

### 2.1 Data classes

| Class | Fields |
| --- | --- |
| `SimulationConfig` | seed, building, elevators, doors, traffic, run, allocator (see SRS 4.1) |
| `Call` | id, time_ms, src, dst |
| `ElevatorSnapshot` | id, floor, state, queued calls (list of `Call`), current call or none |
| `ServedCall` | call, elevator_id, arrival_ms, waiting_ms |

`ElevatorSnapshot` is read-only. An allocator receives snapshots, never the live elevator objects.

### 2.2 Main classes

| Class | Responsibility | Public methods |
| --- | --- | --- |
| `ConfigLoader` | Read and validate JSON, fill in defaults | `load(path) -> SimulationConfig` |
| `CallGenerator` | Seeded random calls at a configurable rate | `next_call_time(now_ms)`, `make_call(now_ms) -> Call` |
| `MotionModel` | Travel and stop times | `travel_ms(floors) -> int`, `door_cycle_ms(transfers) -> int` |
| `Elevator` | State and behaviour of one car | `assign(call)`, `update(now_ms) -> list[ServedCall]`, `snapshot() -> ElevatorSnapshot` |
| `Building` | Holds the elevators | `snapshots() -> list`, `elevator(id)`, `update(now_ms)` |
| `Allocator` (abstract) | Choose an elevator for a call | `allocate(call, snapshots, now_ms) -> int`, `reset()` |
| `RoundRobinAllocator` | Phase 1 algorithm | inherits `allocate` |
| `SimulationEngine` | Clock, event loop, call intake | `add_call(call)`, `step()`, `run_until(end_ms)`, `drain()`, `results()` |
| `MetricsCollector` | Statistics | `on_served(served_call)`, `summary() -> dict` |
| `OutputWriter` | Result CSV | `write(served_calls, path)` |
| `Gui` | Window, drawing, input | `render(state)`, `handle_input()` |

### 2.3 Elevator behaviour (phase 1)

Each elevator keeps a first-in, first-out queue of assigned calls and serves one call at a time. The states are:

1. **Idle:** no calls. Stays at its floor with doors closed.
2. **To pickup:** moves to the call's source floor. If already there, goes straight to boarding.
3. **Boarding:** doors open (`open_s`), dwell of `max(min_dwell_s, transfers x transfer_per_passenger_s)`, doors close (`close_s`).
4. **To destination:** moves to the destination floor.
5. **Arrival:** doors open (`open_s`). The call's arrival time is the moment the doors finish opening. The passenger leaves during the dwell, doors close, and the elevator takes the next call or becomes idle.

Travel time for a given distance uses a trapezoid speed profile. Short distances never reach top speed (triangular profile). `MotionModel.travel_ms` computes it once per floor count, rounded to integer milliseconds. Check against the SRS hand scenario: 5 floors takes 9500 ms; 1 floor takes 3464 ms; 2 floors take 5000 ms.

## 3. Allocator interface and phase 1 algorithm

```python
class Allocator(ABC):
    @abstractmethod
    def allocate(self, call: Call, elevators: list[ElevatorSnapshot], now_ms: int) -> int:
        """Return the id of the elevator that will serve the call."""

    def reset(self) -> None:
        """Clear internal state before a new run."""
```

Rules for every allocator: it sees only the call, the snapshots and the time; it never sees future calls; once it returns an id, the choice is final.

### 3.1 Round robin (phase 1)

```
state: next = 0
allocate(call, elevators, now):
    chosen = next
    next = (next + 1) mod len(elevators)
    return elevators[chosen].id
```

Combined with the elevator behaviour in 2.3, each elevator serves its own calls in arrival order, one at a time. The algorithm ignores distance, direction and load on purpose. It is the baseline that phase 2 has to beat.

### 3.2 What phase 2 can use

The snapshot already carries each elevator's floor, state and queue. A smarter allocator can estimate when each elevator would finish its current work and add the new call where it costs least. If it needs more information (for example, the predicted arrival times), the snapshot is extended; the engine does not change.

## 4. Simulation loop

- **Fixed time steps.** The engine advances in steps of a fixed size (default 50 ms of simulated time). This makes results repeatable (NFR-02).
- **Real-time pacing (GUI).** The GUI loop advances the engine so that the simulation clock follows the wall clock times the speed setting. If a frame takes long, the engine takes several steps to catch up. Rendering never changes results.
- **Headless.** The runner calls `run_until(duration)` with no waiting, so a run finishes as fast as the machine allows.
- **Call intake.** Each step, the engine asks the generator whether a call is due, and also checks calls queued by GUI clicks. Each call goes to the allocator once, in order of arrival.
- **End of run.** `drain()` stops the generator, runs the engine until every elevator is idle, then the output writer writes the CSV. Closing the window does the same for calls served so far.

## 5. GUI

Proposed layout (the builder may change it):

- A vertical building with one row per floor and one column per elevator.
- Elevator rectangles move smoothly between floors and show door state.
- Waiting passengers are drawn at their source floor, with their destination and assigned elevator shown.
- A side panel shows the simulation clock, speed, calls served, calls pending, mean and maximum waiting time.
- Keyboard or buttons for pause and speed.
- Clicking a floor opens a small choice: pick a destination floor, or pick "random". This adds one call at the current simulation time.

## 6. Testing strategy

| Level | What is tested | Pass condition |
| --- | --- | --- |
| Unit | Config validation, generator, motion model, round-robin allocator, CSV output | Expected values, including bad input |
| Hand scenario | One idle elevator at floor 0, call 0 to 5 | Arrival 17.5 s, waiting time 17.5 s |
| Round robin | 5 calls with 4 elevators | Elevators 0, 1, 2, 3, 0 |
| Invariants | Random scenarios across seeds | Every call served once, time never decreases, elevators stay inside the building |
| Determinism | Same config and seed run twice | Byte-identical CSV files |
| Interface | A test allocator defined in the tests | Engine runs it without any engine change |
| Performance | One-hour simulated run, headless | Under 30 s |
| GUI | Manual checklist in `docs/gui-checklist.md` | All items observed |

Tests run headless and never wait on the wall clock.
