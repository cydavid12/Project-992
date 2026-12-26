# Hand-finished fronts (rt/facades)
Ocean Drive, South Beach: 49 front buildings on the hotel side of the set path, 15th to 5th Street; twelve around 7th to 8th Street are specified by hand, the others are drawn from the kit by building id (`places/miami.py: auto`) (footprint, height and place from the map; storeys, massing and colour from the
reference photographs, which are looked at only). Names and signs are invented. Status: **working, shown, one view set beside a photograph** (see the end).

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
  `solid`, `terrazzo`, `cloth`, `leaf`, `neon`, `glow`, `lamp`, `bulb` (string lights: a point with a halo turned to the camera, night only). Vertex colour carries the paint; no texture per building.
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
- The sign sheet is 4096 px wide and grows downwards with the lettering (`fx/street.py: Signs`, shelves; same texels per metre), in steps of 512 rows up to 8192; V is stored against
  8192 and `neon` scales it (`v_scale`, set by `pack.gd` from the sheet's height). Now 2560 rows for 98 fronts (199 pieces); `build.py` prints fronts, sheet size and limit.
- Known faults: where the ground rises along a front (bridge approach on Collins) the base stays level and the pavement cuts into the ground floor; the 28 Collins
  fronts follow the map's size only; worldgen's `build.sh miami all` stops with exit 1 if `build.py` fails, so run `build.py` first after changing lettering.

## Dusk faults of 25 December (Ocean Drive south of 12th Street heading south, 21 March 18:55 local)
- Pictures: `Handoff/renders/runtime/facades/dusk_12th.jpg` is the full picture (2560x1440, ultra, scale 1, 48 frames, full light, 88 minutes) of the state of commit f8ef678: kerb, pools,
  windows and signs as now, but the bulbs still circle 0.3 m wide of the leaning trunk and show double (bead beside point). `dusk_12th_cheap_test_shot.jpg` is a working picture
  (test light, 6 frames, not a review picture) of the present state: bulbs on the trunk, single points. The full picture of the present state was stopped half way (stop order) and is owed.
- String lights (palms, awning edges, under umbrellas): `fx/street.py: bulb`, a grey 9 mm bead by day and at night a warm round point with a soft halo (`bulb` shader, never under
  two pixels, dims instead); 30 per palm instead of 70. There is no wire. Before: white boxes at 56 cd/m2.
- Pavement light: `pavement_light` is one soft pool per hotel (strongest in the middle, nothing at its rim), in the flood colour only for `flood_mode` wash, ending 0.4 m before the kerb;
  the warm ground-floor pool ends 0.9 m before it (weak for dark fronts). Nothing lies on the kerb, the gutter or the parking lane any more. Collins: a band from the wall, gone before the kerb.
- `build.py` deletes fronts of an earlier build that the map no longer has, and `pack.gd` clears tiles that hold only such fronts.
- Windows at dusk checked in the picture: some panes lit warm, the others dark, no regular pattern; shader unchanged.
- Known faults: with worldgen as merged from main on 25 December (laser-scan heights, houses split into parts `#1`, `#2`) `buildings.json` changes: `auto()` then draws 103 fronts instead of 98
  (tested, no error, sheet 2560 rows) and 13 hand specifications meet other heights or a part of the house (HALCYON 15.0 -> 9.5 m, ALCIONA 31 -> 16 m plus two parts). The specs and
  `replace_miami.json` are still those of the 98-front state; they need a pass against the new map before worldgen is rebuilt. The picture was made in the 98-front world.
  18:40 local is before the lamps come on in the light rig (they follow the sky's brightness), so the picture is at 18:55.

## Beside a photograph (25 December): Ocean Drive at 12th Street, by day, heading south
- One view (`Handoff/renders/calibration/facades_12th_before.jpg`, `_after.jpg`: 2560x1440, preset ultra, scale 1, 48 frames, full light preset, 66 minutes each on the software
  renderer) beside a Mapillary panorama of the spot cut to the same view (kept outside the repo). Checks: `Runtime/reference/reports/2026-12-25_facades_12th_*.json`.
- Changed after it: (1) the nine-storey block south of the corner is ours now (`mimo_slab` with `side_front=True`: the wall on the side street gets ribbon windows, ledges
  and shops) and the near front is white streamline (`places/miami.py: OVER`, changes to a kit-drawn front by id); (2) `cafe=dict(rows=2, ...)`: `fx/street.py: cafe_rows`,
  square umbrellas edge to edge from the porch to the kerb with the tables below, porch shade deeper (0.8), unlit bulbs grey by day; (3) `window`: upper floors mirror
  the sky (the far skyline sinks with the window's height), rooms darker by day, fewer panes fully behind blinds.
- Working pictures: `P992_LIGHT=test`, 1280x720, 6 frames take 2.5 minutes; never shown.

## Not done, not checked
- No people and no parked cars: not this track's (each hotel has its own one to three scanned palms, the city's rows are worldgen's), and the main reason the pictures still read as computer-made. The generated pavement is wider than
  the real one (kerb about 10 m from the wall instead of 6 to 7).
- The 37 kit-drawn fronts follow the map's size and height only; their storeys, colour and ornament are not taken from photographs. Towers over seven storeys are still worldgen's. Rear walls have no windows. Shop goods exist only in the window shader.
- Seen through the app's project, light rig and tile scenes (`shot.gd`), not in the app's own drive: the director's road graph cannot be built here (`netconvert` missing).
- Lettering uses the open fonts that `World/stores_tex.py` fetches (SIL OFL, Google Fonts), only as pixels in the sign sheet; they have no row in `Runtime/ASSETS.csv` yet.
- Never run on a Mac. Pictures here come from a software rasteriser; the full light preset works in `shot.gd` when `P992_LIGHT` is unset (set but empty breaks the rig).
- Not scored by the lab.

## Mid-Beach: 41st Street, Indian Creek Drive, Collins Avenue (km 24.3 to 29.7)
- `places/collins.py`: `auto()` picks the houses beside the drive (seen list, nearer than 60 m) and their style by street, height and size; `behind()` gives every other seen house of the island to the tower kit
  (families `court` for low flats, `slab` for the resort block, and the old condominiums), all of one 256 m tile in one mesh a material (`Group`; key `also` in a spec: houses that share the mesh of the first and leave the city with it).
  `twins()`: a volume the scan saw on a podium although the map has it as a house of its own is not built twice.
- `fx/coast.py`: the kit on the true outline. Faces `ribbon balcony cells gallery punched curtain framed screen blades`, ground floors `shops lobby flats garage`, `crest` (step, tower with upright letters, fin, band).
  Sides that bend less than 24 degrees at a time are one side. A part tagged `(0, 0.5)` belongs to level 0 only and is not one of the near parts.
- `build.py miami --list` writes only `replace_miami.json`. `bench/real.py` builds this stretch alone from the real outlines; `bench/test_collins.py` tests its rules without a built city.
