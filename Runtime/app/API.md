# Runtime app: how the other tracks plug in (Godot 4.8 stable, Forward+)
Set up: `Runtime/app/tools/setup_linux.sh`. Everything not delivered yet is replaced by a stand-in from `standin/`; the picture then says
`STAND-IN: ...` in the corner. A part is picked up as soon as its file exists. `--standins` forces them all, `--no-label` hides the text.

## Run here
```
tools/play.sh --headless -- --shot=x --frames=300                 # logic only, no picture
tools/play.sh 1280x832 -- --shot=/abs/a.png --time=18:30 --frames=24   # one picture
tools/play.sh 800x520 -- --shot=/abs/a.png --times=07:20,12:30,21:30   # several, one start
```
Pictures use Xvfb and Mesa **lavapipe** (`lvp_icd.json`, Vulkan on LLVM), which runs the real Forward+ renderer. `--headless` never draws.
Take pictures with `--upscaler=fsr2 --scale=1`: TAA halves the detail of road and houses and loses thin road marks (measured on Ocean Drive); motion blur (`--shutter=0` turns it off) matters little.
Allow 20 frames or more: the upscaler and the fog build up over frames. Frame times from lavapipe say nothing about the Mac.
Options (after a lone `--`): `--world=<slug> --world-root=<dir> --time=HH:MM|YYYY-MM-DDTHH:MM --seed=N --step=0.0333 --preset=battery|balanced|high|ultra|auto
--upscaler=auto|metalfx|fsr2|fsr1|taa --scale=0.3..1`. After a script error Godot keeps running: use `timeout`.

Checks: `timeout 60 godot --headless --path . -s tests/run.gd` (logic), `tests/desktop.sh 2` (wallpaper rules against a scripted Mac),
`timeout 50 godot --headless --path . -s tests/hitch.gd` (main-thread time of streaming, run alone).
**Profile** (where the time of a frame goes; one thing off at a time at six fixed spots of the Miami drive). On the Mac, from the project folder, nothing else drawing:
```
godot --path Runtime/app --audio-driver Dummy -- --profile --out="$PWD/cache/profile"
```
It fills the screen, stops by itself (hard limit 330 s from the start, `--limit=`), exit code 0, and writes `profile.md`, `report.json` and one picture per spot into the folder; nothing on the Desktop.
`godot --gpu-profile --path Runtime/app --audio-driver Dummy -- --profile=passes --out=...` gives instead the milliseconds of every render pass at each spot, without switches.
**What do the time marks themselves cost?** Same spots, once without and once with `--gpu-profile`; `profile.md` says at the top which it was. The figure without marks counts:
```
godot --path Runtime/app --audio-driver Dummy -- --profile=passes --out="$PWD/cache/profile_plain"
godot --gpu-profile --path Runtime/app --audio-driver Dummy -- --profile=passes --out="$PWD/cache/profile_marks"
```
Until 25 December "Process Post Transparent Compositor Effects" held our lens pass AND MetalFX, for which the engine sets no mark; now they are two rows.
**Speed cuts** (`core/speed_plan.gd`; which are on per preset: `ON` there): each is a property of `main.speed` and a profile switch that turns it round, so an off one can be tried and an on one undone:
`--switches=cut_speed,cut_dof,cut_finish,cut_glow,cut_contact,cut_ssr,cut_lamp_count,cut_far,cut_once,cut_leaves`. `cut_far` and `cut_once` act only when the files in `patches/` are in (`git apply Runtime/app/patches/<name>.patch`, then `plug_in.sh`).
**Shadows** (`core/shadow_plan.gd`, `core/lamp_shadows.gd`): six cuts, each a property of `main.shadows` and a profile switch that undoes it: `--switches=cut_all,cut_people,cut_near,cut_lamps,cut_parts,cut_cars,cut_faint`
(the saving then shows as a negative number: what the picture would cost without the cut). Limits per preset: `TABLE` in `shadow_plan.gd`. Render layers 11 to 14 belong to it: a caster there is seen by cameras and probes, but not by lamps (11 small parts, 12 houses, 13 people) or only by them (14).
Fewer: `--spots=ocean-day,brickell --switches=ssr,plants`; fixed frame counts for the software renderer: `--frames=2 --settle=3 --warm=8`. Switches and spots: top of `core/profile.gd`.
Benchmark: `tools/play.sh 480x312 -- --bench=5 --out=/abs/folder --sections=battery-day,balanced-night`. Package for the owner: `tools/package_mac.sh`
(needs `setup_linux.sh --templates`), result `build/Project-992-mac.zip`. What is and is not proven on the Mac: `MAC.md`.

