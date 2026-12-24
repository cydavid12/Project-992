# World supercars API (lib/supercars2)
Five **original** exotic cars for passing, convoy and crash events. No real marque, badge, model name or film/game vehicle; plates carry random characters. Metres, radians, linear colour, Z up, +Y forward, +X right. Origin: road surface under the rear axle centre (CONTRACT.md).

Files in `World/`: `supercars.py` (Blender: materials, rig, `build`, damage, `SpinOut`); numpy only: `supercars_modern.py` (wedge, hyper, gt, roadster), `supercars_designs.py` (classic, drawing helpers, cache), `supercars_body.py` (feature-line body kernel), `supercars_trim.py` (wheels, seats, driver, mirrors), `supercars_parts.py` (classic's parts), `supercars_geo.py` (mesh kernel), `supercars_damage.py`; `supercars_sheet.py` (previews), `supercars_check.py` (checks).

## Use
```python
import sys; sys.path.insert(0, "<root>/World")
import supercars
root, pose = supercars.build("wedge", colour="orange", finish="wet", lamps="night", lod=0, seed=3, collection=col)
root.location, root.rotation_euler.z = (x, y, z), heading        # heading 0 = +Y, positive = left
pose(distance=d, steer=0.04, wing=0.0, brake=1, turn_l=supercars.blink(t), frame=f)   # per frame; frame= keyframes it
supercars.remove(root)                                           # objects only; shared meshes stay
```
`build(design, colour=None, finish="clean", lamps="day", lod=0, name=None, collection=None, seed=0, beams=False, metal=None, paint="gloss", damage=None) -> (root, pose)`
- `design`: `wedge` (mid-engine wedge), `hyper` (hypercar, active rear wing), `gt` (front-engine fastback), `roadster` (open two-seater), `classic` (1960s-style racer, unchanged). `supercars.DESIGNS`.
- `colour`: a name in `supercars.COLOURS` or linear `(r, g, b)`; `None` picks one of the design's five by `seed`. `metal=0..1`: 0 solid, 1 metallic. `paint`: `gloss`, `satin`, `carbon` (whole body in exposed twill).
- `finish`: `clean`, `wet` (beads on top, runs on the sides), `dusty`, `dirty` (road film behind the wheels, on sills and tail), `wetdirty`, or `(wet, dust[, dirt])` in 0..1.
- `lamps`: `off`, `day`, `night` or a dict of channels. `beams=True` adds two real spot lights (nearest car only).
- `lod`: 0 close (5-30 m), 1 from about 35 m. `seed` also picks one of eight plates.

`pose(distance=None, steer=None, wing=None, lamps=None, frame=None, beam_power=900, hazard=None, **channels)`
- `distance` metres travelled, `steer` + = left, `wing` 0..1 (`hyper` only). Channels 0..1: `head drl tail brake turn_l turn_r reverse`.
- `hazard=<frame number>` flashes both indicators at 1.5 Hz (30 fps); `hazard=False` stops. Only arguments you pass change; `frame=` keyframes them.

## Crash (modern designs only)
- `build(..., damage="FL")` or `supercars.set_damage(root, "FL")`, corners `FL FR RL RR`, `None` repairs: crumpled corner, scraped paint, cracked and dead lamp, torn trim on the road, flat tyre, car leaning on it. The driver is hidden (occupants are never shown). Not keyframed: call it for the frame you render.
- `supercars.SpinOut(root, event="spin_wet", side=1, at=(0,0,0), heading=0, t0=0, fps=30).pose(frame)`: motion, damage at the hit, brake and hazard lamps from the `World/incidents.py` simulation; depends on the frame number only.
- Full scene with smoke, marks and debris:
```python
e = incidents.plan("spin_wet"); e.cars["car"]["damage"] = False          # use our damage, not the generic crumple
s = incidents.build(e, cars={"car": root}, on_lamps=supercars.on_lamps, t0=t0)
spin = supercars.SpinOut(root, e, place=False, t0=t0)
s.pose(frame); spin.pose(frame)                                          # in this order, before each frame
```

## Rig and instancing
`root` (empty) > `<name>_body` > `cabin`, `driver`, `wing_hinge` > `wing`; `<name>_hub_{FL,FR,RL,RR}` (steer about Z; left hubs mirrored) > `wheel_*` (spins about X), `caliper_*`. `supercars.meshes(design, lod)[1]`: hubs, radii, size, wing and lamp positions. Meshes (`SC_<design>_L<lod>_<part>`) and materials (`SC_<name>`) are shared; colour, weather and lamps are object properties. Generated meshes are cached in `cache/supercars/*.npz` (safe to delete).

## Check
`Tools/bl light World/supercars_check.py -- wedge` (one design per call). Previews: `Tools/bl heavy World/supercars_sheet.py -- shots <dir> wedge:front:strip:silver:clean:800x450:20`; options in that file's header.

## Report (2026-12-24, second version)
Sheet: `Handoff/renders/supercars/supercars_sheet.jpg` (first row = previous version; 640x360 panels, 40 samples).

**Works:** four redesigned cars, day and night, three weathers, damage, one Porsche chase view (wedge only, day). 46 checks pass: vertex limit, damage and repair, spin-out identical in any frame order, use inside `incidents.build`.

**Measured** (wedge, hyper): close 726k-772k triangles, distant 117k-126k; generation about 35 s once, then cached, load 2.6 s; render peak +251-254 MB for the first car, +17-30 MB per further instance.

**Weak:** heavier than the first version. Rain beads barely read at 5 m. Glass is dark, the cabin hardly visible. Brake lamps still clip towards pink. The roadster's lamps look friendly rather than sharp. Torn trim is a thin strip. The distant wedge has no engine louvres. No wipers, door handles, tyre lettering or front plates.

**Never checked:** spin-out as rendered frames (only its numbers), dusty and full-carbon finishes, GT, hyper and roadster beside the Porsche, 2560 px, a real location, a moving clip. The classic racer is unchanged and has no damaged state.
