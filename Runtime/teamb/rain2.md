READY 9ca1153
# rain2: rain at night (branch fin/rain2, origin/main of 26 December evening merged)

**Causes**
- Dry-looking road: NOT the wetness (`--weather=rain` sets 1.0 at once) and NOT missing screen reflections (on, 48 steps, half size, also here). The water film never levelled the stones: the relief of the dry road at night (about 11 degrees by my estimate from the shader's numbers) stayed under water of roughness .42, so each point mirrored somewhere else. Also the engine's fade left a third of a reflection half a picture away.
- Popcorn: crowns 2 to 5 cm wide, lit from every side at .45 to 3.6 times a white card.
- Blue and beige lines: drops in our own head lamps and beside street lamps were as bright as white paper; the white head lamps look blue in the warm white balance of the night.
- Ghost wheels of parked cars: from reading the shader, not the rain pass. Wet tyres of `traffic.gdshader` got a clear lacquer of .8, roughness .03, so they mirrored the street like glass; the shutter blur of the passing camera then smears that. Rubber is now satin. NOT seen in a picture: no parked car stood in my test view. The ragged pale rim of a passing car's body is the grain of the shutter blur; not changed.

**Changed**
- `streets/surface.gdshaderinc` (road, paint, pavements): film levels the relief to 28 %, roughness .14 to .27; rings of drops fade out where they are finer than the picture and become a rougher mirror.
- `light/app_rig.gd`: reflection fades .05 / .8 on wet streets, the engine's .15 / 2.0 when dry.
- `shaders/fall.glsl`: crowns 6 to 15 mm wide on the car, a flat breath of mist as every fifth, a few brighter ones; drops pass light on (side light .2 of a card, bright only before a lamp); thinner, softer streaks, none right before the lens.
- `core/fall_effect.gd`, `fall.gd`: shader built when the effect is made at the start; the three warm-up draws count only once it was really drawn.

**Cost, counted, not timed.** Rain .7: quads 14,192 to 13,939 (streaks 3391 to 4198, far 6765 to 6615, splashes 3640 to 2730, swathes 396). Smallest streak 4.3 to 2.9 px wide. Depth reads for splashes a quarter fewer. Passes and draw calls equal. Road: texture reads equal, two derivatives more, ring arithmetic skipped far off. Screen reflections: same pixels, same 48-step limit; calmer normals may let single rays run longer. Whether it is faster only the Mac can say (`--profile`, spot ocean-rain).

**Tests.** `tests/run.gd` 279 checks, 0 failed. `tests/weather_play.gd` 9 kinds, 0 faults. `all_scripts.sh` 182 scripts, 136 shaders, 0 bad, shader check 0 to look at.

**Not checked.** Mac and Metal, frame time, motion (does the road glitter?), ghost wheels, daytime rain, snow, drizzle, drying road, people, neon close by; the first-drop hitch itself. After the pictures two safety edits (derivative out of a branch, a division guarded) were compiled, not drawn again.

**Still fake.** The near road between lamps stays plain dark; puddles hardly show as pools of their own; splashes ignore what shades them; reflections end at the edge of the picture.

**Off.** `--no-fall`; road: the two lines of `film` in `weather_at`. **Files of others:** surface.gdshaderinc, app_rig.gd, traffic.gdshader. Porsche paint and its probe untouched; fin/reflect read, it no longer changes the road.
