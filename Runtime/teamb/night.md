# night: hand-in (branch fin/night)
READY ab02bea

## Second hand-in, 26 December 10:45
**Black road at km 1.2: found.** Neither reach, count nor pools. `app_rig.gd` asked for the announced lamps only every 45th picture: a picture taken after 9 had none of the 31 lamp nodes near the road (headless on the real tiles: 236 heads and 0 lit until picture 45, then 508 and 20 lit). In the app: 1.5 s of darkness at the start and after a tile changed its level. Now with the next picture. The Porsche was dark for the same reason.
**Beam edge**: the side of the projector's cone, cut at 1 % of the peak. Beam now fades from 17 to 43 degrees, cone 44 instead of 36 degrees, picture 512 instead of 384 pixels.
**Globes** 6,500 instead of 4,500 lumens (my choice, for a mid grey road).
**Cobalt in unlit places**: the camera is balanced for lamps (3,900 K: blue 2.8 times red), and moon and sky light went through it like everything else; film and saturation then widened it. Now moonlight on things, and the sky where it serves as light (reflection map, probes), are given nearly the grey of that balance (`unlit_grey` 0.78). The sky one looks at is unchanged. It is one rule for the whole night, not one for each place, so nothing can jump between lamps.
| hue, saturation (`tests/unlit.gd`, plain shapes) | asphalt | white wall | silver |
|---|---|---|---|
| full moon, no lamp | 221, .68 to 220, .19 | 216, .21 to 45, .03 | 217, .47 to 214, .05 |
| no moon, no lamp | 225, .75 to 210, .26 | 216, .19 to 60, .04 | 219, .39 to 204, .02 |
| beside a lamp | 30, .48 to 31, .48 | 219, .26 to 40, .05 (above the lamp) | 21, .25 to 30, .36 |
| sun -5.7 | 217, .71 to 218, .35 | 224, .30 to 235, .09 | 217, .58 to 223, .23 |
Light is equally strong, but the brightest channel of unlit asphalt falls (.11 to .06 by moon, .06 to .03 without).
**Cost** no pass, no texture read; one line in the sky shader. The wider beam covers more pavement.
**Pictures** `ocean_km1_2_before_after.jpg` (real city, 9 pictures each; the palm strings are missing on the right only because that copy was older than `holiday`), `unlit_before_after.jpg` (above before; moon, dark, lamp, dusk).
**Tests** `run.gd` 260 checks: first run 1 failed (a tile's waiting time in ms, while a drawing ran beside it), second run 0 failed. `all_scripts.sh` 177, 0 do not load.
**Not checked** Mac; the shops' street again; real city without lamps, at dusk, in rain; driving from lamp to lamp in pictures.
**Off** `rig.unlit_grey = 0`.

## First hand-in
**Changed**
- Earlier version (c7172b5) read line by line and kept: shorter reach of every lamp, lamps chosen only where their light reaches the picture, pools unshaded, lamp shadow bias in metres with a 32-bit atlas (stripes), one projector beam with shadow for the Porsche instead of two, a patch of backscatter on the road.
- Own: headlamp colour neutral and backscatter lowered by 40 % (it was a blue sheet in the test picture); sky gradient, blue above, lamp colour at the horizon, bellies of clouds lit warmer, moon on clouds and air times 3 (`moon_picture`; light on the ground unchanged); `light/p992_light/neon.gd`: the 3 coloured hotel fronts nearest to the car light pavement, road, people and paint; brake light on the road: a third of the lumens, reach 2.6 m instead of 4; porch light on hotel fronts in pools instead of an even wash.
- Files of others, few lines: `facades/godot/shaders/stucco.gdshader` (one line, arithmetic only; `speed` changes other lines of it), `vehicle/godot/car.gd`, `traffic.gd`, `app/core/shadow_plan.gd` (32-bit lamp atlas).

**Cost, counted (tests/night.gd, only=count, 20 lamps; arithmetic, not a time)**
| lamps a pixel | before, mean / p95 | now, mean / p95 |
|---|---|---|
| low posts (Ocean Drive), driving view | 5.39 / 7 | 3.06 / 4 |
| tall posts, driving view | 3.49 / 5 | 2.68 / 3 |
- To that come at most 3 front lamps of 13 m reach, no shadows, only near hotel fronts. Porsche beams 2 to 1. No new pass, no new texture read in sky or walls; one decal with one picture on the road ahead. Drawn pools no longer compute the lamps around them.
- The lamp atlas in 32 bits takes twice the memory of 16.
- Tried and left: real lamps to 90 m instead of 170: 3.06 to 3.00 while driving, not worth it.

**Tests**: `P992 tests: 195 checks, 0 failed` (no built city here). New checks: reach, shadow bias, choice of lamps, beam, coloured fronts.
**Pictures**: `Handoff/renders/night/street_before_after.jpg`, a made-up street, left before, right now (the light bars of the made-up fronts hang lower on the right). Not the city.

**Not checked**: any time; the real city, Porsche, palms and hotel fronts at night; dusk and rain pictures; the porch pools (shader not drawn here); brake pool. Whether 33 ms is reached is open: nothing here proves it.
**Still fake**: the glow at the horizon is lighter but hardly warm in the test picture; the light of the fronts passes through walls and palms; the beam patch lies over lane lines instead of lighting them; trees stay dark; far lamps still run into a line at the vanishing point.
**The Mac must check**: profile ocean-dusk, ocean-night, ocean-rain (opaque, transparent, cluster); sky colour; stripes on paint; colour jumps when hotels pass; beam strength on real asphalt.
**Switch off**: `rig.neon.most = 0`; sky parameter `night_blue` w = 0; `rig.moon_picture = 1`; `Headlamps.RETRO = 0`; or revert the commits.
