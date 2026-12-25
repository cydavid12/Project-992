"""Metromover and Metrorail of downtown Miami and Brickell: true alignment -> track, heights, columns, stations.   python3 Runtime/mover/build.py [--sheet out.png]
In:  source_miami.json (the county's own transit feed), the set drive, the laser-measured bridge decks; when the city has been built also its lanes (cache/worldgen/miami/network.json),
     houses and ground. Out: godot/miami.json (kept in git), or cache/mover/miami.json when the built city was used. Godot metres: x east, y up, z south.
True: plan position (feed rounds to 1 m), station places, what crosses the drive and where. Heights: the tree finder of rt/nature took the guideway in the laser scan for a row of trees
(trees_miami.json.gz: five times as many on the line as beside it), so its "tree heights" there are the top of the real structure; a robust fit follows them. Between them: street and decks
5.1 m free, 9 % slope for the mover, 4 % for the railway, level stations. These false trees stand IN the track: they are listed in the result as `not_trees` (index in the tile's list)."""
import gzip, json, os, sys
import numpy as np
from pyproj import Transformer
from scipy.ndimage import gaussian_filter1d
from scipy.sparse import coo_matrix, vstack, diags
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(os.path.dirname(H))
SRC = json.load(open(f"{H}/source_miami.json")); STEP = 3.0
LAT = 1.95                                                   # half the distance of two mover tracks
KIND = {"mover": dict(depth=1.35, car=3.6, grade=.09, over=7.0, least=6.2, span=26.0), "metrorail": dict(depth=2.05, car=4.0, grade=.04, over=8.6, least=7.4, span=30.0)}
RIVER = (-770.0, -705.0, 20.5)                              # y from, y to (north axis) of the ship channel between x -3500 and -2990; the least height of the underside
SIGN = {"Miami Worldcenter": "PARK WEST", "Adrienne Arsht Center": "OMNI", "Wilkie D Ferguson": "STATE PLAZA"}     # older public names: no companies or persons on signs

_t = Transformer.from_crs(4326, "+proj=tmerc +lat_0=25.776693 +lon_0=-80.161792 +k=1 +x_0=0 +y_0=0 +datum=WGS84 +units=m", always_xy=True)
xy = lambda c: np.stack(_t.transform(*np.array(c, float)[:, :2].T), -1)
arc = lambda q: np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]


def resample(q, st=STEP, closed=False):
    if closed: q = np.r_[q, q[:1]]
    s = arc(q); keep = np.r_[True, np.diff(s) > .01]; q, s = q[keep], s[keep]; n = max(int(round(s[-1] / st)), 2); t = np.linspace(0, s[-1], n + 1); o = np.stack([np.interp(t, s, q[:, k]) for k in range(q.shape[1])], -1)
    return o[:-1] if closed else o


def smooth(q, sig, closed=False): return np.stack([gaussian_filter1d(q[:, k], sig / STEP, mode="wrap" if closed else "nearest") for k in range(q.shape[1])], -1)


def tangents(q, closed=False):
    d = np.roll(q, -1, 0) - np.roll(q, 1, 0) if closed else np.gradient(q, axis=0)
    return d / np.maximum(np.hypot(*d.T), 1e-9)[:, None]


def soft(q, sig, closed=False):
    """Gaussian smoothing that keeps the ends of an open line (mirrored through them)."""
    if closed: return smooth(q, sig, True)
    k = min(len(q) - 1, int(4 * sig / STEP)); a, b = 2 * q[0] - q[k:0:-1], 2 * q[-1] - q[-2:-k - 2:-1]
    return smooth(np.r_[a, q, b], sig)[k:k + len(q)]


def lane(q, off, closed=False):
    """Line moved to its right by off (one value or one per point)."""
    t = tangents(q, closed); return q + np.stack([t[:, 1], -t[:, 0]], -1) * np.broadcast_to(off, (len(q),))[:, None]


def join(*parts):
    out = [np.asarray(parts[0], float)]
    for p in parts[1:]:
        p = np.asarray(p, float); k = int(np.argmin(np.hypot(*(p - out[-1][-1]).T))); out.append(p[k + 1:])
    return np.concatenate(out)


