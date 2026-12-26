"""Downtown and Brickell: whole houses on their real outline (every side, setbacks from the laser scan), not one front on a street line like the hotels.
Walls are flat sheets whose windows, reveals, panes and rooms shaders/tower_face.gdshader works out (one row of numbers per kind of wall, ROWS); what stands out from the
wall is real: balcony slabs and rails, fins, piers, ledges, canopies, steps, roof machines. A 40-storey tower is 3,000 to 12,000 triangles with three materials.
Local frame: x east, y up from the house's foot, z south, no turn; the outline runs with the outside on the right, so side k is side k of buildings.json."""
import math
import numpy as np
from fx.mesh import Mesh, lin, mixc
from fx.parts import rnd, dark
from fx import street as st
from fx.roads import room

PAINT, PRECAST, STONE, METAL, ROOF, SOFFIT, BRIGHT, LOUVRE = range(8)      # tower_solid: alpha * 8
NEAR = (0, 0.5)      # level 0 only, but not one of the small parts that end after 85 m (0, 0)
ROWS = []; _rows = {}
def kind(c, k): return [c[0], c[1], c[2], k / 8.0]


def row(bay, fh, D=0.0, rec=0.12, a=0.0, b=1.0, lo=0.0, hi=1.0, n=1, cross=0.0, mull=0.06, sp=0.0, F=(0.10, 0.15, 0.17), rough=0.05, frame=(0.3, 0.3, 0.3), use=0, slab=0.2, rail=0, gloss=0.0, streak=0.6,
        panel=(0, 0), joint=0.5, speck=0.06, second=(0.5, 0.5, 0.5), mode=0.0, ledge=0.0):
    """One kind of wall. bay, fh: metres; a..b share of the bay, lo..hi metres of the storey that are open; rec depth of the glass; D depth of the balcony in front;
    n panes per bay, cross height of a crossbar (share), sp share of the opening that is closed glass at its foot; use 0 flat, 1 office, 2 shop or lobby, 3 parking deck, 4 louvres; mode 0.5 second = band between the window rows, 1 second = closed panel;
    ledge: metres a ledge over the windows stands out, painted with its shade by the levels that have no real one."""
    v = (bay, fh, D, rec, a, b, lo / fh, min(hi / fh, 1.0), n, cross, mull, sp, *F[:3], rough, *frame[:3], use, slab, rail, gloss, streak, *panel, joint, speck, *second[:3], mode + 2 * round(ledge * 10)); v = tuple(round(float(x), 4) for x in v)
    if v not in _rows: _rows[v] = len(ROWS); ROWS.append(v)
    return _rows[v]


class Chain:
    """Sides that follow each other almost straight (a curved front is many short ones): s runs along all of them, d is depth out of the wall."""
    def __init__(self, pts, prev, nxt, ids):
        self.p = np.asarray(pts, float); e = np.diff(self.p, axis=0); self.l = np.hypot(*e.T); self.s = np.r_[0, np.cumsum(self.l)]; self.L = float(self.s[-1]); self.t = e / self.l[:, None]
        self.n = np.stack([-self.t[:, 1], self.t[:, 0]], 1); self.ids = ids; N = self.n      # (x, z): outside on the right in (east, north)
        def miter(a, b): m = a + b; q = float(m @ m); return m * min(2.0 / max(q, 1e-6), 3.0) if q > 0.2 else a
        self.wrap = np.array([miter(prev, N[0])] + [miter(N[i - 1], N[i]) for i in range(1, len(N))] + [miter(N[-1], nxt)]); self.own = self.wrap.copy(); self.own[0], self.own[-1] = N[0], N[-1]

    def at(self, s, d, wrap=False):
        s = np.asarray(s, float); i = np.clip(np.searchsorted(self.s, s, "right") - 1, 0, len(self.l) - 1); f = ((s - self.s[i]) / self.l[i])[..., None]; m = self.wrap if wrap else self.own
        return self.p[i] * (1 - f) + self.p[i + 1] * f + (m[i] * (1 - f) + m[i + 1] * f) * np.asarray(d, float)[..., None]

    def cuts(self, a, b, step=None):
        c = [a, b] + [v for v in self.s[1:-1] if a + 1e-3 < v < b - 1e-3]
        if step: c += list(np.linspace(a, b, max(2, int(math.ceil((b - a) / step)) + 1))[1:-1])
        c = np.unique(np.round(c, 4)); return c[:-1], c[1:]

    def nrm(self, s): return self.n[int(np.clip(np.searchsorted(self.s, s, "right") - 1, 0, len(self.l) - 1))]


def chains(ring):
    """ring: corners (x, z) in order. Turns under 24 degrees join sides."""
    P = np.asarray(ring, float); n = len(P); e = np.roll(P, -1, 0) - P; t = e / np.maximum(np.hypot(*e.T), 1e-9)[:, None]; N = np.stack([-t[:, 1], t[:, 0]], 1)
    turn = [abs(math.atan2(t[i - 1][0] * t[i][1] - t[i - 1][1] * t[i][0], float(t[i - 1] @ t[i]))) > math.radians(24) for i in range(n)]
    st_ = [i for i in range(n) if turn[i]] or [0]; out = []
    for a, b in zip(st_, st_[1:] + [st_[0] + n]): ids = [i % n for i in range(a, b)]; out.append(Chain([P[i] for i in ids] + [P[b % n]], N[a - 1], N[b % n], ids))
    return out


