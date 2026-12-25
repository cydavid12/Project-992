# Nature: plants, grass, ground (rt/nature)
Real-time plants with 3 mesh levels, a shadow mesh and impostors, wind in the vertex shader, grass around the camera, scanned ground. Engine Godot 4.8, Forward+. Metres, Y up, -Z north.
**Nothing here has been measured on a Mac.** Pictures come from the software rasteriser; triangle and draw counts are real, frame times are unknown.

## Build once (1.5 GB in cache/nature; with impostors about 25 min on 4 cores without a graphics card)
```
Runtime/nature/build_all.sh            # everything from an empty cache, in the right order; finished steps are skipped; needs a display or Xvfb for the impostors
Runtime/nature/build_all.sh --check    # which plant, mesh, texture or impostor is missing
Runtime/nature/build.sh [species ...]  # only meshes and species.json, after a change of plants.py (once build_all.sh has run)
```
**After pulling a change of plants.py, species.py, textures.py, test/bake.gd or leaf_body: run `build_all.sh` again** (it redoes only what changed; on 25 December meshes AND impostors changed, and the shaders need the new `imp_*_s` textures and `_3` meshes).
Result: `cache/nature/built`, used as `res://nature_assets`; code `Runtime/nature/godot`, used as `res://nature` (`Runtime/app/tools/plug_in.sh` copies both). NATURE_RAW=1 keeps textures uncompressed: only for software rendering.

## Data per place
```
python3 Runtime/nature/trees_lidar.py miami     # first: real trees from the public laser scans (needs laspy[lazrs] pyproj scikit-image; first python3 Runtime/data/lidar/county.py for the 2024 scan) -> cache/nature/trees/miami.json, within 200 m of the driven path
python3 Runtime/nature/place.py miami [--grass] [--only x0,y0,x1,y1]    # cities: worldgen's state -> cache/worlds/miami/nature. --grass: masks and heights only, when the tiles bring their own plants (wg_plants.py)
python3 Runtime/nature/terrain.py swiss-alps                             # landscapes: World/geo_fetch.py data -> cache/worlds/<slug>/terrain (45 s, about 240 MB)
python3 Runtime/nature/place_land.py swiss-alps                          # then trees, shrubs, loose rocks and wild grass by aerial colour, slope and height
```
Where the scan covers, place.py puts trees at their measured place, height and crown width and drops its own rules for trees; elsewhere, or without that file, the rules stay. The scan does not name species: they are chosen by kind (palm or broad-leaved); palms by street, height and crown width in `palm_rules.py`, one kind per stretch of road (photographs only for Ocean Drive, Biscayne Boulevard and Brickell, the rest is general knowledge). `hue` also carries the crown width: whole part = 100 x width / height scale, 1 when below 20. Poles in back alleys are sometimes taken for trees. With `--grass` no trees are written, so measured trees appear only in a run without it.
Files: `<x>_<y>.json` plants, `.png` mask, `.h` heights, `index.json`. Run again when roads, houses or ground classes change. Unknown plant names are replaced by the nearest kind (`NatureField.ALIAS`) or left out with a warning.

## In the app
```gdscript
var nature = load("res://nature/nature_world.gd").new(); add_child(nature)
nature.setup(world_dir.path_join("nature"))      # false: this world has no plants
nature.set_quality(1.3)                          # the preset's nature_lod
nature.follow(camera, origin)                    # every frame, after the camera moved; origin [x, y, z] of the app
nature.dress(tile_root, x, y)                    # when a near tile enters: scanned ground on "grass", "dune", "pitch", "sand" surfaces
```
```gdscript
var land := NatureTerrain.new(); add_child(land); land.setup(world_dir.path_join("terrain")); land.follow(camera.global_position, origin)   # add land BEFORE plants: it chooses the rock of the place
```
Terrain is one quadtree (128 m nodes with 2 m quads near the drive, doubling to 32 km), loaded on a worker thread, morphing between levels, no collision shapes. It is cut to the mapped road, but road surface, tunnels, walls and **water are not included** (lakes and sea appear as flat ground until rt/ocean covers them). `land.credits` must be shown in the app. Snow: `p992_snow` plus each place's snow line; it lies in hollows and on the lee side.
Terrain3D (MIT) was looked at but not used: support for Godot 4.8 and Metal could not be confirmed here, and an own shader shares the ground layers, snow and moving origin.
Edges: leaf cards, blades and impostors are cut hard, without noise per pixel (FSR 2 turned such noise into a screen-door pattern); the temporal upscaler's jitter smooths them. While the viewport has MSAA, `Nature.msaa` (called by itself) switches cards and impostors to `*_msaa.gdshader` with alpha to coverage. Godot draws those in its transparent pass, sorted and without screen-space occlusion. Far blades of palms and grass keep at least 3/4 pixel (CUSTOM0 of the meshes, written by plants.py). 
Light in crowns: plants.py stores per vertex how open the plant is toward each direction (CUSTOM1); `leaf_body.gdshaderinc` shades leaves with it in its own `light()`, together with the shadow map and light shining through the blade. Impostors have only the baked occlusion. After a change of leaf colours or `leaf_body` run build_all.sh: impostors carry baked colours.
Uses the globals `p992_wind, p992_time, p992_origin, p992_snow, p992_wetness`, and `nature_lod`, which it creates itself. Needs temporal anti-aliasing: level changes are mixed by dither and edges are smoothed by it.
Lower level: `NatureField` (every plant its own level), `NatureCover` (grass; `add_tile(key, x, y, z, size, mask, height)`), `NatureCover.ground("lawn"|...)` material, `Nature.mesh(species, variant 0..3, lod 0..2)`.
Mask (cover_mask.py): R lawn, G metres to the next hard edge / 4, B wild growth, A litter under crowns.

