# Ambient API v1: the small things a real camera always catches
One wind, one clock, one switchboard. Everything depends on the loop second only (any frame alone, any order) and closes over 60 s.

```python
import ambient                                                       # World/ and Effects/ on sys.path
A = ambient.Ambient(collection, wind=wind, sun=sun_dir, track="loop.npz", eye="loop.npz", surf=surf, gain=sky["lamp_gain"], t0=0)
A.add("cloud_shadows", cover=.35); A.add("leaves", at=points, kinds=("leaf", "paper")); A.add("flags", at=[(9, 40, 0)])
sky_blender.apply_haze(A.solids())                                   # distance haze for the solid things only
A.set(f)                                                             # in scene.frame(f), before EVERY rendered frame
A.switch("flags", False)                                             # an effect, a group (air move city road) or "all"; off=("city",) never builds it
```
**Finished places:** after `s = scene.build(clip, track_dir, quality)` call `ambient_places.dress(s, "dubai", clip, track_dir)`. It adds the set for that place and the camera look, and wraps `s.frame`. Sets exist for `swiss-alps` and `dubai`; add one function per place. For the pipeline, call it at the end of the place's own `build`.

- `wind`: the scene's `vegetation_wind.Wind(speed, heading, loop=60)`, the same object the plants use. `track`, `eye`: Motion's `loop.npz` (always the loop, also for the joining clips; `t0` = loop second at clip frame 0, 12 for the arrival) or `ambient.Track(points, speeds)`.
- `gain`: lamp gain of the scene (1 at night, about 0.05 by day). `copies`: world offsets of further laps where the world repeats. `surf`: `road.Surface`.
- `yaw` in rows: the front faces local -Y, as in the building library. Lengths in metres.
- Set `cycles.transparent_max_bounces >= 24`.

## Effects
| Name | Main parameters | What it is |
|---|---|---|
| **air** `haze` | `centre, rings=[(radius, z, height, density)]` | broken drifting haze sheets |
| `shafts` | `at, length, width, strength` | beams of low sun; `at` = where they meet the ground |
| `mirage` | `surf, s0, s1, u0, u1, angle` | far hot asphalt mirrors the sky; the trembling is `shimmer=` in camera_look |
| `cloud_shadows` | `centre, radius, cover, dark, size` | sweep over land, road and car |
| `motes`, `crystals` | `n, box, size` | dust or ice round the camera |
| `chimney`, `steam`, `breath` | `at` | smoke, vents, people below 5 C |
| `insects` | `lamps, per` | moths round lamps |
| **move** `leaves` | `at, kinds, tint, lift, passers` | lie still until the wake lifts them: `leaf long petal paper cup bag` |
| `scuttle`, `falling` | `area` / `trees, kind, tint` | driven by the wind; coming down (`petal` + `blossom`) |
| `flags`, `awnings`, `laundry`, `hanging_signs`, `cables` | `at` / `rows` / `lines` / `rows` / `spans` | answer the gusts |
| `puddles` | `rows` x y z, radii, yaw | wind ripples, wheel rings, thrown drops when the car passes |
| `vehicle_spray` | `roots, speed, kind` | `water snow dust sand` behind other vehicles |
| `snakes` | `surf, s0, s1, u0, u1, kind` | snow or sand streaming over the road |
| `tree_snow` | `rows` x y z, bough height, second | a bough drops its snow |
| **city** `windows`, `television` | `rows`, best from `ambient_city.panes_of(kit, near)` | lights going on and off; screens cutting |
| `lifts`, `masts`, `glints` | `rows` | lift cars, red lamps, sun caught by panes |
| `shutters`, `pigeons` | `rows` / `areas, per, scare` | roll up or down; walk, peck, lift off before the car |
| `signals` | `rows` x y z yaw offset, `cycle` | traffic and walk lights with real light; `phase(t, offset)` for traffic logic |
| `sirens` | `at, window` | blue pulse on facades from a hidden vehicle |
| **road** `skids oil seams salt covers kerb_leaves crumbs` | `surf, s0, s1`, offsets | marks a few mm above the asphalt |
| `reflectors` | `rows`, best from `Reflectors.along(surf, s0, s1, u)` | light up in the Porsche's headlamps |

