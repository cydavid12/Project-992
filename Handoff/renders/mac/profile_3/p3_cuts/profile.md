# Frame profile

Apple M5 (Apple9), 16384 MB, macOS 27.2.1, Godot 4.8-stable (official), metal. Preset balanced, picture 2940 x 1912, render scale 0.67, upscaler 4. World miami, seed 992. 89.5 s, complete.

Started without --gpu-profile: only the beginning and the end of the picture are timed. This is the figure that counts. Speed cuts that were on: no_dof, light_finish, plain_glow, no_contact, fewer_lamps, far_plain, once.

GPU ms: the main picture (median). Frame ms: from picture to picture, so it also holds what is computed outside the main picture (sky, sea, mirror, probes). Saved = neighbouring baselines minus the variant; negative = costs more. ± = noise. Triangles and draw calls: what the switch removes per frame, seen by the camera / in the shadow passes. The engine keeps a lamp's shadow picture until something in its reach moves; the walkers count as moving also while they stand still here, so hiding them can save all lamp shadows at once.

## ocean-day
km 0.69, Ocean Drive, x 3125.9 z -422.7, 10:00, clear, sun 30.7 degrees. Car over the drawn road: 0.01 m. Loaded: cloud_shade:1.0, enclosed:0.0, ev:13.59, lamps_lit:1, lamps_with_shadow:0, parked:18, people:211, probes:7, sky_klux:5.71, sun_klux:85.5, sun_or_moon:true, tiles:76, traffic:63.

**Everything on: GPU 29.60 ms, frame 32.17 ms (31.1 fps), CPU 4.18 ms.** Drift over the spot 1.13 ms. Seen 1.91 M triangles in 1214 draw calls, shadows 1.10 M in 658. Video memory 2231 MB.

| switch | GPU ms saved | frame ms saved | triangles seen / shadow | draw calls seen / shadow | |
|---|---|---|---|---|---|
| plants hidden | 6.75 ±0.84 | 6.73 ±0.82 | 532 k / 331 k | 190 / 145 |  |
| speed cut turned round: SSR on wet streets only (now off) | 1.47 ±0.84 | 1.46 ±0.82 | 0 k / 0 k | 0 / 0 |  |
| speed cut turned round: coarser plants a quarter nearer (now off) | 1.07 ±0.29 | 0.98 ±0.40 | 107 k / -1 k | 16 / 6 |  |
| far skyline hidden | 0.05 ±0.29 | 0.01 ±0.40 | -28 k / -1 k | -5 / 6 | acts, time below the noise |
| speed cut turned round: no contact shadows (SSCS) (now on) | -1.72 ±0.84 | -1.74 ±0.82 | 0 k / 0 k | 0 / 0 |  |
| speed cut turned round: no depth of field (now on) | -3.31 ±0.84 | -3.25 ±0.82 | 0 k / 0 k | 0 / 0 |  |
| all speed cuts that are on: undone | -8.52 ±0.29 | -8.52 ±0.40 | -55 k / -1 k | -8 / 6 |  |

Not present: render scale 0.67.

No effect: speed cut turned round: vignette and grain without reading the screen (day) (now on), speed cut turned round: glare enlarged simply (now on), speed cut turned round: 20 real lamps, not 28 (now on), speed cut turned round: plain shaders beyond 25 m (now on), speed cut turned round: nothing read whose share is 0 (now on).

Graphics memory of the parts in MB, counted from their meshes and textures: city 286 (282 only there), facade parts 8 (5 only there), street parts 19 (18 only there), plants 147 (147 only there), cast 27 (27 only there), parked 17 (2 only there), traffic 27 (12 only there), ocean 91 (91 only there), porsche 73 (73 only there).

## ocean-night
km 0.69, Ocean Drive, x 3125.9 z -422.6, 21:00, clear, sun -45.3 degrees. Car over the drawn road: 0.01 m. Loaded: cloud_shade:1.0, enclosed:0.0, ev:3.37, lamps_lit:24, lamps_with_shadow:3, parked:19, people:191, probes:7, sky_klux:0.01, sun_klux:0.0, sun_or_moon:true, tiles:76, traffic:53.

**Everything on: GPU 37.49 ms, frame 41.33 ms (24.2 fps), CPU 4.89 ms.** Drift over the spot 1.70 ms. Seen 1.94 M triangles in 1267 draw calls, shadows 0 k in 0. Video memory 2359 MB.

