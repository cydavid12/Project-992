"""Writes this track's rows into Runtime/ASSETS.csv (other tracks' rows are left alone). Run after prepare.sh."""
import csv, json, os
H = os.path.dirname(os.path.abspath(__file__)); P = os.path.join(H, "..", "ASSETS.csv"); COL = "asset,source,creator,licence,attribution,changes,texture size,triangles,LODs,size,track".split(",")
old = [r for r in csv.DictReader(open(P))] if os.path.exists(P) else []; old = [r for r in old if r["track"] != "streets"]; S = json.load(open(os.path.join(H, "sources.json"))); F = json.load(open(os.path.join(H, "furniture.json"))); R = []
for k, s in sorted(S.items()):
    if k.startswith("model/"): continue       # fetched for comparison only, not used in the kit
    R.append(dict(zip(COL, [f"{k} ({s['src'].split(':')[1]})", s["page"], s["author"], "CC0-1.0", "none needed", "albedo normalised and partly desaturated, wide blotches removed, height packed in alpha; texture array layer", 1024 if k.startswith("decal") else 2048, "-", "-", "5.6 MB per map pair layer at 2048 in BC7 x 2", "streets"])))
R.append(dict(zip(COL, ["Overpass font (sign lettering)", "https://github.com/RedHatOfficial/Overpass", "Delve Withrington, Dave Bailey, Thomas Jockin (Red Hat)", "OFL-1.1", "font licence text in the credits", "drawn into signs.png; the font file is not shipped", 4096, "-", "-", "-", "streets"])))
R.append(dict(zip(COL, [f"street furniture kit, {len(F)} assets", "Runtime/streets/furniture.py", "Project 992", "own work", "-", "-", "shared sign atlas 4096", f"{min(f['tris'][0] for f in F.values())} to {max(f['tris'][0] for f in F.values())} at LOD0", 3, f"{sum(f['bytes'] for f in F.values()) / 1e6:.0f} MB as GLB", "streets"])))
R.append(dict(zip(COL, ["road masks, symbols, sign faces", "Runtime/streets/masks.py, signs.py", "Project 992", "own work", "-", "invented names", "2048 and 4096", "-", "-", "-", "streets"])))
w = csv.DictWriter(open(P, "w", newline=""), COL, lineterminator="\n"); w.writeheader(); w.writerows([{c: r.get(c, "") for c in COL} for r in old + R]); print(len(old), "kept,", len(R), "streets rows")
