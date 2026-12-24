# Vegetation API v2 (owner w26)
Original generated plants plus reduced CC0 Poly Haven scans (`World/vegetation_sources.json`). Units metres/seconds/radians, Z up. Plant origin = ground at trunk centre.
Status: see "Verification" at the end; anything not listed there is unrendered.

```python
import sys; sys.path.insert(0, "<root>/World")
import vegetation as veg              # needs bpy only when Library is used; scatter/wind/season work in plain Python

wind  = veg.Wind(speed=4.0, heading=1.2, t0=0.0, loop=None)   # ONE per scene, pass the same one to every library
guard = veg.RoadGuard([(road_xyz, road_half_width)], clearance=1.5)      # half width = centreline to outer paved edge (incl. shoulder/pavement)
P  = veg.scatter_corridor(road_xyz, {"spruce": 5, "birch": 1}, per_ha=600, offset=(3, 60), guard=guard, height_fn=ground_z, seed=7)
P += veg.scatter_row(road_xyz, "plane", spacing=9, offset=2.0, side="both", guard=guard, height_fn=ground_z, seed=8)
P += veg.scatter_polygon(xy_polygon, {"grass_meadow": 1}, per_m2=6, guard=guard, height_fn=ground_z, seed=9)
lib = veg.Library(quality="final", season="summer", snow=0.0, wet=0.0, dust=0.0, wind=wind, seed=1)
objs = lib.place(P, camera_path=camera_xyz, name="Forest")   # -> list[bpy.types.Object] (instancers), auto LOD
```

## Scanned plants: one-time setup (files in `cache/vegetation`, 257 MB, not in git)
```
for a in fir_tree_01 pine_tree_01 fir_sapling_medium island_tree_01; do
  python3 World/vegetation_scans.py fetch $a; python3 World/vegetation_scans.py split $a; python3 World/vegetation_scans.py tex $a
  Tools/bl light World/vegetation_scans.py -- $a; python3 World/vegetation_scans.py clean $a; done     # split needs scipy; pine downloads 982 MB, then deletes it
for a in grass_medium_01 fern_02 moss_01 shrub_01 shrub_02; do for c in fetch tex parts; do python3 World/vegetation_scans.py $c $a; done; done
```
Without these files `fir, fir_young, pine, laurel, maquis, herb, fern, grass_verge, moss_*` raise FileNotFoundError (no silent stand-in).

## Species
| Kind | Names (height at scale 1, m) |
|---|---|
| Palms | `palm_royal` 13, `palm_coconut` 11 (leaning), `palm_date` 11, `palm_fan` 16 |
| Conifers (scan) | **`fir`** 14-18.6 (tall forest tree, bare lower trunk), **`pine`** 14-20, **`fir_young`** 5.5-8.7 (branches to the ground; use at forest edges) |
| Conifers | `spruce` 17, `larch` 16, `cedar_sugi` 24 (Japanese), `cedar_lebanon` 15 (layered), `cypress` 12 (columnar), `stone_pine` 13 (umbrella) |
| Broadleaf (scan) | `laurel` 5 (gnarled evergreen, one variant) |
| Broadleaf | `birch` 11, `birch_dwarf` 1.6 (arctic, many stems), `lemon` 3.6, `olive` 5.5, `plane` 14, `ginkgo` 12, `cherry` 7, `maple` 7, `locust` 12 (honey locust) |
| Shrubs (scan) | `maquis` 1.6 (dense grey-green Mediterranean bush), `herb` 0.4 (roadside weeds), `fern` 0.5 |
| Shrubs | `bougainvillea` 1.8 (mound), `bougainvillea_wall` (4 x 3 m panel, wall plane y=0, grows toward -Y), `hedge` (1.0 m module along X, 0.6 deep, 0.95 high), `scrub_salt` 0.8, `scrub_thorn` 2.2 |
| Ground (scan) | **`grass_verge`** (1.2 m rough roadside patch: clumps, dead thatch, seed heads; follows the season; ~2 per m2) |
| Ground | `grass_lawn`, `grass_meadow`, `grass_tussock`, `silver_grass` 1.9, `camel_grass` 0.7, `moss_carpet` (1 m patch), `moss_cushion`, `litter_broadleaf`, `litter_needle` (1 m patches) |

