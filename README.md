# Elevator Simulation

Ex3, Introduction to Software Engineering, Ariel University.

A real-time simulation of elevators in a multi-story building, written in Python. Passengers follow daily schedules (move, delay, move, ...) that start and end at floor 0. Each move is a call, assigned to an elevator the moment it is made, and elevators carry up to 5 passengers at a time. The objective is to minimise the passengers' total waiting time: the time from the call until arrival at the destination.

**Status:** phase 1 simulation working (passengers, shared elevators, GUI, headless mode, round-robin allocator). Phase 2 has started: step 1 of the smarter algorithm (`smart`, estimated arrival plus load) is in; step 2 (least added waiting time) is planned.

## Documents

- [Software Requirements Specification](docs/SRS.md)
- [Statement of Work](docs/SOW.md)
- [Software Components](docs/Software_Components.md)
- [Design notes](docs/superpowers/specs/2026-12-06-elevator-simulation-design.md)
- [GUI checklist](docs/gui-checklist.md)

## Phases

1. **Phase 1:** a working simulation with a deliberately simple algorithm. Calls go to the elevators in turn. Elevators carry several passengers and pick up and drop off along their path.
2. **Phase 2:** a smarter algorithm that plugs into the same simulation and lowers waiting time. Step 1 (`smart`) gives each call to the elevator with the lowest estimated arrival time plus a small penalty per passenger already assigned. It beats round robin only slightly (up to about 4% on average wait per passenger at moderate load, about 1.6% averaged over our test runs) and gives no gain, or is slightly worse, when the building is overloaded; step 2 is meant to do better.

## Features

- Building with several elevators, moving with acceleration and door timing
- A start screen to choose the algorithm (stupid = round robin, smart = estimated arrival plus load) and set passengers, tasks per schedule, delay between moves, floors, day length, elevators, passengers per elevator and the seed
- 10 to 500 passengers with seeded random schedules: every schedule has the same number of moves, one base delay between them (each gap varies by up to 5%), and ends at least 5% of the day before the day ends (delays are shortened to fit); plus click-to-add calls in the GUI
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
py -m pytest
```

Run from the repository root. Options: `--algorithm KEY` (`round_robin` or `smart`), `--config PATH` (JSON overriding the defaults in `config/simulation.json`), `--seed N`, `--duration-s N` (the length of the day, 3600 s by default), `--passengers N` (0, or 10 to 500; 50 by default), `--out PATH` (headless default `results.csv`; the GUI writes a new `results_<algorithm>_<time>.csv` per run unless given). Config keys `passengers.moves` and `passengers.delay_s` set the schedule. Passengers who are still part-way through their schedule when the day ends finish it before the run stops.

With the default 4 elevators and 16 floors, a few hundred passengers overload the building and waiting times get very long. That is expected; it is the baseline under stress.

Start screen: pick the algorithm, click a field and type (Tab moves on, Enter starts, Esc quits). If tasks times delay will not fit 95% of the day, the delay is shortened and the screen shows "delay used". In a run: click a floor, then choose a destination or "Random" to add a call. Space pauses, Up and Down change the speed (0.5x to 20x), Escape cancels the menu, then ends the run. A run also ends at the end of the day; the remaining calls are served, the CSV is written and the start screen shows the results. Closing the window does the same and leaves the app.

## Team

| Area | Name |
| --- | --- |
| Simulation engine | _to be filled in_ |
| Allocation algorithms | _to be filled in_ |
| GUI | _to be filled in_ |
| Testing and documentation | _to be filled in_ |
