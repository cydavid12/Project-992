# City factory (rt/worldgen)
Real geodata in, streamed Miami out. Status: **working version, not yet at the standard**; what is missing is listed at the end.
```
Runtime/worldgen/build.sh miami first     # Ocean Drive, Collins, 5th Street; `all` for the causeway and the rest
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
- `buildings.json`: per building `footprint` (x east, y north), `base`, `roof`, `top`, `storeys`, `ground_storey`, `storey`, `style`, `height_from` (`height` source, `floors`, `estimate` = ours), `tile`. The lab's inspector reads the raw map footprints with `python3 Runtime/lab/buildings.py <run> wg-miami`.
- `network.json`: links with height, lanes (`u` right of the line, `dir`), junctions with outline, arms, signal or stop.

**Tile scene:** `ground` and `houses`, one surface per material. Levels: 0 to 170 m real openings; 1 to 620 m windows drawn by the facade shader on the same grid; 2 to 1500 m shells; 3 beyond, large houses only.
Budget per tile, level 0: 350,000 triangles and 30 MB. Shared textures: 35 MB once.
**Stable:** every random choice comes from `wg_common.rng(place seed, object id, purpose)`.

## Not done or not checked
- Trees, street furniture, lamps, signals: not placed yet. Roads are this track's own simple version; `Runtime/streets` is not wired in yet.
- Landmarks are ordinary houses. Heights with `estimate` are guesses. The rise of the causeway bridge (9 m) is an estimate.
- No collision data, no automatic validation report yet. Never run on a Mac; pictures come from a software rasteriser.