`veg.SPECIES[name]` gives `height, crown_radius, canopy_base, trunk_radius, kind, variants, lod_distances, max_distance, states`.
Use `scale` for size (0.6 to 1.3 stays believable), not non-uniform scaling.

## Season
`season`: `spring | bloom | summer | autumn | late_autumn | winter`. Each species resolves it to a state it can really have
(`leaf, fresh, bloom, autumn, sparse, bare`): evergreens stay green, `birch` goes bare in winter, only `cherry`, `lemon`, `bougainvillea` bloom.
`veg.season_for(month, latitude, altitude=0)` picks one with no network. Per-species override: `Library(states={"cherry": "bloom"})`.
`snow` 0..1 adds real snow pads on boughs plus a shader cover (combine with any season). `wet`, `dust` 0..1 are live:
`lib.set_climate(wet=.., dust=.., snow=..)` changes shader values without rebuilding; snow pads need a new Library.

## Wind (shared by cloth, spray, smoke, snow)
`Wind(speed m/s, heading, gust=0.5, t0=0, loop=None)`. `heading` = direction the air moves TOWARD, radians counter-clockwise from +X.
Phase is a function of world position and absolute time `t = t0 + frame/fps`, never of the object. For a joined segment set
`t0` to the previous segment's end time; for a seamless loop set `loop=<seconds>` (all frequencies snap to whole cycles).
Anything else that must agree calls `wind.gust_at(x, y, t)` (0..1, numpy-friendly) and `wind.vector(x, y, t)` (m/s xyz).
Import without Blender: `from vegetation_wind import Wind`.

## Scatter
All return `Placements`; join with `+`, `len(P)`, `P.filter(mask)`, `P.save(path.json)` / `Placements.load(path.json)`.
Deterministic for a seed. `height_fn(x_array, y_array) -> z_array` (default: z of the nearest centreline point).
- `scatter_corridor(centreline, mix, per_ha|per_m2, offset=(min,max), side="both|left|right", cluster=0..1, slope_max=None, min_spacing=None, scale=(.8,1.2), ...)` offset is from the CENTRELINE. Left/right are relative to route direction.
- `scatter_row(centreline, species, spacing, offset, side, jitter=.3, gap=0.05, ...)`
- `scatter_polygon(poly_xy, mix, per_m2|per_ha, ...)`
- `scatter_litter(tree_placements, density, species="litter_broadleaf", ...)` patches clustered at trunk bases.
- `place_one(species, xyz, yaw=0, scale=1, variant=0)` hero plant; also passes through `guard` if given.
- `resample_centreline(points, step=2)` smooths coarse control points; pass the result (dense polyline) to everything above.

**Road clearance** `RoadGuard(roads, clearance=1.0, headroom=4.8, keepouts=[...], view_corridors=[...])`. Rejects trunks within
`clearance` of the paved edge AND any crown that hangs lower than `headroom` over the road. Half width may be a number or one value per point.
Roads far above (viaduct over treetops) or below (tunnel) the plant are ignored.
`keepouts`: `("disc", x, y, r)` or `("poly", [[x,y],...])` for buildings and water. `view_corridors`: `(eye_xyz, target_xyz, half_width_m)` drops plants whose
top breaks that sightline. `guard.violations(P)` returns offending indices (must be empty; `place` raises if a guard is passed and it is not).

## Library
`Library(quality="draft|final", season, snow, wet, dust, wind, seed, states=None, collection=None)`
- `place(P, camera_path=None, name="Veg", guard=None, lod=None, cull=True)` one instancer object per plant mesh; geometry is shared, never copied.
  LOD 0..3 from the closest approach to `camera_path` (no path = LOD 1). `cull` drops plants beyond the species `max_distance`.
