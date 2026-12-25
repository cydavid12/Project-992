#!/usr/bin/env python3
"""Terraces of a place -> <world folder>/terraces.json, from the fronts (cache/facades/<slug>/*.json, field "terrace") and worldgen's own houses (cache/worldgen/<slug>/tiles/rec_*.json, field "cafes").
  python3 Runtime/cafes/collect.py miami [world folder, default cache/worlds/<slug>]"""
import glob, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place


def collect(slug, root=ROOT):
    H = []
    for f in sorted(glob.glob(os.path.join(root, "cache/facades", slug, "*.json"))):
        d = json.load(open(f))
        if d.get("terrace"): H.append({"id": d["id"], "at": [round(v, 3) for v in d["origin"]], "items": d["terrace"]})
    for f in sorted(glob.glob(os.path.join(root, "cache/worldgen", slug, "tiles/rec_*.json"))):
        for key, places in sorted(json.load(open(f)).get("cafes", {}).items()):
            h = place.simple(places, key)
            if h and h["items"]: H.append(h)
    return {"schema": "p992.terraces/1", "houses": H}


if __name__ == "__main__":
    slug = sys.argv[1]; out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "cache/worlds", slug); d = collect(slug)
    json.dump(d, open(os.path.join(out, "terraces.json"), "w"), separators=(",", ":"))
    n = {}
    for h in d["houses"]:
        for r in h["items"]: n[r[0]] = n.get(r[0], 0) + 1
    print("terraces: %d houses, %d things: %s" % (len(d["houses"]), sum(n.values()), ", ".join("%s %d" % q for q in sorted(n.items()))))
