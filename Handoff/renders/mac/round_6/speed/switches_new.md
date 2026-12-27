# Frame profile

Apple M5 (Apple9), 16384 MB, macOS 27.2.1, Godot 4.8-stable (official), metal. Preset balanced, picture 2940 x 1912, render scale 0.67, upscaler 4. World miami, seed 992. 158.9 s, complete.

Started without --gpu-profile: only the beginning and the end of the picture are timed. This is the figure that counts. Speed cuts that were on: no_dof, light_finish, plain_glow, no_contact, dry_ssr, fewer_lamps, far_plain, once, one_split, slow_clouds, thin_sun, dark_plain, dark_leaves.

GPU ms: the main picture (median). Frame ms: from picture to picture, so it also holds what is computed outside the main picture (sky, sea, mirror, probes). Saved = neighbouring baselines minus the variant; negative = costs more. ± = noise. Triangles and draw calls: what the switch removes per frame, seen by the camera / in the shadow passes. The engine keeps a lamp's shadow picture until something in its reach moves; the walkers count as moving also while they stand still here, so hiding them can save all lamp shadows at once.

## ocean-day
km 0.69, Ocean Drive, x 3125.9 z -422.7, 10:00, clear, sun 30.7 degrees. Car over the drawn road: 0.01 m. Loaded: cloud_shade:1.0, enclosed:0.0, ev:13.41, lamps_lit:1, lamps_with_shadow:0, parked:71, people:213, probes:7, sky_klux:9.98, sun_klux:71.7, sun_or_moon:true, tiles:91, traffic:78.

**Everything on: GPU 35.51 ms, frame 38.26 ms (26.1 fps), CPU 5.12 ms.** Drift over the spot -2.20 ms. Seen 1.49 M triangles in 1070 draw calls, shadows 710 k in 483. Video memory 2718 MB.

| switch | GPU ms saved | frame ms saved | triangles seen / shadow | draw calls seen / shadow | |
|---|---|---|---|---|---|
| the governor's last rung (everything given but render size) | 8.07 ±1.67 | 8.96 ±1.61 | 4 k / 194 k | 12 / 210 |  |
| speed cut turned round: no SSAO, no SSR, no depth pre-pass (now off) | 7.92 ±3.93 | 8.00 ±4.29 | 0 k / 0 k | 0 / 0 |  |
| render scale 0.58 (1705 pixels wide) | 5.22 ±1.67 | 6.18 ±1.61 | 2 k / -8 k | 5 / 14 |  |
| speed cut turned round: sun map in 16 bits (now on) | 2.86 ±1.67 | 3.28 ±1.61 | 0 k / 0 k | 0 / 0 | measured, same picture |
| reflection probes hidden | 2.68 ±4.45 | 2.83 ±5.05 | 0 k / 0 k | 0 / 0 | acts, time below the noise |
| speed cut turned round: a sun without size (hard shadows) (now off) | 1.08 ±3.93 | 1.41 ±4.29 | 0 k / 0 k | 0 / 0 | acts, time below the noise |
| sun shadow distance halved | 1.21 ±4.45 | -2.04 ±5.05 | 0 k / 49 k | 0 / 83 | acts, time below the noise |
| speed cut turned round: anisotropic filter 2x, not 4x (now off) | -0.60 ±3.93 | -0.55 ±4.29 | 0 k / 0 k | 0 / 0 | acts, time below the noise |
| speed cut turned round: no contact shadows (SSCS) (now on) | -1.28 ±4.45 | -1.08 ±5.05 | 0 k / 0 k | 0 / 0 | acts, time below the noise |
| speed cut turned round: one sun map a pixel, not two (now on) | -1.61 ±3.93 | -2.09 ±4.29 | 0 k / -294 k | 0 / -130 | acts, time below the noise |

Not present: sea mirror off (night).

No effect: SSR off, SSAO off, clouds off (maps, shade, sky), speed cut turned round: SSR on wet streets only (now on), speed cut turned round: cloud maps over 144 frames (now on), speed cut turned round: sky reflection 128, not 256 (now off), speed cut turned round: after dark no SSAO, on dry streets no depth pre-pass (now on), speed cut turned round: after dark coarser plants a quarter nearer (now on).

Graphics memory of the parts in MB, counted from their meshes and textures: city 317 (308 only there), facade parts 10 (6 only there), street parts 22 (21 only there), plants 226 (222 only there), cast 123 (123 only there), parked 64 (7 only there), traffic 59 (2 only there), ocean 56 (56 only there), porsche 76 (76 only there).

