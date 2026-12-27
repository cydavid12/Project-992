# Frame profile

Apple M5 (Apple9), 16384 MB, macOS 27.2.1, Godot 4.8-stable (official), metal. Preset balanced, picture 2940 x 1912, render scale 0.67, upscaler 4. World miami, seed 992. 75.7 s, complete.

Started without --gpu-profile: only the beginning and the end of the picture are timed. This is the figure that counts. Speed cuts that were on: no_dof, light_finish, plain_glow, no_contact, dry_ssr, fewer_lamps, far_plain, once, one_split, slow_clouds, thin_sun, dark_plain, dark_leaves.

GPU ms: the main picture (median). Frame ms: from picture to picture, so it also holds what is computed outside the main picture (sky, sea, mirror, probes). Saved = neighbouring baselines minus the variant; negative = costs more. ± = noise. Triangles and draw calls: what the switch removes per frame, seen by the camera / in the shadow passes. The engine keeps a lamp's shadow picture until something in its reach moves; the walkers count as moving also while they stand still here, so hiding them can save all lamp shadows at once.

## ocean-day
km 0.69, Ocean Drive, x 3125.9 z -422.7, 10:00, clear, sun 30.7 degrees. Car over the drawn road: 0.01 m. Loaded: cloud_shade:1.0, enclosed:0.0, ev:13.41, lamps_lit:1, lamps_with_shadow:0, parked:71, people:213, probes:7, sky_klux:9.98, sun_klux:71.7, sun_or_moon:true, tiles:91, traffic:78.

**Everything on: GPU 33.13 ms, frame 35.48 ms (28.2 fps), CPU 4.10 ms.** Drift over the spot -0.04 ms. Seen 1.49 M triangles in 1070 draw calls, shadows 710 k in 483. Video memory 2718 MB.

| switch | GPU ms saved | frame ms saved | triangles seen / shadow | draw calls seen / shadow | |
|---|---|---|---|---|---|
| the governor's last rung (everything given but render size) | 8.40 ±0.19 | 8.52 ±0.27 | 4 k / 194 k | 3 / 210 |  |
| speed cut turned round: no SSAO, no SSR, no depth pre-pass (now off) | 6.63 ±0.13 | 6.53 ±0.27 | 0 k / 0 k | 0 / 0 |  |
| render scale 0.58 (1705 pixels wide) | 4.45 ±0.22 | 5.15 ±0.27 | 2 k / -8 k | 5 / 14 |  |
| while a reflection probe is being redrawn | 1.52 ±0.30 | -2.08 ±0.61 | 0 k / 0 k | 0 / 0 |  |
| speed cut turned round: after dark coarser plants a quarter nearer (now on) | 1.03 ±0.13 | 0.96 ±0.27 | 0 k / 0 k | 0 / 0 | measured, same picture |
| speed cut turned round: after dark no SSAO, on dry streets no depth pre-pass (now on) | 0.73 ±0.13 | 0.63 ±0.27 | 0 k / 0 k | 0 / 0 | measured, same picture |

No effect: speed cut turned round: SSR on wet streets only (now on).

Graphics memory of the parts in MB, counted from their meshes and textures: city 317 (308 only there), facade parts 10 (6 only there), street parts 22 (21 only there), plants 226 (222 only there), cast 123 (123 only there), parked 64 (7 only there), traffic 59 (2 only there), ocean 56 (56 only there), porsche 76 (76 only there).

Textures 1294, buffers 343; of these 750 belong to no part (screen buffers, shadows, probes, sky, sea, spare). The driver holds 1080 more (heap room, upscaler, staging). Largest: city: road_nra.res 2048 x 2048, 48, city: road_ah.res 2048 x 2048, 48, cast: Texture2DArray 1024 x 1536, 43, shared: lines.png 1024 x 1024, 43, cast: Texture2DArray 93 x 1235, 38, ocean: ImageTexture 4750 x 3800, 34, city: Texture2DArray 1024 x 1024, 27, city: Texture2DArray 1024 x 1024, 27, city: t_signs.res 4096 x 5632, 22, cast: Texture2DArray 512 x 768, 22, street_parts: signs.res 4096 x 4096, 16, city: pave_nra.res 1024 x 1024, 13.