## Put everything together (milestone M1)
`Runtime/worldgen/build.sh miami first`, `Runtime/director/build_all.sh miami-core miami`, `Runtime/streets/prepare.sh bptc 2048`, then `tools/plug_in.sh` (`--status` lists what is missing).
Street surfaces new or changed: run the world build with `P992_MATS=1`. `--km=12.3` starts that far along the set drive (its length and streets: `<slug>.path.json`), `--at=x,z` at the nearest point of the set drive, at most 200 m away (a world without a set drive: the nearest road). What cannot be met ends with one `P992 ERROR` line and exit code 2. Every picture prints kilometre, street, position and the car's height over the drawn road; more than 0.5 m, or no road there, is a `P992 ERROR` line too.
 `--weather=clear|overcast|fog|rain|snow` fixes the weather, `--no-ocean` and `--no-traffic` leave a part out.
The packed world needs a drawing Godot, not `--headless` (texture arrays would be saved empty). Here a picture of the full city needs 11 GB or more: run one at a time, with swap (`fallocate -l 24G /swap992; chmod 600 /swap992; mkswap /swap992; swapon /swap992`).
That is the software driver, not the app: the same scene takes 1.1 GB without a renderer, plus the graphics data that the shot line prints (city alone 1.2 GB).
`Runtime/light` replaces the former sky of the app; the project uses physical light units (lux, nits).

## Coordinates
Metres, X east, Y up, **-Z north**. World positions are 64-bit floats named `x, y, z` in dictionaries, never `Vector3`. The app draws relative to a
moving origin (rebased every 2 km). A shader that needs world-fixed positions adds `global uniform vec3 p992_origin`.
Yaw is rotation about +Y in radians, 0 facing -Z, positive to the left. Positive pitch is nose up, positive roll lifts the right side; all three go through `Basis.from_euler`.

## World (`rt/worldgen`)
`world/<slug>/world.json` plus binary scenes. Looked up in `--world-root`, then `user://worlds` (Mac: `~/Library/Application Support/Project 992/worlds`), then `res://world`.
```json
{"schema":1,"slug":"miami","lat":25.78,"lon":-80.13,"utc_offset_hours":-5,"tile_size":256,"sea_level":0.0,
 "tiles":[{"x":0,"y":-3,"lods":[{"file":"tile_0_-3.scn","max_distance":500,"bytes":9000000},{"file":"tile_0_-3_lod1.scn","max_distance":2500,"bytes":700000}]}]}
```
Tile `(x, y)` covers X from `x*tile_size` and **Z** from `y*tile_size`; its scene root is a Node3D at that corner. `lods` run from near to far; `bytes` is
the memory it uses once loaded (GPU textures and buffers), which the streaming budget counts. Make tiles with `tools/bake_tile.gd` (LODs, compressed textures, prints `bytes`). Use `.scn`, not `.glb`: a `.glb` cannot be loaded without a hitch.
Lamps, windows and signs: read `global uniform float p992_night` (0 day, 1 night) in the shader; avoid real lights beyond a few per tile.

## Director (`rt/director`): `res://director/director.gd`, a Node
`setup(ctx)` `{slug, world_dir, world, seed, state_dir}`; `step(delta, clock)` `{civil_unix, utc, second_of_day, sun_height, night}`;
`ego()` `{x,y,z,yaw,pitch,roll,speed,accel,steer,brake,lamps}`; `traffic()` array of the same plus `{id, kind}` (stable ids);
`route_ahead(metres, step)` PackedFloat64Array of x,y,z triplets, nearest first, starting one step ahead;
`weather()` `{cloud, rain, snowfall (falling), wetness, snow (lying), fog, humidity: 0..1, wind_x, wind_z: m/s, city_glow: 0..1}`; `save_state()` / `load_state(dict)`.
Position is the point on the road between the axles. `steer` is the road-wheel angle in radians, positive to the left.

## Car (`rt/vehicle`): `res://vehicle/car.tscn`, traffic `res://vehicle/traffic/<kind>.tscn`
Root Node3D on the ground between the axles, front to -Z. Optional `drive(state, delta)`: the director's dictionary plus `night` and `wetness`.
Traffic scenes are all loaded at start and nodes are reused for new cars of the same kind: choose paint from `state.id` in `drive`, not in `_ready`.
Set `gi_mode = DYNAMIC` on the meshes. The app moves the car to render layer 2 (its reflection probe leaves that layer out) and adds two head-lamp beams;
a car with its own beams sets the meta `own_beams` on the root.

## Ocean (`rt/ocean`): `res://ocean/ocean.tscn`
Optional `set_state({time, level, wind: Vector2, sun_dir, camera, origin_x, origin_y, origin_z})` once per frame.

## Shader globals, set every frame
`p992_time` (wraps at 3600 s), `p992_origin`, `p992_wind` (vec2 m/s), `p992_night`, `p992_wetness`, `p992_rain`, `p992_snow`.
Sun light is about 6.4 units at noon and the exposure belongs to the app (`core/environment.gd`): use physically plausible albedo, no baked light.
