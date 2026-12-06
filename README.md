# Elevator Simulation

Ex3, Introduction to Software Engineering, Ariel University.

A real-time simulation of elevators in a multi-story building, written in Python. Calls arrive over time and each one is assigned to an elevator the moment it arrives. The objective is to minimise the passengers' total waiting time: the time from the call until arrival at the destination.

**Status:** design stage. The documents are written; the code is not.

## Documents

- [Software Requirements Specification](docs/SRS.md)
- [Statement of Work](docs/SOW.md)
- [Software Components](docs/Software_Components.md)
- [Design notes](docs/superpowers/specs/2026-12-06-elevator-simulation-design.md)
- [GUI checklist](docs/gui-checklist.md)

## Phases

1. **Phase 1:** a working simulation with a deliberately simple algorithm. Calls go to the elevators in turn, and each elevator serves its queue in arrival order, one passenger at a time.
2. **Phase 2 (later):** a smarter algorithm that plugs into the same simulation and lowers waiting time.

## Planned features

- Building with several elevators, moving with acceleration and door timing
- Random calls generated automatically (seeded), plus click-to-add calls in the GUI
- Pluggable allocation algorithm behind one interface
- pygame GUI with live waiting-time numbers
- Headless mode and a CSV log of every served call

No hardware is involved. There is no ESP32 part.

## Planned technology

| Part | Technology |
| --- | --- |
| Simulation | Python 3.11 or later |
| GUI | pygame |
| Tests | pytest |

## Planned repository layout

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

Instructions will be added with the first working version of the simulator.

To run the tests: `py -m pytest`. Most are skipped until the code exists.

## Team

| Area | Name |
| --- | --- |
| Simulation engine | _to be filled in_ |
| Allocation algorithms | _to be filled in_ |
| GUI | _to be filled in_ |
| Testing and documentation | _to be filled in_ |
