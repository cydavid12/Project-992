# Streets API (track rt/streets)
Road surfaces, markings, kerbs, pavements, junctions, street furniture and the rules that place it. Python part: numpy only. Godot part: `godot/streets/` = `res://streets/`.

## Set up (once per machine)
`Runtime/streets/prepare.sh [raw|bptc] [2048]` fetches the CC0 scans, draws masks and signs, builds the furniture and bakes GPU arrays into `godot/streets/gen/` (ignored by git). Then link or copy `godot/streets` to `Runtime/app/streets`. The bake needs a GPU or lavapipe, not `--headless` (`GODOT=` sets the program). Use `bptc` for the shipped app.

## Build a street (Python, input x east, y north, z up as in World/geo.py; GLB comes out in Godot axes)
```python
from streetmesh import *; from placement import Placer
L = Leg(points, lanes, lines, sides, crown=.018)      # one carriageway between two junctions, ends already trimmed
#  lanes: left to right along the points: {"w": 3.2, "use": 0..1 traffic wear, "kind": asphalt|bike|concrete}
#  lines: len(lanes)+1 borders: none solid dash short double wide dash_solid tee, "y_" prefix = yellow; [left strip's half, right strip's half] if they differ
#  sides: {"left"/"right": {gutter .45, kerb .15 (0 = none), bed 0, band 1.2, path 2.4, paint [[s0,s1,1 yellow|2 red|3 white|4 blue|5 black]], corner_paint, tint}}
R, K, P = Mesh(), Mesh(), Mesh()                      # road, marks, pave
L.drops["right"].append((s, half_width))              # ramp: BEFORE pave() and placement
L.mark(K, kind, s0, s1, u0, u1, variant, param, seed, flip=False)   # u is metres right of the centre line
L.road(R); L.pave(P)
junction(R, P, [(L, "end"), (M, "start"), ...], radius)              # watertight field, kerb returns, corner pavements
glb(path, dict(road=R.arrays(), marks=K.arrays(), pave=P.arrays()))  # the name before ":" selects the material
```
Trim each leg by the largest `trim(own_half, other_half, radius, angle, pave)` over its neighbours less than 150 degrees away; half widths include gutters, `pave` is the deeper pavement (default 3.8 m). Heights: the end rows of the legs are reused, so give both ends of a leg the junction's level.
Marks: `box` (stop bar; variant = colour 0 white 1 yellow 2 green 3 blue 4 black 5 red), `glyph` (5 x 5 m cell, param = index in `masks.GLYPHS`), `crosswalk` (param = bar period, seed < .11 = no border lines), `patch` (param = darkness), `cover` (variant 0..4 manholes and grate; param 1 = square), `skid`, `hatch`, `stain`, `pavers` (brick crossing). They are coplanar overlays that repeat the road shading beneath, so there is no z-fighting, no blending, and SSR and SSAO work.

## Placement
```python
pl = Placer("miami", seed); pl.signals(junction_legs, green=0, blades={0: 4}); pl.street(L, kind="avenue|side|ocean")
pl.kerbside(L, "right", s, "bench", face="road|shops|driver", back=False)   # one item from map data; False if it does not fit
pl.run(L, "left", "wbeam", s0, s1, x=.6); pl.put(asset, xyz, yaw_deg, state=.75); pl.save("place.json")
```
Call order: signals, items known from the map, then `street()`: it fills only what is still free. `pl.trees` lists free gaps for rt/nature. A clear walking line of 1.5 m is always kept (region rule `clear`). Rows: `[x, y, z, yaw, scale, state, seed, blade, wear, pitch, roll]`.
Assets: `furniture.json` (bounds, triangles per LOD, LOD distances, collision). Local -Z looks at the road or at the reader. Signal masts reach to the reader's left.

## Godot
```gdscript
var kit = StreetKit.new("miami")            # materials from regions.json
add_child(kit.load_glb(path)); add_child(kit.furnish("place.json", true))   # true = collision
kit.weather("wetness", .8); kit.weather("puddles", .6)   # also rain, snow, sand; 0..1. Drying: wetness falls fast, puddles slowly
kit.set_night(1.0)
```
Signals: custom data r = 0 red, .25 amber, .5 green, .75 dark. Set with `multimesh.set_instance_custom_data`.

## Mesh channels, if you build your own road mesh
road: UV = (s, x from the left border of the lane strip), UV2 = (strip width, distance to kerb, capped at 2), COLOR8 = (left line style, right line style, use*255, surface 0 asphalt 1 gutter 2 bike 3 concrete 4 no lanes). marks add CUSTOM0 = (across, along, width, length), CUSTOM1 = (kind, variant, param, seed). pave: UV = (s, across), UV2 = (distance to kerb, seed), COLOR8 = (surface, tint, paint, 0).