Use elsewhere what exists: the Porsche's own spray (`Effects/car_weather`), rain rings and splashes (`Effects/`), planned flocks (`heroes`), fresh skid marks of a crash (`incidents`).

## Cost
CPU seconds added to a plain road picture, 480 x 312, 16 samples, one thread (the empty picture takes about 14 s; repeat runs differ by up to 7 s, because the machine is shared). **So no single value below is resolved**, negative ones included: read the table only as "none costs more than about 8 s here". Earlier versions of smoke and spray as true volumes added 25 to 41 s; they are lit sheets now. Posing takes 0.03 s a frame or less for each effect.

| Effect | s | | Effect | s | | Effect | s |
|---|---|---|---|---|---|---|---|
| `haze` | +1.3 | | `flags` | -2.5 | | `masts` | -6.6 |
| `shafts` | -0.2 | | `awnings` | -0.4 | | `shutters` | -0.9 |
| `mirage` | -1.1 | | `laundry` | +0.5 | | `pigeons` | +4.2 |
| `cloud_shadows` | +3.0 | | `hanging_signs` | -4.1 | | `signals` | +2.3 |
| `motes` | +4.9 | | `cables` | +0.6 | | `sirens` | -1.4 |
| `crystals` | +7.7 | | `puddles` | +3.2 | | `skids` | +5.8 |
| `chimney` | -4.7 | | `vehicle_spray` | +7.6 | | `oil` | -0.1 |
| `steam` | +2.2 | | `snakes` | +1.3 | | `seams` | +0.2 |
| `breath` | +3.9 | | `tree_snow` | -0.4 | | `salt` | -1.2 |
| `insects` | -3.2 | | `windows` | -3.6 | | `covers` | -1.1 |
| `leaves` | +0.0 | | `television` | +1.7 | | `kerb_leaves` | +0.4 |
| `scuttle` | -5.4 | | `lifts` | -1.4 | | `crumbs` | -0.6 |
| `falling` | +0.3 | | `glints` | +5.8 | | `reflectors` | -0.3 |

In finished scenes (640 px, 16 samples, 4 threads, draft car): the whole set with the camera look made no measurable difference. Swiss Alps 87 s without, 76 to 90 s with, peak memory 4.2 to 4.5 GB; Dubai 79 s without, 73 to 81 s with, 7.1 to 7.7 GB (over the 6 GB budget before and after). Building a set takes 8 to 12 s.

## Files and checks
`ambient.py` the switchboard; `_core` clock, meshes, materials; `_air _move _city _road` effects; `_places` sets; `_check` closure, order and cost; `_sheet` test street; `_film` before and after in a place.
`Tools/bl light World/ambient_check.py` (all 39 effects, two wind speeds); `-- cost` measures again. Sheet: `Handoff/renders/ambient/ambient.jpg`.

## Report
**Works:** 39 effects build, close over the loop and give the same frame in any order (numbers). Viewed and good: snow snakes, puddles, laundry, pigeons, blue light on facades, windows, signals, oil, skids, covers, cloud shadows, wake leaves.
**Weak:** day steam is faint; in Swiss Alps falling tree snow cannot be made out against the pale slopes; in Dubai the set is subtle: sand, glints and mirage hardly show, leaves are few; covers are not sunk into the road.
**Never viewed properly:** motes, chimney, breath, insects, scuttle, falling, glints, lifts close up, shutters moving, salt, crumbs, kerb leaves, reflectors, haze and mirage in isolation at a useful size.
**Never checked:** moving footage (only four frames, 0.1 s apart, in each place), joining clips, full size, final quality, the Mac, the interpolation step. Swinging and tumbling things are only cross-faded by it (SCENE_API).
**Bugs elsewhere:** `buildings_mesh.py:136` divides by zero and leaves invalid vertices in some towers; the Dubai set skips them.
