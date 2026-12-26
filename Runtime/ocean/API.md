# Ocean (rt/ocean)
Real wave physics, driven by wind. Real time: `res://ocean/ocean.tscn` (files in `Runtime/app/ocean/`). Reference pictures: `World/water_ocean*.py` for Cycles.

## For the app: nothing to do
`set_state({time, level, wind: Vector2, camera, origin_x, origin_y, origin_z})` as before. Optional `slug` and `world_dir`; without them the ocean reads the parent's
`slug` and finds the world folder itself. Place settings (swell, fetch, water colour) are in `ocean.gd`, `PLACES`; change them with `configure({...})`.
The sea follows a change of wind over about 40 s.

## For worldgen: the depth map
Put `ocean_bed.f32` next to `world.json`. Without it there is open sea everywhere at sea level and no shore.
- float32, little endian: `width, height, x0, z0, size_x, size_z`, then rows from north to south (z grows south), columns from west to east. Cell centres. 2 m cells are enough.
- One value per cell (bed or land height above the same datum as the tiles, sea floor negative), or two: height and exposure (1 open to ocean swell, 0 sheltered bay).
- Miami: `python3 Runtime/worldgen/wg_import.py miami && python3 Runtime/ocean/bed_from_world.py miami <world folder>` (about 40 s, 144 MB file, 72 MB on the graphics chip as half floats). Delete a `cache/geo/wg-miami` older than the
  district file first: a stale import made the mainland sea. `bed_from_world.py check` compares with the 2019 scan.
- **Miami's sea floor is measured** by the public NOAA NGS topobathymetric laser scan of 2017, 1 m (US public domain, credit "NOAA National Geodetic Survey"). It covers the bay on both sides of both causeways; the 2019 scan of
  `Runtime/data/lidar` lacks the Julia Tuttle Causeway and agrees at the points checked (median within 0.2 m). Of the water within 1 km of the path 51 % has a measured floor, within 300 m 43 %.
- **No data, assumed:** the laser found no floor in dredged or turbid water. Ship channel, turning basin and Government Cut: 13 m. The bay's boat channels, marinas and Miami Beach's west side: the measured edge continued, falling 1 in 6 to
  4.5 m. Ocean beyond the scan: 1 in 60 to 14 m. The first 30 m off the beach stay tied to worldgen's sand.
- **The sand the waves run over must lie within about 5 cm of this map** (the water sheet floats 4 to 6 cm above it), otherwise sand pokes through or water floats. Sea walls: put the land height right behind the wall; the step reflects waves.
- The water also draws the wet sand it has covered (2.5 minutes), then hands over to your beach. Its sand colour is `sand` in `LOOKS`: match it.

## For director and vehicle: boats
```gdscript
ocean.height_at(x, z)                       # metres, world coordinates; 2 to 4 frames old; waves under 8 m wavelength left out
ocean.float_pose(x, z, yaw, length, beam)   # {y, pitch, roll} in the app's convention
ocean.boats = [{x, z, yaw, speed, length, beam, draught}]     # every frame: boats beyond the director's own. director.movers() boats get their wakes without this
```
The query is for a handful of hulls per frame (GDScript). With `--headless` it returns the still level.

In Miami the eight nearest boats draw Kelvin's ship waves (`ship_waves` in the shader) and churned water at any distance; the computed wake window (`wake_sim`) is off there.
Boats must move straight for that. `rt/cast` places the director's boats at the still level: use `float_pose`; its event boats (speedboat, airboat) must be passed in `ocean.boats`.

## The bay (has exposure 0 in the depth map)
- Wave height follows the wind over `fetch_in` = 4.5 km instead of 90 km; no swell, own colours (`deep_in`, `inlet_in` for the ship channel, `k_in`), set against real pictures of the same spots.
- The shore solver and its foam rest while no open coast is within 280 m of the camera.
- Night: `_look_far` takes a small wide picture (768 x 304, 90 degrees) of everything beyond 25 m every sixth frame, and each water pixel looks into it along nine of its own facets. The app's screen-space reflections march only 64 pixels: a lit
  skyline left a stub. By day it is off and engine reflections do the work. Reflections of things nearer than 25 m, and those turned more than 45 degrees from the view, are missing.
- Rain: rings within some 30 m of the camera, and rougher, duller water.

