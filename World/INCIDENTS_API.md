# Incidents API (branch lib/incidents): WORK IN PROGRESS, paused 2026-12-24
Crashes of other vehicles only. Part 1 is built and partly reviewed; Part 2 (celebrations, sky moments) is NOT started: no `World/celebrations*.py` exists.

Files: `incidents.py` (plans, numpy), `incidents_sim.py` (physics, numpy), `incidents_props.py` (meshes), `incidents_fx.py` (Blender), `incidents_sheet.py` (previews).

## Use
```python
import sys; sys.path.insert(0, "World")
import incidents
e = incidents.plan("spin_wet", side=1, seed=0)      # side=-1 mirrors for left-hand traffic
print(e.space, e.reaction, e.check())               # room needed, Porsche reaction, (smallest gap m, time, object)
s = incidents.build(e, at=(0, 0, 0), heading=0, t0=5.0, night=False, lamp_gain=1.0)   # cars={"car": root} uses your own car
s.pose(frame)                                       # before rendering each frame; depends on the frame only
a = incidents.aftermath("barrier"); a.pose(frame)   # or "loaded", "snow"
```
Event frame: +Y along the road, +X right, Porsche plan in `e.ego.at(t)` -> x, y, speed, accel, brake. `furniture=False` omits the rail or snowbank. Foreign cars: origin on the road under the rear axle, +Y forward;
wheels are found by "wheel"/"spin" in the name; lamps through `on_lamps(root, channels)` or `lamp_*` properties.

Events: `spin_wet spin_dust merge_touch spill_boxes spill_lemons spill_hay hydrant snowbank`. `e.form` is branch (spins) or patch.

## Checked
- Physics: stop from 24 m/s in 30.6 m (theory about 31); pair-hit momentum constant except for air drag.
- Gap to the Porsche plan: spins 1.3-1.9 m, merge 4.3 m, spill_boxes 4.0 m, hydrant 4.2 m, snowbank 3.6 m. Measured before the last visual edits, which did not touch motion. spill_lemons and spill_hay were last measured (1.9 m) before the truck path changed.
- Single stills of every event except spill_boxes, and of all three aftermath kinds. Cost at 480-560 px, 16-20 samples, 1 thread: 10-50 s per frame, 4-22 s build, peak under 0.9 GB.
- `Handoff/renders/incidents/wip_inspection.jpg`: close inspection views, NOT the required strips, and older than the edits below.

## Edited but never viewed
Smoother snowbank, dust texture, irregular puddle edge, thinner tyre smoke and splash mist, bank in the snow aftermath.

## Not checked
Contact strips over time at chase distance (were rendering when paused); supercar-library cars; curved or sloping `ground`; side=-1 in Blender; motion blur of loose pieces; spill_boxes image; haze on smoke.
Known: the taxi crosses a kerb line but no kerb is modelled and it does not bump; the barrier is rigid in the physics (its dent is only visual); crumple looks slightly soft close up; no Tokyo wall tap, boat grounding or villain roll.

## Next
1. `Tools/bl light World/incidents_sheet.py -- OUTDIR <event>` for all eight, plus `after_barrier|after_loaded|after_snow` with times `0.1,0.6,3`; judge, fix, make the final JPEG sheet.
2. Part 2 in `World/celebrations*.py`. Ideas: fireworks from `season.fireworks_schedule` with lamps plus an additive cloud plane lit by the bursts; bolts and direction from `sky.lightning_*`; meteors from `sky.meteor_schedule`; rainbow angles from `sky.rainbow`; dressing props from `season.dressing` on `buildings` facades.
