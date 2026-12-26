NOT COMMITTED (see "State"): surface, branch fin/surface, base 370f7a6

# surface: glass, walls, glare, lit air
**What really ran in "balanced" (read from code and engine source, not guessed)**
- **Glass, cause 1.** `mirror()` in `roomfn.inc` cut SPECULAR to 0.22 for every ray below 6 to 32 degrees, a rule from before the street probes. F0 = 0.16 x SPECULAR squared: 0.3 % instead of 8 % at eye level.
- **Glass, cause 2.** Godot multiplies probe and sky reflections by the brightness of the ambient light (x 8, at most 1; `scene_forward_clustered.glsl`, "specular occlusion"). After dark that is far below 1, so glass, wet road and paint lose most of their probe reflection. `render_mode specular_occlusion_disabled` ends it. **Same line for the wet road (rain2) and paint (porsche): not touched by me.**
- **Glass, cause 3.** Roughness 0.03 blurs a probe by more than one step (root of roughness x 7).
- Walls near (to 170 m by cells of 64 m): slope, brightness, roughness in one array texture; dirt; waves. Level 1 (from 170 m) keeps the slope map, faded out by 0.25 m a pixel; level 2 (620 m) and 3 (1500 m) none. No ambient occlusion map. Deco stucco had its normal map at 0.3 and its colour map at 0.45 strength.
- Bounce was counted twice on worldgen walls: a fixed 0.14 of the sun and the lit street in the probes.
- Probes: 256 points, 64 x 110 x 54 m, a station every 30 m, 6 ahead; glass and road read them. SSR 48 steps, only wet or within 70 m of water. SSAO 1.15 m by day, off after dark. SSIL never. "battery" and the governor's last rung ("bare"): no SSAO, no SSR.
- Glare: no threshold, 3.5 to 5 % of all light, but the lens pass cuts light at 12 times white: a lamp globe is about 70. Fog in the volume only below 4.9 km of sight.

**Changed**
1. Glass (`pane`, `facade`, `shopglass`, `wyn_glass`, `window`, `vitrine`, `tower_face`): both causes removed; F0 12 % for laminated panes, 15 % coated; the old rule stays beyond 110 to 180 m where no probe reaches; clearer probe picture; salt and dust along the frame, shade of the lintel.
2. Walls: sky lost under coping, sill, corner and at the foot (works at night too); joints between plaster fields; waves stronger and seen farther; gloss in fields; stucco grain 0.45 to 0.75, relief 0.3 to 0.65; white paint 0.75 to 0.8; double bounce halved.
3. Glare: ordinary light as before, what stands at the lens's cut three times as much, bright core, widest level gone.
4. Lit air in the existing air pass (`aerial.glsl`): halo and cone under the real lamps by a closed form, no marching; about eight times real haze, or no camera would see it: heightened, not measured. Shafts round a low sun: 8 depth reads a pixel, only when it is in or near the picture and below 18 degrees.

**Cost, counted** (`shader_cost.py`, colour pass, ALU / reads; an empty material has 3018 / 77). First version; the later changes are a few operations and no read.
| | before | after |
|---|---|---|
| wall near | 288 / 6 | 350 / 6 |
| facade near | 1202 / 9 | 1254 / 9 |
| pane near | 770 / 3 | 784 / 3 |
| window, stucco | 450 / 3, 347 / 12 | 440 / 3, 366 / 12 |
| shop glass, tower | 393 / 5, 830 / 2 | 384 / 5, 820 / 2 |
Near walls rise by about 2 % of a whole pixel. Glare: one read and one blur level less. Lit air: about 10 operations a lamp and pixel, 40 where a halo is, E 0.2 to 0.4 ms at night; shafts E 0.2 ms. **No time measured; that the total does not rise is NOT proven.**
**A true planar mirror** draws the scene again: half size, 140 m, E 5 to 8 ms by share of round 3's 33 ms. Not in balanced; it stays in "high" for one shop front.

**Instancing.** 70 to 85 % of a tile's surfaces are street furniture, each MultiMesh holding 1 to 4 pieces (tile 11_0: 958 surfaces, about 700 of them furniture). All share one material: one merged mesh a 64 m cell and level would bring them to a few dozen. Not done: signals read their state from the instance, and it needs a full pack.

**Seen** (real packed tiles at Ocean Drive km 1.2, the Mac's own pixels, 0.67 with FSR 2; `Runtime/lab/surface_bench.gd`, about 7 to 9 GB of memory and 20 minutes a picture today)
- `Handoff/renders/surface/ocean_day_before_first_version.jpg`: shade under ledges is deeper (223 to 209 of 255), but the wall came out SMOOTHER, more like clay, because white was cut off; the panes changed little.
- The second version is the answer to that (white scaled instead of cut, more grain, half the double bounce, 12 % glass). Its only picture (`second_version_day_city_half_built.jpg`) shows blotches and streaks on far walls, but the city was being rebuilt meanwhile, so it is no comparison.
- **Night, low sun, glare, halos and shafts were never seen in a picture**: the runs ended at their time limit. The night picture of the old state came out white (the light meter), a fault of the bench, mended.
- That last picture shows a lilac hotel standing in the air without its ground floor and its neighbours missing: half a build, or a real fault. The lead should look at Ocean Drive km 1.2.

**Tests**: `tests/surface.gd` (new) 19, `run.gd` 291, `steady.gd` 117, each 0 failed; `all_scripts.sh` 186 and 137 shaders, 0 bad; `shader_check.py` 0 (one exemption removed that is no longer needed); `check_assets.py` passed.
**Needs**: material pack `P992_MATS=1` for worldgen and place shaders, and the facades' pack for `s_*.res`; no new bake, no new tiles. Glare and air act at once.
**Not checked**: Mac, any time, second version beside the old one, night, low sun, rain, driving (shimmer of joints and gloss).
**Still fake**: walls have no true ambient occlusion map; reflections are as coarse as a 256 point probe; panes stay dark where the street opposite is dark.
**Off**: `rig.lit_air = false`; glare in `presets.gd` / `light_rig.gd`; walls and glass: revert the shaders and pack.
**Files of others**: facades and places shaders, `shader_cost.py` (found no includes), `shader_check.txt`.

## State
Nothing is committed or pushed: the permission system refused both a plain `git commit` with push and `Tools/checkpoint.sh`. All changes lie in the worktree of this job.
