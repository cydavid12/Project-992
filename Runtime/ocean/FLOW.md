# Water in the bay: how it works, what it costs

**Rest.** `_see()` in `ocean.gd` counts wet cells of the depth map (squares of 32 m, summed) and hides the blocks of the mesh over land; the nearest wet block in the picture decides the work: under 90 m all four wave patches, under 260 m three, beyond that two in every second picture, no water in the picture: nothing at all (no compute, no mirror picture).

**Walls** (`flow.glsl`, 256 x 256 cells of 2 m, rebuilt only when the eye has moved 32 m: 10 dispatches, else 0): direction and distance to the nearest wall and how much of a wave it throws back. The shader reads the same waves mirrored at the wall (two reads, only within 24 m), draws slap foam there and torn water behind piers.

**What the water mirrors** (`_look_far`, `blur.glsl`): a picture of 768 x 304 of all beyond 25 m (day 60 m), smeared into four strengths once, so a pixel needs one or two reads for an unbroken column of light. Taken after 10 m of driving at night (25 m if the water is far), 30 m (75 m) by day, only with water in the picture; at the open coast by day it holds only sky.

**How much it mirrors.** Mean Fresnel share of a rough sea after Bruneton, Neyret and Holzschuch (2010): `F = .02 + .98 (1 - NV)^(5 exp(-2.69 s)) / (1 + 22.7 s^1.5)`, s = standard deviation of the slopes a pixel cannot show. The engine's table for rough surfaces (GGX, single scatter) gives a far sea much less:

| roughness, NV | engine | sea | ratio | fit used |
|---|---|---|---|---|
| .30, .03 | .403 | .724 | 1.79 | 1.81 |
| .45, .03 | .230 | .524 | 2.27 | 2.17 |
| .45, .10 | .188 | .399 | 2.12 | 2.04 |
| .45, .20 | .137 | .262 | 1.91 | 1.87 |
| .55, .06 | .147 | .362 | 2.46 | 2.31 |

`lift` in the shader puts the ratio into the mirrored light, the water's own colour gets 1 - F. Without that the far bay was a dark blue sheet.

**Glitter.** Up to 88 % of the fine slopes are taken out of the roughness and given back as a tilted facet per cell round the sun's mirror image, until a pixel is 14 m long. No reads.

**Reads per pixel** (Miami, dry): before 7 by day, 16 at night. Now, day and night: beyond a pixel length of 3 m 5 to 6; nearer 7 to 8; within 24 m of a wall 9 to 10; open sea one more.

**Colours.** `LOOKS.miami` in `ocean.gd`: `deep_in` flats, `inlet_in` channels of more than 4 to 9 m, `k_in` how fast the sandy or grassy floor fades with depth. In rain all turn towards grey-green.

**Puddles** (`streets/ripple.gd`): one field of 256 x 256 cells over 24 m, one dispatch, only while water stands and a car near it moves. Three reads in the road shader inside that window.

**Off:** `configure({"flow": false})` walls, `configure({"mirror": false})` mirror picture, `on = false` on the node `Ripple`.
