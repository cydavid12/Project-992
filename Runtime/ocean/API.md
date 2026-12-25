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
- Miami: `python3 Runtime/worldgen/wg_import.py miami && python3 Runtime/ocean/bed_from_world.py miami <world folder>` (15 s, 42 MB). Same land outline as the tiles. Depths are assumed profiles, NOT surveyed.
- **The sand the waves run over must lie within about 5 cm of this map** (the water sheet floats 4 to 6 cm above it), otherwise sand pokes through or water floats. Sea walls: put the land height right behind the wall; the step reflects waves.
- The water also draws the wet sand it has covered (2.5 minutes), then hands over to your beach. Its sand colour is `sand` in `LOOKS`: match it.

## For director and vehicle: boats
```gdscript
ocean.height_at(x, z)                       # metres, world coordinates; 2 to 4 frames old; waves under 8 m wavelength left out
ocean.float_pose(x, z, yaw, length, beam)   # {y, pitch, roll} in the app's convention
ocean.boats = [{x, z, yaw, speed, length, beam, draught}]     # every frame, up to 16: bow waves, V wake and churned foam within 128 m of the camera
```
The query is for a handful of hulls per frame (GDScript). With `--headless` it returns the still level.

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
**Not measured on the Mac.** Per 30 fps frame: spectrum and FFT 10 dispatches over 4 patches, shore 3 (5 where the place depth is over 8 m), foam 1 (1 M cells), wakes 2 with boats, about 260,000 triangles, a heavy pixel shader where foam is dense.
GPU memory by calculation: about 65 MB plus the depth map (42 MB for Miami). The software renderer here says nothing about frame time.
If it is too slow, first halve `F` (foam) and `M` (shore) in both scripts.

## Checks
- `python3 Runtime/ocean/check_shore.py`: still water stays still over a rough bed, mass error 0.05 % over 40 s.
- `check.gd ... modes=1`, then `check_motion.py`: waves of 27 to 200 m travel at the theoretical speed (median ratio 0.999 to 1.000). At 9 to 25 m the test reads 0.89 to 0.99 because waves running the other way share the same modes; it does not prove those.
- Pictures: `Runtime/app/ocean/check.gd` (options in its first lines).

## Known limits
- Breakers have a steep front but no curling lip: a height field cannot fold over. There is no flying spray in real time yet (the offline version has it).
- Wakes: waves of 4 to 8 m travel at 91 to 93 % of the true speed, those of 16 m and more at 70 % or less, so the long transverse waves behind fast boats come out too short.
- At grazing angles over shallow sand the bed is a pattern, not the real bottom. Whitecap coverage is set by eye, not calibrated.
- Miami's depths, bar and seagrass are assumed. No depth map yet for the real Iceland, Amalfi, Dubai or Norway: they need a land outline like Miami's.
- Never seen in the app next to real tiles, nor on a Mac; TAA or MetalFX smearing of foam is untested.

## Status, 2026-12-25 04:20 UTC (paused by the coordinator)
Pictures: `Handoff/renders/ocean/` (software renderer, before the last fixes; `iceland_surf_6s` is one frame per second and older than `iceland_surf`; land is a bare depth-map mesh).
**Fixed but not yet looked at:** solver steps in deep places (Amalfi blew up at depth 14 before this), damp-sand fringe (speckled in `miami_beach`), V waves behind boats.
**Next:** view those three; run `tests/run.gd`; merge rt/runtime, build Miami (`Runtime/worldgen/build.sh miami`), `plug_in.sh`, and look at the sea beside real tiles.
Blender: only first crops of Iceland exist (`iceland_blender_reference_crop`); no full hero, no side by side with the old water, no Miami, Amalfi or fjord. Dropped by the coordinator.
**First job on resuming (reported by rt/runtime, 04:43 UTC, not reproduced here yet):** in the app at `--at=3180,-300`, "Texture (binding: 1, index 0) is not a valid texture" and "Uniforms were never supplied for set (3)"; before the first GPU frame also "expected: 2DArray, actual: 2D" for `disp` and `slope`. Suspects: ping-pong textures swapped through `texture_rd_rid`, and texture slots bound before they have a texture. Test inside the app, not only with `check.gd`.
