"""Small modelling kit: numpy primitives with rounded edges and levels of detail. z up, metres."""
import json, os, numpy as np
from math import pi, cos, sin
HERE = os.path.dirname(os.path.abspath(__file__)); SIGN = json.load(open(os.path.join(HERE, "signs.json")))
CLS = dict(paint=0, galv=1, plastic=2, concrete=3, wood=4, glass=5, lens=6, sign=7, iron=8, rubber=9, alu=10, fabric=11, pane=12)
LENS = dict(red=0, amber=1, green=2, walk=3, dont=4, lamp=5, screen=6)
def rot(yaw=0, pitch=0, roll=0):  # degrees: roll about y, pitch about x, yaw about z
    a, b, c = np.radians([yaw, pitch, roll]); Z = np.array([[cos(a), -sin(a), 0], [sin(a), cos(a), 0], [0, 0, 1]]); X = np.array([[1, 0, 0], [0, cos(b), -sin(b)], [0, sin(b), cos(b)]]); Y = np.array([[cos(c), 0, sin(c)], [0, 1, 0], [-sin(c), 0, cos(c)]]); return Z @ X @ Y

class Asset:
    def __init__(s, name, q): s.name, s.q, s.V, s.T, s.n, s.col, s.lamps = name, q, [], [], 0, [], []
    @property
    def seg(s): return (20, 10, 6)[s.q]
    def add(s, g, cls, rgb, at=(0, 0, 0), R=None, lod=2, extra=0.):
        if s.q > lod: return s
        P, N, U, T = (np.asarray(x) for x in g); R = np.eye(3) if R is None else R; P = P @ R.T + at; N = N @ R.T; n = len(P); c = np.zeros((n, 4)); c[:, :3] = rgb; c[:, 3] = CLS[cls] / 255
        A = P[T]; f = (np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]) * N[T].mean(1)).sum(1) < 0; T = np.where(f[:, None], T[:, ::-1], T)
        s.V.append(np.hstack([P, N, U, np.c_[P[:, 2], np.broadcast_to(extra, n)], c, np.zeros((n, 8))])); s.T.append(T + s.n); s.n += n; return s
    def hit(s, shape, *a): s.col.append(dict(shape=shape, a=[round(float(x), 3) for x in a])) if s.q == 0 else 0; return s   # box: centre, size; cyl: x, y, z0, z1, r
    def arrays(s, pane=False):
        V, T = np.vstack(s.V).astype(np.float32), np.vstack(s.T).astype(np.uint32); g = np.abs(V[T[:, 0], 13] * 255 - 12) < .5; return V, T[g == pane]
    # shorthand
    def box(s, cls, rgb, c, size, b=.01, R=None, lod=2): return s.add(box(size, min(b, min(size) * .45), s.q), cls, rgb, c, R, lod)
    # slim parts carry minus their radius in UV2.y: the shader keeps them at least about one pixel wide, so that far poles, arms and wires never break into steps
    def cyl(s, cls, rgb, x, y, z0, z1, r0, r1=None, lod=2, n=None): return s.lathe(cls, rgb, [(0, z0), (r0, z0), (r1 or r0, z1), (0, z1)], (x, y, 0), None, lod, n, slim=max(r0, r1 or 0) < .13)
    def lathe(s, cls, rgb, prof, at=(0, 0, 0), R=None, lod=2, n=None, slim=False): g = lathe(prof, n or s.seg); return s.add(g, cls, rgb, at, R, lod, -np.maximum(np.hypot(*g[0][:, :2].T), .001) if slim else 0.)
    def tube(s, cls, rgb, pts, r, lod=2, n=None, cap=True): n = n or max(5, s.seg // 2 + 2); g = tube(pts, r, n, cap); q = np.broadcast_to(np.asarray(r, float), len(pts)); return s.add(g, cls, rgb, (0, 0, 0), None, lod, -np.r_[np.repeat(q, n + 1), *([np.full(n, q[0]), np.full(n, q[-1])] if cap else [])])
    def plate(s, face, c, R=None, back=(.45, .46, .47), scale=1., lod=2, cls="sign"):
        """Sign plate facing +y at rest; c = centre."""
        r = SIGN[face]; w, h = r["size"][0] * scale, r["size"][1] * scale; sh = r["shape"]; m = 16 if sh == "disc" and s.q < 2 else 8
        P = {"rect": [(0, 0), (1, 0), (1, 1), (0, 1)], "diamond": [(.5, 0), (1, .5), (.5, 1), (0, .5)], "tri": [(.0, .1), (1, .1), (.5, .97)], "triup": [(.5, 0), (1, .99), (0, .99)]}.get(sh) or [(.5 + .5 * cos(2 * pi * (i + .5 * (sh == "oct")) / m), .5 + .5 * sin(2 * pi * (i + .5 * (sh == "oct")) / m)) for i in range(m)]
        if sh == "oct": P = [(.5 + (x - .5) / cos(pi / 8), .5 + (y - .5) / cos(pi / 8)) for x, y in P]
        P = np.array(P); u, v, du, dv = r["uv"]; big = 1.3 if sh == "diamond" else 1.
        if sh == "diamond": w, h = w * big, h * big
        X = np.c_[(.5 - P[:, 0]) * w, np.full(len(P), .004), (.5 - P[:, 1]) * h]; n = len(P); T = np.array([(0, i, i + 1) for i in range(1, n - 1)]); O = np.tile([0, 1., 0], (n, 1)); Y = X - [0, .008, 0]
        bl = face.startswith("blade_"); s.add((X, O, P if bl else np.c_[u + P[:, 0] * du, v + P[:, 1] * dv], T), cls, (1, 1, 1), c, R, lod, 1. + int(face[6:]) if bl else 0.); s.add((Y, -O, P, T), "alu", back, c, R, min(lod, 1)); return s
    def lens(s, kind, c, r, R=None, rect=None):
        if kind == "lamp" and s.q == 0: s.lamps.append([round(float(x), 3) for x in c])
        R = np.eye(3) if R is None else R; n = max(8, s.seg) if rect is None else 4
        P = np.array([(r * cos(2 * pi * i / n), 0, r * sin(2 * pi * i / n)) for i in range(n)]) if rect is None else np.array([(-rect[0] / 2, 0, -rect[1] / 2), (rect[0] / 2, 0, -rect[1] / 2), (rect[0] / 2, 0, rect[1] / 2), (-rect[0] / 2, 0, rect[1] / 2)])
        s.add((P, np.tile([0, 1., 0], (n, 1)), P[:, [0, 2]] / (r or 1) * .5 + .5, np.array([(0, i, i + 1) for i in range(1, n - 1)])), "lens", (LENS[kind] / 255, .5, 0), c, R)

def box(size, b, q=0):
    h = np.array(size) / 2; P, N = [], []; I = {}
    if q == 2: b = 0
    for ax in range(3):
        for sg in (-1, 1):
            for s1 in (-1, 1):
                for s2 in (-1, 1):
                    o = [k for k in range(3) if k != ax]; p = np.zeros(3); p[ax] = sg * h[ax]; p[o[0]] = s1 * (h[o[0]] - b); p[o[1]] = s2 * (h[o[1]] - b); n = np.zeros(3); n[ax] = sg; k = [0, 0, 0]; k[ax], k[o[0]], k[o[1]] = sg, s1, s2; I[(ax, *k)] = len(P); P.append(p); N.append(n)
    T = []; quad = lambda a, b, c, d: T.extend([(a, b, c), (a, c, d)]); S = (-1, 1)
    for ax in range(3):
        o = [k for k in range(3) if k != ax]
        for sg in S:
            f = lambda a, b_: I[(ax, *[sg if k == ax else a if k == o[0] else b_ for k in range(3)])]; quad(f(-1, -1), f(1, -1), f(1, 1), f(-1, 1))
            if b > 0:
                for s1 in S: g = lambda axis, t: I[(axis, *[t if k == ax else sg if k == o[0] else s1 for k in range(3)])]; quad(g(o[0], -1), g(o[0], 1), g(o[1], 1), g(o[1], -1))
    if b > 0: T += [tuple(I[(a, x, y, z)] for a in range(3)) for x in S for y in S for z in S]
    P, N = np.array(P), np.array(N); a = np.abs(N).argmax(1); U = np.stack([np.where(a == 0, P[:, 1], P[:, 0]), np.where(a == 2, P[:, 1], P[:, 2])], 1); return P, N, U, np.array(T)
def lathe(prof, n):
    P, N, U, T = [], [], [], []; a = np.linspace(0, 2 * pi, n + 1); c, s = np.cos(a), np.sin(a); prof = np.array(prof, float); d = np.diff(prof, axis=0); nr = np.stack([d[:, 1], -d[:, 0]], 1); nr /= np.maximum(np.linalg.norm(nr, axis=1, keepdims=True), 1e-9); acc = 0
    for i in range(len(d)):
        na, nb = nr[i], nr[i]
        if i > 0 and nr[i] @ nr[i - 1] > .6: na = nr[i] + nr[i - 1]
        if i < len(d) - 1 and nr[i] @ nr[i + 1] > .6: nb = nr[i] + nr[i + 1]
        k = sum(map(len, P)); L = np.linalg.norm(d[i])
        for (r, z), m, v in ((prof[i], na / np.linalg.norm(na), acc), (prof[i + 1], nb / np.linalg.norm(nb), acc + L)): P.append(np.c_[r * c, r * s, np.full(n + 1, z)]); N.append(np.c_[m[0] * c, m[0] * s, np.full(n + 1, m[1])]); U.append(np.c_[a * max(prof[:, 0]), np.full(n + 1, v)])
        acc += L; j = np.arange(n); e = n + 1; T += [np.c_[k + j, k + j + 1, k + j + e + 1], np.c_[k + j, k + j + e + 1, k + j + e]]
    P = np.vstack(P); T = np.vstack(T); A = P[T]; return P, np.vstack(N), np.vstack(U), T[np.linalg.norm(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), axis=1) > 1e-9]
