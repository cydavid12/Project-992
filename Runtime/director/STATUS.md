# Director: where it stands (25 December, paused by the coordinator)
Resume here. How things work: `API.md`.

**Works:** `director.gd` loads in `Runtime/app` (Godot 4.8, headless) and drives Miami on the lanes and origin of rt/worldgen (89 % of the length matched, median miss 0.0 m, 95 % within 0.10 m). Graphs for all ten places. Never yet viewed in a picture.

**No final test report yet.** The 24-hour, 7-day and 30-day runs are NOT done. Only trial runs of 1 to 5 simulated hours per place, while faults were being fixed; a 24-hour tour was started in the background at the pause.

**Open faults, found by `tests/longrun.gd`**
1. Manhattan gridlock (`place=new-york days=2 seed=13`, 20:20): cars stand in the junction of turns 9815/9817 and 11694/4077 with nobody clearly blocking; the Porsche stood 36 minutes. Suspect: the rule for cars leaving the same lane by different turns, or `room`.
2. The Porsche crossed a line 0.1 s after red once (`place=miami graph=miami-core days=2 seed=12`, second day 15:14, turn 2425): slow, with a stub shorter than the car before the line. Idea: on yellow, stop whenever that is comfortable, also on a stub if the turn before it has no conflicts.
3. Norway lost its through road (469 to 331 km) and both tunnel mouths: 66 roads and 166 turns are dropped as overlapping, too many. Until fixed the place changes with a fade.
4. Rare: long vehicles touching neighbours in turns; one to two cars per two hours appearing in view by the test's own rule.
5. Not modelled: Tokyo weekend closures, Grimsel only June to September, stop signs as full stops, right turn on red.

**Next jobs:** faults 1 to 3; signal lamps in the world must follow `signals(r)` (asked by rt/runtime); agree parked cars with rt/streets (`parked(r)`); use the chapters of `Shared/REAL_PLACES.md` as destinations; then the long runs and `tests/report.py`.

**Requests received, not started**
- rt/cast: `guests(list)` on `director.gd`, once per frame before `step()`, entries `{id, x, z, yaw, speed, length, width, hazard, ahead_m}`. hazard false: another car in its lane. hazard true: standing obstacle; cars brake, change lane or queue; the Porsche brakes at 3.5 m/s2 at most and passes slowly with 1.3 m to spare. Signature is fine as proposed; rt/cast has not been answered yet.
- Coordinator: `Runtime/CONTRACT.md`, "Copy how the best games do it": weight transfer, small steering corrections, traffic that acts for reasons, street density, people in groups, small life.
- SUMO: the graphs so far were built with eclipse-sumo 1.29.0; rebuild once with 1.29.0.1 and compare.