class Kit:
    """Collects quads. Heights are metres above the foot of the house."""
    def __init__(self, m, seed): self.m = m; self.seed = seed / 255.0

    def quads(self, mat, P, N, UV, U2, col):
        P = np.asarray(P, float).reshape(-1, 4, 3); k = len(P)
        if not k: return
        if mat == "tower_face":      # the row's number in two parts, low byte in UV2.x and high byte in the colour's alpha: UV2 is stored in 16 bits, thousands of rows would not fit
            U2 = np.array(np.broadcast_to(U2, (k, 4, 2))); hi = np.floor(U2[:, 0, 0] / 256.0); h = np.unique(hi)
            if len(h) > 1:
                UV, N = np.broadcast_to(UV, (k, 4, 2)), np.broadcast_to(np.asarray(N, float).reshape(-1, 3), (k, 3))
                for q in h: m = hi == q; self.quads(mat, P[m], N[m], UV[m], U2[m], col)
                return
            U2[..., 0] -= h[0] * 256.0; col = list(col[:3]) + [h[0] / 255.0]
        N = np.broadcast_to(np.asarray(N, float).reshape(-1, 1, 3), (k, 4, 3)); f = (np.arange(k)[:, None] * 4)
        self.m.add(mat, P.reshape(-1, 3), N.reshape(-1, 3), np.broadcast_to(UV, (k, 4, 2)).reshape(-1, 2), np.concatenate([f + [0, 1, 2], f + [0, 2, 3]]), col, np.broadcast_to(U2, (k, 4, 2)).reshape(-1, 2))

    def sheet(self, c, mat, a, b, z0, z1, d, col, u=None, v=None, U2=None, wrap=False, d1=None, drip=None, step=None):
        """Upright faces a..b along chain c for many storeys at once (z0, z1 arrays). d: depth, d1: depth at the far end when it changes along the way (function of s)."""
        s0, s1 = c.cuts(a, b, step); z0, z1 = np.atleast_1d(np.asarray(z0, float)), np.atleast_1d(np.asarray(z1, float)); S0, Z0 = np.meshgrid(s0, z0); S1, Z1 = np.meshgrid(s1, z1)
        dd = (lambda s, z: d(s, z)) if callable(d) else (lambda s, z: np.full_like(s, d)); A, B = c.at(S0, dd(S0, Z0), wrap), c.at(S1, dd(S1, Z0), wrap); C, E = (A, B) if not callable(d) else (c.at(S0, dd(S0, Z0), wrap), c.at(S1, dd(S1, Z0), wrap))
        P = np.stack([np.stack([A[..., 0], Z0, A[..., 1]], -1), np.stack([B[..., 0], Z0, B[..., 1]], -1), np.stack([E[..., 0], Z1, E[..., 1]], -1), np.stack([C[..., 0], Z1, C[..., 1]], -1)], 2)
        t = B - A; t /= np.maximum(np.hypot(t[..., 0], t[..., 1])[..., None], 1e-9); N = np.stack([-t[..., 1], np.zeros_like(Z0), t[..., 0]], -1).reshape(-1, 3)
        u0, u1 = (S0, S1) if u is None else (u(S0), u(S1)); v0, v1 = (Z0, Z1) if v is None else (v(Z0), v(Z1)); UV = np.stack([np.stack([u0, v0], -1), np.stack([u1, v0], -1), np.stack([u1, v1], -1), np.stack([u0, v1], -1)], 2).reshape(-1, 4, 2)
        if U2 is None: q0, q1 = ((Z1 - Z0), Z0 * 0) if drip is None or drip is True else (Z0 * 0 + 9.0, Z0 * 0 + 9.0); W = np.stack([np.stack([q0, Z0], -1), np.stack([q0, Z0], -1), np.stack([q1, Z1], -1), np.stack([q1, Z1], -1)], 2).reshape(-1, 4, 2)
        else: W = U2(Z0, Z1).reshape(-1, 4, 2)
        self.quads(mat, P.reshape(-1, 4, 3), N, UV, W, col)

    def flat(self, c, mat, a, b, z, d0, d1, col, up=1.0, wrap=False, step=None):
        """Level faces between depths d0 and d1 (numbers or functions of s, z)."""
        s0, s1 = c.cuts(a, b, step); z = np.atleast_1d(np.asarray(z, float)); S0, Z = np.meshgrid(s0, z); S1, _ = np.meshgrid(s1, z); f = lambda d, s: d(s, Z) if callable(d) else np.full_like(s, d)
        q = [c.at(S0, f(d0, S0), wrap), c.at(S1, f(d0, S1), wrap), c.at(S1, f(d1, S1), wrap), c.at(S0, f(d1, S0), wrap)]; P = np.stack([np.stack([p[..., 0], Z, p[..., 1]], -1) for p in q], 2)
        UV = np.stack([np.stack([S0, f(d0, S0)], -1), np.stack([S1, f(d0, S1)], -1), np.stack([S1, f(d1, S1)], -1), np.stack([S0, f(d1, S0)], -1)], 2).reshape(-1, 4, 2); W = np.stack([np.full_like(Z, 9.0), Z], -1)[..., None, :].repeat(4, 2).reshape(-1, 4, 2)
        self.quads(mat, P.reshape(-1, 4, 3), (0, up, 0), UV, W, col)

    def cheek(self, c, mat, s, z0, z1, d0, d1, col, sg, U2=None):
        """End faces across the wall at s, looking along it (sg = 1 towards greater s). s, z0, z1: arrays or numbers."""
        s, z0, z1, d0, d1 = np.broadcast_arrays(*[np.atleast_1d(np.asarray(v, float)) for v in (s, z0, z1, d0, d1)])
        if not len(s): return      # a house without upper storeys has no ledges
        A, B = c.at(s, d0), c.at(s, d1); n = np.array([c.nrm(v - 1e-3 * sg) for v in s]); N = np.stack([n[:, 1], 0 * s, -n[:, 0]], -1) * sg
        P = np.stack([np.stack([A[:, 0], z0, A[:, 1]], -1), np.stack([B[:, 0], z0, B[:, 1]], -1), np.stack([B[:, 0], z1, B[:, 1]], -1), np.stack([A[:, 0], z1, A[:, 1]], -1)], 1); UV = np.stack([np.stack([d0, z0], -1), np.stack([d1, z0], -1), np.stack([d1, z1], -1), np.stack([d0, z1], -1)], 1)
        if U2 is None: W = np.stack([np.stack([z1 - z0, z0], -1)] * 2 + [np.stack([0 * z1, z1], -1)] * 2, 1)
        else: UV = UV - np.stack([0 * z0, z0], -1)[:, None]; W = U2
        self.quads(mat, P, N, UV, W, col)

    def block(self, c, a, b, z0, z1, d0, d1, col, faces="ftbe", wrap=False, mat="tower_solid", soffit=None, step=None):
        """Slabs, ledges, fins, piers on the wall. faces: f front, t top, b below, e both ends. Heights may be arrays: one block per storey."""
        if "f" in faces: self.sheet(c, mat, a, b, z0, z1, d1, col, wrap=wrap, step=step)
        if "t" in faces: self.flat(c, mat, a, b, z1, d0, d1, col, 1.0, wrap, step)
        if "b" in faces: self.flat(c, mat, a, b, z0, d0, d1, soffit or col, -1.0, wrap, step)
        if "k" in faces:
            q = np.stack([np.stack([p[..., 0], np.full(2, h), p[..., 1]], -1) for h in (z0, z1) for p in [c.at(np.array([b, a]), np.full(2, float(d0)))]]); n = c.nrm((a + b) / 2)
            self.quads(mat, [[q[0][0], q[0][1], q[1][1], q[1][0]]], (-n[0], 0, -n[1]), np.array([(a, z0), (b, z0), (b, z1), (a, z1)], float), np.array([9.0, z0]), col)
        if "e" in faces:
            g = lambda d, s: d(np.full(np.shape(np.atleast_1d(z0)), s), np.atleast_1d(np.asarray(z0, float))) if callable(d) else d
            self.cheek(c, mat, a, z0, z1, g(d0, a), g(d1, a), col, -1); self.cheek(c, mat, b, z0, z1, g(d0, b), g(d1, b), col, 1)

    def lid(self, ring, z, col, up=1.0, mat="tower_solid"):
        import mapbox_earcut as ec
        P = np.asarray(ring, float); F = ec.triangulate_float64(P.copy(), np.array([len(P)], np.uint32)).reshape(-1, 3); self.m.add(mat, np.stack([P[:, 0], np.full(len(P), z), P[:, 1]], 1), [(0, up, 0)], P, F, col, [(9.0, z)] * len(P))

    def box(self, c, size, col, yaw=0.0): self.m.box("tower_solid", np.asarray(c, float), size, col, yaw)


