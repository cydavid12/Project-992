# Scan library (track SCANS)
Real scanned objects and surfaces, cleaned, scaled to metres and ready for Godot 4 and Metal. Files are not in git; the steps below rebuild them on any machine.

## Find
`python3 Runtime/scans/catalog.py find palm --place miami` (words match id, kind and tags; also `--kind bench`, `--max-size 1.5`). Data: `Runtime/scans/catalog.json`.

## Get the files
```
Runtime/scans/get.sh miami 3      # everything approved for one place (or "all"), 3 jobs at once; Linux x86-64
```
It installs the tools (Blender 5.1.2, Python packages, KTX2 encoder), then downloads and builds only the ids in `catalog.json`. It skips what is finished. Allow about 30 s per object with 3 jobs on 4 cores.
Single ids: `/opt/scanpy/bin/python Runtime/scans/build.py make hydrant_red 'planter_.*'` and `surfaces.py make -j 2 coral_stone_wall`. `review.tsv` says why something was rejected.

## Object: `cache/scans/out/<id>/`
- `<id>.glb`: nodes `LOD0` to `LOD3`, metres, Y up, pivot on the ground in the middle of the footprint (`wall` pieces: back plane at the pivot, facing +Z). LOD0 and LOD1 share one texture set, LOD2 and LOD3 a second one of a quarter of the size.
  KTX2 (UASTC, mipmaps) becomes ASTC or BC7 on Metal. Channels: base colour; normal (OpenGL); ORM = occlusion, roughness, metal. Loads in Godot 4.8 with `GLTFDocument` (tested on Linux).
- Suggested distances for a 1 m object: LOD0 to 12 m, LOD1 to 30 m, LOD2 to 70 m, LOD3 to 150 m, then impostor or nothing; scale with size.
- `imp_albedo.ktx2`, `imp_normal.ktx2`, `imp.json` with `Runtime/scans/impostor.gdshader`: 8 x 8 view impostor (quad mesh 1 x 1). Good for solid objects; thin ones (bench, bicycle) break up when they are large on screen.
- `col.json`: convex hulls, at most 32 points each, for `ConvexPolygonShape3D`.
- `preview.jpg` (front, back, LOD2; floor squares 0.5 m), `report.json` (measurements and warnings). `t_*.png` are the maps for Blender.
- `"open_back": true`: a cut-out of the real place (kerb, facade, roots, cliff). It has an edge and no back; sink or cover the edge.

## Surface: `cache/scans/surfaces/<id>/`
`albedo.ktx2, normal.ktx2, orm.ktx2, height.ktx2` (also .png). `size_m` is the real width and height of one tile: UV = metres / size_m. `"decal": true` has opacity in the albedo alpha.

## Colour in Godot
Colour KTX2 files hold sRGB pixels but are flagged linear on purpose: Godot 4.8 otherwise decodes them twice and they come out far too dark. Sample them as `source_color` (StandardMaterial3D does). Files built before 25 December 05:00 UTC: run `Runtime/scans/get.sh` again or `ktxflag.py FILE...`. Checked on Linux only, not on Metal.

## Honest limits
- `"scale": "estimated"`: a photo scan has no scale; we set the usual size of such an object.
- Scans without a roughness map get one stated value per kind, varied a little by brightness. Some daylight remains in the colours.
- `"made"` says scan or modelled. Amazon Berkeley Objects are modelled products with true sizes.
- CC BY 4.0 entries are credited in `Runtime/app/CREDITS.txt`, made from `Runtime/ASSETS.csv` (`python3 Runtime/tech/check_assets.py --write` after `build.py catalog`).
