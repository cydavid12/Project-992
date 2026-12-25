"""Shapes that stand on roofs, in metres: x right, y forward, z up, foot at z = 0. Every part knows how far it is worth drawing (`reach`), so there is no second model:
small parts shrink into the roof with distance (shader), and what is too small from the nearest place the drive sees it is never written."""
import math

import numpy as np

MAT = dict(metal=0, louvre=1, wall=2, dark=3, paint=4, glass=5, cloth=6, leaf=7, fins=8, red=9, warm=10, white=11, net=12, solar=13, flag=14, wood=15, concrete=16)
FAR = 1500.0                                  # drawn no farther (cranes are)


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float) / 255


class Mesh:
    """Parts in world metres (east, north, up). put(): where the next parts stand; near: nearest distance the drive sees them from."""

    def __init__(self):
        self.p, self.n, self.uv, self.off, self.col, self.f, self.v = [], [], [], [], [], [], 0
        self.at(0, 0, 0)

    def at(self, x, y, z, yaw=0.0, near=0.0, cap=FAR):
        self.o, self.near, self.cap = np.array([x, y, z], float), near, cap
        c, s = math.cos(yaw), math.sin(yaw)
        self.R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
        return self

    def add(self, P, N, UV, F, off, reach, mat, col, thin=False):
        reach = min(reach, self.cap)
        if reach < self.near:
            return
        P, N, off = np.asarray(P, float), np.asarray(N, float), np.asarray(off, float)
        k = len(P)
        self.p.append(P @ self.R.T + self.o)
        self.n.append(N @ self.R.T)
        self.uv.append(np.asarray(UV, float))
        self.off.append(np.c_[off @ self.R.T, np.full(k, -reach if thin else reach)])
        self.col.append(np.c_[np.broadcast_to(np.clip(col, 0, 1) * 255, (k, 3)), np.full(k, MAT[mat])].round().astype(np.uint8))
        self.f.append(np.asarray(F, np.int64) + self.v)
        self.v += k

    # ---- parts
    def box(self, c, s, mat, col, reach=None, yaw=0.0, faces="flrbt", pitch=0.0, foot=None):
        """c: centre of the foot, s: width, depth, height; faces: front (-y) left right back top under."""
        w, d, h = np.array(s, float) / [2, 2, 1]
        cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
        R = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1.0]]) @ np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
        Q = {"f": ([[-w, -d, 0], [w, -d, 0], [w, -d, h], [-w, -d, h]], (0, -1, 0)), "b": ([[w, d, 0], [-w, d, 0], [-w, d, h], [w, d, h]], (0, 1, 0)),
             "l": ([[-w, d, 0], [-w, -d, 0], [-w, -d, h], [-w, d, h]], (-1, 0, 0)), "r": ([[w, -d, 0], [w, d, 0], [w, d, h], [w, -d, h]], (1, 0, 0)),
             "t": ([[-w, -d, h], [w, -d, h], [w, d, h], [-w, d, h]], (0, 0, 1)), "u": ([[-w, d, 0], [w, d, 0], [w, -d, 0], [-w, -d, 0]], (0, 0, -1))}
        P, N, U, F = [], [], [], []
        for f in faces:
            q, n = Q[f]
            a, b = (2 * w, 2 * d) if f in "tu" else (2 * w if f in "fb" else 2 * d, h)
            F += [[len(P), len(P) + 1, len(P) + 2], [len(P), len(P) + 2, len(P) + 3]]
            P += q
            N += [n] * 4
            U += [[0, 0], [a, 0], [a, b], [0, b]]
        P, N = np.array(P, float) @ R.T, np.array(N, float) @ R.T
        reach = reach or 520 * sorted((2 * w, 2 * d, h))[1]
        self.add(P + c, N, U, F, P if foot is None else P + c - np.asarray(foot, float), reach, mat, col)

    def tube(self, a, b, r, mat, col, reach=400, n=4, cap=False, r2=None):
        """Thin: the shader keeps it at least a pixel wide."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = b - a
        L = np.linalg.norm(d)
        d = d / L
        u = np.cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0))
        u /= np.linalg.norm(u)
        w = np.cross(d, u)
        t = np.arange(n + 1) * 2 * math.pi / n + math.pi / 4
        e = np.outer(np.cos(t), u) + np.outer(np.sin(t), w)
        r2 = r if r2 is None else r2
        i = np.arange(n)
        P, O = np.r_[a + e * r, b + e * r2], np.r_[e * r, e * r2]
        U = np.c_[np.r_[t * r, t * r], np.r_[0 * t, 0 * t + L]]
        F = np.r_[np.c_[i, i + 1, i + n + 2], np.c_[i, i + n + 2, i + n + 1]]
        self.add(P, np.r_[e, e], U, F, O, reach, mat, col, True)

    def cyl(self, c, r, h, mat, col, reach=None, n=14, r2=None, top=True, z0=0.0, inside=None):
        """Upright; r2 other radius at the top; inside: colour of a recessed opening."""
        r2 = r if r2 is None else r2
        t = np.arange(n + 1) * 2 * math.pi / n
        e = np.c_[np.cos(t), np.sin(t), 0 * t]
        c = np.asarray(c, float)
        lo, hi = c + e * r + [0, 0, z0], c + e * r2 + [0, 0, z0 + h]
        i = np.arange(n)
        nn = e + [0, 0, (r - r2) / max(h, 1e-3)]
        nn /= np.linalg.norm(nn, axis=1, keepdims=True)
        reach = reach or 520 * min(2 * r, max(h, r))
        self.add(np.r_[lo, hi], np.r_[nn, nn], np.c_[np.r_[t * r, t * r], np.r_[0 * t, 0 * t + h]], np.r_[np.c_[i, i + 1, i + n + 2], np.c_[i, i + n + 2, i + n + 1]], np.r_[lo, hi] - c, reach, mat, col)
        if top and r2 > .02:
            q = c + e[:-1] * r2 + [0, 0, z0 + h - (.12 if inside is not None else 0)]
            self.add(q, np.tile([0, 0, 1.], (n, 1)), e[:-1, :2] * r2, [[0, k, k + 1] for k in range(1, n - 1)], q - c, reach, mat if inside is None else "dark", col if inside is None else inside)

    def quad(self, q, mat, col, reach, both=False, foot=None, uv=None):
        q = np.asarray(q, float)
        n = np.cross(q[1] - q[0], q[3] - q[0])
        n /= np.linalg.norm(n)
        a, b = np.linalg.norm(q[1] - q[0]), np.linalg.norm(q[3] - q[0])
        uv = [[0, 0], [a, 0], [a, b], [0, b]] if uv is None else uv
        o = q - (q.mean(0) * [1, 1, 0] + [0, 0, q[:, 2].min()] if foot is None else np.asarray(foot, float))
        self.add(q, [n] * 4, uv, [[0, 1, 2], [0, 2, 3]], o, reach, mat, col)
        if both:
            self.add(q[::-1], [-n] * 4, uv[::-1], [[0, 1, 2], [0, 2, 3]], o[::-1], reach, mat, col)

    def ball(self, c, r, mat, col, reach, n=6, sq=(1, 1, 1), thin=False, foot=None):
        a = np.linspace(-math.pi / 2, math.pi / 2, n // 2 + 2)
        t = np.arange(n + 1) * 2 * math.pi / n
        A, T = np.meshgrid(a, t, indexing="ij")
        e = np.stack([np.cos(A) * np.cos(T), np.cos(A) * np.sin(T), np.sin(A)], -1).reshape(-1, 3)
        i, j = np.meshgrid(np.arange(len(a) - 1), np.arange(n), indexing="ij")
        q = (i * (n + 1) + j).ravel()
        F = np.r_[np.c_[q, q + 1, q + n + 2], np.c_[q, q + n + 2, q + n + 1]]
        P = e * r * sq
        self.add(P + c, e, np.c_[T.ravel(), A.ravel()] * r, F, P if foot is None else P + c - np.asarray(foot, float), reach, mat, col, thin)

    def gem(self, c, r, mat, col, reach):
        """Lamp: eight faces, never under its least size in pixels."""
        e = np.array([[1, 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1.]])
        self.add(e * r + c, e, np.zeros((6, 2)), [[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4], [1, 0, 5], [2, 1, 5], [3, 2, 5], [0, 3, 5]], e * r, reach, mat, col, True)

    def arrays(self):
        """Godot frame (x, up, -north); its front faces run clockwise."""
        if not self.v:
            return None
        g = lambda a: np.c_[a[:, 0], a[:, 2], -a[:, 1]]
        off = np.concatenate(self.off)
        return g(np.concatenate(self.p)), g(np.concatenate(self.n)), np.concatenate(self.uv), np.c_[g(off[:, :3]), off[:, 3]], np.concatenate(self.col), np.concatenate(self.f)[:, ::-1]


GALV, WHITE, GREY, DARK = rgb("b4b7b6"), rgb("d9d8d2"), rgb("8d908f"), rgb("2d2f30")


def tone(r, c, a=.1):
    return np.clip(c * r.uniform(1 - a, 1 + a * .4) * (1 + r.uniform(-.02, .02, 3)), 0, .92)


# ------------------------------------------------------------------ things on the roof. w, d: room they fill, h: height
def rtu(m, r, w, d, h):
    """Packaged air conditioner on a kerb: louvred end, panel seams, fan rings, duct down into the roof."""
    c = tone(r, WHITE if r.random() < .5 else GALV)
    dl = min(1.4, w * .22)
    m.box((dl / 2, 0, 0), (w - dl - .15, d - .1, .28), "dark", DARK)
    m.box((dl / 2, 0, .28), (w - dl, d, h - .28), "metal", c)
    m.box((dl / 2, 0, h), (w - dl + .08, d + .08, .05), "metal", c * .93)
    x = w / 2
    m.box((x - w * .2, -d / 2 - .012, .42), (w * .32, .02, h - .6), "fins", c * .5, faces="flrt")
    m.box((x - w * .2, d / 2 + .012, .42), (w * .32, .02, h - .6), "fins", c * .5, faces="blrt")
    m.box((x + .012, 0, .42), (.02, d * .8, h - .6), "louvre", c * .75, faces="rfbt")
    for i in range(1 if w < 2.6 else 2):
        m.cyl((x - .75 - i * 1.15, 0, h + .05), .46, .16, "dark", DARK, inside=DARK * .5, n=12)
    m.box((dl - x + w * .12, -d / 2 - .02, .75), (.34, .05, .45), "metal", c * .85, faces="flrtu")
    hh = h * .62                                                  # duct: out of the end, elbow, into the roof
    m.box((dl / 2 - w / 2 - dl / 2 + .1, 0, .06), (dl + .2, d * .5, hh), "metal", tone(r, GALV))
    m.box((-w / 2 + dl * .45, 0, 0), (dl * .9 + .1, d * .5 + .12, .12), "dark", DARK)


def condenser(m, r, w, d, h):
    """Row of small split units on a steel stand."""
    n = max(1, int(w / 1.05))
    c = tone(r, rgb("cfcdc4"))
    s = .28 if h < 1.4 else h - .95
    for y in (-.28, .28):
        m.tube((-n * .52, y, s), (n * .52, y, s), .035, "metal", GREY, 260)
    for i in range(n):
        x = (i - (n - 1) / 2) * 1.05
        for y in (-.28, .28):
            m.tube((x - .38, y, 0), (x - .38, y, s), .03, "metal", GREY, 220)
        k = c * r.uniform(.85, 1)
        m.box((x, 0, s), (.86, .82, .8), "fins", k * .62, 620)
        m.box((x, 0, s + .8), (.92, .88, .06), "metal", k, 620)
        m.cyl((x, 0, s + .86), .33, .05, "dark", DARK, 300, inside=DARK * .4, n=10)
        for q in ((-.44, -.42), (.44, -.42), (-.44, .42), (.44, .42)):
            m.box((x + q[0], q[1], s), (.06, .06, .8), "metal", k, 300)
    m.tube((-n * .5, .55, .12), (n * .55, .55, .12), .05, "dark", rgb("e2e0da"), 260)


def tower_cooler(m, r, w, d, h):
    """Cooling tower: louvred intake below, sheet casing, fan stacks on top, ladder and pipes."""
    c = tone(r, rgb("c3c4bd"))
    h = max(h, 2.6)
    for x in np.linspace(-w / 2 + .15, w / 2 - .15, max(2, int(w / 2.4) + 1)):
        m.box((x, 0, 0), (.18, d - .2, .55), "paint", GREY)
    m.box((0, 0, .5), (w, d, .3), "metal", c * .85)
    b = h * .42
    m.box((0, 0, .8), (w - .06, d - .06, b), "louvre", c * .72)
    m.box((0, 0, .8 + b), (w, d, h - b - .8), "metal", c)
    n = max(1, int(round(w / max(d, 1.8))))
    for i in range(n):
        x = (i - (n - 1) / 2) * w / n
        R = min(w / n, d) * .4
        m.cyl((x, 0, h), R * 1.04, .75, "metal", c * .97, 900, inside=DARK * .6, r2=R, n=18)
        m.tube((x - R, 0, h + .74), (x + R, 0, h + .74), .04, "dark", GREY, 240)
        m.tube((x, -R, h + .74), (x, R, h + .74), .04, "dark", GREY, 240)
    for y in (-.2, .2):
        m.tube((w / 2 + .12, y, .1), (w / 2 + .12, y, h + 1.05), .025, "metal", GALV, 260)
    for z in np.arange(.4, h + .2, .34):
        m.tube((w / 2 + .12, -.2, z), (w / 2 + .12, .2, z), .014, "metal", GALV, 110)
    q = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
    for a, b in zip(q, q[1:] + q[:1]):
        for z in (.55, 1.05):
            m.tube((*a, h + z), (*b, h + z), .02, "metal", GALV, 280)
        m.tube((*a, h), (*a, h + 1.05), .025, "metal", GALV, 280)
    m.tube((-w / 2 - .3, d * .2, 0), (-w / 2 - .3, d * .2, h * .8), .11, "paint", rgb("5d7f77"), 420, 6)
    m.tube((-w / 2 - .3, d * .2, h * .8), (-w / 2, d * .2, h * .8), .11, "paint", rgb("5d7f77"), 420, 6)


def stair(m, r, w, d, h, wall):
    """Stair or lift house: coping with an overhang, steel door, vent, lamp, ladder and an antenna or two on the roof of it."""
    c = np.clip(wall, 0, .9)
    m.box((0, 0, 0), (w, d, h), "wall", c, FAR)
    m.box((0, 0, h), (w + .16, d + .16, .1), "metal", tone(r, GREY), 900, faces="flrbtu")
    s = -1 if r.random() < .5 else 1
    x = s * min(w * .2, w / 2 - .7)
    f = "fb"[r.integers(2)]
    y = (-1 if f == "f" else 1) * (d / 2 + .02)
    m.box((x, y, .06), (1.0, .05, 2.1), "paint", tone(r, rgb(str(r.choice(["7f8a8c", "5d5f5e", "a7a294", "3f5a63"])))), 420, faces=f + "lrt")
    m.box((x, y, 2.16), (1.24, .5, .07), "metal", GREY, 300, faces=f + "lrtu")
    m.box((x + .85, y, 1.95), (.16, .12, .2), "warm", rgb("fff0d0"), 420, faces=f + "lrtu")
    if w > 3:
        m.box((-x, y, h * .55), (min(1.3, w * .3), .05, .7), "louvre", c * .6, 420, faces=f + "lrt")
    for q in (-.2, .2):
        m.tube((w / 2 + .1, q, .2), (w / 2 + .1, q, h + .7), .022, "metal", GALV, 260)
    for z in np.arange(.4, h, .33):
        m.tube((w / 2 + .1, -.2, z), (w / 2 + .1, .2, z), .013, "metal", GALV, 100)
    if r.random() < .5:
        whip(m, r, (r.uniform(-.3, .3) * w, r.uniform(-.3, .3) * d, h), r.uniform(2, 5))


def whip(m, r, p, h):
    p = np.asarray(p, float)
    m.tube(p, p + [0, 0, h * .45], .035, "metal", GREY, 700)
    m.tube(p + [0, 0, h * .45], p + [0, 0, h], .014, "paint", WHITE, 500)


def screen(m, r, w, d, h):
    """Louvred wall round the machinery of newer towers, on posts, open below."""
    c = tone(r, rgb(str(r.choice(["b9bcbc", "8f9698", "d4d3cd", "a09d96", "6d7376"]))))
    lo = .35
    q = np.array([(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)])
    for a, b in zip(q, np.roll(q, -1, 0)):
        L = np.hypot(*(b - a))
        yaw = math.atan2(*(b - a)[::-1])
        m.box((*(a + b) / 2, lo), (L, .12, h - lo), "louvre", c, FAR, yaw, "fbt")
        m.box((*(a + b) / 2, h), (L + .2, .22, .1), "metal", c * .9, 700, yaw)
        for t in np.linspace(0, 1, max(2, int(L / 3.2) + 1))[:-1]:
            m.box((*(a + (b - a) * t), 0), (.14, .2, h), "paint", c * .7, 420, yaw)


def vents(m, r, w, d, h):
    """Mushroom vents, goosenecks, plumbing stacks, a turbine."""
    for _ in range(int(3 + w * d / 4)):
        x, y = r.uniform(-w / 2, w / 2), r.uniform(-d / 2, d / 2)
        k = r.random()
        if k < .4:
            m.tube((x, y, 0), (x, y, r.uniform(.4, .9)), .06, "paint", tone(r, WHITE), 260, 6)
        elif k < .7:
            s = r.uniform(.2, .38)
            m.cyl((x, y, 0), s * .6, .5, "metal", GALV, 420, 10, top=False)
            m.cyl((x, y, .45), s * 1.25, .2, "metal", tone(r, GALV), 420, 10, r2=s * .5)
        else:
            m.cyl((x, y, 0), .16, .4, "metal", GALV, 300, 8, top=False)
            m.ball((x, y, .58), .24, "fins", tone(r, GALV), 330, 8, foot=(x, y, 0))


def kitchen(m, r, w, d, h):
    """Restaurant exhaust: duct up through the roof, along it, and a fan at the end."""
    c = tone(r, GALV)
    m.box((-w / 2 + .35, 0, 0), (.6, .6, 1.1), "metal", c)
    m.box((0, 0, .65), (w - .2, .5, .5), "metal", c * .97, 520)
    for x in np.arange(-w / 2 + 1, w / 2 - .4, 1.6):
        m.box((x, 0, 0), (.06, .56, .65), "paint", GREY, 220)
    m.box((w / 2 - .45, 0, .35), (.95, .95, 1.0), "metal", c * .9)
    m.cyl((w / 2 - .45, 0, 1.35), .36, .7, "metal", c, 520, 12, inside=DARK)


def tank(m, r, w, d, h):
    """Steel or glass-fibre water tank on a low frame."""
    R, h = min(w, d) / 2, max(h, 2.2)
    c = tone(r, rgb(str(r.choice(["d7d5cc", "bfc6c5", "9fb0ac"]))))
    for a in np.arange(4) * math.pi / 2 + .7:
        m.box((math.cos(a) * R * .8, math.sin(a) * R * .8, 0), (.16, .16, .7), "paint", GREY, 420)
    m.cyl((0, 0, .6), R, h - .9, "metal", c, FAR, 22, top=False)
    m.cyl((0, 0, h - .3), R * 1.02, .3, "metal", c * .95, FAR, 22, r2=.25)
    for z in np.linspace(.9, h - .5, 4):
        m.cyl((0, 0, z), R + .025, .07, "metal", c * .75, 330, 22, top=False)
    for q in (-.2, .2):
        m.tube((R + .1, q, .1), (R + .1, q, h), .022, "metal", GALV, 260)
    m.tube((-R * .5, -R - .12, 0), (-R * .5, -R - .12, h * .8), .07, "paint", rgb("a24b3b"), 330, 6)


def dish(m, r, w, d, h):
    """Satellite dish that looks at the southern sky: a shallow bowl on a post."""
    R = min(w, d, 2.8) * .42
    n, k = 14, 3
    el = math.radians(48)
    t = np.arange(n + 1) * 2 * math.pi / n
    P, U = [], []
    for i in range(k + 1):
        q = R * i / k
        P.append(np.c_[q * np.cos(t), q * np.sin(t), np.full(n + 1, .28 * q * q / R)])
        U.append(np.c_[t * 0 + q, t])
    P, U = np.concatenate(P), np.concatenate(U)
    N = np.c_[-.56 * P[:, :2] / R, np.ones(len(P))]
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    a = math.pi / 2 - el                                          # tips the bowl's axis from the zenith toward -y (south when the caller gives yaw 0)
    T = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]]) @ np.eye(3)
    P, N, c = P @ T.T, N @ T.T, np.array([0, 0, .55 + R])
    i, j = np.meshgrid(np.arange(k), np.arange(n), indexing="ij")
    q = (i * (n + 1) + j).ravel()
    F = np.r_[np.c_[q, q + n + 1, q + n + 2], np.c_[q, q + n + 2, q + 1]]
    col = tone(r, rgb("d2d2cc"))
    m.add(P + c, N, U, F, P + c, 900 * R, "paint", col)
    m.add(P + c, -N, U, F[:, ::-1], P + c, 900 * R, "paint", col * .8)
    m.tube((0, 0, 0), c, .07, "metal", GREY, 420, 6)
    f = c + T @ [0, 0, R * .9]
    for g in (0, 2.1, 4.2):
        m.tube(c + T @ [R * math.cos(g), R * math.sin(g), .28 * R], f, .02, "metal", GREY, 240)
    m.box(f - [0, 0, .08], (.16, .16, .16), "paint", GREY, 300)


def mast(m, r, h, lamp):
    """Lattice mast with whips, small dishes and stays."""
    s = .32
    c = tone(r, GALV)
    k = [np.array([s * math.cos(a), s * math.sin(a)]) for a in (0, 2.094, 4.189)]
    for p in k:
        m.tube((*p, 0), (*p, h), .035, "metal", c, FAR)
    z = 0.0
    i = 0
    while z < h - .8:
        for a in range(3):
            p, q = k[a], k[(a + 1) % 3]
            m.tube((*(p if i % 2 else q), z), (*(q if i % 2 else p), z + .8), .014, "metal", c, 230)
        z += .8
        i += 1
    m.tube((0, 0, h), (0, 0, h + r.uniform(2, 4)), .025, "paint", WHITE, FAR)
    for z in r.uniform(.45, .95, 4) * h:
        a = r.uniform(0, 6.28)
        p = np.array([math.cos(a), math.sin(a), 0])
        m.tube(p * .2 + [0, 0, z], p * .9 + [0, 0, z], .03, "metal", c, 420)
        if r.random() < .5:
            m.cyl(p * .95 + [0, 0, z - .3], .3, .6, "paint", tone(r, WHITE), 620, 10)
        else:
            m.tube(p * .9 + [0, 0, z - .2], p * .9 + [0, 0, z + 2], .03, "paint", WHITE, 700)
    if h > 8:
        for a in (.5, 2.6, 4.7):
            m.tube((0, 0, h * .8), (math.cos(a) * h * .3, math.sin(a) * h * .3, 0), .01, "dark", GREY, 330)
    if lamp:
        m.gem((0, 0, h + .12), .16, "red", rgb("ff2a18"), 9000)


def cells(m, r, w, d, h):
    """Mobile phone antennas: three tall white panels on a pipe frame, radio boxes behind, at the roof edge (-y side)."""
    c = tone(r, WHITE)
    for z in (.7, 1.9):
        m.tube((-w / 2, 0, z), (w / 2, 0, z), .04, "metal", GALV, 420)
    for x in np.linspace(-w / 2, w / 2, 4):
        m.tube((x, 0, 0), (x, 0, 2.9), .04, "metal", GALV, 520)
        m.tube((x, 0, 1.8), (x, .9, 0), .03, "metal", GALV, 240)
        m.box((x, -.16, .9), (.3, .14, 2.0), "paint", c, 900)
        m.box((x, .14, 1.1), (.32, .18, .55), "metal", c * .9, 330)


def solar(m, r, w, d, h):
    for y in np.arange(-d / 2 + .6, d / 2 - .4, 1.5):
        n = int(w / 1.05)
        for i in range(n):
            x = (i - (n - 1) / 2) * 1.05
            m.box((x, y, .3), (1.0, 1.62, .04), "solar", rgb("1a2438"), 620, pitch=.22)
        m.tube((-n * .52, y + .5, 0), (-n * .52, y + .5, .5), .025, "metal", GALV, 160)
        m.tube((n * .52, y + .5, 0), (n * .52, y + .5, .5), .025, "metal", GALV, 160)


def palm(m, r, h):
    """Small palm in a tub, for terraces seen from the street: arched blades, no card."""
    m.cyl((0, 0, 0), .42, .62, "concrete", tone(r, rgb("cfcac0")), 420, 12, r2=.5, inside=rgb("4a3a2a"))
    top = np.array([r.uniform(-.25, .25), r.uniform(-.25, .25), h])
    m.tube((0, 0, .5), top, .09, "wood", rgb("7d6a52"), 620, 6, r2=.06)
    n = 11
    for i in range(n):
        a = i * 2.4 + r.uniform(-.2, .2)
        L, up = r.uniform(1.2, 1.75), r.uniform(-.1, .95)
        dx = np.array([math.cos(a), math.sin(a), 0])
        side = np.array([-dx[1], dx[0], 0])
        g = rgb("4f7038") * r.uniform(.75, 1.15)
        pts = [top + dx * L * t + [0, 0, L * (up * t - 1.05 * t * t)] for t in (0, .3, .62, 1)]
        wd = (.05, .26, .24, .03)
        for j in range(3):
            for sg in (-1, 1):                                    # two halves in a V, seen from both sides
                e0, e1 = side * sg * wd[j] - [0, 0, wd[j] * .45], side * sg * wd[j + 1] - [0, 0, wd[j + 1] * .45]
                q = [pts[j], pts[j + 1], pts[j + 1] + e1, pts[j] + e0]
                m.quad(q if sg < 0 else q[::-1], "leaf", g, 430, True, foot=top, uv=[[j / 3, 0], [(j + 1) / 3, 0], [(j + 1) / 3, 1], [j / 3, 1]] if sg < 0 else [[j / 3, 1], [(j + 1) / 3, 1], [(j + 1) / 3, 0], [j / 3, 0]])


def umbrella(m, r, col, s=1.35):
    m.tube((0, 0, 0), (0, 0, 2.7), .03, "metal", GREY, 330)
    n, z0, z1 = 8, 2.12, 2.72
    a = np.arange(n + 1) * 2 * math.pi / n + .39
    e = np.c_[np.cos(a), np.sin(a), 0 * a] * s
    for i in range(n):
        p, q, t = e[i] + [0, 0, z0], e[i + 1] + [0, 0, z0], np.array([0, 0, z1])
        k = col * (1.0 if i % 2 else .94)
        N = np.cross(q - p, t - p)
        N /= np.linalg.norm(N)
        P, u = [p, q, t], [[0, 0], [1, 0], [.5, 1.4]]
        m.add(P, [N] * 3, u, [[0, 1, 2]], np.array(P) - t, 900, "cloth", k)
        m.add(P[::-1], [-N] * 3, u[::-1], [[0, 1, 2]], np.array(P[::-1]) - t, 520, "cloth", k * .6)
        m.quad([p - [0, 0, .16], q - [0, 0, .16], q, p], "cloth", k * .95, 420, True, foot=t)


def cabana(m, r, col, w=3.0, d=2.6):
    c = rgb("e9e6df")
    for x in (-w / 2, w / 2):
        for y in (-d / 2, d / 2):
            m.box((x, y, 0), (.1, .1, 2.5), "paint", c, 420)
    m.box((0, 0, 2.5), (w + .3, d + .3, .16), "cloth", col, 1000, faces="flrbtu")
    for x in (-w / 2, w / 2):
        for i in range(4):
            y = -d / 2 + .12 + i * .09
            m.box((x, y, .1), (.07, .1, 2.35), "cloth", col * (.93 if i % 2 else 1), 330)
    m.box((0, d * .25, .05), (w * .8, .9, .45), "cloth", rgb("f0eee8"), 420)


def flagpole(m, r, h):
    m.tube((0, 0, 0), (0, 0, h), .05, "metal", rgb("d8d9d8"), 1200, 6, r2=.03)
    m.ball((0, 0, h + .06), .09, "metal", rgb("c9a648"), 500, foot=(0, 0, h))
    m.flags = getattr(m, "flags", [])
    m.flags.append([*(m.R @ [0, 0, h - .1] + m.o), h])



def rail(m, a, b, z, kind, near):
    """Guard along a roof edge from a to b (world metres), z: where it stands."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.hypot(*(b - a))
    if L < 1.5:
        return
    m.at((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, z, math.atan2(*(b - a)[::-1]), near)
    n = max(1, int(round(L / 1.5)))
    X = np.linspace(-L / 2, L / 2, n + 1)
    if kind == "glass":
        m.box((0, 0, .06), (L, .018, 1.02), "glass", rgb("9fc4bd"), 700, faces="fb")
        m.tube((-L / 2, 0, 1.1), (L / 2, 0, 1.1), .025, "metal", rgb("c8cbcb"), 520)
        for x in X:
            m.box((x, 0, 0), (.05, .06, 1.08), "metal", rgb("b9bcbc"), 260)
    else:
        c = GALV if kind == "pipe" else rgb("e6e5e0")
        for zz in (.55, 1.06):
            m.tube((-L / 2, 0, zz), (L / 2, 0, zz), .022, "metal", c, 420)
        for x in X:
            m.tube((x, 0, 0), (x, 0, 1.06), .022, "metal", c, 300)


# ------------------------------------------------------------------ cranes: mast stands still, the top turns
def lattice(m, a, b, w, n, col, up=(0, 0, 1), tri=False, reach=1100, r=.07):
    """Truss from a to b, w wide: chords, zigzag braces."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    s = np.cross(d, up)
    s /= np.linalg.norm(s)
    u = np.cross(s, d)
    K = [-s * w / 2, s * w / 2, u * w * .95] if tri else [(-s - u) * w / 2, (s - u) * w / 2, (s + u) * w / 2, (-s + u) * w / 2]
    for k in K:
        m.tube(a + k, b + k, r * 1.5, "paint", col, 9000)
    t = np.linspace(0, 1, n + 1)
    for i in range(n):
        p, q = a + (b - a) * t[i], a + (b - a) * t[i + 1]
        for j in range(len(K)):
            k, l = K[j], K[(j + 1) % len(K)]
            m.tube(p + (k if i % 2 else l), q + (l if i % 2 else k), r * .75, "paint", col, reach)
            if i % 2 == 0:
                m.tube(p + k, p + l, r * .6, "paint", col, 600)


def crane_mast(m, h, col):
    lattice(m, (0, 0, -6), (0, 0, h), 2.0, int((h + 6) / 2.1), col, up=(0, 1, 0))
    m.box((0, 0, h * .45), (2.7, 2.7, .25), "metal", GREY, 1500)      # landing
    m.cyl((0, 0, h - .2), 1.25, .8, "dark", GREY, 4000, 14)


def crane_top(m, r, kind, col):
    """Origin on the slewing ring, jib toward +x."""
    m.box((0, 0, .4), (2.2, 2.2, 1.6), "paint", col * .9, 6000)
    m.box((1.2, -1.75, .3), (1.7, 1.3, 2.0), "paint", rgb("e8e8e4"), 6000)               # cab
    m.box((1.72, -1.75, .75), (.72, 1.36, 1.35), "glass", rgb("3d5560"), 2500, faces="frbt")
    if kind == "flat":
        L = 52.0
        lattice(m, (0, 0, 2.6), (L, 0, 2.6), 1.6, 26, col, tri=True)
        lattice(m, (0, 0, 2.6), (-15, 0, 2.6), 1.6, 7, col, tri=True)
        for x in (-13.6, -12.5, -11.4):
            m.box((x, 0, .2), (.95, 1.5, 3.0), "concrete", rgb("a5a29b"), 9000)
        m.box((-8, 0, 3.4), (2.6, 1.4, 1.3), "paint", rgb("9a9d9c"), 3000)               # winch
        t = 31.0
        m.box((t, 0, 1.9), (1.6, 1.5, .4), "paint", GREY, 2500)
        hook, top, tip = 24.0, 1.9, (L, 0, 3.4)
    else:
        L, e = 48.0, math.radians(57)
        tip = np.array([1.2 + L * math.cos(e), 0, 1.6 + L * math.sin(e)])
        lattice(m, (1.2, 0, 1.6), tip, 1.5, 24, col, up=(-1, 0, .3))
        for y in (-.8, .8):                                                              # A-frame and stays
            m.tube((.4, y, 2), (-4.5, y * .5, 11), .12, "paint", col, 9000)
            m.tube((-6.5, y, 1.6), (-4.5, y * .5, 11), .1, "paint", col, 9000)
            m.tube((-4.5, y * .5, 11), tip * [.92, 1, .92] + [0, y * .3, .6], .03, "dark", DARK, 6000)
        m.box((-4.2, 0, .7), (8.6, 1.9, .5), "paint", col * .85, 6000)
        for x in (-8.0, -6.9, -5.8):
            m.box((x, 0, -.6), (.95, 2.3, 2.2), "concrete", rgb("a5a29b"), 9000)
        m.box((-2.6, 0, 1.2), (2.4, 1.6, 1.5), "paint", rgb("9a9d9c"), 3000)
        t, hook, top = tip[0], tip[2] + 14, tip[2]
    for y in (-.25, .25):
        m.tube((t, y, top), (t, y * .4, top - hook), .02, "dark", DARK, 2500)
    m.box((t, 0, top - hook - 1.1), (.55, .4, 1.1), "paint", rgb("d8b02c"), 2500, faces="flrbtu")
    m.tube((t, 0, top - hook - 1.1), (t, 0, top - hook - 1.6), .06, "dark", DARK, 1200)
    m.gem(np.asarray(tip, float) + [0, 0, .5], .2, "red", rgb("ff2a18"), 9000)
    m.gem((0, 0, 4.6) if kind == "flat" else (-4.5, 0, 11.5), .2, "red", rgb("ff2a18"), 9000)


def cradle(m, r):
    """Window cleaners' cradle with two people; origin at the rail where the ropes hold, wall toward +y."""
    L = 4.6
    a = rgb("c9ccca")
    m.box((0, 0, -1.25), (L, .72, .1), "metal", a * .7, 1200, faces="flrbtu")
    for y, z in ((-.35, -.7), (-.35, -.15), (.35, -.45)):
        m.tube((-L / 2, y, z), (L / 2, y, z), .025, "metal", a, 700)
    for x in np.linspace(-L / 2, L / 2, 6):
        for y in (-.35, .35):
            m.tube((x, y, -1.2), (x, y, -.15 if y < 0 else -.45), .022, "metal", a, 420)
    m.box((0, -.37, -1.2), (L, .02, .5), "net", rgb("3f6f9a"), 700, faces="fb")
    for x in (-L / 2 - .1, L / 2 + .1):
        m.box((x, 0, -1.2), (.3, .5, .95), "paint", rgb("d8a62a"), 800)
    for x, sh, hat in ((-1.1, "d9622b", "f2f2ee"), (.9, "2f4a6b", "e0b13a")):
        sk = rgb(str(r.choice(["8a5a3c", "c08a63", "5b3a28"])))
        foot = (x, 0, -1.15)
        for s in (-.09, .09):
            m.tube((x + s, 0, -1.15), (x + s, .02, -.32), .085, "cloth", rgb("2c3340"), 700, 7, r2=.1)
        m.ball((x, .02, -.02), .2, "cloth", rgb(sh), 700, 9, (1.0, .66, 1.75), foot=foot)
        m.ball((x, .05, .48), .115, "cloth", sk, 700, 8, (.85, 1, 1.15), foot=foot)
        m.ball((x, .04, .55), .14, "paint", rgb(hat), 700, 8, (1, 1.12, .8), foot=foot)
        m.tube((x - .2, .04, .2), (x - .24, .36, .3), .05, "cloth", rgb(sh), 420, 6)
        m.tube((x + .2, .04, .22), (x + .3, .42, .66), .05, "cloth", rgb(sh), 420, 6)
    m.cyl((-.1, .1, -1.15), .15, .28, "paint", rgb("3a6ea8"), 300, 10)


def frame(m, r, poly, z, floors, fh, ear, near):
    """Building site on top of a tower: slabs with their edge, round columns, core walls one storey ahead, nets on the upper edges, starter bars, props.
    poly: outline [(x, y)] anticlockwise, z: top of the finished part."""
    from shapely.geometry import Point, Polygon
    c = rgb("b3aea4")
    P = Polygon(poly).buffer(-.35, join_style=2)
    if P.geom_type != "Polygon":
        P = max(P.geoms, key=lambda q: q.area)
    from shapely.geometry.polygon import orient
    q = np.asarray(orient(P).exterior.coords)[:-1]
    cx, cy = P.centroid.coords[0]
    m.at(cx, cy, z, 0, near, 9000)
    q = q - [cx, cy]
    v, f = ear(q)
    x0, y0, x1, y1 = Polygon(q).bounds
    inner = Polygon(q).buffer(-.9)
    for k in range(floors + 1):
        zz = k * fh
        for s, h in ((1, zz + .24), (-1, zz)):
            pp = np.c_[v, np.full(len(v), h)]
            m.add(pp, np.tile([0, 0, float(s)], (len(v), 1)), v, f if s > 0 else f[:, ::-1], pp * 0, 9000, "concrete", c * (1 if s > 0 else .8))
        for a, b in zip(q, np.roll(q, -1, 0)):
            L = np.hypot(*(b - a))
            if L < .3:
                continue
            t = (b - a) / L
            n = np.array([t[1], -t[0], 0])
            e = [[*a, zz], [*b, zz], [*b, zz + .24], [*a, zz + .24]]
            m.add(e, [n] * 4, [[0, 0], [L, 0], [L, .24], [0, .24]], [[0, 1, 2], [0, 2, 3]], np.zeros((4, 3)), 9000, "concrete", c * 1.05)
            if k >= floors - 1:                                   # nets with their rail
                hh = 1.2 if k == floors else fh - .24
                col = rgb("d96a25") if k == floors else rgb("4d7f63")
                g = [[*a, zz + .24], [*b, zz + .24], [*b, zz + .24 + hh], [*a, zz + .24 + hh]]
                if k == floors or r.random() < .6:
                    m.add(g, [n] * 4, [[0, 0], [L, 0], [L, hh], [0, hh]], [[0, 1, 2], [0, 2, 3]], np.zeros((4, 3)), 9000, "net", col)
                    m.add(g[::-1], [-n] * 4, [[0, hh], [L, hh], [L, 0], [0, 0]], [[0, 1, 2], [0, 2, 3]], np.zeros((4, 3)), 9000, "net", col * .8)
        if k == floors:
            break
        for x in np.arange(x0 + 1.5, x1, 7.2):
            for y in np.arange(y0 + 1.5, y1, 7.2):
                if inner.contains(Point(x, y)):
                    m.box((x, y, zz + .24), (.65, .65, fh - .24), "concrete", c * .92, 3500, faces="flrb")
        if k == floors - 1:                                       # props under the newest slab
            for x in np.arange(x0 + 1, x1, 1.9):
                for y in (y0 + 1.6, y1 - 1.6):
                    if inner.contains(Point(x, y)):
                        m.tube((x, y, zz + .24), (x, y, zz + fh), .045, "paint", rgb("b5522d"), 900)
    top = floors * fh + .24
    w, d = (x1 - x0) * .28, (y1 - y0) * .28
    m.box((0, 0, 0), (w, d, top + fh * .9), "concrete", c * .9, 9000)
    m.box((0, 0, top + fh * .55), (w + .5, d + .5, fh * .75), "wood", rgb("b08a4a"), 6000)     # formwork
    for x in np.arange(x0 + 1.5, x1, 7.2):
        for y in np.arange(y0 + 1.5, y1, 7.2):
            if inner.contains(Point(x, y)) and not (abs(x) < w / 2 + .6 and abs(y) < d / 2 + .6):
                for a in (-.22, .22):
                    for b in (-.22, .22):
                        m.tube((x + a, y + b, top), (x + a, y + b, top + 1.3), .018, "dark", rgb("6b3e28"), 700)
    for _ in range(7):
        x, y = r.uniform(x0, x1), r.uniform(y0, y1)
        if inner.contains(Point(x, y)) and not (abs(x) < w / 2 + 2 and abs(y) < d / 2 + 2):
            m.box((x, y, top), (r.uniform(1.2, 3), r.uniform(.9, 1.4), r.uniform(.5, 1.6)), "wood" if r.random() < .6 else "paint", rgb(str(r.choice(["b08a4a", "7a6a4e", "3c6ea5", "c7502d"]))), 1500, yaw=r.uniform(0, 3))
    return z + top
