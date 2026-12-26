# buildings-collins (branch fin/bcollins)
READY 6a23f23, part 1: nothing in the roads, closed walls. Part 2 (Collins houses) follows below it.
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