## How it works
| Part | Method |
|---|---|
| Open sea | four FFT patches, 256 x 256, of 1021 / 167 / 39.7 / 9.13 m; JONSWAP by fetch, TMA depth factor, Hasselmann spreading, two swells; omega^2 = g k tanh(kd); choppy displacement; whitecaps where the surface folds |
| Shore | shallow-water equations on 512 x 512 m at 1 m, moving with the camera; the open sea is fed in at its deep side; refraction, shoaling, sheltering, breaking fronts, run-up and backwash are results |
| Foam, wet sand | 1024 x 1024 maps carried by the computed flow; ages from solid to lace; sand stays a mirror for seconds, damp for minutes |
| Wakes | linear deep-water waves on 256 x 256 m at 0.5 m (Tessendorf's iWave); sleeps 45 s after the last boat |
| Surface | ten nested square rings, 0.5 m to 256 m cells, about 16 km each way, fixed to the world grid |
| Picture | opaque: engine reflections (sky, SSR), Fresnel, absorption by depth, caustics and refraction of an analytic bed. No real transparency: objects under water are not seen |

## Cost
**Not measured on the Mac.** Counts per 30 fps frame: spectrum, FFT and mip levels 10 dispatches over 4 patches of 256 x 256, always. Near open coast only: shore 3 to 5 dispatches over 262,144 cells per solver step, foam 1 dispatch over
1,048,576 cells and two copies of 8.4 MB. Wakes 2 dispatches over 262,144 cells, not in Miami. About 260,000 triangles, a heavy pixel shader where foam is dense or, at night, nine lookups per pixel. Night: one extra view of the far scene
(233,472 pixels, all draw calls in its frustum) every sixth frame: the part to watch for a hitch.
GPU memory by calculation: about 84 MB for the simulation, about 4 MB for the night picture, 72 MB for Miami's depth map. The software renderer here says nothing about frame time.
If it is too slow, first halve `F` (foam) and `M` (shore) in both scripts.

## Checks
- `python3 Runtime/ocean/check_shore.py`: still water stays still over a rough bed, mass error 0.05 % over 40 s.
- `check.gd ... modes=1`, then `check_motion.py`: waves of 27 to 200 m travel at the theoretical speed (median ratio 0.999 to 1.000). At 9 to 25 m the test reads 0.89 to 0.99 because waves running the other way share the same modes; it does not prove those.
- Pictures: `Runtime/app/ocean/check.gd` (options in its first lines).

## Known limits
- Breakers have a steep front but no curling lip: a height field cannot fold over. There is no flying spray in real time yet (the offline version has it).
- Wakes: waves of 4 to 8 m travel at 91 to 93 % of the true speed, those of 16 m and more at 70 % or less, so the long transverse waves behind fast boats come out too short.
- At grazing angles over shallow sand the bed is a pattern, not the real bottom. Whitecap coverage is set by eye, not calibrated.
- Miami's sand bar, seagrass and turbidity are assumed, and so are the depths listed above. No depth map yet for the real Iceland, Amalfi, Dubai or Norway.
- Never seen on a Mac; TAA or MetalFX smearing of foam is untested.

## Pictures from the app
`Runtime/app/ocean/app_shot.gd` (options in its first lines) puts the car at a metre of the set path and takes several views in one start, with the app's own chase camera or one turned to the side.
`--at` does not hold in the app: with a set path the position follows the clock.

## Status, 2026-12-25
Miami's bay built; pictures in `Handoff/renders/ocean/miami_*`. Material errors: the working textures alternate, the material reads a third one that is never exchanged, and the mesh stays hidden until all exist. The original errors could not
be reproduced on this machine (nor without the app's own guard), so the fix is proven only by logs without errors here.
**Not viewed:** Amalfi's deep-water stability. **Not met by Miami's camera:** the damp-sand fringe; from Ocean Drive the sea is a thin band at the horizon behind park and dunes.
**Wanting:** in rain the water is too dark against the sky and the rings do not show from the bridge; screen-space reflections leave small brown dashes on near water by day; the night columns are grainy; wave texture nearer than 30 m is soft; boats' hulls come from rt/cast and were not in the test pictures; ship waves have no height, only slope. Bay current, rain on the water, and the road ripple: `FLOW.md`.
