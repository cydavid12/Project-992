# Road and tunnel API v1 (owner w23)
Pure numpy (no bpy): `road.py`, `road_mesh.py`, `road_bridge.py`, `tunnel.py`. Blender only: `road_build.py`. Put `World/` on `sys.path`.

## Conventions
Metres, radians, m/s, Z up. `s` = station: PLAN (horizontal) arc length from the segment start. `u` = lateral offset, **+ is the driver's right**; u=0 is the control-point line, which is the middle of the total lane width.
`yaw` = Blender `rotation_euler.z` (0 faces +Y, left turn is positive). `kappa` = dyaw/ds, so **left turns are positive**. `bank` > 0 means the **right side is lower** (correct for a right turn). `grade` = dz/ds.
Lateral positions are horizontal and height is vertical, so `z = height(x, y)` is single valued.

## route.json
```json
{"schema": 1, "units": "m", "location": "alps", "segments": [{
  "id": "alps-a1",
  "control_points": [[0,0,0],[0,40,0.4],[6,95,1.2]],
  "traffic_side": "right",
  "lanes": [{"id":"L1","width":3.25,"dir":-1,"use":0.6}, {"id":"R1","width":3.25,"dir":1,"use":0.8}],
  "ego_lane": "R1",
  "shoulder": {"left":0.5,"right":0.75},
  "bank": "auto",
  "speed_limit": 22.2,
  "entry": {"tangent":[0,1,0.01], "bank":0.0}, "exit": {"tangent":[0.2,0.98,0.02], "bank":0.0},
  "surface": "asphalt_worn", "marking_style": "ch",
  "edges": {"left":{"kerb":"none","verge":1.5}, "right":{"gutter":0.3,"kerb":"barrier","path":1.8}},
  "barriers": [{"type":"wbeam","side":"right","s0":120,"s1":480}],
  "bridges": [{"type":"arch","s0":500,"s1":620,"ground":-38}],
  "tunnels": [{"id":"alps-out","role":"link_out","s0":900,"to":"amalfi"}]
}]}
```
Only `id` and `control_points` are required. Every other field has a default.
* **control_points**: the curve passes through every point (C2 cubic spline, continuous curvature). Space them 25-80 m apart, 8-15 m in hairpins; keep neighbouring gaps within about 3:1. **Begin and end each segment with 3 collinear points covering 40 m or more at constant grade**, so joins have zero curvature. At a join repeat the position and give the same `tangent` in `exit` and the next `entry` (any length, z included = grade).
* **lanes**: ordered LEFT to RIGHT as the ego driver sees them. `dir` 1 = ego direction, -1 = oncoming. `width` is a number or `[[s,w],...]` keyframes (eased) for lanes that open or close. `use` 0..1 drives wear and ruts. Also accepted: `"lanes": 2` with `lane_width`/`lane_widths` (all dir 1).
* **shoulder**: number, `[left,right]` or `{left,right}`. **bank**: `"auto"` (from curvature and speed, max 0.08), number, or `[[s,rad],...]`. Auto bank eases to `entry.bank`/`exit.bank` (default 0) over 30 m.
* **edges.left/right**, from the lane outward: shoulder, `gutter` (m, 0 = none), `kerb` `none|barrier|mountable|flush`, `kerb_height`, `path` (pavement width m), `verge` (m), `verge_slope` (rise/run, default -0.06).
* **surface**: `asphalt_dark|asphalt_worn|asphalt_coarse|concrete`. **marking_style**: `eu ch it no is jp us uae shared none`; dimensions are approximations, not verified standards.
* Optional: `crown` (0.02), `roughness` (1.0 = about 2.5 mm undulation), `seed`, `drain_spacing` (30; 0 = off), `kerb_drops` `[{side,s0,s1}]`, `patches` (`{"per_km":6}` or `[{s0,s1,u0,u1,"unpainted":false}]`), `studs` (true/false), `posts` `{"type":"eu|snow_pole|jp","spacing":50}`.
* **marks**: `{"type":"stop_line","s":..,"dir":1}`, `{"type":"crosswalk","s":..,"length":3}`, `{"type":"arrow","s":..,"lane":"R1","kind":"straight|left|right"}`, `{"type":"polygon","points":[[s,u],...],"color":"white|yellow"}` (convex).
* **barriers.type**: `wbeam jersey stone rail timber noise`. `offset` = metres outward from the kerb/gutter edge (default 0.35), `sink` = buried end terminals.
* **bridges.type**: `beam box arch masonry suspension`. `ground` = z number, `[[s,z],...]`, or pass `ground=callable(x,y)->z` to `build_road`. Also `pier_spacing`, `depth`. Rails are added unless `"rail": null`.

