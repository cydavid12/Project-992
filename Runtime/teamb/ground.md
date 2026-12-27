READY (the commit that holds this file)
# Second step: feet of walls and blank side walls (27 Dec)
**The wall at km 1.28 (ZINNIA, 964384ff) did float: 0.89 m at most, along its whole side.** So did nearly every hotel of the kit: they are drawn on a level pavement at the height of the floor, but the streets fall. People do not stand inside: of 170,037 points of the walkers' ways none lies in the house (1 of 17,459 standing places lies 30 cm or more inside). The shoes belong to people behind it, seen through the gap. The file of the ways (21:46) is older than the fronts (22:19): make it again after the fronts (`Runtime/cast/export/places.py miami`).

- **New test `Runtime/worldgen/wg_feet.py`** (in `build.sh`, before the rays): every 25 cm along the foot of every wall within 60 m of the drive, kit fronts and worldgen's houses, levels 0 and 1, against the ground of the built tiles; a gap counts when one can look through under the wall. Limit 3 cm.
- **Cure, `facades/fx/ground.py`:** feet go 25 cm into the lowest ground round the house, at all levels; tables, umbrellas, planters and palms on the pavement stand on the ground under them. The towers and grouped rows (`"site"`) are not touched.
- **Side walls, `facades/fx/flank.py`:** hotel sides that stand free get a row of barred windows, a steel door under a lamp, louvres, meters, a floor line, a fire stair and the painted name; free backs get rows of windows. For the kits of `places/deco.py` and `places/mimo.py`.
- **Bare-wall measure:** bcollins' `bench/bare_fronts.py` is used. It measured crooked lots against the outline instead of the drawn rectangle and found no window there; cured. `--noflank`: without the new sides.
- `build.py` reads a small file of heights and roads (28 MB, made once) instead of the whole district (2 GB of memory).

| | before | after |
|---|---|---|
| tile 11,0 (km 1.0 to 1.5): feet over 3 cm, both levels together | 1145 m of wall | 0 m |
| tile 12,-3 (km 0.5) | 1111 m | about 2 m (see below) |
| worldgen's houses in the tiles tested | 0 m | 0 m |
| bare walls of kit hotels, km 1.0 to 1.4 | 452 of 1456 m | 319 m |
| triangles of those 24 houses, level 0 / 1 / near parts | 255,543 / 61,905 / 247,650 | 284,929 / 66,581 / 259,462 (+11 / +8 / +5 %) |

No new material, draw call or texture read. After the cure only the fronts that were built here were tested (about 25, in tiles 11,0 11,-1 12,-3 12,-4 10,-16 10,-17), most of them BEFORE the last change (windows at the back).
**Left:** porch columns of NERINE (0.8 m) and DELMARA (0.5 m) end 0.79 m over the porch. Bare sides still 20 to 27 m on faa1d5cd, 965c573c, 77ec44f4, dbedd132 (a neighbour stands within 3 m, so they do not count as free).
**Needs:** `python3 Runtime/facades/build.py miami` and the facade pack (`install.sh`), no new tiles, then `places.py`. Then `python3 Runtime/worldgen/wg_feet.py miami`.
**Tests:** test_deco, test_neon (12), test_collins: 0 failed.
**NOT checked:** the whole lap (the machine was too full: neither the 440 fronts nor the feet of the present city finished), engine picture, Mac, night, the painted names, people walking under or into the fire stair (it hangs above 2.7 m).
**Picture:** `Handoff/renders/ground/side_wall_before_after.jpg` (geometry preview without the engine).
**Off:** `s.free = (False, False)` in build.py for the sides; `GROUND[:] = []` for the feet. Files of others: places/deco.py, places/mimo.py, fx/street.py, bench/bare_fronts.py, build.py.

---
# First step (26 Dec, fe0fc89)
# Houses in the air, open walls, holes (branch fin/ground, origin/main with skyline and rails merged)

**The owner was right, and the drive through a building was real.** At km 1.27 to 1.30 (Ocean Drive and 1st Street) two hand-made hotel fronts stood across the street; the camera was inside one of them (54 % of the picture). A third stood 6 m in the road at km 1.55. The old tests looked only at worldgen's own tiles, never at the fronts.

**New test on the built files:** `Runtime/worldgen/wg_rays.py`: rays from the true places of the chase camera along the lap (6952 eyes: every 10 m, every 3 m in turns, middle and left), with the levels the app shows, the near and far twins, the fronts and the far skyline. `build.sh` runs it at the end (NORAYS=1 leaves it out). `--stand`: things against the drawn ground. `--look`: pictures.

