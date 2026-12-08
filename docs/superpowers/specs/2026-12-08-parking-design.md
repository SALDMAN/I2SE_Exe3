# Parking idle elevators at the lobby: design

Date: 2026-12-08. Project B of four. Engine change that applies to every algorithm.

## Intent

Every passenger schedule starts and ends at floor 0, but an idle car stays where it delivered its last passenger. Sending idle cars to the lobby should cut the wait for the many calls that start there. The owner wanted this as an improvement of the simulation itself.

## Goals

1. A setting `elevators.parking`: `"none"` (today's behaviour: an idle car stays put) or `"lobby"` (an idle car drives to floor 0 and waits there).
2. With `lobby`, a car that has nothing to do starts a parking trip to floor 0. A call assigned while the car is parking is not delayed more than physics requires: if the pickup floor lies on the way, the car stops there; otherwise the car stops at the first floor it can still brake for, then goes to the call.
3. The smart algorithms stay accurate: the snapshot says when a car is parking, and `CarReplay` reproduces the redirect, so the replay still equals the engine (randomized fidelity test with parking on).
4. The start screen has a toggle "Park idle cars at lobby"; the CLI has `--parking none|lobby` (also for `--compare`); the config file key is `elevators.parking`.
5. The default is chosen by measurement: `lobby` if it lowers the average wait per passenger for all three algorithms over the compare grid (passengers 50 to 300, seeds 42 and 7, 4 elevators), else `none`. The result table goes in the README either way.

## Non-goals

- No smarter parking (spreading cars over floors, predicting demand).
- No change to which car serves which call (that is the allocator's job).

## Constraints

- With `parking = "none"` every existing behaviour and number is unchanged.
- A parking trip uses the same motion model, and braking rule as other trips: a trip can be shortened to a floor only before the point where braking for it would begin (`MotionModel.brake_onset_ms`).
- A parking car is never "idle": `drain()` waits until cars have parked.

## Design notes

- `MotionModel.first_brakable_stop(start, target, elapsed_ms) -> int | None`: the first floor after `start` toward `target` (not beyond it) for which `elapsed_ms <= brake_onset_ms(distance)`; `None` if the car must continue to its target. Used by both the engine and the replay so they cannot drift apart.
- `Elevator`: `_parking` flag set on a parking trip and cleared when the trip ends or is redirected. On `assign` during a parking trip: first the existing mid-trip stop rule (pickup on the way); if the trip is unchanged, retarget to `first_brakable_stop`.
- `ElevatorSnapshot.parking: bool = False`.
- `CarReplay`: for a parking car and an extra call, apply the pickup-on-the-way rule, else the retarget rule, exactly as the engine does.

## Calls made by me

- Parking floor is 0 (the lobby), not the configured start floor.
- A car already at floor 0 does not move.
- Default decided by measurement (see Goals).
