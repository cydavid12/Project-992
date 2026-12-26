"""Writes this track's rows into Runtime/ASSETS.csv (other tracks' rows are left alone). Run after prepare.sh."""
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.append(os.path.join(H, "..", "tech")); import assets; COL = assets.HEAD
S = json.load(open(os.path.join(H, "sources.json"))); F = json.load(open(os.path.join(H, "furniture.json"))); R = []
for k, s in sorted(S.items()):
    if k.startswith("model/"): continue       # fetched for comparison only, not used in the kit
    R.append(dict(zip(COL, [f"{k} ({s['src'].split(':')[1]})", s["page"], s["author"], "CC0-1.0", "none needed", "albedo normalised and partly desaturated, wide blotches removed, height packed in alpha; texture array layer", 1024 if k.startswith("decal") else 2048, "-", "-", "5.6 MB per map pair layer at 2048 in BC7 x 2", "streets"])))
R.append(dict(zip(COL, ["Overpass font (sign lettering)", "https://github.com/RedHatOfficial/Overpass", "Delve Withrington, Dave Bailey, Thomas Jockin (Red Hat)", "OFL-1.1", "Copyright 2021 The Overpass Project Authors", "drawn into signs.png; the font file is not shipped", 4096, "-", "-", "-", "streets"])))
R.append(dict(zip(COL, [f"street furniture kit, {len(F)} assets", "Runtime/streets/furniture.py", "Project 992", "own work", "-", "-", "shared sign atlas 4096", f"{min(f['tris'][0] for f in F.values())} to {max(f['tris'][0] for f in F.values())} at LOD0", 3, f"{sum(f['bytes'] for f in F.values()) / 1e6:.0f} MB as GLB", "streets"])))
R.append(dict(zip(COL, ["road masks, symbols, sign faces", "Runtime/streets/masks.py, signs.py", "Project 992", "own work", "-", "invented names", "2048 and 4096", "-", "-", "-", "streets"])))
print("%d kept, %d streets rows" % assets.put("streets", R))