def tracks():
    """Running lines, one per direction: right-hand traffic, the outer ones round downtown against the clock, the inner one with it (order of the feed's points)."""
    m = {k: xy(v) for k, v in SRC["mover"].items()}
    for k in m: m[k] = m[k][np.r_[True, np.hypot(*np.diff(m[k], axis=0).T) > .5]]
    inner = join(m["inner_a"], m["inner_b"]); inner = inner[:-1] if np.hypot(*(inner[0] - inner[-1])) < 8 else inner
    # the outer lines come in two halves that overlap on the west side
    omni = join(m["omni_in"], m["omni_out"]); bric = join(m["brickell_in"], m["brickell_out"])
    single = lambda q: ((q[:, 0] > -3415) & (q[:, 0] < -3040) & (q[:, 1] < -340) & (q[:, 1] > -532)) | ((np.abs(q[:, 1] + 415) < 90) & (q[:, 0] < -3395))      # Third Street and Miami Avenue: one track each
    T = []
    for name, q, closed in (("omni", omni, False), ("brickell", bric, False), ("inner", inner, True)):
        q = soft(resample(q, STEP, closed), 7.0, closed); q = resample(q, STEP, closed); off = np.where(single(q), 0.0, LAT); s = np.arange(len(q)) * STEP
        if name == "omni": off = np.where(np.hypot(q[:, 0] + 2872, q[:, 1] - 285) < 45, .35 * LAT, off)      # the two arms of the junction north of the ring stand alone
        if not closed:                                        # turning back: leave on the track of arrival, then change over
            run = len(q) * STEP - STEP; w = 1 - 2 * np.clip((s - 15) / 26, 0, 1); w = w * w * w * .5 - 1.5 * w; off = off * w if name else off; off[s > run - 1] = LAT
        off = gaussian_filter1d(off, 5.0, mode="wrap" if closed else "nearest"); T.append(dict(name=name, kind="mover", closed=closed, q=soft(lane(q, off, closed), 3.0, closed)))
    g = resample(xy(SRC["metrorail"])); g = soft(g, 14.0); g = resample(g)
    for n, a in (("rail_south", 1), ("rail_north", -1)):
        q = lane(g[::a], 2.15); T.append(dict(name=n, kind="metrorail", closed=False, q=q))
    for t in T: t["q"] = resample(t["q"], STEP, t["closed"])
    return T


