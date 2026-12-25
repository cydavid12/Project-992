"""Coordinates of the real street. Avenue frame in metres: Y = south along Seventh Avenue, X = west (right of travel), origin = centre of the 42nd Street crossing."""
import json, math, os
import xml.etree.ElementTree as ET
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
GEO = os.path.normpath(os.path.join(HERE, "..", "..", "cache", "new-york", "geo"))
LAT0, LON0 = 40.7580, -73.9855
KY, KX = 111132.95 - 559.85 * math.cos(2 * math.radians(LAT0)), 111412.84 * math.cos(math.radians(LAT0)) - 93.5 * math.cos(3 * math.radians(LAT0))
load = lambda n: json.load(open(f"{GEO}/{n}.json"))
raw = lambda lon, lat: np.stack([(np.asarray(lon, float) - LON0) * KX, (np.asarray(lat, float) - LAT0) * KY], -1)


def lines(g):
    t, c = g["type"], g["coordinates"]
    return [c] if t == "LineString" else c if t in ("MultiLineString", "Polygon") else [r for p in c for r in p] if t == "MultiPolygon" else [[c]]


class Frame:
    def __init__(self):
        seg = [np.array(l) for r in load("centerline") if r.get("full_street_name", r.get("stname_label", "")).upper().replace("SEVENTH", "7") in ("7 AVE", "7 AV", "7TH AVE") for l in lines(r["the_geom"])]
        P = np.concatenate([raw(l[:, 0], l[:, 1]) for l in seg]); self.n7 = len(seg)
        c = P.mean(0); d = np.linalg.svd(P - c)[2][0]; d = d if d[1] < 0 else -d       # southwards
        self.d, self.r, self.c = d, np.array([d[1], -d[0]]), c; self.o = 0.
        h = load("hydrants"); A = np.array([[float(q["point_x"]), float(q["point_y"]), 1.] for q in h]); B = np.array([raw(*q["the_geom"]["coordinates"]) for q in h])
        self.ft, res, *_ = np.linalg.lstsq(A, B, rcond=None); self.fit = float(np.abs(A @ self.ft - B).max())

    def __call__(self, lon, lat):
        return self.local(raw(lon, lat))

    def local(self, p):
        q = np.asarray(p) - self.c
        return np.stack([q @ self.r, q @ self.d - self.o], -1)

    def feet(self, x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        return self.local(np.stack([x, y, np.ones_like(x)], -1) @ self.ft)


def osm():
    r = ET.parse(f"{GEO}/osm.xml").getroot(); tags = lambda e: {t.get("k"): t.get("v") for t in e.findall("tag")}
    N = {n.get("id"): (float(n.get("lon")), float(n.get("lat")), tags(n)) for n in r.findall("node")}
    Wy = {w.get("id"): ([q.get("ref") for q in w.findall("nd")], tags(w)) for w in r.findall("way")}
    Rl = {q.get("id"): ([(m.get("type"), m.get("ref"), m.get("role")) for m in q.findall("member")], tags(q)) for q in r.findall("relation")}
    return N, Wy, Rl
