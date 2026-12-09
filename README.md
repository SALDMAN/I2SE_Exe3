# Elevator Simulation

Ex3, Introduction to Software Engineering, Ariel University.

A real-time simulation of elevators in a multi-story building, written in Python. Passengers follow daily schedules (move, delay, move, ...) that start and end at floor 0. Each move is a call, assigned to an elevator the moment it is made, and elevators carry up to 5 passengers at a time. The objective is to minimise the passengers' total waiting time: the time from the call until arrival at the destination.

**Status:** phase 1 simulation working (passengers, shared elevators, GUI, headless mode, round-robin allocator). Phase 2 is in: two smart algorithms (`smart_eta` and `smart`) are available next to the round-robin baseline.

## Documents

- [Software Requirements Specification](docs/SRS.md)
- [Statement of Work](docs/SOW.md)
- [Software Components](docs/Software_Components.md)
- [Design notes](docs/superpowers/specs/2026-12-06-elevator-simulation-design.md)
- [GUI checklist](docs/gui-checklist.md)

## Phases

1. **Phase 1:** a working simulation with a deliberately simple algorithm. Calls go to the elevators in turn. Elevators carry several passengers and pick up and drop off along their path.
2. **Phase 2:** smarter algorithms that plug into the same simulation and lower waiting time:
   - **Smart v1** (`smart_eta`): gives each call to the elevator with the lowest estimated arrival time plus a small penalty per passenger already assigned to it.
   - **Smart v2** (`smart`): replays each elevator's future with the real elevator rules, with and without the new call, and gives the call to the elevator where the total waiting time of everyone on it grows least. This counts the delay the call causes to passengers already assigned.

   Average wait per passenger in seconds, default settings (1 hour, 4 elevators unless noted):

   | Scenario (passengers, elevators, seed) | Stupid | Smart v1 | Smart v2 |
   | --- | --- | --- | --- |
   | 50, 4, 42 | 258 | 250 | 248 |
   | 100, 4, 42 | 438 | 423 | 414 |
   | 100, 4, 7 | 445 | 424 | 421 |
   | 200, 4, 42 | 1030 | 1029 | 954 |
   | 200, 4, 7 | 1048 | 1044 | 992 |
   | 300, 4, 42 | 1526 | 1548 | 1457 |
   | 100, 2, 42 | 1121 | 1121 | 1062 |
   | 200, 8, 42 | 380 | 370 | 360 |
   | **Average gain over Stupid** | | **1.6%** | **5.3%** |

   Parking idle cars at the lobby (`--parking lobby`, or the start screen toggle) is optional and off by default. Measured over the 8 scenarios of passengers 50, 100, 200, 300 with seeds 42 and 7 (4 elevators), average wait per passenger in seconds:

   | | Stupid | Smart v1 | Smart v2 |
   | --- | --- | --- | --- |
   | parking off (default) | 819 | 813 | 772 |
   | parking at the lobby | 823 | 814 | 770 |

   It helps Smart v2 a little at low load and does nothing at high load, where cars are never idle; it slightly hurts the other two, so it stays off by default.

   **Rush-hour traffic** (`--pattern rush`, or the start-screen toggle) schedules each passenger's first call in a morning window (0 to 20% of the day), the last in an evening window (78 to 95%) and any calls in between in a lunch window (40 to 55%), each with a peak in the middle. Same 8 scenarios, average wait per passenger in seconds:

   | | Stupid | Smart v1 | Smart v2 |
   | --- | --- | --- | --- |
   | rush, parking off | 638 | 657 | 607 |
   | rush, parking at the lobby | 642 | 633 | 612 |

   Under rush traffic Smart v2 is again the best (about 5% better than Stupid with parking off). Smart v1 is slightly worse than Stupid there. Parking helps Smart v1 and the low-load cases (quiet stretches between the peaks) and is about neutral for the others. The default is still the burst pattern with parking off.

   **Re-assigning waiting calls** (`--reassign`, or the start-screen toggle; off by default; only Smart v2 uses it, the toggle does nothing for the other two) lets the algorithm hand a call that has not been picked up yet to a clearly better car (it must save at least 5 s; the 12 longest-waiting calls are reconsidered every 5 s). Smart v2, 8 scenarios, average wait per passenger in seconds:

   | | no re-assign | re-assign |
   | --- | --- | --- |
   | burst | 738 | 729 |
   | rush | 554 | 546 |

   It helps at low and moderate load (for example 100 passengers, 4 elevators, seed 42: 414 to 390) and does nothing when the building is overloaded, because cars are then almost never idle while calls wait. It is slow: a 500-passenger run takes about 2 minutes instead of 17 seconds.

   **Tried and dropped:** making Smart v2 aware of passengers that other cars have been given (a car boards anyone waiting at a floor where it stops). The mean wait on burst traffic got worse (738 to 862, against 781 for Stupid) and runs were up to 4 times slower, so it was not kept. The likely reason is that the cost counted the extra door time but not the benefit to the passenger who boarded earlier.

   **Also tried, no gain (Smart v2, same 8 scenarios):** (1) a penalty for every new stop a call adds to a car, to group passengers by destination (0, 3, 8, 20 s: burst 738, 746, 743, 743; rush 554, 551, 562, 564); (2) weighting the new passenger's own journey against the delay to others (0.5, 1, 2, 4 times: burst 747, 738, 739, 748; rush 561, 554, 565, 562). The cost Smart v2 uses (weight 1, no stop penalty) was the best of these.

   Smart v2 is better in every scenario above, most at high load; v1 gains little and is slightly worse than Stupid when the building is overloaded. A 500-passenger smart v2 run takes about 17 s headless.