class Site:
    def __init__(self):
        p = json.load(open(f"{R}/Runtime/director/paths/miami.json")); L = np.array(p["line"]); self.path = np.c_[L[:, 0], -L[:, 2]]; self.pz = L[:, 1]; self.pt = cKDTree(self.path)
        k = np.where(self.pz < 3.6)[0][::10]; self.low = cKDTree(self.path[k]); self.lz = self.pz[k]
        b = [q for q in json.load(open(f"{R}/Runtime/worldgen/districts/miami_measured.json"))["bridges"] if "line" in q]
        pts = []; half = []
        for q in b:
            l = np.array(q["line"]); 
            if len(l) < 2: continue
            n = max(int(arc(l[:, :2])[-1] / 2), 1); s = arc(l[:, :2]); t = np.linspace(0, s[-1], n + 1); pts.append(np.stack([np.interp(t, s, l[:, k]) for k in range(3)], -1))
        self.deck = np.concatenate(pts); self.dt = cKDTree(self.deck[:, :2]); self.roads = self.houses = self.geo = None; self.used = []
        f = f"{R}/cache/worldgen/miami/network.json"
        if os.path.exists(f):
            from shapely.geometry import LineString, Polygon; from shapely.strtree import STRtree
            net = json.load(open(f)); g = []
            for l in net["links"]:
                c = np.array(l.get("line") or l.get("xyz") or l["xy"], float); u = [w["u"] for w in l.get("lanes", [])] or [0.0]
                if len(c) > 1: g.append((LineString(c[:, :2]).buffer(max(map(abs, u)) + 1.9, cap_style=2), float(c[:, 2].mean()) if c.shape[1] > 2 else 0.0))
            self.roads = (STRtree([a for a, _ in g]), g); self.used.append("lanes")
            h = json.load(open(f"{R}/cache/worldgen/miami/buildings.json"))["buildings"]; h = [(Polygon(q["footprint"]).buffer(0), q) for q in h if len(q["footprint"]) > 2]; self.houses = (STRtree([a for a, _ in h]), h); self.used.append("houses")
        try:
            sys.path.insert(0, f"{R}/World"); import geo; self.geo = geo.Place("wg-miami"); self.used.append("ground")
        except Exception: pass

    def ground(self, q):
        if self.geo is not None: return np.clip(self.geo.height(q), -.5, 6.0)
        d, k = self.low.query(q, k=24); w = 1 / (d + 40) ** 2; return (self.lz[k] * w).sum(1) / w.sum(1)

    def scanned(self, Q):
        """Tops the laser scan saw near the line: place, height of the running surface."""
        d = json.load(gzip.open(f"{R}/Runtime/worldgen/districts/trees_miami.json.gz"))["tiles"]; self.trees = [(k, i, *t[:3]) for k, v in d.items() for i, t in enumerate(v["trees"])]; X = np.array([t[2:5] for t in self.trees]); r, i = cKDTree(Q).query(X[:, :2]); f = r < 6.5
        river = (X[:, 1] > -800) & (X[:, 1] < -705) & (X[:, 0] < -2990); g = np.where(river, 0.3, self.ground(X[:, :2])); return X[f, :2], (X[:, 2] + g - .35)[f]

    def under(self, q, r=8.0, high=99.0):
        """Highest measured deck or street of the drive within r metres that lies below `high` (else -99), and the lowest one above it (else 99)."""
        lo, hi = np.full(len(q), -99.0), np.full(len(q), 99.0)
        for tree, z in ((self.dt, self.deck[:, 2]), (self.pt, self.pz)):
            for i, k in enumerate(tree.query_ball_point(q, r)):
                k = z[k]; a, b = k[k < high], k[k >= high]
                if len(a): lo[i] = max(lo[i], a.max())
                if len(b): hi[i] = min(hi[i], b.min())
        return lo, hi

    def on_road(self, q, r, above=None):
        """Would a column of radius r at q stand in a lane, on a raised deck or in the way of the drive?"""
        if self.pt.query(q)[0] < 3.6 + r: return True
        d, k = self.dt.query(q)
        if d < 5.5 + r: return True
        if above is not None and above.query(q)[0] < 1.75 + r: return True
        if self.roads:
            from shapely.geometry import Point
            c = Point(q).buffer(r); return any(self.roads[1][i][0].intersects(c) for i in self.roads[0].query(c))
        return False


def trace(q, closed, low, top, flat_, X, Z, grade):
    """Best chain of heights through the scanned tops along one line (dynamic programming, 12 m by 0.15 m): most tops within half a metre, no slope over the limit."""
    m = 4; n = len(q) // m; bins = np.arange(4.0, 34.0, .15); at = np.arange(n) * m; r, i = cKDTree(q).query(X); f = r < 6.0; node = np.minimum(np.round(i[f] / m).astype(int), n - 1); C = np.zeros((n, len(bins)))
    np.add.at(C, node, -np.exp(-((bins[None] - Z[f][:, None]) / .55) ** 2)); C = np.maximum(C, -4.0)
    C += .30 * np.abs(bins[None] - flat_[at][:, None]) ** .5 + 50.0 * np.maximum(low[at][:, None] - bins[None], 0) + 50.0 * np.maximum(bins[None] - top[at][:, None], 0)
    k = int(grade * m * STEP / .15); D = C[0].copy(); back = np.zeros((n, len(bins)), int)
    for a in range(1, n):
        best = np.full(len(bins), 1e9)
        for d in range(-k, k + 1):
            v = np.full(len(bins), 1e9); v[max(d, 0):len(bins) + min(d, 0)] = D[max(-d, 0):len(bins) - max(d, 0)] + .012 * abs(d); g = v < best; best[g] = v[g]; back[a][g] = d
        D = best + C[a]
    j = int(np.argmin(D)); z = np.zeros(n)
    for a in range(n - 1, -1, -1): z[a] = bins[j]; j -= back[a][j]
    return np.interp(np.arange(len(q)), at, z)


