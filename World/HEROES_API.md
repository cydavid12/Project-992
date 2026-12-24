# HEROES API v0 (WORK IN PROGRESS, paused by the coordinator; resume from branch lib/heroes)
Files: `heroes.py` (entry), `heroes_core.py` (maths, rig, keys, registry), `heroes_city.py`, `creatures_fx.py`, `heroes_test.py`.

```python
import heroes                                   # sys.path must contain World/
r = heroes.add_event(name, collection, anchor=dict(pos=(x, y, z), heading=h), t0=5, fps=30, frame_start=1, seed=1, **params)
p = heroes.plan_event(name, seed=1, **params)   # numpy only
```
Local frame: +Y travel, +X right, +Z up; heading 0 = +Y, counter-clockwise. `collection` must be linked to the scene.
Returns `objects, duration, t_range, frames, t, path` (world, per frame), `cues` ({t, id, pos}), `bounds` (world box).
All motion is per-frame keys computed from event time only; objects are hidden outside the time range.
Check: `Tools/bl light World/heroes_test.py -- NAME`, then `python3 World/heroes_test.py sheet DIR OUT.jpg`.

| event | origin | s | state |
|---|---|---|---|
| `acrobat` | street centre, 2 m above the top line anchor; towers at x=±width/2 | 13-18 | renders; twin-line pendulum, release, flight, re-attach |
| `glide_partner` | start height on the path | 7-9 | renders |
| `ledge_watcher` | top edge of ledge, facing +Y | 16 | renders; second look pass not rendered |
| `wingsuit` | as glide, 700 m | 15 | built, never rendered (smoke untested) |
| `falcon` | bottom of the stoop | 6.5 | rendered, not yet reviewed |
| `two_whales`, `dolphins`, `orca_pod` | water surface | 16 / 9 / 14 | rendered, not yet reviewed |
| `seabird_flock`, `pigeon_flock`, `bats` | path centre / roost | 11 / 12 / 17 | FAIL at build |

## Report (honest, at the pause)
Works: core rig and keying, the three New York heroes at 40-150 m (first review: acrobat reads well side-on; lines, sash, tuck).
Wrong: flocks of more than one bird crash (`build_flock` copies the mesh after keying it; copy first). Acrobat and watcher fixes
(darker suit, wider cape, shorter lines) are applied but not re-rendered. Whale, dolphin, orca and falcon crops exist but were
not looked at. Water rings use their own water colour and may not match a scene.
Not built: giant glider, dragon, skyline creature, hologram fish, rock giant (`creatures_fx_giant.py`). No final sheet yet.
Measured (test scene included, 1 thread): whole process peak 410-700 MB against about 400 MB for an empty Blender; build under 1 s;
crops 3-25 s each at 24 samples. Per-event memory alone was not yet separated.
Next: fix flocks, review animal sheets, build the fantastic five, final sheet in Handoff/renders/heroes/.
