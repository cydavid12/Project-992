# night: hand-in (branch fin/night)
READY 76ae284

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

**Tests**: `P992 tests: 191 checks, 0 failed` (no built city here). New checks: reach, shadow bias, choice of lamps, beam, coloured fronts.
**Pictures**: `Handoff/renders/night/street_before_after.jpg`, a made-up street, left before, right now (the light bars of the made-up fronts hang lower on the right). Not the city.

**Not checked**: any time; the real city, Porsche, palms and hotel fronts at night; dusk and rain pictures; the porch pools (shader not drawn here); brake pool. Whether 33 ms is reached is open: nothing here proves it.
**Still fake**: the glow at the horizon is lighter but hardly warm in the test picture; the light of the fronts passes through walls and palms; the beam patch lies over lane lines instead of lighting them; trees stay dark; far lamps still run into a line at the vanishing point.
**The Mac must check**: profile ocean-dusk, ocean-night, ocean-rain (opaque, transparent, cluster); sky colour; stripes on paint; colour jumps when hotels pass; beam strength on real asphalt.
**Switch off**: `rig.neon.most = 0`; sky parameter `night_blue` w = 0; `rig.moon_picture = 1`; `Headlamps.RETRO = 0`; or revert the commits.
