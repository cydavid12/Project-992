# buildings-collins (branch fin/bcollins)
READY 9997148 (part 2: the houses of Collins; origin/main with lanes and flank merged). Part 1, already in main, stands below.
## Better (km 24 to 29.9, by rule in the kits)
- `bench/bare_fronts.py km0 km1 [--list n] [--tris]` measures the houses of Runtime/facades (known towers left out). Same ruler, bare metres of long walls:
| km | 25 | 26 | 27 | 28 | 29 | all |
|---|---|---|---|---|---|---|
| main (with flank) | 419 | 354 | 0 | 508 | 290 | 1,571 of 18,098 m |
| now | 73 | 38 | 0 | 59 | 116 | 286 |
- Side walls of shops: doors, high windows, vents, meters, wall piers. High one-storey shops: pierced blocks or a row of windows over the names. Half of the tenants have a board of their own colour behind the letters.
- Hotels: canopies as arch, wing, fold or slab; paved drive, valet's desk with umbrella, rope posts, luggage cart; stairs behind a tall field of pierced blocks; lobbies are halls with timber slats and a desk (they showed shop shelves; `vitrine.gdshader`, trade 1.0, no extra read); glass condominiums between them (2 of 10).
- Small hotels: windows tied in upright or level fields of the second colour, wider windows. Tall slabs: ledges at the floors, coloured fields, larger windows on the sides; rear walls have rooms.
- Rays over km 25.3 to 29.7 (1,104 eyes): 3 places open, none over 0.072 %; no holes, nothing before the camera (run before the last change of side windows).
## For downtown, km 8 to 14: 1,224 of 16,976 m bare
km 8: 172, 9: 132, 10: 166, 11: 131, 12: 196, 13: 427. First: 20145918 (km 10.02, 83 of 89 m, 18 m off), fe50c1d8 (10.88), 67a8fa2e (8.87), 156a7ee8 (13.79, 7 m off, two sides), 56cc9ec1 (13.07), 5bd2ccc6 (12.40), 23c37101 (12.27), dca2f775 (13.35). Full list: `bare_fronts.py 8 14 --list 40`.
## Cost, counted
- 242 houses, levels 0 to 3 and near parts: 656,268 / 72,066 / 37,282 / 30,696 / 439,404 before, 702,705 / 75,256 / 37,874 / 30,856 / 445,046 now (level 0 +7 %).
- Two tiles go over the 12 % at level 0, against the build before flank: (13,-10) +16 % (about a third of it is main's fire stairs and doors), (12,-16) +16 % (a small tile, 29,000 triangles). All others under 9 %.
- Surfaces of these houses: level 0 1,145 to 1,194, near 292 to 300, level 1 699 to 725: about 1 in 5 houses has one more (steel or pierced blocks). No new material, no new texture read.
## Needs
Full build. The list of replaced houses changes by one: eeed6993 stands 1.3 m in a road and goes back to the city's own house.
## Tests
App `run.gd` 290 checks, `steady.gd` 117, `all_scripts.sh` 210 scripts and 145 shaders, `test_collins.py`, `test_deco.py`, `test_neon.py`, `check_assets.py`: 0 failed. `build.py miami` ends without a house in a road.
## Pictures
`Handoff/renders/bcollins/before_after.jpg` (left before, right the houses of this branch, before the last change of the lobbies; engine, software, real tiles, no plants, cars, people), `km26_2_hotel_day_night.jpg`.
## NOT checked
Full city, Metal, frame time, motion, rain; level change at 170 m with the new parts; km 24 to 25.4, 27 and 29 only by numbers and rays.
## Still fake
Paint streaks are strong and alike on all white houses; far glass fronts flicker with fine rails (km 28.1 on the right); no pools behind the hotels; long hotels repeat one bay; the paved drive is one flat colour; at night a lit hall is an even sheet of light.
## Off
`places/collins.py style()`: drop the block after "a stream of its own"; `service()` in `fx/parts.py`: return at once.
## Files of others
`build.py`, `known_near.py`, `tower.py`, `mimo.py`, `fx/mesh.py`, `fx/parts.py`, `bench/slice.py`, `bench/slice.sh` (FRONTS=1 puts the kit houses into the bench picture), `worldgen/wg_bridge.py`, `wg_decks.py`.

# Part 1
READY 6a23f23, part 1: nothing in the roads, closed walls.
## Houses in the road: cause and cure
- 879b9b86, dbe227f9, ddb5f406, 56734f13 are known towers: their plan comes from `Runtime/skyline/known.json` and the tower map, not from the city's outline, and lies up to 8 m over Flagler Street, Brickell Avenue and others. `fx/roads.py: clear()` cuts every such volume back to 1.5 m from the built carriageway.
- e55ccbd3: no podium: a 24 m long roof machine of the laser scan hung 10 m over the edge of a slanting roof. Machines now shrink until they stand on their roof.
- Entrance steps, canopies, planters and shop canopies of the tower kit measure the free depth first (`room()`).
- `build.py` now ENDS WITH AN ERROR and the list when a tower or row stands more than 0.9 m in a road (hotel fronts are still left out as before). Which part of which house: `bench/in_road.py <id>` or `--all`.
- Every one of the 781 houses alone: none over 0.9 m; the five and 9826a305 now under 0.3 m.
## Open walls
- The last side of every outline took its direction from the first one: wall turned inside out, and ALL walls of the hotel kits were shaded at one end with the neighbour's direction, ledges bent at corners. Cured in `fx/mesh.py` (`Plan.frame`) and `fx/parts.py`; corners of ledges now stand on the mitre.
- Corner piers of tower street floors had no back; loggias of two sides ran into each other behind the corner.
- Bridges: no end wall where a walled ramp goes on as an open one (km 3.43); no side under a deck edge where a lane crosses it (km 3.48).
| km | 25.56 | 3.43 | 13.86 | 28.44 | 15.32 | 29.37 | 29.31 | 3.48 |
|---|---|---|---|---|---|---|---|---|
| open, % of the picture (wg_rays --look), before | 1.80 | 1.63 | 1.29 | 0.89 | 0.79 | 0.86 | 0.72* | 0.71 |
| now | 0.00 | 0.01 | 0.05 | 0.02 | 0.04 | 0.06 | 0.03 | 0.21 |

(* from rays.json.) Five more on Collins (0.10 to 0.15 %) are cured in the kit, checked house by house, not in the city.
## Needs
A full build: the bridges change (`state.pkl` is made again by itself; with P992_KEEP_STATE=1 the cure of km 3.48 is missing). The list of replaced houses did not change.
## Cost
All 399 fronts, levels 0 to 3 and near parts: 2,680,125 / 706,819 / 152,961 / 132,833 / 1,094,482 triangles before, 2,668,335 / 697,437 / 151,509 / 131,729 / 1,089,792 now. Bridge tile 7,0: +16 triangles. No reads, no draw calls.
## Tests
`test_collins.py` 0 failed (4 new checks), `test_neon.py` 12, 0 failed, `test_deco.py` 0 failed; `all_scripts.sh` 210 scripts, 145 shaders, 0 faults; `steady.gd` 117, 0 failed; `check_assets.py` passed. NOT run: `test_check.py` (needs a whole city here).
Picture: `Handoff/renders/bcollins/open_walls_before_after.jpg` (rays, orange = open).
