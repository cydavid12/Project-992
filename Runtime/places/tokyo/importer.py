"""Tokyo's geodata for the city factory: PLATEAU buildings, GSI terrain and OpenStreetMap through World/geo_fetch.py, brought into the form that wg_net and wg_buildings expect."""
import json
import os
import shutil


def run(D):
    import geo
    import geo_places as P
    src, dst = (os.path.join(geo.CACHE, s) for s in ("tokyo", D["geo_slug"]))
    if not os.path.exists(os.path.join(src, "place.npz")):
        P.tokyo("tokyo")
    d = json.load(open(os.path.join(src, "place.json")))
    keep = []
    for i, b in enumerate(d["buildings"]):
        if not b.get("rings") or not b["rings"][0]:
            continue
        b = {"has_parts": False, "part_of": None, "min_height": 0.0, "floors": None, "name": None, **b}
        b["id"] = str(b.get("id") or b.get("mesh") or i)
        m = b.get("measured_height") or 0                       # surveyed height of the roof; the model's top also counts signs and masts
        if 2.5 < m < b["height"]:
            b["height"] = .5 * (m + b["height"])
        b["floors"] = int(float(b["floors"])) if b["floors"] else None
        b["height_from"] = "height"
        keep.append(b)
    d["buildings"] = keep
    d["slug"] = D["geo_slug"]
    os.makedirs(dst, exist_ok=True)
    json.dump(d, open(os.path.join(dst, "place.json"), "w"))
    if not os.path.exists(os.path.join(dst, "place.npz")):
        shutil.copy(os.path.join(src, "place.npz"), dst)
