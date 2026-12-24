# World/buildings.py API (owner w25)

Status: signatures below are stable. The verification section at the end says what has actually been built and rendered.
Tokyo-specific architecture lives in w09's module, not here.

## Quick start
```python
import sys; sys.path.insert(0, "/home/user/project-992/World")
import buildings as B

kit = B.Kit("newyork", seed=1912, route=centreline_pts)      # route optional: drives automatic LOD
kit.add("tenement", at=(12, 40, 0), yaw=B.face(12, 40, 0, 40), width=7.6, floors=5, ground="shop")
kit.street([(14, 0, 0), (14, 180, 0)], side="right", styles={"tenement": 3, "prewar": 1}, floors=(4, 9))
kit.part("water_tower", at=(30, 60, 24.5))
objs = kit.build(collection)                                  # the only call that needs Blender
B.set_env(hour=21.5, wet=0.8, snow=0.0, grime=0.5)            # keyframable, no rebuild
```
Everything before `build()` is plain Python + numpy, so recipes can be loaded and checked without Blender. Same seed, same result.

## Conventions
- Metres, Z up. `at` is the **centre of the front facade at pavement level**. At yaw 0 the front faces **-Y** and the building
  extends to +Y (depth) and to +/-X (width/2). `yaw` is radians, counter-clockwise from above.
- `B.face(x, y, tx, ty)` gives the yaw that turns the front at (x,y) towards point (tx,ty).
- Parts use the same frame: origin on the wall plane, outward = -Y, X right as seen from the street, Z up.
- Wall textures are projected from world position, so brick and stone courses run unbroken through separately built pieces.

## Kit
| Call | Purpose |
|---|---|
| `Kit(name, seed=0, route=None)` | `route` = list of [x,y,z]; used for LOD and nothing else |
| `add(style, at, yaw=0, **params) -> Building` | One building. Result has `.height`, `.width`, `.depth`, `.lod`, `.anchors` |
| `street(line, side, styles, floors=None, gap=0, setback=0, width=None, **params) -> [Building]` | Terrace of buildings along a polyline. `side` is the side of the travel direction the buildings stand on; fronts face the line. Party walls are left blank when `gap` < 1 m |
| `skyline(centre, radius, count, styles=None, height=(60,240), keep_clear=None, **params)` | Far towers, LOD 3. `keep_clear` = list of (bearing_rad, half_width_rad) view corridors, bearing measured from +X |
| `part(name, at, yaw=0, **params)` | One loose kit piece |
| `lights() -> [dict]` | Real light anchors `{pos, dir, color, watts, size, kind, on, off}` for shopfronts, lamps and signs. Recipes choose which nearby ones become lamps |
| `stats() -> dict` | Unique and instanced triangle counts, instances, buildings by LOD |
| `build(collection=None) -> {name: object}` | Creates objects, all prefixed `BLD_<kit>_` |

### Common `params`
`width, depth, floors, floor_h, seed, lod ("auto"|0|1|2|3), wall, tint, trim, accent, use, lit, ground, rooftop, blank`
- `wall`: material name (table below). `tint`, `trim`, `accent`: linear RGB tuples for wall, stone/wood trim, shutters/doors/awnings.
- `use`: `"home" "office" "hotel" "shop" "industry" "vacant"`: selects the lit-window timetable. `lit`: 0..1.5 multiplier on how many windows ever light.
- `ground`: `"shop" "lobby" "door" "garage" "plain"`.
- `blank`: set of sides without openings, from `"left" "right" "back"` (left/right as seen facing the front from the street).
- `rooftop`: `True`, `False`, or a list of piece names. Unknown keywords raise `TypeError`; unknown styles raise `KeyError`.

