# Road and tunnel API v1 (owner w23)
Status 2026-12-24: all modules exist and have been previewed at 480-800 px (dry, wet, snow, three linings, headwall portal, masonry and arch bridges). Built but not yet viewed: hood portal, box section, jet fans, beam, box, truss and suspension bridges, kerbs, drains.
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

* **wear** (optional, default 1): `0` = new road, number = amount, or `{"level":1,"tar_long":..,"tar_cross":..,"crack_long":..,"crack_cross":..,"net":..,"cut":..,"panel":..,"cover":..,"skid":..,"spot":..,"stones":..,"leaves":..,"weeds":..,"spill":..}` (pieces per 100 m; stones, leaves, weeds per metre of edge). Defaults per place: `road_decals.DENSITY`.

## Wear, litter and the photographed surface
* `python3 World/road_fetch.py` once per machine: two CC0 asphalt scans (59 MB download, 23 MB kept) become `cache/ambientcg/road_detail.png`. Without it the stones are procedural and the picture differs: every machine that renders one film needs the same state.
* `build_road` also returns `W992_<id>_Wear_<s>` (sealed and open cracks, crazing, resurfaced lanes, trenches, covers, oil drops, tyre marks) and `W992_<id>_Litter_<s>` (soil over the broken edge, stones, leaves, weeds). They follow `seed`, fit the lap, and stay out of the shared link section. `surf.point` does not know them (at most 5 mm high, stones and plants more).
* Wear uses the road's own material with feathered attributes `tar crack rub tone`; a material of your own that ignores them shows none of it. Copies of `AsphaltWorn` keep working.
* Colour comes from `road_build.REGIONS[slug]` (stone, binder, dust, sand film). Do not tint or polish the road again in the location; pass `slug=` when calling `road_build.asphalt` yourself.
* A carriageway with `surface: concrete` now uses `W992_RoadConcrete` (sawn joints about every 4.6 m). `W992_Concrete` is for structures only.
* Vertex attribute `tile`: scan coordinates, whole tiles per lap.

## Loops (60 s drives)
Set `"loop": true` on a segment. The end must be the start moved by a rigid step (a straight run is fine): begin and end with 3 collinear points over 40 m or more, the same grade, heading and lane widths. **Total turn must be 0 or 360 degrees**, or the sun and sky jump. No link tunnel inside a loop; keep bridges and internal tunnels 14 m from the ends, or cover the whole lap with `s0: 0, s1: length`. `validate` reports every mismatch (`check_loop`).
* Lap length: speed x 60 s, e.g. about 1,320 m at 22 m/s. Drive exactly `surf.length` per loop.
* Dashes, posts, drains, studs, barrier posts, undulation and textures are fitted to a whole number per lap (spacing changes by a few percent at most).
* `s` is free: `point`, `frame`, `ego_pose`, `lane_center`, `dist` accept `s < 0` and `s > length`. `surf.c.matrix(k)` is the 4x4 that moves lap 0 to lap k: **scenery must be repeated with it** so that the view over the seam matches.
* `build_road(surf, s_range=(-200, surf.length + 600))` adds neighbouring laps as linked copies (same mesh data).
* For your own seam-free textures use the `rc` attribute (below) instead of world position.

## Link tunnels and the shared dark middle
Every location ends in a `link_out` tunnel and starts in a `link_in` tunnel. They meet at the JOIN, in the centre of the shared dark middle. Constants are in `tunnel.LINK`:
| | |
|---|---|
| dark half | last 40 m of `link_out`, first 40 m of `link_in`; lamps off, reflectors only |
| taper | the 80 m next to it: lanes, shoulders, kerbs, lining all ease to the shared section |
| shared section | ONE 4.0 m lane, ego centred in it, straight, level, bank 0, 22.2 m/s; 0.75 m shoulder, 0.3 m gutter, 0.75 m walkway each side |
| tunnel length | about 130 m mouth to join (6 s at 22.2 m/s; the clip is 12 s, its other 6 s are open road) |
The ego lane keeps its own line, so the join is matched on the EGO lane centre: place the next segment so both ego lines meet there (`check_join` tests this).
What you must supply: centreline straight and level for the 120 m next to the join. The module does the tapers. For `link_out` the join is the segment END, for `link_in` the segment START, and `s0`/`s1` is the mouth. The single symmetric lane is what hides a traffic-side change. Oncoming (`dir:-1`) lanes must reach width 0 before the mouth (use width keyframes behind a splitter or a separate tube); `validate` reports it if not.
Camera and exposure at the join are not defined here; follow w11's schema.

