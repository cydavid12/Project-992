"""What the car meets on the set path, measured in the built tiles (.glb): surface under the path, steps, wrong surfaces, holes in the parapets. Used by wg_check.py.

    python3 Runtime/worldgen/wg_drive.py miami 7.9 8.1        # table of one stretch, every metre
"""
import json
import os
import sys

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402

T = 256
ROAD = {"asphalt", "road_concrete", "asphalt_lot", "grating"}                          # the car may drive on these
FLAT = ROAD | {"pavement", "plaza", "concrete_lot", "grass", "pitch", "dune", "sand", "pool", "ballast", "gutter", "kerb", "seawall"}
RAIL = {"concrete", "barrier"}
STEP = .04                                                                 # metres of height change between two samples 0.5 m apart beyond the slope around them
OFF = .12                                                                  # the path's height may differ from the surface by this
REACH = 22.0                                                               # how far to the side an edge is looked for


def path(slug, step=.5):
    """Path every half metre: (s, points x, y north, z, unit heading)."""
    f = os.path.join(C.ROOT, "Runtime", "director", "paths", slug + ".json")
    if not os.path.exists(f):
        return None
    L = np.array(json.load(open(f))["line"], float)
    L = np.vstack([L, L[:1]])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(L[:, [0, 2]], axis=0).T))]
    q = np.arange(0, s[-1], step)
    p = np.stack([np.interp(q, s, L[:, 0]), -np.interp(q, s, L[:, 2]), np.interp(q, s, L[:, 1])], 1)
    a, b = np.clip(q - 2, 0, s[-1]), np.clip(q + 2, 0, s[-1])
    t = np.stack([np.interp(b, s, L[:, 0]) - np.interp(a, s, L[:, 0]), -np.interp(b, s, L[:, 2]) + np.interp(a, s, L[:, 2])], 1)
    return q, p, t / np.maximum(np.hypot(*t.T), 1e-9)[:, None]


class Faces:
    """Triangles of the ground and the bridges that are not upright, asked for by points in the plan."""

    def __init__(self, slug, tiles, read):
        V, M, N = [], [], []
        for i, j in tiles:
            f = C.out(slug, "tiles", f"tile_{i}_{j}_lod0.glb")
            if not os.path.exists(f):
                continue
            for (node, mat), (v, f, _, _) in read(f)[0].items():
                leaf = node.startswith("bridge_leaf_")                     # the steel railing of a bascule leaf is its parapet
                mat = "barrier" if leaf and mat == "trim" else mat
                if (leaf or node in ("ground", "bridges")) and mat in FLAT | RAIL and len(f):
                    V.append(v[f].astype(float) + [i * T, 0, j * T])
                    M.append(np.full(len(f), mat, object))
                    N.append(np.full(len(f), leaf or node == "bridges"))
        q = np.concatenate(V) if V else np.zeros((0, 3, 3))
        self.x, self.y, self.z, self.m = q[..., 0], -q[..., 2], q[..., 1], np.concatenate(M) if M else np.zeros(0, object)
        self.deck = np.concatenate(N) if N else np.zeros(0, bool)
        a = (self.x[:, 1] - self.x[:, 0]) * (self.y[:, 2] - self.y[:, 0]) - (self.x[:, 2] - self.x[:, 0]) * (self.y[:, 1] - self.y[:, 0])
        k = np.abs(a) > 1e-5
        self.x, self.y, self.z, self.m, self.deck, self.a = self.x[k], self.y[k], self.z[k], self.m[k], self.deck[k], a[k]
        self.tree = shapely.STRtree(shapely.box(self.x.min(1), self.y.min(1), self.x.max(1), self.y.max(1)))

    def at(self, xy):
        """All faces over or under the points: (index of the point, height, material, part of a bridge)."""
        n, k = self.tree.query(shapely.points(xy))
        x, y, a = self.x[k], self.y[k], self.a[k]
        px, py = xy[n, 0], xy[n, 1]
        wa = ((x[:, 1] - px) * (y[:, 2] - py) - (x[:, 2] - px) * (y[:, 1] - py)) / a
        wb = ((x[:, 2] - px) * (y[:, 0] - py) - (x[:, 0] - px) * (y[:, 2] - py)) / a
        wc = 1 - wa - wb
        o = (wa > -1e-4) & (wb > -1e-4) & (wc > -1e-4)
        return n[o], (wa * self.z[k, 0] + wb * self.z[k, 1] + wc * self.z[k, 2])[o], self.m[k][o], self.deck[k][o]


