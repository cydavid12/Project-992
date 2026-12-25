# Far skyline

Miami only. Towers past the streamed tiles, drawn once for the whole drive. The near city is unchanged: when a tile loads, the far mesh of that tile fades out over 0.35 s (a dither, then gone). `--no-skyline` never attaches it. The profile switch `skyline` hides the node.

Outlines are © OpenStreetMap contributors, ODbL 1.0 (an extract, or Overpass with `python3 Runtime/skyline/build.py --fetch`). Heights are USGS 3DEP and NOAA where a scanned point falls inside the footprint, otherwise the map's own figure. No names and no marks from the map are stored.

## App

`main.gd` compiles `Runtime/skyline/skyline.gd` when the place is Miami. The node is `Skyline`. Each frame, after the tiles update:

```
skyline.follow(origin, tiles.loaded, delta)
```

`origin` is the floating origin. The node moves to `-origin`; vertex metres stay absolute. A key of `tiles.loaded` is `Vector2i(floor(x/256), floor(z/256))`. That tile's towers discard. The mesh is not a streamed tile, casts nothing, and has no collision.

## Files

| file | what |
| --- | --- |
| `build.py` | footprints + scan → `pack.bin`, `tex/0.png`–`7.png`, `meta.json` |
| `pack.bin` | `SKY1`, version 1, then sectors and one record per tower |
| `facade.gdshader` | one material. Reads the array and the hide map. No fog |
| `skyline.gd` | `setup(main)`, `follow(origin, loaded, delta)`, `prove()` |
| `check.gd` | `godot --headless --path Runtime/skyline -s res://check.gd` |
| `shot.gd` | the stills, with `Runtime/light` linked as `light/` |

`prove()` returns `""` when the count is 200–600, every tower is at least 35 m, triangles are under 250,000, the GPU estimate is under 60 MB, there are at most four draws, six hand shapes are placed, and hiding one tile leaves the others.

## Pack

Little endian. `SKY1`, `u32` version, sector count, building count, triangle count, `i32` tile origin x, y, width, height. Each sector: `u32` vertex count, index count, then 12 floats per vertex (`px py pz nx ny nz u v style seed tx ty`) and `u32` indices. Each building: `i32` id, `i16` tile x, y, `f32` height, godot x, godot z, `u8` style, sector, landmark, scanned.

Styles: 0 glass, 1 balcony, 2 stone, 3 frame, 4 podium, 5 louvre, 6 roof, 7 white, 8 red lamp, 9 crown. UV is metres along the wall and up. The hide map is R8, one texel per tile, origin in `hide_origin`.

## Cost

One texture array (eight 512×256 layers) and one hide map: **2 reads**. **0** extra passes; haze is the light rig's air. This pack: **37790** triangles, **4** draws, **9.69 MB**. Cameras in `meta.json`: causeway km 4.35, Ocean Drive km 1.8, Julia Tuttle km 24.5. Regenerate with `python3 Runtime/skyline/build.py` (uses `cache/ways.json.gz` when it is there). Night windows are grouped (office strips, flat squares, about 30% lit), not a uniform glow. Dusk is a blue-grey silhouette. Pale grids, and any wall looked at toward the sun, fade to the air colour with their windows.

## Stills

`Handoff/renders/skyline/<place>-<day|dusk|night>-<before|after>.jpg`. Places are the chase camera on the MacArthur Causeway (looking west), Ocean Drive and Julia Tuttle. Before is the same frame with the node hidden.
