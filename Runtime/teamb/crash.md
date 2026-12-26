READY f776029
# Job crash (branch fin/crash, origin/main with lanes and ground merged in)
Other cars have accidents that are worked out live, out of the traffic that is driving there. They replace the four recorded, straight clips `merge_touch`, `spill_boxes`, `spin_wet`, `aftermath` (those files are no longer needed for Miami). Nothing else of the events was touched.

**What was wrong with the old branch**: both car shaders did not compile in Godot 4.8 (so no picture of it could ever have been right), the test road did not load, no accident could begin beside a junction without cars running a red lamp, cars that only drove by vanished afterwards, everything was built in one picture.

**What plays now** (`cast/godot/crash.gd`, physics in `crash_plan.gd`)
- Rear-end (brakes hard, the one behind looks up too late), careless lane change, spin on a wet or dry road, lorry that loses cartons. Bodies with momentum, two axles with a grip circle, metal that crushes and hardly springs back. Worked out on a worker thread before it is shown; a course is only played when every corner stays 2 m from the middle of the Porsche's way, inside the kerb, off junctions and crosswalks, and when nobody is hurt (at most 9.5 m/s change of speed).
- Tyre marks, tyre smoke (dry), sparks, glass and plastic crumbs, a torn-off bumper, dents in body, glass and shadow, steam from a broken radiator, coolant on the road, hazard lights. The drivers stand up at their door, walk to the kerb, telephone or look.
- The Porsche brakes early and passes at 7.5 to 13 m/s, on whatever side it happened. An accident only begins with room to slow down (40 m at 50 km/h, 360 m at 150). Cars that only drove by go back to the traffic. If a wreck ends up in the lane the Porsche has to use, it drives on after 20 s (once the Porsche had stood 574 s).
- After we have passed, a police car is called and comes towards us with its lights on, if within four minutes the road has a place for it. Police, cones and a recovery lorry that winches a car up are the separate scene `recovery_truck`.
- How often: offered once in about 2.0 h on dry roads, once in 1.3 h on wet ones (`events_rate.gd`, 100 laps); not every offer finds a place, it then hands its turn back.

**Tests** (roads, traffic and houses of the real city, no drawing; machine at load 20 to 40)
- New `tests/crash_city.gd`, 27 cases: **23 accidents played, 0 failed**, 4 found no place in ten minutes (rear 9, touch 5, spin 5, load 4; every third in the wet). Porsche to the nearest body: 0.78 m at the least. No wreck at rest in a house, a parked car, the traffic or another wreck; everything taken away; energy never rises by more than 0.4 %.
- The police car came after 2 of 6 accidents in that run; then the call was changed to repeat itself, and it came after 3 of 3 (8 to 220 s later).
- After lanes was merged for good only two cases and `--brake` were run again: one played (from 28.4 m/s, on the far carriageway, 15.7 m away, the Porsche was still at 18.8 m/s beside it), one found no place in ten minutes; `--brake` passed as before.
- With job lanes (fin/lanes, trial merge, not kept) and one endless burst: 7 of 7 passed, up to 30.6 m/s reached, never nearer than 1.10 m. `-- --brake`: from 41.5 m/s with a wreck 420 m and 360 m ahead it arrives at 8.1 m/s, braking 3.0 and 3.8 m/s2 at most. That trial tree also passed `run.gd` (297).
- `tests/crash.gd`: 226 checks, 0 failed (momentum, largest rise of energy 0.071 %, nothing jumps, lane free, no car folds up or stands in another).
- `crash_shot.tscn -- --test`: 0 failed. `events_rate.gd`: all passed. `run.gd` 297 (after the last merge), `steady.gd` 114: 0 failed. `all_scripts.sh` 202 scripts, 0 do not load. `check_assets.py` passed. `solids.gd`: 71, 1 failed: its time limit of 0.3 ms, 0.34 measured on the overloaded machine.

**Cost**
- No accident: nothing. While one is wanted and looks for its place: 0.14 ms in the middle, 95 of 100 pictures under 0.79. While it plays: 0.23 ms, 95 of 100 under 0.77. The picture in which it begins: 3 ms in the middle, up to 47. Single peaks up to 73 ms. In a calmer half hour later (3 accidents) 95 of 100 were under 0.26 ms, worst 11. The Mac has to say.
- Drawing: about 6 to 10 draws more (marks, crumbs, sparks, smoke of up to 3 cars, steam, bumper 2); the wrecks take the place of cars that are drawn anyway. The whole test road with everything: 37 to 47 draws.
- Always, for every car of the traffic: two comparisons a vertex, one more number per pixel, three more values per car; no texture reads, no passes.

**Needs**: nothing baked anew. Drivers need the built people, as everybody. `tools/plug_in.sh` was NOT run: here `cache/worlds` points to the city that was being built, and it would have written into it.
**Seen as pictures** (test road, no city; Handoff/renders/crash): rear_end.jpg, left from beside, right from the wallpaper's place; recovery.jpg, the scene long after. There is no "before": the old shaders did not compile.
**NOT checked**: the Mac, the built city as a picture, sound (`struck` is sent, nobody plays it), night and rain as pictures.
**Still missing or fake**: nobody runs a red light (wrecks inside a junction are not known to the cross traffic yet); police and recovery lorry do not drive up while we watch, they come towards us later or are already there; no siren; wrecks do not hit trees and posts, because nothing fills `solids.gd` (they stay inside the kerb instead); tyre marks go when the scene goes; doors do not open.
**Switch off**: `"off": "why"` at `junction_bump`, `load_shed`, `supercar_spin`, `recovery_truck` in `SCENES` (`events.gd`).
**If fin/lanes is merged**: no conflict in the trial merge; `sight` in `traffic_sim.gd` also ends a burst.
**Lines in files of others**: `director.gd` (`take`, `give`), `traffic_sim.gd` (`sight`: brakes for a wreck), `world_events.gd` and `events.json` (weights, wet), `solids.gd` (sign of the turn after a hit), `traffic.gd`, `shade.gd`, `traffic*.gdshader` (dents), `cast.gd`, `events.gd`.
