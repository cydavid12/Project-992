READY 006882e
# Details: palms, parked bikes, truck doors, paint, stray lines (branch fin/details)
**New built files are needed; code alone changes little.** They are ready in this worktree. In the main checkout, then `plug_in.sh`:
```
W=/home/user/wt/details/cache; (cd $W/nature && find built imp mesh -name 'palm_*' -o -name 'imp_palm_*') | rsync -a --files-from=- $W/nature/ cache/nature/
cp $W/nature/built/species.json cache/nature/built/; cp $W/nature/imp/imp.json cache/nature/imp/; cp $W/nature/mesh/tris.json cache/nature/mesh/; cp $W/nature/steps/bake_palm_* cache/nature/steps/
rsync -a $W/runtime/vehicle/traffic/ cache/runtime/vehicle/traffic/
```
Without them: `Runtime/nature/build_all.sh` (now bakes only the palms again; each palm took 3 to 27 min here, crowded) and `Runtime/vehicle/install.sh` (28 kinds, 7 to 110 s each).
**1 Palms.** Cause: leaf ramps up to .44 green (linear), half the light shone through, dead fronds orange, and far cards lit their trunks as leaves. Mean of the far pictures, linear r g b:
| | before | after |
|---|---|---|
| coconut | .178 .235 .048 | .062 .095 .037 |
| royal | .108 .176 .042 | .050 .082 .035 |
| sabal | .156 .182 .054 | .058 .083 .038 |
| dead frond, middle tone | .354 .138 .040 | .165 .130 .094 |

Light through a leaf .50/.45/.40 to .26/.22/.22. Only the old variant (16 to 25 % of palms) keeps dead fronds: 4 of 11 coconut, 9 of 20 sabal. Oaks, lawn and grade untouched.
Cost: near coconut 39.4 k to 36.0 k triangles, sabal 31.0 k to 25.6 k, royal the same, no texture read or draw added; test street 58 to 51 draws.
**2 Parked bikes.** Cause: vehicles.py built the rider into the bike's body. He is now a part of his own that a parked bike leaves out, shadow too. Parked: side stand, leaning, bar and front wheel turned. Riders: six jackets, three trousers. Dearer near: scooter 17.8 k to 21.9 k triangles, motorcycle 20.0 k to 20.5 k (what the rider hid is there now); farther levels -17 to +8 %. No draw added.
**3 Box truck.** The doors were there. Their stored shade was 0.00: a wide flat panel is two triangles whose corners lie under the rails, so the whole panel read "no sky". The flanks had it too. Now .83 to .89. Added: seals, reflective strips, rain streaks and dirt (from a texture already read). +156 triangles near, none far.
**4 Paint at the kerb.** Left alone: the shares are 81 % white, grey, silver, black; vans are three in five white on purpose.
**5 Stray lines km 28.2 (not touched).** The bright one lies where the plan has a lane dash, 2 to 5 m behind the car's middle at x 3445, z -2569 (tile 13_-11): the set path runs along that lane line. The grey one is probably the sealed paving seam .19 m beside each lane line (`driven.gdshaderinc`); not proven, nor why both look bent.
**Tests.** tests/parked_bikes.gd (new) 1149 checks, 0 failed; run.gd 274, 1 failed (skyline not plugged in here); all_scripts 184 and 136 shaders, 0 bad; calm_test good; exotics 196, 0; check_assets passed.
`Runtime/vehicle/export/check_shell.py` (new, 40 s, no engine): 560 views, **8 faults left**: concept level 2 holes (3), three_wheeler roof black from 85 m (not in Miami), box_truck and snowplough dark tyres from 85 m, ski_bus and motorcycle just over the limit.
**Not checked:** the city, the Mac, night, rain; parked bikes on a real kerb, truck level 3 (from 85 m) in the engine. "Before" pictures of truck and bikes are the city ones (n_km06_50, p_km00_90).
**Still fake:** bike wheels turn angular beyond 85 m; no helmets on mirrors; coconuts are a strong yellow.
**Off:** revert the merge and the built files.
