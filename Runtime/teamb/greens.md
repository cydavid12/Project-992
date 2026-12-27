READY 65ba30d
# Hollow crowns and grain (second hand-in, on origin/fin/next)
**New built files are needed** (meshes only, no far picture baked again, planting unchanged). In the main checkout after the merge, then `plug_in.sh`:
```
rsync -a --exclude src --exclude trees /home/user/wt/greens/cache/nature/ cache/nature/
```
**The Mac** without these files: `Runtime/nature/build_all.sh`, then `plug_in.sh`. It makes the plant meshes again; far pictures only where its own stamps do not fit (in the cloud those of the four palms do not fit, for an older reason: 3 to 27 min each here).
**1 Hollow.** The sabal palm's fourth level, 23 to 66 m at the lowest preset, 38 to 66 m at "balanced": it had no stalks and seven needles for each fan, so a bare trunk with spikes in the air round it. Exactly the picture of km 3.46. Now a closed folded blade with four points and its stalk, the same seven triangles (337 a palm). It was not the leaf cut, the mesh threshold 4.0 (these meshes have no engine levels), nor a gap: 40302 looks at 12 to 50 m/s, 18 pictures a second and all detail factors, always one whole model.
**Other levels** covered 75 to 90 % of level 0 (young sea grape and royal palm least). Leaves of the middle and far levels are up to 28 % larger (royal palm, fourth level 1.86 instead of 1 times as wide), no triangle more. Far pictures of palms lost thin fronds from about 100 m (royal at 400 m: .66), their cut now goes down with distance.
Covered share now at least .85 of level 0, nearly everywhere over .9; the lowest are young royal palms at 68 to 94 m (.85) and hedges.
**2 Grain, trees only.** Leaf cut-outs were sharpened one mip step on top of the engine's own step for the render size. At .58 and 75 m .27 of an oak's crown pixels changed from picture to picture; with +.3 instead of -1 about .20 (12 jittered pictures, processor model, not MetalFX). Far pictures .8 instead of .6 of the gradient. Smaller mips are read, so not dearer.
**Houses:** not measured and not touched; the rule and the numbers went to job `real`.
**Cost.** Test street 0.019 M triangles and 43 draws before and after; no texture read more. Larger leaves fill a few more pixels (not measured).
**Tests.** `cover_test.py` (new, 5 to 15 min here): 388 views of 8 kinds, 0 below .85 after its hedge range was corrected (the other kinds were not run again after that). `no_gap.gd` (new) 0 gaps. run.gd 300, steady.gd 121, all_scripts 213 scripts and 146 shaders, 0 failed; calm_test, check_assets good.
**Picture** `Handoff/renders/greens/hollow_palms_058_before_after.jpg`: size .58, detail .6, FSR 2.
**Not checked:** the Mac, MetalFX, frame time, the city, night. The crown at km 11.6 was not looked at by itself.
**Still fake:** the fourth level of the sabal is a little coarse and dark seen at 25 m.
**Off:** revert the merge and put `cache/nature/built/mesh` back.

# First hand-in (8507a3a), merged
# Greens: leaves, lawn, planting beside the causeways (branch fin/greens, on origin/fin/next)
**New built files are needed; code alone changes only the lawn.** In the main checkout, after the merge:
```
W=/home/user/wt/greens/cache
rsync -a --exclude src --exclude trees $W/nature/ cache/nature/          # 307 files, 760 MB
python3 Runtime/worldgen/wg_nature.py miami write                        # 1 min
python3 Runtime/worldgen/wg_clear.py miami                               # needed after every write, or branches hang into the lanes
python3 Runtime/worldgen/wg_solids.py miami
Runtime/app/tools/plug_in.sh
```
Instead of the three `wg_` lines, if the city is still the one of 26 December: `rsync -a --delete $W/worlds/miami/nature/ cache/worlds/miami/nature/`, then `wg_solids.py` (made with the same three steps, furniture not touched; 0 plants left on the path).
**The Mac**, if it does not get these files: `Runtime/nature/build_all.sh` (makes shoots, sea grape meshes and the far pictures of sea grape, live oak, maquis, bougainvillea and heath again; 5 to 15 min each here, crowded), then the lines from `wg_nature.py` on. No new tiles, no pack.
**1 Leaves.** Cause as with the palms: the atlas held the colour of a photographed crown, the shader then adds 1.35, .25 to .7 of the light shone through. Far pictures, linear r g b:
| | before | after |
|---|---|---|
| sea grape | .154 .228 .060 | .077 .124 .043 |
| live oak | .119 .161 .053 | .066 .101 .039 |

