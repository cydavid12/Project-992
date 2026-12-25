# Nature: plants, grass, ground (rt/nature)
Real-time plants with 3 mesh levels and impostors, wind in the vertex shader, grass around the camera, scanned ground. Engine Godot 4.8, Forward+. Metres, Y up, -Z north.
**Nothing here has been measured on a Mac.** Pictures come from the software rasteriser; triangle and draw counts are real, frame times are unknown.

## Build once (about 25 min, 1.5 GB in cache/nature)
```
python3 Runtime/nature/fetch.py            # 90 CC0 sources (ambientCG, Poly Haven)      needs numpy opencv-python-headless scipy shapely
python3 Runtime/nature/twigs.py            # shoots from scanned leaves
Runtime/nature/build.sh                    # meshes, species.json, import (first run: textures.py twigs bark ground small, then build.sh)
python3 Runtime/nature/textures.py         # textures with their own mip chains
godot --headless --path Runtime/nature/test --script res://nature/tools/import_plants.gd -- tex     # and once more with: ground
godot --path Runtime/nature/test res://bake.tscn -- palm_coconut,liveoak     # impostors (needs a display or xvfb); then textures.py imp, species.py, import tex imp
```
Result: `cache/nature/built`, used as `res://nature_assets`; code `Runtime/nature/godot`, used as `res://nature` (`Runtime/app/tools/plug_in.sh` copies both). NATURE_RAW=1 keeps textures uncompressed: only for software rendering.

## Place plants on worldgen's tiles
`python3 Runtime/nature/place.py miami [--only x0,y0,x1,y1]` reads worldgen's state and writes `cache/worlds/miami/nature/` (json, mask png, heights per tile, index.json; 13 s for 8 tiles). Run it again whenever roads, houses or ground classes change.
Worldgen need not place trees, shrubs, hedges or grass itself.

## In the app
```gdscript
var nature = load("res://nature/nature_world.gd").new(); add_child(nature)
nature.setup(world_dir.path_join("nature"))      # false: this world has no plants
nature.set_quality(1.3)                          # the preset's nature_lod
nature.follow(camera, origin)                    # every frame, after the camera moved; origin [x, y, z] of the app
nature.dress(tile_root, x, y)                    # when a near tile enters: scanned ground on "grass", "dune", "pitch", "sand" surfaces
```
Uses the globals `p992_wind, p992_time, p992_origin, p992_snow, p992_wetness`, and `nature_lod`, which it creates itself. Needs temporal anti-aliasing: far leaves, level changes and impostor views are mixed by dither; without it they look grainy.
Lower level: `NatureField` (every plant its own level), `NatureCover` (grass; `add_tile(key, x, y, z, size, mask, height)`), `NatureCover.ground("lawn"|...)` material, `Nature.mesh(species, variant 0..3, lod 0..2)`.
Mask (cover_mask.py): R lawn, G metres to the next hard edge / 4, B wild growth, A litter under crowns.

## Species (`species.json`: height, radius, triangles, distances)
Miami: palm_coconut, palm_royal, palm_sabal, palm_date, seagrape, liveoak, hedge (1 m module along X), bougainvillea. Streets: plane, locust, ginkgo, zelkova. South: lemon, olive, cypress, stone_pine, maquis, opuntia. North and Alps: birch, birch_dwarf, heath, spruce, larch. Elysium: cedar_lebanon.
Tufts: g_lawn, g_rough, g_dune, g_dry, g_tussock, g_leaf. Variants: 0 and 1 full grown, 2 young, 3 old or stressed. Per plant also yaw, scale, hue 0..1, dry 0..1 (0 healthy, 1 dead).
Coconut crowns are combed toward local +X: turn them so that +X points down the trade wind.
Ground layers: lawn, lawn_dry, soil, sand, beach, gravel, stones, litter, meadow, moss, heath, alpine, rock_alps, rock_lime, rock_lava, rock_gneiss, scree, strata, snow, snow_crust.

## Budget per 256 m city tile (counts, not Mac measurements)
Grass at most 0.6 M triangles around the camera, trees 1.5 M in view, shadows from level 1 only and within 90 m. See "Costs" in REPORT.md.