## Features

- Building with several elevators, moving with acceleration and door timing
- A start screen to choose the algorithm (Stupid = round robin, Smart v1, Smart v2) and set passengers, tasks per schedule, delay between moves, floors, day length, elevators, passengers per elevator and the seed
- 10 to 20000 passengers with seeded random schedules: every schedule has the same number of moves, one base delay between them (each gap varies by up to 5%), and ends at least 5% of the day before the day ends (delays are shortened to fit); plus click-to-add calls in the GUI
- After each run the window returns to the start screen with the average waiting time per passenger
- Elevators carry up to 5 riders and pick up and drop off along their path; an idle elevator stays where it is
- Pluggable allocation algorithm behind one interface
- pygame GUI showing waiting passengers (purple), resting passengers (blue), a passenger total per floor, riders and live waiting-time numbers
- Headless mode and a CSV log of every served call

No hardware is involved. There is no ESP32 part.

## Technology

| Part | Technology |
| --- | --- |
| Simulation | Python 3.11 or later |
| GUI | pygame-ce (the `pygame` package does not install on Python 3.14) |
| Tests | pytest |

## Repository layout

```
config/simulation.json
src/elevator_sim/      engine, elevators, allocation, GUI, command line
tests/                 unit and scenario tests
docs/
README.md
```

## Result log

One CSV row per served call (one move of a passenger). Floors start at 0 (lobby), times are in seconds. `elevator_id` is the elevator that delivered the passenger, and `leg` counts the passenger's moves from 0.

```csv
id,call_time,src,dst,elevator_id,arrival_time,waiting_time,passenger_id,leg
0,0.0,0,5,0,17.5,17.5,0,0
```

## Setup and run

Needs Python 3.11 or later. On Windows use the `py` launcher.

```
py -m pip install -r requirements.txt
py -m elevator_sim                                   # GUI (start screen first)
py -m elevator_sim --headless --duration-s 600 --out results.csv
py -m elevator_sim --headless --algorithm smart --out smart.csv   # same seed, other algorithm
py -m elevator_sim --compare --passengers-list 100,200 --seeds 42   # all algorithms in one table
py -m pytest
```

Run from the repository root. Compare mode (`--compare`, headless) runs every algorithm over seeds (`--seeds`), passenger counts (`--passengers-list`) and elevator counts (`--elevators-list`), prints one table with average wait per passenger, mean per call, 95th percentile, maximum, wall time and the gain over round robin, and writes it with `--out FILE.csv`; `--algorithms a,b` limits the algorithms. Options: `--max-speed M_PER_S`, `--acceleration M_PER_S2`, `--reassign`, `--pattern burst|rush`, `--parking none|lobby`, `--algorithm KEY` (`round_robin`, `smart_eta` or `smart`), `--config PATH` (JSON overriding the defaults in `config/simulation.json`), `--seed N`, `--duration-s N` (the length of the day, 3600 s by default), `--passengers N` (0, or 10 to 500; 50 by default), `--out PATH` (headless default `results.csv`; the GUI writes a new `results_<algorithm>_<time>.csv` per run unless given). Config keys `passengers.moves` and `passengers.delay_s` set the schedule. Passengers who are still part-way through their schedule when the day ends finish it before the run stops.

With the default 4 elevators and 16 floors, a few hundred passengers overload the building and waiting times get very long. That is expected; it is the baseline under stress.

Start screen: pick the algorithm, click a field and type (Tab moves on, Enter starts, Esc quits). If tasks times delay will not fit 95% of the day, the delay is shortened and the screen shows "delay used". In a run: click a floor, then choose a destination or "Random" to add a call. Space pauses, Up and Down change the speed (0.5x to 20x), Escape cancels the menu, then ends the run. A run also ends at the end of the day; the remaining calls are served, the CSV is written and the start screen shows the results. Closing the window does the same and leaves the app.

## Team

| Area | Name |
| --- | --- |
| Simulation engine | _to be filled in_ |
| Allocation algorithms | _to be filled in_ |
| GUI | _to be filled in_ |
| Testing and documentation | _to be filled in_ |

**Elevator speed and acceleration** are settings (`elevators.max_speed_mps`, default 2, and `elevators.acceleration_mps2`, default 1, in the config file), editable on the start screen as "Top speed" and "Acceleration" (above 0, at most 10) and with `--max-speed` and `--acceleration`. The motion model, Smart v1's estimate and Smart v2's replay all read them, so every algorithm sees the same elevator.

**Limits:** up to 20000 passengers and 30 elevators. Run time grows faster than linearly with the passenger count (4 elevators, 500 passengers: Stupid 2 s, Smart v2 16 s; 10 elevators, 2000 passengers: Stupid 15 s, Smart v2 about 400 s), so the largest runs are slow, especially with Smart v1 or v2. With many elevators the live view draws plain coloured bars without labels.
