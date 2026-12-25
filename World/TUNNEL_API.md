# Tunnel links API v1
Ten themed link tunnels. `tunnel_theme.py`, `tunnel_sign.py`, `tunnel.py`: numpy only. `tunnel_build.py`: Blender. `tunnel_mouth.py`: the land around a mouth. `tunnel_check.py`: checks without Blender (about a minute).
Order: tokyo, nocturne, norway, iceland, swiss-alps, amalfi, elysium, miami, dubai, new-york, back to tokyo.

## Use
```python
import road, tunnel_build                      # World/ on sys.path
surf = road.Surface(road.load_segment("route.json", "nor-c2-bore"))      # has a link_out or link_in tunnel (ROAD_API.md)
objs = tunnel_build.build_link(surf, origin=(0, 0, 0), collection=None,  # replaces build_road for this segment
                               continuation=True,                        # what is visible past the join
                               next_surf=None, outside=None, light_scale=1.0, match=None)   # other keywords go to build_road
```
`build_link` sets `style: "themed"` on the segment's tunnels, builds road and tunnel, adds area lights and turning fans, gives road faces inside the bore a light material, and returns `{name: object}`.
**Use it for all ten places or none:** the dark section of a themed half does not match an unthemed one.

* `next_surf`: the neighbour's own link segment as a `Surface`, for exact widths past the join. Default: a plain straight stand-in with the neighbour's theme.
* `outside`: `((r, g, b), radiance)` of the daylight at the far mouth in a departure clip. **Match it to the next place's arrival clip.** Defaults: `tunnel_build.OUTSIDE`, by the light each place is filmed in (night: tokyo, nocturne, norway, new-york; dawn: iceland; golden: dubai; day: the rest).
* **Loops:** lamps and fans are made for every lap that `s_range` covers. Do not copy them yourself: they would shine twice.
* `match=loop_surf` (or `(loop_surf, tunnel_id)`): for a link that shares its mouth with the loop's own `internal` tunnel. Lamps, rock, joints and fittings of the outer zone then stand where the loop's do, and the overhead sign is left out (`tunnel_theme.twin(..., sign=True)` keeps it). In a departure also call `tunnel_build.reveal(surf, objs, x)` per frame, x easing 0 to 1 over the first 2-4 s: at 0 the next place's lamps have this place's colour and the far glow is out. The link still runs straight where the loop bends, so the deepest part keeps a small difference.
* `light_scale`: all lamps. Lamps were set for AgX, exposure 0.3; use the location's exposure curve on top.
* `from`/`to` on the tunnel override the neighbours. Fields `wall`, `crown`, `power`, `portal` still work.
* `role: "internal"` with `style: "themed"` gives the whole bore the place's own lining. In a loop keep it clear of the lap seam: baked textures repeat every 10 m and 40 m, not per lap.

## Existing callers
`tunnel.py` without `style` gives exactly the same meshes and layout as before. To make such a tunnel cheaper, after `build_road` call `tunnel_build.relight(surf, objs, origin=origin)`: one area light per lamp and the light road material.

## Layout, d = metres from the join
| d | lining | lamps |
|---|---|---|
| 0-45 (walls 0-50) | neutral concrete, identical for every link | off, reflectors only |
| 45-90 (walls 50-75) | the NEXT place, in both halves | next place |
| beyond, to the mouth | outbound: the place being left. Inbound: the next place | same |

Ribs cover each change. A tunnel longer than 130 m keeps its own lining for the extra length; a shorter one compresses the outer zone.
Signs name the next place as the place before it would write it: overhead at d = 107 (or 9 m inside a shorter bore) and a small plate at d = 59.

