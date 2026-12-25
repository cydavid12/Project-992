"""What a driver sees under a bridge: how much sky each point loses, girders, drain pipes, painted columns, and the table the running app needs (Runtime/app/core/under.gd).

    python3 Runtime/worldgen/wg_under.py miami              after wg_tiles.py: cache/worlds/miami/under.json from the built decks
    python3 Runtime/worldgen/wg_under.py miami --scan       Runtime/app/core/under_miami.json from the laser scan alone (committed; used when the world has none)
Frame of the builder: x east, y north, z up. The table is in Godot metres (x, y up, z south).
"""
import base64
import json
import math
import os
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402

FREE = 2.5                                 # a deck this much above the road counts as a roof
REACH = 70.0                               # metres round a crossing that are dressed
EYE = 1.2                                  # height at which the lost sky is measured
CELL = 1.5                                 # metres per point of the shade map
ART = {"miami": [(16.30, 16.62)]}          # kilometres of the set path where the columns are painted (Overtown); elsewhere only rolled-over patches
MURALS = 8


def dirs(n=128):
    """Directions of a hemisphere, more of them where a level surface gets more light."""
    k = np.arange(n) + .5
    r, a = np.sqrt(k / n), k * math.pi * (3 - math.sqrt(5))
    return np.stack([r * np.cos(a), r * np.sin(a), np.sqrt(1 - k / n)], 1)


class Roofs:
    """Decks as short level plates. P: polygons, lo: height of the underside."""

    def __init__(self, plates):
        self.P = np.array([p for p, _ in plates], object)
        self.lo = np.array([z for _, z in plates], float)
        shapely.prepare(self.P)
        self.tree = shapely.STRtree(self.P) if len(self.P) else None

    def lost(self, q, n=128):
        """Share of the light of an even sky that the decks take from level ground at the points q (k, 3)."""
        q = np.asarray(q, float).reshape(-1, 3)
        r = np.zeros(len(q))
        if self.tree is None:
            return r
        D = dirs(n)
        for i in range(0, len(q), 400):
            p = q[i:i + 400]
            near = np.unique(self.tree.query(shapely.box(*(p[:, :2].min(0) - 60), *(p[:, :2].max(0) + 60))))
            hit = np.zeros((len(p), n), bool)
            for k in near:
                h = self.lo[k] - p[:, 2]
                up = h > .3
                if not up.any():
                    continue
                t = np.where(up, h, np.nan)[:, None] / D[None, :, 2]
                x, y = p[:, None, 0] + t * D[None, :, 0], p[:, None, 1] + t * D[None, :, 1]
                b = self.P[k].bounds
                m = ~hit & (x > b[0]) & (x < b[2]) & (y > b[1]) & (y < b[3])
                if m.any():
                    hit[m] = shapely.contains_xy(self.P[k], x[m], y[m])
            r[i:i + 400] = hit.mean(1)
        return r

    def over(self, q):
        """Height of the lowest underside above the points, or nan."""
        q = np.asarray(q, float).reshape(-1, 3)
        r = np.full(len(q), np.nan)
        if self.tree is None:
            return r
        a, b = self.tree.query(shapely.points(q[:, :2]), predicate="within")
        for i, k in zip(a, b):
            if self.lo[k] > q[i, 2] + .3:
                r[i] = np.fmin(r[i], self.lo[k])
        return r


def plates_built(g):
    r = []
    for l in g.bridges:
        if l.length < 1:
            continue
        s = np.linspace(0, l.length, max(2, int(l.length / 8) + 1))
        for a, b in zip(s, s[1:]):
            p = l.strip(l.ul - .42, l.ur + .42, a, b)
            if not p.is_empty:
                r.append((p, float(np.interp((a + b) / 2, l.s, l.z - l.depth))))
    return r


def plates_scan(slug, d=1.0):
    r = []
    for b in C.measured(slug)[0].get("bridges", []):
        if "line" not in b or len(b["line"]) < 2:
            continue
        q = np.array(b["line"], float)
        w = float(b.get("clear_width") or 9.0) / 2 + .42
        t = np.gradient(q[:, :2], axis=0)
        t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]
        n = np.c_[t[:, 1], -t[:, 0]]
        o = float(b.get("offset") or 0)
        A, B = q[:, :2] + n * (o - w), q[:, :2] + n * (o + w)
        for i in range(0, len(q) - 1, 2):
            j = min(i + 2, len(q) - 1)
            p = shapely.MultiPoint(np.r_[A[i:j + 1], B[i:j + 1]]).convex_hull
            if p.geom_type == "Polygon":
                r.append((p, float(q[i:j + 1, 2].mean()) - d))
    return r


