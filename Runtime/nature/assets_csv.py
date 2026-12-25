"""Writes this track's rows of Runtime/ASSETS.csv (other rows are kept): python3 Runtime/nature/assets_csv.py"""
import csv, json, os, re
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); P = f"{R}/Runtime/ASSETS.csv"; H = ["asset", "source", "creator", "licence", "attribution", "changes", "texture_size", "triangles", "lods", "size_mb", "track"]
old = [r for r in csv.DictReader(open(P))] if os.path.exists(P) else []; rows = [r for r in old if r.get("track") != "nature"]; S = json.load(open(f"{R}/cache/nature/src/sources.json")); T = json.load(open(f"{R}/cache/nature/mesh/tris.json"))

LOW = set(re.findall(r'"([a-z_]+)": [a-z]+[,}]', next(l for l in open(f"{R}/Runtime/nature/low.py") if l.startswith("BUILD = "))))
for k in ("hedge", "ixora", "croton", "wedelia", "bougain"): rows.append(dict(zip(H, ["leaf atlas " + k, "Runtime/nature/low_leaf.py", "Project 992 (generated)", "project", "", "leaves and flowers drawn by code, no scan and no photograph", "1024, colour and normal", "", "", "", "nature"])))
src = {f: open(f"{R}/Runtime/nature/{f}").read() for f in ("twigs.py", "textures.py")}
for k, v in sorted(S.items()):
    d = [p for p in (f"{R}/cache/nature/src/{x}/{k}" for x in ("acg", "ph", "phm")) if os.path.isdir(p)][0]; mb = sum(os.path.getsize(os.path.join(a, f)) for a, _, fs in os.walk(d) for f in fs) / 1e6
    w = "leaves cut out, arranged on shoots, recoloured" if f'"{k}"' in src["twigs.py"] else "recoloured, resized to 1024, own mip chain" if f'"{k}"' in src["textures.py"] else "downloaded, not used yet"; rows.append(dict(zip(H, [k, v["page"], v["author"], v["licence"], "not required (CC0)", w, "2048 source, 1024 used", "", "", round(mb, 1), "nature"])))
for k, v in T.items(): rows.append(dict(zip(H, ["plant " + k, "Runtime/nature/" + ("low.py" if k in LOW else "plants.py"), "Project 992 (generated)", "project", "", "generated mesh; atlases of low_leaf.py" if k in LOW else "generated; leaves and bark from the CC0 scans above", "", "/".join(map(str, v[:3])), "3 + impostor" if not k.startswith("g_") else "3", round(sum(os.path.getsize(f"{R}/cache/nature/built/mesh/{k}_{a}_{b}.res") for a in range(4) for b in range(3)) / 1e6, 2), "nature"])))
w = csv.DictWriter(open(P, "w", newline=""), fieldnames=(list(old[0]) if old else H), extrasaction="ignore"); w.writeheader(); w.writerows(rows); print(len(rows), "rows")
