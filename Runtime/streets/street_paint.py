"""Paint that rt/worldgen's plan of road marks does not know: cycle tracks, survey marks of the utilities, painted kerbs. Called by wg_ground.py. Colours are linear; paint_wg.gdshader shows any
saturated colour as given, everything else as white or road yellow. Seen in: Ocean Drive 2022, 2023 and January 2026 (Wikimedia Commons), Biscayne Boulevard 2015 and 2019, Brickell Avenue 2019 (Mapillary), for looking only."""
import math, zlib
import numpy as np, shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
import steady
GREEN = (.062, .150, .078); KERB_YELLOW = (.80, .50, .045)
SURVEY = {"red": (.200, .070, .056), "orange": (.235, .105, .060), "blue": (.065, .100, .190), "white": (.30, .30, .29)}       # electric, telephone, water, planned work; months old: mostly road colour
rng = lambda *k: np.random.default_rng(zlib.crc32(repr(k).encode()))
under = lambda c: c == GREEN

def worn(y):
    """How far the green has gone: nearly gone at 5th to 7th Street in January 2026, whole from 13th Street on."""
    return float(np.interp(y, [-100, 150, 450, 900], [.66, .56, .38, .24]))
def ring(c, r, w, n=12):
    t = 2 * math.pi * np.arange(n) / n; e = np.stack([np.cos(t), np.sin(t)], 1); return Polygon(c + e * (r + w / 2), [(c + e * (r - w / 2))[::-1]])
def bike(l, s, u, d):
    """Rider's symbol and arrow, 1 m wide, for the direction d (1 along the link)."""
    o, h = l.at(s, u), l.heading(s) * d; r = np.array([h[1], -h[0]]); P = lambda x, y: o + r * x + h * y; L = lambda *q, w=.09: LineString([P(*v) for v in q]).buffer(w / 2, cap_style=2, join_style=2)
    return [ring(P(-.42, 0), .27, .09), ring(P(.42, 0), .27, .09), L((-.42, 0), (-.12, .42), (.30, .42), (.42, 0)), L((-.12, .42), (.02, 0), (.30, .42)), L((-.18, .85), (.20, 1.0), (.30, .55)), ring(P(.36, 1.22), .10, .12, 8),
            Polygon([P(*v) for v in ((-.09, 2.4), (.09, 2.4), (.09, 3.5), (.36, 3.5), (0, 4.3), (-.36, 3.5), (-.09, 3.5))])]
