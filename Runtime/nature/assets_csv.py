"""Writes this track's rows of Runtime/ASSETS.csv (other rows are kept): python3 Runtime/nature/assets_csv.py"""
import json, os, sys
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); H = ["asset", "source", "creator", "licence", "attribution", "changes", "texture_size", "triangles", "lods", "size_mb", "track"]
sys.path.append(f"{R}/Runtime/tech"); import assets; rows = []; S = json.load(open(f"{R}/cache/nature/src/sources.json")); T = json.load(open(f"{R}/cache/nature/mesh/tris.json"))

src = {f: open(f"{R}/Runtime/nature/{f}").read() for f in ("twigs.py", "textures.py")}
for k, v in sorted(S.items()):
    d = [p for p in (f"{R}/cache/nature/src/{x}/{k}" for x in ("acg", "ph", "phm")) if os.path.isdir(p)][0]; mb = sum(os.path.getsize(os.path.join(a, f)) for a, _, fs in os.walk(d) for f in fs) / 1e6
    w = "leaves cut out, arranged on shoots, recoloured" if f'"{k}"' in src["twigs.py"] else "recoloured, resized to 1024, own mip chain" if f'"{k}"' in src["textures.py"] else "downloaded, not used yet"; rows.append(dict(zip(H, [k, v["page"], v["author"], v["licence"], "not required (CC0)", w, "2048 source, 1024 used", "", "", round(mb, 1), "nature"])))
for k, v in T.items(): rows.append(dict(zip(H, ["plant " + k, "Runtime/nature/plants.py", "Project 992 (generated)", "project", "", "generated; leaves and bark from the CC0 scans above", "", "/".join(map(str, v[:3])), "3 + impostor" if not k.startswith("g_") else "3", round(sum(os.path.getsize(f"{R}/cache/nature/built/mesh/{k}_{a}_{b}.res") for a in range(4) for b in range(3)) / 1e6, 2), "nature"])))
print("%d rows kept, %d of nature" % assets.put("nature", rows))
