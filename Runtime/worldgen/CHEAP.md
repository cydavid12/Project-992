# Cheaper houses, ground and furniture (job `speed`)
Counts are made here; **no time here is from a Mac**, and the software renderer's times prove nothing. The order is by what the Mac's own profile 1 lets one expect (ocean-day: opaque 28.6 ms, depth pre-pass 13.0 ms, shadows 3.5 ms; ocean-night opaque 44.7 ms).
Tools: `tools/shader_cost.py [--old <checkout>]` (instructions of the SPIR-V the engine compiled, after `spirv-opt -O`, minus an empty material), `tools/bench_tile.py` (a street of 394 real houses without map data; `--test` checks cells and shadow bodies).

| # | Change | Before | After | Helps |
|---|---|---|---|---|
| 1 | Houses in cells of 64 m; each cell has a near form (real openings) and a far form (drawn windows) from 170 m of its nearest corner, instead of 170 m of the tile's | street view 1.00 M triangles, aerial view 1.50 M | 0.31 M, 0.31 M | pre-pass, opaque, motion |
| 2 | Shadow bodies: walls and roofs only, positions only, one draw call a cell; from 45 m flat walls | 2.62 M triangles, 109 calls; aerial 4.05 M, 116 | 0.21 M, 63 calls; aerial 0.13 M, 62 | shadows |
| 3 | Wall programs per level (`P992_LOD`), relief and brightness in one texture, slope of the soft clouds baked | 305 ALU, 11 reads at every level (pre-pass 171, 9) | near 281, 6 (133, 5); level 1 114, 3 (91, 2); level 2 85, 2 (62, 1); level 3 less than an empty material | pre-pass, opaque |
| 4 | Ground per kind (`P992_KIND`) | 211 ALU, 14 reads (70, 9) | 124 to 163, 5 to 13 (42 to 60, 4 to 9) | opaque, pre-pass |
| 5 | Drawn windows per level; rooms only where they can be told | 907 ALU, 14 reads (269, 9) | 833, 9 (241, 5); 653, 6; 289, 4; 242, 3 (132, 0) | opaque |
| 6 | Lamps on rough walls: plain Lambert instead of the engine's full light | per lamp | per lamp, less | night |
| 7 | Glass: one reading for the warp; far glass without room | 444 ALU, 4 reads | 449, 3; far 147, 2 | opaque |
| 8 | Furniture: noises only for the classes that use them; stucco reads the second plaster only where patches meet | 626 ALU | 609, fewer run | opaque |

## Plants (Mac, round 3: hiding them saves 6.7, 8.4 and 12.6 ms, more than anything else)
| # | Change (`Runtime/nature/godot`) | Before | After |
|---|---|---|---|
| 9 | Leaves, trunks and far cards: the step of the wind goes back into the model with three products instead of one or two `inverse()` of a 4 x 4 matrix; the wind's noise has two octaves and one hash for four corners | leaf 286 instructions a corner, bark 203, far card 183 (each `inverse()` counts as one, but is over a hundred) | 229, 141, 122, and no `inverse()` |
| 10 | Grass: a tuft that does not stand (other level, no lawn, too dense) leaves at the first question that settles it, before the noises of wear, dryness, size and wind | all of 605 for every corner | 546 for a standing tuft, a small part for the rest |
| 11 | Plants behind the camera or over 42 m ahead no longer go into the shadows of lamps | all within 90 m, for each of three lamps | those near |
| 12 | Wiper blades of the Porsche cast no shadow | a moving caster makes every shadowed lamp round it draw its whole shadow again, even when the lamp leaves its layer out (tried: 0 triangles still, 4226 with it) | none while the car stands |

Every corner runs in the depth pre-pass, the opaque and the motion pass (there twice), and in shadows: 1.1 M plant triangles in Brickell are several million runs a picture. Calm air: same picture (mean difference 0.001 of 255). Wind: other gusts, same strength (mean 0.49, spread 0.135 against 0.50, 0.138).
Number 12 is the likely cause of the 901,000 shadow triangles in the rain profile (standing car, no sun; dusk and night show 0). While driving the car itself moves, so lamp shadows are still drawn every picture then.

Number 13, walls again (job `grime`): eight wall surfaces instead of one plaster, as layers of one array picked in the vertex; the map of water marks takes the place of the streak noise and is read only within reach of a coping or sill. Near 6 readings, then 3, 2, 1, as before (counted by hand in the source, ALU not counted again). Shared textures 40 to 49 MB.

Counts are static: a branch not taken still counts. Draw calls of the picture rise in the street view from 74 to 172 (cells).

## What the counts say about the rest
- An empty material already has about 3000 instructions and 77 readings in the colour pass: sun shadow filter, lamps, reflection probes, decals, fog (switches of the engine still open, so less really runs). The house shader adds a tenth. So the opaque pass falls mainly by **fewer lamps and probes per pixel, a cheaper shadow filter, and a smaller picture**, not by thinner materials. These belong to `night`, `reflect`, `shadows`, `governor`.
- Depth of field is already off in every preset (`speed_plan.gd`, `no_dof`); profile 1 was made before that.
## Proposals for files of others
- `road.gdshaderinc`: compile the kinds as programs like the ground here; keep readings out of ROUGHNESS and NORMAL, because the pre-pass runs them as well (SSR and SSAO want normal and roughness).
- `Runtime/nature`: at 100 m a palm still has 2,800 triangles on about 2,000 pixels, so most triangles are smaller than a pixel. A fourth level of about 800 triangles between 45 and 100 m would save more than any shader (plants, palms).
## Switch off
`git revert` of the pack and tile commits and a fresh pack; `P992_MATS=1` renews the materials. The distances are `FAR_AT` and `BODY_AT` in `godot/pack.gd`.
