# Nature: plants, grass, ground (rt/nature)
Real-time plants with 3 mesh levels and impostors, wind in the vertex shader, grass around the camera, scanned ground. Engine Godot 4.8, Forward+. Metres, Y up, -Z north.
**Nothing here has been measured on a Mac.** Pictures come from the software rasteriser; triangle and draw counts are real, frame times are unknown.

## Build once (1.5 GB in cache/nature; with impostors about 25 min on 4 cores without a graphics card)
```
Runtime/nature/build_all.sh            # everything from an empty cache, in the right order; finished steps are skipped; needs a display or Xvfb for the impostors
Runtime/nature/build_all.sh --check    # which plant, mesh, texture or impostor is missing
Runtime/nature/build.sh [species ...]  # only meshes and species.json, after a change of plants.py (once build_all.sh has run)
```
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
Edges: leaf cards, blades and impostors are cut hard, without noise per pixel (FSR 2 turned such noise into a screen-door pattern); the temporal upscaler's jitter smooths them. While the viewport has MSAA, `Nature.msaa` (called by itself) switches cards and impostors to `*_msaa.gdshader` with alpha to coverage. Godot draws those in its transparent pass, sorted and without screen-space occlusion. Far blades of palms and grass keep at least 3/4 pixel (CUSTOM0 of the meshes, written by plants.py). Level changes still use complementary dither.
Light in crowns: plants.py stores per vertex how open the plant is toward each direction (CUSTOM1); `leaf_body.gdshaderinc` shades leaves with it in its own `light()`, together with the shadow map and light shining through the blade. Impostors have only the baked occlusion. After a change of leaf colours or `leaf_body` run build_all.sh: impostors carry baked colours.
Uses the globals `p992_wind, p992_time, p992_origin, p992_snow, p992_wetness`, and `nature_lod`, which it creates itself. Needs temporal anti-aliasing: level changes are mixed by dither and edges are smoothed by it.
Lower level: `NatureField` (every plant its own level), `NatureCover` (grass; `add_tile(key, x, y, z, size, mask, height)`), `NatureCover.ground("lawn"|...)` material, `Nature.mesh(species, variant 0..3, lod 0..2)`.
Mask (cover_mask.py): R lawn, G metres to the next hard edge / 4, B wild growth, A litter under crowns.

## Species (`species.json`: height, radius, triangles, distances)
Miami: palm_coconut, palm_royal, palm_sabal, palm_date, seagrape, liveoak, hedge (1 m module along X), bougainvillea. Streets: plane, locust, ginkgo, zelkova. South: lemon, olive, cypress, stone_pine, maquis, opuntia. North and Alps: birch, birch_dwarf, heath, spruce, larch. Elysium: cedar_lebanon.
Tufts: g_lawn, g_rough, g_dune, g_dry, g_tussock, g_leaf. Also tree_pit and rock (loose boulders, wear the rock of the place). Variants: 0 and 1 full grown, 2 young, 3 old or stressed. Per plant also yaw, scale, hue 0..1, dry 0..1 (0 healthy, 1 dead).
Coconut crowns are combed toward local +X: turn them so that +X points down the trade wind.
Ground layers: lawn, lawn_dry, soil, sand, beach, gravel, stones, litter, meadow, moss, heath, alpine, rock_alps, rock_lime, rock_lava, rock_gneiss, scree, strata, snow, snow_crust.

## Costs (counted in the engine, all passes, 1200 x 750; NOT measured on a Mac)
| View | Triangles | Draws |
|---|---|---|
| Ocean Drive, real tiles with houses, about 60 palms near | 4.0 M | 573 |
| Test park with lawn to the camera | 4.3 M | 622 |
| Grimsel, terrain, forest and rocks | 2.2 to 5.2 M | 290 to 360 |

Aim per picture for plants and ground: 3 M triangles, 350 draws. `set_quality` scales all distances and grass density. The highest cost to expect on Apple GPUs is overdraw of leaf cards within 30 m and the terrain shader (up to 16 texture reads); overdraw has not been measured.

## What still looks like a game
- Leaf cards show as flat cards when a broadleaf crown is closer than about 4 m; hedges are flat-sided up close.
- Trees cast shadows only within 90 m, and mountains do not shade valleys (no large-scale sun shadow).
- Far crowns are dithered: grain without temporal anti-aliasing. Motion, level changes and wind were checked only as single pictures, never as a sequence.
- Colour of Norway, Iceland and Amalfi comes from 10 m satellite pictures: soft patterns in the middle distance; Alps are much better (aerial photographs).
- Lawn is one grass kind; hedge, shrub and dune plants are few kinds; no flowers, no fallen fronds.
- Cliffs steeper than the 2 to 3 m height grid are smooth ramps with rock texture, without overhangs.