Textures 1294, buffers 343; of these 750 belong to no part (screen buffers, shadows, probes, sky, sea, spare). The driver holds 1080 more (heap room, upscaler, staging). Largest: city: road_nra.res 2048 x 2048, 48, city: road_ah.res 2048 x 2048, 48, cast: Texture2DArray 1024 x 1536, 43, shared: lines.png 1024 x 1024, 43, cast: Texture2DArray 93 x 1235, 38, ocean: ImageTexture 4750 x 3800, 34, city: Texture2DArray 1024 x 1024, 27, city: Texture2DArray 1024 x 1024, 27, city: t_signs.res 4096 x 5632, 22, cast: Texture2DArray 512 x 768, 22, street_parts: signs.res 4096 x 4096, 16, city: pave_nra.res 1024 x 1024, 13.

## ocean-night
km 0.69, Ocean Drive, x 3125.9 z -422.6, 21:00, clear, sun -45.3 degrees. Car over the drawn road: 0.01 m. Loaded: cloud_shade:1.0, enclosed:0.0, ev:3.37, lamps_lit:20, lamps_with_shadow:3, parked:74, people:192, probes:7, sky_klux:0.01, sun_klux:0.0, sun_or_moon:true, tiles:91, traffic:70.

**Everything on: GPU 38.48 ms, frame 40.53 ms (24.7 fps), CPU 4.67 ms.** Drift over the spot 1.78 ms. Seen 1.44 M triangles in 1099 draw calls, shadows 603 k in 278. Video memory 2783 MB.

| switch | GPU ms saved | frame ms saved | triangles seen / shadow | draw calls seen / shadow | |
|---|---|---|---|---|---|
| the governor's last rung (everything given but render size) | 8.45 ±1.43 | 8.70 ±0.99 | -3 k / 275 k | -14 / 121 |  |
| render scale 0.58 (1705 pixels wide) | 7.11 ±1.43 | 7.05 ±0.99 | 0 k / 0 k | 0 / 0 |  |
| speed cut turned round: sky reflection 128, not 256 (now off) | 3.82 ±1.43 | 4.17 ±0.99 | 0 k / 0 k | 0 / 0 | measured, same picture |
| reflection probes hidden | 1.75 ±0.58 | 1.65 ±0.75 | 0 k / 0 k | 0 / 0 |  |
| SSR off | 1.64 ±0.58 | 1.44 ±0.75 | 0 k / 0 k | 0 / 0 | measured, same picture |
| speed cut turned round: anisotropic filter 2x, not 4x (now off) | 0.29 ±3.79 | -0.27 ±3.92 | 0 k / 0 k | 0 / 0 | acts, time below the noise |
| clouds off (maps, shade, sky) | -0.15 ±0.58 | -3.01 ±0.75 | 0 k / 0 k | 0 / 0 | measured, same picture |
| speed cut turned round: no contact shadows (SSCS) (now on) | -3.15 ±0.58 | -3.47 ±0.75 | 0 k / 0 k | 0 / 0 | measured, same picture |
| speed cut turned round: after dark coarser plants a quarter nearer (now on) | -5.17 ±1.43 | -5.18 ±0.99 | -73 k / 0 k | -33 / 0 |  |
| sea mirror off (night) | -6.83 ±1.11 | -7.65 ±1.20 | 0 k / 0 k | 0 / 0 | measured, same picture |

Not present: SSAO off, sun shadow distance halved.

No effect: speed cut turned round: SSR on wet streets only (now on), speed cut turned round: one sun map a pixel, not two (now on), speed cut turned round: a sun without size (hard shadows) (now off), speed cut turned round: no SSAO, no SSR, no depth pre-pass (now off), speed cut turned round: cloud maps over 144 frames (now on), speed cut turned round: sun map in 16 bits (now on), speed cut turned round: after dark no SSAO, on dry streets no depth pre-pass (now on).

Graphics memory of the parts in MB, counted from their meshes and textures: city 317 (308 only there), facade parts 10 (6 only there), street parts 22 (21 only there), plants 226 (222 only there), cast 122 (122 only there), parked 62 (7 only there), traffic 63 (7 only there), ocean 56 (56 only there), porsche 76 (76 only there).