## ocean-night
km 0.69, Ocean Drive, x 3125.9 z -422.6, 21:00, clear, sun -45.3 degrees. Car over the drawn road: 0.01 m. Loaded: cloud_shade:1.0, enclosed:0.0, ev:3.37, lamps_lit:20, lamps_with_shadow:3, parked:74, people:192, probes:7, sky_klux:0.01, sun_klux:0.0, sun_or_moon:true, tiles:91, traffic:70.

**Everything on: GPU 36.52 ms, frame 38.35 ms (26.1 fps), CPU 4.24 ms.** Drift over the spot 1.88 ms. Seen 1.44 M triangles in 1099 draw calls, shadows 603 k in 278. Video memory 2783 MB.

| switch | GPU ms saved | frame ms saved | triangles seen / shadow | draw calls seen / shadow | |
|---|---|---|---|---|---|
| the governor's last rung (everything given but render size) | 6.50 ±1.88 | 6.66 ±1.86 | -3 k / 275 k | -16 / 121 |  |
| render scale 0.58 (1705 pixels wide) | 5.48 ±1.88 | 5.43 ±1.86 | 0 k / 0 k | 0 / 0 |  |
| speed cut turned round: no SSAO, no SSR, no depth pre-pass (now off) | 4.10 ±1.88 | 4.16 ±1.86 | 0 k / 0 k | 0 / 0 | measured, same picture |
| while a reflection probe is being redrawn | 0.36 ±0.18 | -3.25 ±0.28 | 0 k / 0 k | 0 / 0 |  |
| speed cut turned round: after dark coarser plants a quarter nearer (now on) | -0.36 ±1.88 | -0.26 ±1.86 | -72 k / 0 k | -33 / 0 | acts, time below the noise |

No effect: speed cut turned round: SSR on wet streets only (now on), speed cut turned round: after dark no SSAO, on dry streets no depth pre-pass (now on).

Graphics memory of the parts in MB, counted from their meshes and textures: city 317 (308 only there), facade parts 10 (6 only there), street parts 22 (21 only there), plants 226 (222 only there), cast 122 (122 only there), parked 62 (7 only there), traffic 63 (7 only there), ocean 56 (56 only there), porsche 76 (76 only there).

Textures 1306, buffers 346; of these 762 belong to no part (screen buffers, shadows, probes, sky, sea, spare). The driver holds 1131 more (heap room, upscaler, staging). Largest: city: road_nra.res 2048 x 2048, 48, city: road_ah.res 2048 x 2048, 48, cast: Texture2DArray 1024 x 1536, 43, shared: lines.png 1024 x 1024, 43, cast: Texture2DArray 93 x 1235, 38, ocean: ImageTexture 4750 x 3800, 34, city: Texture2DArray 1024 x 1024, 27, city: Texture2DArray 1024 x 1024, 27, city: t_signs.res 4096 x 5632, 22, cast: Texture2DArray 512 x 768, 22, street_parts: signs.res 4096 x 4096, 16, city: pave_ah.res 1024 x 1024, 13.

## ocean-rain
km 0.69, Ocean Drive, x 3125.9 z -422.6, 19:30, rain, sun -25.5 degrees. Car over the drawn road: 0.01 m. Loaded: cloud_shade:0.0, enclosed:0.0, ev:3.95, lamps_lit:21, lamps_with_shadow:3, parked:70, people:102, probes:7, sky_klux:0.02, sun_klux:0.0, sun_or_moon:false, tiles:91, traffic:78.

**Everything on: GPU 38.52 ms, frame 42.44 ms (23.6 fps), CPU 5.16 ms.** Drift over the spot 2.34 ms. Seen 1.48 M triangles in 1104 draw calls, shadows 612 k in 260. Video memory 2783 MB.

| switch | GPU ms saved | frame ms saved | triangles seen / shadow | draw calls seen / shadow | |
|---|---|---|---|---|---|
| the governor's last rung (everything given but render size) | 7.39 ±2.34 | 7.45 ±2.59 | 40 k / 270 k | 8 / 107 |  |
| speed cut turned round: no SSAO, no SSR, no depth pre-pass (now off) | 6.72 ±2.34 | 6.79 ±2.59 | 0 k / 0 k | 0 / 0 |  |
| render scale 0.58 (1705 pixels wide) | 5.60 ±2.34 | 5.54 ±2.59 | 43 k / -12 k | 16 / -13 |  |
| speed cut turned round: after dark coarser plants a quarter nearer (now on) | -0.11 ±2.34 | -0.15 ±2.59 | -30 k / -12 k | -31 / -13 | acts, time below the noise |
| while a reflection probe is being redrawn | -1.69 ±0.43 | -5.83 ±0.45 | 0 k / 0 k | 0 / 0 | measured, same picture |