## Species (`species.json`: height, radius, triangles, distances)
Miami: palm_coconut, palm_royal, palm_sabal, palm_date, seagrape, liveoak, hedge (1 m module along X), bougainvillea. Streets: plane, locust, ginkgo, zelkova. South: lemon, olive, cypress, stone_pine, maquis, opuntia. North and Alps: birch, birch_dwarf, heath, spruce, larch. Elysium: cedar_lebanon.
Tufts: g_lawn, g_rough, g_dune, g_dry, g_tussock, g_leaf. Also tree_pit and rock (loose boulders, wear the rock of the place). Variants: 0 and 1 full grown, 2 young, 3 old or stressed. Per plant also yaw, scale, hue 0..1, dry 0..1 (0 healthy, 1 dead).
Coconut crowns are combed toward local +X: turn them so that +X points down the trade wind.
**Palms** (`palms.py`, colours in its `LEAF`, trunk pictures in `palm_bark.py`): coconut 0 kept without nuts, 1 natural with nuts, 2 young, 3 old and ragged; royal 0, 1, 2 young, 3 very tall; sabal 0 clad in leaf bases, 1 bare, 2 young, 3 cut hard; date 0, 1 with fruit, 2 short, 3 tall. Leaf, stalk and brown frond are one material: tone 0 is dead, .25 yellowing, .42 to 1 alive. `NatureField.LEAN` tilts each palm by its place in the tile (also cards and shadows). `palm_rules.py` says which palm stands in which street (`python3 Runtime/nature/palm_rules.py` lists the result per street); `test/palm_check.py` checks triangles and that all levels cover the same area; `test/palms.gd` takes pictures of palms alone.
Ground layers: lawn, lawn_dry, soil, sand, beach, gravel, stones, litter, meadow, moss, heath, alpine, rock_alps, rock_lime, rock_lava, rock_gneiss, scree, strata, snow, snow_crust.

