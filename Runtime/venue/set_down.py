#!/usr/bin/env python3
"""Runtime/venue/<slug>/place.json -> cache/worlds/<slug>/landmarks.json, the list godot/landmarks.gd reads (python3 Runtime/venue/set_down.py miami).
With the city factory's buildings.json at hand the floor height is the house's own, and every neighbour a model would stand in is named (exit 1 above 5 m2)."""
import json, math, os, sys
import numpy as np
from shapely.geometry import MultiPoint, Polygon, box
from shapely.ops import unary_union
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


def plan(kind, l, floor=1.0, cell=1.0):
    """What the model covers above the ground, in metres of the place (x, z): cells of 1 m that hold a corner or the middle of a wall."""
    h = json.load(open(os.path.join(ROOT, "cache/venue/build/landmarks", kind + "_1.json")))["surfaces"][0]; b = open(os.path.join(ROOT, "cache/venue/build/landmarks", kind + "_1.bin"), "rb").read()
    v = np.frombuffer(b, "<f4", h["vertices"] * 3, h["at"]["v"][0]).reshape(-1, 3); t = v[np.frombuffer(b, "<i4", h["indices"], h["at"]["i"][0]).reshape(-1, 3)]; t = t[(t[..., 1].max(1) > floor) & (t[..., 1].min(1) < 12)]
    c, s = math.cos(l["yaw"]), math.sin(l["yaw"]); g = [Polygon(q) for q in np.stack([t[..., 0] * c + t[..., 2] * s + l["at"][0], -t[..., 0] * s + t[..., 2] * c + l["at"][1]], -1)]
    return unary_union([q if q.is_valid and q.area > 1e-3 else MultiPoint(q.exterior.coords).convex_hull.buffer(.05) for q in g])


def main(slug):
    d = json.load(open(os.path.join(ROOT, "Runtime/venue", slug, "place.json"))); out, bad = [], []; f = os.path.join(ROOT, "cache/worldgen", slug, "buildings.json")
    B = json.load(open(f))["buildings"] if os.path.exists(f) else []; gone = {i for l in d["landmarks"] for i in l["skip"]}; rings = [Polygon(l["clear"]) for l in d["landmarks"] if l["clear"]]
    P = [(b, Polygon([(x, -y) for x, y in b["footprint"]])) for b in B if b["id"].split("#")[0] not in gone]; P = [(b, p) for b, p in P if not any(r.contains(p.centroid) for r in rings)]
    for l in d["landmarks"]:
        own = [b["base"] for b in B if b["id"] in l["skip"]]; y = min(own) if own else l["y"]
        out.append(dict(kind=l["kind"], x=l["at"][0], y=round(y, 2), z=l["at"][1], yaw=l["yaw"], scale=1.0))
        if P and os.path.exists(os.path.join(ROOT, "cache/venue/build/landmarks", l["kind"] + "_1.bin")):
            g = plan(l["kind"], l)
            for b, p in P:
                a = p.intersection(g).area if p.is_valid else 0
                if a > .5: bad.append(a); print("%s stands %.1f m2 in house %s" % (l["kind"], a, b["id"]))
    w = os.path.join(ROOT, "cache/worlds", slug)
    if not os.path.isdir(w): print("no world to set them down in:", w); return 1
    json.dump(dict(schema="p992.landmarks_placed/1", landmarks=out), open(os.path.join(w, "landmarks.json"), "w"), indent=1); print(len(out), "landmarks set down in", slug, "" if B else "(floor heights from place.json: no buildings.json here)")
    return 1 if any(a > 5 for a in bad) else 0


if __name__ == "__main__": sys.exit(main(sys.argv[1]))
