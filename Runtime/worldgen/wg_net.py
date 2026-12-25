"""Step 2: road network of a district from the map: links, carriageway widths, lanes, junctions, arms, control -> network.json and shapely polygons.

    python3 Runtime/worldgen/wg_net.py miami
Frame: x east, y north. s along the link, u to the right of its direction. Every guess that is not in the map is listed in RULES.
"""
import json
import math
import os
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C
sys.path.append(os.path.join(C.ROOT, "Runtime", "streets"))
import steady                                                     # noqa: E402
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box  # noqa: E402
from shapely.ops import substring, unary_union                                       # noqa: E402
from shapely.strtree import STRtree                                       # noqa: E402

MAIN = ("motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link", "secondary", "secondary_link", "tertiary", "tertiary_link", "unclassified", "residential", "living_street")
RANK = {k.replace("_link", ""): i for i, k in enumerate(("motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "service"))}
RULES = {"lane": {"motorway": 3.6, "trunk": 3.5, "primary": 3.25, "secondary": 3.2, "tertiary": 3.1, "default": 3.0, "service": 4.6},
         "parking": 2.3, "shoulder_right": 2.6, "shoulder_left": 1.0, "gutter": 0.35, "min_pavement": 1.6, "step": 2.0,
         "no_parking": ["5th Street"], "left": False}


def resample(xy, step):
    xy = np.asarray(xy, float)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
    n = max(2, int(math.ceil(s[-1] / step)) + 1)
    t = np.linspace(0, s[-1], n)
    return np.stack([np.interp(t, s, xy[:, i]) for i in (0, 1)], 1), t


def smooth(xy, passes=3):
    q = np.array(xy, float)
    for _ in range(passes):
        q[1:-1] = .25 * q[:-2] + .5 * q[1:-1] + .25 * q[2:]
    return q


def tangents(p):
    t = np.gradient(p, axis=0)
    return t / np.maximum(np.hypot(t[:, 0], t[:, 1])[:, None], 1e-9)


class Link:
    """One road between two nodes. p (n, 2), s (n), t (n, 2) tangent, r (n, 2) right vector, ul, ur carriageway edges (ul < 0 < ur)."""

    def at(self, s, u=0.0):
        s = np.asarray(s, float)
        p = np.stack([np.interp(s, self.s, self.p[:, i]) for i in (0, 1)], -1)
        r = np.stack([np.interp(s, self.s, self.r[:, i]) for i in (0, 1)], -1)
        return p + r * np.asarray(u, float)[..., None]

    def p2(self, s):
        return Point(self.at(float(s)))

    def heading(self, s):
        return np.array([np.interp(s, self.s, self.t[:, i]) for i in (0, 1)])

    def strip(self, u0, u1, s0=None, s1=None):
        """Polygon between two offsets (numbers or arrays over self.s)."""
        s0, s1 = (0 if s0 is None else s0), (self.length if s1 is None else s1)
        if s1 - s0 < .05:
            return Polygon()
        s = np.unique(np.r_[s0, self.s[(self.s > s0) & (self.s < s1)], s1])
        a, b = (np.interp(s, self.s, np.broadcast_to(u, self.s.shape)) for u in (u0, u1))
        g = Polygon(np.r_[self.at(s, a), self.at(s, b)[::-1]])
        return g if g.is_valid else g.buffer(0)


def rules(D):
    """Defaults, then the district's own "rules" (lane widths, parking, no_parking street names ...)."""
    RULES.update({k: ({**RULES[k], **v} if isinstance(v, dict) else v) for k, v in D.get("rules", {}).items()})
    RULES["left"] = D.get("traffic_side") == "left"


def profile(way, L, urban, dual, room):
    """Lanes and edges of one map way. Lanes: list of (u centre, width, dir). All widths from the lane count when mapped, else from RULES."""
    k = way["kind"].replace("_link", "")
    w = RULES["lane"].get(k, RULES["lane"]["default"])
    one = way["oneway"] != 0
    n = way["lanes"] or (1 if one else 2)
    if k == "service":
        n, w = 1, (3.6 if one else 5.0)
    if way["oneway"] == 0 and n == 1 and k != "service":
        n = 2
    g = RULES["gutter"]
    pl = pr = 0.0
    if urban and k in ("primary", "secondary", "tertiary", "unclassified", "residential") and not way["kind"].endswith("_link") and not way["bridge"] and L > 45 and way["name"] not in RULES["no_parking"]:
        pr = RULES["parking"]
        pl = 0.0 if dual else RULES["parking"]
    sl, sr = (g, g) if urban or k in ("service", "residential", "tertiary", "unclassified") else (RULES["shoulder_left"], RULES["shoulder_right"] if not way["kind"].endswith("_link") else 1.4)
    if not one and not urban:
        sl = sr
    need = lambda: n * w / 2 + max(pl, pr) + max(sl, sr)
    if room is not None and need() > room:                      # keep a pavement in front of the houses: first narrower parking, then none
        if pl or pr:
            pl = pr = 0.0
        w = min(w, max(2.6, (room - max(sl, sr)) * 2 / n))
    tot = n * w
    lanes = []
    if one:
        lanes = [((i + .5) * w - tot / 2, w, 1) for i in range(n)]
    elif k == "service":
        lanes = [(0.0, w, 0)]
    else:
        b = int(way["lanes_backward"] or (n // 2))
        f = int(way["lanes_forward"] or (n // 2))
        mid = n - b - f
        if mid < 0:
            b, f, mid = n // 2, n - n // 2, 0
        d = [-1] * b + [0] * mid + [1] * f                      # 0 = shared centre turning lane
        if RULES["left"]:                                       # traffic keeps left: our direction lies left of the centre line
            d = d[::-1]
        lanes = [((i + .5) * w - tot / 2, w, d[i]) for i in range(n)]
    if RULES["left"]:
        pl, pr, sl, sr = pr, pl, sr, sl
    return {"lanes": lanes, "ul": -tot / 2 - pl - sl, "ur": tot / 2 + pr + sr, "pl": pl, "pr": pr, "w": w, "n": n}


def bed_of(P, clip=None):
    """Surveyed carriageway of a place (place.json: extra.roadbed), or None."""
    r = (getattr(P, "extra", None) or {}).get("roadbed")
    if not r:
        return None
    g = [Polygon(q[0], [h for h in q[1:] if len(h) > 3]) for q in r]
    g = unary_union([(q.intersection(clip) if clip is not None else q).buffer(.01) for q in g if clip is None or q.intersects(clip)])
    shapely.prepare(g)
    return g


def fit(l, bed):
    """Edges of a link from the surveyed kerb line; lanes centred between them, the spare width is parking. Returns False where the survey has no road."""
    mid = l.p[1:-1] if len(l.p) > 3 else l.p
    if shapely.contains_xy(bed, mid[:, 0], mid[:, 1]).mean() < .7:
        return False
    B = bed.intersection(LineString(l.p).buffer(24)).boundary
    e = np.full((2, len(l.s)), np.nan)
    for i, (q, r) in enumerate(zip(l.p, l.r)):
        for k, sg in ((0, -1), (1, 1)):
            h = LineString([q, q + sg * r * 22]).intersection(B)
            if not h.is_empty:
                e[k, i] = h.distance(Point(q))
    m = np.nanmedian(e, 1)
    if not np.isfinite(m).all() or m.min() < 1.2:
        return False
    from scipy.ndimage import median_filter, uniform_filter1d
    x = np.arange(len(l.s))
    for k in (0, 1):                                             # at crossings the ray runs into the side street: carry the edge across
        ok = np.isfinite(e[k]) & (np.abs(e[k] - m[k]) < np.maximum(1.6, .35 * m[k]))
        e[k] = uniform_filter1d(median_filter(np.interp(x, x[ok], e[k][ok]), 7, mode="nearest"), 5, mode="nearest") if ok.any() else m[k]
    l.ul, l.ur = -e[0], e[1]
    out = []
    for a, b, p, rev in l.prof:
        k = (l.s >= a - 1) & (l.s <= b + 1)
        ul, ur = float(np.median(l.ul[k])), float(np.median(l.ur[k]))
        n, g, pk = p["n"], RULES["gutter"], RULES["parking"]
        room = ur - ul - 2 * g
        spare = room - n * 2.9
        both = 2 if spare >= 2 * pk else 1 if spare >= pk else 0
        o = sorted(p["lanes"])
        more = min(4, int((room - both * pk) // 3.1))
        if n <= 2 and more > n:                                  # the map does not know how many lanes this wide road has: the survey does
            two = o[0][2] != o[-1][2]
            more = more // 2 * 2 if two else more
            if more > n:
                n, o = more, [(0, 0, o[0][2] if two and i < more // 2 else o[-1][2]) for i in range(more)]
        w = min(3.7, max(2.6, (room - both * pk) / n))
        side = room - n * w                                      # what is left beside the lanes
        pl = side / 2 if both == 2 or not both else 0.0
        c = (ul + ur) / 2 + (pl - (side - pl)) / 2
        if rev:
            c, pl = -c, side - pl
        ln = [(c + (i + .5) * w - n * w / 2, w, d) for i, (_, _, d) in enumerate(o)]
        out.append((a, b, {**p, "lanes": ln, "n": n, "w": w, "ul": -ur if rev else ul, "ur": -ul if rev else ur, "pl": pl if pl > 1.9 else 0.0, "pr": side - pl if side - pl > 1.9 else 0.0}, rev))
    l.prof = out
    return True


def raise_part(roads, q):
    """Turns the part of a map way between two fractions of its length into a bridge on a wall ("ramp"); the rest stays a road under the same way id."""
    r = roads.get(q["way"])
    if r is None:
        return
    l = LineString(r["xy"])
    a, b = q["from"] * l.length, q["to"] * l.length
    del roads[q["way"]]
    for k, (u, v) in enumerate(((0.0, a), (a, b), (b, l.length))):
        if v - u > .3:
            roads["%s/%d" % (q["way"], k)] = {**r, "xy": [list(c[:2]) for c in substring(l, u, v).coords], "part": [u / l.length, v / l.length], **({"bridge": True, "ramp": True} if k == 1 else {})}


def build(slug):
    import geo
    D = C.district(slug)
    rules(D)
    P = geo.Place(D["geo_slug"])
    X = box(*D["detail_box"])
    urb = C.region(D["urban"]) if "urban" in D else X
    roads = {r["id"]: r for r in P.roads if (r["kind"] in MAIN or r["kind"] == "service") and not r["tunnel"] and LineString(r["xy"]).intersects(X)}
    blds = [Polygon(b["rings"][0]).buffer(0) for b in P.buildings if len(b["rings"][0]) > 3 and (b.get("min_height") or 0) < 3]      # raised parts leave the ground whole
    btree = STRtree(blds)
    key = lambda p: (round(p[0], 1), round(p[1], 1))
    deg, use = {}, {}
    for r in roads.values():
        if r["oneway"] == -1:
            r["xy"], r["oneway"] = r["xy"][::-1], 1
    for q in C.measured(slug)[0].get("ramps", []):               # approaches that the scan shows raised above the terrain are decks too
        raise_part(roads, q)
    for r in roads.values():
        if r["kind"] == "service":
            continue
        for i, p in enumerate(r["xy"]):
            deg[key(p)] = deg.get(key(p), 0) + (1 if i in (0, len(r["xy"]) - 1) else 2)
    # cut the ways at the nodes where more than two pieces meet, then chain pieces through plain nodes
    pieces = []
    for r in roads.values():
        cur = [r["xy"][0]]
        for p in r["xy"][1:]:
            cur.append(p)
            if r["kind"] != "service" and deg[key(p)] > 2 and p is not r["xy"][-1]:
                pieces.append((r, cur))
                cur = [p]
        if len(cur) > 1 and LineString(cur).length > .3:
            pieces.append((r, cur))
    ends = {}
    for i, (r, q) in enumerate(pieces):
        if r["kind"] != "service":
            for e, p in ((0, q[0]), (1, q[-1])):
                ends.setdefault(key(p), []).append((i, e))
    used, chains = set(), []
    for i, (r, q) in enumerate(pieces):
        if i in used:
            continue
        used.add(i)
        ch = [(i, False)]
        if r["kind"] != "service":
            for fwd in (True, False):
                while True:
                    j, rev = ch[-1] if fwd else ch[0]
                    pr = pieces[j][1]
                    p = (pr[0] if rev else pr[-1]) if fwd else (pr[-1] if rev else pr[0])
                    e = [x for x in ends[key(p)] if x[0] != j]
                    if deg[key(p)] != 2 or len(e) != 1 or e[0][0] in used:
                        break
                    k, ke = e[0]
                    a, b = pieces[j][0], pieces[k][0]
                    if a["oneway"] != b["oneway"] or a["bridge"] != b["bridge"] or bool(a.get("ramp")) != bool(b.get("ramp")) or a["name"] != b["name"]:
                        break
                    kr = (ke == 1) if fwd else (ke == 0)
                    if a["oneway"] and kr:
                        break
                    used.add(k)
                    ch.insert(len(ch) if fwd else 0, (k, kr))
        chains.append(ch)
    links = []
    for ch in chains:
        L = Link()
        xy, seg, tot = [], [], 0.0
        for i, rev in ch:
            q = pieces[i][1][::-1] if rev else pieces[i][1]
            l = LineString(q).length
            seg.append((tot, tot + l, pieces[i][0], rev))
            tot += l
            xy += q if not xy else q[1:]
        p, s = resample(xy, RULES["step"])
        L.p = smooth(p) if len(p) > 6 else p
        L.length = float(np.hypot(*np.diff(L.p, axis=0).T).sum())
        L.s = np.r_[0, np.cumsum(np.hypot(*np.diff(L.p, axis=0).T))]
        k = L.length / max(tot, 1e-9)
        L.t = tangents(L.p)
        L.r = np.stack([L.t[:, 1], -L.t[:, 0]], 1)
        L.seg = [(a * k, b * k, w, rev) for a, b, w, rev in seg]
        w = max(seg, key=lambda x: x[1] - x[0])[2]
        L.kind, L.name, L.oneway, L.bridge, L.layer, L.ways = w["kind"], w["name"], w["oneway"], w["bridge"], w["layer"], [x[2]["id"] for x in seg]
        L.ramp = all(x[2].get("ramp") for x in seg)
        L.maxspeed, L.turn = w["maxspeed"], w["turn_lanes"]
        L.id = "l" + min(L.ways) + "_%d_%d" % tuple(np.round(L.p[0]).astype(int))
        L.urban = urb.contains(Point(L.at(L.length / 2))) and L.kind not in D.get("rural_kinds", [])       # a motorway through a town has shoulders, no kerbs
        links.append(L)
    links.sort(key=lambda l: l.id)
    # two carriageways of one street
    main = [l for l in links if l.kind != "service"]
    tree = STRtree([LineString(l.p) for l in main])
    for l in links:
        l.dual = False
        if l.oneway and l.kind != "service":
            q = Point(l.at(l.length / 2)).buffer(24)
            for j in tree.query(q):
                o = main[j]
                if o is not l and o.oneway and o.name == l.name and q.intersects(LineString(o.p)):
                    s = LineString(o.p).project(Point(l.at(l.length / 2)))
                    if o.heading(s) @ l.heading(l.length / 2) < -.8:
                        l.dual = True
    bed = bed_of(P, X.buffer(400))
    for l in links:
        if l.bridge or l.kind == "service":
            room = None
        else:
            q = LineString(l.p[len(l.p) // 8: max(len(l.p) // 8 + 2, len(l.p) - len(l.p) // 8)])
            near = btree.query(q.buffer(16))
            d = [q.distance(blds[j]) for j in near if blds[j].area > 30 and q.distance(blds[j]) > 3]
            if d:                                                # the usual clearance along the street, not that of one porch
                step = [min([l.p2(s).distance(blds[j]) for j in near if blds[j].area > 30] or [99]) for s in np.arange(l.length * .1, l.length * .9 + .1, 8)]
                room = float(np.percentile([x for x in step if x > 3] or [99], 25)) - RULES["min_pavement"]
            else:
                room = None
        l.prof = [(a, b, profile(w, b - a if len(l.seg) == 1 else l.length, l.urban, l.dual, room), rev) for a, b, w, rev in l.seg]
        l.prof = steady.hold(l.prof, name=l.name, oneway=l.oneway, slug=slug, ways=[w["id"] for _, _, w, _ in l.seg])   # rt/streets: steady centre line, kerbs measured on aerial photographs
        if l.bridge:                                             # a bridge keeps shoulders but never parking
            pass
        ul, ur = np.zeros(len(l.s)), np.zeros(len(l.s))
        for a, b, p, _ in l.prof:
            k = (l.s >= a - 1e-6) & (l.s <= b + 1e-6)
            ul[k], ur[k] = p["ul"], p["ur"]
        if len(l.prof) > 1:                                      # widening over about 24 m
            n = 6
            ker = np.ones(2 * n + 1) / (2 * n + 1)
            ul, ur = (np.convolve(np.pad(a, n, mode="edge"), ker, "valid") for a in (ul, ur))
        l.ul, l.ur = ul, ur
        l.surveyed = bool(bed is not None and not l.bridge and l.kind != "service" and fit(l, bed))
        l.poly = l.strip(l.ul, l.ur)
    # service lanes: cut where they run through houses
    for l in links:
        if l.kind == "service":
            h = [blds[j] for j in btree.query(l.poly) if blds[j].intersects(l.poly)]
            if h:
                l.poly = l.poly.difference(unary_union(h).buffer(.6))
    # junctions
    node = {}
    for l in main:
        for e, i in ((0, 0), (1, -1)):
            node.setdefault(key(l.p[i]), []).append((l, e))
    cross = []
    for k, a in sorted(node.items()):
        if len(a) < 3 or any(l.bridge for l, _ in a):
            continue
        t = [l.t[min(3, len(l.t) - 1)] if e == 0 else l.t[-min(4, len(l.t))] for l, e in a]
        if max(abs(x[0] * y[1] - x[1] * y[0]) for x in t for y in t) > .57:
            cross.append(k)
    parent = {k: k for k in cross}

    def find(k):
        while parent[k] != k:
            k = parent[k]
        return k
    for l in main:
        a, b = key(l.p[0]), key(l.p[-1])
        if a in parent and b in parent and l.length < 27 and a != b:
            parent[max(find(a), find(b))] = min(find(a), find(b))
    clusters = {}
    for k in cross:
        clusters.setdefault(find(k), []).append(k)
    sig = [q["xy"] for q in P.points if q["tags"].get("highway") == "traffic_signals"]
    stop = [q["xy"] for q in P.points if q["tags"].get("highway") == "stop"]
    zeb = [q for q in P.points if q["tags"].get("highway") == "crossing" and q["tags"].get("crossing:markings") != "no" and q["tags"].get("crossing") != "unmarked"]
    zxy = np.array([q["xy"] for q in zeb])
    juncs = []
    for root, ks in sorted(clusters.items()):
        c = np.mean(ks, 0)
        arms, inner = [], []
        for k in ks:
            for l, e in node[k]:
                if key(l.p[0]) in ks and key(l.p[-1]) in ks:
                    if l not in inner:
                        inner.append(l)
                else:
                    arms.append((l, e))
        ov = [Point(k).buffer(2) for k in ks]
        al = [l for l, _ in arms] + inner
        disc = Point(c).buffer(45)
        for i, a in enumerate(al):
            for b in al[i + 1:]:
                if a is b:
                    continue
                g = a.poly.intersection(b.poly)
                if g.is_empty:
                    continue
                q = np.array(g.centroid.coords[0])
                ta, tb = (l.heading(LineString(l.p).project(Point(q))) for l in (a, b))
                if abs(ta[0] * tb[1] - ta[1] * tb[0]) > .5:
                    ov.append(g.intersection(disc))
        J = unary_union(ov).convex_hull.buffer(.8)
        signal = any(math.dist(q, c) < 24 or J.distance(Point(q)) < 16 for q in sig)
        rec = {"id": "j_%d_%d" % tuple(np.round(c).astype(int)), "centre": c.round(2).tolist(), "area": J, "signal": signal, "arms": [], "inner": [l.id for l in inner]}
        best = min(RANK[l.kind.replace("_link", "")] for l, _ in arms) if arms else 9
        for l, e in arms:
            s = l.s if e == 0 else l.s[::-1]
            d = np.array([J.distance(Point(q)) for q in (l.p if e == 0 else l.p[::-1])[:40]])
            out = np.nonzero(d > .05)[0]
            m = abs(s[out[0]] - s[0]) if len(out) else l.length / 2
            m = min(m + 1.2, l.length / 2)                       # distance from the link end to the near edge of the crossing
            w0 = l.length - m if e else m
            hd = l.heading(w0) * (1 if e else -1)                # towards the junction
            q = l.at(w0)
            stp = any(math.dist(x, q) < 16 for x in stop)
            lo = l.ul if e else -l.ur
            has = l.urban and (signal or (len(zxy) and np.hypot(*(zxy - q).T).min() < 11))
            pf = l.prof[-1 if e else 0]
            inc = [(u, w, d2) for u, w, d2 in pf[2]["lanes"] if d2 == (1 if (e == 1) != pf[3] else -1) or d2 == 0]
            if pf[3]:
                inc = [(-u, w, d2) for u, w, d2 in inc]
            rec["arms"].append({"link": l.id, "end": e, "s_edge": round(float(w0), 2), "heading": hd.round(4).tolist(), "crossing": bool(has), "incoming": len(inc) if not (l.oneway and e == 0) else 0,
                                "control": "signal" if signal else "stop" if stp or (RANK[l.kind.replace("_link", "")] > best and len(arms) > 2) else "none"})
        juncs.append(rec)
    return D, P, links, juncs, blds, btree


def carriageways(links, juncs, r=5.0, bed=None):
    """Union of all ground-level carriageways with rounded kerb returns at the corners. bed = surveyed kerb line, used wherever it exists."""
    if bed is not None and links:
        X = box(*unary_union([l.poly for l in links]).buffer(30).bounds)
        bed = bed.intersection(X).buffer(0)
        extra = [l.poly.buffer(.02) for l in links if not l.bridge and l.kind != "service" and not l.surveyed]
        main = unary_union([bed, *extra]) if extra else bed
        main = main.buffer(.4, quad_segs=3).buffer(-.4, quad_segs=3)
        svc = unary_union([l.poly.buffer(.02) for l in links if not l.bridge and l.kind == "service"])
        allr = unary_union([main, svc]).buffer(-.3).buffer(.3, quad_segs=2)
        return main.simplify(.05), allr.simplify(.05)
    g = [l.poly for l in links if not l.bridge and l.kind != "service"] + [j["area"].buffer(-.8) for j in juncs]
    main = unary_union([x.buffer(.02) for x in g])
    main = main.buffer(r, quad_segs=6).buffer(-r, quad_segs=6)
    svc = unary_union([l.poly.buffer(.02) for l in links if not l.bridge and l.kind == "service"])
    allr = unary_union([main, svc])
    allr = allr.buffer(1.5, quad_segs=3).buffer(-1.5, quad_segs=3).buffer(-.3).buffer(.3, quad_segs=2)
    return main.simplify(.03), allr.simplify(.03)


def network_json(links, juncs, H=None):
    """Plain file for the director and the vehicle tracks."""
    L = []
    for l in links:
        lanes = []
        for a, b, p, rev in l.prof:
            for u, w, d in p["lanes"]:
                lanes.append({"s0": round(a, 1), "s1": round(b, 1), "u": round(-u if rev else u, 2), "width": round(w, 2), "dir": -d if rev else d})
        z = [round(float(v), 2) for v in (l.z if hasattr(l, "z") else (H(l.p) if H else np.zeros(len(l.p))))]
        L.append({"id": l.id, "name": l.name, "kind": l.kind, "oneway": l.oneway, "bridge": l.bridge, "maxspeed": l.maxspeed, "turn_lanes": l.turn, "length": round(l.length, 2), "osm": l.ways,
                  "xyz": [[round(float(x), 2), round(float(y), 2), q] for (x, y), q in zip(l.p, z)], "lanes": lanes, "parking": [bool(l.prof[0][2]["pl"]), bool(l.prof[0][2]["pr"])]})
    J = [{**{k: v for k, v in j.items() if k != "area"}, "outline": [[round(x, 2), round(y, 2)] for x, y in j["area"].exterior.coords]} for j in juncs]
    return {"schema": "p992.network/1", "frame": "x east, y north, z up, metres; Godot = (x, z, -y)", "links": L, "junctions": J}


if __name__ == "__main__":
    slug = sys.argv[1]
    D, P, links, juncs, blds, _ = build(slug)
    m, a = carriageways(links, juncs, bed=bed_of(P))
    print(len(links), "links", sum(l.length for l in links if l.kind != "service") / 1000, "km", len(juncs), "junctions", sum(j["signal"] for j in juncs), "signalled")
    if "--plot" in sys.argv:
        from PIL import Image, ImageDraw
        x0, y0, x1, y1 = [float(v) for v in sys.argv[sys.argv.index("--plot") + 1].split(",")]
        k = 1500 / (x1 - x0)
        im = Image.new("RGB", (1500, int((y1 - y0) * k)), (190, 200, 170))
        d = ImageDraw.Draw(im)
        px = lambda c: [((x - x0) * k, (y1 - y) * k) for x, y, *_ in c]

        def poly(g, col, hole):
            for q in getattr(g, "geoms", [g]):
                if not q.is_empty and q.geom_type == "Polygon":
                    d.polygon(px(q.exterior.coords), fill=col)
                    for h in q.interiors:
                        d.polygon(px(h.coords), fill=hole)
        poly(a.intersection(box(x0, y0, x1, y1)), (90, 90, 95), (190, 200, 170))
        for l in links:
            if l.bridge:
                poly(l.poly, (120, 100, 90), 0)
        for b in blds:
            d.polygon(px(b.exterior.coords) if b.geom_type == "Polygon" else [(0, 0), (0, 0)], fill=(225, 205, 180))
        for j in juncs:
            d.line(px(j["area"].exterior.coords), fill=(255, 60, 60) if j["signal"] else (255, 200, 0), width=2)
        for l in links:
            for s0, s1, p, rev in l.prof:
                for u, w, dr in p["lanes"]:
                    d.line(px(l.at(np.linspace(s0, s1, 12), -u if rev else u)), fill=(255, 255, 255) if dr else (255, 220, 0))
        im.save(sys.argv[-1])
