# Scan library (track SCANS)
Real scanned objects and surfaces, cleaned, scaled to metres and ready for Godot 4 and Metal. Files are not in git; the steps below rebuild them on any machine.

## Find
`python3 Runtime/scans/catalog.py find palm --place miami` (words match id, kind and tags; also `--kind bench`, `--max-size 1.5`). Data: `Runtime/scans/catalog.json`.

## Get the files
```
python3 -m venv /opt/scanpy                       # once; build.py setup installs the rest (Blender 5.1.2, Python packages, KTX2 encoder)
/opt/scanpy/bin/python Runtime/scans/build.py setup
/opt/scanpy/bin/python Runtime/scans/find.py index          # once, about 1 minute: list of free scans
/opt/scanpy/bin/python Runtime/scans/build.py make -j 3 hydrant_red 'planter_.*'   # ids or patterns; about 30-60 s each; no ids = everything
/opt/scanpy/bin/python Runtime/scans/surfaces.py make -j 2  # tileable surfaces
```
Only build ids that are in `catalog.json`; `picks.tsv` also holds rejected and unreviewed ones (`review.tsv` says why).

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

## Honest limits
- `"scale": "estimated"`: a photo scan has no scale; we set the usual size of such an object.
- Scans without a roughness map get one stated value per kind, varied a little by brightness. Some daylight remains in the colours.
- `"made"` says scan or modelled. Amazon Berkeley Objects are modelled products with true sizes.
- CC BY 4.0 entries must be credited in the app: use the `attribution` text (also in `Runtime/ASSETS.csv`).