def heights(T, S, stations):
    """One height for every track point: least squares with one-sided limits, tightened in rounds. Tracks beside each other share their height."""
    for kind in ("mover", "metrorail"):
        K = KIND[kind]; tt = [t for t in T if t["kind"] == kind]; at = np.cumsum([0] + [len(t["q"]) for t in tt]); Q = np.concatenate([t["q"] for t in tt]); n = len(Q); G = S.ground(Q); low = G + K["least"]; flat_ = G + K["over"]; sx, sz = S.scanned(Q); town = ((Q[:, 1] > -480) | (Q[:, 1] < -1100)) & ~((Q[:, 0] > -2580) & (Q[:, 1] > 1030) & (Q[:, 1] < 1330))
        u, top = S.under(Q, high=11.5 if kind == "mover" else 99.0); low = np.maximum(low, np.where(u > -90, u + 5.15 + K["depth"], -99)); top = top - 1.6 - K["car"] - .15; top = np.where(town & (kind == "mover"), np.minimum(top, np.maximum(flat_ + 1.6, low + .6)), top)      # the mover goes under the high ramps by I-95; away from the river and I-395 it keeps its usual height, taller things there are trees and the railway
        x0, x1 = (-3500, -2990)
        w = (Q[:, 1] > RIVER[0]) & (Q[:, 1] < RIVER[1]) & (Q[:, 0] > x0) & (Q[:, 0] < x1); low[w] = np.maximum(low[w], RIVER[2] + K["depth"])
        if kind == "metrorail":                                    # the railway passes over the mover
            M = np.concatenate([t["q"] for t in T if t["kind"] == "mover"]); Z = np.concatenate([t["z"] for t in T if t["kind"] == "mover"]); d, k = cKDTree(M).query(Q); near = d < 6.5; low[near] = np.maximum(low[near], Z[k[near]] + KIND["mover"]["car"] + .9 + K["depth"])
        rows = []; A = lambda i, j, v, m: coo_matrix((v, (i, j)), (m, n))
        E = []; g2 = []
        for a, t in zip(at, tt):
            m = len(t["q"]); i = np.arange(m) + a
            if t["closed"]: p, q_, r = np.roll(i, 1), i, np.roll(i, -1); g2.append(np.c_[i, np.roll(i, -1)])
            else: p, q_, r = i[:-2], i[1:-1], i[2:]; g2.append(np.c_[i[:-1], i[1:]])
            E.append(np.c_[p, q_, r])
        E = np.concatenate(E); g2 = np.concatenate(g2); m = len(E); bend = A(np.tile(np.arange(m), 3), E.T.ravel(), np.r_[np.ones(m), -2 * np.ones(m), np.ones(m)], m) * 45.0
        pr = np.array(sorted(cKDTree(Q).query_pairs(5.0))); pr = pr[np.abs(pr[:, 0] - pr[:, 1]) > 6]; U = np.concatenate([tangents(t["q"], t["closed"]) for t in tt]); far = np.abs(((Q[pr[:, 0]] - Q[pr[:, 1]]) * U[pr[:, 0]]).sum(1)); pr, far = pr[far < 1.6], far[far < 1.6]; m = len(pr); tie = A(np.tile(np.arange(m), 2), pr.T.ravel(), np.r_[np.ones(m), -np.ones(m)], m) * 3.0
        lev = []
        for s in stations:
            if s["kind"] == kind:
                i = np.where(np.hypot(*(Q - s["at"]).T) < s["half"] + 4)[0]; lev += [(i[0], j) for j in i[1:]]
        lev = np.array(lev); m = len(lev); flat = A(np.tile(np.arange(m), 2), lev.T.ravel(), np.r_[np.ones(m), -np.ones(m)], m) * 2.0
        for _ in range(900):                                       # the grade limit carries every height to its neighbours
            old = low.copy(); f = K["grade"] * .9 * STEP
            for i, j in ((g2[:, 0], g2[:, 1]), (g2[:, 1], g2[:, 0])): np.maximum.at(low, j, low[i] - f)
            for i, j in ((pr[:, 0], pr[:, 1]), (pr[:, 1], pr[:, 0])): np.maximum.at(low, j, low[i] - far * K["grade"])
            for i, j in ((lev[:, 0], lev[:, 1]), (lev[:, 1], lev[:, 0])): np.maximum.at(low, j, low[i])
            if np.abs(low - old).max() < 1e-4: break
        for _ in range(900):                                       # and the ceiling under a ramp reaches out the same way
            old = top.copy(); f = K["grade"] * .85 * STEP
            for i, j in ((g2[:, 0], g2[:, 1]), (g2[:, 1], g2[:, 0])): np.minimum.at(top, j, top[i] + f)
            if np.abs(top - old).max() < 1e-4: break
        low = np.minimum(low, top - .1); way = np.concatenate([gaussian_filter1d(trace(Q[a:a + len(t["q"])], t["closed"], low[a:a + len(t["q"])], top[a:a + len(t["q"])], flat_[a:a + len(t["q"])], sx, sz, K["grade"]), 9.0, mode="wrap" if t["closed"] else "nearest") for a, t in zip(at, tt)]); want = np.minimum(np.maximum(low, way), top - .1); base = vstack([bend, tie, flat, diags(np.full(n, .5))]).tocsr(); rhs = np.r_[np.zeros(base.shape[0] - n), want * .5]; N0 = base.T @ base; b0 = base.T @ rhs; z = low.copy(); hold = np.zeros(n); cap = np.zeros(n); steep = np.zeros(len(g2)); sg = np.ones(len(g2))
        for it in range(90):
            hold = np.where(z < low + .02, np.maximum(hold * 1.5, 1.0), hold * .5); hold = np.minimum(hold, 4e3); cap = np.where(z > top, np.minimum(np.maximum(cap * 1.5, 1.0), 4e3), cap * .5); dz = z[g2[:, 1]] - z[g2[:, 0]]; lim = K["grade"] * STEP; bad = np.abs(dz) > lim * .97; steep = np.minimum(np.where(bad, np.maximum(steep * 1.4, 4.0), steep * .6), 1e4); sg = np.sign(dz)
            D = A(np.tile(np.arange(len(g2)), 2), g2.T.ravel(), np.r_[-np.ones(len(g2)), np.ones(len(g2))], len(g2)).tocsr(); N = N0 + diags(hold + cap) + D.T @ diags(steep) @ D; b = b0 + hold * (low + .05) + cap * np.minimum(top, 90) + D.T @ (steep * sg * lim * .95); z = spsolve(N.tocsc(), b)
        r, i = cKDTree(Q).query(sx); f = r < 2.2; e = np.abs(z[i[f]] - sz[f]); print(f"{kind}: {(e < 1).sum()} of {f.sum()} scanned tops within 1 m of the track, median difference of those {np.median(e[e < 1]):.2f} m")
        for a, t in zip(at, tt):
            m = len(t["q"]); t["z"] = z[a:a + m]; t["g"] = G[a:a + m]; t["low"] = low[a:a + m]; t["top"] = top[a:a + m]