Textures 1307, buffers 346; of these 763 belong to no part (screen buffers, shadows, probes, sky, sea, spare). The driver holds 1130 more (heap room, upscaler, staging). Largest: city: road_nra.res 2048 x 2048, 48, city: road_ah.res 2048 x 2048, 48, cast: Texture2DArray 1024 x 1536, 43, shared: lines.png 1024 x 1024, 43, cast: Texture2DArray 93 x 1235, 38, ocean: ImageTexture 4750 x 3800, 34, city: Texture2DArray 1024 x 1024, 27, city: Texture2DArray 1024 x 1024, 27, city: t_signs.res 4096 x 5632, 22, cast: Texture2DArray 512 x 768, 22, street_parts: signs.res 4096 x 4096, 16, city: pave_ah.res 1024 x 1024, 13.

## ocean-rain
km 0.69, Ocean Drive, x 3125.9 z -422.6, 19:30, rain, sun -25.5 degrees. Car over the drawn road: 0.01 m. Loaded: cloud_shade:0.0, enclosed:0.0, ev:3.95, lamps_lit:21, lamps_with_shadow:3, parked:70, people:102, probes:7, sky_klux:0.02, sun_klux:0.0, sun_or_moon:false, tiles:91, traffic:78.

**Everything on: GPU 42.70 ms, frame 47.04 ms (21.3 fps), CPU 5.95 ms.** Drift over the spot 3.26 ms. Seen 1.48 M triangles in 1104 draw calls, shadows 612 k in 260. Video memory 2783 MB.

| switch | GPU ms saved | frame ms saved | triangles seen / shadow | draw calls seen / shadow | |
|---|---|---|---|---|---|
| the governor's last rung (everything given but render size) | 8.04 ±0.88 | 8.33 ±0.79 | 41 k / 270 k | 7 / 107 |  |
| render scale 0.58 (1705 pixels wide) | 7.67 ±0.88 | 7.78 ±0.79 | 43 k / -12 k | 16 / -13 |  |
| speed cut turned round: no SSAO, no SSR, no depth pre-pass (now off) | 6.18 ±0.12 | 6.27 ±0.19 | 0 k / 0 k | 0 / 0 |  |
| SSR off | 3.52 ±2.41 | 3.64 ±2.52 | 0 k / 0 k | 0 / 0 |  |
| reflection probes hidden | 1.80 ±2.41 | 1.84 ±2.52 | 0 k / 0 k | 0 / 0 | acts, time below the noise |
| speed cut turned round: sky reflection 128, not 256 (now off) | 1.36 ±0.88 | 1.60 ±0.79 | 0 k / 0 k | 0 / 0 | measured, same picture |
| speed cut turned round: sun map in 16 bits (now on) | 0.48 ±0.15 | 0.35 ±0.19 | 0 k / 0 k | 0 / 0 | measured, same picture |
| speed cut turned round: anisotropic filter 2x, not 4x (now off) | -0.26 ±0.14 | -0.29 ±0.19 | 0 k / 0 k | 0 / 0 |  |
| clouds off (maps, shade, sky) | -0.42 ±2.41 | -0.67 ±2.52 | 0 k / 0 k | 0 / 0 | acts, time below the noise |
| speed cut turned round: after dark coarser plants a quarter nearer (now on) | -1.65 ±0.88 | -1.73 ±0.79 | -30 k / -12 k | -17 / -13 |  |

Not present: SSAO off, sun shadow distance halved.

No effect: sea mirror off (night), speed cut turned round: no contact shadows (SSCS) (now on), speed cut turned round: SSR on wet streets only (now on), speed cut turned round: one sun map a pixel, not two (now on), speed cut turned round: a sun without size (hard shadows) (now off), speed cut turned round: cloud maps over 144 frames (now on), speed cut turned round: after dark no SSAO, on dry streets no depth pre-pass (now on).

Graphics memory of the parts in MB, counted from their meshes and textures: city 317 (308 only there), facade parts 10 (6 only there), street parts 22 (21 only there), plants 226 (222 only there), cast 123 (123 only there), parked 60 (5 only there), traffic 62 (7 only there), ocean 56 (56 only there), porsche 76 (76 only there).

Textures 1330, buffers 347; of these 788 belong to no part (screen buffers, shadows, probes, sky, sea, spare). The driver holds 1106 more (heap room, upscaler, staging). Largest: city: road_ah.res 2048 x 2048, 48, city: road_nra.res 2048 x 2048, 48, cast: Texture2DArray 1024 x 1536, 43, shared: lines.png 1024 x 1024, 43, cast: Texture2DArray 93 x 1235, 38, ocean: ImageTexture 4750 x 3800, 34, city: Texture2DArray 1024 x 1024, 27, city: Texture2DArray 1024 x 1024, 27, city: t_signs.res 4096 x 5632, 22, cast: Texture2DArray 512 x 768, 22, street_parts: signs.res 4096 x 4096, 16, city: pave_ah.res 1024 x 1024, 13.

