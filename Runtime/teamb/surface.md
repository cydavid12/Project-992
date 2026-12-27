READY: the commit that holds this note (glass and walls). Glass alone: 24b11b8

# surface: glass and walls (branch fin/surface, based on origin/fin/next)
**Why it looked like clay**
- Glass: `mirror()` cut low rays to 0.22, squared in F0: 0.3 % instead of 8 to 12 %. Godot also dims every probe reflection by the brightness of the ambient light ("specular occlusion" in `scene_forward_clustered.glsl`). `render_mode specular_occlusion_disabled` ends it. **The wet road and car paint have the same loss; not touched here (rain2, porsche).**
- Walls: hardly any shade under ledges and at the foot, white near 1 so that the tone curve swallowed the grain, stucco colour at 0.45 and relief at 0.3, sun bounce counted twice (fixed share and street probes).

**Changed**
- Glass (`pane`, `facade`, `shopglass`, `wyn_glass`, `window`, `vitrine`, `tower_face`): 12 % head on, 15 % coated; the old cut only beyond 110 to 180 m, where no probe reaches; clearer picture of the opposite side; dust along the frame; highlight of lamps limited in `window`.
- Walls (`wallfn.inc`, `wall`, `facade`, `stucco`): sky lost under coping, sill, corner and at the foot; grooves between plaster fields; trowel clouds; gloss in fields; white paint 0.88 to 0.90 of before; double bounce halved.

**Cost** (`shader_cost.py`, operations / texture reads, an empty material has 3018 / 77)
| wall | stucco | facade | pane | window | vitrine | shop glass |
|---|---|---|---|---|---|---|
| 288 to 353 / 6 | 347 to 400 / 12 | 1202 to 1259 / 9 | 770 to 784 / 3 | 450 to 397 / 3 | 421 to 411 / 1 | 393 to 384 / 5 |

No read, pass or draw call more. A wall pixel costs about 2 % more operations, a window pixel less. **No time measured.**

**Seen** (`Runtime/lab/surface_bench.gd`: real packed tiles, the Mac's pixels, 0.67 with FSR 2; old above, new below; ground, signs and umbrellas have plain materials there)
- `sixth_day`, `ocean_day`, `ocean_low`: clearly better. `ocean_night`: walls gain depth, panes about as before.
- The white and blue dots of earlier pictures were a fault of the bench (FSR 2 remembered the empty sky before the first picture), not of the shaders.
- `ocean_low`, `ocean_night` and `sixth_day` were drawn before the last repair of the kit hotels' grooves (a groove seen along the wall was too wide); `ocean_day` has it. The old halves of `sixth_day`, `ocean_night` and `ocean_low` come from an earlier run of the same view.

**Taken out, not proven**: stronger glare, lamp halos in humid air, sun shafts. They lie in commit 2f25034, nothing of them is on.
**Tests**: `surface.gd` (new) 12, `run.gd` 300, each 0 failed; `all_scripts.sh` 211 and 145 shaders, 0 bad; `shader_check.py` 0 (one exemption removed that is no longer needed).
**Needs**: material pack with `P992_MATS=1` and the facades' pack (`s_*.res`); no bake, no new tiles.
**Not checked**: Mac, any time, driving (shimmer of grooves), rain, tower fronts, Wynwood glass, whole-city picture.
**Still fake**: reflections are as coarse as a 256 point probe; umbrellas, ground and signs are not part of this.
**Off**: walls alone: take 24b11b8. All: revert the shaders and pack.
**Proposal**: 70 to 85 % of a tile's surfaces are street furniture with 1 to 4 pieces a draw; one merged mesh a 64 m cell would save hundreds of draws a tile. Needs signals to read their state elsewhere, and a full pack.
