# Tunnel links API v1
Ten themed link tunnels. `tunnel_theme.py`, `tunnel_sign.py`, `tunnel.py`: numpy only. `tunnel_build.py`: Blender. `tunnel_check.py`: checks without Blender (about a minute).
Order: tokyo, nocturne, norway, iceland, swiss-alps, amalfi, elysium, miami, dubai, new-york, back to tokyo.

## Use
```python
import road, tunnel_build                      # World/ on sys.path
surf = road.Surface(road.load_segment("route.json", "nor-c2-bore"))      # has a link_out or link_in tunnel (ROAD_API.md)
objs = tunnel_build.build_link(surf, origin=(0, 0, 0), collection=None,  # replaces build_road for this segment
                               continuation=True,                        # what is visible past the join
                               next_surf=None, outside=None, light_scale=1.0)   # other keywords go to build_road
```
`build_link` sets `style: "themed"` on the segment's tunnels, builds road and tunnel, adds area lights and turning fans, gives road faces inside the bore a light material, and returns `{name: object}`.
**Use it for all ten places or none:** the dark section of a themed half does not match an unthemed one.

* `next_surf`: the neighbour's own link segment as a `Surface`, for exact widths past the join. Default: a plain straight stand-in with the neighbour's theme.
* `outside`: `((r, g, b), radiance)` of the daylight at the far mouth in a departure clip. **Match it to the next place's arrival clip.** Defaults: `tunnel_build.OUTSIDE`.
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
**Works, rendered and viewed:** all ten outbound halves; inbound norway and nocturne; the join new-york > tokyo from both sides (same picture except the daylight); real swiss-alps > amalfi segments with a shifted origin; the car in New York. Fans depend on the frame only. `tunnel_check.py` passes: dark sections identical on all ten links, nothing below 4.5 m over lane and shoulder. Unthemed output matched the old code in 30 cases.
**Weak:** Dubai's panels look like bronze sheet, not bright brushed metal; Iceland's columns read as broken rock; textures mirror at the crown; `relight` darkens the vault slightly.
**Never checked:** moving clips; the car elsewhere; the other inbound halves away from the join; mouths from outside; Mac GPU time; brightness match at a mouth; opposing cars behind the partition; sign wording by native readers; dubai, elysium, new-york and iceland routes (no usable route.json).
**Road owner:** `road_mesh.py` leaves a thin black slit where an oncoming lane closes in a link (swiss-alps `x1-southbound-tunnel`, themes or not).
Sheet: `Handoff/renders/tunnels/tunnels.jpg`.
