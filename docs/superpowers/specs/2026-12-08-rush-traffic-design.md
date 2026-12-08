# Rush-hour traffic: design

Date: 2026-12-08. Project C of four. Builds on the passenger schedules (`schedule.py`).

## Intent

Today every passenger leaves the lobby in the first 10 seconds and then calls an elevator every `delay` seconds, so everybody calls at about the same moments: the whole load arrives in synchronized waves. Real buildings have a morning arrival peak, a lunch peak and an evening departure peak, with quiet periods between. A traffic pattern like that is a fairer test of the algorithms, and quiet periods are where idle-car behaviour matters.

## Goals

1. A setting `passengers.pattern`: `"burst"` (today's behaviour, default) or `"rush"`.
2. In `rush`, each passenger's calls are scheduled at times of day: the first call (arriving from the lobby) in the morning window, the last call (leaving to the lobby) in the evening window, and any calls between them (lunch trips and others) in the lunch window. Windows as fractions of the day: morning 0 to 20%, lunch 40% to 55%, evening 78% to 95%. Times are drawn from a triangular distribution inside each window (peak in the middle), so each window has a peak.
3. Calls are at fixed times of day, but a passenger cannot call before arriving from the previous trip: the call happens at the later of the scheduled time and the arrival time.
4. The last scheduled call of every passenger is at most 95% of the day (the existing rule holds by construction); `delay` is not used in `rush`.
5. Same seed and settings give the same passengers.
6. The start screen has a toggle "Traffic: burst / rush hours"; the CLI has `--pattern burst|rush` (also with `--compare`); config key `passengers.pattern`.
7. The README reports measured results for the three algorithms, with and without parking, under `rush`.

## Non-goals

- No configurable windows (fixed constants, documented).
- No change to the default (`burst`), so all existing numbers stay valid.

## Design notes

- `Passenger` gains `at_ms: tuple[int, ...] | None = None` (scheduled call time per move; `None` keeps the relative-delay behaviour). In `rush`, `delays_ms` is still filled with the differences of the scheduled times so existing consumers keep working.
- `Population`: the first call is due at `at_ms[0]`; after an arrival the next call is due at `max(arrival_ms, at_ms[leg + 1])`.
- Calls between the first and the last are sorted so a passenger's calls stay in order. With `moves = 2` there is one morning and one evening call.

## Calls made by me

- Windows and the triangular peak are my choice (the owner asked only for "rush-hour patterns").
- Floors are still random, as in `burst`.
