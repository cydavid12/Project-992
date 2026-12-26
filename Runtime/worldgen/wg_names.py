"""Real street names on the signs of the junctions, from the public map data (OpenStreetMap, network.json): written the way Miami-Dade and Miami Beach write them.

    python3 Runtime/worldgen/wg_names.py miami            names into the tile lists, and the picture with all of them (a few seconds). Then the tiles have to be packed
    python3 Runtime/worldgen/wg_names.py miami --test     rules of writing, and every mast of the city: what hangs there and which street it hangs over
build.sh runs it after the tiles, before the pack. A signal mast stands across the junction and faces the driver: it carries the name of the street he is about to cross.
A post at a stop sign has two pairs of plates: crossing street and own street. No name known: number BLANK, and the shader leaves the plate out; nothing is invented.
Row value 7 = (crossing + 512 * own) / 255, on a mast crossing / 255; picture: distance to the edge of the letters, 0.5 = edge, COLS names a row, number 1 first.
"""
import collections
import glob
import json
import math
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402

T, COLS, CELL, BLANK = 256, 8, (256, 64), 511
FONT = os.path.join(C.ROOT, "cache", "streets", "fonts", "Overpass-600.ttf")
SIDE = {"Northeast": "NE", "Northwest": "NW", "Southeast": "SE", "Southwest": "SW", "North": "N", "South": "S", "East": "E", "West": "W"}
KIND = {"Street": "St", "Avenue": "Ave", "Boulevard": "Blvd", "Road": "Rd", "Drive": "Dr", "Court": "Ct", "Place": "Pl", "Terrace": "Ter", "Lane": "Ln", "Causeway": "Cswy", "Parkway": "Pkwy", "Expressway": "Expy", "Highway": "Hwy", "Circle": "Cir"}
ODD = re.compile(r"aisle|entrance|exit|parking|drop off|garage|condominium|centre$|plaza$|ferry|arrivals|departures|courvoisier|terminal|mandarin|distributor|tunnel", re.I)


def short(name):
    """'Northeast 2nd Avenue' -> 'NE 2nd Ave'; '' for what no street sign carries (car parks, private drives)."""
    if not name or ODD.search(name):
        return ""
    w = name.split()
    if len(w) > 2 and w[0] in SIDE or len(w) == 2 and w[0] in SIDE and w[1] not in KIND:
        w[0] = SIDE[w[0]]
    if len(w) > 1 and w[-1] in KIND:
        w[-1] = KIND[w[-1]]
    return " ".join(w)


class Junctions:
    def __init__(self, slug):
        N = json.load(open(C.out(slug, "network.json")))
        L = {l["id"]: l for l in N["links"]}
        self.a = []                                                        # one row per arm by which traffic arrives
        for j in N["junctions"]:
            arms = [dict(a, name=short(L[a["link"]]["name"]), h=np.array(a["heading"]), kind=L[a["link"]]["kind"]) for a in j["arms"]]
            for a in arms:
                if not a["incoming"]:
                    continue
                l = L[a["link"]]
                X = np.array(l["xyz"], float)[:, :2]
                s = np.r_[0, np.cumsum(np.hypot(*np.diff(X, axis=0).T))]
                at = np.array([np.interp(a["s_edge"], s, X[:, k]) for k in (0, 1)])
                right = np.array([a["h"][1], -a["h"][0]])
                best = collections.Counter()
                for b in arms:
                    if b is a or b["kind"] == "service" or not b["name"] or b["name"] == a["name"]:
                        continue
                    side = float(-b["h"] @ right)                            # headings point into the junction: positive is an arm to the right
                    if abs(side) < .55 and abs(float(b["h"] @ a["h"])) > .8:
                        continue                                             # straight on: that is his own street under its next name
                    best[b["name"]] += abs(side) + (.4 if side > 0 else 0)      # Flagler Street changes from W to E at Miami Avenue: the right hand is where the mast stands
                self.a.append((at, a["h"], best.most_common(1)[0][0] if best else "", a["name"], a["control"]))
        self.at = np.array([q[0] for q in self.a])
        self.h = np.array([q[1] for q in self.a])

    def arm(self, p, yaw, mast):
        """The arm a sign at p that faces this way speaks to. A mast stands 6 to 52 m beyond the arm's edge, a stop sign before it."""
        h = np.array([math.sin(yaw), -math.cos(yaw)])                      # yaw_to(-h) in wg_props.py, undone
        d = p - self.at
        f, r = d @ h, d @ np.array([h[1], -h[0]])
        k = (self.h @ h > .96) & ((f > 4) & (f < 54) if mast else (f > -8) & (f < 3)) & (r > -4) & (r < 34)
        k &= np.array([q[4] == ("signal" if mast else "stop") for q in self.a])
        i = np.nonzero(k)[0]
        return self.a[i[np.argmin(np.abs(f[i]) + .7 * np.abs(r[i]))]] if len(i) else None