def along(G, R, l, lo, hi, W):
    slug = G.D["slug"]
    if l.kind == "service" or hi - lo < 12: return
    for a, b, p, rev in l.prof:
        x0, x1 = max(lo, a), min(hi, b)
        for u0, u1, c in p.get("bands", ()) if x1 - x0 > 3 else ():
            for s in np.arange(x0, x1, 24.): R.append((l.strip(u0, u1, s, min(x1, s + 24.)), GREEN, round(worn(l.at(s)[1]), 1), l))
            m, q = (u0 + u1) / 2, (u1 - u0) / 4
            for s in (x0 + 9, (x0 + x1) / 2, x1 - 14):
                if x1 - x0 > 40: R += [(g, W, .35, l) for d in (1, -1) for g in bike(l, s + (0 if d > 0 else 4), m + d * q, d)]
    if l.bridge or not l.urban or l.name not in G.D.get("survey_streets", ("Biscayne Boulevard", "Brickell Avenue", "Southeast 2nd Street", "Southeast 2nd Avenue", "Northeast 13th Street")): return
    r = rng(slug, l.id, "survey"); s = lo + r.uniform(0, 420)          # what is marked before the road is opened: sprayed by hand, so never straight
    while s < hi - 6:
        e0, e1 = float(np.interp(s, l.s, l.ul)) + .5, float(np.interp(s, l.s, l.ur)) - .5; k = r.random(); col = SURVEY["red" if k < .70 else "orange" if k < .82 else "blue" if k < .93 else "white"]; w = float(r.uniform(.035, .055)); wear = float(r.choice([.6, .7, .8]))
        if r.random() < .62: n = int(min(e1 - e0, 6) * r.uniform(.35, .6) / .55); u = r.uniform(e0, e1 - n * .55); q = [(s + .16 * math.sin(i * .5 + k * 9) + r.normal(0, .035) + (i * .55) * (k - .5) * .5, u + i * .55) for i in range(n)]        # across the lanes
        else: n = int(r.uniform(5, 9)); u = r.uniform(e0 + .5, e1 - .5); q = [(s + i * .6, u + r.normal(0, .04) + .1 * math.sin(i * .35)) for i in range(n)]            # along a duct
        q = [v for v in q if lo < v[0] < hi]
        if len(q) > 3:
            X = np.array([l.at(*v) for v in q]); g = []
            for i in range(len(X) - 1):
                if r.random() < .84: g.append(LineString([X[i], X[i] + (X[i + 1] - X[i]) * r.uniform(.6, 1.)]).buffer(w / 2, cap_style=2))
            for i in (0, len(X) - 1, len(X) // 2):                                      # ticks, arrowheads and a box at the ends
                t = X[min(i + 1, len(X) - 1)] - X[max(i - 1, 0)]; t = t / max(np.hypot(*t), 1e-6); f = np.array([-t[1], t[0]]); z = r.uniform(.14, .3); sg = -1 if i == 0 else 1
                g += [LineString(v).buffer(w / 2, cap_style=2) for v in ([X[i] - f * z, X[i] + f * z],) if i == len(X) // 2] or [LineString([X[i] - t * sg * z + f * z * .7, X[i], X[i] - t * sg * z - f * z * .7]).buffer(w / 2, cap_style=2)]
            for i in range(int(r.integers(0, 4))):                                      # a few strokes of writing
                c = X[len(X) // 2] + r.uniform(-.5, .5, 2) + .35; g.append(LineString([c + r.uniform(-.13, .13, 2) for _ in range(3)]).buffer(w * .4, cap_style=2))
            R.append((unary_union(g), col, wear, l))
        s += r.uniform(180, 520)
def _kerb_zones(G):
    """Where a kerb is yellow in the photographs: corners of Ocean Drive on both sides, some stretches before its hotels, the ends of the planted median of Brickell Avenue."""
    Z = []; J = shapely.STRtree([j["area"] for j in G.juncs]) if G.juncs else None
    for l in G.links:
        if l.name not in ("Ocean Drive", "Brickell Avenue") or not l.oneway or l.bridge: continue
        r = rng(G.D["slug"], l.id, "kerb"); med = l.name == "Brickell Avenue"
        for e in (0, 1):
            j = J.nearest(Point(l.p[-1 if e else 0]))
            if J.geometries[j].distance(Point(l.p[-1 if e else 0])) > 12: continue
            arm = next((a["s_edge"] for a in G.juncs[j]["arms"] if a["link"] == l.id and a["end"] == e), l.length if e else 0.); n = 3.5 if med else 13.; s0, s1 = (max(0, arm - n), min(l.length, arm + 7)) if e else (max(0, arm - 7), min(l.length, arm + n))
            Z.append(l.strip(l.ul - 3.0, l.ul + .8, s0, s1))
            if not med: Z.append(l.strip(l.ur - .8, l.ur + 3.0, s0, s1))
        if not med:
            s = 24.
            while s < l.length - 40:
                if r.random() < .4: Z.append(l.strip(l.ur - .8, l.ur + .8, s, s + r.uniform(12, 20)))
                s += 27.
    g = unary_union(Z) if Z else Polygon(); shapely.prepare(g); return g
def kerb(G, mid):
    if not hasattr(G, "_kyz"): G._kyz = _kerb_zones(G)
    c = np.ones((len(mid), 4)); c[shapely.contains_xy(G._kyz, mid[:, 0], mid[:, 1])] = (*KERB_YELLOW, 1); return c