## Mouths: set the tunnel into your place
`tunnel_mouth.py` (numpy) and `tunnel_build.build_mouth` make the land and walls around a mouth: slopes over and beside the bore, retaining walls, drifts, a service building over city mouths. **You provide the land around it.**
```python
land = terrain.Terrain(...); land.fit_to_route(surf, 120); land.carve_surface(surf)      # as in TERRAIN_API.md
objs = tunnel_build.build_link(surf, origin=org, state="snow", mouth=dict(
    ground=lambda x, y: land.height(x, y) + .12,   # world x, y -> z; the kit's outer rim blends to it
    snow=.8, sand=0, vegetation=lib))              # or mouth={} for the place's default without land
land.build(...)                                    # your terrain runs on beneath the kit
objs, hooks = tunnel_build.build_mouth(surf, surf.seg.tunnels[0], origin=org, ground=..., kind=("rock_cut", "sea_wall"))   # the same, on its own
```
1. **Kind**, one name or `(left, right)` looking along the road: `rock_cut`, `hillside`, `dune`, `street` (city, embankment), `sea_wall`. Defaults: `tunnel_mouth.PLACES`. `street` and `sea_wall` ignore `ground`: put your buildings, deck or sea against `hooks["crest_z"]` and `hooks["rim"]`.
2. **Local materials:** `materials=dict(face=, top=, wall=, cope=, facade=)` with any `TO_*` name from `tunnel_build.SURF`. Match `top` to your ground.
3. **Size:** `reach` 46 m along the road, `width` 30 m to each side. Give the segment that much open road before the mouth.
4. **Hooks** (world coordinates): `rim` outline; `keep_out` road polygon for your plants and props; `plants` points (`crest`, `foot`, `trees`); `lamps` poses for your own street lamps; `crest_z`. Pass `vegetation=vegetation.Library(...)` to plant the defaults (run its small-scan setup first).
5. **Lamps start in your style:** tunnel fields `lamp_rgb`, `lamp_pitch`; the colour eases to the tunnel's own over 40 m. By day set `daylight` 0..1: the first lamps are up to 4 times stronger, as in real tunnels.
6. **Exposure:** `tunnel_mouth.exposure(surf, t, s_camera, ev_out, ev_in)` per frame. It moves from 14 m before the mouth to 52 m inside.
7. **Weather:** `road_build.set_state` (or `W992_wet`, `W992_snow` keys) drives road, walls and slopes together. The road stays wet or snowy up to the roof; tyres carry tracks about 70 m in, slush 20 m; at an exit, dry tracks run out. Multiply rain or snow particles by `tunnel_mouth.precipitation(surf, t, xyz, wind, fall)`. Call `set_state` again after `relight`.

## Traffic side
Both links that touch Tokyo change sides: tokyo > nocturne and new-york > tokyo. The opposing traffic has its own carriageway behind a partition with openings (d > 62): on the right in the Tokyo half, on the left in the other. The wall is solid through the dark middle, which hides the crossing.
`tunnel_theme.carriageway(surf, t)` returns `side, s0, s1, width, u(s)` (or `None`): put opposing cars at lateral `u(s)`, 0.14 m below the walkway, and hide them outside `s0..s1`.

## Cost
Tokyo tiled tunnel, 200 m, 800x500, one thread, same camera, render only:
| | samples | alone | three renders at once |
|---|---|---|---|
| before (`build_road`) | 24 | 308.6 s | 392 s |
| themed | 24 | not run | 181 s |
| themed | 12 | **58.8 s** | 69 s |
| old look + `relight` | 24 | not run | 260 s |

Noise per pixel at 8 samples without denoising: before 0.83 of the local brightness, themed 0.23, relight 0.17. So 12 themed samples are cleaner than 24 were (derived from those figures, and by eye). More than half of the old cost was procedural materials, not lamps.
Building a link takes 15-30 s; process memory peak about 1 GB, 2.4 GB with the car.

## Report
**Works, rendered and viewed:** all ten outbound halves; ten different mouths (nine entries, Amalfi as an exit); an Elysium mouth joined to real `terrain.py` hills; snow carried inside; the new-york > tokyo join from both sides; real swiss-alps > amalfi segments; the car in New York and at the Alps mouth. `tunnel_check.py` passes: dark sections identical, clearances, rims within 2 cm of the land, smooth exposure and rain. Unthemed output matched the old code in 30 cases.
**Weak:** Dubai's panels look like bronze sheet; Iceland's columns read as broken rock; steep turf slopes stretch slightly; from inside, no neighbour's scenery shows through a far mouth.
**Never checked:** moving clips; exposure, daylight lamps, falling weather and local lamp colour in a render; dry tracks at a wet exit; other exits; Mac GPU time; opposing cars behind the partition; sign wording by native readers; dubai, elysium, new-york and iceland routes (no usable route.json).
**Road owner:** thin black slit where an oncoming lane closes in a link (swiss-alps `x1-southbound-tunnel`, themes or not).
Memory 1.4 GB with a mouth and terrain; the mouth adds seconds to the build. Sheet: `Handoff/renders/tunnels/tunnels.jpg`.
