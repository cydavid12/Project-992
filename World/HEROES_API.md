# HEROES API v2 (branch lib/heroes2): original heroes, flyers and creatures for random events
Files: `heroes.py` (entry), `heroes_core.py` (maths, rig, keys, puffs), `heroes_sculpt.py` (sculpted bodies, IK, cloth solver), `heroes_cast.py` (New York three), `heroes_city.py` (skeleton, wingsuit),
`creatures_fx.py` (birds, bats, sea animals), `creatures_fx_winged.py` (dragon, glider, falcon), `creatures_fx_titan.py` (colossus, stone giant, hologram), `heroes_place.py` (view in place), `heroes_test.py` (old single-subject test).

```python
import heroes                                   # sys.path must contain World/
r = heroes.add_event("acrobat", collection, anchor=dict(pos=(x, y, z), heading=h), t0=5, fps=30, frame_start=1, seed=1,
                     width=26, length=120, line=15, low=-16.8, high=-8.8, launch=(-13, -62, -13), land=(13, 47, -13))
p = heroes.plan_event("acrobat", seed=1)        # numpy only: t, path, bounds, cues (+ anchors, wall_clearance, z_range, marks)
```
Local frame: +Y travel, +X right, +Z up; heading 0 = +Y, counter-clockwise. `collection` must be linked to the scene. All version 1 calls still work.
Returns `objects, duration, t_range, frames, t, path` (world, per frame), `cues` ({t, id, pos}), `bounds` (world box), `plan`.
Motion and cloth are solved when built and stored per frame, so any frame renders alone. Objects are render-hidden outside `frames`.

| event | origin | s | main params |
|---|---|---|---|
| `acrobat` | street centre, 2 m above the top line anchor; walls at x=±width/2 wherever `plan["anchors"]` says | 12-17 | `width, length, line, low, high` (allowed heights), `launch, land` (local street-side edge of a low roof; omit to enter and leave in the air), `pace, rim` |
| `glide_partner` | start height, descends along +Y | 7-9 | `length, speed, glide, sway, rim` |
| `ledge_watcher` | top edge of ledge, faces +Y; starts 1.1 m below, 1 m behind; sits | 16 | `wind, look, turn, drop, rim` |
| `falcon` | without `pace`: lowest point of the stoop. With `pace`: point beside the car | 6.5 | `pace` = m/s, or `[(t, x, y, z, yaw), ...]` of the camera in local axes |
| `holo_fish` | swim path centre, night only | 6-17 | `size, length, speed, weave, light, beams` (local projector points) |
| `skyline_colossus` | ground, +Y to the viewer, walks +X | 18 | `height, walk, haze, flashes, sink` |
| `dragon` / `giant_glider` | pass centre at flight height | 5-20 | `size` / `span`, `length, speed, mist` (0 = none) |
| `rock_giant` | ground at its foot, faces +Y; ends as it starts | 14 | `height, turn, duration, snow` (0..1) |
| `wingsuit` | start height | 15 | `length, speed, glide, smoke` |
| `seabird_flock` `pigeon_flock` `bats` | path centre / roost / path centre | 11 / 12 / 17 | `n, length, radius, wind` |
| `two_whales` `dolphins` `orca_pod` | water surface | 16 / 9 / 14 | `size, speed, wind, n` |

**Staging that worked** (chase camera: frame top is about 19 degrees above the horizon)
- Acrobat: 36-48 m ahead, path 5-13 m above the street, low roofs (two floors) for launch and landing, car about 10 m/s.
- Watcher: two-floor roof, 35-44 m ahead, slow or stopped car. Partner: 26-35 m ahead. Hologram: 50-56 m ahead, centre 10 m up.
- Dragon 240-270 m, glider 350 m, about 50-70 m up, crossing at 70 degrees; stone giant 120-220 m; colossus 1.3 km behind towers under 90 m.
- `rim` lights the performer only (light linking), 0 switches it off. `transparent_max_bounces` 32 or more for mist, dust, hologram.
- For scene air on visitors: `sky_blender.apply_haze` on HX_Dragon, HX_DragonSkin, HX_GliderHide, HX_GliderSail, HX_Rock2. Not on the colossus: its haze is built in.

View: `P992_CAR_CACHE=car.blend Tools/bl light World/heroes_place.py -- SHOT OUT_DIR` (SHOTS lists the ten set-ups; `--clay az,el,dist,width` is a two-second pose check).
Sheet: `Handoff/renders/heroes2/heroes2_sheet.jpg`, old version left, new version over time right.

## Report
Works, seen in place: acrobat at night and dusk (leap, dive, swings, somersault, landing), seated watcher with readable head turn, volumetric fish that colours
facades and street, antlered colossus in haze and lightning, dragon, glider and stone giant in the Swiss Alps, falcon in Dubai.
Weak: partner is a thin shape from behind until the flare; watcher's cloak mostly hides behind the body; falcon is a dark silhouette against low sun and is lost
against dark facades after 4 s; glider goes edge-on for about a second; colossus lightning swirls slightly.
Never checked: moving video (stills in time only), seeds other than 1 in place, the finished New York and Tokyo scenes (a building-library street stood in),
Norway, shadows on a cloud sea, projector `beams`, line and wing collisions with lamps, signs or trees, start and end frames of patches.
Measured, one thread: build 0.4-4 s; watcher 16 s, partner 8 s, acrobat 42 s (route search). Added memory 3-99 MB.
Whole test process: street 3.3 GB, Alps 4.6 GB, Dubai 7.4 GB. Crops 30-180 s at 12-20 samples.
