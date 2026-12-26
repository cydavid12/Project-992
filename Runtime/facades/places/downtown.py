"""Which houses of downtown Miami and Brickell (route km 8.4 to 14.1) the tower kit builds, and as what. Everything comes from the city factory's buildings.json, the visibility
list and the laser scan's roof machines; the kind of house, colours and glass are drawn by its id. Landmarks with a model of their own (LEAVE) stay out."""
import gzip, json, math, os
import numpy as np
from . import tower as T
from fx.parts import rnd
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); KM = (8.4, 14.1)
LEAVE = [(-2799, 843), (-2528, 522), (-2769, 378)]      # x east, y north: job of the landmarks (Runtime/worldgen/NEXT.md, 2)
KIND = {}      # id prefix -> family, for a house whose real face is known


def family(b, H, area, r):
    s = b["style"]; core = b["footprint"][0][1] > -350      # north of the river: offices and old streets; south: Brickell's flats
    def pick(*w): return r.choices([k for k, _ in w], [v for _, v in w])[0]
    if s == "garage": return "parking"
    if s == "glass": return pick(("office", 0.62), ("stone", 0.38))
    if H > 70: return pick(("condo_glass", 0.5), ("condo_white", 0.2), ("office", 0.18), ("stone", 0.12)) if core else pick(("condo_glass", 0.62), ("condo_white", 0.26), ("office", 0.12))
    if H > 26: return pick(("condo_glass", 0.2), ("condo_white", 0.25), ("masonry", 0.3), ("stone", 0.25)) if core else pick(("condo_glass", 0.35), ("condo_white", 0.45), ("stone", 0.2))
    if area > 2500 and H > 10: return pick(("parking", 0.3), ("stone", 0.4), ("masonry", 0.3))
    return pick(("masonry", 0.72), ("stone", 0.14), ("condo_white", 0.14))


def inside(p, ring):
    n = 0
    for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
        if (y0 > p[1]) != (y1 > p[1]) and p[0] < (x1 - x0) * (p[1] - y0) / (y1 - y0) + x0: n += 1
    return n % 2 == 1


def level(e, k, n):
    """The same steps as wg_buildings.City.detail: 0 all parts, 1 without the smallest, 2 painted, None never seen."""
    q = e.get(str(k))
    if q is None: return 1 if any(s and s[0] >= 100 for s in (e.get(str((k + d) % n)) for d in (-1, 1))) else None
    return 2 if q[2] > 700 or q[0] < 10 else 1 if q[2] > 190 or q[0] < 40 else 0


def auto(B, taken, seen=None, roofs=None):
    if seen is None: seen = json.load(open(os.path.join(ROOT, "Runtime/worldgen/seen_miami.json")))["houses"]
    if roofs is None: roofs = json.load(gzip.open(os.path.join(ROOT, "Runtime/data/lidar/roofs_miami.json.gz")))["houses"]
    parts = {}; out = {}
    for b in B.values():
        if "#" in b["id"]: parts.setdefault(b["id"].split("#")[0], []).append(b)
    for b in B.values():
        i = b["id"]
        if "#" in i or b["style"] in ("canopy", "hut", "shed") or any(i.startswith(t) for t in taken): continue
        every = [b] + parts.get(i, []); rows = [q for e in every for k, q in seen.get(e["id"], {}).items() if k.isdigit() and q[5] > KM[0] and q[4] < KM[1]]
        if not rows or min(q[2] for q in rows) > 650 or max(q[0] for q in rows) < 15: continue
        fp = [list(p) for p in b["footprint"]]; fp = fp[:-1] if fp[0] == fp[-1] else fp; a = np.array(fp); area = abs(float(np.dot(a[:, 0], np.roll(a[:, 1], -1)) - np.dot(a[:, 1], np.roll(a[:, 0], -1)))) / 2
        H = max(e["top"] for e in every) - b["base"]
        if area < 60 or H < 3.2 or any(inside(p, fp) for p in LEAVE): continue
        lv, near = {}, {}
        for e in every: n = len(e["footprint"]) - (1 if e["footprint"][0] == e["footprint"][-1] else 0); s = seen.get(e["id"], {}); lv[e["id"]] = [level(s, k, n) for k in range(n)]; near[e["id"]] = [s[str(k)][2] if str(k) in s else 999 for k in range(n)]
        r = rnd(i, "kind"); f = next((v for k, v in KIND.items() if i.startswith(k)), None) or family(b, H, area, r)
        out[i] = dict(make=T.tower, site=T.Site, name="", b=b, parts=parts.get(i, []), lv=lv, near=near, family=f, tower=H > 34, work=r.random() < 0.5, band=r.random() < 0.4, plants=(roofs.get(i) or {}).get("plant", []))
    return out


def rows_load(path):      # a partial build keeps the numbers of the rows that finished houses use
    T.ROWS.clear(); T._rows.clear()
    if os.path.exists(path):
        for v in np.fromfile(path, "<f4").reshape(-1, 32).round(4).tolist(): v = tuple(round(x, 4) for x in v); T._rows.setdefault(v, len(T.ROWS)); T.ROWS.append(v)


def rows_save(path): np.array(T.ROWS + [(0.0,) * 32] * (-len(T.ROWS) % 8), "<f4").reshape(-1, 32).tofile(path)      # eight rows a line of the texture
