"""Tokyo's geodata for the city factory: PLATEAU buildings, GSI terrain and OpenStreetMap through World/geo_fetch.py, brought into the form that wg_net and wg_buildings expect."""
import json
import os
import shutil

import numpy as np
import shapely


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
        if b["floors"] and not (b["floors"] < 90 and 2.4 < b["height"] / b["floors"] < 8):          # 9999 = unknown in PLATEAU
            b["floors"] = None
        b["height_from"] = "height"
        keep.append(b)
    d["buildings"] = keep
    z = np.load(os.path.join(src, "place.npz"))
    k = "m_veg_SolitaryVegetationObject_None_lod3_"
    if k + "v" in z.files:                                       # single trees of the city model, at their surveyed places
        v, f, c = z[k + "v"], z[k + "f"], z[k + "c"]
        for i in np.unique(c):
            q = v[np.unique(f[c == i])]
            low = q[q[:, 2] < q[:, 2].min() + .5][:, :2].mean(0)
            d["points"].append({"id": f"plateau-tree-{i}", "tags": {"natural": "tree", "height": round(float(np.ptp(q[:, 2])), 1)}, "xy": low.round(2).tolist()})
    def ground(*kinds):                                          # surveyed road surfaces (level of detail 3) as rings
        T = [z[f"m_tran_{q}_lod3_v"][z[f"m_tran_{q}_lod3_f"]][:, :, :2].astype(float) for q in kinds]
        T = np.concatenate(T)
        g = shapely.polygons(np.concatenate([T, T[:, :1]], 1))
        g = shapely.make_valid(g[shapely.area(g) > 1e-5])
        g = shapely.union_all(g, grid_size=.005).buffer(.06, join_style=2).buffer(-.06, join_style=2).simplify(.02)
        return [[np.asarray(r.coords).round(3).tolist() for r in (p.exterior, *p.interiors)] for p in getattr(g, "geoms", [g]) if p.area > .5]
    d["survey"] = {"road": ground("TrafficArea_1000", "TrafficArea_1020"), "walk": ground("TrafficArea_2000"), "island": ground("AuxiliaryTrafficArea_3000")}
    d["slug"] = D["geo_slug"]
    os.makedirs(dst, exist_ok=True)
    json.dump(d, open(os.path.join(dst, "place.json"), "w"))
    if not os.path.exists(os.path.join(dst, "place.npz")):
        shutil.copy(os.path.join(src, "place.npz"), dst)
