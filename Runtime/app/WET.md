# Wet and dry (shaders/wet.gdshaderinc, core/wet.gd, core/shelter.gd)
`core/wet.gd` keeps one store of water for each kind of thing and writes two globals every frame; every material makes ONE call. Never read `p992_wetness` in a new material: it is the road's grip number.
| Store | gets wet | dries |
|---|---|---|
| leaves, cloth `p992_wet_air.w` | first | first, within minutes |
| pale paving, soil, sand `p992_wet.y` | before the road, drop by drop | before the road, high spots first, joints last |
| road `p992_wet.z` | the director's `wetness`, exactly | same |
| walls `p992_wet.x` | from the top down in tongues, weather side more | back up to ledges and sills |
| puddles `p992_wet.w` | last, low spots | last, with a dark rim |

`p992_wet_air.xy` = where the wind drives the rain, `.z` = water still running (1 in rain, gone minutes later).

| Call | For | Cost per pixel when wet (dry: one comparison) |
|---|---|---|
| `wet_ground(c, rough, spec, held, standing, porous, low, grain, open, xz)` -> film, puddle | road, pavement, soil, sand, steps, lane paint | 0 texture reads, about 40 operations; the first minute of rain adds two cells of drops |
| `wet_wall(c, rough, spec, n, along, below_edge, above_foot, k, open)` | walls, sills, posts, trunks, roofs | 0 reads, about 45 operations (four 1D hashes) |
| `wet_leaf(c, rough, spec, up, any)` | leaves, grass, far tree cards | 0 reads, about 12 operations |
| `wet_cloth(c, rough, any)` -> factor for BACKLIGHT | awnings, umbrellas, flags | 0 reads, about 10 operations |
| `wet_open(world, lean)` -> 1 open .. 0 sheltered | hand to `open` of the first two | 1 read of a 640 x 640 texture without mip levels, only while something is wet and within 64 m of the car |

`wet_dark(c, k)`: k 1.35 paint and metal, 1.8 painted plaster, 2.3 raw concrete and asphalt. White hardly darkens, middle tones most, colours deepen.

**Shelter map.** The packers of worldgen and facades draw awnings, umbrellas, porches and bridge decks into the tile's meta `shelter` (25 cm per pixel, only covered 32 m blocks, packed). A tile packed before this has none: everything there counts as open. Crowns come from rt/nature while driving. A new roof: `Shelter.stamp(blocks, triangles_in_tile_metres)`. 0.8 MB of video memory, sent again only when the car enters another 32 m block and only while something is wet; no extra pass, draw call or triangle.
**Switch off:** leave out the `wet.` line in `main.gd` (all stays dry), or only `wet.shelter.follow` (rain everywhere).
**Look at it:** `tests/wet_bench.gd` (head of the file). `project.godot` must keep the four `p992_wet*`/`p992_dry*` globals.
