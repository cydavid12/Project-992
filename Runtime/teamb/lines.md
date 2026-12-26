READY 1e163c5
# Lines: broken, sunk and covered road paint (branch fin/lines)
**Three causes, measured in the built tiles**
1. *Cut out in the plan (km 2.19, the picture).* Not under the asphalt: there the paint lies 10 mm above it everywhere. `wg_paint.clear()` cut every line within 1.15 m of the set path; the path of 25 December ran 1.04 m from it. Repeated with that path: old rule same 3.5 m hole, new rule both lines whole (`Handoff/renders/lines/km02_19_plan.png`, drawn from the plan). The tile rebuilt at 09:31 with today's path is whole there without this change. Now a grazed line steps aside gently; where the path really crosses, both lines end square.
2. *Covered by the gutter.* The 45 cm gutter pan was flat, up to 15 cm above the road where the road falls to its middle. Its inner edge follows the road now.
3. *Sunk into bridge decks, up to 7 cm.* The paint had only heights at its own corners. It is cut from the deck's own triangles now, for each level.

**Check** `wg_laid.py` (4.5 minutes for both levels on this overloaded machine). Whole drive before, 40 m to each side, in squares of 1 m: level 0 paint sunk 2635, closer than 3 mm 2769, over 2 cm up 674; level 1 2787, 1494, 4460. Asphalt paint away from gutters and decks: none.

Seven rebuilt tiles (km 2.2, 7.7, 8.6, 9.2, 11.5, 12.3, 25.1), before to after:
| | sunk | under 3 mm | over 2 cm |
|---|---|---|---|
| paint, level 0 | 1008 to 127 | 977 to 133 | 248 to 44 |
| paint, level 1 | 746 to 66 | 324 to 13 | 1263 to 46 |
| gutter, level 0 | 1562 to 66 | 2692 to 557 | 424 to 12 |

**Cost:** paint triangles 27153 to 26504 (level 0), 22888 to 22123 (level 1). Deck triangles unchanged. No draw call or texture read added.
**Tests:** `test_lines.py` all good; plan rules "line across a lane" and "line under the car" 0 and 0.

**Left over**
- km 7.64 to 7.70: ground asphalt lies 5 to 15 cm above a deck and hides its lines (38 of the 127 m are at km 7.6).
- Lines missing in the plan, not sunk, unchanged: km 19.10 about 16 m of the double line, km 20.70 about 45 m of edge line at a merge, km 24.50 lines jump 2 m sideways where two map roads meet. Also double lines interrupted for 8 to 13 m at km 14.36, 17.71, 17.75, 18.12, 19.26. Nobody has looked at which of these are junctions.
- Kerb feet more than 6 mm above the road: 331 m; gutter with no road under it: 597 m; warning plates over 3 cm up: 59 m. Tile borders: no step; 10 m where the road ends on one side only.
**Not checked:** no picture from the engine, no Mac, no full rebuild, `wg_check.py` and `wg_drive.py` not run on the new tiles; patches, cracks, slab joints (drawn in the shader) and studs, humps, crosswalks one by one.
**Needs** a new state and new ground tiles, levels 0 and 1. Off switch: none, revert the commits.
