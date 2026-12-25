"""One fetcher per real place. Run through geo_fetch.py; results are read with geo.py."""
import concurrent.futures as cf
import hashlib
import io
import math
import os
import zipfile

import numpy as np

import geo_fetch as G


def place(slug):
    p = G.SRC["places"][slug]
    return p, G.Frame(*p["origin"])


def unzip(key, suffix):
    """Extract the single member with this suffix next to the archive; returns its path."""
    src = G.get(key)
    out = src + suffix
    if not os.path.exists(out):
        with zipfile.ZipFile(src) as z:
            n = [x for x in z.namelist() if x.lower().endswith(suffix)]
            assert len(n) == 1, n
            with open(out + ".part", "wb") as f:
                f.write(z.read(n[0]))
        os.replace(out + ".part", out)
    return out


def route_of(p, fr, roads, terrain, pred, smooth_xy=4.0, smooth_z=35.0, zfun=None):
    """Drive line every 5 m with height; offset of the driven lane is left to the scene."""
    pts = [fr.xy(lo, la) for la, lo in [p["start"], *p.get("via", []), p["end"]]]
    xy, ids = [], []
    for a, b in zip(pts, pts[1:]):
        q, i = G.chain(roads, pred, a, b)
        xy = q if not len(xy) else np.r_[xy, q[1:]]
        ids += [k for k in i if k not in ids]
    xy = G.resample(xy, 5.0, smooth_xy)
    z = zfun(xy) if zfun else G.sample(terrain, xy)
    from scipy.ndimage import gaussian_filter1d
    if p.get("max_grade"):
        z = graded(z, 5.0, p["max_grade"])
    zs = gaussian_filter1d(z, smooth_z / 5.0, mode="nearest") if smooth_z else z
    L = float(np.hypot(*np.diff(xy, axis=0).T).sum())
    return {"xyz": np.c_[xy, zs].round(3).tolist(), "step": 5.0, "length": L, "osm_ways": ids, "direction": p["direction"], "traffic_side": p["traffic_side"],
            "start": p["start"], "end": p["end"], "height_note": p.get("height_note", "terrain model smoothed along the road")}


def graded(z, step, g, bend=0.0012):
    """Road profile closest to the terrain (least absolute difference) with limited steepness and vertical curvature."""
    from scipy.optimize import linprog
    from scipy.sparse import bmat, diags, eye
    n = len(z)
    D = diags([-np.ones(n - 1), np.ones(n - 1)], [0, 1], shape=(n - 1, n)) / step
    C = diags([np.ones(n - 2), -2 * np.ones(n - 2), np.ones(n - 2)], [0, 1, 2], shape=(n - 2, n)) / step ** 2
    I = eye(n)
    A = bmat([[I, -I], [-I, -I], [D, None], [-D, None], [C, None], [-C, None]])
    b = np.r_[z, -z, np.full(2 * (n - 1), g), np.full(2 * (n - 2), bend)]
    r = linprog(np.r_[np.zeros(n), np.ones(n)], A_ub=A.tocsr(), b_ub=b, bounds=[(None, None)] * (2 * n), method="highs")
    assert r.success, r.message
    return r.x[:n]


def fill_heights(buildings, default):
    """Give every building a height; height_from says 'estimate' when no source knows it."""
    for b in buildings:
        if not b["height"]:
            b["height"], b["height_from"] = default(b), "estimate"
    return buildings


def water_of(areas):
    """Inland and mapped water areas (the open sea comes from the terrain: see geo.Place.sea)."""
    return [a for a in areas if a["tags"].get("natural") == "water" or "water" in a["tags"] or a["tags"].get("waterway") in ("riverbank", "dock")]


