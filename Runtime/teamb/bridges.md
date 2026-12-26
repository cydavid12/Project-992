# bridges (fin/bridges)

**Km 8.0 and 26.55, cause.** The r2 pictures were drawn by the city code before `wg_decks.py`: every road piece got its own two parapets, so where pieces join or overlap a parapet stood in the lane. `wg_decks.py` (already on main) cures both places. Shown by building the 127 tiles along the path twice (real roads and laser decks, ground between them approximated):

| points of the path with a wall in the way, of 59,634 | code before `wg_decks.py` | now |
|---|---|---|
| whole 29.8 km | 341 (km 7.80, 8.00, 8.03-8.09, 13.91, 26.52-26.59, 26.61) | 5 (km 24.23, see below) |

**New in this step**
- `wg_walls.py`, run by `wg_check.py` as "wall in the road": anything upright within 1.15 m of the path or 1.0 m of the middle of any lane, whole route. `--test` proves the measuring without a city. The old check looked only at the middle line of the path.
- `wg_decks.py`: no parapet is built in a lane or on the path where both surfaces lie at one height (deck ends had short ones across the lane).
- `wg_ground.py`: the seawall also ends below the pieces between decks (one stood through the road at km 26.61); a raised deck comes back to the ground over the whole chain of decks, no step at a joint (was 1.3 m in the bench at km 13.93).

**Bridges themselves** (`wg_bridge.py`): girders, bearings, pier caps, joints, lamp feet; Brickell Avenue bascule bridge with two leaves, houses, steel grating, gates and lamps, opening rarely (7 % per approach, never in weekday rush hour, `director/bascule.gd`, `core/bridge_show.gd`).

**Cost.** Bridges in 127 tiles, finest level: 118,848 triangles (before `wg_decks.py`) to about 596,000 (most in one tile 58,712). Leaves, gates and lamps: 3 draw calls, about 1,500 triangles, only near a bridge. Not measured on a Mac.

**Tests.** `wg_walls.py --test` 12 of 12. `tests/run.gd` 166 checks, 0 failed (6 parts missing here; run before the last parapet change, which is Python only). Four openings on a made-up road net: no car on an open leaf or over the line.

**Not clean**
- Lanes off the path, about 200 points: worst the I-395 ramps near (-2600, 1075), 79 m from km 8.74, and the 5th Street ramp at km 3.49, 12 m beside the path. Two lanes overlap in the map there at different heights; the check will report them.
- Km 24.23: this deck has no laser heights in my bench and the ground is invented; I take it for a fault of the bench, the real build must show it.
- The Mac's 8 low decks, 24 road ends, 5 steep roads and 3 objects: I do not have their places (`validation.json` was not sent), so they are NOT solved. Road ends lie at the border of the map in my bench.
- `test_check.py` got the new kind of fault but was NOT run (needs a full city).
- Seen while testing: one car stood for ever on nocturne lane 1284, also with the bridge never opening; not looked into.
- Assumed, not measured: places of bridge houses, length of the leaves. The I-395 arches are not built.

- Pictures (`Handoff/renders/bridges/`) come from a bench with stand-in ground, light and textures; not compared with real photos.
- Seen there, not mine, not fixed: painted edge lines run slantwise across the lanes at km 9.0 (yellow and white) and km 8.0 (white).

**The Mac must do:** rebuild the city, send `validation.json`, draw km 8.0 and 26.55.

**Off switch:** `opening_bridges := false` in `world_director.gd`.

Files of others changed: `wg_ground.py`, `wg_tiles.py`, `wg_drive.py`, `wg_check.py`, `wg_state.py`, `test_check.py`, `districts/miami.json`, `pack.gd`, `traffic_sim.gd`, `traffic_sim_next.gd`, `world_director.gd`, `main.gd`, `tests/run.gd`.

READY c2475d3
