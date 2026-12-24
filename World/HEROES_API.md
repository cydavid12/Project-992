# HEROES API v1 (branch lib/heroes): original heroes, flyers and creatures for distant random events
Files: `heroes.py` (entry), `heroes_core.py` (maths, rig, keys, soft puffs), `heroes_city.py`, `creatures_fx.py`, `creatures_fx_giant.py`, `heroes_test.py`.

```python
import heroes                                   # sys.path must contain World/
r = heroes.add_event("acrobat", collection, anchor=dict(pos=(x, y, z), heading=h), t0=5, fps=30, frame_start=1, seed=1, width=30)
p = heroes.plan_event("acrobat", seed=1)        # numpy only: t, path, bounds, cues (+ anchors, wall_clearance for the acrobat)
```
Local frame: +Y travel, +X right, +Z up; heading 0 = +Y, counter-clockwise. `collection` must be linked to the scene.
Returns `objects, duration, t_range, frames, t, path` (world, per frame), `cues` ({t, id, pos}), `bounds` (world box), `plan`.
Motion is per-frame keys computed from event time only (any frame renders alone); objects are render-hidden outside `frames`.
Scene duties: occluders or frame edges at path ends, haze/cloud for the fantastic, opaque water at local z=0,
`transparent_max_bounces` of 32 or more for puffs and smoke. `wind`/`sun` params are world vectors.

| event | origin | s | main params |
|---|---|---|---|
| `acrobat` | street centre, 2 m above the top line anchor (at or below roof edges); towers at x=±width/2 | 13-18 | `width=30, length=150, line=18` |
| `glide_partner` | start height, descends along +Y | 7-9 | `length, speed=17, glide=3.4` |
| `ledge_watcher` | top edge of ledge/parapet, faces +Y; starts 1.1 m below, 1 m behind | 16 | `wind, look, turn, drop` |
| `wingsuit` | start height; drops length/glide | 15 | `length=700, speed=48, glide=2.6, smoke` |
| `seabird_flock` / `pigeon_flock` / `falcon` / `bats` | path centre / roost on roof / stoop bottom / path centre | 11 / 12 / 6.5 / 17 | `n`, `length`, `radius`, `wind` |
| `two_whales` / `dolphins` / `orca_pod` | water surface, travel +Y | 16 / 9 / 14 | `size, speed, wind, n` |
| `giant_glider` / `dragon` | pass centre at flight height | 17 | `span=46` / `size=38`, `length, speed` |
| `skyline_colossus` | ground under it, faces +Y, walks +X | 18 | `height=230, walk` |
| `holo_fish` | swim path centre | 17 | `size=14, length, speed`; night only |
| `rock_giant` | ground at its foot, faces +Y | 14 | `height=32, turn`; ends as it starts |

Check: `Tools/bl light World/heroes_test.py -- NAME`, then `python3 World/heroes_test.py sheet DIR OUT.jpg`. Sheet: `Handoff/renders/heroes/heroes_sheet.jpg`.

## Report
All 16 events build and were rendered at true distance (2560 px scale, 24 samples, motion blur) and looked at.
Works: acrobat (twin lines to both walls, energy-true pendulum, release, tuck, re-attach, sash), glide partner, whales
(blow, roll, fluke-up), dolphins, orcas, pigeons, gulls, wingsuit smoke, rock giant, glider and dragon in haze.
Wrong: holo fish looks like a flat cut-out with a crude shape: not acceptable yet. Ledge watcher is a plain mannequin
under a cape; head turn unreadable. Acrobat seen head-on shows little but the hang. Falcon is a small smear at 55-85 m.
Colossus is blocky, only passable in heavy haze. Bats were checked only as dots at 200 m in a too-bright dusk.
Water rings carry their own water colour. Nothing was tested inside a location scene, on the car loop, or as a
full-frame sequence; only seed 1 was rendered. Acrobat seeds 1-3 keep 12.7 m or more from the walls.
Measured, one thread: build 0.1-1.1 s; event memory above the empty test scene 5-155 MB, bats 266 MB
(whole process 408-721 MB); crops 3-49 s each.
