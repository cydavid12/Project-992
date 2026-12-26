# porsche (branch fin/porsche)
**Changed**
- Paint: a stronger clear coat (.85) was tried and taken back at the merge (.36 as before): hardly better by day, ragged borders more visible.
- Rain: beads of three sizes and running drops on panels and glass; before, wet paint showed almost none.
- Light bar and brake lights throw a soft red light on the panels below and above.
- Wing, dirt and exhaust pops run by themselves (`habits.gd`); body springs feel the road (up to about 11 mm).
- Rain, wetness, snow and blown sand now reach the car (they were never sent).
- Normals of mirroring panels smoothed in the export (`pack.py calm()`).
- Screen reflections off the paint (`no_ssr.gd`): built, no cure, off by default; try with `--no-ssr-on-car`.

**Pictures** `Handoff/renders/porsche/`: day and rain, left before, right after; night (after only). Stand-in street, software renderer.

**Tests, after merging main**: `tests/run.gd` 191 checks, 0 failed; `vehicle/check.gd` ALL PASS; `vehicle/test/habits.gd` ALL PASS.

**Not solved**
- Ragged reflection borders on haunch and lid corners, the point named in the job. Neither no_ssr nor calm() removes them; with the stronger coat they show at least as much as before. Cause unknown.
- Carbon of the wing reads as smooth dark metal; exhaust lips slightly angular close up; drops look like flat dots close up.

**Not checked**: a Mac, frame time (no cost was measured, before or after), the car in the real Miami world with this paint, side views, pops and wing in motion.

**To do when merging**: `python3 Runtime/vehicle/export/pack.py <cache/rtvehicle/final> <cache/runtime/vehicle>` and `Runtime/vehicle/install.sh`; the car files are not in git. 34 s, geometry budgets kept.

**Switch off**: paint values in `shaders/body.gdshader`; the `no_ssr` call in `main.gd`; the `calm` call in `pack.py`.

**Files of others**: `Runtime/app/main.gd` (`weather_on`, `no_ssr` call), `Runtime/app/tests/run.gd` (`_car_weather`).

READY d061c51
