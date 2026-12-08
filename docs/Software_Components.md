# Elevator Simulation: Software Components

Date: 2026-12-06, updated 2026-12-07 for passengers. Course: Introduction to Software Engineering, Ariel University (Ex3).
Requirement IDs (FR, NFR) refer to `docs/SRS.md`.

## 1. High-level design

The program is written in Python. The simulation engine is separate from the GUI, so it can run without a window. The engine only knows the `Allocator` interface, so the phase 1 algorithm and any later algorithm are interchangeable.

```
passengers (schedules) --+
random call generator ---+--> engine --> allocator (interface) --> chosen elevator
GUI click ---------------+       |
                                 +--> building (elevators + floors) --> metrics --> GUI, CSV log
```

Libraries: pygame-ce for the GUI (the `pygame` package does not install on Python 3.14), pytest for tests.

### 1.1 Repository layout

```
config/simulation.json
src/elevator_sim/
  config.py      models.py       schedule.py     generator.py    motion.py
  floors.py      elevator.py     building.py     engine.py       metrics.py
  output.py      cli.py          pacing.py       gui.py          gui_layout.py
  call_picker.py __main__.py
  allocation/
    __init__.py  base.py         round_robin.py
tests/
  unit/            scenarios/
docs/
README.md
```

## 2. Low-level design

All internal times are integer milliseconds. Floors are integers starting at 0.

### 2.1 Data classes

| Class | Fields |
| --- | --- |
| `SimulationConfig` | seed, floors, floor_height_m, elevator_count, max_speed_mps, acceleration_mps2, start_floor, open_ms, close_ms, min_dwell_ms, transfer_ms, calls_per_minute, duration_ms, speed, step_ms, allocator_method, elevator_capacity, passenger_count, moves, delay_ms, max_start_delay_ms |
| `Call` | id, time_ms, src, dst, passenger_id, leg |
| `Passenger` | id, floors (starts and ends at 0), delays_ms (delay before each move) |
| `ElevatorSnapshot` | id, floor, position (fractional floors), state (`idle`, `moving`, `doors`), doors_open, direction (+1, -1 or 0), capacity, riders (tuple of `Call`), queue (assigned calls still waiting); optional, last, with defaults: settle_floor, settle_in_ms, opening_in_ms, trip_from_floor, trip_elapsed_ms, parking (see 3.3) |
| `ServedCall` | call, elevator_id (the elevator that delivered the passenger), arrival_ms, waiting_ms |

`ElevatorSnapshot` is read-only. An allocator receives snapshots, never the live elevator objects.

### 2.2 Main classes

| Class | Responsibility | Public methods |
| --- | --- | --- |
| `load_config` | Read and validate JSON, fill in defaults | `load_config(path) -> SimulationConfig`, `default_config()`, `check_passenger_count(n)`, `validate_config(cfg)`, `effective_delay_ms(cfg)` (the delay after shrinking to fit 95% of the day) |
| `generate_passengers` | Seeded random schedules (`burst`, or `rush` with absolute call times `Passenger.at_ms`) | `generate_passengers(cfg) -> list[Passenger]` |
| `Population` | Tracks each passenger's place in their schedule and when the next move is due | `due(now_ms)`, `on_arrived(passenger_id, leg, arrival_ms)`, `all_finished()`, `total`, `finished_count` |
| `CallGenerator` | Optional seeded random one-off calls | `due(now_ms) -> list[(time_ms, src, dst)]`, `stop()` |
| `MotionModel` | Travel and stop times | `travel_ms(floors)`, `dwell_ms(transfers)`, `progress(floors, elapsed_ms)` |
| `Floors` | Passengers waiting on floors, shared by all elevators | `add`, `is_waiting`, `waiting_at(floor)`, `take`, `counts()` |
| `Elevator` | State and behaviour of one car | `assign(call, now_ms)`, `next_event_ms()`, `advance()`, `update(now_ms)`, `snapshot()`, `is_idle()` |
| `Building` | Holds the elevators and the shared floors | `snapshots()`, `assign(id, call, now_ms)`, `update(now_ms)`, `all_idle()`, `waiting_counts()` |
| `Allocator` (abstract) | Choose an elevator for a call | `allocate(call, snapshots, now_ms) -> int`, `reset()` |
| `RoundRobinAllocator` | Phase 1 algorithm | inherits `allocate` |
| `SimulationEngine` | Clock, event loop, call intake | `add_call(src, dst)`, `step()`, `run_until(end_ms)`, `drain()`, `served()`, `snapshots()`, `pending_count()`, `waiting_by_floor()`, `passenger_total`, `passengers_finished`, `run_summary()` (includes `passenger_mean_ms`) |
| `MetricsCollector` | Statistics | `on_served(served_call)`, `summary() -> dict` |
| `write_csv` | Result CSV | `write_csv(served_calls, path)` |
| `Pacer` | Real-time pacing for the GUI | `advance(dt_s) -> steps`, `set_speed`, `set_paused` |
| `CallPicker` | Click-to-add destination choice | `click_floor`, `choose`, `choose_random`, `cancel` |
| `Gui` | The run view: window, drawing, input | `handle_event`, `run_frame`, `finish` (returns the run summary), `panel_lines`, `menu_buttons`, `end_requested`, `quit_requested` |
| `StartScreen` | The start screen: algorithm choice, parameter fields, last results | `handle_event`, `draw`, `start_requested`, `quit_requested`, `error` |
| `StartForm` | Typed text in, validated `SimulationConfig` out (no pygame) | `set_value`, `build() -> SimulationConfig`, `delay_note()`, `FIELDS`, `FormError` |
| `run_gui` | Loop: start screen, run, start screen with results | `run_gui(cfg, out_path=None, max_frames=None)` |
| `algorithm_options` | Algorithms offered on the start screen; an option is disabled when nothing is registered under its key | `algorithm_options() -> list[AlgorithmOption]` |

