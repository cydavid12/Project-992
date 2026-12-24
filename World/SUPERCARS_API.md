# World supercars API (lib/supercars)
Five **original** exotic cars for passing/convoy events. No real marque, badge, model name or film/game vehicle is reproduced; plates carry random characters in no real format. Metres, radians, linear colour, Z up, +Y forward, +X right. Origin of every car: road surface under the rear axle centre (CONTRACT.md).

Files (all in `World/`): `supercars.py` (Blender: materials, rig, `build`), `supercars_designs.py` (the five designs), `supercars_parts.py` (wheels, brakes, cabin, driver, wing), `supercars_geo.py` (mesh kernel), `supercars_sheet.py` (previews, measurements, sheet). The last three plus the designs are numpy only.

## Use
```python
import sys; sys.path.insert(0, "<root>/World")
import supercars
root, pose = supercars.build("wedge", colour="orange", finish="wet", lamps="night", lod=0, seed=3, collection=col)
root.location, root.rotation_euler.z = (x, y, z), heading        # heading 0 = +Y, positive = left
pose(distance=d, steer=0.04, wing=0.0, brake=1, turn_l=supercars.blink(t), frame=f)   # per frame; frame= keyframes it
supercars.remove(root)                                           # objects only; shared meshes stay
```
`build(design, colour=None, finish="clean", lamps="day", lod=0, name=None, collection=None, seed=0, beams=False, metal=None) -> (root, pose)`
- `design`: `wedge` (low mid-engine wedge), `gt` (long-nose front-engine GT), `roadster` (open two-seater), `hyper` (hypercar, active rear wing), `classic` (1960s-style racer, yellow headlamps, wire wheels, stripes and number disc). `supercars.DESIGNS`.
- `colour`: a name in `supercars.COLOURS` (red yellow orange lime green navy sky silver graphite white black purple gold burgundy cream) or linear `(r, g, b)`; `None` picks one of the design's five by `seed`. `metal=0..1` overrides the metallic share.
- `finish`: `clean`, `wet` (beads, glossier), `dusty` (film on upward faces and the lower body) or `(wet, dust)` in 0..1.
- `lamps`: `off`, `day` (running lights), `night` (dipped beam, tail, dim running lights) or a dict of channels. `beams=True` adds two real spot lights (use for the nearest car only).
- `lod`: 0 close (5-30 m), 1 distant (looks the same from about 35 m). Pick one per shot.
- `seed` also picks one of eight plates.

`pose(distance=None, steer=None, wing=None, lamps=None, frame=None, beam_power=900, **channels)`
- `distance`: metres travelled (wheel spin; front and rear radii differ). `steer`: front wheel angle, + = left. `wing`: 0 stowed .. 1 air brake (`hyper` only; raises 15 cm and tilts 3-46 degrees; ignored elsewhere).
- Channels 0..1: `head drl tail brake turn_l turn_r reverse`. Front indicators are the running-light blades switching to amber (round amber lamps on `classic`). `supercars.blink(t)` gives 1.5 Hz.
- Only arguments you pass change. With `frame=`, wheel, steering, wing, lamp and beam values are keyframed (linear).

## Rig and instancing
`root` (empty) > `<name>_body` (shell, glass, lamps, cabin, driver, mirrors), `<name>_hub_{FL,FR,RL,RR}` (steer about Z; left hubs are mirrored) > `wheel_*` (spins about X) and `caliper_*`, `<name>_wing_hinge` > `wing`. `root["sc_design"]`, `root["sc_lod"]`; `supercars.meshes(design, lod)[1]` gives hub positions, radii, size, wing and lamp positions.
Meshes (`SC_<design>_L<lod>_<part>`) and materials (`SC_<name>`) are shared by all cars of a design and LOD. Colour, finish, lamp and plate values are object custom properties (`paint paint2 metal accent interior lampcol wet dust plate` and the channels) read by the shaders, so instances differ without copying data. Generated meshes are cached in `cache/supercars/*.npz` (safe to delete).

## Check
`Tools/bl heavy World/supercars_sheet.py -- shots <dir> wedge:rear:night:purple:wet:800x450:48` (views front rear side blur far; add `:1` for the distant version), `-- measure <design>`, `python3 World/supercars_sheet.py compose <dir> <out.jpg>`, `python3 World/supercars_designs.py` (sizes, no Blender).

## Report (2026-12-24)
Sheet: `Handoff/renders/supercars/supercars_sheet.jpg` (15 panels, 800x450, 72 samples, 27-48 s each on 4 cores).

**Works:** five distinct designs with real proportions (4.16-4.77 m long); smooth analytic-normal surfaces; cut panel gaps; glass with cabin and driver; wheels, discs, calipers; day/night lamps, brake, indicators, beams; wet and dusty; 15 colours; wheel/steer/wing/lamp pose with keyframes; motion blur (one two-frame test); distant version matches at 40 m.

**Measured:** close 185k-292k triangles, distant 51k-81k. Render peak +102 to +142 MB for the first car (process RSS; classic lowest, wedge highest), about +16-22 MB per further instance. Generation 3.1-7.7 s once (then cached), load 0.8 s.

**Wrong or weak:** they read as good concept renders, not photographs. Headlamps are the weakest part (GT night lamp is a glare blob; hypercar blade odd). GT and wedge noses are plain. No wipers, door handles, tyre lettering or front plates. Plate characters blocky. Wet beads barely visible on paint, coarse on glass. Dust is a soft film, no splash pattern. Driver is a mannequin. Tiny dark dots near some rear corners. Largest still viewed was 1200 px; never tested at 2560, in a location, or in a moving clip.
