"""Wynwood, km 17 to 19.5: low buildings beside the lane become blank stucco warehouses so a mural has a wall.

A punched window grid leaves only a spandrel. The paint is not allowed to cross a window, so those houses
would never take a picture. Taller buildings, and everything off this stretch, keep the city rules.
"""
import importlib.util
import os
import sys
import zlib

import numpy as np
from shapely.geometry import LineString

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.normpath(os.path.join(HERE, "..", "..", "worldgen")))
import wg_common as C                                                      # noqa: E402

_M = _B = _F = None

STYLES = {
    # tiny windows are skipped by the grid (width under 0.25 m), so the wall stays one plaster quad
    "warehouse": dict(fh=3.3, gh=3.8, bay=8.0, w=0.15, h=0.3, sill=1.0, par=0.45, frame="slider", shops=False,
                      mat="wall", age=(0.4, 0.95), fam="masonry",
                      wall=["d9d4c8", "cfc8b8", "e4d5c4", "c8c2b4", "ddd6c8"]),
}


def beach():
    """South Beach, km 0 to 3.5 (beach.py). Its styles are entries of ours, so the module is loaded once, here."""
    global _B
    if _B is None:
        spec = importlib.util.spec_from_file_location("p992_beach", os.path.join(HERE, "beach.py"))
        _B = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_B)
        STYLES.update(_B.STYLES)
    return _B


def faces(city, h, w):
    beach().faces(city, h, w)


def finish(city, h):
    beach().finish(city, h)


def roof(city, m, h, deck, lod):
    beach().roof(city, m, h, deck, lod)


def murals():
    global _M
    if _M is None:
        p = os.path.normpath(os.path.join(HERE, "..", "..", "facades", "murals.py"))
        spec = importlib.util.spec_from_file_location("p992_murals", p)
        _M = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_M)
    return _M


def classify(city, h):
    q = beach().classify(city, h)
    if q:
        return q
    if h.kind in ("roof", "shelter", "carport") or getattr(h, "z_min", None):
        return None
    if not (3.2 < h.H < 14):
        return None
    c = np.asarray(h.poly.exterior.coords)[:-1, :2]
    # the lane between those kilometres sits in this box; anything else is not Wynwood
    if c[:, 0].min() > -3000 or c[:, 0].max() < -4300 or c[:, 1].min() > 4100 or c[:, 1].max() < 1500:
        return None
    pts, _km = murals().route()
    samples = np.vstack([c, (c + np.roll(c, -1, 0)) * 0.5])
    d = np.hypot(samples[:, None, 0] - pts[None, :, 0], samples[:, None, 1] - pts[None, :, 1]).min()
    if d > 30:
        return None
    return "masonry", "warehouse"


def _quad(m, w, rect, uv, wc, c0, proud):
    u0, v0, u1, v1 = rect
    au, vt, au1, vb = uv
    # image v = 0 is the top, so the foot of the wall takes the larger v
    uvs = np.array([[[au, vb], [au1, vb], [au1, vt], [au, vt]]], float)
    uv2 = np.array([[[u0, v0], [u1, v0], [u1, v1], [u0, v1]]], float)
    m.quads("mural", w.rect(u0, u1, v0, v1, proud), uv=uvs, uv2=uv2, col=wc, c0=c0)


def dress(city, m, h, w, rows, lod, rk, wc, top):
    beach().dress(city, m, h, w, rows, lod, rk, wc, top)
    if lod > 2 or getattr(h, "z_min", None):
        return
    hit = murals().plan_for(city).get((h.id, int(w.k)))
    if not hit:
        return
    if hit.get("mural") and hit.get("uv"):
        _quad(m, w, hit["rect"], hit["uv"], wc, (h.seed * 97, h.base, top, float(hit["night"])), 0.012)
    if lod > 0:
        return
    for s in hit["small"]:
        # negative night is the cutout flag in the shader; the wash is the magnitude
        nit = -max(abs(float(s["night"])), 0.02)
        _quad(m, w, s["rect"], s["uv"], wc, (h.seed * 97, h.base, top, nit), 0.028)