def signs(slug, J):
    """(file, its lists, asset, row, crossing street, own street) of every sign with names."""
    for f in sorted(glob.glob(C.out(slug, "tiles", "tile_*_lod*.json"))):
        i, j = map(int, os.path.basename(f)[5:].split("_lod")[0].split("_"))
        I = json.load(open(f))
        rows = [(k, r) for k, v in I.items() if k.startswith(("st_signal_mast", "st_street_names")) for r in v]
        out = []
        for k, r in rows:
            a = J.arm(np.array([r[0] + i * T, -(r[2] + j * T)]), r[3], "mast" in k)
            out.append((k, r, a[2] if a else "", a[3] if a else ""))
        if rows:
            yield f, I, out


def picture(names, file):
    from PIL import Image, ImageDraw, ImageFont
    from scipy.ndimage import distance_transform_edt as edt
    w, h = CELL
    n = math.ceil(max(len(names), 1) / COLS)
    A = np.zeros((n * h, COLS * w), np.uint8)
    S = 3
    for i, t in enumerate(names):
        im = Image.new("L", (w * S, h * S))
        d = ImageDraw.Draw(im)
        z = 46 * S
        while True:
            ft = ImageFont.truetype(FONT, z)
            b = d.textbbox((0, 0), t, font=ft)
            if b[2] - b[0] <= w * S * .86:
                break
            z -= S
        cap = d.textbbox((0, 0), "E", font=ft)
        d.text(((w * S - b[0] - b[2]) / 2, h * S * .5 - (cap[1] + cap[3]) / 2), t, font=ft, fill=255)
        m = np.array(im) > 127
        q = (edt(m) - edt(~m)).reshape(h, S, w, S).mean((1, 3)) / S              # in pixels of the picture
        y, x = divmod(i, COLS)
        A[y * h:(y + 1) * h, x * w:(x + 1) * w] = np.clip(128 + q * 20, 0, 255)
    Image.fromarray(A).save(file)
    return n


def main():
    slug = sys.argv[1]
    if "--test" in sys.argv:
        for a, b in (("Northeast 2nd Avenue", "NE 2nd Ave"), ("Southwest 8th Street", "SW 8th St"), ("Collins Avenue", "Collins Ave"), ("West Avenue", "West Ave"), ("West Flagler Street", "W Flagler St"), ("Española Way", "Española Way"), ("5th Street", "5th St"), ("North Bay Road", "N Bay Rd"), ("4441 Exit", ""), (None, "")):
            assert short(a) == b, (a, short(a), b)
    J = Junctions(slug)
    all_ = list(signs(slug, J))
    names = sorted({n for q in J.a if q[4] in ("signal", "stop") for n in q[2:4] if n})      # of the whole network: the numbers stay when only some tiles are built again
    assert len(names) < BLANK
    num = {n: i + 1 for i, n in enumerate(names)}
    num[""] = BLANK
    c = collections.Counter()
    for f, I, o in all_:
        for k, r, a, b in o:
            if f.endswith("lod0.json"):
                c[("mast " if "mast" in k else "post ") + ("named" if a else "blank")] += 1
            n = num[a] + (0 if "mast" in k else 512 * num[b])
            v = round(n / 255, 4)
            assert round(v * 255) == n
            if "--test" in sys.argv:
                if r[7] and r[7] != v:
                    sys.exit("%s in %s carries %s, not %s: run wg_names.py %s" % (k, os.path.basename(f), r[7], v, slug))
            else:
                r[7] = v
        if "--test" not in sys.argv:
            json.dump(I, open(f + ".new", "w"))
            os.replace(f + ".new", f)
    print(len(names), "names;", ", ".join("%d %s" % (n, k) for k, n in sorted(c.items())))
    if "--test" in sys.argv:
        for f, I, o in all_:
            if f.endswith("lod0.json") and "-v" in sys.argv:
                i, j = map(int, os.path.basename(f)[5:-10].split("_"))
                for k, r, a, b in o:
                    if "mast" in k:
                        print("%7.0f %7.0f  %-16s over his way on %s" % (r[0] + i * T, -(r[2] + j * T), a or "-", b or "-"))
        return
    d = C.out(slug, "tex")
    os.makedirs(d, exist_ok=True)
    picture(names, os.path.join(d, "street_names.png"))
    json.dump(names, open(os.path.join(d, "street_names.json"), "w"), ensure_ascii=False)


if __name__ == "__main__":
    main()