# ---------------------------------------------------------------- Amalfi Coast
def amalfi():
    p, fr = place("amalfi")
    tif = unzip("tinitaly", ".tif")
    box = (-2800, -1100, 1200, 2000)
    near = G.grid(fr, [tif], box, 5, nodata_to=0, order=3, clamp_nodata=(-50, 4000))
    far = G.grid(fr, [tif], (-8000, -5000, 6000, 8000), 25, nodata_to=0, clamp_nodata=(-50, 4000))
    nodes, ways, areas = G.osm(G.get("osm_campania"), fr, box)
    roads = G.roads_from(ways)
    b = G.buildings_overture(fr, box, near)

    def h(x):      # two storeys for houses; small sheds one storey. Marked 'estimate'.
        a = np.array(x["rings"][0]); area = abs(np.dot(a[:, 0], np.roll(a[:, 1], 1)) - np.dot(a[:, 1], np.roll(a[:, 0], 1))) / 2
        return 3.2 if area < 35 else 6.4
    fill_heights(b, h)
    # the footprint-model heights are too low for a hill town (median 3 m): treat them as a lower bound
    for x in b:
        if x["height_from"] == "height" and x["source"] and x["height"] < h(x):
            x["height_model"], x["height"], x["height_from"] = x["height"], h(x), "estimate"
    r = route_of(p, fr, roads, near, lambda q: q["ref"] == "SS163")
    lines, ar, pts = G.split(nodes, ways, areas)
    G.write("amalfi", fr, r, [near, far], b, roads, water_of(areas), lines, ar, pts, extra={"sea_level": 0.0})


# ---------------------------------------------------------------- Tokyo
def gsi_grid(fr, box, step, layer="dem5a_png", z=15):
    """Elevation tiles of the Geospatial Information Authority of Japan resampled to a local grid."""
    from PIL import Image
    lo0, la0, lo1, la1 = fr.bbox(box, 60)
    n = 2 ** z
    tx = lambda lo: (np.asarray(lo) + 180) / 360 * n
    ty = lambda la: (1 - np.arcsinh(np.tan(np.radians(la))) / math.pi) / 2 * n
    i0, i1, j0, j1 = int(tx(lo0)), int(tx(lo1)), int(ty(la1)), int(ty(la0))
    big = np.full(((j1 - j0 + 1) * 256, (i1 - i0 + 1) * 256), np.nan)

    def one(ij):
        f = os.path.join(G.DL, f"gsi_{layer}_{z}_{ij[0]}_{ij[1]}.png")
        if not os.path.exists(f):
            with G._open(f"https://cyberjapandata.gsi.go.jp/xyz/{layer}/{z}/{ij[0]}/{ij[1]}.png") as r:
                open(f, "wb").write(r.read())
        a = np.asarray(Image.open(f).convert("RGB")).astype(np.int64)
        v = a[..., 0] * 65536 + a[..., 1] * 256 + a[..., 2]
        return ij, np.where(v == 2 ** 23, np.nan, np.where(v > 2 ** 23, v - 2 ** 24, v) * 0.01), hashlib.sha256(open(f, "rb").read()).hexdigest()
    os.makedirs(G.DL, exist_ok=True)
    sums = []
    with cf.ThreadPoolExecutor(4) as ex:
        for (i, j), a, s in ex.map(one, [(i, j) for i in range(i0, i1 + 1) for j in range(j0, j1 + 1)]):
            big[(j - j0) * 256:(j - j0 + 1) * 256, (i - i0) * 256:(i - i0 + 1) * 256] = a
            sums.append(s)
    from scipy.ndimage import distance_transform_edt, map_coordinates
    bad = ~np.isfinite(big)
    if bad.any():
        k = distance_transform_edt(bad, return_distances=False, return_indices=True)
        big = big[tuple(k)]
    nx, ny = int(round((box[2] - box[0]) / step)) + 1, int(round((box[3] - box[1]) / step)) + 1
    ll = fr.lonlat(np.stack(np.meshgrid(box[0] + step * np.arange(nx), box[1] + step * np.arange(ny)), -1))
    zz = map_coordinates(big, [(ty(ll[..., 1]) - j0) * 256 - .5, (tx(ll[..., 0]) - i0) * 256 - .5], order=1, mode="nearest")
    return {"x0": box[0], "y0": box[1], "step": step, "z": zz.astype(np.float32)}, hashlib.sha256("".join(sums).encode()).hexdigest()


