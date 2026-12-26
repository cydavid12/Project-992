# City factory (rt/worldgen)
Real geodata in, streamed Miami out. Status: **working version, not yet at the standard; no independent reviewer has scored it**; what is missing is listed at the end.
```
Runtime/worldgen/build.sh miami first     # Ocean Drive, Collins, 5th Street; `all` = everything seen from the set path, about 25 minutes
Runtime/app/tools/play.sh 1280x832 -- --world=miami --shot=/abs/a.png --time=10:00
```
Built tiles are never committed (contract): run the script. It fetches geodata and scans once, writes `cache/worldgen/<slug>/`, and packs into `user://worlds/<slug>/`
(linked to `cache/worlds/`). Files name their materials by full path, so a pack for another place, such as `res://world`, needs its own run of `godot/pack.gd` with that folder.

**Frame:** x east, y north, z up from `districts/<slug>.json: origin`; Godot = (x, z, -y). Miami origin 25.776693, -80.161792, the same as `World/geo.py` place `miami` and the director.

| Step | File |
|---|---|
| geodata | `wg_import.py` -> `cache/geo/<geo_slug>/`, read with `geo.Place("wg-miami")` |
| roads: links, lanes, junctions, arms, control | `wg_net.py` |
| heights, ground classes, kerbs, paint, bridges, sea walls | `wg_ground.py` |
| bridge decks: one surface per group of joined decks, parapets only on its real edges | `wg_decks.py` (places with laser measurements) |
| what hangs on a deck: girders, bearings, pier caps, lamps, bascule leaves and houses | `wg_bridge.py` (called by `wg_decks.py`; bascule bridges in `districts/<slug>.json`) |
| elevated railways, the coast railway's rails and crossings | `wg_rail.py` (layout kept in `districts/rail_<slug>.json`; tiles in the nodes `bridges` and `ground`) |
| classes, walls, windows, balconies, roofs | `wg_buildings.py` |
| plants: rt/nature's placement, completed and cleaned | `wg_nature.py` (`wg_plants.py` only for places with their own tree data) |
| visibility list | `wg_seen.py` |
| textures | `wg_textures.py` |
| tiles and wear maps | `wg_tiles.py` |
| engine pack, viewer | `godot/pack.gd`, `godot/view.gd`, `godot/shaders/` |