def under(F, p):
    """The surface the car stands on at every point: of all flat faces the topmost of the storey nearest to the path. (height, material, on a bridge); nan where there is none within 4 m."""
    n, z, m, b = F.at(p[:, :2])
    k = np.isin(m, list(FLAT)) & (np.abs(z - p[n, 2]) < 4)
    n, z, m, b = n[k], z[k], m[k], b[k]
    h, w, d = np.full(len(p), np.nan), np.full(len(p), "", object), np.zeros(len(p), bool)
    near = np.full(len(p), 1e9)
    np.minimum.at(near, n, np.abs(z - p[n, 2]))
    base = np.full(len(p), np.nan)
    k = np.abs(z - p[n, 2]) <= near[n] + 1e-9
    base[n[k]] = z[k]
    k = np.abs(z - base[n]) < .6                                           # what lies a little higher covers it
    for a in np.nonzero(k)[0]:
        i = n[a]
        if not h[i] >= z[a]:
            h[i], w[i], d[i] = z[a], m[a], b[a]
    return h, w, d


def rails(F, p, t, h):
    """Per point and side: distance at which the surface ends in a drop without a parapet before it, else nan."""
    r = np.stack([t[:, 1], -t[:, 0]], 1)
    d = np.arange(0, REACH, .1)
    out = np.full((len(p), 2), np.nan)
    for side, sg in enumerate((-1, 1)):
        for a in range(0, len(p), 400):                                    # in portions: memory
            q = p[a:a + 400]
            xy = (q[:, None, :2] + r[a:a + 400, None] * sg * d[None, :, None]).reshape(-1, 2)
            n, z, m, _ = F.at(xy)
            i, c = n // len(d), n % len(d)
            rel = z - h[a:a + 400][i]                                     # one deck: its cross fall is nought, so heights are relative to the car's surface
            wall, floor = np.zeros((len(q), len(d)), bool), np.zeros((len(q), len(d)), bool)
            k = np.isin(m, list(RAIL)) & (rel > .4) & (rel < 3.5)
            wall[i[k], c[k]] = True
            k = (rel > -.9) & (rel < 1.5)
            floor[i[k], c[k]] = True
            stop = ~floor
            stop[:, :-3] &= ~floor[:, 1:-2] & ~floor[:, 2:-1] & ~floor[:, 3:]          # a joint of 30 cm is no drop
            first = np.where(stop.any(1), stop.argmax(1), 10 ** 6)
            w1 = np.where(wall.any(1), wall.argmax(1), 10 ** 6)
            e = (first < 10 ** 6) & (w1 > first)
            out[a:a + 400, side][e] = d[first[e]]
    return out


def spans(k, join):
    """Runs of True, joined over holes up to `join` samples: first and last index."""
    i = np.nonzero(k)[0]
    if not len(i):
        return []
    c = np.nonzero(np.diff(i) > join)[0]
    return list(zip(np.r_[i[0], i[c + 1]], np.r_[i[c], i[-1]]))


