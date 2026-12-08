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
- [ ] Escape cancels the destination menu, and a second Escape ends the run and returns to the start screen.
- [ ] Closing the window finishes every passenger's schedule, writes the CSV and leaves the app.
- [ ] The start screen opens first, with the algorithm choice (Stupid, Smart v1 and Smart v2 all selectable), all eight fields and a Start button.
- [ ] A bad value (for example 9 passengers) shows a message naming the field and does not start the run.
- [ ] A delay too long for the day shows "delay used: ..." next to the delay field.
- [ ] A run ends by itself at the end of the day and returns to the start screen with the average wait per passenger, mean and max wait per call, calls served and the CSV name.
- [ ] A second run writes a new CSV and does not overwrite the first.
- [ ] The "Park idle cars at the lobby" toggle flips on click; with it on, idle cars drive to floor 0 and a new call redirects a parking car.
- [ ] The "Traffic" toggle switches between burst and rush hours; in rush hours the delay field says it is ignored, and calls come in morning, lunch and evening peaks.
- [ ] Passengers accept up to 20000 and Elevators up to 30; with 30 elevators the live view shows plain bars without labels, inside the building area.
- [ ] "Top speed" and "Acceleration" fields take numbers above 0 up to 10; a bad value shows an error naming the field; a faster lift visibly arrives sooner.
- [ ] The "Re-assign calls" toggle flips on click (it only matters for Smart v1 and v2, and makes long runs slower).
- [ ] The last-run panel shows the 95th percentile wait.
- [ ] While a run is wrapping up, the window says "Finishing the run...".