- `asset(species, variant=0, lod=0)` -> source object (hidden from render); `hero(species, xyz, yaw, scale)` -> visible linked object with wind.
- `stats()` -> triangles in memory and instanced.
Names `VEG_*`; materials `VEG_*`; meshes carry `UVMap` (metres), `tone` (per leaf 0..1), `wind_w` attributes.

Budgets (final): LOD0 tree up to ~400k triangles in memory, each once however many copies. Ask for grass only near the camera (offset up to ~40 m);
beyond that colour the terrain. Forests: `per_ha` 400-900. Lawn 4-6 per m2, meadow 5-8, moss_carpet ~1.3, litter 0.3-1.

Recipes by place: Tokyo ginkgo/cherry/hedge; Nocturne cedar_sugi, maple, silver_grass, fern, moss; Norway fir, pine, fir_young, birch, birch_dwarf, grass_verge, fern, moss;
Iceland moss_carpet, moss_cushion, grass_tussock, birch_dwarf (keep cluster >= .6 and leave bare ground); Alps fir, spruce, fir_young, larch, grass_meadow, grass_verge; Amalfi lemon, cypress,
stone_pine, olive, laurel, maquis, herb, bougainvillea(_wall); Elysium cypress, cedar_lebanon, olive, maquis, grass_meadow; Miami palm_royal, palm_coconut, palm_fan, hedge, bougainvillea;
Dubai palm_date, scrub_salt, scrub_thorn, camel_grass; New York plane, locust, ginkgo, litter_broadleaf.
Forest beside a road: `{"fir": 5, "pine": 2, "spruce": 1.5, "fir_young": 2, "birch": .8}`, per_ha 600, cluster .4, from 7 m out. Set the shoulder with `grass_verge` 1.7-2.3 per m2 from the paved edge.
Plants do not colour the soil: under dense planting give the terrain a matching ground (forest_ground_04, withered_grass), or gaps show as bare earth.

`python3 World/vegetation_check.py` checks sizes, finite geometry, clearance, repeatability and the 60 s loop of the gust field; `--write` refreshes MEASURED after a shape change.

## Verification (2026-12-24)
- Rendered and viewed (stills, 1000-1100 px, 20-28 samples, 1 thread): fir, pine, fir_young, spruce, birch, snow forest, all palms except close up, lemon/cypress/maquis slope, grass_verge, fern, herb, moss, tussock, birch_dwarf;
  larch, sugi, lebanon, stone_pine, olive, cherry (bloom), maple, ginkgo, plane, locust only at 40 m, in one state. `cedar_sugi` was thin there; it was thickened afterwards and not rendered again.
- Not viewed: silver_grass, camel_grass, scrubs, bougainvillea_wall, litter close up, wet, dust, light snow, autumn states of most trees, and any moving sequence. LOD changes in motion are unseen.
- Loop, measured on evaluated geometry at 30 fps with loop=60: frame 0 vs 1800 differ by 1e-6 (plant pose) and 5e-6 m (fronds); frame 450 differs by up to 0.57 m, so it does move.
- Memory: forest road 4.2 M triangles, 4,270 plants, 3.6 GB process peak with sky and ground, above the 3 GB preview limit. Budget about 0.5 GB per million triangles while rendering.
  Cheaper: fewer species per shot, `quality="draft"`, `hero_variants=1`. Set `scene.cycles.debug_use_compact_bvh = True`.
- Time: build 2-8 s; forest road 458 s, snow 400 s, palms 115 s, Amalfi 116 s at 1100x616, 28 samples, one shared thread.
- Motion inside a plant exists only at LOD 0 (within 26 m for trees); farther plants lean as a whole. At most `hero_variants` (2) shapes of each tall species at LOD 0-1.
