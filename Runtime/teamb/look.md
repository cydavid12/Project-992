# look: exposure, contrast and grade
Branch fin/look (from gk/grade; its nine-knot curve in `finish.gdshader`, its engine meter and its cloud edits were thrown out: the curve never ran on the Mac
at balanced, because `cut_finish` swaps that shader out by day, and it had kinks; clouds belong to job clouds).
## What changed (Runtime/light only)
1. **The eye** (`shaders/meter.glsl`, `air_effect.gd`, `light_rig.gd`: `eye_stops`, `_look_round`). Every 4th picture 768 points of the finished surfaces are read, without
   sky and without the Porsche, before the air is added. Their mean, as a share of what open ground gets, decides: shade opens by up to 2.0 stops, a pale open causeway
   closes by up to 0.4. Followed over about 2 s, never faster than 0.9 stops a second. By day only; fades out with the dusk; off in tunnels (`enclosed` has its own value).
   In shade the white balance goes part of the way to skylight, so streets under trees are not blue.
2. **Contrast by hour and weather** (`grade()`): the engine's own AgX curve gets its slope from sun height, deck, rain, haze and shade: 1.25 (all it had) to 1.50 at high
   sun; white point 6 by day for bright cloud rims. Lens veil 3.5 % to 1.3 % by day (that veil was the grey on black rubber and glass), 2.6 % at low sun, 5 % at night as before.
   Open ground 0.25 stops darker (`day_lift` 0.80). Night numbers are untouched.
3. **Air near the camera** (`aerial.glsl`): the table's first slice is at 62 m and its straight line gave the first metres too much air; now as much as they have.
4. A jump of the clock takes the new exposure in one step (it used to drift there).
## Cost
Meter: one dispatch of one group every 4th picture, at most 1,536 texel reads, one 16-byte read-back that never waits. Curve and veil: numbers the engine reads anyway, 0.
Aerial: one square root a pixel, no read. Nothing timed on the Mac.