GLASS = [  # what a coated pane mirrors when looked at straight on: blue-green Brickell, sea green, grey blue, silver, bronze of the eighties
    ("#5f8f96", "#1b3a40"), ("#6fa09c", "#1f4540"), ("#6888a0", "#1c3044"), ("#8fa3a8", "#33424a"), ("#5b7f8f", "#16303a"), ("#79a7ad", "#255058"), ("#8a8274", "#3a3226"), ("#59788c", "#1a2c3c")]
WHITE = ["#f4f3ee", "#eeece5", "#f7f6f3", "#e6e3da", "#efe9dd", "#dfe1df"]; CREAM = ["#efe3cd", "#e8d9c0", "#f1e8d8", "#e2cdb0", "#e9ddd0", "#d9cfc0"]
STONES = ["#b9ab95", "#8d8579", "#a89c8b", "#6f6a66", "#c9bda8", "#5c5552", "#9a8f86"]; FRAMES = ["#2b2f33", "#8d9296", "#d9d9d4", "#3b4146", "#5a5f62"]


def spread(pat, n):
    """Pattern stretched over n bays, the same from both ends."""
    h = [pat[min(int((i + 0.5) / n * len(pat)), len(pat) - 1)] for i in range(n)]; return [h[min(i, n - 1 - i)] if len(pat) % 2 == 0 and False else h[i] for i in range(n)]