def check(slug, tiles, read, fault):
    """Reports faults of the drive inside the given tiles; returns numbers for the summary."""
    P = path(slug)
    if P is None:
        return {}
    s, p, t = P
    tiles = set(tiles)
    k = np.array([(int(a), int(b)) in tiles for a, b in np.stack([np.floor(p[:, 0] / T), np.floor(-p[:, 1] / T)], 1)])
    if not k.any():
        return {}
    F = Faces(slug, sorted({(a + x, b + y) for a, b in tiles for x in (-1, 0, 1) for y in (-1, 0, 1)}), read)
    s, p, t = s[k], p[k], t[k]
    h, w, deck = under(F, p)
    say = lambda a, b: "km %.3f to %.3f" % (s[a] / 1000, s[b] / 1000)
    at = lambda i: [round(float(p[i, 0])), round(float(p[i, 1]))]
    ok = np.isfinite(h)
    for a, b in spans(~ok, 6):
        fault("hole in the drive", at(a), f"{say(a, b)}: no surface within 4 m of the path")
    for a, b in spans(ok & ~np.isin(w, list(ROAD)), 6):
        fault("drive on no road", at(a), f"{say(a, b)}: {', '.join(sorted(set(w[a:b + 1]) - ROAD - {''}))}")
    n, z, m, _ = F.at(p[:, :2])
    b = np.zeros(len(p), bool)
    r = z - h[n]
    b[n[np.isin(m, list(RAIL)) & (r > .2) & (r < 1.6)]] = True
    for a, b2 in spans(b, 6):
        fault("wall across the drive", at(a), f"{say(a, b2)}: a parapet stands on the path")
    off = np.where(ok, p[:, 2] - h, 0)
    for a, b in spans(np.abs(off) > OFF, 20):
        i = a + int(np.abs(off[a:b + 1]).argmax())
        fault("path off the surface", at(i), f"{say(a, b)}: path {abs(off[i]):.2f} m {'above' if off[i] > 0 else 'below'} the surface at km {s[i] / 1000:.3f}")
    dz = np.diff(h)
    run = np.diff(s) < .6
    sl = np.array([np.nanmedian(np.r_[0, dz[max(0, i - 5):i + 6]]) if np.isfinite(dz[max(0, i - 5):i + 6]).any() else 0 for i in range(len(dz))])
    e = np.where(np.isfinite(dz) & run, dz - sl, 0)
    for a, b in spans(np.abs(e) > STEP, 3):
        i = a + int(np.abs(e[a:b + 1]).argmax())
        fault("step in the drive", at(i), f"{say(a, b + 1)}: {e[i]:+.2f} m, {w[i]} to {w[i + 1]}")
    q = np.nonzero(ok & deck)[0][::2]
    R = np.zeros((0, 2))
    if len(q):
        R = rails(F, p[q], t[q], h[q])
    for side, n in enumerate(("left", "right")):
        for a, b in spans(np.isfinite(R[:, side]), 2):
            i = a + (b - a) // 2
            fault("gap in a parapet", at(q[a]), f"{say(q[a], q[b])}, {n}: open edge {R[a:b + 1, side][np.isfinite(R[a:b + 1, side])].min():.1f} m from the path")
    return {"km of drive": round(len(s) / 2000, 1), "path above surface, median": round(float(np.median(off[ok])), 3) if ok.any() else None, "path off surface, most": round(float(np.abs(off).max()), 2)}


if __name__ == "__main__":
    from wg_check import read
    slug = sys.argv[1]
    a, b = (float(x) * 1000 for x in sys.argv[2:4])
    s, p, t = path(slug)
    k = (s >= a) & (s <= b)
    s, p, t = s[k], p[k], t[k]
    F = Faces(slug, sorted({(int(x) + i, int(y) + j) for x, y in np.unique(np.floor(np.c_[p[:, 0], -p[:, 1]] / T), axis=0) for i in (-1, 0, 1) for j in (-1, 0, 1)}), read)
    h, w, deck = under(F, p)
    R = rails(F, p, t, h)
    for i in range(0, len(s), 2):
        print("%8.4f  path %6.2f  surface %6.2f  %+5.2f  %-14s open left %4.1f right %4.1f" % (s[i] / 1000, p[i, 2], h[i], p[i, 2] - h[i], w[i], *R[i]))
