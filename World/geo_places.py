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
    """Settings and local frame of 'tokyo' (first stretch) or 'tokyo:7' (chapter 7 of the long drive)."""
    base, _, ch = slug.partition(":")
    p = dict(G.SRC["places"][base])
    if ch:
        c = G.SRC["tours"][base]["chapters"][int(ch) - 1]
        p.update(origin=c["start"], start=c["start"], via=c["via"], end=c["end"], direction=c["direction"], chapter=c)
    return p, G.Frame(*p["origin"])


def area(p, fr, box, margin):
    """The place's own box for the first stretch; for a chapter the box of its route plus a margin in metres."""
    if "chapter" not in p:
        return box
    q = fr.xy(*np.array([p["start"], *p["via"], p["end"]])[:, ::-1].T)
    lo, hi = q.min(0) - margin, q.max(0) + margin
    return tuple(float(v) for v in (*np.floor(lo / 100) * 100, *np.ceil(hi / 100) * 100))


def drivable(p, pred):
    from geo_route import KIND
    return (lambda r: r["kind"] in KIND) if "chapter" in p else pred


def fetched(name, url):
    """Download chosen at run time (no checksum known in advance)."""
    if name not in G.SRC["files"]:
        G.SRC["files"][name] = {"url": url, "as": name}
    return G.get(name)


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
        q, i = G.chain(roads, drivable(p, pred), a, b, 2.0 if "chapter" in p else 35.0)
        xy = q if not len(xy) else np.r_[xy, q[1:]]
        ids += [k for k in i if k not in ids]
    xy = G.resample(xy, 5.0, smooth_xy)
    z = zfun(xy) if zfun else G.sample(terrain, xy)
    from scipy.ndimage import gaussian_filter1d
    # on bridges the terrain model shows the water or the valley: carry the height straight across
    on = np.zeros(len(xy), bool)
    for r in roads:
        if r["bridge"] and r["id"] in ids:
            q = G.resample(r["xy"], 2.0) if len(r["xy"]) > 1 else np.array(r["xy"])
            on |= np.hypot(xy[:, None, 0] - q[None, :, 0], xy[:, None, 1] - q[None, :, 1]).min(1) < 5
    if on.any() and not zfun:
        k = np.arange(len(z))
        z = np.where(on, np.interp(k, k[~on], z[~on]), z)
    if p.get("max_grade"):
        z = graded(z, 5.0, p["max_grade"])
    zs = gaussian_filter1d(z, smooth_z / 5.0, mode="nearest") if smooth_z else z
    L = float(np.hypot(*np.diff(xy, axis=0).T).sum())
    return {"xyz": np.c_[xy, zs].round(3).tolist(), "step": 5.0, "bridge": on.tolist(), "length": L, "osm_ways": ids, "direction": p["direction"], "traffic_side": p["traffic_side"],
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
def amalfi(slug="amalfi"):
    p, fr = place(slug)
    tif = unzip("tinitaly", ".tif")
    box = area(p, fr, (-2800, -1100, 1200, 2000), 1200)
    near = G.grid(fr, [tif], box, 5, nodata_to=0, order=3, clamp_nodata=(-50, 4000))
    far = G.grid(fr, [tif], area(p, fr, (-8000, -5000, 6000, 8000), 7000), 25, nodata_to=0, clamp_nodata=(-50, 4000))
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
    G.write(slug, fr, r, [near, far], b, roads, water_of(areas), lines, ar, pts, extra={"sea_level": 0.0})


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


def plateau_files(fr, box):
    """City model files of every map square (1 km) that the box touches: name -> path."""
    lo0, la0, lo1, la1 = fr.bbox(box)
    sq = lambda la, lo: (int(la * 120), int((lo - 100) * 80))
    (i0, j0), (i1, j1) = sq(la0, lo0), sq(la1, lo1)
    todo = {}
    for i in range(i0, i1 + 1):
        for j in range(j0, j1 + 1):
            m = f"{i // 80}{j // 80}{i % 80 // 10}{j % 80 // 10}{i % 10}{j % 10}"
            d = G.json.load(G._open(f"https://api.plateauview.mlit.go.jp/datacatalog/citygml/m:{m}"))
            for c in d.get("cities", []):
                for k in ("bldg", "tran", "frn", "veg", "brid"):
                    for x in c["files"].get(k, []):
                        if x["code"] == m:
                            todo[f"plateau_{k}_{m}_{c['cityCode']}.gml"] = x["url"]
    with cf.ThreadPoolExecutor(6) as ex:
        return dict(zip(todo, ex.map(lambda k: fetched(k, todo[k]), todo)))


def tokyo(slug="tokyo"):
    p, fr = place(slug)
    box = area(p, fr, (-2500, -1000, 700, 1300), 800)
    terr, tsum = gsi_grid(fr, box, 5)
    nodes, ways, areas = G.osm(G.get("osm_tokyo"), fr, box)
    roads = G.roads_from(ways)
    r = route_of(p, fr, roads, terr, lambda q: q["kind"] in ("primary", "secondary", "trunk"), smooth_z=15.0)
    R = np.array(r["xyz"])[:, :2]
    if "chapter" in p:
        paths = plateau_files(fr, area(p, fr, None, 350))
    else:
        jobs = [k for k in G.SRC["files"] if k.startswith("plateau_")]
        with cf.ThreadPoolExecutor(4) as ex:
            paths = dict(zip(jobs, ex.map(G.get, jobs)))
    args = [(k, v, (fr.lat, fr.lon), R.tolist()) for k, v in paths.items()]
    B, meshes, seen = [], {}, set()
    acc = {}
    with cf.ProcessPoolExecutor(4) as ex:
        for kind, got in ex.map(_plateau, args):
            for item in got:
                if kind == "bldg":
                    info, foot, a = item
                    key = (*np.round(a[0].mean(0)).tolist(), len(a[1]))      # wards share map squares: keep each building once
                    if key in seen:
                        continue
                    seen.add(key)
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
    G.write(slug, fr, r, [terr], B, roads, water_of(areas), lines, ar, pts, meshes, extra={"terrain_tiles_sha256": tsum, "lane_offset": -1.6})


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


# ---------------------------------------------------------------- the other places share one recipe
def overture_roads(fr, box):
    """Roads from Overture in the same form as roads_from (used where no OpenStreetMap extract is served; no lane counts)."""
    from shapely import from_wkb
    out = []
    for r in G.overture("transportation", "segment", fr.bbox(box), ["names", "class", "subtype", "road_surface", "road_flags", "routes", "speed_limits", "access_restrictions", "sources"]):
        g = from_wkb(r["geometry"])
        if r["subtype"] != "road" or g.geom_type != "LineString":
            continue
        fl = {v for f in r["road_flags"] or [] for v in f["values"]}
        ow = 0
        for a in r["access_restrictions"] or []:
            if a["access_type"] == "denied" and (a.get("when") or {}).get("heading") and not (a["when"].get("mode") or a["when"].get("using")):
                ow = 1 if a["when"]["heading"] == "backward" else -1
        sp = next((f"{x['max_speed']['value']} {x['max_speed']['unit']}" for x in r["speed_limits"] or [] if x.get("max_speed")), None)
        n = (r["names"] or {}).get("primary")
        out.append({"id": r["id"], "kind": r["class"], "name": n, "name_local": n, "ref": next((x["ref"] for x in r["routes"] or [] if x.get("ref")), None),
                    "xy": fr.xy(*np.array(g.coords)[:, :2].T).round(2).tolist(), "lanes": None, "lanes_forward": None, "lanes_backward": None, "lanes_guess": 1 if ow else 2,
                    "oneway": ow, "width": None, "surface": (r["road_surface"] or [{}])[0].get("value"), "maxspeed": sp, "bridge": "is_bridge" in fl,
                    "tunnel": "is_tunnel" in fl, "layer": 0, "turn_lanes": None, "sidewalk": None, "lit": None})
    return out


def overture_things(fr, box):
    lines, areas, pts = [], [], []
    from shapely import from_wkb
    for typ in ("water", "land", "land_use", "infrastructure"):
        for r in G.overture("base", typ, fr.bbox(box), ["names", "class", "subtype", "source_tags"]):
            g = from_wkb(r["geometry"])
            t = {**dict(r["source_tags"] or []), "overture": typ, "class": r["class"], "subtype": r["subtype"]}
            if (r["names"] or {}).get("primary"):
                t["name"] = r["names"]["primary"]
            if typ == "water" and g.geom_type.endswith("Polygon") and r["subtype"] != "ocean":
                t["natural"] = "water"
            if g.geom_type == "Point":
                pts.append({"id": r["id"], "tags": t, "xy": fr.xy(g.x, g.y).tolist()})
            elif g.geom_type.endswith("LineString"):
                for l in getattr(g, "geoms", [g]):
                    lines.append({"id": r["id"], "tags": t, "xy": fr.xy(*np.array(l.coords)[:, :2].T).round(2).tolist()})
            elif r["subtype"] != "ocean":
                areas += [{"id": r["id"], "tags": t, "rings": q} for q in G.polygons(g, fr)]
    return lines, areas, pts


def simple(slug, near, near_step, near_files, far, far_step, far_files, osm_key, pred, est, fill=0, sea=0.0, extra=None, smooth_z=20.0, box=None, ground=0):
    p, fr = place(slug)
    if "chapter" in p:
        near = area(p, fr, None, 700 if near_step < 5 else 2500)
        far = area(p, fr, None, 9000) if far_files else None
        box = area(p, fr, None, 1500)
    if callable(near_files):
        near_files = near_files(fr, near)
    if callable(far_files):
        far_files = far_files(fr, far)
    path = lambda k: k if k.startswith("/") else G.get(k)
    t0 = G.grid(fr, [path(k) for k in near_files], near, near_step, nodata_to=np.nan if far_files else fill, clamp_nodata=(-60, 5000))
    if ground:                                    # surface model of a flat city: take the lowest value around, then smooth, to remove towers
        from scipy.ndimage import gaussian_filter, minimum_filter
        n = int(ground / near_step)
        t0["z"] = gaussian_filter(minimum_filter(t0["z"], 2 * n + 1), n).astype(np.float32)
    grids = [t0]
    if far_files:
        t1 = G.grid(fr, [path(k) for k in far_files], far, far_step, nodata_to=fill, clamp_nodata=(-60, 5000))
        xy = np.stack(np.meshgrid(t0["x0"] + near_step * np.arange(t0["z"].shape[1]), t0["y0"] + near_step * np.arange(t0["z"].shape[0])), -1)
        t0["z"] = np.where(np.isfinite(t0["z"]), t0["z"], G.sample(t1, xy)).astype(np.float32)
        grids.append(t1)
    box = box or near
    pred = drivable(p, pred)
    with cf.ThreadPoolExecutor(2) as ex:
        fb = ex.submit(G.buildings_overture, fr, box, grids[-1])
        if osm_key:
            nodes, ways, areas = G.osm(G.get(osm_key), fr, box)
            roads = G.roads_from(ways)
            lines, ar, pts = G.split(nodes, ways, areas)
        else:
            roads = overture_roads(fr, box)
            lines, ar, pts = overture_things(fr, box)
        b = fill_heights(fb.result(), est)
    for x in b:                                   # ground under each building from the finest terrain
        z = G.sample(t0, np.array(x["rings"][0]))
        x["ground"] = [float(z.min()), float(z.max())]
    r = route_of(p, fr, roads, t0, pred, smooth_z=smooth_z)
    e = {"half_width": 3.5, "lane_offset": 1.75, **(extra or {})}
    if sea is not None:
        e["sea_level"] = sea
    G.write(slug, fr, r, grids, b, roads, water_of(ar), lines, ar, pts, extra=e)


def dubai(slug="dubai"):
    simple(slug, (-3000, -2500, 4500, 5500), 20, ["cop_dubai"], None, None, None, "osm_uae", lambda r: "Sheikh Zayed Road (north)" in (r["name"] or ""), lambda b: 9.0,
           sea=None, extra={"half_width": 10.0, "lane_offset": 0.0, "terrain_note": "ground modelled: lowest values of a 30 m surface model, smoothed over 160 m"}, smooth_z=60.0, ground=160)


def miami_tiles(fr, box):
    """1 km map numbers of the 10 km USGS tiles the box touches (UTM 17)."""
    T = fr.T.from_crs(fr.crs, 26917, always_xy=True)
    x, y = T.transform([box[0], box[2]], [box[1], box[3]])
    names = [f"x{i}y{j + 1}" for i in range(int(x[0] // 1e4), int(x[1] // 1e4) + 1) for j in range(int(y[0] // 1e4), int(y[1] // 1e4) + 1)]
    return [k for k in ("usgs_miami" if n == "x58y286" else "usgs_" + n for n in names) if k in G.SRC["files"]]


def miami(slug="miami"):
    simple(slug, (-2600, -900, 700, 1500), 2, miami_tiles, (-6000, -4000, 4000, 4000), 30, ["cop_miami"], "osm_miami",
           lambda r: r["kind"] in ("motorway", "trunk", "primary", "motorway_link"), lambda b: 7.0, extra={"half_width": 6.5, "lane_offset": 0.0}, box=(-4500, -2500, 1500, 2500))


def miami_ocean():
    simple("miami-ocean", (-1100, -2000, 600, 500), 2, ["usgs_miami"], None, None, None, "osm_miami", lambda r: r["name"] == "Ocean Drive", lambda b: 10.0,
           extra={"half_width": 5.0, "lane_offset": 0.0})


def norway_dtm(fr, box, step, key):
    x, y = fr.T.from_crs(fr.crs, 25833, always_xy=True).transform([box[0], box[2], box[0], box[2]], [box[1], box[1], box[3], box[3]])
    x0, y0, x1, y1 = (int(f(v) // 100 * 100 + d) for f, v, d in ((min, x, -100), (min, y, -100), (max, x, 200), (max, y, 200)))
    out = []
    n = 2000 * step                                  # the service gives at most about 2000 pixels a side
    for i in range(x0, x1, n):
        for j in range(y0, y1, n):
            a, b = min(i + n, x1), min(j + n, y1)
            out.append(fetched(f"nhm_{step}m_{i}_{j}_{a}_{b}.tif", G.SRC["files"][key]["url"].split("bbox=")[0] + f"bbox={i},{j},{a},{b}&width={(a - i) // step}&height={(b - j) // step}"))
    return out


def norway_near(fr, box):
    return ["nhm_near"] if box == (-1950, -1500, 1200, 1900) else norway_dtm(fr, box, 2, "nhm_near")


def norway_far(fr, box):
    return ["nhm_far"] if box == (-13000, -13000, 12000, 13000) else norway_dtm(fr, box, 20, "nhm_far")


def norway(slug="norway"):
    simple(slug, (-1950, -1500, 1200, 1900), 2, norway_near, (-13000, -13000, 12000, 13000), 20, norway_far, "osm_nordland", lambda r: r["ref"] == "E 10", lambda b: 5.5)


def iceland(slug="iceland"):
    d = "/vsicurl/https://ftp.lmi.is/gisdata/raster/IslandsDEMv1.0_10x10m_isn2016_zmasl.tif"
    simple(slug, (-5000, -3500, 2500, 4500), 10, [d], (-16000, -8000, 12000, 32000), 60, [d], None, lambda r: r["kind"] in ("trunk", "primary"), lambda b: 5.0,
           box=(-4500, -3000, 2000, 3000))


def alti(fr, box):
    """swissALTI3D 2 m tiles (1 km squares) under the box, newest year of each."""
    lo0, la0, lo1, la1 = fr.bbox(box)
    url, best = f"https://data.geo.admin.ch/api/stac/v0.9/collections/ch.swisstopo.swissalti3d/items?bbox={lo0:.5f},{la0:.5f},{lo1:.5f},{la1:.5f}&limit=100", {}
    while url:
        d = G.json.load(G._open(url))
        for f in d["features"]:
            y, t = f["id"].split("_")[1:3]
            if t not in best or y > best[t][0]:
                best[t] = (y, next(a["href"] for a in f["assets"].values() if "_2_2056" in a["href"] and a["href"].endswith(".tif")))
        url = next((l["href"] for l in d.get("links", []) if l["rel"] == "next"), None)
    with cf.ThreadPoolExecutor(6) as ex:
        return list(ex.map(lambda t: fetched("alti_" + t, best[t][1]), best))


def swiss(slug="swiss-alps"):
    simple(slug, (-2000, -2700, 1900, 900), 3, alti, (-15000, -15000, 15000, 15000), 30, ["cop_grimsel"], "osm_bern",
           lambda r: r["ref"] == "6", lambda b: 6.0, sea=None)


FETCH = {"amalfi": amalfi, "tokyo": tokyo, "dubai": dubai, "miami": miami, "miami-ocean": miami_ocean, "norway": norway, "iceland": iceland, "swiss-alps": swiss}
