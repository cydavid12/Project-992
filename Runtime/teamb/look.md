READY 43e6d64 (branch fin/look, from fin/next 7bc81dd). The older hand-in of this job (exposure, grade) is at the end.
# look: tail light, spray, barriers, road texture

**What was wrong, measured or read in the code**
- Tail light: 3800 cd/m2 of pure red went into the tone curve far above a white card at dusk and at night (worked out from the exposure formula, not measured). AgX turns pure red pink from about 0.8 on (0.5 -> 181,12,0; 2 -> 251,115,81; 8 -> 255,196,173).
- Red balls when braking: each card of spray took a quarter of the brake light, at any distance, had a hard noisy edge and stood 45 cm high.
- Road grain: **not** the texel size. Asphalt is 1.5 mm, causeway concrete 1.2 mm a texel, contrast 0.67 and 0.38, filter 16x, no bias set by us. It was **motion blur**: shutter half a frame = 45 cm of smear at 100 km/h. Also roughness halved towards one value, 14 % broad blotches, crack mask stretched over 16 m (cracks as wide as a hand).
- Pavement: here the scan itself was weak. "scuffed cement" is a smooth indoor floor: contrast 0.13, slope 0.04. Replaced by `concrete_floor_03` (Poly Haven, CC0, broomed concrete, already in the app): 0.38 and 0.19.
- Barriers: wall shader made for house fronts, its long rain runs gave the even stripes.

**Changed**
1. `car.gd`, `lamp`, `glass`, `body.gdshader`, `main.gd` (1 line): red rises softly to a ceiling per lamp in picture units; bar hot in the middle, deep red at its rims, fading out in a dark red lens; blocks of the outer lamps glow like embers; braking about twice the bar plus blocks and third lamp; faint red on bumper and road.
2. `fall.glsl`, `fall.gd`: spray is low mist, wider than high, from tyres and diffuser, plus threads of drops at the tyres; throws back a few hundredths of the tail light, only close to it; beams of a car behind light it. Rain at 1/100 s, thinner.
3. New `worldgen/godot/shaders/barrier.gdshader` (`pack.gd`): pieces of 5 m (where the built joints already are; not 6), own age, some replaced, air holes, form marks, rubber and scrapes low, rust below fixings, damp foot with grit, orange reflector on every fourth piece.
4. `driven.gdshaderinc`, `paint_wg`, `pave.gdshaderinc`, `regions.json`: roughness and height at 85 % instead of 50; narrow cracks; calmer blotches; clearer tyre paths; concrete slabs 5 m with sawn grooves; paint wears stone by stone, not in big flakes.
5. `lens_effect.gd`: shutter 0.5 -> 0.06 (1/500 s). **A choice of taste**: less feeling of speed for sharp ground. `--shutter=0.25` to compare.
6. `traffic.gdshader`: rubber and arch lining nearly black, less gloss (not seen in a picture).

**Cost, counted, not timed.** Texture reads a pixel: road and paint one fewer each; barrier 4 (wall shader 4 to 6); spray, lamps equal. Spray cards 64 -> 60 a car, those that would only pass the camera are dropped before drawing. One more lamp in the rain at most. No pass or draw call more. More arithmetic: lamps, grooves, barrier near. Short shutter: the blur pass has far fewer tiles to blur.

**Must be rebuilt**
- Barrier, road and paint numbers: pack again with `P992_MATS=1`. Slabs exactly 5 m from link to link: tiles too (`lane_uv.py`); without it one odd slab where links meet.
- Pavement: `cd Runtime/streets && python3 -I fetch.py --only pave && ./prepare.sh bptc 2048 pave`, then `plug_in.sh`.
- Tail light, spray, rain, tyres, shutter: only `plug_in.sh` and import.

**Tests.** `run.gd` 300 checks, 0 failed; `steady.gd` 121, 0 failed; `all_scripts.sh` 213 scripts, 150 shaders, 0 bad, shader check 0 to look at; `vehicle/check.gd` ALL PASS; `check_assets.py` passed; `test_lane_uv.py`, `test_streets.py` ok.
**Pictures** `Handoff/renders/look/`: `spray_mac_before_bench_after` (left the Mac), `tail_app_before_bench_night_day`, `barrier_before_after` (left the packed material), `road_app_before_bench_after`. Before and after differ in place and light, except the barrier. The colour of the grit at its foot was changed once more after the picture. All from `tests/look_bench.tscn` (software renderer, plain sky, real packed materials), not the city.

**NOT checked.** The real city; the Mac; frame time; motion (does sharp grain flicker at 30 pictures a second?); the new pavement scan in the engine; tyres and paint flakes in the engine; far levels of the barrier.
**Still fake.** Leaves in the corner are only colour. No real holes in chipped joints. Kerbs share the pavement scan. The outer lamps have no real depth.
**Not looked into.** The kinked yellow line at km 4.35.
**Off.** `car.eye = 0` line in `main.gd` (old scale of the ceiling); `--no-fall`; `"barrier": ["wall", "cwall"]` in `pack.gd`; `--shutter=0.5`; `regions.json` for the road.
**Files of others.** light/lens_effect.gd, worldgen/pack.gd, traffic.gdshader, streets.

---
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