## Link tunnels and the shared dark middle
Every location ends in a `link_out` tunnel and starts in a `link_in` tunnel. They meet at the JOIN, in the centre of the shared dark middle. Constants are in `tunnel.LINK`:
| | |
|---|---|
| dark half | last 40 m of `link_out`, first 40 m of `link_in`; lamps off, reflectors only |
| taper | the 80 m next to it: lanes, shoulders, kerbs, lining all ease to the shared section |
| shared section | ONE 4.0 m lane, ego at **u=0**, straight, level, bank 0, 22.2 m/s; 0.75 m shoulder, 0.3 m gutter, 0.75 m walkway each side |
| minimum tunnel | 200 m mouth to join; 300 m or more recommended |
What you must supply: centreline straight and level for the 120 m next to the join. The module does the tapers. For `link_out` the join is the segment END, for `link_in` the segment START, and `s0`/`s1` is the mouth. The single symmetric lane is what hides a traffic-side change. Oncoming (`dir:-1`) lanes must reach width 0 before the mouth (use width keyframes behind a splitter or a separate tube); `validate` reports it if not.
Camera and exposure at the join are not defined here; follow w11's schema.

Tunnel fields: `role` `link_out|link_in|internal`, `s0`,`s1`, `from`,`to` (location slugs, choose the linings), `portal` `headwall|hood`, `portal_material`, `lamp_scale` (1), `day_boost` (1 = off, 2-3 by day). Links blend lining 0 to 0.5 outbound and 0.5 to 1 inbound, replacing whole panels one by one.

## Python
```python
import road, road_build, tunnel
seg  = road.load_segment("route.json", "alps-a1")   # or road.Segment(dict)
surf = road.Surface(seg)
print(road.validate(surf))                          # list of problem strings, [] = ok
objs = road_build.build_road(surf, quality="draft", s_range=(0,400), focus_s=120,
                             ground=None, origin=(0,0,0), collection=None, materials=None)
```
`build_road` builds road, markings, drains, patches, barriers, bridges and tunnels and returns `{name: object}`. `focus_s` picks chunk detail (within 25 m, 150 m, beyond). `origin` is subtracted from world positions: **rebase so the camera is within about 1 km of 0** for float32 precision. `materials` = `{name: bpy material}` overrides.

Surface queries take scalars or arrays:
| Call | Returns |
|---|---|
| `surf.length`, `surf.dist(s)`, `surf.s_at_dist(d)` | plan length; true 3D distance and inverse (use for wheel rotation) |
| `surf.frame(s)` | dict `pos, yaw, tangent, right, up, kappa, grade, bank` |
| `surf.point(s,u)` | xyz on the finished surface |
| `surf.height(x,y,s_hint=None)`, `surf.normal(x,y,s_hint=None)` | z; unit normal |
| `surf.sample(x,y,s_hint=None,z=None)` | dict `z, normal, s, u, lane, zone, grip, wet, inside`; pass `s_hint` or `z` where a road crosses itself |
| `surf.lane_center(lane_id,s)`, `surf.ego_pose(s)` | u; dict pos/yaw/pitch/roll for the car origin |
| `surf.side(side,s)` | distances from u=0 to `lane, shoulder, gutter, kerb, path, verge` outer edges |
| `surf.corridor(x,y)` | dict `s,u,z,outside`; for terrain: `outside`<=0 is road, `z` is edge height. Keep terrain 0.3 m below z inside, blend outside |
| `surf.bridge_mask(s)`, `surf.tunnel_mask(s)` | bool; terrain should not follow the road there |
| `tunnel.layout(surf, spec)` | dict `lamps, signs, reflectors, fans` with positions and matrices |

## Signage slots
`tunnel.layout(...)["signs"]` gives `{id, kind: destination|exit|sos, matrix (4x4, local +X = reader's right, +Y = up, +Z = to the reader), size [w,h], hint}`. `build_road` makes a blank framed panel and an empty `W992_Slot_<id>`. Parent your text to the empty at local z = +0.002.

## Mesh attributes and materials
UVMap is metres (u, 3D distance). Road point attributes: `wear` (tyre tracks), `oil`, `wet` (water potential), `dust`, `plow`, all 0..1. Paint: `paint_wear`. Lamps: `lamp_on`.
Materials are named `W992_<name>`: AsphaltDark/Worn/Coarse, Concrete, PatchAsphalt, Bitumen, Gutter, Kerb, Path, Verge, PaintWhite, PaintYellow, Steel, CastIron, Rubber, Stone, Timber, Reflector, ReflectorAmber, Lining_<slug>, Lining_shared, LampHousing, Lamp_<slug>, SignBlank, Pit.
Collision sampling and mesh vertices share one function. Between vertices the detailed mesh is designed to stay within about 1.5 mm vertically, except inside grate openings and expansion-joint gaps, which the sampler bridges over.
