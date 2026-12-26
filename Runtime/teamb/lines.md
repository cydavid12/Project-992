READY f6c4e19
**Correction 10:19 UTC: what is below is right for km 2.19 only. The check of the whole drive finds sunk paint elsewhere (level 0: 2748 m, most at km 7.7, 8.6, 9.2, 12.3, 25.1). Second hand-in follows; f6c4e19 can be merged as it is.**
# Lines: centre lines with a piece missing (branch fin/lines)
**Cause at km 2.19: the line was not under the asphalt, it was cut out in the plan.** In the tile of the picture the paint lies 10 mm above the road everywhere and is cut from the same 8 m lattice as the road. `wg_paint.clear()` cut away every edge or centre line within 1.15 m of the set path; the path of 25 December ran 1.04 m from the nearer yellow line, so 3.5 m of that line went, with slanting ends. Repeated with that path: old rule same hole, new rule both lines whole. The tile built at 09:31 with today's path is whole there even without this change.
**Cure** (`Runtime/worldgen/wg_paint.py`): a line the path only grazes (less than 0.6 m too near) moves aside gently over 24 m to each side; where the path really crosses, both lines of a pair end square at the same place.
**Gutter** (`wg_ground.py`): its inner edge follows the road's cross fall. Closer than 3 mm to the asphalt, km 2.0 to 2.5, one tile: 165 m before, 11 m after; none was sunk.
**Checks:** `wg_laid.py` (built tiles), `test_lines.py` (all good). `wg_check` rules on the new plan: line across a lane 0, line under the car 0.
**Cost:** paint triangles of three tiles 1440 to 1440, 5282 to 5276, 2798 to 2764. No draw call, no texture read. About 10 s more per ground build.
**Needs:** the state and the ground tiles have to be built again for this to show.
