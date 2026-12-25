"""Dubai's geodata for the city factory: Overture and OpenStreetMap on a modelled flat ground, through World/geo_fetch.py."""
import json
import os

import numpy as np


def run(D):
    import geo
    import geo_places as P
    src, dst = (os.path.join(geo.CACHE, s) for s in ("dubai", D["geo_slug"]))
    if not os.path.exists(os.path.join(src, "place.npz")):
        P.dubai("dubai")
    d = json.load(open(os.path.join(src, "place.json")))
    # the 30 m surface model puts the road below the sea: the coastal plain here is flat, about 4 m, so take it as that and dig only the canal
    from shapely.geometry import LineString
    canal = [LineString(l["xy"]).buffer(45) for l in d["lines"] if l["tags"].get("waterway") == "canal" and len(l["xy"]) > 20]
    z = dict(np.load(os.path.join(src, "place.npz")))
    i = 0
    import shapely
    while f"t{i}_z" in z:
        x0, y0, st = z[f"t{i}_m"].tolist()
        t = z[f"t{i}_z"]
        X, Y = np.meshgrid(x0 + st * np.arange(t.shape[1]), y0 + st * np.arange(t.shape[0]))
        h = 4.0 + .35 * np.sin(X / 210) * np.cos(Y / 170)
        for c in canal:
            h = np.where(shapely.contains_xy(c.buffer(-8), X, Y), 1.2, h)
        z[f"t{i}_z"] = h.astype(np.float32)
        i += 1
    for c in canal:
        d["water"].append({"id": "canal", "tags": {"natural": "water", "name": "Dubai Water Canal"}, "rings": [np.asarray(c.exterior.coords).round(2).tolist()]})
    for b in d["buildings"]:
        b["ground"] = [4.0, 4.0]
    d["slug"] = D["geo_slug"]
    os.makedirs(dst, exist_ok=True)
    json.dump(d, open(os.path.join(dst, "place.json"), "w"))
    np.savez(os.path.join(dst, "place.npz"), **z)