def way_of(slug, step=2.0):
    """The set path: metres along it, points (x east, y north, z up)."""
    q = np.array(json.load(open(os.path.join(C.ROOT, "Runtime", "director", "paths", slug + ".json")))["line"], float)
    q = np.c_[q[:, 0], -q[:, 2], q[:, 1]]
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(q[:, :2], axis=0).T))]
    k = np.arange(0, s[-1], step)
    return k, np.stack([np.interp(k, s, q[:, i]) for i in range(3)], 1)


def runs(m, gap):
    r = []
    for i in np.nonzero(m)[0]:
        if r and i - r[-1][1] <= gap:
            r[-1][1] = i
        else:
            r.append([i, i])
    return r


def table(slug, plates, floor=None):
    """Everything the app needs, one entry per place where the drive goes under something."""
    k, w = way_of(slug)
    R = Roofs(plates)
    if R.tree is None:
        return []
    near = np.zeros(len(w), bool)
    i, _ = R.tree.query(shapely.points(w[:, :2]), predicate="dwithin", distance=16)
    near[i] = True
    lost, roof = np.zeros(len(w)), np.full(len(w), np.nan)
    e = w + [0, 0, EYE]
    lost[near] = R.lost(e[near])
    roof[near] = R.over(e[near]) - w[near, 2]
    roof[roof < FREE] = np.nan
    out = []
    G = lambda p: [round(float(p[0]), 2), round(float(p[2]), 2), round(float(-p[1]), 2)]
    for a, b in runs(np.isfinite(roof), 24):
        a0, b0 = max(0, a - 10), min(len(w) - 1, b + 10)
        q = w[a0:b0 + 1]
        t = np.gradient(q[:, :2], axis=0)
        t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]
        r = np.c_[t[:, 1], -t[:, 0]]
        # Shade map on the ground, for the soft dark and the dry road below.
        c = (q[:, :2].min(0) + q[:, :2].max(0)) / 2
        half = float(max(np.ptp(q[:, 0]), np.ptp(q[:, 1])) / 2 + 26)
        n = int(math.ceil(2 * half / CELL / 4) * 4)
        half = n * CELL / 2
        X, Y = np.meshgrid(c[0] - half + (np.arange(n) + .5) * CELL, c[1] + half - (np.arange(n) + .5) * CELL)
        p = np.c_[X.ravel(), Y.ravel()]
        idx = shapely.STRtree(shapely.points(q[:, :2])).nearest(shapely.points(p))
        z = q[idx, 2]
        m = R.lost(np.c_[p, z + .05], 96).reshape(n, n)
        dry = np.isfinite(R.over(np.c_[p, z + .05])).reshape(n, n)
        # Lamps hang under the lowest deck, left and right of the car, at least 1.2 m inside its edge.
        lamps, last = [], [-99.0, -99.0]
        for j in range(len(q)):
            for side, u in enumerate((-4.6, 4.6)):
                o = q[j, :2] + r[j] * u
                pt = np.r_[o, q[j, 2] + EYE][None]
                h = R.over(pt)[0]
                if not np.isfinite(h) or h - q[j, 2] < 3.5 or h - q[j, 2] > 11 or j * 2.0 - last[side] < 9:
                    continue
                ring = o + 1.2 * np.array([[1, 0], [-1, 0], [0, 1], [0, -1]])
                if np.isnan(R.over(np.c_[ring, np.full(4, q[j, 2] + EYE)])).any():
                    continue
                last[side] = j * 2.0
                lamps.append(G([*o, h]) + [round(float(t[j, 0]), 3), round(float(-t[j, 1]), 3)])
        # Edges of the lowest decks across the road: rain runs off there.
        edges = []
        U = {}
        for i_ in np.unique(R.tree.query(shapely.LineString(q[:, :2]).buffer(14))):
            if R.lo[i_] > q[:, 2].mean() + FREE:
                U.setdefault(round(R.lo[i_] / 2.5), []).append(i_)
        band = shapely.LineString(q[:, :2]).buffer(11, cap_style=2)
        for g in U.values():
            o = shapely.unary_union([R.P[i_].buffer(.05) for i_ in g]).boundary.intersection(band)
            for ln in getattr(o, "geoms", [o]):
                if ln.geom_type != "LineString" or ln.length < 2:
                    continue
                v = np.asarray(ln.segmentize(4.0).coords)[:, :2]
                d = np.gradient(v, axis=0)
                jj = shapely.STRtree(shapely.points(q[:, :2])).nearest(shapely.points(v))
                if np.mean(np.abs((d / np.maximum(np.hypot(*d.T), 1e-9)[:, None] * t[jj]).sum(1))) > .93 and ln.length > 30:
                    continue                                                # runs beside the lane, not across
                zz = float(np.mean(R.lo[g]))
                hid = np.isfinite(R.over(np.c_[v, np.full(len(v), q[:, 2].mean() + EYE)])) & (R.over(np.c_[v, np.full(len(v), q[:, 2].mean() + EYE)]) < zz - 1)
                if hid.mean() < .5 and zz - q[:, 2].mean() < 12:
                    edges.append([G([*p_, zz]) + [round(float(q[j_, 2]), 2)] for p_, j_ in zip(v, jj)])
        out.append({"from_m": round(float(k[a]), 1), "to_m": round(float(k[b] + 2), 1), "roof_m": round(float(np.nanmin(roof[a:b + 1])), 2),
                    "deep": round(float(lost[a:b + 1].max()), 3), "under_m": round(float(np.isfinite(roof[a:b + 1]).sum() * 2.0), 1),
                    "way": [G(p_) + [round(float(l_), 3), round(float(h_), 2) if np.isfinite(h_) else 0] for p_, l_, h_ in zip(q, lost[a0:b0 + 1], roof[a0:b0 + 1])],
                    "lamps": lamps, "edges": edges,
                    "map": {"x": round(float(c[0]), 2), "z": round(float(-c[1]), 2), "half": round(half, 2), "n": n, "low": round(float(q[:, 2].min()), 2), "high": round(float(q[:, 2].max()), 2),
                            "lost": base64.b64encode((m * 255 + .5).astype(np.uint8).tobytes()).decode(), "dry": base64.b64encode(np.packbits(dry)).decode()}})
    return out


