READY (the commit that holds this file)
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
