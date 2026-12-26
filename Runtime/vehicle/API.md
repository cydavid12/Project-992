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
Origin on the road between the axles, front -Z. Meshes on render layer 2; sets the meta `own_beams` (it brings its head-lamp beams). The app uses levels 1 to 3 (switch at 16 and 55 m). Level 0 is not loaded; `set_lod(0)` fetches it for close test pictures.
**Level 1 is made for the chase camera only:** it leaves out what an eye behind the car (30 degrees to either side, 0.9 to 3.2 m up) never sees, the nose above all. A new camera that shows the front needs `set_lod(0)`.
`drive(state, delta)` once per frame. Fields, all optional: `speed` m/s, `accel` m/s2, `steer` rad (+ left), `brake` (0..1 or bool), `night` 0..1, `lights` bool, `wetness` 0..1, `indicator` (-1 left, 1 right, 2 both), `indicator_lit`, `wipers` 0..1,
`dirt` 0..1, `snow` 0..1, `loose` 0..1 (dust on the road), `wing` 0..1 (drag reduction), `travel` {FL,FR,RL,RR} road height under each wheel in m, `lamps` (any of `running head brake indicator_l indicator_r plate fog`, 0..1, overrides).
The car adds itself: wheel spin without slip (each wheel on its own circle), Ackermann steering, body roll, pitch and heave on springs, steering wheel, disc glow, tyre flattening, spray, snow or dust at the tyres. **Pass the road's own pitch and roll in the transform, not the body's**, or it leans twice.
Members: `silver` (the one paint knob: 1 as built, below darker, above lighter; 0.7 to 1.3), `lamp_gain`, `force_lod` / `set_lod(n)`, `probe` (own reflection probe, off: the app has one), `emitters`, `body`, `hubs`, `spins`.
Hooks for sound: read `_heat`, `channels`, `spins`; nothing plays here (engine sound is in `Audio/`).

## Traffic: `res://vehicle/traffic/<kind>.tscn`
All kinds of `World/TRAFFIC_API.md`. Rare cars, own designs unless said: `exotic_mid` (`wedge`; every second one `concept`, a ready-made car, CC BY 4.0, `export/ready.py`, row in `ASSETS.csv`), `exotic_gt` (`gt`, long bonnet), `exotic_open` (`tourer`, big open four-seater), `classic` (`cruiser`, open American of the fifties in pastel), `offroad` (`trail`), `limo`. Drawn in `World/supercars_modern.py`; `trail` and `limo` grow out of ordinary sheets in `export/rare.py`. How many drive and stand, by street and hour: `Runtime/app/director/rare.gd` and nowhere else. `TrafficCar.GONE` gives `wedge` and `tourer` to events that ask for the thrown-out `hyper` and `roadster`. `drive(state, delta)`: `id` and `seed` choose paint, plate, dirt and variant (a node may become another car at any time); `speed steer brake indicator night lights wetness dirt` as above.
A car is empty until it has moved or its state has the key `brake` (every car of the director has it); a third of the others carry a passenger. `occupied` (bool) in the state decides otherwise. Riders of two-wheelers and people in buses always stay.
Equal kinds share meshes and two materials, differences are instance uniforms, so they are drawn together. Four levels (12, 32, 85 m), **one mesh each, wheels included**: the shader turns and steers them at every level, there are no wheel nodes. Shadows come from one coarse mesh without glass (`shade.gd`). Instance uniforms are sent only when they change; set one with `_put(name, value)`.
Real head-lamp light only within `TrafficCar.beams_near` (45 m). `pickup` and `sedan_old` come from `export/more.py`; the `sedan` and `suv_large` scenes mix them in. A car of level 0 to 2 carries its own soft shade on the road: two triangles in its glass surface, no draw of its own.
Set `TrafficCar.plate_style` once per place: 0 American, 1 European, 2 Japanese, 3 Gulf.

