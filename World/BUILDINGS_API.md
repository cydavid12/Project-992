# World/buildings.py API (owner w25)

Status: signatures below are stable. The last section says what has been built and rendered.
Files: `buildings.py` (Kit), `buildings_styles.py`, `buildings_civic.py`, `buildings_parts.py`, `buildings_shops.py`, `buildings_dress.py`, `buildings_mesh.py`, `buildings_light.py`, `buildings_tex.py` (no Blender);
`buildings_mat.py`, `buildings_bpy.py`, `buildings_sheet.py` = test scenes (Blender).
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
- Wall textures are laid out in metres from the building origin along each wall, so brick and stone courses run unbroken through separately built pieces.

## Kit
| Call | Purpose |
|---|---|
| `Kit(name, seed=0, route=None)` | `route` = list of [x,y,z]; used for LOD and nothing else |
| `add(style, at, yaw=0, **params) -> Building` | One building. Result has `.height`, `.width`, `.depth`, `.lod`, `.anchors` |
| `street(line, side, styles, floors=None, gap=0, setback=0, width=None, **params) -> [Building]` | Terrace of buildings along a polyline. `side` is the side of the travel direction the buildings stand on; fronts face the line. Party walls are left blank when `gap` < 1 m |
| `skyline(centre, radius, count, styles=None, height=(60,240), keep_clear=None, **params)` | Far towers, LOD 3. `keep_clear` = list of (bearing_rad, half_width_rad) view corridors, bearing measured from +X |
| `part(name, at, yaw=0, **params)` | One loose kit piece |
| `build()` cost | One shell object per building plus one instanced point cloud per distinct piece (about 90-240 objects per scene) |
| `lights() -> [dict]` | Real light anchors `{pos, dir, color, watts, size, kind, on, off}` for shopfronts, lamps and signs. Recipes choose which nearby ones become lamps |
| `stats() -> dict` | Unique and instanced triangle counts, instances, buildings by LOD |
| `build(collection=None) -> {name: object}` | Creates objects, all prefixed `BLD_<kit>_` |

### Common `params`
`width, depth, height, floors, floor_h, seed, lod ("auto"|0|1|2|3), wall, tint, trim, accent, use, lit, ground, rooftop, blank, form, stilts, sign, snow, roof`
- `snow`: depth in metres of the drift on pitched roofs (`chalet alpine_hotel rorbu farmhouse barn shed amalfi roof="tile"`), real geometry. `set_env(snow=)` only whitens upward faces.
- `wear`: 0 new .. 1.5 neglected; `None` = the style's usual age with some spread. Drives plaster repairs, cracks, damp, salt, stains and rust, together with `set_env(grime=)`.
- `clutter`: `False` = none, a number scales it (1 = normal). Air conditioners, washing, cables, pots, roof plant, and goods on the pavement up to 1.3 m from the wall: use `clutter=False` where people walk close to the front.
- `sign`: text, `None` (invented generic word such as DELI or SOLANA) or `False` (none). `roof` (amalfi): `"terrace" "tile" "vault"`. `form` (glass_tower): `slab taper setback twist round chamfer lens soft`.
- `height` sizes towers, `shed`, `clock_tower`, `condo`.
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
| `gothic` | Granite block with pointed windows, stepped buttresses, pinnacles, spouts and a steep slate roof with dormers | 24 x 20 x 6 | Nocturne |
| `gothic_tower` | Stone skyscraper, two setbacks with pinnacles, lit lantern, crocketed spire; `height=` | 28 x 28 | Nocturne |
| `courthouse` | Granite courthouse, portal steps, rose windows, one spire cloven in two; `height=78` | 46 x 34 | Nocturne |
| `station` | Terminus: great arched window, two clock towers, iron canopy, glazed roof; `sign=` | 64 x 30, `height=24` | Nocturne, New York |
| `theatre` | Bulb-lit marquee with lettering, tall blade sign, poster cases, three front designs; `sign=` is the house name | 17 x 30 x 4 | New York, Nocturne |
| `clock_tower` | Pale stone clock tower with belfry; `height=` | 9 x 9, 48 m | Nocturne, Alps (`height=22`) |
| `rowhouse` | Brownstone/brick terrace house with stoop | 6.4 x 14 x 4 | Nocturne, New York |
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
`pot_plant(size)` `flowers()` `garage_door(w, h)` `canopy(w, d)` `ac_unit` `stoop` `clock_face(r)`. Main parameters: `window(w, h, kind="sash|casement|arched|pointed|steel|fixed|shuttered")`, `shopfront(w, h)`, `balcony(w, d, rail="iron|solid|glass|timber")`,
`fire_escape(floors, floor_h, w)`, `cornice(length, kind="classical|metal|simple|deco")`, `awning(w)`, `dock_crane(height)`, `viaduct_bay(span, height, width)`.

