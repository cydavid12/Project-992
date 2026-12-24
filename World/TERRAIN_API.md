# Terrain and water API v1 (owner w24)
Status: signatures below are frozen; additions only. NOT RENDERED in a scene yet (scene builds are gated). Section "Status" at the end says what was checked.
Metres, Z up, sea level z=0 unless you pass another level. All generators are deterministic by `seed`, numpy only, and importable without Blender; only `build*`, `to_object` and `*_mat` need bpy.

```python
import os, sys; sys.path.insert(0, os.path.join(ROOT, "World"))
import terrain as T, water as W

route = [[x, y, z], ...]                         # route.json centreline; z = top of road surface on the centreline
base  = T.mountains(size=(8000, 8000), center=(0, 0), relief=1400, base=600, axis=route, seed=3)
land  = T.Terrain(base, style="alpine", seed=3)
land.fit_to_route(route, radius=500)             # bends the macro land to the route so cuts and fills stay small
land.carve_surface(surf)                         # surf = road.Surface(road.load_segment(...)); PREFERRED
# or by hand: land.carve_road(route, half_width=5.5, tunnels=[(820, 1140)], bridges=[(1500, 1580)])
land.add_snow(depth=0.6, line=1500)              # optional
objs  = land.build(ctx.collection, "P992_Alps_Land", quality=quality, s_range=(400, 1400))
W.lake(land, level=640, center=(900, 300)).build(ctx.collection, "P992_Alps_Lake")
```
**Order matters:** macro field, `fit_to_route`, `carve_channel`, `carve_road`, `pad`, `add_snow`, then `build` / `place` / `scatter`.

## 1. Macro fields -> `T.Field`
All take `size=(sx,sy)`, `center=(x,y)`, `cell=None` (auto: about 384 cells on the long side), `seed`. Axis/shore are polylines [[x,y],...] or [[x,y,z],...].

| Call | Main arguments (defaults) | Gives |
|---|---|---|
| `T.mountains` | `relief=1200, base=0, axis=None, axis_width=250, glacial=0.4, strata=0.3, talus_deg=38` | Uplift plus river erosion: branching ridges, valleys, talus. `axis` becomes the main valley. |
| `T.fjord` | `axis (required), half_width=450, wall=900, depth=250, relief=500, buttress=0.5` | Eroded plateau cut by a U-shaped trough, hanging valleys, seabed. Water level 0 on the axis. |
| `T.coast` | `shore (required), land_side="left", kind="cliff"/"beach"/"rocky", cliff=60, relief=250, shelf=40` | Eroded hinterland, shore, wave-cut platform or beach, seabed. `land_side` as seen walking along `shore`. |
| `T.dunes` | `kind="transverse"/"barchan"/"linear"/"star", height=25, spacing=260, wind_deg=20, base=0` | Gentle windward sides, slip faces at 33 degrees, interdune flats, smaller riding dunes. |
| `T.lava_field` | `relief=5, lobe=55, base=0, age=0.5, hinter=None` | Overlapping flow lobes, tumuli, pressure ridges, clefts. `age` 0 fresh, 1 mossed. `hinter` is a Field to lay it on. |
| `T.snow_field` | `relief=30, base=0, wind_deg=20` | Wind-smoothed snow land, drifts, sastrugi. |
| `T.hills` | `relief=80, base=0` | Soft eroded hills. Also useful under towns. |
| `T.plain` | `base=0, relief=1.5` | Near-flat ground. |

`Field`: `.x0 .y0 .cell .z[ny,nx] .layers{name:array}`; `sample(x,y)` (bicubic), `sample_layer(name,x,y)`, `+`, `blend(other, weight)`, `copy()`.
Slow fields (`mountains`, `fjord`, `coast`, `hills`) are cached by argument hash in `$P992_TERRAIN_CACHE` (default: system temp dir). Cold cost: see Status.

## 2. `T.Terrain(field, style, seed)`
Styles (detail and material together): `alpine, norway, iceland, lava, limestone, desert, snow, tropical, floating, urban`.

- `height(x, y) -> z`  the exact built surface at full detail. Broadcasts.
- `ground(x, y)` macro plus carving, no small detail. Use for buildings and piers.
- `normal(x, y)`, `slope_deg(x, y)`, `masks(x, y) -> {rock, grass, scree, snow, sand, wet, moss}` each 0..1; the seven sum to 1.
- `route_info(x, y) -> (distance, station, side)` to the nearest carved road; side +1 = right of travel.
- `fit_to_route(points, radius=500, offset=0)`
- `carve_road(points, half_width=5.5, bank=0, cut_deg=62, fill_deg=34, ditch=0.45, clearance=0.35, tunnels=(), bridges=(), bridge_drop=6, tunnel_height=6.5)`
  `half_width` = lanes plus shoulders, one side. Call once per road; hairpin legs in one call resolve against each other and get the `retaining` attribute where a wall is needed.
  `bank` radians (scalar or one per point), positive = right side of travel lower.
  Stations in `tunnels`/`bridges` are metres along `points`. Tunnel: land stays above and faces inside the bore envelope are removed, so **you must cover the mouth with a portal and a lined bore**. Bridge: land is only lowered to `road - bridge_drop`.
