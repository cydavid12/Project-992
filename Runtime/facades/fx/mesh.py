"""Geometry kit of the facades track. A building is drawn on its outline: s runs along the wall (metres, 0 at the
front left corner, to the right as seen from the street), h is height, d is depth out of the wall. Local frame:
x along the front, y up, z out towards the street (Godot axes, front faces +Z)."""
import json, math, struct
import numpy as np


def lin(h, a=1.0):
    """sRGB '#rrggbb' -> linear RGBA."""
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c] + [a]


def mixc(a, b, t): return [a[i] * (1 - t) + b[i] * t for i in range(4)]
def _u(v): v = np.asarray(v, float); return v / max(np.linalg.norm(v), 1e-12)
def _rot(v, a): c, s = math.cos(a), math.sin(a); return np.array([v[0] * c - v[1] * s, v[0] * s + v[1] * c])


class Plan:
    """Outline with rounded corners. pts: corners (x, z) in walking order, front edge first; radii per corner."""
    def __init__(self, pts, radii=None):
        P = [np.array(p, float) for p in pts]; n = len(P); R = list(radii or []) + [0] * n
        T = [_u(P[(i + 1) % n] - P[i]) for i in range(n)]; cut = []; ang = []
        for i in range(n):
            a, b = T[i - 1], T[i]; th = math.atan2(a[0] * b[1] - a[1] * b[0], float(a @ b))
            cut.append(R[i] * math.tan(abs(th) / 2) if R[i] > 0 else 0.0); ang.append(th)
        self.segs = []; self.edges = []; self.arcs = [None] * n; s = cut[0]
        for i in range(n):
            j = (i + 1) % n; ln = float(np.linalg.norm(P[j] - P[i])) - cut[i] - cut[j]
            self.segs.append(("l", s, s + ln, P[i] + T[i] * cut[i], T[i])); self.edges.append((s, s + ln)); s += ln
            if R[j] > 0:
                al = R[j] * abs(ang[j]); sg = 1 if ang[j] > 0 else -1; A = P[j] - T[i] * cut[j]
                self.segs.append(("a", s, s + al, A, T[i], A + _rot(T[i], sg * math.pi / 2) * R[j], ang[j])); self.arcs[j] = (s, s + al); s += al
        self._f = {}; self.s0 = cut[0]; self.per = s - cut[0]; self.pts = P
        if self.arcs[0]: self.arcs[0] = (self.arcs[0][0] - self.per, self.arcs[0][1] - self.per)

    def at(self, s):
        w = (s - self.s0) % self.per + self.s0
        for g in self.segs:
            if w <= g[2] + 1e-9:
                if g[0] == "l": return g[3] + g[4] * (w - g[1]), g[4]
                a = g[6] * (w - g[1]) / (g[2] - g[1]); return g[5] + _rot(g[3] - g[5], a), _rot(g[4], a)
        g = self.segs[-1]; return self.at(g[2] - 1e-6)

    def P(self, s, h, d=0.0):
        p, t = self.at(s); return np.array([p[0] - t[1] * d, h, p[1] + t[0] * d])

    def V(self, s, f):
        """Direction given as (along s, up, out) at s -> local vector."""
        p, t = self.at(s); return np.array([t[0] * f[0] - t[1] * f[2], f[1], t[1] * f[0] + t[0] * f[2]])

    def frame(self, s, side=1):
        """(point, direction along, direction out as (x, z)) at s as the side after (side = 1) or before it (-1) has them. At a corner the two differ: a wall that asks at() there gets the
        neighbour's direction, was shaded towards it and, on the last side, turned inside out. Turns under 24 degrees are round fronts of many short sides: one smooth direction."""
        k = (round(s, 5), side); q = self._f.get(k)
        if q is None:
            p = self.at(s)[0]; a, b = self.at(s - side * 2e-5)[1], self.at(s + side * 2e-5)[1]; t = b
            if a @ b > 0.913: t = a + b; t = t / np.hypot(*t)
            q = self._f[k] = (p, t, np.array([-t[1], t[0]]))
        return q

    def out(self, s, side, d, through=False):
        """Point (x, z) d metres out of the wall at s; through: the thing runs on round the corner, its edge stands on the mitre."""
        p, t, n = self.frame(s, side)
        if through and d: m = n + self.frame(s, -side)[2]; q = float(m @ m); n = m * min(2.0 / q, 3.0) if q > 0.2 else n
        return p + n * d

    def yaw(self, s):
        p, t = self.at(s); return math.atan2(-t[1], t[0])

    def breaks(self, a, b, step=math.radians(9)):
        out = [a, b]
        for k in (-1, 0, 1):
            for g in self.segs:
                lo, hi = g[1] + k * self.per, g[2] + k * self.per
                if hi <= a or lo >= b: continue
                n = max(1, math.ceil(abs(g[6]) / step)) if g[0] == "a" else 1
                out += [v for v in (lo + (hi - lo) * i / n for i in range(n + 1)) if a < v < b]
        out.sort(); r = [out[0]]
        for v in out[1:]:
            if v - r[-1] > 1e-5: r.append(v)
        return r


