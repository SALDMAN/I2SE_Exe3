# GUI demonstration checklist (FR-03, FR-05, FR-08, FR-09, FR-13)

Tick each item during the demo run.

- [ ] Cars are drawn at their current floors and move smoothly.
- [ ] Door state is visible for each car (green while the doors are open).
- [ ] An arrow on each car shows its direction of travel.
- [ ] Riders show as dots inside a car, never more than 5.
- [ ] Waiting passengers show as purple dots on their floor, with "+N" when there are many.
- [ ] Passengers resting on a floor between moves (and finished ones in the lobby) show as blue dots.
- [ ] Every floor shows its total number of passengers ("N here" = waiting plus resting; riders are in the cars).
- [ ] Waiting passengers show the destination and assigned car.
- [ ] Passengers get on and off at the floors a car passes through, not only at the first stop.
- [ ] Simulated time is displayed.
- [ ] Passengers finished (done/total), calls served, calls pending, and mean and maximum waiting time update live.
- [ ] The simulation starts running on its own when the window opens, with passengers leaving floor 0 in the first 10 seconds.
- [ ] An elevator with nothing to do stays on its floor and does not return to floor 0.
- [ ] Pause works.
- [ ] Speed control changes the run speed.
- [ ] Clicking a floor lets you choose a specific destination.
- [ ] Clicking a floor lets you choose a random destination.
- [ ] Up and Down change the speed, between 0.5x and 20x.
- [ ] Escape cancels the destination menu, and a second Escape quits.
- [ ] Closing the window finishes every passenger's schedule and writes `results.csv`.
