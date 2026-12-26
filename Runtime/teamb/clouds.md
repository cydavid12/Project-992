# clouds: hand-in (branch fin/clouds)
READY 20bd050

**Better.** Broken fields of cumulus with grey-blue undersides and bright rims down to the horizon; thunderheads 13 km and more to the west on some afternoons (young: round heads; full grown: anvil); every day drawn from its date (size, depth, base, high cloud, distance one sees, midday heaps); a "clear" hour grows small heaps on most days. Low sun: gold lit sides, colder shade. Night: bellies lit from the city, dark sides, haze in front of far clouds; the sky is dark blue instead of cobalt. Humid air: one sees 14 to 44 km on a clear December day instead of 70.
**Second hand-in (undersides, night, rain deck).** Undersides have relief at three scales (lumps of 800 to 200 m hang down, 240 to 60 m tatters, fine ones near), a dark heart where much cloud lies above, light rims, a softer edge near the base. At night the town lights clouds towards the horizon and over downtown; overhead they are close to the sky. Rain deck: air towards the horizon darker (a third of the zenith in nature), 0.4 stops less exposure in rain, relief, three layers of slanting rain curtains 3 to 12 km off.
**Defects found and removed.** (1) The app moves its origin; the clouds jumped with it. (2) While the weather turned, clouds changed size around a point up to 100 km away and slid over the sky; a map was also written with changing weather (comb). (3) Outlines were ragged: lumps finer than a texel. (4) Tiny puffs stood as grids of dots.

**Cost, counted (cloud_desk.py, `medium`, texture reads for each of 36,288 rays a frame; not a time)**
| sky | before job | first hand-in | now |
|---|---|---|---|
| clear / with midday heaps | 121 / - | 129 / 149 | 107 / 146 |
| broken / with thunderheads | 184 / - | 176 / 187 | 176 / 188 |
| night, broken | - | 172 | 167 |
| cloudy / rain / storm | 324 / 435 / 445 | 257 / 304 / 272 | 253 / 271 / 220 |
A clear hour with midday heaps still costs 21 % more reads than the empty sky before, a broken sky with thunderheads 2 %; everything else less. The search strides up to three times as far where the field is bare. Sky shader: no read more. No new pass, texture or memory.

**Tests.** App 227 checks, 0 failed. `check_clouds.gd` (new) 4 ok: origin moved 1.4 km, clouds 0.21 m; weather turning, nothing slides beyond the wind (0.02 m/s); 30 days, 30 skies, 13 with towers. `check_eye` 0 failed. `check_smooth`: 0 lost numbers, storm steps as before. Clouds through 66 skies (storm to clear, sun 88 to -19 degrees): 0 lost numbers.
Driving at 16 m/s, 14 engine frames, `low`, 640 x 360: 0.000 % of the sky's pixels jump and return, largest step 3 of 255. A change of maps is probably not among them.
**Pictures** (`Handoff/renders/clouds`): `km6_before_after.jpg`, `km6_night_after.jpg`: engine on the processor, far city, plain water; made before the last small change (more heaps in clear hours). `desk_towers_lowsun.jpg`: the shader code run as C++, **not** the engine. New tools: `cloud_desk.py`, `sky_sheet.gd`, `sky_yard.sh`.

`desk_undersides_night_rain.jpg`: second hand-in, shader code as C++; the engine pictures show the FIRST hand-in (no drawing slot came free in 50 minutes).

**Not checked.** The second hand-in drawn by the engine (its shaders compile there); Mac time and Metal; the real city and road under these skies; cloud shade passing over streets; dusk after sunset in the engine; thunderheads in the engine at full size.
**Still fake.** Undersides of large near clouds are still softer than in a photograph. By day towers 2 km away still stand rather clear. No rain curtains under thunderheads; in the heaviest rain the sky stays an even grey. High cloud keeps its shape. Small near puffs are cotton-like. More cumulus means more minutes with the road in shade.
**Files of others.** `sky.gdshader`: `night_blue` weaker and greyer, haze in front of clouds (job night); `light_rig.gd` one exposure line for rain (job look); `app/tests/night.gd` one line with the same numbers.
**Off.** Day character: `day_look()` in `app_rig.gd`, return {}. Old air: remove `dry` of Miami in `places.json`. Thunderheads: `look.towers = 0`. All: revert the merge.
