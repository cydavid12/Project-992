# Miami: open work, ready to pick up cold
Paused 25 December 2026. Nothing below has been started. Read `CLAUDE.md`, then `API.md` here. Only the set drive counts (`Runtime/director/paths/miami.json`, 29.8 km, closed loop): what its camera never sees is not built.

**Set up (once per machine)**
1. `pip install numba embreex` (for the visibility list). Godot 4.8. Then `Runtime/nature/build_all.sh`, and rt/streets built.
2. `P992_MATS=1 Runtime/worldgen/build.sh miami all`: about 35 minutes with full caches, up to 40 more for the first plant placement. An empty cache was never tried.
3. A few tiles only: `python3 Runtime/worldgen/wg_tiles.py miami --only=x0,y0,x1,y1`, then `Runtime/worldgen/tools/pack_miami.sh`. Tile = 256 m, `x = floor(X/256)`, `y = floor(Z/256)` in Godot metres.
4. Picture in the app: `Runtime/worldgen/tools/shot.sh name x,z HH:MM` writes `/tmp/z_name.png`. Same spot beside a photograph: `Runtime/lab/same_spot.py`.

**State of the last full build** (2d4f723, 640 tiles, pictures `Handoff/renders/worldgen/miami_final_six.jpg`): bridges, lanes of 25 December and the clear path are in. Million triangles, `ultra`, 960x624: Ocean Drive km 0.6 2.49, MacArthur km 4.6 1.09, km 8.0 0.87, Biscayne km 9.6 1.37, Brickell km 11.7 2.91, Julia Tuttle km 22.8 2.59. The first two and Brickell are not the exact spots measured before.

**Traps**
- A Godot step that saves tiles must run through `godot/draw.sh`, never `--headless`: that saves every instance without its position and says nothing.
- `Runtime/director`, `streets`, `facades`, `nature`, `venue` and `app` belong to other tracks. Street-level photographs never go into git; the repo is public.
- After a change of path, roads or house shapes: `SEEN=1 build.sh miami all`.
- Finish with `wg_check.py miami`, and `test_check.py miami 11,-2` when a check changed. Faults known on 25 December are listed at the end of `API.md`; no new ones may appear.

## 1. House cells and plain shadow bodies (speed)
**Why:** each tile's houses are one mesh, up to 298,000 triangles, so nothing in it can be left out. Houses are 1.68 of 2.66 million shadow triangles by day (counted by rt/runtime).
**Do**
- In `wg_tiles.py: tile()` split `houses` into cells of about 64 m by the house's centre, a whole house in one cell; `godot/pack.gd: _tile()` then makes one MeshInstance3D per cell (names `houses_0` ...). Search for every reader of the node name `houses` first (app, facades install, checks).
- Give each cell a shadow body from the same footprints: outer walls and roof only, no window parts, slightly inside the visible wall so it cannot shade it. Set it to `SHADOW_CASTING_SETTING_SHADOWS_ONLY`, and the visible cell to `OFF`.
- Balconies and deep canopies throw visible shadows on the street: keep them in the body.
**Measure before and after, same views:** triangles (picture and shadow) AND draw calls, in Brickell and on Julia Tuttle km 22.8. On commit 4d645ca, before lighter plants: Ocean Drive 5.16, Brickell 7.86, Tuttle km 20.4 5.71, km 22.8 8.11 million, `ultra`, 960x624. Plants fill the last three pictures; their share was not measured, so measure by part first.
**Done when:** 3 million or less per view including shadows, or a table by part showing which track holds the rest; draw calls reported; no light leaks at the foot of walls in a low-sun picture.

## 2. Landmarks, km 8.8 to 10 (Biscayne Boulevard)
**Why:** these are ordinary houses today, and people know this stretch.

| Building | Route | Godot x, z |
|---|---|---|
| One Thousand Museum | km 9.18, right, 21 m | -2799, -843 |
| Kaseya Center | km 9.56, left, 244 m | -2528, -522 |
| Freedom Tower | km 9.64, right, 28 m | -2769, -378 |

From the pictures of this stretch also: a slanted glass block and a low stone hall with gates. Find their names from photographs and the map before modelling.
**Do**
- Model each from its real proportions: measured heights in `Runtime/data/lidar/`, footprints in `cache/worldgen/miami/buildings.json`, photographs for reference only. No protected logos or lettering.
- Three levels by distance. Place them through `<world>/miami/landmarks.json` in the format in `Runtime/venue/API.md`, and leave out the ordinary house there (the way `Runtime/facades/replace_miami.json` does it).
- `Runtime/venue` has 17 landmark models, none placed. From their names none is one of these buildings: do not pass one off as the Freedom Tower. rt/venue owns the loader.
**Done when:** each is recognised beside a photograph from the same spot, day and night, and `wg_check` finds no overlap with neighbours.

## 3. Skyline from the MacArthur Causeway
**Why:** it is the best-known view of the drive. At km 3.95 downtown is missing, because the app loads only 2.6 km even on `ultra`; the tiles contain it (`Handoff/renders/worldgen/seen_water.jpg`). The coordinator has asked rt/runtime to load the far tiles; check that first. At km 8.0 pale towers show a white, noisy grid (`seen_macW.jpg`).
**Do**
- Noise first: the facade shader (`godot/shaders/roomfn.inc` and the level 1 and 2 materials) should fade its window grid to an average colour, roughness and glow before a window gets smaller than about two pixels. Check in motion, not only in a still.
- Then the towers that `seen_miami.json` says the camera sees from km 3.5 to 8.8, largest share first: real glass colours, window grids, setbacks (upper volumes `<id>#1` from the scan already exist), crowns, roof machinery, aviation lights.
- Night: lit windows vary by floor and use, crowns lit. Values are nits; keep the clamp on EMISSION. Initialise every `out` variable: an unset one turned windows green on Metal.
**Done when:** the outline matches a photograph from km 3.95 and km 8.0, the grid does not shimmer while driving, and the triangle goal of item 1 still holds.

## 4. Smaller faults, not started
- A dark band across road, grass and walls at km 6.5 and 24.6; suspected: the step between two shadow ranges at 110 m (rt/light), untested. The sand-coloured mounds at km 26.4 are probably gone with the old parapets; no picture was taken.
- Parapet open at km 25.72, 21.6 m left of the path. Eight decks with 4.70 to 4.90 m instead of 4.9 m. `wg_check` lists 9 objects on the road that `wg_clear.py` does not (probably service roads and turning areas, not looked into).
- Ocean Drive, south end: a plain slab where stepped Art Deco hotels and trees stand.
- MacArthur: photographs show a wide grass strip, hedge, steel rail and ships behind it; ours has walls close by.
- 21 houses began 0.1 to 1.6 m above ground: `wg_buildings.lifted` now sets what the map lifts less than 2 m on the ground, and `wg_check.py` reports the rest. Proven with planted values (`test_route.py`), not yet on a built city.
- Whole lap by kilometre, seen and from data: `ROUTE_KM.md`, made with `route_audit.py`.
- Roads do not reach the director's tunnel portals in the north.
- Rain ripples on the road do not fade with distance (shader of rt/streets).
- No collision data, no texel-density check.
- Green windows: the cause is fixed in the shader, not yet confirmed on the Mac.
- New York and Tokyo: rt/nature's `place.py` is the only planter; do not use `wg_plants.py` there.
