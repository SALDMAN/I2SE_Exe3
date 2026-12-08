# Compare runner and clean-ups: design

Date: 2026-12-08. Project A of four (A compare and clean-ups, B idle-car parking, C rush-hour traffic, D reassignment and awareness of other cars). Builds on the three algorithms (`round_robin`, `smart_eta`, `smart`).

## Intent

Comparing algorithms is manual today. The owner wants one command that runs every algorithm on the same scenarios and prints a table, including the tail of the waiting-time distribution (the average hides passengers who wait very long). This makes every later change measurable.

## Goals

1. `py -m elevator_sim --compare`: runs headless for each algorithm over a grid of seeds, passenger counts and elevator counts, prints one table and optionally writes it as CSV.
2. Per run it reports: average wait per passenger, mean wait per call, 95th percentile of call waits, maximum call wait, passengers finished, and wall time. Per scenario it also reports each smart algorithm's gain over `round_robin` in average wait per passenger. A final row averages the gains.
3. `run_summary()` gains `p95_ms` (nearest-rank 95th percentile of call waiting times, 0 with no calls); the start screen's last-run panel shows it.
4. Clean-ups: the `--algorithm` help text lists all three keys; the `ElevatorSnapshot` comment is accurate while doors are opening; the docs list the new snapshot fields last and as optional; the 500-passenger timing test uses a 60 s limit; a seeded randomized replay-versus-engine fidelity test (50 trials) guards the replay; the GUI shows "Finishing the run..." while it drains.

## Non-goals

- No change to any algorithm or to the engine's behaviour.
- No plotting.

## Options (all optional, with defaults)

`--compare` switches mode (always headless). `--algorithms a,b,c` (default: all available keys), `--seeds 42,7` (default `42,7`), `--passengers-list 50,100,200` (default `50,100,200,300`), `--elevators-list 4` (default: the config's elevator count), `--duration-s` and `--config` as today, `--out FILE.csv` (default: no file). An unknown algorithm or a non-numeric list is an error (exit 2) naming the option.

## Calls made by me

- Percentile is nearest rank: the smallest value with at least 95% of the values at or below it.
- The gain is `(round_robin - algorithm) / round_robin` of the average wait per passenger; `round_robin` is always run as the baseline even if not listed.
- Table rows are one per (passengers, elevators, seed, algorithm) so nothing is averaged away; the gain column is per row against the same scenario's baseline.