def clash(T):
    """Worst place under a high ramp: metres of the train inside the clearance."""
    return max(float((t["z"] - t["top"]).max()) for t in T)


def visible(T, S):
    for t in T: t["d"] = S.pt.query(t["q"])[0]


def pieces(T):
    """What is built: each running line once. A line that lies on an earlier one is left out there."""
    done = []; out = []
    for t in T:
        q = t["q"]; n = len(q); ok = np.ones(n, bool)
        if t["name"] in ("rail_south", "rail_north"): ok &= t["d"] < 620.0
        for d in done:
            if d["kind"] == t["kind"]: ok &= cKDTree(d["q"]).query(q)[0] > .9
        if not t["closed"] and t["kind"] == "mover": ok[-int(18 / STEP):] &= True
        i = 0
        while i < n:
            if ok[i]:
                j = i
                while j + 1 < n and ok[j + 1]: j += 1
                if j - i > 3: out.append(dict(track=t["name"], kind=t["kind"], a=max(i - 1, 0), b=min(j + 1, n - 1), ring=bool(t["closed"] and i == 0 and j == n - 1)))
                i = j + 1
            i += 1
        done.append(t)
    return out


def columns(T, P, S, stations):
    """Columns every span along the first track of each pair; a pair shares one column, wide roads get a portal (two legs outside the lanes)."""
    out = []; by = {t["name"]: t for t in T}
    for kind in ("mover", "metrorail"):
        K = KIND[kind]; built = []; mv = cKDTree(np.concatenate([t["q"] for t in T if t["kind"] == "mover"])) if kind == "metrorail" else None      # railway columns do not stand on the mover
        for p in P:
            if p["kind"] != kind: continue
            t = by[p["track"]]; q, z = t["q"], t["z"]; tan = tangents(q, t["closed"]); built.append((p, t, q, z, tan))
        A = np.concatenate([q[p["a"]:p["b"] + 1] for p, t, q, z, tan in built]); At = np.concatenate([tan[p["a"]:p["b"] + 1] for p, t, q, z, tan in built]); Az = np.concatenate([z[p["a"]:p["b"] + 1] for p, t, q, z, tan in built]); Ag = np.concatenate([t["g"][p["a"]:p["b"] + 1] for p, t, q, z, tan in built])
        Ai = np.concatenate([np.full(p["b"] - p["a"] + 1, i) for i, (p, *_) in enumerate(built)]); tree = cKDTree(A); have = np.zeros(len(A), bool); base = 0
        for i, (p, t, q, z, tan) in enumerate(built):
            m = p["b"] - p["a"] + 1; last = -1e9; k = 0
            while k < m:
                j = base + k; s = k * STEP
                if have[j]: last = s; k += 1; continue
                if s - last < K["span"] * .92: k += 1; continue
                best = None
                for back in range(0, 9):                       # move back, or on, until the foot stands free
                    for dd in ((-back, back) if back else (0,)):
                        kk = k + dd
                        if not 0 <= kk < m or (kk * STEP - last < 9.0 and last > -1e8): continue
                        c = A[base + kk]; u = At[base + kk]; nr = np.array([u[1], -u[0]])
                        mates = [w for w in tree.query_ball_point(c, 6.2) if abs((A[w] - c) @ u) < 1.6 and abs(At[w] @ u) > .93 and abs(Az[w] - Az[base + kk]) < .4]
                        lat = [(A[w] - c) @ nr for w in mates]; a, b = min(lat + [0]), max(lat + [0]); mid = (a + b) / 2; r = .62 if kind == "mover" else .85; w2 = (b - a) / 2
                        foot = [mid]
                        fine = not S.on_road(c + nr * mid, r, mv)
                        if not fine and back >= 3:
                            for sh in np.arange(1.0, 2.6, .5):         # column beside the middle: the head reaches over
                                for sgn in (1, -1):
                                    if not fine and not S.on_road(c + nr * (mid + sgn * sh), r, mv): foot = [mid + sgn * sh]; fine = True
                        if not fine and back >= 5:
                            for l1 in np.arange(3.5, 15, 1.5):
                                for l2 in np.arange(3.5, 15, 1.5):
                                    if l1 + l2 < 24 and not fine and not S.on_road(c + nr * (mid - l1), r, mv) and not S.on_road(c + nr * (mid + l2), r, mv): foot = [mid - l1, mid + l2]; fine = True
                        if fine: best = (kk, c, u, nr, mid, w2, foot, r); break
                    if best: break
                if best is None: k += 1; continue                      # a longer span
                kk, c, u, nr, mid, w2, foot, r = best; j = base + kk; o = c + nr * mid; feet = [c + nr * f for f in foot]
                out.append(dict(kind=kind, x=o[0], y=o[1], top=Az[j] - K["depth"], g=float(min(S.ground(np.array(feet)))), yaw=float(np.arctan2(u[1], u[0])), w=w2 + (1.35 if kind == "mover" else 1.7), r=r, feet=[f - mid for f in foot]))
                for w in tree.query_ball_point(o, w2 + 3.2):
                    if abs((A[w] - o) @ u) < 4.6: have[w] = True
                last = kk * STEP; k = kk + 1
            base += m
    return out