## How the export works (`export/`)
`make.py` runs: dump (Blender, the six parts at once) > join > turn (parts whose faces look inward are turned: Blender draws both sides, the app does not) > cull (rays: what no light from outside reaches goes) > mesh (first `chase.py`: what the chase camera can see, 4 minutes; then meshoptimizer, bound to the finished car's normals) > atlas > bake (Blender: colour, roughness, metal, wheel normals from the Cycles materials) > ao (rays) > pack (glTF).
No panel or part is named anywhere, so a changed car needs only a new run. Traffic (`vehicles.py`): paint, glass and plates have their own strict tolerance (`groups`, `thinner`); when a level is over its budget the cabin, tyres and underside pay. The coarse reducer tears what it touches, so it never sees paint nearer than 85 m. Panel gaps, pressed shapes and plate hollows are one picture per kind (`lines.py`).
`check_shading.py DIR` measures how far the reduced normals are from the finished car's.
Grain finer than a texel (flakes, carbon weave, rubber, drops) is computed in `godot/shaders/`, and fades out before it can flicker.

## Light units
The project works in physical units, so lamps are real: tail about 3 800 cd/m2 (a twentieth of that at night: brighter, the bar burns out to pink and its edge shows steps), brake about 9 000, daytime lamps about 60 000, dipped beam 42 000 candela for both lamps together (headlamps.gd). If the project setting is off, the same lamps fall back to picture units.

## What it costs
Counted by the renderer: `count.tscn` (command at the top of `godot/count.gd`). Triangles, without shadows; before = 25 December, morning.
| level | used from | Porsche (before) | sedan (before) | supercar (before) | city bus (before) |
|---|---|---|---|---|---|
| 0 | tests, traffic 0 m | 802 k | 32.9 k (64.1) | 58.9 k (92.7) | 53.5 k (77.2) |
| 1 | 0 m, traffic 12 m | 300 k (384) | 15.8 k (20.6) | 19.3 k (28.1) | 19.3 k (22.1) |
| 2 | 16 m, 32 m | 93 k (93) | 4.6 k (5.5) | 6.4 k (7.6) | 6.8 k (7.9) |
| 3 | 55 m, 85 m | 14 k (14) | 1.0 k (1.4) | 1.6 k (1.6) | 1.6 k (2.0) |

Draw calls: Porsche 25 (23), its shadow 8 (31). A traffic car 2 at levels 0 to 2 (4, 4, 2) and 1 at level 3 (1 to 2); its shadow 1 (3 to 4 near, 1 far). Nodes per traffic car 7 (22).
Twenty traffic cars from 6 to 150 m before the chase camera: 93 k triangles (136 k, and then some bodies were missing) in 30 draws (36), shadows 89 k (214 k) in 28 draws (38), 146 nodes (453).
Levels switch without margins: with them a car that appeared inside a margin showed its wheels and no body.
The camera shows level 1 of the Porsche, now made with a third of the former tolerance (0.5 mm); its shadow comes from level 2. Textures: 4096 for the body at level 1 (2.6 mm per texel, occlusion too; before 3.5 and 7), 2048 per wheel type.

## Checks
`godot --headless --path Runtime/app --script res://vehicle/check.gd`: wheel spin, steering, springs, lamps, sizes of the Porsche and all 26 traffic kinds. Pictures: `Handoff/renders/vehicle_rt/`.

## What still gives the car away
1. (Solved 26 December in the bench, not yet seen on the Mac: ragged reflection borders. Two causes: the reduced body's normals, up to a degree off and straight across long triangles, `export/gloss.py`; and half-size screen reflections on the paint, `no_ssr.gd`, now on.) Left: small saw teeth along the lower rim of the bumper.
2. Sign lamps leave small sharp dots in the clear coat; weaker than before, not gone.
3. A thin line in the colour of the horizon runs along the roof edge: a real reflection at a flat angle, weaker than before.
4. Short pale dashes on the lid's shut lines.
5. The car does not mirror itself (wing in the rear glass, sills in the blades). The door mirrors show the sky and the surroundings from the probe, not the traffic behind.
6. The clear coat shares its normal with the base (engine limit), so raindrops are drawn into the paint and look flat close up. Dirt hardly shows on the silver panels.
7. Snow is a coating without thickness.
8. Traffic: tyres have no tread, wheel arches are plain; a turning wheel gives no motion vector of its own, so spokes may smear a little under temporal upscaling.

**Never checked:** a Mac, frame times, the look of GPU-compressed textures (the import itself works), detail-level changes while moving, spray, wipers and indicators in motion, the head-lamp beam on a real road, the real Miami world (pictures here come from the stand-in world and the test stage).

## Habits, weather and reflections
`car.no_ssr(compositor)` once after the car is in the tree: paint, carbon and lamps take no screen reflections; the app calls it unless started with `--ssr-on-car`. `habits.gd` works out wing angle, dirt by kilometre (rain washes it) and exhaust pops; `drive(e, dt)` reads `wetness`, `rain`, `snow`, `loose`, `rough` from `e`; `main.gd weather_on()` fills the first four. `export/pack.py` gives paint, carbon and glass of levels 0 and 1 the normals of the finished car and level 1 more corners where a mirrored line would break (300 k to 342 k triangles, budget 345 k); levels 2 and 3 keep `calm()`. Run `pack.py` again to get it into `car_L*.glb` (15 s, `make.py` does it by itself). See the shape of a panel: `--shots=haunch/_debug:1` (zebra), the lacquer alone: `_debug:2`.

## Test pictures
Test street without the world: `--street --quick --sun=az,el,strength "--shots=lid/_gain:1.6,chase/wetness:1/rain:0.7"`; each shot carries its own state, `--ssr=old` leaves screen reflections on the paint.

`godot --path Runtime/app res://vehicle/view.tscn -- --out=/abs/x --shots=chase,chase34,wheel --hdri=/abs/sky.hdr` (options at the top of `godot/view.gd`); the Cycles picture with the same camera and light: `test/reference.py`.