def tube(pts, r, n=8, cap=True):
    X = np.array(pts, float); r = np.broadcast_to(np.asarray(r, float), len(X)); t = np.gradient(X, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); up = np.array([0, 0, 1.]) if abs(t[0, 2]) < .9 else np.array([1., 0, 0]); P, N, U = [], [], []; d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(X, axis=0), axis=1))]; a = np.linspace(0, 2 * pi, n + 1); u = np.cross(up, t[0])
    for i in range(len(X)):
        u = u - t[i] * (u @ t[i]); u /= np.linalg.norm(u); v = np.cross(t[i], u); q = np.cos(a)[:, None] * u + np.sin(a)[:, None] * v; P.append(X[i] + r[i] * q); N.append(q); U.append(np.c_[a * r[i], np.full(n + 1, d[i])])
    e = n + 1; T = [np.stack([i * e + np.arange(n), i * e + np.arange(n) + 1, (i + 1) * e + np.arange(n) + 1], 1) for i in range(len(X) - 1)] + [np.stack([i * e + np.arange(n), (i + 1) * e + np.arange(n) + 1, (i + 1) * e + np.arange(n)], 1) for i in range(len(X) - 1)]; P, N, U = map(np.vstack, (P, N, U))
    if cap:
        for i, sg in ((0, -1), (len(X) - 1, 1)): k = len(P); P = np.vstack([P, P[i * e:i * e + n]]); N = np.vstack([N, np.tile(sg * t[i], (n, 1))]); U = np.vstack([U, U[i * e:i * e + n]]); T.append(np.array([(k, k + j, k + j + 1) for j in range(1, n - 1)]))
    return P, N, U, np.vstack(T)
def arc(c, r, a0, a1, n, plane="xz"):
    a = np.radians(np.linspace(a0, a1, n)); A, B = c[0] + r * np.cos(a), c[1] + r * np.sin(a); return [(x, 0, z) if plane == "xz" else (0, x, z) for x, z in zip(A, B)]