class Mesh:
    """Triangles by material. self.lod = (first, last) level of detail that shows what is added next."""
    def __init__(self): self.parts = []; self.lod = (0, 3)

    def add(self, mat, V, N, UV, F, col, UV2=None):
        V = np.asarray(V, np.float32).reshape(-1, 3); N = np.asarray(N, np.float32).reshape(-1, 3); n = len(V)
        if N.shape[0] == 1: N = np.repeat(N, n, 0)
        UV = np.asarray(UV, np.float32).reshape(-1, 2); F = np.asarray(F, np.uint32).reshape(-1, 3)
        C = np.asarray(col, np.float32); C = np.repeat(C[None], n, 0) if C.ndim == 1 else C.reshape(-1, 4)
        U2 = np.stack([np.full(n, 9.0, np.float32), V[:, 1]], 1) if UV2 is None else np.asarray(UV2, np.float32).reshape(-1, 2)
        g = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); bad = np.einsum("ij,ij->i", g, N[F].sum(1)) < 0
        F = F.copy(); F[bad] = F[bad][:, ::-1]
        self.parts.append((mat, self.lod, V, N, UV, U2, C, F))

    def collect(self, level, near=None):
        """near: None everything of the level; True only the parts tagged (0, 0), the small things drawn close to the car; False the rest."""
        G = {}
        for mat, (lo, hi), V, N, UV, U2, C, F in self.parts:
            if lo <= level <= hi and (near is None or near == (hi == 0)): G.setdefault(mat, []).append((V, N, UV, U2, C, F))
        out = {}
        for mat, L in G.items():
            off = np.cumsum([0] + [len(p[0]) for p in L[:-1]])
            out[mat] = tuple(np.concatenate([p[k] for p in L]) for k in range(5)) + (np.concatenate([p[5] + o for p, o in zip(L, off)]),)
        return out

    # ---- on the outline
    def strip(self, plan, mat, A0, A1, B0, B1, col, face, drip=None, uv=None, side=1):
        """Four-sided patch, bottom edge A0->A1 and top edge B0->B1 as (s, h, d), cut where the outline bends. face: its normal as (s, up, out). side: for a patch across the wall, whether it belongs to what comes after its s (1) or before (-1)."""
        ts = {0.0, 1.0}
        for p, q in ((A0, A1), (B0, B1)):
            if abs(q[0] - p[0]) > 1e-6:
                for b in plan.breaks(min(p[0], q[0]), max(p[0], q[0])): ts.add(round((b - p[0]) / (q[0] - p[0]), 9))
        ts = sorted(ts); f = _u(face); V = []; N = []; UV = []; U2 = []; F = []
        for ta, tb in zip(ts[:-1], ts[1:]):
            k = len(V); F += [(k, k + 1, k + 3), (k, k + 3, k + 2)]
            for r, (E0, E1) in enumerate(((A0, A1), (B0, B1))):
                sg = side if abs(E1[0] - E0[0]) < 1e-6 else 1 if E1[0] > E0[0] else -1
                for t, sd in ((ta, sg), (tb, side if abs(E1[0] - E0[0]) < 1e-6 else -sg)):
                    s, h, d = (E0[i] + (E1[i] - E0[i]) * t for i in range(3)); c = plan.out(s, sd, d, 0 < t < 1); g = plan.frame(s, sd)[1]
                    V.append((c[0], h, c[1])); N.append((g[0] * f[0] - g[1] * f[2], f[1], g[1] * f[0] + g[0] * f[2])); U2.append((9.0 if drip is None else max(drip - h, 0.0), h))
                    UV.append((uv[0] + (uv[2] - uv[0]) * t, uv[1] + (uv[3] - uv[1]) * r) if uv is not None else (d, h) if abs(f[0]) > 0.7 else (s, d) if abs(f[1]) > 0.7 else (s, h))
        self.add(mat, V, N, UV, F, col, U2)

    def slab(self, plan, mat, s0, s1, h0, h1, d0, d1, col, faces="ftbe", drip=None):
        """Box on the wall: f front, t top, b bottom, e both ends (l, r for one), k back."""
        if "f" in faces: self.strip(plan, mat, (s0, h0, d1), (s1, h0, d1), (s0, h1, d1), (s1, h1, d1), col, (0, 0, 1), drip)
        if "k" in faces: self.strip(plan, mat, (s0, h0, d0), (s1, h0, d0), (s0, h1, d0), (s1, h1, d0), col, (0, 0, -1), drip)
        if "t" in faces: self.strip(plan, mat, (s0, h1, d0), (s1, h1, d0), (s0, h1, d1), (s1, h1, d1), col, (0, 1, 0))
        if "b" in faces: self.strip(plan, mat, (s0, h0, d0), (s1, h0, d0), (s0, h0, d1), (s1, h0, d1), col, (0, -1, 0))
        if "e" in faces or "l" in faces: self.strip(plan, mat, (s0, h0, d0), (s0, h0, d1), (s0, h1, d0), (s0, h1, d1), col, (-1, 0, 0), drip)
        if "e" in faces or "r" in faces: self.strip(plan, mat, (s1, h0, d0), (s1, h0, d1), (s1, h1, d0), (s1, h1, d1), col, (1, 0, 0), drip, side=-1)

    def prism(self, plan, mat, poly, d0, d1, col, faces="fs", drip=None):
        """Shape drawn on a flat part of the wall, poly as (s, h), pushed out from d0 to d1."""
        import mapbox_earcut as ec
        P = np.asarray(poly, float); n = len(P)
        if np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]) < 0: P = P[::-1]
        if "f" in faces:
            F = ec.triangulate_float64(P, np.array([n], np.uint32)).reshape(-1, 3)
            self.add(mat, [plan.P(s, h, d1) for s, h in P], [plan.V(P[0][0], (0, 0, 1))], P, F, col, [(9.0 if drip is None else max(drip - h, 0), h) for s, h in P])
        if "s" in faces:
            for i in range(n):
                a, b = P[i], P[(i + 1) % n]; e = b - a
                if np.linalg.norm(e) < 1e-6: continue
                nn = plan.V(a[0], (e[1], -e[0], 0)); nn = nn / np.linalg.norm(nn)
                V = [plan.P(a[0], a[1], d0), plan.P(b[0], b[1], d0), plan.P(b[0], b[1], d1), plan.P(a[0], a[1], d1)]
                L = float(np.linalg.norm(e)); self.add(mat, V, [nn], [(0, d0), (L, d0), (L, d1), (0, d1)], [(0, 1, 2), (0, 2, 3)], col)

    def deck(self, plan, mat, poly, h0, h1, col, faces="tbs"):
        """Shape drawn in plan on a flat part, poly as (s, d), from height h0 to h1."""
        import mapbox_earcut as ec
        P = np.asarray(poly, float); n = len(P)
        F = ec.triangulate_float64(P, np.array([n], np.uint32)).reshape(-1, 3)
        if "t" in faces: self.add(mat, [plan.P(s, h1, d) for s, d in P], [(0, 1, 0)], P, F, col)
        if "b" in faces: self.add(mat, [plan.P(s, h0, d) for s, d in P], [(0, -1, 0)], P, F, col)
        if "s" in faces:
            c = P.mean(0); acc = 0.0
            for i in range(n):
                a, b = P[i], P[(i + 1) % n]; e = b - a; L = float(np.linalg.norm(e))
                if L < 1e-6: continue
                o = np.array([e[1], -e[0]]); o = o if o @ ((a + b) / 2 - c) > 0 else -o
                nn = _u(plan.V(a[0], (o[0], 0, o[1])))
                V = [plan.P(a[0], h0, a[1]), plan.P(b[0], h0, b[1]), plan.P(b[0], h1, b[1]), plan.P(a[0], h1, a[1])]
                self.add(mat, V, [nn], [(acc, h0), (acc + L, h0), (acc + L, h1), (acc, h1)], [(0, 1, 2), (0, 2, 3)], col, [(9.0, h0), (9.0, h0), (9.0, h1), (9.0, h1)]); acc += L

    # ---- free in space
    def box(self, mat, c, size, col, yaw=0.0, uv2=None):
        hx, hy, hz = (v / 2 for v in size); cs, sn = math.cos(yaw), math.sin(yaw)
        R = np.array([[cs, 0, sn], [0, 1, 0], [-sn, 0, cs]]); V = []; N = []; UV = []; F = []
        for ax in range(3):
            for sg in (-1, 1):
                a, b = (ax + 1) % 3, (ax + 2) % 3; e = np.zeros(3); e[ax] = sg; k = len(V)
                for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    p = np.zeros(3); p[ax] = sg * (hx, hy, hz)[ax]; p[a] = u * (hx, hy, hz)[a]; p[b] = v * (hx, hy, hz)[b]
                    V.append(R @ p + c); N.append(R @ e); UV.append((p[a] if a != 1 else p[b], p[1] if ax != 1 else p[2]))
                F += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
        self.add(mat, V, N, UV, F, col, None if uv2 is None else [uv2] * len(V))

    def cyl(self, mat, a, b, ra, rb, col, n=10, caps=(1, 1), uv2=None):
        a = np.asarray(a, float); b = np.asarray(b, float); ax = _u(b - a); L = float(np.linalg.norm(b - a))
        x = _u(np.cross(ax, (0, 1, 0) if abs(ax[1]) < 0.9 else (1, 0, 0))); y = np.cross(ax, x); V = []; N = []; UV = []; F = []
        sl = (ra - rb) / max(L, 1e-9)
        for i in range(n + 1):
            t = 2 * math.pi * i / n; r = x * math.cos(t) + y * math.sin(t); nn = _u(r + ax * sl)
            V += [a + r * ra, b + r * rb]; N += [nn, nn]; UV += [(i / n * 2 * math.pi * max(ra, rb), 0), (i / n * 2 * math.pi * max(ra, rb), L)]
        for i in range(n): F += [(2 * i, 2 * i + 2, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 1)]
        for end, p, r_, sg in ((0, a, ra, -1), (1, b, rb, 1)):
            if caps[end] and r_ > 0:
                k = len(V); V.append(p); N.append(ax * sg); UV.append((0, 0))
                for i in range(n): t = 2 * math.pi * i / n; r = x * math.cos(t) + y * math.sin(t); V.append(p + r * r_); N.append(ax * sg); UV.append((math.cos(t) * r_, math.sin(t) * r_))
                F += [(k, k + 1 + i, k + 1 + (i + 1) % n) for i in range(n)]
        self.add(mat, V, N, UV, F, col, None if uv2 is None else [uv2] * len(V))

    def tube(self, mat, pts, r, col, n=6, uv2=None):
        for p, q in zip(pts[:-1], pts[1:]): self.cyl(mat, p, q, r, r, col, n, (0, 0), uv2)

    def lathe(self, mat, base, prof, col, n=16, uv2=None, cols=None):
        """Turned shape about the vertical through base; prof: (radius, height) points from bottom to top."""
        base = np.asarray(base, float)
        for k, ((r0, y0), (r1, y1)) in enumerate(zip(prof[:-1], prof[1:])):
            if abs(r0 - r1) + abs(y0 - y1) < 1e-9: continue
            self.cyl(mat, base + (0, y0, 0), base + (0, y1 + (1e-6 if y1 == y0 else 0), 0), r0, r1, cols[k] if cols else col, n, (0, 0), uv2) if abs(y1 - y0) > 1e-6 else \
                self._ring(mat, base + (0, y0, 0), r0, r1, cols[k] if cols else col, n, uv2)

    def _ring(self, mat, c, r0, r1, col, n, uv2=None, up=1.0):
        V = []; N = []; UV = []; F = []
        for i in range(n + 1):
            t = 2 * math.pi * i / n; e = np.array([math.cos(t), 0, math.sin(t)])
            V += [c + e * r0, c + e * r1]; N += [(0, up, 0)] * 2; UV += [(e[0] * r0, e[2] * r0), (e[0] * r1, e[2] * r1)]
        for i in range(n): F += [(2 * i, 2 * i + 2, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 1)]
        self.add(mat, V, N, UV, F, col, None if uv2 is None else [uv2] * len(V))

    def grid(self, mat, P, col, UV=None, uv2=None):
        """Sheet through a rows x columns array of points (cloth, leaves); the material shows both sides."""
        P = np.asarray(P, float); r, c = P.shape[:2]; gu = np.gradient(P, axis=1); gv = np.gradient(P, axis=0)
        N = np.cross(gu, gv); N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
        if UV is None:
            UV = np.stack(np.meshgrid(np.linspace(0, 1, c), np.linspace(0, 1, r)), 2)
        idx = np.arange(r * c).reshape(r, c); a, b, cc, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
        F = np.concatenate([np.stack([a, b, cc], 1), np.stack([a, cc, d], 1)])
        C = np.asarray(col, float); C = C.reshape(-1, 4) if C.ndim == 3 else C
        self.add(mat, P.reshape(-1, 3), N.reshape(-1, 3), np.asarray(UV, float).reshape(-1, 2), F, C, None if uv2 is None else np.repeat(np.asarray(uv2, float)[None], r * c, 0))

    def quad(self, mat, p, col, uv=((0, 0), (1, 0), (1, 1), (0, 1)), uv2=None):
        p = np.asarray(p, float); n = _u(np.cross(p[1] - p[0], p[3] - p[0]))
        self.add(mat, p, [n], uv, [(0, 1, 2), (0, 2, 3)], col, None if uv2 is None else [uv2] * 4)

    def tris(self, level): return sum(len(g[5]) for g in self.collect(level).values())


