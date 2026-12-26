# Far skyline
Miami only: 599 towers over 35 m within 9 km of the drive, the low houses and the trees before them. Loaded once, kept for the whole drive. Off: `--no-skyline`; profile switch `skyline`.

`tools/plug_in.sh` copies `skyline.gd`, `facade.gdshader`, `pack.bin`, `meta.json` to `res://skyline`; `main.gd` loads it from there and calls `skyline.follow(origin, tiles.loaded, delta)` each frame. `tools/package_mac.sh` stops when it is missing.

**Who draws a tower.** worldgen's two far levels (beyond 600 m) leave out every house whose middle lies in one of our outlines and mark the level `far_towers` in `world.json`. While a tile shows such a level, our tower stays; at the near level it draws back inside the real house within 0.35 s and is gone. An older world has no mark: there every loaded tile hides our towers, as before.

| file | what |
| --- | --- |
| `build.py` | map outlines + laser roofs -> `towers.json.gz` (`--fetch` needs the map server) |
| `towers.json.gz` | outlines, heights, parts, plant on the roofs: what was measured |
| `model.py` | shapes, facade pictures, lit rooms, shade -> `pack.bin`, `meta.json`; 10 s, no network |
| `facade.gdshader`, `skyline.gd` | the material; loading, handover, `prove()` |
| `check.gd`, `shot.gd` | headless check; stills and the shimmer count |

**Real:** place, outline, height (216 roofs scanned, the rest from the map). **Ours:** facade type and paint by lot, garage under a tower where the outline is a whole lot, crowns, plant, masts, the hand shapes, all 935 low houses and the trees between them.

**Pack** (`SKY2`, little endian, body deflated): per mesh positions, normals, UV in metres, CUSTOM0 (picture + 16 x light wash, seed, tile, height of the top or candela), CUSTOM1/2 (eight horizon angles from north clockwise: houses shade each other and the sky without a shadow map); two picture arrays with levels made from linear light; one record per tower.
Pictures: 0 curtain wall, 1 fins, 2 slabs, 3 balcony stacks, 4 render, 5 waving slabs, 6 bands, 7 stone grid, 8 garage, 9 plant, 10 white, 11 leaves; 14 light and 15 mast are cards at least a pixel wide.

**Cost:** 5 draws, about 82,000 triangles, one texture read by day and two after dark (before: 1, plus the hide map, plus a `discard`), no pass, no shadow map, about 15 MB. No haze here: the air of the light rig lies over it.

Outlines © OpenStreetMap contributors, ODbL 1.0; heights USGS 3DEP and NOAA. No names, no logos.