### 2.3 Elevator behaviour (phase 1)

An elevator carries up to `elevator_capacity` riders and has a direction. It keeps the calls assigned to it that are still waiting. Its stops are the destinations of its riders and the source floors of those calls (the latter only while it has room).

1. **Idle:** no stops. It stays on its floor with the doors closed. It never goes back to floor 0 on its own.
2. **Next stop:** when it is free, it goes to the nearest stop ahead in its direction. If there is none ahead, it turns round and goes to the nearest stop behind it. A stop added during a trip, for a passenger the car would board, is taken if the car can still brake for it: the trip is shortened to that floor while the car is before the point where braking for it would begin (a shorter trip follows the same speed curve until then). Otherwise it is served on a later pass.
3. **At a stop:** the doors open. When they have finished opening, riders whose destination is this floor get out (their arrival time is that moment), then waiting passengers on this floor who are going in the elevator's direction board, in order of call time, up to the capacity. This includes passengers assigned to other elevators. An empty elevator takes the direction of the earliest passenger assigned to it who is waiting on this floor, so it can turn round at a pickup.
4. **Dwell and close:** a dwell of `max(min_dwell, people moved x transfer time)` (none if nobody moved), then the doors close, then it decides what to do next.
5. **Stale stops:** a stop is skipped if nobody gets out and nobody is left to board (another elevator took the passenger).

Travel time for a given distance uses a trapezoid speed profile. Short distances never reach top speed (triangular profile). `MotionModel.travel_ms` computes it once per floor count, rounded to integer milliseconds. Check against the SRS hand scenarios: 5 floors takes 9500 ms; 1 floor takes 3464 ms; 2 floors take 5000 ms.

## 3. Allocator interface and phase 1 algorithm

```python
class Allocator(ABC):
    @abstractmethod
    def allocate(self, call: Call, elevators: list[ElevatorSnapshot], now_ms: int) -> int:
        """Return the id of the elevator that will serve the call."""

    def reassign(self, elevators: list[ElevatorSnapshot], now_ms: int) -> list[tuple[int, int]]:
        """Optional: (call id, new elevator id) moves for calls not picked up yet. Default: none."""

    def reset(self) -> None:
        """Clear internal state before a new run."""
```

Rules for every allocator: it sees only the call, the snapshots and the time; it never sees future calls. The id it returns gives the call a stop on that elevator. Another elevator that stops at the same floor first may take the passenger instead.

### 3.1 Round robin (phase 1)

```
state: next = 0
allocate(call, elevators, now):
    chosen = next
    next = (next + 1) mod len(elevators)
    return elevators[chosen].id
```

The algorithm ignores distance, direction and load on purpose. It is the baseline that phase 2 has to beat.

### 3.2 Smart v1: estimated arrival plus load (`EtaAllocator`)

Registered as `smart_eta`; `create_allocator(name, cfg)` passes the config because the estimate needs the motion model and door timings. For each elevator it estimates when the car would reach the call's floor, then adds 2 s for each passenger already assigned to it (`LOAD_PENALTY_MS`). The lowest cost wins; ties go to the lowest id.

- If the car can pick up on its way (it is empty, or the floor is ahead, the passenger goes the same way and there is room), the estimate is the travel time to the floor plus the door time of each stop on the way.
- Otherwise it must finish its sweep first: travel to the farthest stop ahead, then back to the floor, plus the door time of every stop on that path.

It ignores the delay it causes to passengers already assigned; v2 counts that.

### 3.3 Smart v2: least added waiting time (`MarginalCostAllocator`)