## brickell
km 11.61, Brickell Avenue, x -2943.0 z 1307.2, 10:00, clear, sun 30.7 degrees. Car over the drawn road: -0.04 m. Loaded: cloud_shade:1.0, enclosed:0.0, ev:12.45, lamps_lit:0, lamps_with_shadow:0, parked:88, people:89, probes:7, sky_klux:9.97, sun_klux:71.4, sun_or_moon:true, tiles:96, traffic:51.

**Everything on: GPU 36.70 ms, frame 39.67 ms (25.2 fps), CPU 2.48 ms.** Drift over the spot -0.59 ms. Seen 1.75 M triangles in 758 draw calls, shadows 807 k in 305. Video memory 3039 MB.

| switch | GPU ms saved | frame ms saved | triangles seen / shadow | draw calls seen / shadow | |
|---|---|---|---|---|---|
| the governor's last rung (everything given but render size) | 7.53 ±0.49 | 8.45 ±0.38 | 124 k / 311 k | -26 / 128 |  |
| speed cut turned round: no SSAO, no SSR, no depth pre-pass (now off) | 7.91 ±2.11 | 8.16 ±1.79 | 0 k / 0 k | 0 / 0 | measured, same picture |
| speed cut turned round: a sun without size (hard shadows) (now off) | 3.38 ±2.11 | 3.61 ±1.79 | 0 k / 0 k | 0 / 0 |  |
| render scale 0.58 (1705 pixels wide) | 2.42 ±0.49 | 3.17 ±0.38 | 0 k / -4 k | -45 / -4 |  |
| SSAO off | 1.50 ±1.04 | 1.68 ±0.83 | 0 k / 0 k | 0 / 0 | measured, same picture |
| reflection probes hidden | 1.68 ±1.04 | 1.68 ±0.83 | 0 k / 0 k | 0 / 0 |  |
| speed cut turned round: after dark no SSAO, on dry streets no depth pre-pass (now on) | 1.03 ±0.49 | 1.30 ±0.38 | 0 k / 0 k | 0 / 0 | measured, same picture |
| speed cut turned round: sky reflection 128, not 256 (now off) | 0.78 ±0.49 | 0.83 ±0.38 | 0 k / 0 k | 0 / 0 | measured, same picture |
| sun shadow distance halved | -0.03 ±1.04 | -5.85 ±0.83 | 0 k / 35 k | 0 / 32 |  |
| speed cut turned round: sun map in 16 bits (now on) | -1.75 ±0.49 | -1.60 ±0.38 | 0 k / 0 k | 0 / 0 | measured, same picture |
| speed cut turned round: one sun map a pixel, not two (now on) | -2.57 ±2.11 | -2.56 ±1.79 | 0 k / -199 k | 0 / -79 |  |
| speed cut turned round: no contact shadows (SSCS) (now on) | -4.37 ±1.04 | -4.36 ±0.83 | 0 k / 0 k | 0 / 0 |  |

Not present: sea mirror off (night).

No effect: SSR off, clouds off (maps, shade, sky), speed cut turned round: SSR on wet streets only (now on), speed cut turned round: cloud maps over 144 frames (now on), speed cut turned round: anisotropic filter 2x, not 4x (now off), speed cut turned round: after dark coarser plants a quarter nearer (now on).

Graphics memory of the parts in MB, counted from their meshes and textures: city 385 (372 only there), facade parts 3 (0 only there), street parts 23 (21 only there), plants 231 (223 only there), cast 122 (122 only there), parked 62 (0 only there), traffic 68 (6 only there), ocean 56 (56 only there), porsche 76 (76 only there).

Textures 1390, buffers 369; of these 808 belong to no part (screen buffers, shadows, probes, sky, sea, spare). The driver holds 1279 more (heap room, upscaler, staging). Largest: city: road_ah.res 2048 x 2048, 48, city: road_nra.res 2048 x 2048, 48, cast: Texture2DArray 1024 x 1536, 43, shared: lines.png 1024 x 1024, 43, city: murals_a.res 4128 x 10724, 42, cast: Texture2DArray 93 x 1235, 38, ocean: ImageTexture 4750 x 3800, 34, city: Texture2DArray 1024 x 1024, 27, city: Texture2DArray 1024 x 1024, 27, city: t_signs.res 4096 x 5632, 22, cast: Texture2DArray 512 x 768, 22, street_parts: signs.res 4096 x 4096, 16.