- `carve_surface(surf, **same options)` **preferred**: takes the exact curve, both edge widths, edge heights, bank, tunnels and bridges from w23's `road.Surface` (ROAD_API.md). Call once per segment. Pass `surf` to `fit_to_route` too.
  `carve_road` fits its own curve through sparse points, which can differ from the road spline by centimetres to decimetres; give it points 5 m apart or closer.
- `carve_channel(points, half_width=8, depth=2.0, bank_deg=30)`; z = water surface. Same points go to `W.river`.
- `pad(x, y, z, radius, blend=12)` levels ground for a building, helipad or viewpoint.
- `add_snow(depth=0.5, line=None, band=150, wind_deg=20, clear_road=True)` fills hollows, thins on steep rock, leaves ploughed banks.
- `place(x, y, embed=0.0) -> (N,3) positions, (N,3) normals`
- `scatter(count, region=None, mask="grass", slope=(0,30), road_gap=3.0, min_dist=0, seed=0, z_range=None) -> (N,3)` for trees, rocks, lamps. `region=(x0,y0,x1,y1)`.
- `mesh(quality, s_range=None, focus=None, extent=None) -> MeshData`; `build(collection, name, quality="draft", s_range=None, focus=None, extent=None, material=None) -> [Object]`

**Road contract.** Under the formation (`|d| <= half_width`) land sits `clearance` below the road plane, including bank. It rises to 0.03 m below the plane just outside that edge, falls into the ditch, then meets the cut or fill slope. The road mesh supplies the slab, shoulders and its own edge thickness of at least `clearance`.

**Detail bands.** One watertight adaptive mesh, no plane backdrop. Cell size grows with distance from the road (or `focus` [[x,y],...] camera points). Small relief fades in over 20-35 m and medium relief over 120-200 m, so there is no line where bands meet.
| | <12 m | <25 | <60 | <150 | <600 | <1500 | beyond |
|---|---|---|---|---|---|---|---|
| final | 0.25 | 0.5 | 1 | 2 | 8 | 16 | 32-64 |
| draft | 1 | 1 | 2 | 4 | 16 | 32 | 64 |

`s_range` limits the fine bands to the part of the route the shot sees. **Always pass it for final**; allow about 0.6 M faces per km.
Mesh attributes: `rock grass scree snow sand wet moss retaining road_d`. UV map `UVMap` is in metres.

## 3. Standalone 3D rock -> `T.MeshData`
For faces a height map cannot hold (vertical, overhanging, undersides). `.build(collection, name, material=None)`; `.verts .faces .attrs`; `.transformed(scale, rot_z, offset)`; `T.merge([...])`.
- `T.cliff(path, height=60, base_z=0, seed=0, style="norway", cell=1.0, strata=0.5, joints=0.6, overhang=0.15, lean_deg=8, closed=False, top_blend=6)`; `height` and `base_z` scalar or one per point. The exposed face looks to the RIGHT of the path. `closed=True` (points clockwise from above face inward, counter-clockwise outward) gives a capped sea stack.
- `T.basalt_columns(path, height=14, depth=5, radius=0.55, base_z=0, seed=0, broken=0.5, lean_deg=0)` real packed prisms with cross joints and stepped broken tops. Face looks right of path. `radius` scalar.
- `T.floating_rock(radius=60, thickness=70, seed=0, top_relief=8, elong=1.3, cell=1.5, style="floating")` top z about 0, tapered fractured underside. Returns MeshData; `attrs["top"]` is 1 on the walkable top.
- `T.boulder(size=1.0, seed=0, detail=3, angular=0.7)`; `T.boulder_set(n=6, seed=0)` list to instance.
- `T.instance(meshdatas, positions, collection, name, scale=(0.5,1.5), seed=0, normals=None, material=None)` linked duplicates (shared mesh data).

## 4. Water (`water.py`)
Every surface has `.build(collection, name, t=0.0) -> Object` and `.update(obj, t)`; `t` seconds. All motion loops over `loop` seconds (default 60), so clips join cleanly at multiples of it. `W.animate(obj, fps)` drives the material clock from the frame.
- `W.ocean(size=(4000,4000), center=(0,0), level=0, wind=8, wind_deg=20, focus=None, land=None, seed=0, quality="draft", loop=60)` spectrum waves, sharp crests, whitecaps; calmer with shore foam where `land` is shallow.
- `W.lake(land, level, center, radius=2000, wind=2, ...)` only the connected basin around `center`.
- `W.river(points, half_width=8, land=None, rapids=None, seed=0)` rapids found from gradient unless given 0..1 per point.
- `W.waterfall(top, direction_deg, height, width=12, speed=3, strands=7, seed=0)` `top=[x,y,z]` lip centre. Free-fall sheet that breaks into strands, plus foot pool foam. `.mist_points(n)` returns emitter positions for w10-fx.
- `W.wetness(land, level, reach=1.5)` marks the shore wet; call before `land.build`.

Materials: `T.material(style)` and `W.material(kind, tint=None)` with kind `ocean, tropical, lake, glacial, river, fall`. Procedural only, shared by name `P992_Terrain_<style>`, `P992_Water_<kind>`.
