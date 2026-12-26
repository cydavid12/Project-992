# grime: surfaces of houses and walls (branch fin/grime)
READY b633bea (needs a fresh pack with `P992_MATS=1`; `build.sh` makes the new textures by itself. New tiles are better but not needed: old ones work)

**Better** (`Handoff/renders/grime`, left before, right after, packed test street. The left pictures were taken 1.4 times brighter, and the shop windows are stand-ins: judge streaks and grain, not brightness)
- The comb of vertical streaks on every wall is gone. Water marks hang only under copings and sills, each house leaks differently, one in five is freshly painted, towers stay clean.
- Eight real surfaces in true metres instead of one plaster at random size: fine, rough, trowelled and scratched stucco, painted block, painted brick, cast concrete, roof tiles. Hollows are darkened, so the grain shows in the shade as well.
- Paint fades unevenly towards the top, blotches, algae and dust at the foot, more patches of other paint low on the wall.
- Panes of a front hang slightly unlike each other, so the mirrored sky breaks at every joint.
- Places: New York brick, Dubai stone and Tokyo tiles become further layers of the same array.

**Cost** Texture readings the same: near 6 at most, then 3, 2, 1 (counted in the source). Shared textures 40 to 49 MB. No triangle, no draw call. The leak decals of the earlier branch exist but are OFF (`P992_GRIME=1` while building).

**Tests** App `227 checks, 0 failed`; `bench_tile.py x --test` `10296 rays, 0 faults`; `test_grime.py` ok; `check_assets.py` PASSED (0). `tools/shader_check.gd`: wall, facade, pane and mural compile at all four levels (Godot's shader compiler, headless). Near and first far level drawn on software Vulkan in the test street.

**Not checked** The real city (tiles of km 13.4 and 26.5 wait for a drawing slot); levels 2 and 3 and the mural only compiled, not drawn. Any time on a Mac; `shader_cost.py` was not run again; shimmer while driving; New York, Dubai, Tokyo.

**Still fake** Roofs, awnings and window frames are as uniform as before; the hand-made fronts (`Runtime/facades`, stucco) still use the old plaster; no joints in the stucco at the floors.

**Files of others** `places/miami/shaders/mural.gdshader` and one line of `materials.json` (Wynwood's walls take their grain from the same array; its own joints stay). `wg_buildings.py`: sill height only under windows, height of the coping in the facade's CUSTOM0.z (hundreds); merge with care if wynwood or collins changed these lines.

**Switch off** revert `wallfn.inc`, `wall`, `facade`, `pane`, `mural` shaders and `godot/pack.gd`, pack with `P992_MATS=1`.