| cause | cure |
|---|---|
| kit fronts are rectangles; on crooked lots they stood in the road | `facades/build.py` measures each front against the roads and leaves out what stands more than 0.9 m in one (`in_road` in `replace_miami.json`) |
| a wall counted as hidden when a neighbour covers half of it, and was left open; also when the neighbour is lower or replaced | hidden walls are always closed (2 triangles) |
| ground cut out under the whole outline, the front fills only part | ground goes on under the fronts |
| visibility list: too old, too narrow | measured again: 4 eyes, late in turns, 75 degrees; 7876 houses instead of 6230, 14 % more ground cells |
| podium left out while its tower was shown | a house and its upper volumes are kept together at every level; 2 raised volumes without support go down to the ground |
| nothing under a cell or house that is left out: sea or sky | `bed`: coarse land under every tile, also under far houses outside the map, which stood in the sea |
| all far towers stood at 1.4 m whatever the ground | walls go 4 m deeper |
| hip roofs open where the outline turns inwards (step up to 0.38 m) | heights from the ring's own edge; step 0 |
| kerbs, awnings and boards without a back | back added |
| pavement, plaza and lawn lie 15 cm over car parks and yards, without an upright face: one looked in under them | faces added (`steps`) |
| plants and furniture set on the planned ground | `wg_settle.py`, run by `wg_clear.py`, sets them on the built ground |

**Measured**
| | before | after |
|---|---|---|
| km 1.0 to 2.25: places over 0.05 % of a picture / pictures with a fault (of 300) / sum of shares | 25 / 84 / 146.6 | 10 / 26 / 1.0 |
| km 14.3 to 15.2: the same (of 218) | 33 / 96 / 6.7 | 20 / 76 / 2.0 |
| things seen from the drive more than 5 cm off the ground (170 m) | 7699 | 189 |

**ZERO IS NOT REACHED.** Largest left: 0.27 % at km 1.32 (part of a front, 672f8cc5) and at km 14.46 (mural wall, 145 m away). The strips of `bed` (0.10 to 0.16 %) were the missing faces at car parks, found last. After it km 1.55 to 1.70 has 0 faults in 36 pictures; the rest of the table was measured BEFORE that cure. The list for the whole lap comes from the full build.
The whole lap before, first version of the test: 197 holes, 395 open walls. That count of open walls is too high: the test then took two faces in one place for a missing one. Corrected since; only the two stretches above were counted again.

**validation.json**
- 142 "hole or double ground": NO holes. The sum forgot kerb stones and gutters. 12 tiles counted exactly: all within 5 m2. The check now looks from above (run on six tiles, not on the whole city).
- 24 road ends: 22 are 90 to 650 m from the drive; Terminal Island (58 m) is the nearest.
- 5 steep roads: 436 m or more away. 41 walls in the road: none nearer than 10 m. 20 objects: 7 within 14 m, see lines.md. Not changed here.

**Cost:** 8 tiles at Ocean Drive: level 0 361,000 to 439,000 triangles (+22 %), level 1 +18 %, far levels +14 to 15 %: more houses are really seen. One more draw call per tile (`bed`), no texture. Not measured on the Mac.

**Fit with fin/lanes (3fb25c0):** merges without conflict. Its trimming saves two of the hotels (ORQUIDEA, ZINNIA); three fronts are still left out by my test (1.0 to 3.0 m in the road). It moves the drive by up to 7.3 m (718 of 5964 points): **the visibility list must be measured again after that merge.** `replace_miami.json` was written with both branches together.

**Build:** merge fin/lanes and this first, then `SEEN=1 P992_MATS=1 Runtime/worldgen/build.sh miami all`. Everything is new: state, list, plants, tiles, fronts, pack (shopart shader). Then read `cache/worldgen/miami/rays.json` and `stand.json`.

**Tests:** all_scripts.sh 192 scripts, 139 shaders, 0 faults; test_lines.py all good; check_assets passed before the merge. NOT run: tests/run.gd, steady.gd, test_check.py. `wg_check.py` ran once on six tiles; it named two things of which one (cells under fronts counted twice) is cured and the other came from a tile older than its list.
**NOT checked:** no engine picture, no Mac, no full build. The merged code built one tile. Landmark models of Runtime/venue and moving traffic are not in the ray test. When memory runs out the app drops far tiles; what then shows was not tested.
**Pictures:** `Handoff/renders/ground/before_after.png` (rays; red hole, orange open wall).
**Off:** no switch; revert the merge. Files of others: facades/build.py, skyline/model.py and pack.bin, places/miami/shaders/shopart.gdshader.