Shops and street: `shopfront(w, h, trade=, seed=)` with trades `deli grocer wine bakery books florist fashion tailor shoes hardware records cafe eat barber laundry pharmacy`;
`pavement(kind=, seed=, w=)` with kinds `bags bins crates flowers tables board standpipe planter wood scooter`; `split_ac` `cables(w)` `laundry(w)` `meter_box` `blade_box` `marquee(w, d)` `blade_sign(h)` `poster_case(n)`
`street_awning(w, d)` (hotel canopy to the kerb) `billboard(w, h, n)` `ac_rack` `roof_pipe` `pinnacle(h)` `gargoyle` `rose(r)` `glass_canopy(w, d)`. `window(..., swing=(left, right))` turns shutters: 0 flat on the wall, 180 shut.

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
Interiors are parallax-mapped in the pane shader, so they are correct from outside but are not rooms you can enter. Shop, hotel and inn signs carry invented generic words only.
Building bases are flat, with a 1.2 m footing below ground (not on towers or stilts): on slopes set `at` z to the lowest front ground level and hide the uphill side in terrain.

## Lighting and exposure
- `pixel` in `set_env` is the angle of one picture pixel in radians, `36 / lens_mm / picture_width`. Default .00055 (2560 px, 25 mm). **Set it for other lenses or sizes**: facade lines and lit floors are filtered with it, which keeps far towers calm.
- By day use `gain` about .3, so that rooms do not outshine the sky.
- Theatre bulbs chase slowly by frame number (36-frame cycle, so 1800-frame loops close).
- `B.set_env(frame=None, hour, wet, snow, grime, gain, pixel)`; with `frame` it also keyframes. `gain` scales all windows, signs and lamps together.
- Panes do not light the street (their emission is not sampled, to save noise). Place area lamps from the nearest 20-30 entries of `Kit.lights()`; about 0.8 x `watts` suited the New York night test.
- Street lamps are not included.


## Report, second pass, 2026-12-24
Sheet: `Handoff/renders/buildings2/sheet.jpg` (before and after per city). Repeat it with `World/buildings_sheet.py`.
**Works.** Towers with floor plates, tenant lighting, five cladding systems, crowns and lobbies; 16 shop trades with real window goods; plaster and stain wear; theatre, gothic, courthouse, station.
Of 53 New York shop windows none repeats (4 names do). Building code from the Dubai, Nocturne and New York branches ran unchanged; the calls of Miami and Amalfi were copied into a test and passed.
**Measured** (640 px, 16 samples, 1 thread, 3 jobs at once): New York 300 m street 1.17 GB for one shot, 1.24 GB after a second one in the same process; Dubai 0.97, Miami 1.01, Amalfi 0.92, Alps 0.80, Nocturne 0.96 GB. Build 4-20 s, shot 24-105 s.
Dubai skyline moving, 5 frames: flicker 33% lower at night, unchanged by day.
**Weak.** New York is just over 1.2 GB with several shots. Mannequins and tables are simple at 8 m. Station hall behind its window is only panels. Alpine and Miami wear is mild. The courthouse spire reads as split only from the front; seen along its street it looks like one spire, so turn its front to the camera.
**Never checked.** Renders inside a location, moving street shots, snow, 2560 px, level 1 on its own, wet views other than New York, Mac speed.