def tokyo():
    p, fr = place("tokyo")
    box = (-2500, -1000, 700, 1300)
    terr, tsum = gsi_grid(fr, box, 5)
    nodes, ways, areas = G.osm(G.get("osm_tokyo"), fr, box)
    roads = G.roads_from(ways)
    r = route_of(p, fr, roads, terr, lambda q: q["kind"] in ("primary", "secondary", "trunk"), smooth_z=15.0)
    R = np.array(r["xyz"])[:, :2]
    jobs = [k for k in G.SRC["files"] if k.startswith("plateau_")]
    with cf.ThreadPoolExecutor(4) as ex:
        paths = dict(zip(jobs, ex.map(G.get, jobs)))
    args = [(k, v, (fr.lat, fr.lon), R.tolist()) for k, v in paths.items()]
    B, meshes, fn = [], {}, {}
    acc = {}
    with cf.ProcessPoolExecutor(4) as ex:
        for kind, got in ex.map(_plateau, args):
            for item in got:
                if kind == "bldg":
                    info, foot, a = item
                    i = len(B)
                    d = info.pop("d")
                    B.append({**info, "kind": info["usage"], "rings": foot[0] if foot else None, "ground": [info["z0"], info["z0"]], "height_from": "measured",
                              "height": info["z1"] - info["z0"], "measured_height": info["height"], "mesh": f"b{i}", "distance": round(d, 1)})
                    meshes[f"b{i}"] = a
                else:
                    acc.setdefault(f"{kind}_{item[0]}_{item[1]}_lod{item[2]}", []).append(item[3])
    flat = [k for k in acc if k.startswith("tran") and k.endswith("lod2")]      # level 2 roads are stored without height: lay them on the terrain
    for k in flat:
        acc[k] = [(np.c_[v[:, :2], G.sample(terr, v[:, :2])].astype(np.float32), f, c) for v, f, c in acc[k]]
    from scipy.spatial import cKDTree
    rv = np.concatenate([v for k, q in acc.items() if k.startswith("tran_TrafficArea_1") and k.endswith("lod3") for v, _, _ in q])
    X = np.array(r["xyz"])
    d, i = cKDTree(rv[:, :2]).query(X[:, :2], k=4)
    z = np.where(d[:, 0] < 12, np.median(rv[i, 2], 1), X[:, 2])
    from scipy.ndimage import gaussian_filter1d, median_filter
    X[:, 2] = gaussian_filter1d(median_filter(z, 7, mode="nearest"), 2.0, mode="nearest")
    r["xyz"] = X.round(3).tolist()
    for k, parts in acc.items():
        n = np.cumsum([0] + [len(v) for v, _, _ in parts])
        meshes[k] = np.concatenate([v for v, _, _ in parts]), np.concatenate([f + o for (_, f, _), o in zip(parts, n)]), \
            np.concatenate([np.full(len(f), i) for i, (_, f, _) in enumerate(parts)])     # code = object number
    lines, ar, pts = G.split(nodes, ways, areas)
    G.write("tokyo", fr, r, [terr], B, roads, water_of(areas), lines, ar, pts, meshes, extra={"terrain_tiles_sha256": tsum, "lane_offset": -1.6})


def _plateau(a):
    """Worker: one CityGML file. Buildings within 700 m in full detail, farther ones as blocks if tall."""
    import geo_gml as M
    key, path, org, R = a
    fr, R = G.Frame(*org), np.array(R)
    dist = lambda x, y: float(np.hypot(R[:, 0] - x, R[:, 1] - y).min())
    kind = key.split("_")[1]
    if kind == "bldg":
        out = []
        for info, foot, m in M.buildings(path, fr, lambda x, y, h: (2 if (d := dist(x, y)) < 350 or h > 60 else 1 if d < 650 or h > 25 else 0)):
            info["d"] = dist(*m[0][0, :2])
            out.append((info, [[r.round(2).tolist() for r in rs] for rs in foot], (m[0].astype(np.float32), m[1], m[2])))
        return kind, out
    kinds = {"tran": ("Road",), "frn": ("CityFurniture",), "veg": ("SolitaryVegetationObject", "PlantCover"), "brid": ("Bridge",)}[kind]
    keep = lambda x, y: dist(x, y) < (400 if kind == "tran" else 700)
    return kind, [(k, f, l, (m[0].astype(np.float32), m[1], m[2])) for k, f, l, m in M.things(path, fr, kinds, keep, 1 if kind != "tran" else 2)]


FETCH = {"amalfi": amalfi, "tokyo": tokyo}
