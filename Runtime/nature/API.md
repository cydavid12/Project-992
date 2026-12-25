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
python3 Runtime/nature/trees_lidar.py miami     # first: real trees from the public laser scan (needs laspy[lazrs] pyproj scikit-image) -> cache/nature/trees/miami.json, within 200 m of the driven path; about 25 min, repeatable
python3 Runtime/nature/place.py miami [--grass] [--only x0,y0,x1,y1]    # cities: worldgen's state -> cache/worlds/miami/nature. --grass: masks and heights only, when the tiles bring their own plants (wg_plants.py)
python3 Runtime/nature/terrain.py swiss-alps                             # landscapes: World/geo_fetch.py data -> cache/worlds/<slug>/terrain (45 s, about 240 MB)
python3 Runtime/nature/place_land.py swiss-alps                          # then trees, shrubs, loose rocks and wild grass by aerial colour, slope and height
```
Where the scan covers, place.py puts trees at their measured place, height and crown width and drops its own rules for trees; elsewhere, or without that file, the rules stay. The scan does not name species: they are chosen by kind (palm or broad-leaved), height and street. Poles in back alleys are sometimes taken for trees. With `--grass` no trees are written, so measured trees appear only in a run without it.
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
Ground layers: lawn, lawn_dry, soil, sand, beach, gravel, stones, litter, meadow, moss, heath, alpine, rock_alps, rock_lime, rock_lava, rock_gneiss, scree, strata, snow, snow_crust.

## Levels
Distances in metres at detail 1, times the detail factor (`set_quality`: 0.6 battery, 1 balanced, 1.3 high, 1.8 ultra), from `species.json` (`lod`, `least`):
| Plant | full mesh to | lighter mesh to | light mesh to, then card |
|---|---|---|---|
| coconut, royal, sabal (date) | 12 (9) | 30 | 72, but never nearer than 100 |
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
