READY: the commit that holds this note (branch fin/real, fin/next of 27 Dec 08:00 merged)

# real: what all houses share: material, shade, calm far grids, garages
**Why it looked plain (measured).** The scans were there, 2 mm a texel, but flat: at 8 to 16 mm a pixel (10 to 25 m away at render size 0.58) fine stucco had 5 to 7 % contrast, a slope of 0.03 to 0.07 and a gloss spread of 0.002 to 0.004, that is none. Tower fronts read no scan at all, tower stone and coast houses dropped theirs at 25 to 45 m. Across the wall the relief of the ordinary houses was lit from the wrong side (sign in `lean()`).

**1. Material** (`wg_textures.py: lift`, `wallfn.inc`, `stucco`, `coast`, `tower_face`, `tower_solid`)
- Weak octaves between 4 mm and 25 cm are raised, strong ones left: fine stucco at 8 mm 6.8 to 9.1 % contrast, slope .074 to .155; at 16 mm 5.2 to 7.5 %, .032 to .086. Gloss follows height: spread .06 to .08 on all.
- All kits now read the same packed scans as the ordinary houses (colour, relief, gloss in ONE reading), at any distance. Fine, rough, trowelled, scratched by house; panels are cast concrete with its form marks.
- Water streaks only in places and of different length, not a comb under each edge. White houses vary in cream, sand, peach, aqua, grey (worked out per corner, same at every level).

**2. Shade, without any pass.** Under copings, sills, ledges and slabs, in corners, at the foot, round openings, under the head of a window: half of it now lies in the colour, so it stays without SSAO, at night and far off. In the bench the new walls were drawn WITHOUT SSAO and SSR, the old ones with SSAO: on walls I find the new picture at least as good (`walls_day.jpg`). Not given: the dark line on the PAVEMENT at the foot of houses; that needs a strip of geometry and a full build.

**3. Far houses calm.** Window grids, frames, joints, rails melt into their mean colour, gloss and light between about 6 and 2.6 pixels a period, each way by itself; curtains and tilts of single panes earlier. `w_km07_50` was the ordinary far wall (`facade`, level 2): frames a tenth of a pixel wide were worked out one by one. Skyline: 0.8 of a mip level softer, which is what the engine sharpens at 0.58.
Slow drive, 8 pictures 0.45 m apart, 0.58 with FSR 2, change between pictures (of 255, sky .9): white tower 3.62 to 2.57 by day; glass tower 1.79 to 1.70. Night was measured only before the last, stronger fade: 3.66 to 3.10 and 2.58 to 2.41.

**4. Garages:** rows of tubes with dark between, some groups dead, cars behind the parapet; tubes are near white now (blue in the picture, changed after it).
**5. Small and far houses:** dark line under the roof edge, darker street floor, shade under each slab.

**Cost** (`shader_cost.py`, static: operations / texture reads, before to now)
| wall 0 | facade 0 | facade 2 | stucco | tower_face | trim | deck_inside |
|---|---|---|---|---|---|---|
| 353 to 322 / 6 | 1259 to 1293 / 9 | 675 to 553 / 4 (675: this branch earlier, the old one was not counted) | 400 to 395 / **12 to 9** | 820 to 908 / 2 | -37 to -28 / 1 | 38 to 64 / 0 |

Coast reads 3 far and 4 near (2 and 5 before), tower_solid 3 at any distance (2 far, 4 near). **Not kept: tower_face costs 11 % more operations by this count.** It counts every branch as taken; the garage part runs only in garages, and a loop that ran twice now runs once, which the count does not show. Counted before the last changes of thresholds. No pass, draw call or texture more. No time measured.

**Area on screen** (20 places of the lap, 320 x 180, % of the picture; names can be off by one neighbour in the list): tower_face 4.4, tower_solid 2.3, barriers 2.1, wall 1 to 2.4, stucco .8, tower rail .7, dd_skin .6, mural .4. All but the rail now carry a scan. Still without one: `trim` (frames, pipes, machines), `solid` (metal), awnings, cloth: noise and shade only.

**Needs** no tiles, no bake: `python3 Runtime/worldgen/wg_textures.py --walls` (15 s here), a material pack of the world with `P992_MATS=1`, THEN the fronts' materials: `godot --headless --path Runtime/app --script "$PWD/Runtime/facades/godot/pack.gd" -- miami --mats` (new, under two minutes here). The order matters: the fronts take `shared/walls_p.res`. `mac/build_all.sh` does all of it. The skyline and landmark shaders come with the app.
**Tests:** `surface.gd` 17, `run.gd` 300, `steady.gd` 121, each 0 failed; `all_scripts.sh` 216 and 150 shaders, 0 bad; `shader_check.py` 0; `check_assets.py` passed. The new fronts' pack ran into a throwaway folder; the world pack with the new scans did NOT run.
**Pictures** `Handoff/renders/real`: `walls_day`, `far_towers_day`, `garage_night_low` (low sun on the right; drawn with slightly stronger scans than now). Bench: real tiles, no street probes, plain ground and signs.
**NOT checked:** Mac, Metal (sign of the relief included), any time, whole city, rain, level change at 170 and 620 m, low sun close up, Wynwood brick.
**Still fake:** single windows changed little: none open, few lamps differ; far plain blocks have no windows on some sides; board-marked concrete and rusted metal are missing; close to 4 m fine stucco looks a little like pebble dash.
**Off:** scans `LIFT = {}` in `wg_textures.py`; the rest: revert the shaders and pack.
**Files of others:** `surface_bench.gd` (any view, drive, own scans, no SSAO), `skyline/facade.gdshader`, `city_landmark.gdshader`, `tests/surface.gd`.
