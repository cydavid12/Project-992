# sharp: the Porsche no longer smears, fewer full-size passes, new camera
READY 6f3eaf5

**Cause** (engine source 4.8, then proven by a run): when any 3D node is freed (`queue_free`) in a frame, Godot forgets how everything moved in that frame. The Porsche then counts as standing in the world, and lens and upscaler smear it. The city streams all the time, so this hit many frames while driving (km 6.5, 15.6, 24.6).
**Cure** `core/steady_motion.gd`: only in such frames it sends the Porsche's meshes and the traffic within 90 m to the renderer twice (old place, new place). No draw, no pass; processor cost about 2 small calls per mesh, unmeasured. People and other movers are not covered: they can still blur too much in such a frame.

**Measured** (`tests/sharp.gd`, stand-in car, 960x540, software renderer, all checks passed):
| case | plate against standstill | road line (shutter says) |
|---|---|---|
| 20 m/s | 100.0 % | 0.41 m (0.33) |
| 30 m/s | 100.0 % | 0.46 m (0.50) |
| 30, bumps | 100.5 % | 0.45 m |
| 30, nodes freed | 100.0 % | 0.46 m |
| 30, nodes freed, cure off | **49.2 %** | 0.47 m |
The first form of the road check failed: it read single dithered pixels 17 m away and expected smear plus line width. It now averages a line 7 m away and expects the smear; the tolerance is tighter than before (25 %, no extra 4 cm). Pictures: `Handoff/renders/sharp/`.

**After the opaque pass** (counted, no times):
- Lens: before 1 tile pass, 1 full pass with 9 tile reads and up to 12 blur samples a pixel, 1 full copy. Now 2 tile passes, 1 full pass in place (3 reads), and blur only in tiles that move: 3 to 10 reads where all moves alike, 4 to samples x 3 at edges of cars. Copy gone. Standing still: no blur work.
- Day: the finish layer over the whole screen is hidden, the lens makes the vignette. Its grain (0.7 of 255 steps) is dropped by day. Night: 3 reads instead of 10 for most pixels.
- **The 5 ms goal is NOT proven.** SSR (3 to 5 ms in profile_1), glow, tone mapping and MetalFX are engine passes and were not changed. With SSR on I do not expect 5 ms.

**gk/air**: sun shafts removed: no visible rays in the test picture, a dither pattern on the far road, an extra pass and 8 reads a pixel. Heat haze kept in `high` and `photo` only; barely visible in a still, never judged in motion.

**Camera** (ART.md, newer than LOOK.md target 1): rear three-quarter from the left, 1.7 m aside, 7.2 m back, 1.6 m high, no shake. In curves and beside walls or lorries never seen: it does not avoid obstacles.

Tests: `tests/run.gd` 156 checks, 0 failed. `check_smooth`, `check_almanac` ran clean; `check_numbers` gave no result (stopped after 150 s).
Changed in others' files: `main.gd` (2 lines), `tests/run.gd`, `light_rig.gd`, `app_rig.gd`, `presets.gd`, `finish.gdshader`; `shaders/finish_light.gdshader` removed.
**Not checked**: Metal, the real Porsche, the city, any time in ms, plate behind a temporal upscaler (the FSR 2 run, `up=fsr2 only=30,30_freed,30_unmended`, got no drawing slot in 80 minutes and was withdrawn), wheels, the last aim of the camera (0.35 m to the right, moves the car to the middle; the picture shows it before).
**Switch off**: `steady.on = false`; `speed.light_finish = false`; `haze` 0 in presets; camera: `side`, `height`, `distance`.
**Mac must check**: r2_km06_50, km 15.6, 24.6 again while driving; time of "Process Post Transparent" (was 8 to 9 ms); camera on the MacArthur and in Wynwood.
