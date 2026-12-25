# Vehicles (track rt/vehicle)
The Porsche and all traffic as real-time assets for `Runtime/app`. Everything is generated from `Vehicle/` and `World/traffic*.py`, `World/supercars*.py`.

## Install
```
Runtime/vehicle/install.sh            # builds what is out of date, copies into Runtime/app/vehicle, imports (textures compressed for the GPU)
Runtime/vehicle/install.sh --fast     # the same without texture compression: for tests on Linux
```
First build about 6 minutes on 4 cores (needs Blender 5.1.2 from `Tools/setup-worker.sh` and `pip install numpy scipy opencv-python-headless embreex meshoptimizer`); later runs redo only what changed.
`Runtime/app/vehicle/` is generated and ignores itself in git: edit `Runtime/vehicle/godot/`, never the copy. Assets lie in `cache/runtime/vehicle/`.

## Porsche: `res://vehicle/car.tscn`
Origin on the road between the axles, front -Z. Meshes on render layer 2; sets the meta `own_beams` (it brings its head-lamp beams). Detail levels switch by distance: 4.6, 16, 55 m.
`drive(state, delta)` once per frame. Fields, all optional: `speed` m/s, `accel` m/s2, `steer` rad (+ left), `brake` (0..1 or bool), `night` 0..1, `lights` bool, `wetness` 0..1, `indicator` (-1 left, 1 right, 2 both), `indicator_lit`, `wipers` 0..1,
`dirt` 0..1, `snow` 0..1, `loose` 0..1 (dust on the road), `wing` 0..1 (drag reduction), `travel` {FL,FR,RL,RR} road height under each wheel in m, `lamps` (any of `running head brake indicator_l indicator_r plate fog`, 0..1, overrides).
The car adds itself: wheel spin without slip (each wheel on its own circle), Ackermann steering, body roll, pitch and heave on springs, steering wheel, disc glow, tyre flattening, spray, snow or dust at the tyres. **Pass the road's own pitch and roll in the transform, not the body's**, or it leans twice.
Members: `silver` (the one paint knob: 1 as built, below darker, above lighter; 0.7 to 1.3), `lamp_gain`, `force_lod` / `set_lod(n)`, `probe` (own reflection probe, off: the app has one), `emitters`, `body`, `hubs`, `spins`.
Hooks for sound: read `_heat`, `channels`, `spins`; nothing plays here (engine sound is in `Audio/`).

## Traffic: `res://vehicle/traffic/<kind>.tscn`
All kinds of `World/TRAFFIC_API.md`. `exotic_mid` and `exotic_gt` show our own supercars (wedge, hyper; gt, roadster). `drive(state, delta)`: `id` and `seed` choose paint, plate, dirt and variant (a node may become another car at any time); `speed steer brake indicator night lights wetness dirt` as above.
Equal kinds share meshes and two materials, differences are instance uniforms, so they are drawn together. Four levels (13, 38, 100 m); wheels turn on the two near ones. Real head-lamp light only within `TrafficCar.beams_near` (45 m).
Set `TrafficCar.plate_style` once per place: 0 American, 1 European, 2 Japanese, 3 Gulf.

## How the export works (`export/`)
`make.py` runs: dump (Blender, the six parts at once) > join > cull (rays: what no light from outside reaches goes) > mesh (meshoptimizer, bound to the finished car's normals) > atlas > bake (Blender: colour, roughness, metal, wheel normals from the Cycles materials) > ao (rays) > pack (glTF).
No panel or part is named anywhere, so a changed car needs only a new run. `check_shading.py DIR` measures how far the reduced normals are from the finished car's.
Grain finer than a texel (flakes, carbon weave, rubber, drops) is computed in `godot/shaders/`, and fades out before it can flicker.

## Test pictures
`godot --path Runtime/app res://vehicle/view.tscn -- --out=/abs/x --shots=chase,chase34,wheel --hdri=/abs/sky.hdr` (options at the top of `godot/view.gd`); the Cycles picture with the same camera and light: `test/reference.py`.
