# Hand-finished fronts (rt/facades)
Ocean Drive, South Beach: 49 front buildings on the hotel side of the set path, 15th to 5th Street; twelve around 7th to 8th Street are specified by hand, the others are drawn from the kit by building id (`places/miami.py: auto`) (footprint, height and place from the map; storeys, massing and colour from the
reference photographs, which are looked at only). Names and signs are invented. Status: **working, shown, not yet beside a photograph** (see the end).

```
Runtime/facades/install.sh miami            # build.py (meshes, sign sheet) + godot/pack.gd (scenes into worldgen's packed tiles); run after worldgen's pack
Runtime/facades/view.sh miami 8b2f /abs/out_  [time]      # pictures: drive, across, foot, night, night_across (SHOTS="drive night" picks); night in its own run
```
Needs worldgen's build of the place, and for the cafe furniture these scans (`/opt/scanpy/bin/python Runtime/scans/build.py make ...`):
`ph_cafe_set chair_wood planter_flowers planter_urn planter_hexagon_double plant_red cactus_tree board_aframe bin_metal_can palm_coconut_tall palm_date`. A missing scan is left out with a warning.

## Hook with worldgen
- `Runtime/facades/replace_<slug>.json`: `{"schema": "p992.facades/1", "skip": [building ids]}`. Worldgen leaves these houses out of its tiles
  (the change is `worldgen_hook.patch`, three lines in `wg_tiles.py`; asked of rt/worldgen, not yet in main) and calls `install.sh <slug>` after its pack.
- `pack.gd` writes `user://worlds/<slug>/facades/` (materials `m_*.res`, shaders, sign sheet, `<id>_lod0..3.scn`, scanned objects `o_*.scn`) and adds each building
  as child `fx_<id8>` to `tile_x_y_lod0..3.scn` (same four distances as worldgen), with its bytes in `world.json` (`lods[].fx`). Safe to run again.

## How a front is made
- `fx/mesh.py`: geometry on the building's outline (s along the wall, h up, d out), rounded corners included; `fx/parts.py`: wall sheets with real openings and
  reveals, steel windows, portholes, doors, eyebrows, bands, ribs, air conditioners, pipes, rails; `fx/street.py`: porch, terrazzo steps, awnings, umbrellas,
  hedges, planters, tables, chairs, menu stands, lettering, lamps. `places/deco.py` is the hotel kit, `places/<slug>.py` one dictionary per building.
- Levels: 0 everything; 1 without window frames, glazing bars, furniture, small fittings, and with wall sheets joined; 2 and 3 walls with flush glass, ledges,
  canvas, signs. Triangles per building (levels 0 to 3): 11,200 to 31,200 / 5,400 to 15,500 / 2,400 to 8,000 / 1,600 to 5,900. Scanned objects only in
  level 0 (the palms also in level 1), with their own distances.
- Budget (worldgen: 350,000 triangles and 30 MB per tile at level 0), generated + ours, without the scanned objects:
  tile 11,-1: level 0 227412 + 155778 triangles, 34 MB (ours 14); level 1 26542 + 80916 triangles, 9 MB (ours 7); level 2 17732 + 36908 triangles, 4 MB (ours 3); level 3 14729 + 23452 triangles, 3 MB (ours 2)
  tile 11,0: level 0 236942 + 52906 triangles, 25 MB (ours 5); level 1 29811 + 29392 triangles, 5 MB (ours 3); level 2 21245 + 12016 triangles, 2 MB (ours 1); level 3 16212 + 8426 triangles, 2 MB (ours 1)
  Level 0 of tile 11,-1 (nine fronts in one tile) is over both budgets; the megabytes are an estimate for meshes at 56 bytes a vertex (the engine packs them smaller), scan textures not counted.
- Materials (shared, `godot/shaders/`): `stucco` (worldgen's scanned plaster and grime; paint fade, patches, cracks, streaks under every edge, rust under metal,
  algae at the foot, dirt on ledges), `window` (rooms drawn in the shader: curtains, blinds, lamps, shops; street reflected; some lit at night),
  `solid`, `terrazzo`, `cloth`, `leaf`, `neon`, `glow`, `lamp`. Vertex colour carries the paint; no texture per building.
- Per building (instance values, slots 0 to 2): `flood` colour of the night light, `flood_geo` lamp height, spacing, reach, `cover` porch roof (shade under it).
- Night is in cd/m2 (project uses physical light units; night exposure puts white near 14): stucco pools 9, windows up to 9, neon 70, lamps 160.
  The flood stays on the street front and reaches the pavement and the parking lane by two added sheets; the carriageway gets nothing.

## Since the first version
- Level 0 is two meshes per building: `b` (walls, ledges, canvas, signs) and `near` (frames, glazing bars, furniture, bulbs, rails), drawn only within 85 m.
  Per tile at level 0: at most 133,000 triangles always, up to 108,000 more near the car. The table above is from before this split.
- Ground floors: round posts, square posts, heavy piers, cantilevered canopy, open terrace. Night: `flood_mode` wash, neon or dark; the ground floors light the street.
- `install.sh` must draw (not `--headless`): it takes `GODOT` or worldgen's `draw.sh`. Scan colour comes from the PNG (KTX2 is decoded twice).
- Worldgen's check after the build with all tracks: tile_11_-3 and tile_12_-5 are over its 32 MB limit at level 0 (`cache/worldgen/miami/validation.json`).

- Mediterranean variant (`style="med"`): arcade of shallow arches on piers, blind arches over the windows, tile eave on brackets, no eyebrows or stripes.
- Contact shade (`shade` material, multiplies the ground) under umbrellas, planters, tables and awnings; one soft light pool per ground floor at night; neon is one-sided.

- Collins Avenue (`places/mimo.py`): `mimo_slab` (mid-century hotel: ribbon windows, stacked balconies with coloured panels or an egg-crate front, name pylon, angular
  canopy on thin legs, glass shops, roof sign) and `shop_row` (glass fronts, sign bands, awnings, stepped parapets). A spec may name its `street`; `auto()` gets
  `street_of(name)`. Now 97 fronts: Ocean Drive 15th to South Pointe, Collins 15th to about 26th Street (the end of the district's map data), both sides.
- The sign sheet is 4096 x 2048, two channels, compressed.
- Known faults: where the ground rises along a front (bridge approach on Collins) the base stays level and the pavement cuts into the ground floor; the 28 Collins
  fronts follow the map's size only; worldgen's `build.sh miami all` stops with exit 1 if `build.py` fails, so run `build.py` first after changing lettering.

## Not done, not checked
- No people and no parked cars: not this track's (each hotel has its own one to three scanned palms, the city's rows are worldgen's), and the main reason the pictures still read as computer-made. The generated pavement is wider than
  the real one (kerb about 10 m from the wall instead of 6 to 7).
- The 37 kit-drawn fronts follow the map's size and height only; their storeys, colour and ornament are not taken from photographs. Towers over seven storeys are still worldgen's. Rear walls have no windows. Shop goods exist only in the window shader.
- Seen through the app's project, light rig and tile scenes (`shot.gd`), not in the app's own drive: the director's road graph cannot be built here (`netconvert` missing).
- Lettering uses the open fonts that `World/stores_tex.py` fetches (SIL OFL, Google Fonts), only as pixels in the sign sheet; they have no row in `Runtime/ASSETS.csv` yet.
- Never run on a Mac. Pictures here come from a software rasteriser with the light rig's cheap level (`P992_LIGHT=test`); the full preset fails in `shot.gd`.
- Not scored by the lab.