class House:
    """One volume: its sides, storeys and what the walls are made of."""
    def __init__(self, K, ring, z0, g, fh, n, top, lv, near, front):
        self.K = K; self.ring = ring; self.ch = chains(ring); self.z0, self.g, self.fh, self.n, self.top = z0, g, fh, n, top; self.roof = z0 + g + n * fh; self.lv, self.near, self.front = lv, near, front

    def level(self, c):
        q = [self.lv[i] for i in c.ids if self.lv[i] is not None]; return min(q) if q else None

    def grid(self, c, bay): n = max(1, int(round(c.L / bay))); return n, c.L / n

    def wall(self, c, a, b, z0, z1, r, col, u, base=None, far=None, lod=None, d=0.0):
        """Sheet with windows. Near levels: behind the balconies; far levels: balconies painted by the shader, far = row of those levels."""
        K = self.K; g = (self.z0 + self.g) if base is None else base; fh = ROWS[r][1]; cc = list(col[:3]) + [K.seed]; lv = self.level(c)
        for q, l in ((r, NEAR), ((r if far is None else far) + 0.5, (1, 3))):
            if lv == 2: q, l = (r if far is None else far) + 0.5, (0, 3)
            K.m.lod = lod or l; K.sheet(c, "tower_face", a, b, z0, z1, d, cc, u=u, v=lambda z: (z - g) / fh, U2=lambda p, t: np.stack([np.stack([np.full_like(p, float(q)), h], -1) for h in (p, p, t, t)], 2))
            if lv == 2 or lod: break

    def balconies(self, c, a, b, zs, D, white, rail, tint, wrap=False, th=0.2, step=None, back=0.0):
        """Slabs and rails of many storeys. zs: heights of their floors. D: depth or function(s, z). rail: 1 glass, 2 closed, 3 bars."""
        K = self.K
        if self.level(c) == 2 or not len(zs): return
        zs = np.asarray(zs, float); K.m.lod = NEAR; f = "ftb" if wrap else "ftbe"; col = kind(white, PAINT); K.block(c, a, b, zs - th, zs, back, D, col, f, wrap, soffit=kind(dark(white, 0.92), SOFFIT), step=step)
        c0, c1 = c.cuts(a, b, step and 3 * step); mean = float(np.mean(D(np.array([a, (a + b) / 2, b]), zs[:1].repeat(3)))) if callable(D) else D
        if mean > 1.0 and len(c0) * len(zs) < 420: K.m.lod = (1, 1); K.block(c, a, b, zs - th, zs, back, D, col, "fb", wrap, soffit=kind(dark(white, 0.85), SOFFIT), step=step and 3 * step)      # from 170 m: one slab and its rail; dividers and frames are painted
        far = K.m.lod if K.m.lod == (1, 1) else None; K.m.lod = NEAR
        if not rail: return
        rc = (list(tint[:3]) + [1.0]) if rail == 1 else list(tint[:3]) + [0.67 if rail == 2 else 0.33]; dr = (lambda s, z: D(s, z) - 0.06) if callable(D) else D - 0.06; h = 1.08; mean = float(np.mean(D(np.array([a, (a + b) / 2, b]), zs[:1].repeat(3)))) if callable(D) else D
        W = lambda p, t: np.stack([np.stack([np.full_like(p, mean), np.full_like(p, self.fh)], -1)] * 4, 2); rv = lambda z: np.where(np.isin(np.round(z, 3), np.round(zs, 3)), 0.0, h); K.sheet(c, "tower_rail", a, b, zs, zs + h, dr, rc, v=rv, U2=W, wrap=wrap, step=step)
        if far: K.m.lod = far; K.sheet(c, "tower_rail", a, b, zs, zs + h, dr, rc, v=rv, U2=W, wrap=wrap, step=step and 3 * step); K.m.lod = NEAR
        if not wrap:
            for s, sg in ((a + 0.05, -1), (b - 0.05, 1)): ds = dr(np.full(len(zs), s), zs) if callable(D) else dr; K.cheek(c, "tower_rail", s, zs, zs + h, back, ds, rc, sg, U2=np.broadcast_to(np.array([b - a, self.fh]), (len(zs), 4, 2)))

    def ledge(self, z0, z1, d1, col, k=PAINT, d0=0.0, lod=(0, 3), faces="ftb"):
        """Ring round the whole house: cornice, floor band, coping."""
        for c in self.ch:
            if self.level(c) is None: continue
            self.K.m.lod = NEAR; self.K.block(c, 0, c.L, z0, z1, d0, d1, kind(col, k), faces, True)
            if lod[1] >= 1 and d1 > 0.1: self.K.m.lod = (1, 1); self.K.block(c, 0, c.L, z0, z1, d0, d1, kind(col, k), "fb" if d1 > 0.45 else "f", True)

    def closed(self, c, z0, z1, col):      # never seen, or a neighbour stands against it: one plain sheet
        self.K.m.lod = (0, 3); self.K.sheet(c, "tower_solid", 0, c.L, z0, z1, 0.0, kind(col, PAINT))

    def top_off(self, col, par, r, plants, roofcol="#8f8d88"):
        """Roof, parapet with its inner side, machines (from the scan where it saw them)."""
        K = self.K; z = self.roof; K.m.lod = (0, 3); K.lid(self.ring, z, kind(lin(roofcol), ROOF)); inner = []
        for c in self.ch:
            if par > 0.05:
                K.m.lod = (0, 3)
                if self.level(c) is None: K.sheet(c, "tower_solid", 0, c.L, z, z + par, 0.0, kind(col, PAINT))
                K.m.lod = NEAR; K.flat(c, "tower_solid", 0, c.L, z + par, -0.25, 0.04, kind(dark(col, 0.95), PAINT), 1.0, True); s0, s1 = c.cuts(0, c.L)
                A, B = c.at(s0, np.full(len(s0), -0.25), True), c.at(s1, np.full(len(s1), -0.25), True); P = [[(a[0], z, a[1]), (b[0], z, b[1]), (b[0], z + par, b[1]), (a[0], z + par, a[1])] for a, b in zip(A, B)]
                K.quads("tower_solid", P, [(-c.nrm((p + q) / 2)[0], 0, -c.nrm((p + q) / 2)[1]) for p, q in zip(s0, s1)], np.array([(0, 0), (1, 0), (1, par), (0, par)], float), np.array([9.0, 9.0]), kind(dark(col, 0.8), PAINT))
        self.machines(plants, r, z)

    def machines(self, plants, r, z):
        from shapely.geometry import Polygon, Point, box as sbox
        K = self.K; P = Polygon(self.ring).buffer(-0.8); K.m.lod = (0, 2); alu = kind(lin("#a5a7a5"), LOUVRE); grey = kind(lin("#8c8f90"), METAL); area = P.area; done = 0
        if P.is_empty: return
        for x, zz, w, d, h in plants:      # measured: a housing with louvres and its own small roof
            if not P.contains(Point(x, zz)): continue
            h = min(max(h, 1.0), 9.0); w, d = min(max(w, 1.2), 24.0), min(max(d, 1.2), 24.0)
            while w > 1 and d > 1 and not P.contains(sbox(x - w / 2, zz - d / 2, x + w / 2, zz + d / 2)): w *= .8; d *= .8      # a long housing measured on a slanting roof hung over the street
            if w < 1 or d < 1: continue
            K.m.lod = (0, 2) if h > 4 and w * d > 30 else (0, 1) if h > 2 and w * d > 8 else NEAR; K.box((x, z + h / 2, zz), (w, h, d), alu if h < 4.2 else kind(lin("#d5d3cc"), PAINT)); K.m.lod = NEAR; K.box((x, z + h + 0.05, zz), (w + 0.25, 0.1, d + 0.25), grey); done += w * d
            if h > 2.4: K.m.lod = NEAR; K.m.cyl("tower_solid", (x + w * 0.2, z + h, zz), (x + w * 0.2, z + h + 0.7, zz), 0.55, 0.55, grey, 12)
        cen = np.array(P.representative_point().coords[0]); mr = P.minimum_rotated_rectangle; q = np.asarray(mr.exterior.coords)[:4] if hasattr(mr, "exterior") else None
        if q is None: return
        e = q[1] - q[0]; yaw = math.atan2(-e[1], e[0]); t = e / max(np.hypot(*e), 1e-6); nn = np.array([-t[1], t[0]])
        if not plants and area > 140:      # lift house and cooling plant where the scan has nothing
            w, d, h = min(math.sqrt(area) * 0.42, 14.0), min(math.sqrt(area) * 0.26, 8.0), 3.4 if self.roof < 40 else 5.2; K.m.lod = (0, 2); K.box((cen[0], z + h / 2, cen[1]), (w, h, d), kind(lin("#d5d3cc"), PAINT), yaw); K.m.lod = NEAR; K.box((cen[0], z + h + 0.06, cen[1]), (w + 0.3, 0.12, d + 0.3), grey, yaw); done = w * d
            for i in range(2):
                p = cen + nn * (d / 2 + 2.6) + t * (i - 0.5) * 3.6
                if P.contains(Point(*p)): K.box((p[0], z + 1.3, p[1]), (2.6, 2.2, 2.6), alu, yaw); K.m.cyl("tower_solid", (p[0], z + 2.4, p[1]), (p[0], z + 3.0, p[1]), 1.0, 1.1, grey, 14)
        K.m.lod = NEAR; u = (q - cen) @ t; v = (q - cen) @ nn
        for i in range(int(min(area / 90.0, 14))):      # small units in rows, ducts, vents, a hatch
            p = cen + t * r.uniform(u.min(), u.max()) * 0.85 + nn * (v.min() + (v.max() - v.min()) * r.choice([0.2, 0.5, 0.8]))
            if not P.contains(Point(*p)): continue
            s = r.choice([(1.1, 0.95, 0.9), (0.9, 0.8, 0.9), (2.2, 1.2, 1.2), (4.5, 0.55, 0.7), (0.5, 0.9, 0.5)]); K.box((p[0], z + 0.15 + s[1] / 2, p[1]), s, alu if s[1] > 0.7 else grey, yaw)
        if self.roof > 45 and r.random() < 0.7:
            p = cen + t * r.uniform(-3, 3); h = r.uniform(6, 14); K.m.lod = (0, 2); K.m.cyl("tower_solid", (p[0], z, p[1]), (p[0], z + h, p[1]), 0.12, 0.05, kind(lin("#c9c9c6"), METAL), 5, (0, 0)); K.m.box("lamp", np.array([p[0], z + h, p[1]]), (0.35, 0.35, 0.35), lin("#ff2412"), uv2=(0.6, 0))


# ---------------------------------------------------------------- walls of the kinds of houses
def _tint(r): f, b = GLASS[r.randrange(len(GLASS))]; k = r.uniform(0.75, 1.15); return [v * k for v in lin(f)[:3]], lin(b)


