READY @@COMMIT@@
# Job crash (branch fin/crash, origin/main of 26 December 16:0x and fin/laps merged in)
Other cars have accidents that are worked out live, out of the traffic that is driving there. They replace the four recorded, straight clips `merge_touch`, `spill_boxes`, `spin_wet`, `aftermath` (those files are no longer needed for Miami). Nothing else of the events was touched.

**What was wrong with the old branch**: both car shaders did not compile in Godot 4.8 (so no picture of it could ever have been right), the test road did not load, no accident could begin beside a junction without cars running a red lamp, cars that only drove by vanished afterwards, everything was built in one picture.

**What plays now** (`cast/godot/crash.gd`, physics in `crash_plan.gd`)
- Rear-end (brakes hard, the one behind looks up too late), careless lane change, spin on a wet or dry road, lorry that loses cartons. Bodies with momentum, two axles with a grip circle, metal that crushes and hardly springs back. Worked out on a worker thread before it is shown; a course is only played when every corner stays 2 m from the middle of the Porsche's way, inside the kerb, off junctions and crosswalks, and when nobody is hurt (at most 9.5 m/s change of speed).
- Tyre marks, tyre smoke (dry), sparks, glass and plastic crumbs, a torn-off bumper, dents in body, glass and shadow, steam from a broken radiator, coolant on the road, hazard lights. The drivers stand up at their door, walk to the kerb, telephone or look.
- The Porsche brakes from about 150 m on and passes at 7.5 to 12 m/s, on whatever side it happened. Cars that only drove by go back to the traffic, which queues, steers round and slows down.
- About ten seconds after we have passed, a police car comes towards us with its lights on, if the road has a place for it. Police, cones and a recovery lorry that winches a car up are the separate scene `recovery_truck`.
- How often: offered once in about two hours on dry roads, once in 1.3 h on wet ones (`events_rate.gd`, 100 laps); not every offer finds a place, it then hands its turn back.

**Tests** (roads, traffic and houses of the real city, no drawing; machine at load 20 to 40)
@@CITY@@
- `tests/crash.gd`: 217 checks, 0 failed (momentum, energy never rises, nothing jumps, lane free, no car folds up or stands in another).
- `crash_shot.tscn -- --test`: 0 failed. `events_rate.gd`: all passed. `run.gd` 278, `steady.gd` 100, `all_scripts.sh` 187: 0 failed. `check_assets.py` passed. `solids.gd`: 71, 1 failed: its time limit of 0.3 ms, 0.34 measured on the overloaded machine.

**Cost**
@@COST@@
- Always, for every car of the traffic: two comparisons a vertex, one more number per pixel, three more values per car; no texture reads, no passes.

**Needs**: nothing baked anew. Drivers need the built people, as everybody. `tools/plug_in.sh` was NOT run: here `cache/worlds` points to the city that was being built, and it would have written into it.
**Seen as pictures**: @@PICS@@
**NOT checked**: the Mac, the built city as a picture, sound (`struck` is sent, nobody plays it), night and rain as pictures.
**Still missing or fake**: nobody runs a red light (wrecks inside a junction are not known to the cross traffic yet); police and recovery lorry do not drive up while we watch, they come towards us later or are already there; no siren; wrecks do not hit trees and posts, because nothing fills `solids.gd` (they stay inside the kerb instead); tyre marks go when the scene goes; doors do not open.
**Switch off**: `"off": "why"` at `junction_bump`, `load_shed`, `supercar_spin`, `recovery_truck` in `SCENES` (`events.gd`).
**Lines in files of others**: `director.gd` (`take`, `give`), `traffic_sim.gd` (`sight`: brakes for a wreck), `world_events.gd` and `events.json` (weights, wet), `solids.gd` (sign of the turn after a hit), `traffic.gd`, `shade.gd`, `traffic*.gdshader` (dents), `cast.gd`, `events.gd`.