No effect: speed cut turned round: SSR on wet streets only (now on), speed cut turned round: after dark no SSAO, on dry streets no depth pre-pass (now on).

Graphics memory of the parts in MB, counted from their meshes and textures: city 317 (308 only there), facade parts 10 (6 only there), street parts 22 (21 only there), plants 226 (222 only there), cast 123 (123 only there), parked 60 (5 only there), traffic 62 (7 only there), ocean 56 (56 only there), porsche 76 (76 only there).

Textures 1329, buffers 347; of these 788 belong to no part (screen buffers, shadows, probes, sky, sea, spare). The driver holds 1106 more (heap room, upscaler, staging). Largest: city: road_ah.res 2048 x 2048, 48, city: road_nra.res 2048 x 2048, 48, cast: Texture2DArray 1024 x 1536, 43, shared: lines.png 1024 x 1024, 43, cast: Texture2DArray 93 x 1235, 38, ocean: ImageTexture 4750 x 3800, 34, city: Texture2DArray 1024 x 1024, 27, city: Texture2DArray 1024 x 1024, 27, city: t_signs.res 4096 x 5632, 22, cast: Texture2DArray 512 x 768, 22, street_parts: signs.res 4096 x 4096, 16, city: pave_ah.res 1024 x 1024, 13.

## brickell
km 11.61, Brickell Avenue, x -2943.0 z 1307.2, 10:00, clear, sun 30.7 degrees. Car over the drawn road: -0.04 m. Loaded: cloud_shade:1.0, enclosed:0.0, ev:12.92, lamps_lit:0, lamps_with_shadow:0, parked:88, people:89, probes:7, sky_klux:9.97, sun_klux:71.4, sun_or_moon:true, tiles:96, traffic:51.

**Everything on: GPU 37.01 ms, frame 39.94 ms (25.0 fps), CPU 2.49 ms.** Drift over the spot 3.52 ms. Seen 1.75 M triangles in 761 draw calls, shadows 812 k in 309. Video memory 3039 MB.

| switch | GPU ms saved | frame ms saved | triangles seen / shadow | draw calls seen / shadow | |
|---|---|---|---|---|---|
| the governor's last rung (everything given but render size) | 8.72 ±3.52 | 9.18 ±3.74 | 124 k / 315 k | -23 / 132 |  |
| speed cut turned round: no SSAO, no SSR, no depth pre-pass (now off) | 7.89 ±3.52 | 8.08 ±3.74 | 0 k / 0 k | 0 / 0 |  |
| render scale 0.58 (1705 pixels wide) | 5.14 ±3.52 | 5.69 ±3.74 | 0 k / 0 k | -42 / 0 |  |
| while a reflection probe is being redrawn | 0.75 ±0.30 | -4.96 ±0.43 | 0 k / 0 k | 0 / 0 |  |

No effect: speed cut turned round: SSR on wet streets only (now on), speed cut turned round: after dark no SSAO, on dry streets no depth pre-pass (now on), speed cut turned round: after dark coarser plants a quarter nearer (now on).

Graphics memory of the parts in MB, counted from their meshes and textures: city 385 (372 only there), facade parts 3 (0 only there), street parts 23 (21 only there), plants 231 (223 only there), cast 122 (122 only there), parked 62 (0 only there), traffic 68 (6 only there), ocean 56 (56 only there), porsche 76 (76 only there).

Textures 1390, buffers 369; of these 807 belong to no part (screen buffers, shadows, probes, sky, sea, spare). The driver holds 1280 more (heap room, upscaler, staging). Largest: city: road_ah.res 2048 x 2048, 48, city: road_nra.res 2048 x 2048, 48, cast: Texture2DArray 1024 x 1536, 43, shared: lines.png 1024 x 1024, 43, city: murals_a.res 4128 x 10724, 42, cast: Texture2DArray 93 x 1235, 38, ocean: ImageTexture 4750 x 3800, 34, city: Texture2DArray 1024 x 1024, 27, city: Texture2DArray 1024 x 1024, 27, city: t_signs.res 4096 x 5632, 22, cast: Texture2DArray 512 x 768, 22, street_parts: signs.res 4096 x 4096, 16.