def condo(H, r, P):
    """Flats with balconies: glass from floor to ceiling behind white slabs (Brickell since 2000), or painted walls with stacks of balconies (before)."""
    new = P["family"] == "condo_glass"; F, back = _tint(r); F = [min(v * 0.55, 0.24) for v in F]; white = lin(r.choice(WHITE) if new or r.random() < 0.6 else r.choice(CREAM)); acc = lin(r.choice(STONES + ["#6b7f88", "#9fb0b4", "#c7b08e"])); fr = lin(r.choice(FRAMES))
    fh = H.fh; bay0 = r.uniform(3.6, 4.6) if new else r.uniform(3.4, 4.2); D = r.uniform(1.5, 2.1) if new else r.uniform(1.25, 1.7); rail = 1 if new or r.random() < 0.35 else r.choice([2, 3]); th = 0.22; hd = fh - th - 0.04
    pats = ["B", "GBBG", "BBGGBB", "BGB", "PBBP", "BBPBB", "GBGBG", "BBBG"] if new else ["PBP", "WBBW", "WBWBW", "BWWB", "PBWBP", "WWBWW", "BPB"]; pat = r.choice(pats); pat2 = r.choice(pats); ribbon = new and r.random() < 0.30 and len(H.ch) < 40; wave = ribbon and r.random() < 0.6
    rl = [r.random() * 6.28 for _ in range(3)]; tint = [0.60, 0.80, 0.80] if r.random() < 0.6 else [0.78, 0.86, 0.86]; rcol = tint if rail == 1 else (white if rail == 2 else lin("#d9d9d4")[:3]); g0 = H.z0 + H.g; zs = g0 + fh * np.arange(H.n)
    if H.n and zs[0] < 0.5: zs = zs[1:]
    for c in H.ch:
        lv = H.level(c)
        if lv is None: H.closed(c, H.z0 + H.g, H.top, white); continue
        nb, bw = H.grid(c, bay0); u = lambda s, bw=bw: s / bw; long_ = c.L > 13
        G = dict(rec=0.10, lo=0.0, hi=hd, n=2 if bw < 3.2 else 3, mull=0.05, F=F, rough=0.05, frame=fr, slab=th, streak=0.35)
        rB = row(bw, fh, D=D, rail=0, **G); rBf = row(bw, fh, D=D, rail=rail, **G); rG = row(bw, fh, **G); rP = row(bw, fh, a=0.5, b=0.5, lo=1.0, hi=1.0, panel=(0, 0), streak=0.0)
        rW = row(bw, fh, a=0.2, b=0.8, lo=0.75, hi=2.4, rec=0.18, n=2, F=F, frame=fr, streak=0.8, second=acc, mode=0.5 if P.get("band") else 0.0)
        kinds = ["B"] * nb if ribbon and c.L > 2 else (spread(pat if long_ else pat2, nb) if c.L > 5.5 else ["G" if new else "P"] * nb); i = 0
        while i < nb:
            j = i
            while j < nb and kinds[j] == kinds[i]: j += 1
            a, b, q = i * bw, j * bw, kinds[i]; i = j
            if q == "B":
                H.wall(c, a, b, g0, H.roof, rB, white, u, far=rBf)
                f = (lambda s, z, rl=rl: D * (0.86 + 0.42 * np.sin(s * 0.19 + rl[0] + z * 0.045) * np.sin(z * 0.021 + rl[1]))) if wave else D
                H.balconies(c, a, b, zs, f, white, rail, rcol, wrap=ribbon, th=th, step=2.6 if wave else None)
                if lv != 2 and not wave:      # walls between the flats, from top to bottom in one piece
                    H.K.m.lod = NEAR; k = max(2, int(round((b - a) / (bw * 2)))); xs = np.linspace(a, b, k + 1)[1:-1] if ribbon else np.linspace(a, b, k + 1)
                    for x in xs: x = min(max(x, a + 0.09), b - 0.09); H.K.block(c, x - 0.09, x + 0.09, float(zs[0]) if len(zs) else g0, H.roof, 0.0, D - 0.02 if new else D * 0.8, kind(white, PAINT), "fe")
            else: H.wall(c, a, b, g0, H.roof, {"G": rG, "P": rP, "W": rW}[q], acc if q == "P" and new else white, u)
        H.wall(c, 0, c.L, H.roof, H.top, rP, white, u)
    H.ledge(H.roof - 0.02, H.roof + 0.22, (D if ribbon else 0.35), white); return white


def office(H, r, P):
    """Curtain wall: glass in every storey, closed panes at the floors, fins or ledges that catch the sun."""
    F, back = _tint(r); F = [min(v * r.uniform(0.7, 1.05), 0.36) for v in F]; fr = lin(r.choice(FRAMES)); fh = H.fh; bay0 = r.choice([1.5, 1.5, 1.8, 3.0]); style = r.choice(["plain", "fins", "ledges", "plain", "fins"]); g0 = H.z0 + H.g; met = lin(r.choice(["#c9cccc", "#8f9496", "#e4e4df", "#5c6266"])); sp = r.uniform(0.2, 0.32)
    corner = lin(r.choice(WHITE + STONES)) if r.random() < 0.35 else None
    for c in H.ch:
        lv = H.level(c)
        if lv is None: H.closed(c, g0, H.top, met); continue
        nb, bw = H.grid(c, bay0); u = lambda s, bw=bw: s / bw; q = row(bw, fh, rec=0.05, hi=fh, n=1 if bw < 2.2 else 2, mull=r.choice([0.05, 0.07]), sp=sp, F=F, rough=0.04, frame=fr, use=1, second=back, mode=0.0, ledge=0.45 if style == "ledges" else 0.0); e = 0.0
        if corner and c.L > 14:      # stone corners hold the glass
            e = 2.4; rp = row(bw, fh, a=0.5, b=0.5, lo=1, hi=1, panel=(1.5, 1.2), streak=0.0, gloss=0.4)
            for a, b in ((0, e), (c.L - e, c.L)): H.wall(c, a, b, g0, H.top, rp, corner, u)
        H.wall(c, e, c.L - e, g0, H.top, q, met, u)
        if lv == 2 or c.L < 4: continue
        H.K.m.lod = NEAR; K = H.K
        if style == "fins":
            for x in np.arange(max(1, int(math.ceil(e / bw))), nb if not e else nb - int(e / bw), 2 if bw < 2.2 else 1) * bw: K.block(c, x - 0.04, x + 0.04, g0, H.top, 0.0, 0.32, kind(met, METAL), "fe")
        elif style == "ledges": K.block(c, e, c.L - e, g0 + fh * np.arange(1, H.n) - 0.05, g0 + fh * np.arange(1, H.n) + 0.05, 0.0, 0.45, kind(met, METAL), "ftbe")
    H.ledge(H.top - 0.35, H.top, 0.12, met, METAL); return met


def stone(H, r, P):
    """Granite and precast of the seventies to nineties: piers from bottom to top, dark ribbons of glass deep between them."""
    F, back = _tint(r); F = [min(v * 0.6, 0.22) for v in F]; wall = lin(r.choice(STONES + CREAM)); fh = H.fh; g0 = H.z0 + H.g; bay0 = r.uniform(4.2, 6.2); fr = lin(r.choice(FRAMES)); ribbon = r.random() < 0.4; out = r.uniform(0.35, 0.7); deep = r.uniform(0.35, 0.6)
    for c in H.ch:
        lv = H.level(c)
        if lv is None: H.closed(c, g0, H.top, wall); continue
        nb, bw = H.grid(c, bay0); u = lambda s, bw=bw: s / bw
        q = row(bw, fh, a=0.0 if ribbon else 0.13, b=1.0 if ribbon else 0.87, lo=0.95, hi=min(fh - 0.55, 2.95), rec=deep, n=3 if bw > 4.8 else 2, mull=0.05, F=F, frame=fr, use=1, panel=(1.5, fh / 3), joint=0.45, gloss=0.35, streak=0.5, speck=0.10); H.wall(c, 0, c.L, g0, H.top, q, wall, u)
        if lv == 2 or c.L < 6 or ribbon: continue
        H.K.m.lod = NEAR
        for x in np.arange(0, nb + 1) * bw: x = min(max(x, 0.45), c.L - 0.45); H.K.block(c, x - 0.45, x + 0.45, g0, H.top, 0.0, out, kind(wall, PRECAST), "fet")
    if ribbon: H.ledge(H.roof - 0.1, H.roof + 0.15, 0.3, wall, PRECAST)
    H.ledge(H.top - 0.02, H.top + 0.12, 0.2 if ribbon else out + 0.1, wall, PRECAST); return wall