## Levels
Distances in metres at detail 1, times the detail factor (`set_quality`: 0.6 battery, 1 balanced, 1.3 high, 1.8 ultra), from `species.json` (`lod`, `least`):
| Plant | full mesh to | lighter mesh to | light mesh to, then card |
|---|---|---|---|
| palms | 12 | 30 | 72, but never nearer than 100 |
| liveoak | 17 | 41 | 98, never nearer than 137 |
| other trees by height, about | 16 to 23 | 40 to 58 | city kinds 95 to 130, mountain kinds 180 to 260 |
- **Change of level:** both levels are drawn, one of them always whole: the new one comes in from .955 to .98 of the limit, then the old one goes out until 1.005. All levels of a palm have the same fronds and leaf area. Plants without a card (hedge, tree_pit, rock) sink into the ground over the last fifth.
- **Detail factor:** the field writes its own factor into every plant (INSTANCE_CUSTOM.w, `field_q` for cards), so field and shader cannot disagree any more. Before, a field left at 1 while `nature_lod` was 1.3 drew NOTHING between 29 and 32 m, 80 and 90 m, 223 and 251 m and dots beside these gaps: the ghost palms. `set_lod` must still be called on every field (nature_world.gd and the tiles' own), else it keeps the wrong distances, but nothing turns transparent.
- **Outside a change** plants use the `*_solid` shaders without discard; only leaf cards keep their cut-out.
- **Shadows:** within 26 m level 2 casts, to 90 m the shadow mesh (`_3`: palms 240 to 910 triangles in one draw), on all sides of the camera, in three groups (behind, to 42 m, beyond) so that each shadow split draws its own. tree_pit and heights under .3 m cast none.
- **Probes:** when the camera leaves out layer 18 (rt/light's LAYER_PROBE), near plants are drawn for probes with level 2, and full meshes sit on layer 19 (LAYER_EYE), which street probes ignore. The car's own probe (`vehicle/godot/car.gd`) still sees layer 19: `cull_mask &= ~(1 << 18)` there would save it the full palms.
- **Cards** are cut to the plant's outline (4 to 6 bands), 256 or 320 pixels per view for city plants, and are shaded with the same light function as the meshes.
- **Grass:** `cover.set_quality(density, reach)`; edge grass, leaves and wild growth are sorted out per cell before they reach the graphics chip.

## Costs
Counted by the engine with `godot/tools/measure.gd` (plants alone, root view, shadow splits of the preset; NOT measured on a Mac):
| View (x, z of the eye) | preset | before: main + shadow = all, draws | after | cards in the picture |
|---|---|---|---|---|
| Ocean Drive at eye 3088, -228 | ultra | 3.59 + 0.78 = 4.38 M, 531 | 0.87 + 0.29 = 1.16 M, 373 | 544, now 763 |
| Ocean Drive at 3143, -514, densest | ultra | 4.40 + 1.04 = 5.44 M, 605 | 1.10 + 0.41 = 1.50 M, 426 | 1073, now 1300 |
| Collins Avenue at 2902, 160 | ultra | 0.97 + 0.29 = 1.26 M, 253 | 0.21 + 0.11 = 0.32 M, 154 | 0, now 0 |
| the same three | high | 3.35, 3.93, 1.14 M | 0.99, 1.12, 0.23 M | 785, 1334, 8 |
| the same three | balanced | 2.48, 2.86, 0.64 M | 0.69, 0.93, 0.22 M | 785, 1334, 8 |

Layers of plants on top of each other (engine's overdraw view, mean brightness, ultra): 33.5, 42.3, 10.8 before; 30.7, 35.2, 10.6 now.
Budget per view: 1.2 M triangles for all plants, shadows included; the densest view at ultra still needs 1.5 M (near palms 0.5, light palms and oaks 0.25, lawn 0.2, shadows 0.4). `measure.gd ... parts` lists every kind, level and pass; `approach.gd` drives one plant through all changes and measures its cover per step.
Overdraw of leaf cards within 30 m and the terrain shader (up to 16 texture reads) stay the highest pixel costs.

## What still looks like a game
- Leaf cards show as flat cards when a broadleaf crown is closer than about 4 m; hedges are flat-sided up close.
- Trees cast shadows only within 90 m, beyond 26 m with few wide leaflets, and mountains do not shade valleys (no large-scale sun shadow).
- A change of level shows for about 2 m of travel as a slightly fuller crown with a dotted fringe. Motion and wind were checked only as single pictures.
- Plants appear with their 256 m tile at about 420 m, as cards, without a fade.
- Colour of Norway, Iceland and Amalfi comes from 10 m satellite pictures: soft patterns in the middle distance; Alps are much better (aerial photographs).
- Lawn is one grass kind; hedge, shrub and dune plants are few kinds; no flowers, no fallen fronds.
- Cliffs steeper than the 2 to 3 m height grid are smooth ramps with rock texture, without overhangs.

## Left to do (Miami tree rows)
Work stopped on 25 December before it was finished. **Not finished: the full rebuild, Brickell's triangle budget, the final pictures.** Everything below was seen in software rendering only.

**Found**
- The 19,932 trees reported before had none on the mainland: that machine had an old `cache/geo/wg-miami` without that land. `wg_import.py` run again cures it; `Runtime/worldgen/districts/trees_miami.json.gz` (36,229 trees, on main) already has the mainland. trees_lidar.py now warns.
- With that file, scan trees within 40 m of the path against placed ones (km 0 to 13): 4,605 and 4,783, 4,430 of the scan's with a plant within 2.5 m. So positions are right there. Km 14 only 66 % and km 28 46 % scanned; **km 15 to 27: no 2019 scan at all, every tree invented by the rules**.
- 75 % of those scan trees were called palms, because smooth closed crowns looked like palms to the old test: the main reason for thin palms instead of closed rows. All crowns had a standard width for their height.
- Lummus Park: the closed wall in the photograph is of 2015; the 2019 scan has clumps with gaps there. The scan was followed.

**Done** (checked on parts of the city only)
- `trees_lidar.py`: palm or closed crown by pulses that get through and by roughness of the top (97 % and 95 % right on 133 trees in Lummus Park, the same trees it was fitted to); shoulders of one crown joined; low planting per square metre (`low`); the 2024 county scan where 2019 has none. Run for 151 of about 300 tiles: 24,527 trees, 13,179 palms (54 %).
- `place.py`: measured crown width, hedges and shrubs from `low`, royal palms on Biscayne Boulevard, much faster on trees near a road. `cover_mask.py` faster. `nature_field.gd`, `impostor_body.gdshaderinc`: crown width; `under.gdshader`: one soft dark card below each crown.
- `count.py` (scan against placed, per km), `test/miami_measure.json`, `test/miami_views.json`.

**Triangles measured, ultra, main + shadow, draws.** Before = main's data with the old code; after = new data for these tiles from place.py alone, without worldgen's visibility filter:
| View | before | after | after, high |
|---|---|---|---|
| Ocean Drive (m_ocean) | 1.10 M, 346 | 1.09 M, 378 | 0.90 M |
| densest (m_densest) | 1.45 M, 408 | 0.95 M, 399 | 0.74 M |
| Collins (m_collins) | 0.32 M, 189 | 0.37 M, 276 | 0.24 M |
| **Brickell km 11.8 (m_brickell): over budget** | 1.31 M, 472 | **1.56 M, 579** | 1.35 M |
| downtown km 10.2 (m_downtown) | 0.94 M, 359 | 0.62 M, 359 | 0.47 M |

**Unfinished**
- Date palms on Brickell Avenue are back (27,000 instead of 68,000 triangles up close), nearly only in medians; Brickell's budget must be measured again.
- `trees_miami.json.gz` is still the old list (owner: worldgen). Until it is replaced, a build shows the old palms and no measured low planting.
- No 2560x1440 before/after pictures. Small ones (960x540) of Ocean Drive, downtown and Brickell were looked at: the park edge is now a dark closed clump, downtown a row of royal palms; Brickell was only seen with the date palms.

**Next steps, in order**
1. `python3 Runtime/data/lidar/county.py` (2.2 GB, about an hour), then `python3 Runtime/worldgen/wg_import.py miami` if the cache is old, then `python3 Runtime/nature/trees_lidar.py miami --fresh`.
2. Km 21.0 to 24.3 (Julia Tuttle, with the view at km 22.8) is in neither scan: its trees stay rules (`scatter(cause...)` in place.py, sea grape in wg_nature.py). Fit them to the photographs of 2023 and 2026: a dense dark belt, not palms.
3. Lower Brickell to 1.2 M. Guesses: a shadow mesh instead of level 2 within 26 m for palms and hedges, no shadow for hedges, a shorter distance for level 0 where crowns overlap, a lighter date palm in plants.py. Then DATE_ROWS on, median only.
4. `python3 Runtime/worldgen/wg_nature.py miami place && python3 Runtime/worldgen/wg_seen.py miami --plants && python3 Runtime/worldgen/wg_nature.py miami write` (10 minutes; changes `seen_miami.json`, worldgen's file), then `python3 Runtime/nature/count.py miami`. Give worldgen the new tree list (gzip of cache/nature/trees/miami.json).
5. World tiles for the views: `Runtime/worldgen/build.sh miami`, or wg_tiles.py `--only=` 11,-5,13,1 / -13,-2,-9,3 / -13,4,-11,9 / -2,-16,3,-14 / 5,-16,10,-14 and pack.gd for the same areas. `cache/worlds` must be linked as `worlds` in Godot's user folder first (build.sh does it).
6. Measure and take pictures (absolute paths for the files; about 2 minutes per picture at 960x540):
```
D=Runtime/worldgen/godot/draw.sh; W=$PWD/cache/worlds/miami; V=$PWD/Runtime/nature/test
bash $D --path Runtime/app --script res://nature/tools/measure.gd -- $W $V/miami_measure.json preset=ultra parts
bash $D --path Runtime/app --script res://nature/tools/city_view.gd -- $W /tmp/after_ $V/miami_views.json 2560x1440
```
**Never checked:** the whole route with the new trees; km 14 to 28 in pictures with them; hedges up close; the dark cards on slopes, at night and in rain; `approach.gd` with stretched crowns; `build_all.sh` from an empty cache; anything on a Mac.
