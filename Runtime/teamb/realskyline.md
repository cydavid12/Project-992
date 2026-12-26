# realskyline: the towers that really stand in Miami
READY 435c7ce (far skyline proven from the causeway eye points; street versions built and seen in the tower bench only)

**Better.** 81 known towers have their own paint, glass and night light; 21 of them a hand-shaped form, 10 the steps of the laser scan, 50 the map's volumes with a drawn-in top. 16 that the old picture did not have are there (the tallest one, topped out on 16 December 2026, among them). One tower the map has but nobody has built was removed. Which is which: `Handoff/renders/realskyline/which_which.jpg` (Brickell to downtown) and `which_whichn.jpg` (north of it), seen from km 6.5.
The other 530: white condominium with balconies round every floor, sheer glass, bands, stone or render, by use and age from the map; no two of the nearest four alike.
**One file, two versions.** `Runtime/skyline/known.py` holds form and colour. `model.py` draws the far one, `Runtime/facades/places/known_near.py` builds the street one from the same calls with the tower kit (slabs, rails, rooms, street floor), so nothing changes shape at the handover.
**fin/landmarks read and merged.** Its six models (white tower with the outer skeleton, arena, old press tower, two halls, deco tower) are good and are the street versions of those houses. Repaired: loader conflict, one of the two versions only at a time, eight unsafe places in its shader.

**A fault found on the way, helps all of downtown:** every office house of the tower kit showed a one metre strip of glass in a blank wall (`row()` opens to 1.0 m unless told otherwise). Now glass from floor to floor: `street_km9_7_before_glass_fix.jpg` against `street_km9_7.jpg`. One word in `places/tower.py`.

## Ranking (size in the picture x seconds, own occlusion along the drive, 12 m of trees and 22 m street walls taken as in the way)
MacArthur: halls at the foot, Marquis, Casa Bella, Melody, 900 Biscayne, Ten Museum Park, One Thousand Museum, Venetia, Quantum, Aria on the Bay, Paramount Bay, MarinaBlue, Elysee, Elser, Waldorf Astoria, Okan, Paramount Worldcenter, Aria Reserve. Harbour mouth and Alton Road: Five Park, Murano, Apogee, Murano Grande, Portofino, South Pointe, both Continuum, Icon South Beach. Biscayne and Brickell: the houses passed at 30 to 100 m, all of the list. Tuttle: hotels of 41st Street (ordinary, not in this job).

## Measured, published, from memory
- Measured: outlines (map), heights of 32 of the 45 checked (24 map, 8 scan); tiers of the floodlit tower, press tower and court house (map parts); the sail (three scan steps, curve between them).
- Published figure: 11 heights, mostly towers finished after the scan; one from its number of floors, one between scan and map. Tallest: 319.7 m, nine boxes, glass on seven (press, December 2026). 290 m and 258.5 m in Brickell: topped out July and December 2026. 198 m bayfront towers.
- Assumed: the 272 m tower on North Miami Avenue is drawn complete; the last report found (April 2026) had it at floor 50 of 72. The Brickell shell with cranes stands at 130 m (floor 36, December 2026). Lots of the towers younger than the map come from the map's building sites, their plans are plain boxes; two lots (Baccarat, 1428) are placed by address, 20 to 40 m uncertain.
- From memory: every colour, glass, wall pattern and crown light. No photograph was used or saved.

| cost | before | after |
| --- | --- | --- |
| far triangles | 81,926 | 93,554 (limit 120,000) |
| draws | 5 | 5 |
| texture reads a pixel | 1 by day, 2 after dark | the same |
| memory | about 15 MB | about 17 MB |
| street version, a tower | 2,100 (mean of the kit's other houses) | 7,600 mean of 50, largest 27,000; at 300 m 4,200; far 440 |

**Tests.** after merging main: app suite 314 checks, 0 failed; steady 117, 0 failed; all scripts 187 load, 138 shaders compile, 0 to look at; `check.gd` ok (612 towers); new `check_known.py --near`: far 45 of 45, street 40 of 40 at the right place (12 m) and height (3 %); test_towers 183,120 corners, 0 wrong; worldgen grime, lines, thin ok; check_assets passed.
**Shimmer** (no smoothing, 8 frames at 25 m/s, km 6.5): 0.084 % of the band by day, 0.185 % at night (the old one, at km 6.0 and 12 frames: 0.076 and 0.196).
**Pictures:** `Handoff/renders/realskyline`. In each strip of km 4.6, 5.5, 6.5, 8.0: before, then day, sunset, night. After them two paints (green glass tower, copper tower in Edgewater) were toned down and the night windows made softer; `km65_night_final.jpg` has that.

**NOT checked.** The Mac: speed and Metal. The built city: handover far to street, the mark `known_towers`, landmarks beside new tiles, street versions against the Metromover of `rails`. A comparison with a real photograph. `worldgen/test_check.py` needs a built city.
**Still fake.** Balconies of the far towers are flat pictures. At sunset the shaded sides are one brown. In Miami, crowns change colour with the season; here only two houses and the arena do, and near the street their lamps keep one colour. Sail, saw-tooth corner, waist and hollow arch follow memory between the measured points. 41st Street hotels are ordinary houses. Tree line is a cut-out.

**Haze I would like** (light rig untouched): at 5 km the darkest glass should lift to about a quarter of the horizon's brightness, at 8 km to 40 %: extinction near 0.055 per km on a clear winter day, 0.09 with the usual humid air, bluish, thinner above 150 m. Today Brickell stands as dark and sharp as Edgewater.

## What the lead has to do
1. `python3 Runtime/facades/build.py miami` (new street towers; about 2 min more than before), `Runtime/venue/install.sh --build`, then tiles and pack of km 0 to 14 (`Runtime/worldgen/build.sh miami`): the replaced houses changed (`replace_miami.json`, 114 more ids left out, none given back).
2. Without a new city the far skyline works at once; near the drive the old boxes stay, and the towers younger than the map stay visible from afar as they are.
Off: `--no-skyline` (far); `P992_KNOWN=0` while building (street versions).
Files of others: facades `build.py` (one field), `places/miami.py`, `bench_towers.py` (it read a pack that no longer exists); worldgen `wg_tiles.py`, `build.sh`, `godot/pack.gd` (one mark, `known_towers`); venue (from fin/landmarks); app `tests/run.gd`.