def masonry(H, r, P):
    """Old downtown: single windows deep in brick, limestone or plaster, ledges, a heavy cornice."""
    F = [0.05, 0.065, 0.07]; wall = lin(r.choice(CREAM + ["#b5896a", "#9c5f48", "#d8cdb6", "#c9b79a", "#e9e4d8", "#bfc6c4"])); trim = lin(r.choice(["#efe8d8", "#e2d8c4", "#f3f0e6"])); fh = H.fh; g0 = H.z0 + H.g; bay0 = r.uniform(2.7, 3.7); w = r.uniform(0.42, 0.6); fr = lin(r.choice(["#e8e6df", "#3b3f42", "#5a4a3c", "#8d9296"])); h = min(r.uniform(1.6, 2.05), fh - 1.0)
    pair = r.random() < 0.3; tall = H.n >= 3
    for c in H.ch:
        lv = H.level(c)
        if lv is None: H.closed(c, g0, H.top, wall); continue
        nb, bw = H.grid(c, bay0); u = lambda s, bw=bw: s / bw; rP = row(bw, fh, a=0.5, b=0.5, lo=1, hi=1, streak=0)
        if c.L < 2.2: H.wall(c, 0, c.L, g0, H.top, rP, wall, u); continue
        q = row(bw, fh, a=0.5 - w / 2, b=0.5 + w / 2, lo=0.85, hi=0.85 + h, rec=0.24, n=2 if pair or bw * w > 1.7 else 1, cross=0.5, mull=0.055, F=F, rough=0.08, frame=fr, use=1 if P.get("work") else 0, streak=0.9, speck=0.14, ledge=0.1); e = min(1.0, c.L * 0.08)
        H.wall(c, 0, c.L, g0, H.roof, q, wall, u); H.wall(c, 0, c.L, H.roof, H.top, rP, wall, u)
        if lv == 2: continue
        H.K.m.lod = NEAR; zs = g0 + fh * np.arange(H.n); near = min([H.near[i] for i in c.ids]) < 120
        if near:      # sills stand out under every window near the road
            for i in range(nb): H.K.block(c, (i + 0.5 - w / 2) * bw - 0.08, (i + 0.5 + w / 2) * bw + 0.08, zs + 0.75, zs + 0.85, 0.0, 0.09, kind(trim, PRECAST), "ftbe")
    if tall: H.ledge(g0 + fh - 0.12, g0 + fh + 0.1, 0.18, trim, PRECAST)
    H.ledge(H.roof - 0.25, H.roof - 0.05, 0.22, trim, PRECAST, lod=NEAR); H.ledge(H.roof - 0.05, H.roof + 0.16, 0.6 if tall else 0.3, trim, PRECAST); return wall


def parking(H, r, P, below=None):
    """Parking decks: open bands with lamps inside, or screens of louvres in front (the foot of most Brickell towers)."""
    con = lin(r.choice(["#cfcbc2", "#dedbd3", "#b9b5ab", "#e9e7e1"])) if below is None else below; fh = H.fh; g0 = H.z0 + H.g; bay0 = r.uniform(7.5, 9.0); screen = below is not None and r.random() < 0.7 or r.random() < 0.3; fr = lin(r.choice(["#b4b8b8", "#8f9496", "#d9d6cc", "#7d8a86", "#a8926c"]))
    for c in H.ch:
        lv = H.level(c)
        if lv is None: H.closed(c, g0, H.top, con); continue
        nb, bw = H.grid(c, bay0); u = lambda s, bw=bw: s / bw; rP = row(bw, fh, a=0.5, b=0.5, lo=1, hi=1, streak=0)
        q = row(bw, fh, a=0.03, b=0.97, lo=0.35, hi=fh - 0.35, rec=0.12, use=4, frame=fr, streak=0.6) if screen else row(bw, fh, a=0.045, b=0.955, lo=1.05, hi=fh - 0.4, rec=0.35, use=3, streak=1.0)
        H.wall(c, 0, c.L, g0, H.roof, q if c.L > 3 else rP, con, u); H.wall(c, 0, c.L, H.roof, H.top, rP, con, u)
        if screen and lv != 2 and c.L > 5: H.K.m.lod = NEAR; [H.K.block(c, max(x - 0.2, 0), min(x + 0.2, c.L), g0, H.roof, 0.0, 0.25, kind(con, PAINT), "fe") for x in np.arange(nb + 1) * bw]
    H.ledge(H.top - 0.15, H.top + 0.05, 0.12, con); return con


FAMILY = {"condo_glass": condo, "condo_white": condo, "office": office, "stone": stone, "masonry": masonry, "parking": parking}
SHOPS = ["CAFE", "OPTICA", "PHARMACY", "DELI", "FLOWERS", "BARBER", "SUSHI", "BAKERY", "CIGARS", "SHOES", "PRINT", "JUICE", "TAILOR", "MARKET", "GELATO", "TAQUERIA", "WATCHES", "TRAVEL"]


