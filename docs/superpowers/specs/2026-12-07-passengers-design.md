# Elevator Simulation: Passengers and Shared Elevators (Phase 1.5)

Date: 2026-12-07. Course: Introduction to Software Engineering, Ariel University (Ex3).

This document extends `2026-12-06-elevator-simulation-design.md`. Where the two disagree, this one wins. It changes the phase 1 simulation so that it models people, not only calls.

## 1. Intent

Today the simulation only generates calls: a call appears, one elevator serves it alone, and nobody exists before or after. The user wants the simulation to model **passengers**: people who follow a daily schedule through the building, and elevators that carry several of them at once. The reason is realism and a better baseline: phase 2 needs traffic that looks like a building, and an elevator that picks people up along its way.

The allocation algorithm stays deliberately simple (round robin). This work changes who creates calls and how an elevator moves, not how smart the allocation is.

## 2. Goals

- A passenger has a schedule: an ordered list of floors to visit, starting and ending at floor 0.
- Each move in a schedule is one call. The waiting time of a call is measured as before: call time to arrival at the destination (doors finished opening).
- Elevators carry up to 5 passengers and serve them along a path, picking up and dropping off on the way.
- The GUI shows individual passengers waiting on floors and riding in elevators.
- Idle elevators stay where they are.

## 3. Non-goals

- No smart allocation. Round robin remains the phase 1 allocator.
- No hardware, web version, emergencies or failures (as before).
- No rush-hour or other traffic models beyond random schedules.
- Passengers do not interact with each other, and have no preferences.

## 4. Anti-goals

- A passenger gets lost, duplicated, carried in the wrong direction after boarding, or never delivered.
- An elevator ever carries more than 5 passengers.
- Results change between runs with the same seed and config.
- The engine imports a concrete allocator (unchanged rule).

## 5. Behaviour

### 5.1 Day and schedule (decided by the user)

- A day is a fixed length of simulated time, **5 minutes**. Every schedule starts at the start of the day, with a first-move delay of 0 to 10 seconds.
- A schedule is `move, delay, move, delay, ..., move`. It starts and ends at floor 0.
- A delay starts only when the previous move has finished, meaning the passenger arrived and the doors finished opening. A move starts only when the previous delay has finished. A move starting means the passenger makes a call at that moment.
- (Decided by the user) Each passenger's first move starts after a random initial delay of 0 to 10 seconds, so the day does not begin with every passenger calling at once. The delay is drawn from the seed.
- During a delay the passenger stays on that floor.
- The number of passengers is configurable, from 10 to 500.

### 5.2 Elevator behaviour (decided by the user)

- An elevator carries at most **5** passengers.
- It has a direction of travel. It stops at floors where one of its stops is: a rider's destination, or the floor of a waiting passenger it was assigned.
- At a stop it lets riders out, then boards waiting passengers on that floor who want to go in its direction, up to the capacity. This includes passengers assigned to other elevators, because the elevator is already stopping there. Passengers who do not fit keep waiting.
- An elevator never stops at a floor only because someone is waiting there; it stops only where its own stops say so.
- When it has nothing left to do in its direction, it reverses if it has stops behind it. With no stops at all it stays on its current floor with the doors closed. It never returns to floor 0 on its own.
- Round robin still decides which elevator receives each new call.
- A passenger picked up by another elevator is delivered by that one. The original elevator's stops that were only for that passenger are removed.

### 5.3 Assignment rule change

The old rule "once an elevator is chosen it never changes" is replaced by: the allocator chooses an elevator when the call arrives, and the passenger is then served by whichever elevator with a stop at their floor picks them up first. The allocator still sees only the call, the elevator snapshots and the time.

### 5.4 Run end

- (Author's call) A run covers one day. When the day ends and every schedule has finished, the run is over. If schedules are still unfinished at the end of the day, the run continues until every passenger has finished (no new schedule starts), so every call is served.
- (Author's call) Click-to-add calls remain as a manual extra. A clicked call is a one-off passenger with a single move, who disappears after arrival.

## 6. Author's calls (the user can override)

- Schedule generation: seeded random. Number of moves per schedule: 2 to 6 (so a passenger visits 1 to 5 floors between the two floor 0 ends). Destination floors are uniform random and never equal to the current floor. Delays are uniform random between 5 and 60 seconds.
- Default passenger count: 50.
- The call rate setting (`calls_per_minute`) is replaced by the passenger count. The random call generator is removed from the default flow.
- The CSV log gains a passenger id column and the leg number (`passenger_id`, `leg`). Waiting time and all other columns stay.
- Several passengers can leave the same floor at the same time. Their calls are separate and are assigned one after another in a fixed order (by passenger id).
- Capacity applies to riders only; the number of passengers waiting on a floor is unlimited.
- GUI: draw waiting passengers as small figures on their floor, the riders of each elevator as a count or dots inside the car (up to 5), and keep the existing metrics panel.
- Load warning: with the defaults (4 elevators, 16 floors), a 5-minute day with hundreds of passengers overloads the building. Queues grow and waiting times become very long. This is expected and useful as a stress case; the user should not read phase 1 results at 500 passengers as normal.

### 6.1 Further author's calls (from the builder check)

- **Stop sequence.** At a stop the doors open once and stay open until everyone has finished. Riders get out first, then waiting passengers board. Transfer time is 1 s per person moving, with the existing minimum dwell of 2 s. The doors then close. A passenger's arrival time (end of their move, start of their delay) is the moment the door-opening phase finishes at their destination, as before, even if boarding continues afterwards. A passenger who is a rider at the stop always gets out, however late.
- **Direction.** An idle elevator takes the direction of its first stop. If that stop is its own floor, it serves it at once and then decides. An elevator that has no stop further in its direction reverses if it has stops behind it, and at a pickup stop it reverses first and then boards the passengers who want to go in the new direction. An elevator keeps going in one direction while it has stops ahead of it.
- **Full elevator.** A passenger who does not fit stays waiting, and the elevator keeps a stop at that floor for them (it comes back on a later pass) unless another elevator picks them up first.
- **Braking.** A stop is accepted only if the elevator can brake in time at the maximum deceleration (1 m/s²). Otherwise it is served on the next pass.
- **Boarding order.** First come first served: by call time, then passenger id.
- **CSV.** `leg` is numbered from 0. Clicked one-off passengers get ids from a separate range that starts after the scheduled passengers, and their `leg` is 0.
- **Config.** The day length is a new config field `day_s` (default 300). The old random call generator and `calls_per_minute` stay available as an optional path that is off by default, so the existing tests that use them remain valid.

## 7. Deliverables

- Updated simulation: passenger model, schedule generator, multi-rider elevator, updated allocator interface where needed, updated GUI, updated CSV.
- Updated `docs/SRS.md`, `docs/Software_Components.md`, `docs/gui-checklist.md` and README to match.
- Tests covering the behaviours in section 5, including capacity, boarding along a path, and removal of redundant stops.

## 8. Left to the builder

- How the elevator stores its stops and direction, as long as the behaviour in 5.2 holds.
- The snapshot fields that the allocator receives (the interface stays small).
- Exact figures and layout in the GUI.
- Which tests to write beyond the ones named above.

## 9. Acceptance

- Every passenger completes their schedule, ending at floor 0.
- Delay and move ordering in 5.1 holds for every passenger.
- No elevator ever carries more than 5 riders.
- A hand-computed scenario with two passengers and one elevator, written in the SRS, passes.
- The same seed and config give identical CSV files.
- An idle elevator does not move.
- The automated tests and the existing ones that remain valid pass.