Registered as `smart`. For each elevator, `CarReplay.arrivals(snapshot, now, extra_call)` replays the car's future with the real elevator rules (stop direction, boarding up to capacity, riders out when the doors finish opening, dwell, close, nearest stop ahead then turn round, and the engine's rule of shortening a trip for a pickup the car can still brake for). It returns the arrival time of every rider, every queued call and the extra call. The cost of giving the car the call is the new passenger's own wait plus, for everyone already on the car, the arrival time with the call minus the arrival time without it. The lowest cost wins; ties go to the lowest id.

To make the replay possible, `ElevatorSnapshot` carries `settle_floor`, `settle_in_ms`, `opening_in_ms`, `trip_from_floor` and `trip_elapsed_ms` (where and when the car next settles, whether its doors are still opening, and how its current trip began). `CarReplay` also reproduces lobby parking: a parking car (`parking` in the snapshot) stops at the pickup floor if it is on the way, otherwise at `MotionModel.first_brakable_stop`, the same rule the engine uses. The replay is tested against the real engine and matches it in single-car scenarios. It does not model another car passing and taking a passenger (a version that did was tried and made results worse; see the README).

With `allocator.reassign` on, the engine calls `Allocator.reassign(snapshots, now)` every 5 s of simulated time and applies the moves with `Building.reassign`, which takes the call back from one car (`Elevator.release`) and gives it to another (`Elevator.adopt`). `MarginalCostAllocator.reassign` reconsiders the 12 longest-waiting calls and moves one when another car saves at least 5 s.

### 3.4 What a further algorithm can use

The snapshot carries each elevator's floor, position, direction, state, riders and waiting queue. A smarter allocator can estimate when each elevator would reach a passenger's floor and give the call to the elevator that costs the least. If it needs more information, the snapshot is extended; the engine does not change.

## 4. Simulation loop

- **Fixed time steps.** The engine advances in steps of a fixed size (default 50 ms of simulated time). This makes results repeatable (NFR-02).
- **Event order.** `Building.update(now)` handles elevator events in time order, the earliest first, lowest elevator id first on ties. One big jump and many small steps give the same result.
- **Real-time pacing (GUI).** The GUI loop advances the engine so that the simulation clock follows the wall clock times the speed setting. If a frame takes long, the engine takes several steps to catch up. Rendering never changes results.
- **Headless.** The runner calls `run_until(duration)` with no waiting, so a run finishes as fast as the machine allows.
- **Call intake.** Each step the engine first brings the elevators up to date (arrivals decide which passenger moves are due), then submits the random calls and the passenger moves that are due, ordered by time, and gives each to the allocator once.
- **End of run.** `drain()` stops the random generator and runs the engine until every elevator is idle and every passenger has finished their schedule, then the output writer writes the CSV. Closing the window, or pressing Escape in a run, does the same; the window then returns to the start screen (closing the window leaves the app). The run also ends by itself at the end of the day.

## 5. GUI

- A vertical building with one row per floor and one column per elevator.
- Elevator rectangles move smoothly between floors, show door state and direction, and show one dot per rider.
- Waiting passengers are small purple dots on their floor, with a label for the destination and assigned elevator. Passengers resting between moves, and finished ones in the lobby, are blue dots. Each floor shows `N here`, the number of passengers on it (waiting plus resting; riders are counted in their cars).
- A side panel shows the simulation clock, speed, passengers finished, calls served, calls pending, and mean and maximum waiting time.
- Space pauses, Up and Down change the speed, Escape cancels the destination menu and then ends the run. On the start screen, Escape quits.
- Clicking a floor opens a small choice: pick a destination floor, or pick "random". This adds one one-off call at the current simulation time.

## 6. Testing strategy

| Level | What is tested | Pass condition |
| --- | --- | --- |
| Unit | Config validation, schedules, population, motion model, round-robin allocator, CSV output, elevator rules | Expected values, including bad input |
| Hand scenarios | One call 0 to 5; two passengers and one elevator | Arrival 17.5 s; the four CSV rows in the SRS |
| Round robin | 5 calls with 4 elevators | Elevators 0, 1, 2, 3, 0 |
| Elevator rules | Capacity, boarding on the way, reversing at a pickup, stale stop, idle elevator | Expected arrival times |
| Invariants | Random scenarios across seeds | Every call served once, every schedule finished in order, never above capacity, elevators stay inside the building |
| Determinism | Same config and seed run twice; one big jump versus small steps | Equal results, byte-identical CSV files |
| Interface | A test allocator defined in the tests | Engine runs it without any engine change |
| Performance | One-hour run and a 500-passenger run, headless | Each under 30 s |
| GUI | Smoke tests, plus the manual checklist in `docs/gui-checklist.md` | All items observed |

Tests run headless and never wait on the wall clock.