# ------------------------------------------------------------ while the tiles are built
def prepare(g):
    """Where the set path passes under decks: points, and the decks as plates."""
    if not hasattr(g, "_under"):
        g._under = None
        if getattr(g, "way", None) is not None and g.bridges:
            R = Roofs(plates_built(g))
            k, w = way_of(g.D["slug"])
            h = R.over(w + [0, 0, EYE]) - w[:, 2]
            on = h > FREE
            if on.any():
                km = k[on] / 1000
                art = np.zeros(on.sum(), bool)
                for a, b in ART.get(g.D["slug"], []):
                    art |= (km >= a) & (km <= b)
                g._under = (R, shapely.STRtree(shapely.points(w[on][:, :2])), w[on], art)
    return g._under


def dress(g, m, B, lod):
    """Called once per tile after its decks stand in `m`. Writes into the "concrete" of the bridges what godot/shaders/under.gdshader reads:
    CUSTOM0 = (undersides: width; upright faces of a column: metres round it; else 0, height of the ground, undersides: sky lost in the middle; columns: height of the top, sky lost here 0..1)
    COLOR.a below 0.5 = marked: COLOR.r * 255 = number of the painting, 254 = pipe."""
    U = prepare(g) if lod == 0 else None
    if U is None:
        return
    R, tree, w, art = U
    near = lambda p, d: len(tree.query(shapely.points(p).buffer(d), predicate="intersects"))
    if not near(np.array([(B.bounds[0] + B.bounds[2]) / 2, (B.bounds[1] + B.bounds[3]) / 2]), REACH + 190):
        return
    P = m.parts.get("concrete", [])
    cols = []
    for k, (v, f, n, uv, uv2, col, c0) in enumerate(P):
        lo, hi = v.min(0), v.max(0)
        c = (lo + hi) / 2
        flat = n[:, 2] < -.9
        size = hi - lo
        if len(v) > 60 or flat.mean() > .6:                                 # undersides, quad by quad
            if not flat.any() or len(v) % 4 or np.abs(uv[:, :2] - v[:, :2]).max() < 1e-3:
                continue
            q = np.nonzero(flat)[0]
            keep = shapely.dwithin(shapely.multipoints(w[:, :2]), shapely.points(v[q, :2]), REACH)
            q = q[keep]
            if not len(q):
                continue
            i4 = q // 4
            mid = v.reshape(-1, 4, 3).mean(1)[i4]
            gz = g.H(mid[:, :2])
            un, inv = np.unique(i4, return_inverse=True)
            um = v.reshape(-1, 4, 3).mean(1)[un]
            c0[q, 0] = uv.reshape(-1, 4, 2)[..., 1].max(1)[i4]
            c0[q, 1] = gz
            c0[q, 2] = R.lost(np.c_[um[:, :2], g.H(um[:, :2]) + .1], 64)[inv]
            c0[q, 3] = np.maximum(R.lost(np.c_[v[q, :2], gz + .1], 64), .02)
        elif size[2] > 2.5 and max(size[0], size[1]) < 2.6 and near(c[:2], REACH):      # one box or drum from the ground up: a column
            gz = float(g.H(c[:2]))
            if gz < .05 or lo[2] > gz + .5:
                continue
            a = np.arctan2(v[:, 1] - c[1], v[:, 0] - c[0])
            r = float(np.hypot(v[:, 0] - c[0], v[:, 1] - c[1]).max())
            side = np.abs(n[:, 2]) < .5
            four = len(v) == 24
            if four:                                                        # each side of a box keeps its own flat picture
                fa = np.arctan2(n[:, 1], n[:, 0])
                a0 = float(np.round(fa[side][0], 3))
                turn = np.round((fa - a0) / (math.pi / 2)) % 4
                t = np.c_[-n[:, 1], n[:, 0]]
                along = ((v[:, :2] - c[:2]) * t).sum(1)
                wide = float(np.abs(along[side]).max() * 2)
                c0[:, 0] = np.where(side, turn * wide + along + wide / 2 + .001, 0)
                round_m = 4 * wide
            else:
                c0[:, 0] = np.where(side, (a % (2 * math.pi)) * r + .001, 0)
                round_m = 2 * math.pi * r
            d = np.maximum(np.hypot(*(v[:, :2] - c[:2]).T), 1e-3)[:, None]
            out = c[:2] + (v[:, :2] - c[:2]) / d * (d + .35)
            top = float(hi[2])
            c0[:, 1], c0[:, 2] = gz, top
            up = R.lost(np.c_[out, np.full(len(v), gz + .2)], 64)
            c0[:, 3] = np.where(v[:, 2] > gz + 1, np.maximum(up, .85), np.maximum(up, .02))
            key = C.rng(g.D["slug"], "under", round(float(c[0]), 1), round(float(c[1]), 1))
            i = tree.nearest(shapely.points(c[:2]))
            painted = bool(art[i]) and float(np.hypot(*(w[i, :2] - c[:2]))) < 45 and key.random() < .8
            if painted:
                col[:, 0], col[:, 1], col[:, 3] = key.integers(MURALS) / 255, round_m / 16, 0
            else:
                col[:, 0], col[:, 1], col[:, 3] = 1, key.random(), 1
            cols.append((c, r if not four else wide / 2, gz, top, key))
        else:                                                               # caps, sides, walls
            q = shapely.dwithin(shapely.multipoints(w[:, :2]), shapely.points(v[:, :2]), REACH)
            if q.any():
                c0[q, 1] = g.H(v[q, :2])
                c0[q, 3] = np.maximum(.55 * R.lost(np.c_[v[q, :2], np.full(q.sum(), 0.) + g.H(v[q, :2]) + .1], 64), .02)
    girders(g, m, B, R, tree, w)
    for c, h, gz, top, key in cols:                                        # a rain pipe down every second column
        if key.random() < .45:
            pipe(m, c, h, gz, top, key)


