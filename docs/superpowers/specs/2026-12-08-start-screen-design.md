# Start screen, algorithm choice and schedule parameters: design

Date: 2026-12-08. Builds on the phase 1 simulation (see `2026-12-06-elevator-simulation-design.md` and `2026-12-07-passengers-design.md`).

## Intent

Before phase 2 (the smart algorithm), the simulation needs to be usable for experiments. The owner wants to run the simulation with one algorithm, with chosen parameters, and compare algorithms by running twice and reading the numbers. The question being answered each time is "which algorithm handles traffic better", which means lower passenger waiting times, especially when the building is busy.

## Goals

1. A start screen in the pygame window where the user picks the algorithm and sets the simulation parameters, then starts a run.
2. Two algorithm choices: "stupid" (the existing round-robin) and "smart". Smart does not exist yet; it is shown but cannot be started until phase 2 registers it.
3. Editable parameters: total passengers, tasks (moves) per schedule, delay between moves, number of floors, length of the day, number of elevators, passengers per elevator (capacity), and the seed.
4. Schedules that always fit the day: every schedule is planned to end at least 5% of the day before the day ends. If the chosen tasks and delay are too long to fit, the delays are shrunk to fit.
5. When a run ends, return to the start screen and show the results of that run, including the average waiting time per passenger.
6. Runs are repeatable: the same seed and parameters give the same passengers, so the owner can run each algorithm on identical input by entering the same values.

## Non-goals

- No "run both and compare" button. The owner chose to pick one algorithm, run it, and compare the saved results by hand.
- No new allocation algorithm. Phase 2 does that.
- No change to how elevators move, how doors work, or how calls are served.
- No new command line options (headless keeps its present flags). It must keep working with the new schedule settings.

## Anti-goals

- A run that silently differs from what the user asked for. The screen must show the delay actually used when it was shrunk.
- Two algorithms facing different passengers because of settings handling. Passenger generation must depend only on seed and parameters, never on the chosen algorithm.

## Decisions made with the owner

- Parameters are chosen in the pygame start screen, before the run.
- "Length of schedule" means the delay between a passenger's consecutive moves, set as one value. Each gap varies randomly by up to 5% either side of that value, per passenger and per gap.
- All schedules end at least 5% of the day before the end of the day. For a 60 minute day, the last planned call is no later than minute 57.
- If the settings do not fit that rule, the delays are shrunk without refusing the settings.
- After a run, the window returns to the start screen and shows the average waiting time per passenger.

## Behaviour

### Schedule model

Today each passenger gets a random number of moves (2 to 6) and random delays (1 to 10 minutes). This is replaced by:

- `moves`: the number of moves in every schedule (one value for the whole population). A schedule starts at floor 0, visits `moves - 1` random other floors and returns to floor 0, so a schedule with `moves` moves has `moves - 1` gaps after the first call. Minimum 2.
- `delay`: the base delay between moves. Each gap is the base delay times a random factor between 0.95 and 1.05.
- The first move still starts after a random start offset between 0 and the existing maximum start delay (10 s). That value stays as is.

### The 5% rule and shrinking

The latest planned call time of any schedule must not exceed 95% of the day length. Planned means the sum of the start offset and the gaps, ignoring ride times; a passenger's real calls come later by however long their rides take, so the rule bounds the plan, not the actual arrival times. Passengers may still be travelling after the cutoff, or after the day ends, as is the case today.

To guarantee the rule for every passenger, size against the worst case: the maximum start offset plus `moves - 1` gaps at 1.05 times the delay. If that exceeds 95% of the day, the delay is reduced to the largest value that fits, and that reduced value is used as the base delay for the whole run. The start screen shows the delay actually used whenever it differs from the entered one (a visible note, not an error). If even a delay of zero cannot fit (the day is shorter than the start offset allows), the settings are rejected with a clear message on the screen.

### Parameters and limits

