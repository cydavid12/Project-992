# Frame profile

Apple M5 (Apple9), 16384 MB, macOS 27.2.1, Godot 4.8-stable (official), metal. Preset balanced, picture 2940 x 1912, render scale 0.67, upscaler 4. World miami, seed 992. 110.1 s, not complete.

Started without --gpu-profile: only the beginning and the end of the picture are timed. This is the figure that counts. Speed cuts that were on: no_dof, light_finish, plain_glow, no_contact, fewer_lamps, far_plain, once.

GPU ms: the main picture (median). Frame ms: from picture to picture, so it also holds what is computed outside the main picture (sky, sea, mirror, probes). Saved = neighbouring baselines minus the variant; negative = costs more. ± = noise. Triangles and draw calls: what the switch removes per frame, seen by the camera / in the shadow passes. The engine keeps a lamp's shadow picture until something in its reach moves; the walkers count as moving also while they stand still here, so hiding them can save all lamp shadows at once.

## ocean-day
km 0.69, Ocean Drive, x 3125.9 z -422.7, 10:00, clear, sun 30.7 degrees. Car over the drawn road: 0.01 m. Loaded: cloud_shade:1.0, enclosed:0.0, ev:13.59, lamps_lit:1, lamps_with_shadow:0, parked:18, people:211, probes:7, sky_klux:5.71, sun_klux:85.5, sun_or_moon:true, tiles:76, traffic:63.

**Everything on: GPU 33.26 ms, frame 35.83 ms (27.9 fps), CPU 3.94 ms.** Drift over the spot 0.00 ms. Seen 1.91 M triangles in 1214 draw calls, shadows 1.10 M in 658. Video memory 2192 MB.


Graphics memory of the parts in MB, counted from their meshes and textures: city 286 (282 only there), facade parts 8 (5 only there), street parts 19 (18 only there), plants 145 (145 only there), cast 27 (27 only there), parked 17 (2 only there), traffic 27 (12 only there), ocean 91 (91 only there), porsche 73 (73 only there).

## ocean-dusk
km 0.69, Ocean Drive, x 3125.9 z -422.6, 17:50, clear, sun -4.2 degrees. Car over the drawn road: 0.01 m. Loaded: cloud_shade:1.0, enclosed:0.0, ev:4.89, lamps_lit:24, lamps_with_shadow:3, parked:20, people:245, probes:7, sky_klux:0.03, sun_klux:0.0, sun_or_moon:false, tiles:76, traffic:76.

**Everything on: GPU 40.91 ms, frame 45.04 ms (22.2 fps), CPU 4.29 ms.** Drift over the spot 0.00 ms. Seen 1.99 M triangles in 1281 draw calls, shadows 0 k in 0. Video memory 2320 MB.


Graphics memory of the parts in MB, counted from their meshes and textures: city 286 (282 only there), facade parts 8 (5 only there), street parts 19 (18 only there), plants 146 (146 only there), cast 27 (27 only there), parked 17 (6 only there), traffic 20 (10 only there), ocean 92 (92 only there), porsche 73 (73 only there).

## ocean-night
km 0.69, Ocean Drive, x 3125.9 z -422.6, 21:00, clear, sun -45.3 degrees. Car over the drawn road: 0.01 m. Loaded: cloud_shade:1.0, enclosed:0.0, ev:3.37, lamps_lit:24, lamps_with_shadow:3, parked:19, people:189, probes:7, sky_klux:0.01, sun_klux:0.0, sun_or_moon:true, tiles:76, traffic:53.

**Everything on: GPU 41.36 ms, frame 45.21 ms (22.1 fps), CPU 4.32 ms.** Drift over the spot 0.00 ms. Seen 1.94 M triangles in 1275 draw calls, shadows 0 k in 0. Video memory 2320 MB.


Graphics memory of the parts in MB, counted from their meshes and textures: city 286 (282 only there), facade parts 8 (5 only there), street parts 19 (18 only there), plants 146 (146 only there), cast 26 (26 only there), parked 17 (6 only there), traffic 23 (13 only there), ocean 92 (92 only there), porsche 73 (73 only there).

## ocean-rain
km 0.69, Ocean Drive, x 3125.9 z -422.7, 19:30, rain, sun -25.5 degrees. Car over the drawn road: 0.01 m. Loaded: cloud_shade:0.0, enclosed:0.0, ev:3.95, lamps_lit:28, lamps_with_shadow:3, parked:20, people:121, probes:7, sky_klux:0.02, sun_klux:0.0, sun_or_moon:false, tiles:76, traffic:61.

**Everything on: GPU 40.39 ms, frame 48.90 ms (20.4 fps), CPU 7.39 ms.** Drift over the spot 0.00 ms. Seen 1.90 M triangles in 1280 draw calls, shadows 901 k in 312. Video memory 2320 MB.


Graphics memory of the parts in MB, counted from their meshes and textures: city 286 (282 only there), facade parts 8 (5 only there), street parts 19 (18 only there), plants 146 (146 only there), cast 27 (27 only there), parked 17 (2 only there), traffic 28 (13 only there), ocean 92 (92 only there), porsche 73 (73 only there).