def stations_of(T):
    out = []; seen = []
    for n, net, lo, la in SRC["stations"]:
        kind = "mover" if net == "Metromover" else "metrorail"; c = xy([[lo, la]])[0]
        if n in ("College / Bayside", "Biscayne Bd@E Flagler St") or n == "Culmer" or any(k == kind and np.hypot(*(c - o)) < 40 for k, o in seen): continue
        seen.append((kind, c)); q = np.concatenate([t["q"] for t in T if t["kind"] == kind]); u = np.concatenate([tangents(t["q"], t["closed"]) for t in T if t["kind"] == kind]); k = np.argmin(np.hypot(*(q - c).T)); d = u[k]; nr = np.array([d[1], -d[0]])
        near = np.where((np.abs((q - q[k]) @ d) < 3) & (np.abs((q - q[k]) @ nr) < 6.5))[0]; lat = (q[near] - q[k]) @ nr; mid = (lat.min() + lat.max()) / 2; at = q[k] + nr * mid
        out.append(dict(name=SIGN.get(n, n.split(" Ctr")[0].split("/")[0].upper() + (" CENTER" if "Ctr" in n else "")), kind=kind, at=at, dir=d, w=float((lat.max() - lat.min()) / 2), half=15.0 if kind == "mover" else 42.0))
    return out


