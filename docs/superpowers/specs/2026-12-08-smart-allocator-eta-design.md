# Smart allocator, step 1: estimated arrival with a load penalty

Date: 2026-12-08. Phase 2 of the elevator simulation. Builds on `2026-12-08-start-screen-design.md` (the start screen already lists "Smart", disabled until registered). This is step 1 of two: a cheap estimate now, upgraded later to "least added waiting time" (a separate design).

## Intent

Beat the round-robin baseline on average waiting time per passenger, especially at medium and high load, with an algorithm cheap enough to build and understand first. The owner compares algorithms by running the start screen (or headless) twice with the same seed and settings.

## Goals

1. A new allocator registered under the key `smart`, which turns the start screen's Smart option on.
2. For each new call, give it to the elevator with the lowest estimated cost (below). Ties go to the lowest elevator id.
3. A headless `--algorithm KEY` option so a comparison does not need a config file.
4. On the seeded default scenario, smart's average wait per passenger is lower than round robin's.

## Non-goals

- No replay of the full future of each car and no cost to passengers already assigned (that is step 2).
- No engine change, no moving idle cars, no use of future calls.
- No tuning beyond one load-penalty constant.

## Constraints

- The allocator sees only the call, the elevator snapshots and the time. It needs the config (motion and door timings), so `create_allocator` gains an optional config argument; `smart` requires it.
- Deterministic: same inputs, same choice.
- The elevator's own rules stay as they are. A car serves the nearest stop ahead in its direction, then turns; it boards only passengers going in its current direction; it will not board when full.

## The estimate

For elevator `e` and call `c` (source `s`, destination `t`), with the car at fractional position `p`, direction `d` (+1, -1 or 0), riders, and queue of assigned calls:

- Stops of the car: rider destinations and the sources of queued calls (floors where it will open its doors).
- The car can pick up `c` on its way if: it has no riders and no queue; or `d` is 0; or `s` is ahead or at the car's position (`(s - p) * d >= 0`, with `p` the fractional position), the passenger's direction equals `d`, and the car has a free place.
- On the way: distance is `|p - s|` and the stops passed are the stop floors strictly between `p` and `s`.
- Otherwise the car must first finish its sweep: it goes to the farthest stop ahead of it in direction `d` , then returns to `s` (here `d` is never 0). Distance is `|p - far| + |far - s|` and the stops passed are every stop ahead plus every stop strictly between `far` and `s`.
- Estimated arrival (ms) = `travel_ms(round(distance))` + `stops_passed * (open_ms + min_dwell_ms + close_ms)`.
- Cost = estimated arrival + `LOAD_PENALTY_MS * (len(riders) + len(queue))`, with `LOAD_PENALTY_MS = 2000`.

The lowest cost wins. Positions stay fractional in every comparison; only the distance is rounded, to the nearest whole floor, before `travel_ms`.

## Decisions made with the owner

- Start with the cheap version (estimated arrival plus load) and upgrade it to least added waiting time later.
- The owner compares algorithms by running each on the same seed.

## Left to the builder

- Internal structure, helper names and where the estimate lives, as long as the allocator class is `EtaAllocator` in `allocation/eta.py`.
- Tuning `LOAD_PENALTY_MS` if the acceptance test needs it (nothing else may be tuned).

## Calls made by me

- The key is `smart` and the label stays "Smart".
- Ignoring the passenger's own ride time: every elevator would carry them the same way, so it does not change the choice.
- A full car is treated like one that cannot pick up on its way (it must finish its sweep first).
