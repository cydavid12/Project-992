"""Small mesh kit for the hand-made Miami landmarks. Axes as in Godot: x right, y up, z towards the viewer; plans are (x, z) in metres.
Every corner carries: UV metres (along the wall to the right as seen from outside, height), UV2 (kind of surface, its number), CUSTOM0 (square root of the colour, roughness),
COLOR (height above the ledge the flood lamps stand on / 64 m, their strength, their tint, metal). Height above the ledge is linear, so the lamp's fall-off is exact on any triangle."""
import json, math, os
import numpy as np, shapely, mapbox_earcut
from shapely.geometry import Polygon

KIND = dict(paint=0, stone=1, stucco=2, glass=3, plain=4, tiles=5, mesh=6, lamp=7, louvre=8, roof=9)


class Solid:
    def __init__(self): self.a = {k: [] for k in ("v", "n", "uv", "uv2", "base", "col")}; self.ledge = 0.0; self.flood = 0.0; self.tint = 0.0

    def light(self, ledge, flood=None, tint=None):
        self.ledge = ledge
        if flood is not None: self.flood = flood
        if tint is not None: self.tint = tint

    def tris(self, P, N, uv, mat):
        """P, N: (n, 3, 3); uv (n, 3, 2); mat: (kind, (r, g, b) linear, roughness, metal, number)."""
        P, N, uv = np.asarray(P, float).reshape(-1, 3, 3), np.asarray(N, float).reshape(-1, 3, 3), np.asarray(uv, float).reshape(-1, 3, 2)
        c = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); ok = np.linalg.norm(c, axis=1) > 2e-7; P, N, uv, c = P[ok], N[ok], uv[ok], c[ok]
        if not len(P): return
        back = np.einsum("ij,ij->i", c, N.mean(1)) > 0; o = np.where(back[:, None], [0, 2, 1], [0, 1, 2]); r = np.arange(len(P))[:, None]      # Godot: front faces turn clockwise
        P, N, uv = P[r, o], N[r, o], uv[r, o]; k, rgb, ro, me, num = mat; n = len(P)
        self.a["v"].append(P); self.a["n"].append(N); self.a["uv"].append(uv); self.a["uv2"].append(np.broadcast_to([KIND[k], num], (n, 3, 2)).astype(float))
        self.a["base"].append(np.broadcast_to([*np.sqrt(np.clip(rgb, 0, 1)), ro], (n, 3, 4)).astype(float))
        h = np.clip((P[..., 1] - self.ledge) / 64.0, 0, 1); self.a["col"].append(np.stack([h, np.full_like(h, self.flood), np.full_like(h, self.tint), np.full_like(h, me)], -1))

    def flat(self, P, n, mat):
        P = np.asarray(P, float).reshape(-1, 3, 3); n = np.asarray(n, float); n = n / np.linalg.norm(n)
        uv = P[..., [0, 2]] if abs(n[1]) > .75 else np.stack([P[..., 0] * n[2] - P[..., 2] * n[0], P[..., 1]], -1)
        self.tris(P, np.broadcast_to(n, P.shape), uv, mat)

    def quad(self, a, b, c, d, n, mat): self.flat([[a, b, c], [a, c, d]], n, mat)

    def box(self, x0, x1, y0, y1, z0, z1, mat, skip=""):
        v = lambda x, y, z: (x, y, z)
        for s, n, q in (("r", (1, 0, 0), [(x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)]), ("l", (-1, 0, 0), [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)]), ("t", (0, 1, 0), [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)]),
                        ("b", (0, -1, 0), [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)]), ("f", (0, 0, 1), [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]), ("k", (0, 0, -1), [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)])):
            if s not in skip: self.quad(*q, n, mat)

    def cap(self, poly, y, mat, up=True):
        for g in geoms(poly):
            v, t = triangulate(g); P = np.stack([v[t][..., 0], np.full(t.shape, float(y)), v[t][..., 1]], -1); self.flat(P, (0, 1 if up else -1, 0), mat)

    def wall(self, ring, y0, y1, mat, ring1=None, smooth=32.0, each=None, u0=0.0):
        """Closed wall over a plan ring, to `ring1` (same number of corners) at the top. each(mid, normal, length) may give another material for one edge, or None to leave it out."""
        a, b, n, na, nb, cum = edges(ring, smooth); t = np.asarray(turned(ring, ring1) if ring1 is not None else clock(ring)); tb = np.roll(t, -1, 0); m = len(a)
        lean = np.zeros(m) if ring1 is None else -np.einsum("ij,ij->i", (t + tb) / 2 - (a + b) / 2, n) / (y1 - y0)
        p3 = lambda q, y: np.c_[q[:, 0], np.full(m, float(y)), q[:, 1]]; n3 = lambda q: (lambda w: w / np.linalg.norm(w, axis=1, keepdims=True))(np.c_[q[:, 0], lean, q[:, 1]])
        A, B, D, E = p3(a, y0), p3(b, y0), p3(t, y1), p3(tb, y1); NA, NB = n3(na), n3(nb); L = np.linalg.norm(b - a, axis=1); s0, s1 = cum + u0, cum + L + u0; o = np.ones(m)
        P = np.stack([np.stack([A, B, E], 1), np.stack([A, E, D], 1)], 1); N = np.stack([np.stack([NA, NB, NB], 1), np.stack([NA, NB, NA], 1)], 1)
        U = np.stack([np.stack([np.c_[s0, o * y0], np.c_[s1, o * y0], np.c_[s1, o * y1]], 1), np.stack([np.c_[s0, o * y0], np.c_[s1, o * y1], np.c_[s0, o * y1]], 1)], 1)
        if each is None: self.tris(P, N, U, mat); return
        for i in range(m):
            q = each((a[i] + b[i]) / 2, n[i], L[i])
            if q is not None: self.tris(P[i], N[i], U[i], mat if q is True else q)

    def prism(self, ring, y0, y1, mat, top=None, bottom=None, ring1=None, **k):
        self.wall(ring, y0, y1, mat, ring1, **k)
        if top: self.cap(Polygon(ring if ring1 is None else ring1), y1, top)
        if bottom: self.cap(Polygon(ring), y0, bottom, False)

    def band(self, ring, y0, y1, out, mat, inner=0.0):
        """A ledge round the building: standing `out` proud of the ring."""
        p = Polygon(ring); g = p.buffer(out, join_style="mitre"); h = p.buffer(-inner - .02, join_style="mitre"); q = np.asarray(g.exterior.coords)[:-1]
        self.wall(q, y0, y1, mat); r = g.difference(h); self.cap(r, y1, mat); self.cap(r, y0, mat, False)

    def turn(self, profile, cx, cz, mat, seg=24, crisp=40.0, phase=0.0):
        """Turned body: profile [(radius, height)] from the bottom up."""
        p = np.asarray(profile, float); a = phase + np.arange(seg + 1) * 2 * math.pi / seg; c, s = np.cos(a), np.sin(a)
        d = np.diff(p, axis=0); nr = np.c_[d[:, 1], -d[:, 0]]; nr /= np.maximum(np.linalg.norm(nr, axis=1, keepdims=True), 1e-9)
        for i in range(len(d)):
            j0 = nr[i - 1] + nr[i] if i and nr[i - 1] @ nr[i] > math.cos(math.radians(crisp)) else nr[i]; j1 = nr[i + 1] + nr[i] if i + 1 < len(d) and nr[i + 1] @ nr[i] > math.cos(math.radians(crisp)) else nr[i]
            j0, j1 = j0 / np.linalg.norm(j0), j1 / np.linalg.norm(j1); v = lambda q: np.stack([cx + q[0] * c, np.full(seg + 1, q[1]), cz + q[0] * s], 1); n = lambda j: np.stack([j[0] * c, np.full(seg + 1, j[1]), j[0] * s], 1)
            A, B, NA, NB = v(p[i]), v(p[i + 1]), n(j0), n(j1); r = max(p[i][0], p[i + 1][0]); ua = -a * r; ta, tb = np.c_[ua, np.full(seg + 1, p[i][1])], np.c_[ua, np.full(seg + 1, p[i + 1][1])]; f, g = slice(0, -1), slice(1, None)
            self.tris(np.concatenate([np.stack([A[f], A[g], B[g]], 1), np.stack([A[f], B[g], B[f]], 1)]), np.concatenate([np.stack([NA[f], NA[g], NB[g]], 1), np.stack([NA[f], NB[g], NB[f]], 1)]), np.concatenate([np.stack([ta[f], ta[g], tb[g]], 1), np.stack([ta[f], tb[g], tb[f]], 1)]), mat)

    def rod(self, p, q, r, mat, seg=6, r1=None):
        p, q = np.asarray(p, float), np.asarray(q, float); d = (q - p) / np.linalg.norm(q - p); e = np.cross(d, [0, 0, 1.0] if abs(d[2]) < .9 else [1.0, 0, 0]); e /= np.linalg.norm(e); f = np.cross(d, e); a = np.arange(seg + 1) * 2 * math.pi / seg
        N = np.cos(a)[:, None] * e + np.sin(a)[:, None] * f; A, B = p + N * r, q + N * (r if r1 is None else r1); L = np.linalg.norm(q - p); u = a * r
        self.tris(np.concatenate([np.stack([A[:-1], A[1:], B[1:]], 1), np.stack([A[:-1], B[1:], B[:-1]], 1)]), np.concatenate([np.stack([N[:-1], N[1:], N[1:]], 1), np.stack([N[:-1], N[1:], N[:-1]], 1)]),
                  np.concatenate([np.stack([np.c_[u[:-1], 0 * u[1:]], np.c_[u[1:], 0 * u[1:]], np.c_[u[1:], 0 * u[1:] + L]], 1), np.stack([np.c_[u[:-1], 0 * u[1:]], np.c_[u[1:], 0 * u[1:] + L], np.c_[u[:-1], 0 * u[1:] + L]], 1)]), mat)

    def panel(self, o, n, W, y0, y1, mat, holes=(), depth=.3, glass=None, frame=None, reveal=None, u0=0.0):
        """Flat wall with real openings. o: (x, z) of its left end as seen from outside, n: outward (x, z). holes: polygons in (metres along, height)."""
        n = np.asarray(n, float) / np.linalg.norm(n); r = np.array([n[1], -n[0]]); o = np.asarray(o, float); N = (n[0], 0, n[1])
        at = lambda q, d=0.0: np.stack([o[0] + r[0] * q[..., 0] - n[0] * d, q[..., 1], o[1] + r[1] * q[..., 0] - n[1] * d], -1); uv = lambda q: np.stack([q[..., 0] + u0, q[..., 1]], -1); full = lambda s: np.broadcast_to(N, s + (3,))
        H = [Polygon(h) for h in holes]; w = Polygon([(0, y0), (W, y0), (W, y1), (0, y1)])
        for g in geoms(w.difference(shapely.union_all(H)) if H else w):
            v, t = triangulate(g); q = v[t]; self.tris(at(q), full(q.shape[:2]), uv(q), mat)
        for h in H:
            c = np.asarray(h.exterior.coords); c = c if h.exterior.is_ccw else c[::-1]; a, b = c[:-1], c[1:]; e = b - a; L = np.linalg.norm(e, axis=1); m = np.c_[-e[:, 1], e[:, 0]] / np.maximum(L, 1e-9)[:, None]       # into the opening
            A0, B0, A1, B1 = at(a), at(b), at(a, depth), at(b, depth); M = np.c_[m[:, 0] * r[0], m[:, 1], m[:, 0] * r[1]]; M3 = np.stack([M] * 3, 1); s = np.cumsum(L) - L; z = 0 * L
            self.tris(np.concatenate([np.stack([A0, B0, B1], 1), np.stack([A0, B1, A1], 1)]), np.concatenate([M3, M3]), np.concatenate([np.stack([np.c_[s, z], np.c_[s + L, z], np.c_[s + L, z + depth]], 1), np.stack([np.c_[s, z], np.c_[s + L, z + depth], np.c_[s, z + depth]], 1)]), reveal or mat)
            if glass:
                v, t = triangulate(h); q = v[t]; self.tris(at(q, depth), full(q.shape[:2]), uv(q), glass)
            if frame:                                                           # frame round the pane, middle post and cross bars; frame = (material, width, posts, bars)
                fm, fw, posts, bars = frame; x0, b0, x1, b1 = h.bounds; bars_ = [h.difference(h.buffer(-fw, join_style="mitre"))]
                bars_ += [shapely.box(x0 + (x1 - x0) * (i + 1) / (posts + 1) - fw / 2, b0, x0 + (x1 - x0) * (i + 1) / (posts + 1) + fw / 2, b1).intersection(h) for i in range(posts)]
                bars_ += [shapely.box(x0, b0 + (b1 - b0) * (i + 1) / (bars + 1) - fw / 2, x1, b0 + (b1 - b0) * (i + 1) / (bars + 1) + fw / 2).intersection(h) for i in range(bars)]
                for g in geoms(shapely.union_all(bars_)):
                    if g.area > 1e-4: v, t = triangulate(g); q = v[t]; self.tris(at(q, depth - .06), full(q.shape[:2]), uv(q), fm)

    def move(self, dx=0, dy=0, dz=0): [p.__iadd__(np.array([dx, dy, dz], float)) for p in self.a["v"]]; return self

    def count(self): return sum(len(p) for p in self.a["v"])

    def write(self, path):
        q = {k: np.concatenate(v).reshape(-1, v[0].shape[-1]) for k, v in self.a.items()}
        rec = np.concatenate([np.round(q["v"], 3), np.round(q["n"], 2), np.round(q["uv"], 3), np.round(q["uv2"], 2), np.round(q["base"], 2), np.round(q["col"], 3)], 1).astype(np.float32)
        _, first, inv = np.unique(np.ascontiguousarray(rec).view(np.dtype((np.void, rec.dtype.itemsize * rec.shape[1]))).ravel(), return_index=True, return_inverse=True)
        head, off = dict(material="ST_solid", vertices=len(first), indices=len(inv), at={}), 0; os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".bin", "wb") as f:
            for k, t in (("v", "<f4"), ("n", "<f4"), ("uv", "<f4"), ("uv2", "<f4"), ("col", "u1"), ("base", "u1"), ("i", "<i4")):
                a = inv.ravel() if k == "i" else q[k][first]; a = np.round(np.clip(a, 0, 1) * 255) if t == "u1" else a; b = np.ascontiguousarray(a, t).tobytes(); f.write(b); head["at"][k] = [off, len(b)]; off += len(b)
        json.dump(dict(surfaces=[head]), open(path + ".json", "w")); return len(inv) // 3, q["v"]


