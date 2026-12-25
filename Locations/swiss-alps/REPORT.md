# Swiss Alps report (second pass)
**Works.** 758 m closed circuit; Motion check passes. Tunnel mouths cut into a snow slope: weathered concrete wing walls, snow caps, icicles, banks to the mouth, 40 m of straight bore, themed links (`tunnel_build.build_link`), exposure eased over 50 m, slush carried under the roof. Darker road with wet tracks; layered dirty banks; wind-ridged snow. `Effects/car_weather` with powder spray replaces my car snow. Gondola cabins in view.

**Measured** (hero frame, final, 1280x832, 48 samples, 4 cores). First pass 667 s, 6.33 GB. Second pass 1187 s, 7.28 GB; after main's haze fix 713 s, 5.74 GB, same picture (0.35 % difference). Spray costs about a quarter of the time. My own cuts (bounces, volume steps, texture limit, fewer tree variants) measured no gain.
Seam 0/1800: 0.22 %. Arrival 360 vs loop 720: 2.0 %; departure 0 vs loop 0: 2.7 % (rendered before a bank change). Departure ends dark; arrival starts dark.

**Wrong or unverified.**
- Wingsuit event built but not found in its test frame: switched off in `render_events.json`. Snowbank slide, hikers, ski bus not built.
- Car weather fails on a turned body, so it is created before Motion.
- Mouth still predates the haze fix. Lamp rows still curve deeper in. No ski tracks seen. In-loop tunnel interior and `render_mac.sh --time` never rendered.

**Left out.** Gallery, village, switchbacks, saddle, snowfall.
