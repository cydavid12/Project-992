"""Miami's own houses for Runtime/worldgen/wg_buildings.py: South Beach, km 0 to 3.5 (beach.py), Midtown and Wynwood (wynwood.py), and the Design District (design.py). The tenants of ordinary shops everywhere: Runtime/venue/fronts.py.

This file only shares out the hooks. Both parts are loaded once, when somebody first asks for a rule; the city is pickled, so a style must stay plain numbers and words.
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

STYLES, _part = {}, {}


def part(name, folder=HERE):
    if name not in _part:
        s = importlib.util.spec_from_file_location("p992_" + name, os.path.join(folder, name + ".py"))
        _part[name] = m = importlib.util.module_from_spec(s)
        s.loader.exec_module(m)
        STYLES.update(getattr(m, "STYLES", {}))
    return _part[name]


def beach():
    return part("beach")


def wynwood():
    return part("wynwood")


def design():
    return part("design")


def classify(city, h):
    return beach().classify(city, h) or design().classify(city, h) or wynwood().classify(city, h)


def faces(city, h, w):
    beach().faces(city, h, w)


def finish(city, h):
    beach().finish(city, h)
    design().finish(city, h)
    wynwood().finish(city, h)


def facade(city, m, h, w, lod, top, foot, seed):
    return design().facade(city, m, h, w, lod, top, foot, seed) or wynwood().facade(city, m, h, w, lod, top, foot, seed)


def dress(city, m, h, w, rows, lod, rk, wc, top):
    beach().dress(city, m, h, w, rows, lod, rk, wc, top)


def roof(city, m, h, deck, lod):
    beach().roof(city, m, h, deck, lod)


def built(city, m, h, lod):
    design().built(city, m, h, lod)
    wynwood().built(city, m, h, lod)


def tile(city, m, i, j, lod):
    wynwood().tile(city, m, i, j, lod)
    design().tile(city, m, i, j, lod)


def greens(city, PR):
    """Plants in beds that the place builds itself: [(species, (x, y), scale)]."""
    return design().plants(city, PR)


def props(G, K, PR):
    design().props(K, PR)
    wynwood().props(G, K, PR)


def fronts():
    """Runtime/venue/fronts.py: every ordinary shop its own tenant, sign, awning, door and window."""
    return part("fronts", os.path.normpath(os.path.join(HERE, "..", "..", "venue")))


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
