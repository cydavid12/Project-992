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
| classes, walls, windows, balconies, roofs | `wg_buildings.py` |
| textures | `wg_textures.py` |
| tiles and wear maps | `wg_tiles.py` |
| engine pack, viewer | `godot/pack.gd`, `godot/view.gd`, `godot/shaders/` |

**Files for other tracks** in `cache/worldgen/<slug>/`
- `buildings.json`: per building `footprint` (x east, y north), `base`, `roof`, `top`, `storeys`, `ground_storey`, `storey`, `style`, `height_from` (`scan` = measured by laser; `height` source, `floors`, `estimate` = ours, or in a scanned place the map's height that the scan did not confirm), `tile`. The lab's inspector reads the raw map footprints with `python3 Runtime/lab/buildings.py <run> wg-miami`.
  Upper volumes of a house with setbacks are entries of their own, id `<house>#1`, with `part_of`.
- `network.json`: links with height, lanes (`u` right of the line, `dir`), junctions with outline, arms, signal or stop.

**Laser heights:** `districts/<slug>_measured.json` (bridges by OSM way, raised approaches "ramps", causeway "walls") and `Runtime/data/lidar/roofs_<slug>.json.gz`; a place without these files is built as before. Decks over roads keep 5.05 m (checked: 4.9 m) to their underside: thinner girders first, then a longer hump (`Ground.lift`).

**Scenery tiles:** far tiles without roads or ground carry `"scenery": true` in `world.json`. The app must not start the car on them.

**Tile scene:** `ground` and `houses` (one surface per material), one MultiMesh per kind of street furniture (`Runtime/streets/wg_props.py`), and `shared/tile.gd` on the root,
which gives the tile's plants to the one `NatureField` of rt/nature. Levels: 0 to 170 m real openings; 1 to 620 m windows drawn by the facade shader on the same grid; 2 to 1500 m shells; 3 beyond, large houses only.
Budget per tile, level 0: 450,000 triangles, 32 MB. Shared textures: 43 MB once.
**Rooms:** shop windows show twelve rooms of `World/stores.py`, photographed once by `bake_shops.py` and looked up along the view ray, so they shift correctly as the car passes. Homes use an invented room with curtains or blinds.
**Stable:** every random choice comes from `wg_common.rng(place seed, object id, purpose)`.

**Full detail** is built only within one tile of `Runtime/director/paths/<slug>.json`; other tiles start at level 1. Houses listed in `Runtime/facades/replace_<slug>.json` are left out for rt/facades. Any step that re-saves packed tiles must run through `godot/draw.sh`.

**Interrupted build:** `wg_tiles.py miami --resume` keeps the tiles already finished.

## Checks
- `wg_check.py miami [--only x0,y0,x1,y1]`: floating houses, houses on roads or in each other, storey heights, roads that stop, holes, steps at tile borders, inside-out faces, budgets, furniture and plants on the road or in houses, less than 4.9 m under a deck. `test_check.py miami 11,-2` plants faults and expects them to be found.
- `check_lanes.py miami miami-core`: our lanes against the director's (median distance 0.31 m).
- `godot/pack.gd` must not run with `--headless`: that renderer drops the positions of all instances without a word.

## Not done or not checked
- OPEN: bridge decks look browner than the road before them and the parapets too dark (Handoff/renders/worldgen/miami_app_bridge.jpg). Commit 99efa02 says "clean bridge decks": wrong. It gave decks a neutral wear map; the picture barely changed, so the cause is still unknown.
- Lanes after the measured widths: median 0.34 m from the director's, but 14.8 % are over 1 m off; its graph still uses the map's widths.
- Last full check of the set path: 3 slivers of overlapping houses, 17 steep road pieces, 26 roads that stop, 7 tile levels over budget, 4 posts on the road.
- Roads do not yet reach the director's tunnel portals in the north. Scenery flags need a filter in the app's start code.
- Landmarks are ordinary houses. Heights marked `estimate` are guesses. The two Julia Tuttle bridges over open water are not in the scan and keep an estimated shape; the port tunnel is missing.
- No collision data and no texel-density check. Windows are placed on the storey grid by construction, but no check measures them in the finished mesh.
- No people, no parked cars. Night: windows, shops and signs glow at real luminances (nits), but the street lamps throw no light on the road yet. Never run on a Mac; pictures come from a software rasteriser, so nothing is known about speed.