Tunnel fields: `role` `link_out|link_in|internal`, `s0`,`s1`, `lining` `concrete|tiled|rock`, `shape` `box` (default arched), `wall`, `crown`, `power` (section in metres above the walkway), `portal` `headwall|hood`, `portal_material` `Concrete|Stone`, `lamp` `strip_cool|strip_warm|flood_sodium`, `lamp_scale` (1; one value per segment), `day_boost` (above 1 doubles the lamps for 60 m by the mouths), `fans` (spacing in m, 0 = none), `handrail`, `cables`. Defaults come from the location (`tunnel.LOCATIONS`). In a link each half changes from its own lining to the shared concrete lining ring by ring through the taper, so the dark section is identical on both sides whatever the two locations use. Keep `handrail` and `cables` on in links.

## Python
```python
import road, road_build, tunnel
seg  = road.load_segment("route.json", "alps-a1")   # or road.Segment(dict)
surf = road.Surface(seg)
print(road.validate(surf))                          # list of problem strings, [] = ok
objs = road_build.build_road(surf, quality="draft", s_range=(0,400), focus_s=None,
                             ground=None, origin=(0,0,0), collection=None, materials=None,
                             state="dry", barriers=True)
road_build.set_state("wet")                         # or dry|damp|snow, or wet=0..1, snow=0..1
```
Weather: value nodes `W992_wet` and `W992_snow` in every ground material can be keyframed. Tunnels stay dry. Snow is shading only (no height). `quality` has no effect yet; leave `focus_s` at None for a moving camera.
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
| `tunnel.layout(surf, t)` | dict `lamps, reflectors, brackets, rails, fans` of 4x4 matrices; t = an entry of `surf.seg.tunnels` |

## Signs
Tunnels are sign-free. Locations add their own signs.

## Mesh attributes and materials
UVMap is metres (u, 3D distance). Road point attributes: `wear` (tyre tracks), `oil`, `wet` (water potential), `dust`, `plow`, all 0..1. Also `cover` (1 inside a tunnel), `link` (1 in the shared section), `seam` (m to the paving joint). Paint: `paint_wear`. Lining: `hgt` (m up the wall), `rv` (ring number). Every mesh has `rc`: the metre UV wrapped on a cylinder, one turn per lap, so any 3D noise driven by it closes exactly; link halves count it from the join. Rotate it off the noise axes (see `N.rc`) or the surface shows bands.
Materials are named `W992_<name>`: AsphaltDark/Worn/Coarse, Concrete, PatchAsphalt, Bitumen, Gutter, Kerb, Path, Verge, PaintWhite, PaintYellow, Steel, CastIron, Rubber, Stone, Timber, Reflector, ReflectorAmber, StoneDressed, LiningConcrete, LiningRock, LiningTile_<slug>, LampHousing, Lamp_<type>, PipeRed, Pit.
Lamps are emissive meshes (no light objects). Reflectors have a faint constant glow because Cycles does not model retroreflection.
Collision sampling and mesh vertices share one function. Between vertices the detailed mesh is designed to stay within about 1.5 mm vertically, except inside grate openings and expansion-joint gaps, which the sampler bridges over.

**Past an end (non-loop segments).** `point`, `frame`, `ego_pose` and `dist` accept stations before 0 and beyond `length`: the path runs straight on with the end tangent, end cross-section and end normal. No road mesh exists there.