**Files for other tracks** in `cache/worldgen/<slug>/`
- `buildings.json`: per building `footprint` (x east, y north), `base`, `roof`, `top`, `storeys`, `ground_storey`, `storey`, `style`, `height_from` (`scan` = measured by laser; `height` source, `floors`, `estimate` = ours, or in a scanned place the map's height that the scan did not confirm), `tile`. The lab's inspector reads the raw map footprints with `python3 Runtime/lab/buildings.py <run> wg-miami`.
  Upper volumes of a house with setbacks are entries of their own, id `<house>#1`, with `part_of`.
- `network.json`: links with height, lanes (`u` right of the line, `dir`), junctions with outline, arms, signal or stop.

**Laser heights:** `districts/<slug>_measured.json` (bridges by OSM way, raised approaches "ramps", causeway "walls") and `Runtime/data/lidar/roofs_<slug>.json.gz`; a place without these files is built as before. Decks over roads keep 5.05 m (checked: 4.9 m) to their underside: thinner girders first, then a longer hump (`Ground.lift`).

**Which network:** `network_md5` in `tiles.json` and `world.json` is the MD5 of the `network.json` the tiles were built from; a road graph belongs to a world only when it was built from the same file. "mixed" = tiles of different networks (partial build).

**Scenery tiles:** far tiles without roads or ground carry `"scenery": true` in `world.json`. The app must not start the car on them.

**Tile scene:** `ground` and `houses` (one surface per material), one MultiMesh per kind of street furniture (`Runtime/streets/wg_props.py`). Plants are not in the tiles: the app's `nature_world.gd` loads `cache/worlds/<slug>/nature`
(only places with their own tree data still carry them, through `shared/tile.gd`). Levels: 0 to 170 m real openings; 1 to 620 m windows drawn by the facade shader on the same grid; 2 to 1500 m shells; 3 beyond, large houses only.
Budget per tile, level 0: 450,000 triangles, 32 MB. Shared textures: 43 MB once.
**Rooms:** shop windows show twelve rooms of `World/stores.py`, photographed once by `bake_shops.py` and looked up along the view ray, so they shift correctly as the car passes. Homes use an invented room with curtains or blinds.
**Stable:** every random choice comes from `wg_common.rng(place seed, object id, purpose)`.

**Full detail** is built only within one tile of `Runtime/director/paths/<slug>.json`; other tiles start at level 1. Houses listed in `Runtime/facades/replace_<slug>.json` are left out for rt/facades. Any step that re-saves packed tiles must run through `godot/draw.sh`.

**Interrupted build:** `wg_tiles.py miami --resume` keeps the tiles already finished.

## Visibility list
`seen_<slug>.json`, made by `python3 Runtime/worldgen/wg_seen.py <slug>` (needs numba and embreex): what the chase camera sees along the set path (every 10 m, every 3 m in turns, from four places round the eye of the chase camera, 54 degrees, 16:10; 10.5 degrees more around the picture count as seen without a share). Walls, roofs, ground and bridge decks hide things; plants, furniture, railings and cars do not. Road heights come from the factory's decks and ground.
- `row`: the six numbers used everywhere below: largest share of one picture (1/100000), sum over all samples (1/1000 pictures), nearest and farthest metres, first and last route km.
- `houses`: `{house id: {"0": row, "3": row, "roof": row, "top": metres}}`. The number is the side: edge k of `footprint` in `buildings.json` (corner k to k+1). `top`: nearest distance from which things on the roof show. A house or side that is missing is never seen.
- `tiles`: `{"x_y": {"ground"|"deck": {"cells": 16 rows of 4 hex digits, "seen": row}}}`, 16 m cells, first row = smallest z, highest bit = smallest x. Shares of a tile add its cells' largest shares.
- `plants`: `{"x_y": [seen, never seen, largest share, summed share, nearest m, first km, last km]}`; each plant: `cache/worldgen/<slug>/seen_plants.npz`, same order as `plants.json`. Shares are crown rectangles that nothing solid hides: an upper bound.
- `--look 5,420` draws what the rays hit at sample n (km n/100).

**Use:** houses never seen are left out, except plain closed blocks beside the drive for their shadow; unseen sides are one closed wall; sides under 0.04 % of the picture or never nearer than 190 m get drawn windows, under 0.01 % or beyond 700 m the shell. Ground, decks and furniture only in seen cells plus one cell around. Under all land lies a coarse `bed` (node of its own, 32 m squares, 0.55 m under the lowest ground nearby, no shadow), so an open cell or a house that a level leaves out never shows the sea. Upper volumes are built when any part of their house is. A wall that a neighbour hides is one closed quad, not a hole. Run `SEEN=1 build.sh <slug> all` after a change of path, roads or houses.

`districts/trees_miami.json.gz` holds the trees rt/nature found in the laser scan (`trees_lidar.py`); `build.sh` puts them where place.py looks.

**Does it hold together?** `wg_rays.py <slug>` asks the built files, not the plan: rays from the camera's true places along the lap, at the levels the app shows; holes, houses in the air, open walls, things in front of the lens. `--stand`: furniture, plants, parked cars and walkers against the drawn ground. `--look <km,..>`: pictures. `wg_settle.py` (run by `wg_clear.py`) sets everything down on the built ground.

**Lane direction and wear:** `UV2` of `asphalt` and `road_concrete` is the lane's direction as a unit vector in engine axes (x, z), without a sense (the corners of one triangle agree). The wear map has 0.25 m per pixel where the tile comes within 15 m of the path, else 0.5 m; channels unchanged.

**Water views:** `water_views` of the district (route km, reach in metres): no plant over 0.8 m between road and water on the driver's right.

## Railways
`wg_rail.py <slug> layout` finds tracks, heights, columns, halls and masts anew (needed after a change of path, roads or houses; about two minutes), `wg_rail.py <slug> check` tests them and stops `build.sh`: no foot in a lane, on the drive or in a house, 5 m of air over every road, a guideway below every train line, no span without a column.
Trains read `Runtime/director/paths/<slug>.guideway.json` (lines with heights and stops) and `<slug>.rails.json` (street level, heights, masts). Masts need the lanes of the road graph: `Runtime/director/tests/rail_dump.gd`, then `P992_GATES=<its file> wg_rail.py <slug> layout`. Without the variable the masts stay as they are.

## Checks
- `wg_check.py miami [--only x0,y0,x1,y1]`: floating houses, houses on roads or in each other, storey heights, roads that stop, holes, steps at tile borders, inside-out faces, budgets, furniture and plants on the road or in houses, less than 4.9 m under a deck. `test_check.py miami 11,-2` plants faults and expects them to be found.
- `wg_drive.py` (run by `wg_check.py`; alone: `wg_drive.py miami 7.9 8.1` prints a table): the set path every half metre in the built tiles: hole, step over 4 cm, path more than 12 cm off the surface, a surface that is no road, a parapet across the path, an open edge without a parapet beside a deck. `test_check.py miami 6,1` plants each of these on a bridge.
- `wg_walls.py` (run by `wg_check.py` as "wall in the road"; alone: `wg_walls.py miami`, self-proof without a city: `wg_walls.py --test`): anything upright from 0.25 to 2 m above the road within 1.15 m of the set path or 1.0 m of the middle of any lane.
- `wg_laid.py miami [--km 2.0 2.5] [--lod 0 1] [--list]`: what lies on the road in the built tiles, measured inside the triangles too: paint and gutters sunk, closer than 3 mm or more than 2 cm up, warning plates, kerb feet, tile borders, one of two centre lines missing. Not run by `wg_check.py`. Self-proof with the rules of `wg_paint.py`: `test_lines.py`.
- `wg_clear.py miami`: nothing solid within 1.4 m of the Porsche's path, no trunk or furniture in a driving lane, no branch under 2.6 m. It turns, moves (2 m at most) or drops offenders before the pack; `build.sh` stops when something is left on the path. `--check` only looks, `--test` plants faults. Not covered: rt/facades' fronts, parked cars. When the roads change, `build.sh` places the plants again (`plants.for`).
- `check_lanes.py miami miami-core`: our lanes against the director's (median distance 0.31 m).
- `godot/pack.gd` must not run with `--headless`: that renderer drops the positions of all instances without a word.

## Not done or not checked
- Lanes after the measured widths: median 0.34 m from the director's, but 14.8 % are over 1 m off; its graph still uses the map's widths.
- Full check of 25 December, 640 tiles: 3 slivers of overlapping houses, 5 steep road pieces, 24 roads that stop, 2 tiles with 7 and 35 m2 of double ground, 7 decks with 4.70 to 4.90 m instead of 4.9 m, 4 posts on the road; no tile over budget.
- Roads do not yet reach the director's tunnel portals in the north. Scenery flags need a filter in the app's start code.
- Landmarks are ordinary houses. Heights marked `estimate` are guesses. The two Julia Tuttle bridges over open water are not in the scan and keep an estimated shape; the port tunnel is missing.
- No collision data and no texel-density check. Windows are placed on the storey grid by construction, but no check measures them in the finished mesh.
- No people, no parked cars. Night: windows, shops and signs glow at real luminances (nits), but the street lamps throw no light on the road yet. Never run on a Mac; pictures come from a software rasteriser, so nothing is known about speed.
- **Set path:** `Ground.drive_room` cuts corners and medians back where the path of the director needs the room (1.6 m to either side), `Ground.level` keeps the causeway level across. Both are part of `state.pkl`, which is rebuilt when the path file changes.
- **Brown roads:** a road material that asks for a scan missing in `Runtime/streets/gen` silently shows the last one (brown concrete). `build.sh` now renews old scans; `pack.gd` reports it.
