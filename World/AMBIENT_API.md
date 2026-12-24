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
CPU seconds added to a plain road picture, 480 x 312, 16 samples, one thread (the empty picture takes @BASE@ s; repeat runs differ by up to @NOISE@). Values inside that spread mean "too small to measure". Posing takes 0.03 s a frame or less for each effect.

@COST@

In finished scenes (640 px, 16 samples, 4 threads, draft car): @SCENES@

## Files and checks
`ambient.py` the switchboard; `_core` clock, meshes, materials; `_air _move _city _road` effects; `_places` sets; `_check` closure, order and cost; `_sheet` test street; `_film` before and after in a place.
`Tools/bl light World/ambient_check.py` (all 33 effects, two wind speeds); `-- cost` measures again. Sheet: `Handoff/renders/ambient/ambient.jpg`.

## Report
@REPORT@
