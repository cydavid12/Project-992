# Solids

Trunks, posts, bins, rails, parapets, house walls near the drive and parked cars stop a car. Swept boxes against a hash, no physics bodies: 40 m/s at a low frame rate has to be a sweep. `Runtime/app/director/solids.gd`. The Porsche is never swept and never blocked: it brakes or steers, and the build keeps its way clear (`wg_clear.py`).

## How they get in
| From | How |
|---|---|
| The built city | `python3 Runtime/worldgen/wg_solids.py miami` reads the finished plants, furniture, houses and barriers and writes `cache/worlds/miami/solids.p9s` (160,000 solids within 160 m of the drive, 6 MB). `build.sh` runs it after `wg_clear.py`. The tiles are not packed again. |
| `solid_tiles.gd` | reads that file once and puts blocks of 64 m in within 200 m of the Porsche and out behind 260 m, a dozen rows at a time, at most about 0.2 ms per picture. Nothing is asked of the graphics chip. |
| Parked cars | `cast/godot/parked.gd` through `Solids.world.later()`, while they are drawn |

Anything that overlaps a lane or the Porsche's way at car height is left out of the file, and the script says how many. Heights count: a tree under a bridge does not stop a car on it.
Not in it: hedges, grass, flex posts, cones, sandwich boards, rubbish bags (a car pushes them aside); moving bridge leaves; the guideways of the trains.

## Who asks
`world_director.frame` sweeps a car only while it changes lane, parks, pulls out or already touches something; `crash.gd` hands a private copy of what stands nearby to the worked-out accident (`crash_plan.gd`), so wrecks stop at trunks, posts, walls and parked cars. `lap.gd` checks that the Porsche touches nothing.
`present()` keeps the last place of a car; `leave(id)` forgets it when nobody looks after it any more. `crumple` 0..1 and the signal `hit(kind, position, energy, direction)` tell the cast.

Tests: `tests/solids.gd` (rules), `tests/solid_city.gd` (the real city). Off: `world_director.solid_world = false` before `begin()`; or remove `solids.p9s`: then only parked cars are solid.