def fronts():
    """Runtime/venue/fronts.py: every ordinary shop its own tenant, sign, awning, door and window."""
    global _F
    if _F is None:
        spec = importlib.util.spec_from_file_location("p992_fronts", os.path.normpath(os.path.join(HERE, "..", "..", "venue", "fronts.py")))
        _F = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_F)
    return _F


def _key(h, w):
    return h.id, round(float(w.a[0]), 1), round(float(w.a[1]), 1)


def shop_side(city, h, w):
    """Commercial houses and the foot of apartment towers beside the drive: two in three, or two in five, have shops towards it."""
    share = {"shop": 67, "condo": 40}.get(h.style, 0)
    if not share or w.L < 6 or getattr(h, "z_min", None) or h.st.get("shops") is not None or zlib.crc32(h.id.split("#")[0].encode()) % 100 >= share:
        return
    if _drive(city).distance(LineString([w.a, w.a + w.t * w.L])) < 45:
        w.shop, w.sname = True, getattr(h, "street", None)


def _drive(city):
    if getattr(city, "front_line", None) is None:
        city.front_line = C.path_line(city.D)
    return city.front_line


def _town(city):
    """Names for every shop within 150 m of the drive, given out over the whole town at once so that none comes back soon."""
    if getattr(city, "front_town", None) is None:
        line, all_ = _drive(city), []
        for h in city.houses:
            if not h.near or not h.st.get("shops", h.style in ("shop", "deco", "condo")) or line.distance(h.poly) > 150:
                continue
            for w in city.walls(h):
                rows = city.grid(h, w) if w.shop else []
                if rows and rows[0][0] == 0 and rows[0][6] == "shopfront":
                    all_.append((_key(h, w), w.sname, w, rows[0][3], rows[0][4], rows[0][5]))
        city.front_town = fronts().town(city.D["seed"], all_)
    return city.front_town


def _tenants(city, h, w, n, cw, hw):
    if getattr(w, "tenants", None) is None:
        w.tenants = _town(city).get(_key(h, w)) or fronts().tenants(city.D["seed"], _key(h, w), getattr(w, "sname", None), w, n, cw, hw)
    return w.tenants


def shop_open(city, m, h, w, c, hw, a, b, v0, fh):
    """Fills the openings of a row of shops (level 0). P992_FRONTS=0 brings the old ones back."""
    if os.environ.get("P992_FRONTS") == "0" or len(c) < 1:
        return False
    cw = float(c[1] - c[0]) if len(c) > 1 else float(w.L - .5)
    fronts().open_front(m, w, _tenants(city, h, w, len(c), cw, hw), cw, hw, w.off, b)
    return True


def shop_dress(city, m, h, w, row, lod, rk):
    f, a, b, n, cw, hw, kind, v0, fh = row
    if os.environ.get("P992_FRONTS") == "0":
        return city.shop_dress_plain(m, h, w, row, lod, rk)

    def plaster(u0, u1, v0, v1, d, col):
        for faces in ("flrt",) if lod == 0 else ("f",):
            w.box(m, "wall", u0, u1, v0, v1, 0, d, np.array([*col, .25 + .5 * h.age]), faces, c0=(h.seed * 97 + 3, h.base, 0, 0))
    fronts().dress(m, w, _tenants(city, h, w, n, cw, hw), cw, hw, w.off, b, v0 + fh - .34, h.roof_z - h.base + h.par, lod, wall=plaster)
    spans = []                                                                 # who serves food puts tables out: under the awning, or umbrellas in the colour of the house
    for e in _tenants(city, h, w, n, cw, hw):
        if e.trade in ("cafe", "bistro", "bar", "bakery", "ice", "pizza") and e.r[17] < .75:
            covered = e.awning != "none"
            spans.append((w.off + e.u0 + (.7 if covered else 1.5), w.off + e.u1 - (.6 if covered else 1.2), None if covered else e.cloth * .95))
    if spans:
        city.terrace(m, h, w, lod, spans)
