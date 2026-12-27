READY @@

# dusk: lighting and sunsets

**Found by numbers first** (table: `check_dusk.gd -- print=1`). Sun and shade were right in strength and colour (17:12: sun 3080 K, 8300 lux; shade 3200 lux). Wrong were these:
1. **Clouds changed from sun to moon at -1.1 degrees** (`clouds.glsl`), so every cloud went grey in the minutes in which real ones burn. The sun now lights them from below until the earth's shadow reaches them: heaps to about -1.5, ice at 9 km to -3.5. After that the bright strip of sky where it set lights what faces it.
2. **The sun fell by 0.6 degrees in one picture** (`almanac.gd`: refraction cut off at -2). The light dropped by a whole stop within a frame, in the best minute of the evening. Now at most 0.32 stops a minute (before 0.95).
3. **The camera balance took the warmth out** of a low sun and turned shade mauve. Now nearly daylight film: golden light, blue shade.
4. **One exposure for a bright sky and a dark street.** Now as a photographer does it: `HOUR` in `light_rig.gd` opens by up to 0.85 stops after sunset, and the sky one SEES is held back by a graduated filter; the light it GIVES stays whole. By day the same filter deepens the blue. The brightest parts are rolled off so that they keep their orange.

| asphalt in shade, share of white | 17:12 | 17:35 | 17:45 | 17:55 | 18:04 | 18:30 | 22:00 |
|---|---|---|---|---|---|---|---|
| before | .037 | .040 | .030 | .026 | .026 | .026 | .025 |
| now | .042 | .057 | .049 | .048 | .039 | .026 | .024 |

- **Evenings differ** (`evening_of`, `_dusk` in `app_rig.gd`): drawn from the date, 36 % glorious (high ice cloud over half the sky, heaps make way, a low sun finds a gap), others quiet with thin cloud and calmer colours. Rain and closed decks are left alone. 25 December 2026 is quiet, 27 and 28 December are glorious.
- **Red band** over the place of the sunset from +0.5 to -13 degrees; far towers take the depth of the sky (`aerial.glsl`).
- **Night:** the sky's light on things (what walls, haze and windows send back) times 1.7; lamps, neon and exposure as they were.
- **Lamps of all cars from sunset on** (`car_lamps`: 1 below 120 lux), ten minutes before the street lamps. **Dipped beam:** the car hid the middle of its own beam, so the broad foreground is twice as strong and what the road throws back is 2.3 times as strong (`headlamps.gd`). It now shows on both sides of the bonnet.

**Cost.** No pass, no draw call, no triangle. Sky shader: some 25 arithmetic operations and one `exp` a sky pixel. Cloud map: 2 texture reads a ray and one `exp` a lit step, only between +11 and -6 degrees (131.6 to 133.6 reads a ray). Aerial pass: one `smoothstep`. Car beams are lit about ten minutes a day longer. Not measured on a Mac.
**Rebuild: nothing.** `plug_in.sh` copies light and car; shaders are compiled anew once.
