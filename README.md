# Smart Elevator Allocation System

Ex3, Introduction to Software Engineering, Ariel University.

An end-to-end design for allocating elevators in real time in a multi-story building. Passengers choose their destination when they call, and the system picks the car, aiming to minimise the total time from call to arrival.

**Status:** design stage. The structure and behaviour below are planned; the code is not written yet.

## Documents

- [Software Requirements Specification](https://claude.ai/artifact/QeheMnLGVkEhskWVXAYDzt)
- [Statement of Work](https://claude.ai/artifact/81nJm7NDNKsx7FLWTcyxH3)
- [Software Components](https://claude.ai/artifact/DvmoHFzo9pt9Eho6CGZwrE)

## Planned features

- Building simulator with several elevators, capacity limits and door timing
- Seeded generator of time-based requests, driven by a JSON file
- Three allocation methods: FCFS, nearest car and destination-dispatch insertion
- GUI showing cars, queues, assignments and metrics
- Allocation on an ESP32 over WiFi, with fallback to the PC

## Planned technology

| Part | Technology |
| --- | --- |
| Simulator | Python 3.11 or later |
| GUI | pygame |
| Tests | pytest |
| Firmware | C++, PlatformIO, Arduino framework, ArduinoJson |

## Planned repository layout

```
smart-elevator/
  config/simulation.json
  data/                  request and result CSV files
  src/elevator_sim/      simulator, allocation methods, ESP32 link, GUI
  firmware/esp32/        ESP32 firmware
  tests/                 unit, scenario, parity and hardware tests
  docs/
  README.md
```

## Data formats

Floors are numbered from 0 (lobby). Times are in seconds.

Request list (input):

```csv
time,src,target
0.0,0,5
```

Result list (output):

```csv
time,src,target,elevator_id,event
0.0,0,5,0,ALLOC
2.0,0,0,0,STOP
17.5,0,5,0,STOP
```

- `ALLOC`: the request and the elevator assigned to it.
- `STOP`: `time` is when the doors finish opening, `src` is the previous stop and `target` is the floor reached.

The full parameter file is in section 4.1 of the SRS.

## Stages

1. Setup and definition
2. Design
3. Core simulator
4. Method, GUI and output
5. ESP32 and testing
6. Results and submission

## Setup and run

Instructions will be added with the first working version of the simulator (stage 3).

## Team

| Role | Name |
| --- | --- |
| Simulation lead | _to be filled in_ |
| Algorithm lead | _to be filled in_ |
| Embedded lead | _to be filled in_ |
| GUI and quality lead | _to be filled in_ |