## City factory tiles (rt/worldgen)
Wired in by rt/worldgen itself: `wg_tiles.py` calls `wg_props.Props(G, K)` (furniture on the real network, tested against carriageway, house walls, ramps and other items; free tree spots in `.trees`), `pack.gd` uses `road_wg`, `paint_wg`, `pave_wg` and the furniture GLBs from `res://streets`.
The factory's own files already contain the rest: `wg_ground.py` (lines through lane-count changes, rounded kerbs), `wg_tiles.py` (wear maps), `pack.gd` (furniture through `res://streets/street_tile.gd`: 64 m cells, three detail levels, lamp heads in group `p992_lamps` for rt/light). Pack with a renderer, never `--headless`.
**Measured streets:** `measured_<slug>.json` per street name, offsets in metres in the driving direction, + = right: `lanes` [u, width, direction], `ul`/`ur` kerbs, `lines` [u, white | yellow_dash | yellow_bike], `bands` [u0, u1, green] = cycle track, `humps` [u, spacing] = rubber separators, `edge_lines` (yellow left, white right), `no_parking`, `concrete`, `not` = map ways left alone, `pieces` = offsets map way by map way (MacArthur Causeway).
`street_paint.py` (called by `wg_ground.py`) draws cycle tracks with symbols, survey marks of the utilities and yellow kerbs. In the paint mesh grey = road white, yellow = road yellow, any other colour is shown as given; a kerb with a blue channel under 0.5 is painted.
`python3 check_measured.py miami` proves that all this is in the network and that lanes meet where map ways join. The lane data and the state cache change with these files: `wg_state.py` watches them.
**Pictures with costs:** `godot/route_shot.gd`, fixed driver's camera, app light and street lamps, prints draws, triangles and memory.
`steady.hold()` (called in `wg_net.py`) keeps the centre line in place when the map changes the lane count, and applies `measured_<slug>.json`: kerbs, lanes, parking and extra lines of streets read from aerial photographs. Painted parking bays: `cache/worldgen/<slug>/bays.json`.
Placement is cached in `cache/worldgen/<slug>/props.pkl` and rebuilt when rules, assets or roads change. Per district: `promenades`, `commercial_streets`; rules in `placement_rules.json` under the district slug.
**Scans:** `scans_use.json` says which rt/scans object stands in for which modelled one, how often (`mix`) and its turn. Build the ids with rt/scans, then `python3 scans.py`. KTX2 colour comes out of Godot 4.8 decoded twice (too dark); `street_tile.gd` takes the PNG instead.
**Brightness:** the app uses physical light units, so `EMISSION` is in nits. Lamps 30,000, signals 14,000 by day and 560 at night. In a scene without physical units set `nits` to about 0.0004.
`pave.gdshader` and `pave_wg.gdshader` are thin heads of `pave.gdshaderinc`: change that one. Surface 6 = gutter pan. `detail` 0 leaves out lids, cracks, chips and tilted slabs; `tint_line` and `tint_reach` (regions.json) = the one street whose slabs are coloured, as a line in the world, and how many metres to either side; everywhere else `plain_a`. Miami: Ocean Drive, 5th to 15th Street. `pack.gd` uses the same surface for `plaza`.
City tiles: pavement UV2 = (distance to the kerb, 1) with UV = (along, across) in the first 1.52 m, else (9, 0) with UV in the street grid; kerb and gutter UV2 = (metres from the middle of a street drain, 9 none, 20 inside; height share, 3 = ramp plate). All joints come from one length along the kerb ring (`Ground.along`), modulo 97.5 m.
`verge_wg.gdshader`: turf edges along kerbs and slabs within `Ground.VERGE` metres of the set path, node `verge` of a tile, real triangles, no shadow, no texture.
Test street without a city: `python3 pave_bench.py [--stand-in]` (checks), pictures `godot/pave_shot.gd`.
Things lower than 0.3 m (studs, leaves, humps) throw no shadow in the city tiles.
Shader check: `gdr --path godot -s test_shaders.gd`. Geometry and placement check: `python3 test_streets.py`.

## Road surface: values in regions.json, `road`
City tiles (`road_wg`, `paint_wg`): UV = (metres along, metres across; lane borders on multiples of 3.6), UV2 = lane direction, length 1 + trust (0 in junctions, driveways and old packs). Both come from `lane_uv.py`; `driven.gdshaderinc` draws seams, slabs, patches, tar, tyre paths and oil from them. `concrete` overrides `road` for the causeway and decks. New values: `tar`, `seam`, `strips`, `repairs`, `skids`, `slab`, `deck`. See DRIVEN.md. Test: `python3 test_lane_uv.py`.
`layer_a/b/old` scan numbers (8 = limestone: pale stone in worn binder, wide cracks patched at packing). Give all three the same number and the shader reads the scan once instead of three times. `layer_size` metres per tile, `grain` contrast of the stones (1 = as scanned), `relief` height of the stones, `polish` -1 dark to +1 pale wheel paths, `streaks` rubber drawn out along the lane (needs the wear map), `lane_tone` the driven width darker than parking and shoulders (city tiles), `mottle` large blotches, `night_grain` and `night_tint` contrast of the stones and colour under lamps (follow `p992_night`). Tiles of worn downtown streets carry `tone` in `tiles.json`: their `lane_tone`.
`fetch.py` writes the road scans also as `.mip`: own mipmaps, colour averaged as light, melted normals moved into roughness. `bake.gd` takes them when they are there. `assets.json`: `heal`, `flat`, `keep` per scan.
Numbers from JSON are decimals. `StreetKit.conv` turns them into whole numbers where the shader wants one; without that a saved material falls back to the shader's default. Always go through it.
`scan()` uses plain `texture()`: the software renderer has no anisotropic filter for `textureGrad` and blurs the road.