| Parameter | Replaces / extends | Limits |
| --- | --- | --- |
| Algorithm | `allocator.method` | stupid (round robin), smart (disabled until it exists) |
| Total passengers | `passengers.count` | 0, or 10 to 500 (existing rule) |
| Tasks per schedule | replaces `min_moves` / `max_moves` | integer, at least 2 |
| Delay between moves | replaces `min_delay_s` / `max_delay_s` | seconds, at least 0 |
| Floors | `building.floors` | integer, at least 2 |
| Day length | `run.duration_s` | seconds, positive |
| Elevators | `elevators.count` | integer, at least 1 |
| Passengers per elevator | `elevators.capacity` | integer, at least 1 |
| Seed | `seed` | integer |

Invalid entries are refused on the screen, with a message naming the field, and the Start button does nothing until they are fixed. Starting values come from `config/simulation.json` or the command line options, as now. The existing config validation stays the source of truth for the limits.

### Screens and flow

1. Start screen: the list of parameters with current values, the algorithm choice, a Start button, and a results panel when a previous run exists. Escape or closing the window quits.
2. Run: the existing live view, unchanged, using the chosen settings. The existing click-to-add calls, pause and speed controls stay.
3. End of run: the remaining calls are served and the result CSV is written, as today. The window then returns to the start screen showing the results of that run: the average waiting time per passenger (defined below), plus the existing mean and max waiting time per call, calls served, and passengers finished out of the total. The settings stay filled in so the next run is a small change.

Average waiting time per passenger: for each passenger, add up the waiting times of all their moves; the figure is the mean of those sums across passengers. This is a different number from the existing mean waiting time per call, and both are shown, labelled.

### Algorithm choice

The existing allocator factory is the single place algorithms are registered. The start screen lists "stupid" for round robin and "smart" as a second entry that appears disabled while no smart allocator is registered. Phase 2 enables it by registering it, without changing the screen.

### Headless and config file

The headless command line keeps its options. It uses the new schedule model (moves and delay, with the shrink rule). The JSON config keys `passengers.min_moves`, `max_moves`, `min_delay_s` and `max_delay_s` are replaced by `passengers.moves` and `passengers.delay_s`; `config/simulation.json`, the README and the docs are updated to match. Old keys are rejected as unknown, by the existing check.

## Constraints

- Python 3.11 or later, pygame-ce, pytest, as now. No new dependencies.
- The start screen must be usable at the window size the GUI already uses.
- Existing behaviour tests keep passing, except tests that depend on the removed random delay range, which are rewritten for the new model.

## Left to the builder

- Layout and look of the start screen, and how text fields are edited (typing, steppers, or both).
- Names of the new config fields and internal structure, as long as the JSON keys above are used.
- How the shrink calculation and the 5% bound are tested.

## Calls made by me (not decided with the owner)

- "Tasks" means moves, and it is one fixed value for everyone rather than a random range.
- The 5% bound applies to planned call times, not to actual arrival times.
- The shrink sizes against the worst case (start offset maximum and gaps at 1.05 times the delay), so no passenger can pass the cutoff.
- The results panel shows both the per-passenger average and the per-call mean.
- The seed is an editable field.
- Settings stay filled in when the window returns to the start screen.
- Two floors allow only 2 tasks per schedule (the existing rule that consecutive floors differ). The screen refuses 2 floors with more than 2 tasks and names the fields.
- Average waiting time per passenger covers the scheduled passengers only (not clicked or random one-off calls), taken from the fully drained result, so every passenger has finished. With 0 passengers it shows "n/a". The per-call mean and max still include every call.
- The run ends by itself at the end of the day: remaining calls are served, the CSV is written, and the window returns to the start screen. In a run, Escape ends the run early in the same way (it no longer quits the app); Escape on the start screen, or closing the window, quits.
- The screen adds upper limits so the live view stays readable: floors 2 to 64 (the GUI menu already fits 64), elevators 1 to 10, passengers per elevator 1 to 20. Only the parameters in the table are editable; all other settings (door timings, speeds, start offset) come from the config file.
- Each GUI run writes its CSV to a new file named from the algorithm and the time (for example `results_stupid_20261208-1430.csv`), so a later run never overwrites an earlier one. The headless `--out` behaviour is unchanged.
- Delays are shrunk to whole milliseconds, rounded down. The headless run prints a one-line note when the delay was shrunk. A day too short to fit even the start offset inside 95% (under about 10.6 s with the default offset) is rejected.
