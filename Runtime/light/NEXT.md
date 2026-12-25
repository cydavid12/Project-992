# Light: what is left (paused 25 December 2026)

Start with `API.md` (interface, test results, "What still looks like a game"). Branch `rt/light`. Source: `p992_light/`; `Runtime/app/tools/plug_in.sh` copies it into the app, so run that after every change. `test/run.sh` and `test/app_shot.sh` explain their arguments in their first lines. The Mac plays the `balanced` preset, which is light quality `medium`; ultra (`photo`) is for still pictures. Pictures for people: `P992_LIGHT=photo` or `high`. The scripts default to `test`, which is coarse.

## Done
- Night light calibrated on photographs: road between the lamps 0.6 % -> 3.0 % picture brightness. Still further from the photographs than before: glow around lamps, colour in the brightest parts, sky against the frame.
- Clouds (LIV13): no stepped or combed edges in low, medium, high; shapes change over minutes.
- Storm fault: 0 / 0 in the sky colour with the sun below -18 degrees and a closed deck gave a black picture. Fixed at the source and guarded; `check_smooth` passes in all three places.
- Flicker, test street, medium, 60 frames, clock nearly frozen, grain off. Share of pixels that jump and return by more than 1 level: night 13.0 -> 0.6 %, wet night 10.0 -> 0.7 %, day 15.7 -> 0.4 %. Main cause: `lens.glsl` and the lamp quads wrote alpha 1, which FSR 2 takes as "ignore the past". Rule: a pass keeps the colour buffer's alpha; an additive material keeps ALPHA small and scales EMISSION up.

## Not proven
- Nothing here has been timed or looked at on the Mac since these changes. MetalFX probably reads the same alpha mask; unproven.
- Flicker inside the Miami app, and while driving. `rig.travel()` ran twice a frame in the app; the fix is untested there.
- The last edit in `street_lamps.gd` (shadow distance checked every frame) was only checked without a picture.
- Other cities with the new lamp beams.

## Next, in this order
1. **Clouds at low sun look painted** (not started). Whole clouds are one flat yellow (`Handoff/renders/light/clouds_low_sun_after.jpg`). In photographs only the side and rims towards the sun are warm, bodies go grey-blue to mauve, far ones pinker, and the glow falls off away from the sun.
   Suspected, from an estimate only: `film()` in `shaders/lens.glsl` plus the 1.25 day colour gain (`lens.colour` in `light_rig.gd`) push bright cream until blue is 0. Test it: set `film := 0.0` in `lens_effect.gd` in a scratch copy and compare
   `test/run.sh 600 clouds.gd out=/tmp/x q=high size=960x540 hour=17 weather=broken cam=240,16,60`
   (sun at azimuth 240, 6.6 degrees up; yaw 330 = across, 60 = away; hour 17.7 = just below the horizon). If it is the cause, limit the gain so that no channel reaches 0; if not, test `amb` in `shaders/clouds.glsl`. Keep midday, storm and night as they are. Compare with the 21 dusk drives in `Runtime/reference/real.json`.
2. **Flicker in Miami**: build the world (`Runtime/worldgen/build.sh miami`, facades, director, `plug_in.sh`), `test/app_shot.sh COPY sync`, then
   `test/flicker_miami.sh COPY night --time=2026-12-25T21:00:00 --weather=clear` (this script has not been run yet).
   Memory: on the build of 25 December, 12:30, Godot reached about 13.9 GB even at 1280x720 and was killed at the 14.3 GB limit of the cloud machine. Later builds were not tried. Pixels are not the main cause; what is has not been found.
3. **Full-size night picture** of the calibrated street, on the Mac or a machine with more memory: `--world=miami --at=3075,40 --time=2026-12-25T21:00:00 --weather=clear --frames=48 --preset=ultra --scale=1`, 2560x1440.
4. **Causeways at dusk and night with the bay** (with the ocean track), then **Brickell at night** (not started).
5. Small: neon reflected in one shop window still flickers by 4 to 5 levels (screen-space reflections); high thin cloud drifts without changing shape.

## For other tracks (from reading the code, not measured)
- Streets, worldgen: `paint_wg.gdshader`, `paint.gdshader` and glass with high ALPHA probably switch the anti-aliasing off where they lie.
- Cast: `rainbow.gdshader` and `aurora.gdshader` use ALPHA = 1, the same problem.
- The Mac report mentions a van and a car turning green under street lamps. Not looked into; it may be the lamp colour.