def geoms(g): return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > 1e-6]


def triangulate(p):
    rings = [np.asarray(p.exterior.coords)[:-1, :2]] + [np.asarray(i.coords)[:-1, :2] for i in p.interiors]; v = np.concatenate(rings)
    return v, mapbox_earcut.triangulate_float64(v, np.cumsum([len(r) for r in rings]).astype(np.uint32)).reshape(-1, 3).astype(int)


def clock(ring):
    """The ring in the order in which one walks to the right seen from outside."""
    r = np.asarray(ring, float); r = r[:-1] if np.allclose(r[0], r[-1]) else r; x, z = r[:, 0], r[:, 1]
    return r[::-1] if (x * np.roll(z, -1) - np.roll(x, -1) * z).sum() > 0 else r


def turned(ring, other):
    r = np.asarray(ring, float); o = np.asarray(other, float); x, z = r[:, 0], r[:, 1]; return o[::-1] if (x * np.roll(z, -1) - np.roll(x, -1) * z).sum() > 0 else o


def edges(ring, smooth):
    a = clock(ring); b = np.roll(a, -1, 0); d = b - a; L = np.linalg.norm(d, axis=1); n = np.c_[-d[:, 1], d[:, 0]] / np.maximum(L, 1e-9)[:, None]; pv, nx = np.roll(n, 1, 0), np.roll(n, -1, 0); c = math.cos(math.radians(smooth))
    j = lambda o: (lambda w: w / np.linalg.norm(w, axis=1, keepdims=True))(np.where((np.einsum("ij,ij->i", n, o) > c)[:, None], n + o, n)); return a, b, n, j(pv), j(nx), np.cumsum(L) - L


def rect(u, v, w, h): return [(u, v), (u + w, v), (u + w, v + h), (u, v + h)]


def arch(u, v, w, h, seg=10):
    r = w / 2; return [(u, v), (u + w, v)] + [(u + r + r * math.cos(a), v + h - r + r * math.sin(a)) for a in np.linspace(0, math.pi, seg + 1)]


def rounded(x, z, hx, hz, r, seg=6):
    return np.array([(x + sx * (hx - r) + r * math.cos(a), z + sz * (hz - r) + r * math.sin(a)) for sx, sz, a0 in ((1, 1, 0), (-1, 1, .5), (-1, -1, 1), (1, -1, 1.5)) for a in np.linspace(a0 * math.pi, (a0 + .5) * math.pi, seg + 1)])


def ngon(x, z, across, n=8): r = across / 2 / math.cos(math.pi / n); return np.array([(x + r * math.cos((i + .5) * 2 * math.pi / n), z + r * math.sin((i + .5) * 2 * math.pi / n)) for i in range(n)])