def girders(g, m, B, R, tree, w):
    """Concrete beams under decks that are high enough to keep 5.05 m free below them."""
    x0, y0, x1, y1 = B.bounds
    for l in g.bridges:
        if l.length < 12 or not l.poly.intersects(B):
            continue
        s = np.unique(np.r_[np.arange(0, l.length, 6.0), l.length])
        c = l.at((s[:-1] + s[1:]) / 2)
        own = (c[:, 0] >= x0) & (c[:, 0] < x1) & (c[:, 1] >= y0) & (c[:, 1] < y1)
        own &= shapely.dwithin(shapely.multipoints(w[:, :2]), shapely.points(c), REACH)
        if not own.any():
            continue
        lo = np.interp(s, l.s, l.z - l.depth)
        p = l.at(s)
        free = lo - g.H(p)
        for o in g.bridges:                                                # the next deck below counts as well
            if o is not l and o.poly.intersects(l.poly):
                t = np.array([shapely.line_locate_point(shapely.LineString(o.p), shapely.points(q)) for q in p])
                hit = shapely.dwithin(o.poly, shapely.points(p), 2)
                oz = np.interp(t, o.s, o.z)
                free = np.where(hit & (oz < lo - 1), np.minimum(free, lo - oz), free)
        deep = np.clip(np.minimum(free[:-1], free[1:]) - 5.1, 0, .9)
        own &= deep > .45
        ul, ur = np.interp(s, l.s, l.ul), np.interp(s, l.s, l.ur)
        width = float(np.mean(ur - ul))
        n = max(3, int(round(width / 2.7)) + 1)
        mid = (p[:-1] + p[1:]) / 2
        gz = g.H(mid)
        lost = R.lost(np.c_[mid, gz + .1], 48)
        # half a beam, from the deck down: (metres to the side, share of the depth)
        shape = [(.42, 0.0), (.42, .10), (.10, .24), (.10, .72), (.30, .86), (.30, 1.0)]
        shape = shape + [(-a, b) for a, b in shape[::-1]]
        for i in range(n):
            f = i / (n - 1)
            u = ul + .55 + (ur - ul - 1.1) * f
            for (a0, b0), (a1, b1) in zip(shape, shape[1:]):
                if b0 == b1 == 0:
                    continue
                d0, d1 = deep * b0, deep * b1
                A0, A1, D0, D1 = l.at(s[:-1], u[:-1] + a0), l.at(s[1:], u[1:] + a0), l.at(s[:-1], u[:-1] + a1), l.at(s[1:], u[1:] + a1)
                q = np.stack([np.c_[A0, lo[:-1] - d0], np.c_[A1, lo[1:] - d0], np.c_[D1, lo[1:] - d1], np.c_[D0, lo[:-1] - d1]], 1)[own][:, ::-1]
                h = math.hypot(a1 - a0, .8 * (b1 - b0))
                uv = np.stack([np.c_[s[:-1], 0 * s[1:] + i * 1.7], np.c_[s[1:], 0 * s[1:] + i * 1.7], np.c_[s[1:], 0 * s[1:] + i * 1.7 + h], np.c_[s[:-1], 0 * s[1:] + i * 1.7 + h]], 1)[own][:, ::-1]
                dark = np.clip(lost * (.70 + .5 * math.sin(math.pi * f)), .02, .97)
                m.quads("concrete", q, uv=uv, c0=np.c_[0 * gz, gz, 0 * gz, dark][own])


