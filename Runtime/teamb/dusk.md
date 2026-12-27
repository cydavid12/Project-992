READY 11babb4

# dusk: lighting and sunsets

**Found by numbers first** (table: `check_dusk.gd -- print=1`). Sun and shade were right in strength and colour (17:12: sun 3080 K, 8300 lux; shade 3200 lux). Wrong were these:
1. **Clouds changed from sun to moon at -1.1 degrees** (`clouds.glsl`), so every cloud went grey in the minutes in which real ones burn. The sun now lights them from below until the earth's shadow reaches them: heaps to about -1.5, ice at 9 km to -3.5. After that the bright strip of sky where it set lights what faces it.
2. **The sun fell by 0.6 degrees in one picture** (`almanac.gd`: refraction cut off at -2). The light dropped by a whole stop within a frame, in the best minute of the evening. Now at most 0.32 stops a minute (before 0.95).
3. **The camera balance took the warmth out** of a low sun and turned shade mauve. Now nearly daylight film: golden light, blue shade.
4. **One exposure for a bright sky and a dark street.** Now as a photographer does it: `HOUR` in `light_rig.gd` opens by up to 0.75 stops after sunset, and the sky one SEES is held back by a graduated filter; the light it GIVES stays whole. By day the same filter deepens the blue. The brightest parts are rolled off so that they keep their orange.

Asphalt in shade, share of white, calculated (`check_dusk.gd`):

| | 17:12 | 17:35 | 17:45 | 17:55 | 18:04 | 18:30 | 22:00 |
|---|---|---|---|---|---|---|---|
| before | .037 | .040 | .030 | .026 | .026 | .026 | .025 |
| now | .042 | .052 | .044 | .044 | .038 | .026 | .024 |

- **Evenings differ** (`evening_of`, `_dusk` in `app_rig.gd`): drawn from the date, 36 % glorious (high ice cloud over half the sky, heaps make way, a low sun finds a gap), others quiet with thin cloud and calmer colours. Rain and closed decks are left alone. 25 December 2026 is quiet, 27 and 28 December are glorious.
- **Red band** over the place of the sunset from +0.5 to -11 degrees; far towers take the depth of the sky (`aerial.glsl`).
- **Night:** the sky's light on things (what walls, haze and windows send back) times 1.7; lamps, neon and exposure as they were. The sky one sees is indigo with a rose horizon instead of grey.
- **Lamps of all cars from sunset on** (`car_lamps`: 1 below 120 lux), ten minutes before the street lamps. **Dipped beam:** the car hid the middle of its own beam, so the broad foreground is twice as strong and what the road throws back is 2.3 times as strong (`headlamps.gd`). It now shows on both sides of the bonnet.

**Cost.** No pass, no draw call, no triangle. Sky shader: some 25 arithmetic operations and one `exp` a sky pixel. Cloud map: 2 texture reads a ray and one `exp` a lit step, only between +11 and -6 degrees (131.6 to 133.6 reads a ray). Aerial pass: one `smoothstep`. Car beams are lit about ten minutes a day longer. Not measured on a Mac.
**Rebuild: nothing.** `plug_in.sh` copies light and car; shaders are compiled anew once.

**Tests** (final code, after merging fin/next dfb08da): `run.gd` 300 checks, 0 failed; `steady.gd` 121, 0 failed; `all_scripts.sh` 0 bad; `check_assets.py` passed; `check_eye`, `check_smooth`, `check_clouds`, `check_almanac` 0 failed. **New** `light/test/check_dusk.gd`: pins sun colour, light, exposure and asphalt by sun height, no jumps from 15:00 to 02:00 in three weathers, evenings differ, a storm stays a storm. New bench street with the real car: `tests/night.gd -- only=dusk`.

**Pictures** `Handoff/renders/dusk`: `before_after.jpg` (left the Mac's round 6 at its highest preset, right now, drawn on the processor at 960x540, "balanced", clear weather, other date and clouds). `evening_km06.jpg`: 17:10, 17:35 (cloudy), 17:45 glorious, 17:45 quiet, 18:04, 18:30, 22:00, 13:00; 17:10, 17:35 and 13:00 were drawn a few steps before the final numbers, as was the Brickell picture. `skies_before_quiet_glorious.jpg`: the cloud shader as C++, three rows each before, quiet, glorious (sun at 4.3, 0, -2, -4.3, -6.4, -11.8 degrees).

**NOT checked:** a Mac, frame time, motion from minute to minute as seen (numbers only), rain and wet road at dusk, water, Ocean Drive and the Design District with these numbers, the city of today's build (pictures use the packed city of 26 December).
**Still weak:** road between lamps on the causeway and in Brickell is hardly brighter at night than before; street lamps and their spill on walls were not touched. On a glorious evening pale concrete turns quite pink about 17:45. On Ocean Drive the houses west of the road keep a low sun off the street, as in reality: warmth comes there from the sky only. A closed deck stays grey.
**Off:** `rig.grade_on = false` (exposure, filter, colours); `evening_of` returning 0 (all evenings quiet); `RETRO = 0.0035`, `PATCH_NITS = 2.0` (beam); `car_lamps` out of `main.gd` (two places).
**Files of others:** `app/main.gd`, `app/tests/night.gd`, `vehicle/godot/headlamps.gd`.
**Seen by the way:** the app can hang when it closes after `--shot` on the processor (once for 35 minutes, with the drawing lock held). A small honeycomb of bright flecks stands high in the sky at km 6.5 in cloudy weather; cause not looked for.
