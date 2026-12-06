# Elevator Simulation

Ex3, Introduction to Software Engineering, Ariel University.

A real-time simulation of elevators in a multi-story building, written in Python. Calls arrive over time and each one is assigned to an elevator the moment it arrives. The objective is to minimise the passengers' total waiting time: the time from the call until arrival at the destination.

**Status:** phase 1 simulation working (GUI, headless mode, round-robin allocator). Phase 2, the smarter algorithm, has not started.

## Documents

- [Software Requirements Specification](docs/SRS.md)
- [Statement of Work](docs/SOW.md)
- [Software Components](docs/Software_Components.md)
- [Design notes](docs/superpowers/specs/2026-12-06-elevator-simulation-design.md)
- [GUI checklist](docs/gui-checklist.md)

## Phases

1. **Phase 1:** a working simulation with a deliberately simple algorithm. Calls go to the elevators in turn, and each elevator serves its queue in arrival order, one passenger at a time.
2. **Phase 2 (later):** a smarter algorithm that plugs into the same simulation and lowers waiting time.

## Features

- Building with several elevators, moving with acceleration and door timing
- Random calls generated automatically (seeded), plus click-to-add calls in the GUI
- Pluggable allocation algorithm behind one interface
- pygame GUI with live waiting-time numbers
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

One CSV row per served call. Floors start at 0 (lobby), times are in seconds.

```csv
id,call_time,src,dst,elevator_id,arrival_time,waiting_time
0,0.0,0,5,0,17.5,17.5
```

## Setup and run

Needs Python 3.11 or later. On Windows use the `py` launcher.

```
py -m pip install -r requirements.txt
py -m elevator_sim                                   # GUI
py -m elevator_sim --headless --duration-s 600 --out results.csv
py -m pytest
```

Run from the repository root. Options: `--config PATH` (JSON overriding the defaults in `config/simulation.json`), `--seed N`, `--duration-s N`, `--out PATH`.

GUI controls: click a floor, then choose a destination or "Random" to add a call. Space pauses, Up and Down change the speed (0.5x to 20x), Escape cancels the menu or quits. On exit the remaining calls are served and the result CSV is written.

## Team

| Area | Name |
| --- | --- |
| Simulation engine | _to be filled in_ |
| Allocation algorithms | _to be filled in_ |
| GUI | _to be filled in_ |
| Testing and documentation | _to be filled in_ |
