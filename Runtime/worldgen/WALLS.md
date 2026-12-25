# Walls

Ordinary houses: `wall.gdshader`, `facade.gdshader`, `wallfn.inc`, `bounce.inc`, and the wall quads in `wg_buildings.py`. The bench is llvmpipe OpenGL, not Forward+.

Openings are drawn only by the facade (home, shop, tower). The view ray hits a reveal before the glass. The head stays darker than the jambs, the sill lighter, because ambient light is not a sun. A frame sits at 60% of the recess depth, with a lip, an inner gap and a centre mullion. Day glass is darker and takes a little sky; curtain colour varies per window. The sun's recess shadow is in the facade's own `light()`, on the glass only, and it fades out by about 0.16 m per pixel. A lamp left on at noon is cut to 5% so the pane stays a room; night is full.

Wear uses two channels that used to be 0. `UV2.y` is the wall length, and only when `wmat == "wall"` (barriers, sills, roofs, reveals and old packs stay 0). The corner distance is `min(UV.x, L−UV.x)` in the shader, not stored on the quad. `CUSTOM0.z` is the sill height in metres on the under-sill strip only, else 0. Foot dirt is world y minus `CUSTOM0.y` (the base). A downpipe stain is procedural in `wall.gdshader` (there is no pipe mesh). Cracks and rare patches are analytic: no extra texture read, and they drop out when the pixel is coarse or the house is fresh. Fresh is `hash(house, 2.2) < 0.18`. Grain scale and sheen come from that same id. `wall_waves` still runs on a fresh house. The facade passes a dummy edge so it does not invent a corner.

No two neighbours share a seed. `floor(seed)` matches on the pier (`CUSTOM0.x = seed*97`) and the facade (`CUSTOM0.z`). The bench is house 10 (fresh, fine, light) beside house 19 (old, coarse, matte).

Texture reads, worst pixel, against the first plaster step: wall 11 near and 8 far; a facade wall pixel 13 near and 7 far. Cracks, patches, the corner and the recess add none. Delta +0 near, +0 far.

Pictures: same cameras, 8 m and 30 m, noon, low sun, night. `Handoff/renders/worldgen/walls_{before,after}_*.jpg`. Corner chips are on the weathered house in `walls_after_8m_noon.jpg`. Level-0 panes were not edited.

Not checked: a Mac, Forward+, a packed city (not rebuilt), shimmer in motion, omni shadows (left off). `python3 Runtime/worldgen/test_check.py miami 11,-2` exits at once: `cache/worldgen/miami/tiles/tile_11_-2_lod0.glb` is not there, so it cannot plant faults. `Runtime/places/tokyo/shaders/jp_sign.gdshader` was edited when `bounce.inc` stopped defining `light()`, then put back to `#include bounce` only. It is unchanged now.
