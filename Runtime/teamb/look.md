# look: exposure, contrast and grade
READY 7170dac (code; later commits only add this note and pictures)
Branch fin/look (from gk/grade; its nine-knot curve in `finish.gdshader`, its engine meter and its cloud edits were thrown out: the curve never ran on the Mac
at balanced, because `cut_finish` swaps that shader out by day, and it had kinks; clouds belong to job clouds).
## What changed (Runtime/light only)
1. **The eye** (`shaders/meter.glsl`, `air_effect.gd`; `eye_stops`, `night_stops`, `_look_round` in `light_rig.gd`). Every 4th picture 768 points of the surfaces ahead are read,
   without sky and Porsche, before the air is added. Shade by day opens by up to 2.2 stops, a pale open causeway closes by up to 0.4; at night only places without lamps open,
   by up to 1.5 (lit streets keep the measured night). Followed over about 2 s, at most 0.9 stops a second. In shade the white balance goes part of the way to skylight.
2. **Contrast** (`grade()`): slope of the engine's own AgX curve 1.28 to 1.50 by sun, deck, rain, haze and shade (1.25 before; night stays 1.25); white point 6 by day;
   lens veil 3.5 to 1.3 % by day (it was the grey on black rubber).
3. **Split tone** (`split()`): cool shade and warm lights by day, peach at low sun, pink after sunset in sky and reflections only; asphalt and silver near neutral.
4. **Air near the camera** (`aerial.glsl`): the first 62 m got up to 6 times the air they have; corrected.
5. A jump of the clock takes the new exposure in one step.
## Cost (counted, not timed on the Mac)
Meter: one group every 4th picture, at most 1,536 texel reads, one 16-byte read-back that never waits. Contrast, veil, white: 0. Split tone: 3 reads of a 128 x 1 table a pixel in the
tone pass that runs anyway. Aerial: one square root a pixel. Nothing saved.
## Tests
`check_eye.gd` 13 ok, 0 failed. App `tests/run.gd` 151 checks, 0 failed. `check_smooth.gd`: storm 0.06 stops a second, 0 lost numbers.
`grade_shot.gd` (software renderer, plain shapes, middle tone before/after): shade 10:00 0.15 -> 0.26, shade in a storm 0.19 -> 0.30, noon black 0.09 -> 0.05, middle 0.42 -> 0.41.
## Pictures (Handoff/renders/look)
`test_street_before_after.jpg`: really drawn, left before. `estimate_on_round2_pictures.jpg`: the Mac's old pictures (km 4.6, 28.2, 11.8, 13.4, 6.5, Ocean Drive low sun, dusk, night km 11.8)
with the new curve worked out by arithmetic. **An estimate, not a rendering.**
## Not checked
Anything in the real city or on the Mac: the read-back and the split table on Metal, the look, the time. The ride through light and shade was checked with numbers only
(`grade_shot.gd drive=1` never got a drawing slot). `calibrate.py` was not run (it needs city pictures).
Still fake: km 4.6 stays pale because its road is sand-coloured (job asphalt); flat clouds (job clouds); a car in moonlight without lamps looks too blue.
## Switch off
`rig.use_meter = false` (eye), `rig.grade_on = false` (contrast, veil, tone, exposure as before).