def stops(T, stations):
    """Where trains stop, metres along each running line."""
    for t in T:
        o = []; n = len(t["q"])
        for s in stations:
            if s["kind"] != t["kind"]: continue
            d = np.hypot(*(t["q"] - s["at"]).T); i = 0
            while i < n:
                if d[i] < 9:
                    j = i
                    while j + 1 < n and d[j + 1] < 9: j += 1
                    o.append(round((i + int(np.argmin(d[i:j + 1]))) * STEP, 1)); i = j
                i += 1
        t["stops"] = sorted(o)


def not_trees(T, P, S):
    """Scan "trees" that would stand in the track: trunk or crown within the car's width."""
    by = {t["name"]: t for t in T}; Q = np.concatenate([np.c_[by[p["track"]]["q"], by[p["track"]]["z"], by[p["track"]]["g"]][p["a"]:p["b"] + 1] for p in P]); r, i = cKDTree(Q[:, :2]).query(np.array([t[2:4] for t in S.trees])); out = {}
    for (k, n, x, y, h), d, j in zip(S.trees, r, i):
        if d < 2.9 and h + Q[j, 3] > Q[j, 2] - 2.2: out.setdefault(k, []).append(n)
    print("trees of the scan that are the guideway itself or grow into it:", sum(map(len, out.values()))); return out


def crossings(T, S):
    from shapely.geometry import LineString
    out = []; seen = []
    for t in T:
        l = LineString(t["q"])
        for i in range(len(S.path) - 1):
            c = l.intersection(LineString(S.path[i:i + 2]))
            if c.is_empty: continue
            c = np.array(c.centroid.coords[0]); k = int(np.argmin(np.hypot(*(t["q"] - c).T))); out.append(dict(track=t["name"], km=round((i * 5 + float(np.hypot(*(c - S.path[i])))) / 1000, 3), x=round(float(c[0]), 1), z=round(-float(c[1]), 1), clear=round(float(t["z"][k] - KIND[t["kind"]]["depth"] - S.pz[i]), 2)))
    return sorted(out, key=lambda q: q["km"])