| switch | GPU ms saved | frame ms saved | triangles seen / shadow | draw calls seen / shadow | |
|---|---|---|---|---|---|
| plants hidden | 7.79 ±1.03 | 8.40 ±1.11 | 571 k / 0 k | 192 / 0 |  |
| speed cut turned round: coarser plants a quarter nearer (now off) | 1.14 ±0.67 | 1.18 ±0.69 | 143 k / 0 k | 14 / 0 |  |
| far skyline hidden | 0.07 ±0.67 | -0.05 ±0.69 | 8 k / 0 k | -7 / 0 | acts, time below the noise |
| speed cut turned round: no depth of field (now on) | -4.18 ±1.03 | -4.09 ±1.11 | 0 k / 0 k | 0 / 0 |  |
| all speed cuts that are on: undone | -6.17 ±0.67 | -6.37 ±0.69 | -19 k / 0 k | -10 / 0 |  |

Not present: render scale 0.67.

No effect: speed cut turned round: vignette and grain without reading the screen (day) (now on), speed cut turned round: glare enlarged simply (now on), speed cut turned round: no contact shadows (SSCS) (now on), speed cut turned round: SSR on wet streets only (now off), speed cut turned round: 20 real lamps, not 28 (now on), speed cut turned round: plain shaders beyond 25 m (now on), speed cut turned round: nothing read whose share is 0 (now on).

Graphics memory of the parts in MB, counted from their meshes and textures: city 286 (282 only there), facade parts 8 (5 only there), street parts 19 (18 only there), plants 147 (147 only there), cast 26 (26 only there), parked 17 (2 only there), traffic 26 (10 only there), ocean 92 (92 only there), porsche 73 (73 only there).

## brickell
km 11.61, Brickell Avenue, x -2939.9 z 1308.3, 10:00, clear, sun 30.7 degrees. Car over the drawn road: 0.04 m. Loaded: cloud_shade:1.0, enclosed:0.0, ev:13.59, lamps_lit:0, lamps_with_shadow:0, parked:1, people:118, probes:7, sky_klux:5.71, sun_klux:85.5, sun_or_moon:true, tiles:82, traffic:63.

**Everything on: GPU 41.49 ms, frame 43.98 ms (22.7 fps), CPU 6.76 ms.** Drift over the spot 0.07 ms. Seen 2.42 M triangles in 785 draw calls, shadows 1.79 M in 483. Video memory 2519 MB.

| switch | GPU ms saved | frame ms saved | triangles seen / shadow | draw calls seen / shadow | |
|---|---|---|---|---|---|
| plants hidden | 12.48 ±0.18 | 12.56 ±0.22 | 1.11 M / 342 k | 318 / 153 |  |
| speed cut turned round: SSR on wet streets only (now off) | 2.60 ±0.18 | 2.70 ±0.22 | 0 k / 0 k | 0 / 0 |  |
| speed cut turned round: coarser plants a quarter nearer (now off) | 1.55 ±0.21 | 1.69 ±0.55 | 204 k / -1 k | 27 / 0 |  |
| far skyline hidden | 0.48 ±0.21 | 0.63 ±0.55 | -23 k / -1 k | 11 / 0 |  |
| speed cut turned round: plain shaders beyond 25 m (now on) | -0.61 ±0.21 | -0.34 ±0.55 | 0 k / 0 k | 0 / 0 | measured, same picture |
| speed cut turned round: vignette and grain without reading the screen (day) (now on) | -0.65 ±0.18 | -0.57 ±0.22 | 0 k / 0 k | 0 / 0 | measured, same picture |
| speed cut turned round: glare enlarged simply (now on) | -1.82 ±0.18 | -1.78 ±0.22 | 0 k / 0 k | 0 / 0 | measured, same picture |
| speed cut turned round: no contact shadows (SSCS) (now on) | -2.39 ±0.18 | -2.46 ±0.22 | 0 k / 0 k | 0 / 0 |  |
| speed cut turned round: no depth of field (now on) | -4.06 ±0.18 | -3.95 ±0.22 | 0 k / 0 k | 0 / 0 |  |
| all speed cuts that are on: undone | -9.92 ±0.21 | -9.72 ±0.55 | -53 k / -1 k | 9 / 0 |  |

Not present: render scale 0.67.

No effect: speed cut turned round: 20 real lamps, not 28 (now on), speed cut turned round: nothing read whose share is 0 (now on).

Graphics memory of the parts in MB, counted from their meshes and textures: city 328 (326 only there), facade parts 0 (0 only there), street parts 19 (18 only there), plants 187 (187 only there), cast 26 (26 only there), parked 5 (0 only there), traffic 25 (20 only there), ocean 92 (92 only there), porsche 73 (73 only there).
