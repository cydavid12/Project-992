# reflect: what paint, glass and carbon of the Porsche mirror (branch fin/reflect)
READY e03c520 (a77e5f3 was the first hand-in)

**Causes of the torn reflections, each proven**
1. The reduced body. Its normals were those of whichever corner survived (up to a degree off) and ran straight across triangles centimetres long; every mirrored line broke at the triangle edges. `Handoff/renders/reflect/zebra_before_after.png` (stripes, at the Mac's pixel size) and `lacquer_before_after.jpg` (what the lacquer mirrors in a street of blocks; worked out in numpy from the real car files, not drawn by the engine).
2. Screen reflections at half size on the paint: a lit sign is found for half a panel and ends in the middle of it (Mac picture `r3_ocean_night`, right haunch and bumper). Read in the engine's shaders; the picture with and without was not drawn.
Not a cause: the glass (transparent surfaces get no screen reflections in Godot 4.8).
3. The grain on the haunch in `n_ocean_day.png`: the sun's soft shadow edge, 8 random points a pixel. It is on the road too, and stands on the bench wherever a wide soft edge crosses the paint. The Mac's upscaler averages it over many pictures: in the three Mac pictures looked at there is none.

**Changed**
- `export/gloss.py` (in `pack.py`): paint, carbon and glass take the normals of the finished car; level 1 gets more corners where a mirrored line would stand 8 mm beside its place. Nothing is baked again.
- Screen reflections are off paint, carbon and lamps by default; a shop mirror still sees the whole car.
- Lacquer at .9 instead of .36, as on any car: sky, horizon and houses now show; read a little soft, so that the points of a probe picture do not show as steps.
- Stills drawn on the processor take 24 points for the sun's soft edges. The Mac is untouched by this.
- Probes one face a frame, with a picture of the car's own: OFF (`P992_PROBE=spread`). Godot draws all six faces in ONE frame today, a possible hitch every 30 m. In the numpy street the lacquer is wrong by .041 of white today and .012 with the car's own picture every 30 m; only then it moves with the passing houses (.20 against .79, 1 = exactly). The first engine picture showed two faults, both mended: the stations covered the car's picture (the engine takes the smallest box first), and the face cameras looked through a 38 degree lens instead of 90. After the second mend no picture has been drawn yet: do not switch it on.

**Cost** (counted, no time measured): Porsche 300 k to 342 k triangles, budget 345 k, draw calls equal. Saved: the screen march on the car's pixels. Added: two clears of one texel. With `spread`: at most one face a frame instead of six at once, but at 13 m/s about .17 faces a frame on average instead of .09.

**To do when merging**: `python3 Runtime/vehicle/export/pack.py cache/rtvehicle/final cache/runtime/vehicle` (15 s, needs raw.npz there; it says so if it is missing), then `Runtime/vehicle/install.sh`. Without this the splinters stay.

**Tests**: `tests/run.gd` 269 checks, 0 failed; `tests/steady.gd` 100, 0 failed; `all_scripts.sh` 179, 0 do not load; `vehicle/check.gd` ALL PASS; `light/test/check_probes.gd` 0 wrong. The shaders compiled and drew the bench picture `engine_after_chase.jpg` (stand-in street, no smoothing over time).

**Not checked**: the Mac; the real city with this car; night neon with and without screen reflections in one picture; rain on the new lacquer; motion.
**Still fake**: small saw teeth along the lower rim of the bumper; the car does not mirror itself or the traffic.

**The Mac should**: compare `r3_ocean_night` and `r3_ocean_day` at the haunches with and without `--ssr-on-car`; frame time of both; look at the haunch while palm shadows pass (grain in motion?); drive with `P992_PROBE=spread` and without and compare the slowest frames (`probe_draw` in the profile).

**Off**: `--ssr-on-car`; `coat` in `shaders/body.gdshader`; the `refine` call in `pack.py`.
**Files of others**: `Runtime/app/main.gd` (two lines), `Runtime/light/p992_light/street_probes.gd`.