def write_glb(path, groups):
    """One mesh, one primitive per material name. Attributes: position, normal, two texture coordinates, colour (linear RGBA)."""
    buf = bytearray(); views = []; acc = []; prims = []; mats = []
    def put(a, typ, ct, target, mm=False):
        while len(buf) % 4: buf.append(0)
        views.append({"buffer": 0, "byteOffset": len(buf), "byteLength": a.nbytes, "target": target}); buf.extend(a.tobytes())
        d = {"bufferView": len(views) - 1, "componentType": ct, "count": len(a), "type": typ}
        if mm: d["min"] = a.min(0).tolist(); d["max"] = a.max(0).tolist()
        acc.append(d); return len(acc) - 1
    for name, (V, N, UV, U2, C, F) in sorted(groups.items()):
        N = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        at = {"POSITION": put(V.astype(np.float32), "VEC3", 5126, 34962, True), "NORMAL": put(N.astype(np.float32), "VEC3", 5126, 34962),
              "TEXCOORD_0": put(UV.astype(np.float32), "VEC2", 5126, 34962), "TEXCOORD_1": put(U2.astype(np.float32), "VEC2", 5126, 34962),
              "COLOR_0": put(np.clip(C, 0, 1).astype(np.float32), "VEC4", 5126, 34962)}
        prims.append({"attributes": at, "indices": put(F.astype(np.uint32).reshape(-1), "SCALAR", 5125, 34963), "material": len(mats)}); mats.append({"name": name})
    while len(buf) % 4: buf.append(0)
    g = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": "b"}], "meshes": [{"primitives": prims, "name": "b"}],
         "materials": mats, "accessors": acc, "bufferViews": views, "buffers": [{"byteLength": len(buf)}]}
    j = json.dumps(g).encode(); j += b" " * (-len(j) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(j) + len(buf))); f.write(struct.pack("<II", len(j), 0x4E4F534A)); f.write(j)
        f.write(struct.pack("<II", len(buf), 0x004E4942)); f.write(buf)
