# Traffic handover (25 December, 16:50 UTC)
For someone new. The Porsche drives a set 29.8 km loop through Miami; about 60 other vehicles are simulated around it, 10 steps a second. Hard rule: it never touches anything and never runs a red light. Background: `API.md`, `STATUS.md`.

**Two versions**, chosen in one place: `next_traffic` in `Runtime/app/director/world_director.gd` (default false; tests take `traffic=next`).
- Default, `traffic_sim.gd`: commit f6fc590 plus one red light fix. On the new road heights, seeds 105 and 106 (33.6 h): 0 contacts, 0 red lights, longest stand 207 s, 7 brakes over 4.5 m/s2, 6 safeguard steps. Seed 112 (16.8 h): 0 contacts, 0 red lights, but 2 stands over 4 minutes (longest 302 s) and 4 hard brakes.
- New, `traffic_sim_next.gd`: vehicles go one after the other where two do not fit (`_side_by_side`, `_who_first`), streams behind one green light zip in (`_find_zips`), the chase camera's space stays free (`_keep`), cars no longer appear in view (`_populate`).

**The rare red light, still in the default.** Lamp test, seed 22: wet road, 11.7 m/s, turn 4160, 1 crossing in 4,500 approaches, about 0.06 s after yellow. Past the point where it can stop, the Porsche slows down by itself for a slower stretch and arrives late. The fix is only in `traffic_sim_next.gd`, function `_drive`: the four lines from `if ego and has and lamp and off > 0.0:` to `vt = maxf(vt, minf(vi, off / maxf(left, 0.1)))`, directly above `var stub`. With them: 0 on red in 9,000 (seeds 22 and 23). Few lines were changed after that test, none of them about lamps.

**Four 7-day runs of the new version (67 h each)**
| seeds | result |
|---|---|
| 120 to 123 | FAILED: one stand of 29 minutes, 2 hard brakes; both causes fixed |
| 130 to 133 | clean (0 contacts, red lights, hard brakes, safeguard steps; longest stand 230 s), but BEFORE the red light fix: no final proof |
| 140 to 143 | with the red light fix, commit 2c35f7c = the code on the branch: 0 contacts, 0 red lights, 0 safeguard steps, longest stand 230 s, but 2 brakes over 4.5 m/s2 (6.1 and 8.5); 2 other cars over red. `reports/miami_4x7_days_b.md` |

Cause of those two brakes: `_sweeps` lets a bus or lorry brake hard because of the Porsche that has just moved in behind it. `next_untested.patch` corrects that and extends the red light lines to all vehicles. It is NOT tested and NOT applied.

**Still going when this was written:** four short trials of that patch (`longrun.gd` with `spot=`, seeds 300 to 303, results s1 to s4.json) and two repeats of seeds 141 and 143 that are only of use for finding causes. All in /tmp/tools of a machine that will disappear. Nothing depends on them. No 7-day run is going.

**What is left**
1. `git apply Runtime/director/next_untested.patch`, then short trials: `godot --headless --path Runtime/app --script $PWD/Runtime/director/tests/longrun.gd -- out=/tmp/a.json place=miami traffic=next spot=10.5 metres=700 trials=50 seed=300`; also spot 13.4, 18.7 and 25.8 (km where faults were found).
2. Lamps, at least 12,000 approaches with seed 22 among them: `godot --headless --path Runtime/app --script $PWD/Runtime/director/tests/lamps.gd -- traffic=next cases=4000 seed=22` (then 24, 25). `crossed_on_red` must be 0. 3 to 5 minutes each.
3. Four 7-day runs with new seeds on exactly that code: `for s in 160 161 162 163; do Runtime/director/tests/long.sh r$s days=7 seed=$s place=miami traffic=next; done`. About 37 minutes on 4 cores. Read: `python3 Runtime/director/tests/runs.py /tmp/p992_runs/r16?.json`; table: `python3 Runtime/director/tests/report.py out.md <files>`. Any change of code starts them again.
   Wanted: `overlaps_ego`, `red_ego`, `ego_stood_4min`, `ego_hard_brake`, `held_off` all 0 (absent in the summary means 0).
4. Clean: make the new file `traffic_sim.gd`, delete the old one and the switch, run `tests/mixups.gd`, update `STATUS.md` and the report.
5. Not clean: leave the switch, copy only the red light lines into `traffic_sim.gd`, repeat 2 without `traffic=next` and two 7-day runs.

To see a fault: repeat its run with the same seed and `days`, plus `dump=<from>,<to> every=5` (times as in the notes); it prints everybody within 45 m of the Porsche.
Needs `cache/director/miami.*`: build the city first (`Runtime/worldgen/build.sh miami`), then `Runtime/director/build_all.sh miami`. Another build of the graph can give other turn numbers.

**Known and open:** a bus still brushes a car waiting at its line now and then (6 pairs in 67 h outside city faults, none within the camera's reach in the last round); in the bend at km 13.9 a car beside the Porsche can enter the camera's space for about a second; high vehicles stop a little nearer than 14 m at times. The checksum of a packed world is still missing on the worldgen side (`STATUS.md`).