def main():
    S = Site(); T = tracks(); st = stations_of(T); heights(T, S, st); visible(T, S); P = pieces(T); print("trains under the high ramps, metres short of clearance: %.2f" % clash(T)); C = columns(T, P, S, st); stops(T, st); X = crossings(T, S); N = not_trees(T, P, S)
    st = [s for s in st if S.pt.query(s["at"])[0] < 520]
    for s in st:
        q = np.concatenate([t["q"] for t in T if t["kind"] == s["kind"]]); z = np.concatenate([t["z"] for t in T if t["kind"] == s["kind"]]); s["z"] = float(z[np.argmin(np.hypot(*(q - s["at"]).T))]); s["g"] = float(S.ground(s["at"][None])[0]); s["near"] = float(S.pt.query(s["at"])[0])
    r = lambda v, k=2: round(float(v), k)
    out = dict(schema="p992.mover/1", place="miami", axes="Godot metres: x east, y up, z south; y of a line is the top of its running surface", credit=SRC["source"], checked_with=S.used, step=STEP,
               tracks=[dict(name=t["name"], kind=t["kind"], closed=t["closed"], stops=t["stops"], line=[[r(a), r(z), r(-b)] for (a, b), z in zip(t["q"], t["z"])]) for t in T],
               pieces=[dict(track=p["track"], a=p["a"], b=p["b"], ring=p["ring"]) for p in P],
               columns=[[c["kind"][0:5] == "metro", r(c["x"]), r(c["top"]), r(-c["y"]), r(c["g"]), r(c["yaw"], 4), r(c["w"]), c["r"], [r(f) for f in c["feet"]]] for c in C],
               stations=[dict(name=s["name"], kind=s["kind"], x=r(s["at"][0]), y=r(s["z"]), z=r(-s["at"][1]), ground=r(s["g"]), yaw=r(np.arctan2(s["dir"][1], s["dir"][0]), 4), w=r(s["w"]), half=s["half"], near=r(s["near"], 0)) for s in st], crossings=X, not_trees=N)
    f = f"{R}/cache/mover/miami.json" if S.used else f"{H}/godot/miami.json"; os.makedirs(os.path.dirname(f), exist_ok=True); json.dump(out, open(f, "w"), separators=(",", ":"))
    for t in T: dz = np.abs(np.diff(t["z"])) / STEP; print(f"{t['name']:11s} {len(t['q']) * STEP / 1000:5.2f} km  y {t['z'].min():5.1f} to {t['z'].max():5.1f}  steepest {dz.max() * 100:4.1f} %  worst below its limit {max(0, (t['low'] - t['z']).max()):.2f} m  stops {len(t['stops'])}")
    print(len(P), "pieces", round(sum((p["b"] - p["a"]) * STEP for p in P)), "m;", len(C), "columns,", sum(len(c["feet"]) > 1 for c in C), "portals; stations", len(st), "; used", S.used or "no built city"); [print("  crosses the drive", x) for x in X]
    if S.houses:
        from shapely.geometry import LineString
        for t in T:
            b = LineString(t["q"]).buffer(1.5); h = [S.houses[1][i][1] for i in S.houses[0].query(b) if S.houses[1][i][0].intersection(b).area > 3]; print("  houses under or in", t["name"], [(q["id"], round(q["top"], 1)) for q in h][:20])
    if "--sheet" in sys.argv: sheet(sys.argv[sys.argv.index("--sheet") + 1], T, C, S, st, P)


def sheet(f, T, C, S, st, P):
    import matplotlib; matplotlib.use("agg"); import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(30, 22)); 
    for n, (x0, x1, y0, y1) in enumerate([(-3300, -2350, 650, 1450), (-3500, -2500, -650, 500), (-3500, -2850, -1950, -600)]):
        a = fig.add_subplot(2, 3, n + 1); a.plot(*S.path.T, "k-", lw=1); a.plot(*S.deck[:, :2].T, "c,")
        for t in T: a.plot(*t["q"].T, lw=.8)
        for c in C:
            n_ = np.array([np.sin(c["yaw"]), -np.cos(c["yaw"])]); a.plot(*np.array([np.array([c["x"], c["y"]]) + n_ * q for q in c["feet"]]).T, "ro-", ms=3)
        for s in st: a.text(*s["at"], s["name"], fontsize=7)
        a.set_xlim(x0, x1); a.set_ylim(y0, y1); a.set_aspect("equal")
    for n, t in enumerate(T[:3] + T[3:4]):
        a = fig.add_subplot(4, 2, 5 + n); s = np.arange(len(t["q"])) * STEP; a.plot(s, t["z"]); a.plot(s, t["low"], lw=.6); a.plot(s, t["g"]); a.plot(t["stops"], np.interp(t["stops"], s, t["z"]), "k^"); a.set_title(t["name"])
    fig.savefig(f, dpi=60)


if __name__ == "__main__": main()