## Styles
| Style | What it is | Default W x D x floors | Suggested use |
|---|---|---|---|
| `granite_block` | Dark dressed-granite commercial block, arched ground floor, bronze cornice | 22 x 18 x 6 | Nocturne |
| `press_building` | Older newspaper/office block, big triple windows, roof sign frame, no lettering | 26 x 20 x 7 | Nocturne |
| `station` | Arched hall, bronze barrel roof, clock | 60 x 28 x 1 | Nocturne |
| `clock_tower` | Pale stone clock tower with belfry; `height=` | 9 x 9, 48 m | Nocturne, Alps (`height=22`) |
| `courthouse` | Split twin-spire courthouse, stepped Gothic mass | 44 x 30, 92 m | Nocturne |
| `gothic` | Gothic stone building, buttresses, pointed windows, steep slate roof | 18 x 24 x 3 | Nocturne, Alps |
| `rowhouse` | Brownstone/brick terrace house with stoop | 6.4 x 13 x 4 | Nocturne, New York |
| `tenement` | Brick walk-up with fire escape and pressed-metal cornice | 7.6 x 20 x 5 | New York |
| `prewar` | Masonry apartment house with setbacks, awning, water tower | 24 x 22 x 14 | New York |
| `deco_tower` | Stepped limestone skyscraper with vertical piers and crown | 36 x 36 x 38 | New York |
| `warehouse` | Brick or concrete loft, steel multi-pane windows, loading dock | 30 x 24 x 4 | Nocturne, New York, Miami port |
| `shed` | Corrugated steel port shed with roller doors | 36 x 20 x 1 | Ports, docks |
| `glass_tower` | Unitised curtain-wall tower; `form="slab" "taper" "setback" "twist"` | 34 x 34 x 40 | Dubai, Miami, New York |
| `super_tower` | Tapering tri-lobed supertall with spiral setbacks and spire; `height=828` | about 100 m wide base | Dubai |
| `condo` | White slab-balcony residential tower | 30 x 20 x 22 | Miami, Dubai marina |
| `deco_hotel` | Pastel seafront hotel, eyebrows, central fin, rounded corners, porch canopy | 18 x 26 x 3 | Miami |
| `canal_house` | Low stucco or modern waterside house, carport | 16 x 12 x 2 | Miami, Dubai |
| `amalfi` | Plaster house, arched loggia, shutters, balcony, terrace or barrel roof | 9 x 9 x 3 | Amalfi |
| `amalfi_church` | Small church with tiled dome and bell tower | 13 x 24 | Amalfi |
| `chalet` | Stone base, timber upper floors, deep snow-ready gable, carved balcony | 12 x 11 x 3 | Alps |
| `alpine_hotel` | Rendered inn with shutters and timber top floor | 18 x 13 x 4 | Alps |
| `rorbu` | Red fishing cabin on stilts, white trim; `stilts=1.8` puts `at` z at floor level minus stilts | 6 x 9 x 1.5 | Norway |
| `farmhouse` | Corrugated-clad farmhouse, coloured roof | 8 x 11 x 2 | Iceland, Norway |
| `barn` | Low concrete and corrugated barn | 11 x 24 x 1 | Iceland |

## Loose parts (`kit.part`)
`window` `door` `shopfront` `balcony` `fire_escape` `cornice` `awning` `water_tower` `hvac` `vent` `duct` `chimney` `antenna` `skylight` `bulkhead`
`satellite_dish` `solar_thermal` `parapet_urn` `pergola` `dock_crane` `viaduct_bay` `downpipe` `wall_lamp` `roof_sign_frame`.
Main parameters: `window(w, h, kind="sash|casement|arched|pointed|steel|fixed|shuttered")`, `shopfront(w, h)`, `balcony(w, d, rail="iron|solid|glass|timber")`,
`fire_escape(floors, floor_h, w)`, `cornice(length, kind="classical|metal|simple|deco")`, `awning(w)`, `dock_crane(height)`, `viaduct_bay(span, height, width)`.

## Wall materials
`brick_red brick_brown brick_buff brick_painted granite_dark limestone sandstone rubble_stone stucco concrete timber_red timber_dark timber_log corrugated precast_white tile_dark`

## Lit windows by hour
Each window carries its own evening interval and optional early-morning interval. `B.set_env(hour=...)` only changes one number, so a window goes on once
and off once instead of flickering, and keyframing the hour works. `B.lit_fraction(use, hour) -> 0..1` returns the expected share without Blender.
Hour is local solar-clock time, 0..24. Windows are not tied to the sun position; the recipe supplies both.

## LOD
0: under 40 m from the route. Bevelled geometry, reveals, frames, sills, mullions. 1: 40-160 m. Same silhouettes and reveals, no bevels, simpler rails.
2: 160-600 m. Shallow openings with panes only. 3: over 600 m. Mass only, window grid in the shader, same lit timetable. Tune with `B.LOD_RANGES`.

## Limits
Interiors are parallax-mapped in the pane shader, so they are correct from outside but are not rooms you can enter. No legible lettering is generated.
Building bases are flat: on slopes set `at` z to the lowest front ground level and hide the uphill side in terrain.