def pipe(m, c, h, gz, top, key):
    a = key.integers(4) * math.pi / 2
    r = .075
    o = np.array([c[0] + (h + r + .03) * math.cos(a), c[1] + (h + r + .03) * math.sin(a)])
    t = np.linspace(0, 2 * math.pi, 9)
    q, n = [], []
    for z0, z1, k in ((gz + .25, top, 1.0), (gz + 1.2, gz + 1.27, 1.5), (gz + 3.4, gz + 3.47, 1.5)):
        for a0, a1 in zip(t, t[1:]):
            e = [np.array([math.cos(x), math.sin(x)]) for x in (a0, a1)]
            q.append([[*(o + e[0] * r * k), z0], [*(o + e[1] * r * k), z0], [*(o + e[1] * r * k), z1], [*(o + e[0] * r * k), z1]])
            n.append([[*e[0], 0], [*e[1], 0], [*e[1], 0], [*e[0], 0]])
    v = np.array(q).reshape(-1, 3)
    m.add("concrete", v, (np.arange(len(q))[:, None] * 4 + np.array([[0, 1, 2, 0, 2, 3]])).reshape(-1, 3), n=np.array(n).reshape(-1, 3), uv=np.c_[v[:, 0] + v[:, 1], v[:, 2]], col=(254 / 255, 0, 0, 0), c0=np.c_[0 * v[:, 0], 0 * v[:, 0] + gz, 0 * v[:, 0] + top, 0 * v[:, 0] + .5])


def main():
    slug = sys.argv[1]
    if "--scan" in sys.argv:
        out, S = os.path.join(C.ROOT, "Runtime", "app", "core", "under_%s.json" % slug), table(slug, plates_scan(slug))
        src = "laser scan"
        for s in S:                                                         # no built deck to hang them on: a lamp in the air is worse than none
            s["lamps"] = []
    else:
        import wg_state
        g, _ = wg_state.load(slug)
        out, S = os.path.join(C.ROOT, "cache", "worlds", slug, "under.json"), table(slug, plates_built(g))
        src = "built decks"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump({"schema": "p992.under/1", "slug": slug, "from": src, "frame": "Godot metres: x east, y up, z south", "sites": S}, open(out, "w"), separators=(",", ":"))
    for s in S:
        print("km %.2f to %.2f: %.0f m under a roof of %.1f m, %.0f %% of the sky lost, %d lamps, %d edges" % (s["from_m"] / 1000, s["to_m"] / 1000, s["under_m"], s["roof_m"], 100 * s["deep"], len(s["lamps"]), len(s["edges"])))
    print(out, os.path.getsize(out), "bytes")


if __name__ == "__main__":
    main()