Mean of the shoots: ficus hedge .082 .135 .030 to .052 .090 .028; maquis .114 .131 .046 to .068 .091 .032. Light through a leaf: sea grape .45, oak .35, ficus .3, maquis .25, bougainvillea .7 to .22, .22, .2, .2, .4. Old leaves: 3.5 to 1.2 % (sea grape). Leaves under others are darker, in the colour itself, so every level has it.
**2 Sea grape** has its own round veined leaf now (drawn in `twigs.py disc()`, no photograph; it was a beech leaf with holes). The third level stretched its shoots 1.72 times, leaves of 30 to 40 cm: the "paper". It has a shoot of its own with more leaves of the right size.
**3 Lawn.** `n_turf`: .118 .155 .035 to about .076 .110 .043; dry patches straw instead of yellow, fallen leaves brown, turf edge (`verge_wg.gdshader`) follows.
**4 Beside the causeways** (`wg_nature.groom`): open, clipped hedge, and left to grow follow each other, low in front, high behind. 5052 sea grapes out, 8945 lower, 2.9 km of hedge.
**Cost.** Bench street 62 k to 59 k triangles, 76 draws both. Sea grape and hedge along the drive, mean of 148 places, counted from the tables: 42.5 k to 31.0 k; worst place +19 k (km 6.0). Hedge levels end at 12, 32, 130 m (14, 40, 200). No texture read added; one more pair of 1024 textures, about 2.7 MB.
**Tests.** run.gd 300, 0 failed; steady.gd 117, 0; all_scripts 211 scripts, 145 shaders, 0 bad; check_assets passed; calm_test good; test_groom.py (new) 9 ok. `plug_in.sh` itself was not run: its folders were copied by hand.
**Pictures** `Handoff/renders/greens`: road by day, bush near, low sun and night, planting from above. Bench: `nature/tools/greens_light.gd` (the app's light, stand-in road). The low sun picture is from before the last small step (veins, gloss, straw).
**Not checked:** the real city, the Mac, frame time, rain, the standing grass blades and the turf edge in the engine, hedges at the barrier in the engine.
**Still fake:** a few leaves seen flat on keep a pale striped glint; bougainvillea turns salmon from about 10 m; dry patches are still a little yellow. Species of other places (plane, birch, lemon ...) keep their old colours: none grows in Miami.
**5 Alton Road, km 3: not in this branch's build**, kept as `Runtime/teamb/greens_alton.patch`. Cause: `wg_ground.classes` paints 34 m on both sides of every "commercial street" as pavement, houses or not. The patch keeps it near houses and gives the rest to grass (tile 9_2 sample: pavement 3952 to 577 m2) and adds the missing kerbs south of 5th Street (nearest level of that tile 26.7 k to 41.1 k triangles). Never drawn; it changes the prepared city, so everything is built again.
**Seen in passing:** the stamps `cache/nature/steps/bake_palm_*` do not match what `species.py key` gives, in the main checkout too: the next change to plants will bake the palms again.
**Files of others:** `streets/verge_wg.gdshader`. **Off:** revert the merge and put the built files back (keep a copy of `cache/nature/built` and `cache/worlds/miami/nature`).