def foot(H, r, P, S, wall):
    """Street level: stone piers with the glass lying back behind them, shops under canopies, or a lobby with steps, doors and a canopy where the road passes nearest."""
    K = H.K; g = H.g; z0 = H.z0; fam = P["family"]; tower = H.top > 34 or P.get("tower"); st_ = lin(r.choice(STONES)); fr = lin(r.choice(FRAMES)); F = [0.07, 0.085, 0.085]; low = -P.get("sink", 1.6)
    from shapely.geometry import Polygon
    short = min(c.L for c in H.ch); rb = min(1.6 if tower else 0.5, short * 0.3) if g > 3.2 and len(H.ch) < 26 else 0.0; rb = 0.0 if rb < 0.25 else rb
    if fam == "parking": rb = 0.0
    dst = {id(c): min(H.near[i] for i in c.ids) for c in H.ch}; main_ = min((c for c in H.ch if c.L > 7 and H.level(c) is not None), key=lambda c: (dst[id(c)] // 6, -c.L), default=None)
    for c in H.ch:
        lv = H.level(c)
        if lv is None: K.m.lod = (0, 3); K.sheet(c, "tower_solid", 0, c.L, low, z0 + g, -rb, kind(wall, PAINT), wrap=True); continue
        close = lv == 0 and dst[id(c)] < 75; shop = c is not main_ and r.random() < (0.55 if tower else 0.75) or (not tower and c is main_); nb = max(1, int(round(c.L / (r.uniform(4.2, 6.0))))); bw = c.L / nb; u = lambda s, bw=bw: s / bw; u2 = c.L > 4
        hi = g - (1.25 if shop else 0.6); q = row(bw, g, a=0.03, b=0.97, lo=0.45 if shop else 0.18, hi=max(hi, 2.2), rec=0.12, n=max(1, int(round(bw / (1.5 if shop else 1.9)))), cross=0.0 if g < 4.5 else 0.62, mull=0.05, F=F, frame=fr, use=2, panel=(1.2, 0.75), joint=0.5, streak=0.3, gloss=0.5, speck=0.15)
        rP = row(bw, max(g, 1.0), a=0.5, b=0.5, lo=1, hi=1, panel=(1.2, 0.75), joint=0.5, streak=0, gloss=0.5, speck=0.15); cc = list(st_[:3]) + [K.seed]
        for l, e in ((NEAR, 0.0), ((1, 3), 0.5)): K.m.lod = l; K.sheet(c, "tower_face", 0, c.L, z0, z0 + g, -rb, cc, u=u, v=lambda z: (z - z0) / g, wrap=True, U2=lambda p, t: np.stack([np.stack([np.full_like(p, (q if u2 else rP) + e), h], -1) for h in (p, p, t, t)], 2))
        K.m.lod = (0, 3); K.sheet(c, "tower_solid", 0, c.L, low, z0, -rb, kind(st_, STONE), wrap=True)
        if rb: K.m.lod = (0, 1); K.flat(c, "tower_solid", 0, c.L, z0 + g, -rb, 0.0, kind(lin("#e6e4dd"), SOFFIT), -1.0, True)
        if lv == 2: continue
        K.m.lod = NEAR; pw = 0.42 if tower else 0.24; dp = 0.12 if rb else 0.2
        for x in np.arange(nb + 1) * bw: x = min(max(x, pw), c.L - pw); K.block(c, x - pw, x + pw, low, z0 + g, -rb, dp, kind(st_, STONE), "fek" if rb and (x < 2 * pw or x > c.L - 2 * pw) else "fe")      # round the corner one looks at the back of the last pier
        K.m.lod = NEAR
        K.block(c, 0, c.L, z0 + g - 0.28, z0 + g + 0.12, 0.0, dp + 0.1, kind(st_ if tower else wall, PRECAST), "ftb", True)
        K.m.lod = (1, 1); K.sheet(c, "tower_solid", 0, c.L, z0 + g - 0.28, z0 + g + 0.12, dp + 0.1, kind(st_ if tower else wall, PRECAST), wrap=True)
        if shop and close and c.L > 6:
            q_ = c.at(np.linspace(0.5, c.L - 0.5, 9), np.zeros(9)); n_ = c.nrm(c.L / 2); wide = room(np.stack([q_[:, 0] + S.o[0], S.o[1] - q_[:, 1]], 1), (n_[0], -n_[1]), 1.15)
            for i in range(nb):
                a, b = i * bw + pw + 0.05, (i + 1) * bw - pw - 0.05; zc = z0 + min(g - 0.9, 3.1); col = lin(r.choice(["#1f2a33", "#2f2f2f", "#5a2320", "#234436", "#6b5a3e", "#33475a", "#e9e6dc"]))
                if b - a < 2: continue
                K.m.lod = NEAR; K.block(c, a, b, zc, zc + 0.55, -rb, -rb + 0.12, kind(col, METAL), "ftbe")
                t3 = c.at(np.array([a, b]), np.array([-rb + 0.13] * 2)); d3 = t3[1] - t3[0]; d3 = np.array([d3[0], 0, d3[1]]) / np.hypot(*d3); name = r.choice(SHOPS); m3 = t3.mean(0); lum = sum(col[:3])
                if S.signs: st.lettering(K.m, S.signs, name, np.array([m3[0], zc + 0.275, m3[1]]), d3, np.array([0, 1.0, 0]), 0.36, lin("#f4f2ea") if lum < 1.2 else lin("#20242a"), neon=False, font="BebasNeue-Regular", px=34)
                if r.random() < 0.6: K.m.lod = NEAR; K.block(c, a - 0.1, b + 0.1, zc + 0.62, zc + 0.74, -rb, wide, kind(col, METAL), "ftbe", soffit=kind(lin("#d9d7d0"), SOFFIT))
                da = a + (0.2 if r.random() < 0.5 else b - a - 1.25); K.m.lod = NEAR; K.block(c, da, da + 0.07, z0, z0 + 2.45, -rb - 0.02, -rb + 0.06, kind(fr, METAL), "fe"); K.block(c, da + 0.98, da + 1.05, z0, z0 + 2.45, -rb - 0.02, -rb + 0.06, kind(fr, METAL), "fe"); K.block(c, da, da + 1.05, z0 + 2.4, z0 + 2.5, -rb - 0.02, -rb + 0.06, kind(fr, METAL), "ftb")
                K.m.lod = (0, 0); K.block(c, da + 0.8, da + 0.84, z0 + 0.9, z0 + 1.5, -rb + 0.03, -rb + 0.09, kind(lin("#c8ccd0"), BRIGHT), "fe")
        if c is main_ and close and not shop: _entrance(H, c, r, S, rb, st_, fr)
        if rb and close:      # lamps in the ceiling of the recess
            K.m.lod = NEAR; n = max(1, int(c.L / 3.0)); p = c.at((np.arange(n) + 0.5) * c.L / n, np.full(n, -rb * 0.45), True)
            for x in p: K.m.quad("lamp", np.array([(x[0] - .08, z0 + g - 0.01, x[1] - .08), (x[0] + .08, z0 + g - 0.01, x[1] - .08), (x[0] + .08, z0 + g - 0.01, x[1] + .08), (x[0] - .08, z0 + g - 0.01, x[1] + .08)]), lin("#ffe2b4"), uv2=(0.55, 0))


def _entrance(H, c, r, S, rb, st_, fr):
    """Doors between two stone cheeks, a canopy with lamps, two steps, planters, the number of the house."""
    K = H.K; z0, g = H.z0, H.g; m = c.L / 2; w = min(3.4, c.L * 0.3); hc = min(max(3.2, g * 0.55), g - 0.7); met = kind(lin(r.choice(["#b9bdbf", "#3b4146", "#8c7a5c"])), METAL); out = r.uniform(2.2, 3.4); q = c.at(np.linspace(m - w - 1, m + w + 1, 5), np.zeros(5)); n_ = c.nrm(m); out = min(out, room(np.stack([q[:, 0] + S.o[0], S.o[1] - q[:, 1]], 1), (n_[0], -n_[1]), out)); narrow = out < 1.6
    out = max(out, 0.3); K.m.lod = (0, 1); K.block(c, m - w - 0.5, m + w + 0.5, z0 + hc, z0 + hc + 0.24, -rb, out, met, "fte"); K.flat(c, "tower_solid", m - w - 0.5, m + w + 0.5, z0 + hc, -rb, out, kind(lin("#e9e6dd"), SOFFIT), -1.0)
    K.m.lod = NEAR
    for i in (0, 1) if not narrow else (): K.block(c, m - w - 0.9 + 0.35 * i, m + w + 0.9 - 0.35 * i, z0 - 0.9, z0 - 0.15 + 0.15 * i, -rb, 1.5 - 0.4 * i, kind(st_, STONE), "fte")
    for sg in (-1, 1): x = m + sg * (w + 0.1); K.block(c, x - 0.25, x + 0.25, z0, z0 + hc, -rb, -rb + 0.45, kind(st_, STONE), "fe")
    for x in np.linspace(m - w + 0.2, m + w - 0.2, 5): K.block(c, x - 0.04, x + 0.04, z0, z0 + 2.6, -rb - 0.02, -rb + 0.10, met, "fe")
    K.block(c, m - w + 0.16, m + w - 0.16, z0 + 2.6, z0 + 2.75, -rb - 0.02, -rb + 0.14, met, "ftb")
    n = 6; p = c.at(np.linspace(m - w, m + w, n), np.full(n, out * 0.55))
    for x in p: K.m.quad("lamp", np.array([(x[0] - .09, z0 + hc - 0.01, x[1] - .09), (x[0] + .09, z0 + hc - 0.01, x[1] - .09), (x[0] + .09, z0 + hc - 0.01, x[1] + .09), (x[0] - .09, z0 + hc - 0.01, x[1] + .09)]), lin("#ffe6be"), uv2=(0.7, 0))
    K.m.lod = (0, 0); t = c.at(np.array([m, m + 1]), np.zeros(2)); d = t[1] - t[0]; yaw = math.atan2(-d[1], d[0])
    for x in np.linspace(m - w + 0.4, m + w - 0.4, 8): q = c.at(np.array([x]), np.array([-rb + 0.12]))[0]; K.m.cyl("tower_solid", (q[0], z0 + 0.8, q[1]), (q[0], z0 + 1.7, q[1]), 0.018, 0.018, kind(lin("#c8ccd0"), BRIGHT), 6)
    for sg in (-1, 1):
        q = c.at(np.array([m + sg * (w + 1.7)]), np.array([0.75]))[0]
        if 1 < m + sg * (w + 1.7) < c.L - 1 and not narrow: st.planter(K.m, np.array([q[0], z0 - 0.15, q[1]]), 1.8, 0.7, 0.6, lin("#8f8a82"), 0.8, yaw, (S.key, sg))


class Site:
    """Place of a whole house: no turn, origin at its middle, foot at the map's height."""
    def __init__(self, b, street, spec, signs):
        fp = np.asarray(b["footprint"], float); fp = fp[:-1] if np.allclose(fp[0], fp[-1]) else fp; o = fp.mean(0); self.o = o; self.origin = [float(o[0]), float(b["base"]), float(-o[1])]; self.yaw = 0.0; self.id = b["id"]; self.key = b["id"][:8]; self.tile = b["tile"]
        self.W = float(np.ptp(fp[:, 0])); self.H = float(b["top"] - b["base"]); self.gap = 0.0; self.spec = spec; self.signs = signs; self.objects = []; self.flood = [0, 0, 0, 0]; self.flood_geo = [3.6, 3.2, 5.0, 0]; self.m = Mesh()

    def ring(self, b): fp = np.asarray(b["footprint"], float); fp = fp[:-1] if np.allclose(fp[0], fp[-1]) else fp; return np.stack([fp[:, 0] - self.o[0], -(fp[:, 1] - self.o[1])], 1)


def tower(S, P):
    """P: b (entry of buildings.json), parts (its upper volumes), lv / near (by id: level and distance of every side), family, plants (x, y, w, d, h, roof height in the map's frame)."""
    b = P["b"]; r = rnd(b["id"], "tower"); K = Kit(S.m, r.randrange(1, 250)); base = b["base"]; wall = None
    for q in [b] + P["parts"]:
        rr = rnd(b["id"], "tower"); first = q is b; ring = S.ring(q); n = q["storeys"] - (1 if q["ground_storey"] > 0 else 0); g, fh = q["ground_storey"], q["storey"]; z0 = q["base"] - base; fam = P["family"]
        if first and n > 10 and g < 6.2: k = 1 if g + fh > 6.8 else 2; g += fh * k; n -= k      # the lobby of a tower is two storeys high
        roof = q["roof"] - base; top = max(q["top"] - base, roof + 0.2); lv, near = P["lv"][q["id"]], P["near"][q["id"]]
        if n > 0: fh = (roof - z0 - g) / n
        plants = [(x - S.o[0], -(y - S.o[1]), w, d, h) for x, y, w, d, h, zz in P.get("plants", []) if abs(zz - q["roof"]) < 1.5]; Q = dict(P)
        H = House(K, ring, z0, g, max(fh, 2.4), n, top, lv, near, P)
        if first and P["parts"] and roof < 48 and P["family"].startswith(("condo", "office")) and n >= 2: Q["family"] = "parking"; col = parking(H, r, Q, below=lin(rr.choice(WHITE)))
        elif first and n > 24 and P["family"].startswith("condo") and r.random() < 0.75:      # parking behind screens up to a pool deck's height, flats above
            k = r.randrange(3, 7); low = House(K, ring, z0, g, H.fh, k, z0 + g + k * H.fh, lv, near, P); low.top = low.roof; parking(low, r, Q, below=lin(rr.choice(WHITE))); hi = House(K, ring, z0, g + k * H.fh, H.fh, n - k, top, lv, near, P); col = FAMILY[fam](hi, r, Q)
        else: col = FAMILY[fam](H, r, Q) if n > 0 else None
        if n <= 0:      # one storey or a ledge of the roof
            col = lin(r.choice(WHITE + CREAM)); rp = row(3.0, 3.0, a=0.5, b=0.5, lo=1, hi=1, streak=0)
            for c in H.ch: H.closed(c, z0 + g, top, col) if H.level(c) is None or c.L < 0.5 else H.wall(c, 0, c.L, z0 + g, top, rp, col, lambda s: s / 3.0)
            H.ledge(top - 0.1, top + 0.08, 0.14, col)
        H.top_off(col, top - roof, r, plants)
        if first and g > 0: foot(H, r, P, S, col)
        elif not first: S.m.lod = (0, 3); K.lid(ring, z0 + 0.01, kind(col, PAINT), -1.0)
