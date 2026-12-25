"""Which palm stands where in Miami. place.py and wg_nature.py ask here; a laser scan gives place, height and crown width of a palm but not its kind.
Known from photographs in Runtime/recon: coconuts on Ocean Drive and in Lummus Park, royal palms on Biscayne Boulevard (2015, 2019), date palms in Brickell Avenue's median (2019). The other rows are general knowledge of the city, NOT checked against a photograph of each street.
A street was planted by contract: one stretch has one kind, with single later replacements. So a kind is drawn per road link first and counts STRETCH-fold for each palm of it; height and crown then speak for or against it."""
import math, sys, zlib
import numpy as np
KINDS = ("palm_coconut", "palm_royal", "palm_sabal", "palm_date"); STRETCH = 7.
STREETS = [      # part of the street's name, share of coconut, royal, sabal, date
    ("Ocean Drive", (.93, .01, .06, .0)), ("Collins", (.58, .20, .15, .07)), ("Indian Creek", (.70, .15, .15, .0)), ("Washington", (.30, .50, .20, .0)), ("Biscayne", (.03, .85, .08, .04)), ("Brickell", (.05, .38, .25, .32)), ("Tuttle", (.28, .27, .45, .0)), ("MacArthur", (.42, .33, .25, .0)),
    ("41st", (.20, .60, .10, .10)), ("Godfrey", (.20, .60, .10, .10)), ("Alton", (.35, .35, .30, .0)), ("South Pointe", (.50, .25, .10, .15)), ("5th Street", (.30, .60, .10, .0)), ("Lincoln", (.45, .25, .25, .05)),
    ("South Miami", (.10, .40, .40, .10)), ("Southeast", (.10, .45, .35, .10)), ("Southwest", (.20, .25, .55, .0)), ("Northwest", (.20, .10, .70, .0)), ("Northeast", (.15, .40, .40, .05))]
OTHER = (.45, .15, .38, .02)
SIZE = {"palm_coconut": (9.5, .38, 6.8, .30), "palm_royal": (13.5, .28, 6.2, .26), "palm_sabal": (7.2, .36, 4.0, .26), "palm_date": (9.0, .26, 6.6, .24)}          # usual height and crown width in metres, each with its spread (of the logarithm)
def share(street): return next((np.array(m) for n, m in STREETS if n in (street or "")), np.array(OTHER))
def mix(street, others=None):
    """Weights for a rule without a scan: palms of the street, plus {kind: share of all}."""
    o = others or {}; m = share(street) * (1 - sum(o.values())); return {**{k: float(q) for k, q in zip(KINDS, m) if q > .005}, **o}
def stretch(street, link): r = np.random.default_rng([992, zlib.crc32(str(link).encode())]); return int(r.choice(4, p=share(street)))
def pick(rng, street, link, h, w, median=False, beside=True):
    """The kind of a measured palm: h height, w crown width, link the road it belongs to; beside False: park or yard, no contract row."""
    f = share(street).copy(); f[3] *= 1 if median else .12          # date palms stand in medians and forecourts; on Brickell's pavements the photographs show shade trees
    if beside: f[stretch(street, link)] *= STRETCH
    for i, k in enumerate(KINDS): H, sh, W, sw = SIZE[k]; f[i] *= math.exp(-.5 * (math.log(max(h, 1) / H) / sh) ** 2) / sh * math.exp(-.25 * (math.log(max(w, 1) / W) / sw) ** 2) / sw ** .5
    f += 1e-12; return KINDS[int(rng.choice(4, p=f / f.sum()))]
def care(kind, paved):
    """Weights of the variants: over a pavement the city cuts nuts and brown fronds, in parks and on causeways it does not."""
    return np.array({"palm_coconut": (1.6, .7, .5, .5) if paved else (.7, 1.3, 1, 1.2), "palm_sabal": (.7, 1, .6, 1.5) if paved else (1.4, 1, 1.2, .6), "palm_date": (1.2, 1, .5, .6)}.get(kind, (1, 1, 1, 1)), float)
class Roads:
    """Nearest named road link of a point, up to `far` metres; Ocean Drive reaches across its park."""
    def __init__(s, links):
        from shapely.strtree import STRtree
        s.l = [l for l in links if l.name]; s.t = STRtree([l.poly for l in s.l]) if s.l else None; s.ocean = [l for l in s.l if "Ocean Drive" in l.name]
    def at(s, p, far=60.):
        if s.t is None: return "", 0, 99.
        i, d = s.t.query_nearest(p, max_distance=150., return_distance=True)
        if not len(i): return "", 0, 99.
        l, d = s.l[int(i[0])], float(d[0]); o = min(s.ocean, key=lambda q: q.poly.distance(p)) if d > 6 and s.ocean else None
        if o is not None and o.poly.distance(p) < 150: return o.name, o.id, o.poly.distance(p)
        return (l.name, l.id, d) if d < far else ("", 0, d)
if __name__ == "__main__":       # python3 Runtime/nature/palm_rules.py: the palms of the scan within 40 m of the drive, by street (nearest point of the path names the street; no median known here)
    import collections, gzip, json, os
    from scipy.spatial import cKDTree
    R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); P = json.load(open(f"{R}/Runtime/director/paths/miami.json")); L = np.array(P["line"]); t = cKDTree(np.c_[L[:, 0], -L[:, 2]]); g = np.random.default_rng(1); C = collections.defaultdict(collections.Counter); at = np.array([s["from_m"] for s in P["streets"]])
    for v in json.load(gzip.open(f"{R}/Runtime/worldgen/districts/trees_miami.json.gz"))["tiles"].values():
        for x, y, h, w, kind, *_ in v["trees"]:
            d, i = t.query([x, y])
            if kind == "palm" and d < 40: m = i * P["step_m"]; n = P["streets"][int(np.searchsorted(at, m, "right")) - 1]["street"]; C[n][pick(g, n, m // 100, h, w, beside=d < 22)] += 1
    for n, c in sorted(C.items(), key=lambda q: -sum(q[1].values())): k = sum(c.values()); print(f"{n or '(no name)':24s}{k:5d}  " + "  ".join(f"{q[5:]} {100 * c[q] / k:3.0f} %" for q in KINDS))
