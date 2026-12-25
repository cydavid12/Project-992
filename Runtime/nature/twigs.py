"""Leafy shoots from scanned leaves (ambientCG, CC0): python3 Runtime/nature/twigs.py [name ...]
Each atlas has 2 x 2 cells, one shoot per cell growing up from the middle of its bottom edge: cells 0-2 healthy, cell 3 thin and partly dead.
cache/nature/twigs/<name>_a.png  colour + opacity       <name>_n.png  R,G tangent normal, B light through the leaf, A occlusion (stored inverted-free)"""
import json, os, sys, zlib, concurrent.futures as cf
import cv2, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC, OUT = os.path.join(ROOT, "cache", "nature", "src", "acg"), os.path.join(ROOT, "cache", "nature", "twigs")
C, SS = 512, 2                      # cell size in the final atlas, supersampling
lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 0) ** (1 / 2.4) - .055)
hexc = lambda h: lin(np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)]) / 255.)

# m: metres across a cell; leaf: length m; rot: degrees that turn the scan so the stalk points down; hue: mean colour of a healthy leaf in daylight photographs
T = {
    "liveoak":  dict(set="LeafSet022", rot=0, m=.42, leaf=.066, wide=.95, n=95, shoots=7, hue="5c6e3e", old="6e5a33", var=.22),
    "seagrape": dict(set="LeafSet024", rot=0, m=.75, leaf=.165, wide=1.18, n=26, shoots=3, hue="64803f", old="a8552c", var=.25, vein="b0603c"),
    "ficus":    dict(set="LeafSet022", rot=0, m=.30, leaf=.058, wide=.9, n=80, shoots=7, hue="47662f", old="7d7a35", var=.25),
    "locust":   dict(set="LeafSet002", rot=0, m=.55, leaf=.15, wide=.75, n=44, shoots=6, hue="70893c", old="b09a35", var=.2),
    "plane":    dict(set="LeafSet010", rot=0, m=.80, leaf=.19, wide=1.05, n=30, shoots=5, hue="64803a", old="9a7a3a", var=.2),
    "birch":    dict(set="LeafSet014", rot=0, m=.42, leaf=.052, wide=1.0, n=75, shoots=6, hue="6b8439", old="b49838", var=.22, droop=.5),
    "lemon":    dict(set="LeafSet022", rot=0, m=.45, leaf=.095, wide=1.0, n=46, shoots=5, hue="58743a", old="9c9340", var=.25),
    "olive":    dict(set="LeafSet013", rot=0, m=.40, leaf=.062, wide=.62, n=85, shoots=6, hue="75805f", old="8a7f55", var=.22),
    "maquis":   dict(set="LeafSet003", rot=0, m=.32, leaf=.045, wide=.62, n=120, shoots=8, hue="5d6b3f", old="7a6843", var=.3),
    "zelkova":  dict(set="LeafSet014", rot=0, m=.45, leaf=.065, wide=.8, n=70, shoots=6, hue="5d7836", old="a07038", var=.2),
    "bougain":  dict(set="LeafSet018", rot=0, m=.36, leaf=.050, wide=1.05, n=75, shoots=6, hue="5f7a38", old="8c8040", var=.22, bract="c42a78", bn=95),
    # Miami's street trees: gumbo limbo (leaves of five to seven glossy leaflets), banyan and other figs (big leathery leaves), flamboyant (ferny leaves of a thousand leaflets, scarlet flowers at the ends)
    "gumbo":    dict(set="LeafSet022", rot=0, m=.60, leaf=.078, wide=1.12, n=34, shoots=5, hue="66843a", old="b08a38", var=.2, droop=.25, pin=3),
    "banyan":   dict(set="LeafSet022", rot=0, m=.60, leaf=.120, wide=1.10, n=62, shoots=6, hue="4b6a30", old="9a8a3a", var=.24),
    "flamboyant": dict(fern=True, m=.80, leaf=.40, n=20, shoots=5, hue="6f9040", old="a08a3c", var=.16, droop=.3, bloom="d5301a"),
    "ginkgo":   dict(fan=True, m=.42, leaf=.066, wide=1.15, n=62, shoots=5, hue="7c9440", old="d2b038", var=.15),
    "cypress":  dict(set="LeafSet019", rot=90, m=.42, leaf=.15, wide=1.2, n=34, shoots=6, hue="46573a", old="6b5a3a", var=.25, up=1),
    "cedar":    dict(needle="tuft", m=.55, leaf=.032, n=80, shoots=8, hue="566a4c", old="75684a", var=.2, w=.0016),
    "larch":    dict(needle="tuft", m=.55, leaf=.030, n=70, shoots=6, hue="6a8548", old="93853f", var=.2, w=.0013, droop=.5),
    "spruce":   dict(needle="comb", m=.55, leaf=.024, n=520, shoots=13, hue="3f5236", old="6a5638", var=.25, w=.0021, droop=.35),
    "pine":     dict(needle="long", m=.55, leaf=.115, n=44, shoots=9, hue="5c7040", old="8c7440", var=.22, w=.0021),
}

def leaves(s):
    """Single leaves cut from the scan: list of (linear rgb, alpha, normal xy, thickness) with the stalk down."""
    d = os.path.join(SRC, s["set"], s["set"] + "_"); rd = lambda k, f=1: cv2.imread(d + k + ".jpg", f)
    col, op, nm = rd("Color")[..., ::-1] / 255., rd("Opacity", 0) / 255., rd("NormalGL")[..., ::-1] / 127.5 - 1
    n, lab, st, _ = cv2.connectedComponentsWithStats((op > .5).astype(np.uint8)); out = []
    big = max(st[1:, 4])
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if a < .3 * big: continue
        m = (lab[y:y + h, x:x + w] == i) * op[y:y + h, x:x + w]; k = s["rot"] // 90
        c, nn = np.rot90(lin(col[y:y + h, x:x + w]), k), np.rot90(nm[y:y + h, x:x + w, :2], k); m = np.rot90(m, k)
        if k == 1: nn = np.stack([-nn[..., 1], nn[..., 0]], -1)
        out.append((c.astype(np.float32), m.astype(np.float32), nn.astype(np.float32)))
    mean = np.mean([(c * m[..., None]).sum((0, 1)) / m.sum() for c, m, _ in out], 0)
    return out, mean

def fan(s):
    h = 256; y, x = np.mgrid[0:h, 0:h] / h; x = x - .5; y = 1 - y; r, a = np.hypot(x, y - .38), np.arctan2(x, y - .38); out = []
    for k in range(4):
        g = np.random.default_rng(k); R = .52 + .035 * np.sin(a * 5 + k) + .02 * np.sin(a * 17 + k) - .22 * np.exp(-(a / .10) ** 2) * (k % 2)
        m = ((r < R) & (abs(a) < 1.15)) | ((abs(x) < .012) & (y < .4)); rib = .5 + .5 * np.sin(a * 90)
        out.append((np.dstack([.8 + .25 * rib + .2 * (r > R - .03)] * 3).astype(np.float32), cv2.GaussianBlur(m.astype(np.float32), (0, 0), .8), np.dstack([.18 * np.cos(a * 90), 0 * r]).astype(np.float32)))
    return out, np.ones(3) * .95

class Canvas:
    def __init__(s, n):
        s.n = n; s.c = np.zeros((n, n, 3), np.float32); s.a = np.zeros((n, n), np.float32); s.nm = np.zeros((n, n, 2), np.float32); s.t = np.zeros((n, n), np.float32); s.o = np.ones((n, n), np.float32)
    def put(s, m, c, nm, t, x0, y0, shade=.55, blur=9):
        h, w = m.shape; X0, Y0, X1, Y1 = max(x0, 0), max(y0, 0), min(x0 + w, s.n), min(y0 + h, s.n)
        if X1 <= X0 or Y1 <= Y0: return
        S, D = np.s_[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0], np.s_[Y0:Y1, X0:X1]
        if shade: s.o[D] *= 1 - shade * cv2.GaussianBlur(np.roll(m, blur // 2, 0), (0, 0), blur)[S]
        k = m[S][..., None]
        s.c[D] = s.c[D] * (1 - k) + c[S] * k; s.nm[D] = s.nm[D] * (1 - k) + nm[S] * k; k = k[..., 0]
        s.t[D] = s.t[D] * (1 - k) + t * k; s.o[D] = s.o[D] * (1 - k) + k; s.a[D] = 1 - (1 - s.a[D]) * (1 - k)

def bez(p, q, bend, K=24):
    t = np.linspace(0, 1, K)[:, None]; mid = (p + q) / 2 + bend * np.array([-(q - p)[1], (q - p)[0]]); return (1 - t) ** 2 * p + 2 * t * (1 - t) * mid + t * t * q

def shoot(s, g, n, thin, lib):
    """One cell. Coordinates in metres, x right, y up, base at (m/2, 0)."""
    px = n / s["m"]; cv = Canvas(n); M = s["m"]; dr = s.get("droop", 0)
    axes = [bez(np.array([M / 2, 0]), np.array([M * (.5 + g.normal(0, .06)), M * .90]), g.normal(0, .10))]
    ns = s["shoots"]
    for k in range(ns):
        q = .12 + .72 * (k + g.random() * .6) / ns; p = axes[0][int(q * 23)]; sg = 1 if k % 2 else -1
        ang = np.radians(g.uniform(38, 62) if not s.get("up") else g.uniform(18, 34)); L = M * (.50 - .30 * q) * g.uniform(.8, 1.1) / max(.75, np.sin(ang) + .2)
        axes.append(bez(p, p + L * np.array([sg * np.sin(ang), np.cos(ang) - dr]), sg * g.uniform(-.05, .2) - sg * dr * .3))
    bark = hexc("5a4a38"); lay = np.zeros((n, n), np.uint8)
    def draw(ax, w0, w1):
        for i in range(len(ax) - 1):
            w = w0 + (w1 - w0) * i / len(ax); cv2.line(lay, tuple(int(v * 16) for v in (ax[i][0] * px, n - ax[i][1] * px)), tuple(int(v * 16) for v in (ax[i + 1][0] * px, n - ax[i + 1][1] * px)), 255, max(1, int(round(w * px))), cv2.LINE_AA, 4)
    draw(axes[0], .0055 * M / .42, .002)
    for a in axes[1:]: draw(a, .003, .0013)
    cv.put(lay / 255., np.ones((n, n, 3), np.float32) * bark.astype(np.float32), np.zeros((n, n, 2), np.float32), 0, 0, 0, 0)
    ln = np.array([np.linalg.norm(np.diff(a, axis=0), axis=1).sum() for a in axes]); hue, old = hexc(s["hue"]), hexc(s["old"])
    N = int(s["n"] * (.42 if thin else 1)); items = []
    for i in range(N):
        a = g.choice(len(axes), p=ln / ln.sum()); q = g.uniform(.30 if a == 0 else .12, 1); items.append((a, q, i % 2 * 2 - 1))
    items.sort(key=lambda t: t[1] * .3 + g.random())
    def colour():
        dead = g.random() < (.5 if thin else .035); c = old if dead else hue
        c = c * np.exp(g.normal(0, s["var"])) * np.exp(g.normal(0, [.06, .03, .07]) * (1 + s["var"]))
        return (c if not (g.random() < .05) else .5 * c + .5 * old).astype(np.float32), .35 if dead else 1.
    def at(a, q):
        ax = axes[a]; f = q * 23; i = min(int(f), 22); p = ax[i] + (ax[i + 1] - ax[i]) * (f - i); d = ax[i + 1] - ax[i]; return p, np.arctan2(d[0], d[1])
    XY = lambda v: (int(v[0] * px * 16), int((n - v[1] * px) * 16))
    def stalk(ax, w0, w1, c, t=.1):
        m = np.zeros((n, n), np.uint8); [cv2.line(m, XY(ax[i]), XY(ax[i + 1]), 255, max(1, int(round((w0 + (w1 - w0) * i / len(ax)) * px))), cv2.LINE_AA, 4) for i in range(len(ax) - 1)]
        cv.put(m / 255., np.ones((n, n, 3), np.float32) * np.asarray(c, np.float32), np.zeros((n, n, 2), np.float32), t, 0, 0, 0, 0)
    if s.get("fern"):           # twice pinnate: rachis, 11 to 15 pairs of plumes, each of 14 pairs of leaflets 7 mm long
        for a, q, sg in items:
            c, thr = colour(); p, th = at(a, q); th += sg * g.uniform(.5, 1.35) * (1 - .6 * (q > .9)); ln = s["leaf"] * g.uniform(.6, 1.0); r = bez(p, p + ln * np.array([np.sin(th), np.cos(th) - dr * .6]), sg * g.uniform(.05, .30)); stalk(r, .0024, .0012, c * .8)
            m = np.zeros((n, n), np.uint8); col = np.zeros((n, n, 3), np.float32); nm = np.zeros((n, n, 2), np.float32); K = int(g.integers(11, 16)); tilt = g.uniform(.5, 1)
            for k in range(2 * K):
                x = (.16 + .84 * (k // 2 + .5) / K); i = min(int(x * 23), 22); d = r[i + 1] - r[i]; t = np.arctan2(d[0], d[1]) + (1 if k % 2 else -1) * (1.12 - .35 * x); b = r[i] + d * (x * 23 - i); L = .068 * np.sin(np.pi * np.clip(.16 + .8 * x, 0, 1)) ** .7 * tilt * g.uniform(.85, 1.1); u = np.array([np.sin(t), np.cos(t)]); v = np.array([u[1], -u[0]]); cc = c * g.uniform(.8, 1.2); N_ = 13
                for j in range(N_):
                    f = (j + .6) / N_; e = b + u * L * f; h = .0066 * (1 - .45 * f ** 3)
                    for w in (-1, 1): o = e + (v * w * .95 + u * .30) * h; cv2.line(m, XY(e), XY(o), 255, max(2, int(round(.0030 * px))), cv2.LINE_AA, 4); cv2.line(col, XY(e), XY(o), tuple(map(float, cc * g.uniform(.85, 1.15))), max(3, int(round(.0040 * px))), cv2.LINE_8, 4); cv2.line(nm, XY(e), XY(o), (float(.45 * w * v[0]), float(.45 * w * v[1])), max(3, int(round(.0040 * px))), cv2.LINE_8, 4)
            cv.put(m / 255., col, nm, thr, 0, 0, .30, 9)
        red = hexc(s["bloom"])
        for a in g.permutation(len(axes))[:0 if thin else 4]:       # loose heads of flowers above the leaves
            p, th = at(a, 1.); 
            for _ in range(int(g.integers(9, 17))):
                o = p + g.normal(0, .052, 2) * [1.25, .8]; c = (red * np.exp(g.normal(0, .16)) * np.exp(g.normal(0, [.04, .22, .12]))).astype(np.float32); z = g.uniform(.026, .038); t0 = g.uniform(0, 6.28); sq = g.uniform(.45, 1)
                for k in range(5):
                    t = t0 + k * 1.257 + g.normal(0, .12); m = np.zeros((n, n), np.uint8); e = o + np.array([np.cos(t), np.sin(t) * sq]) * z * .62; cv2.ellipse(m, XY(e), (int(z * .55 * px * 16), int(z * .36 * px * 16)), -np.degrees(np.arctan2(np.sin(t) * sq, np.cos(t))), 0, 360, 255, -1, cv2.LINE_AA, 4)
                    cv.put(m / 255., np.ones((n, n, 3), np.float32) * c * float(g.uniform(.72, 1.2)), np.ones((n, n, 2), np.float32) * np.array([.45 * np.cos(t), .45 * np.sin(t)], np.float32), .7, 0, 0, .22, 5)
    elif s.get("needle"):
        k = s["needle"]; layers = 7
        for l in range(layers):                                     # back to front, each layer shades the ones below
            m = np.zeros((n, n), np.uint8); col = np.zeros((n, n, 3), np.float32); nm = np.zeros((n, n, 2), np.float32)
            for a, q, sg in items[l::layers]:
                p, th = at(a, q); c, _ = colour(); L = s["leaf"] * g.uniform(.75, 1.15)
                cnt, spread = {"tuft": (30, np.pi), "comb": (9, 1.25), "long": (34, .95)}[k]
                for _ in range(cnt):
                    t = th + (g.uniform(-spread, spread) if k != "comb" else sg * g.uniform(.45, 1.2) * (1 if g.random() < .85 else -.6))
                    b = p + (g.normal(0, .004, 2) if k != "comb" else (at(a, min(1, q + g.uniform(-.03, .03)))[0] - p)); f = np.sqrt(g.uniform(.35, 1)); e = b + L * f * np.array([np.sin(t), np.cos(t) - dr * .35])
                    P = lambda v: (int(v[0] * px * 16), int((n - v[1] * px) * 16)); w = max(1, int(round(s["w"] * px)))
                    cv2.line(m, P(b), P(e), 255, w, cv2.LINE_AA, 4); kk = c * g.uniform(.75, 1.3); cv2.line(col, P(b), P(e), tuple(map(float, kk)), w + 1, cv2.LINE_8, 4)
                    cv2.line(nm, P(b), P(e), (float(.6 * np.cos(t)), float(-.5 * np.sin(t))), w + 1, cv2.LINE_8, 4)
            cv.put(m / 255., col, nm, .6, 0, 0, .35, 5)
    else:
        L_, mean = lib
        def turned(a, q, sg): p, th = at(a, q); th += sg * g.uniform(.35, 1.25) * (1 - .55 * (q > .93)); return p, th * (1 - .25 * dr) + np.sign(th) * dr * .9
        def leaf(a, q, sg, size, gain, thr, short=1.0, pose=None):
            p, th = pose or turned(a, q, sg); c0, m0, n0 = L_[g.integers(len(L_))]
            tilt, roll = g.uniform(.35, 1), g.normal(0, .5); h0, w0 = m0.shape; k = size * px / h0; sx = k * s["wide"] * (abs(np.cos(roll)) * .85 + .15) * short; sy = k * (.45 + .55 * tilt)
            ct, st_ = np.cos(th), np.sin(th); R = np.array([[ct * sx, st_ * -sy], [st_ * sx, ct * sy]]); B = max(8, int(1.5 * size * px)); org = np.array([p[0] * px, n - p[1] * px]); o = np.floor(org).astype(int) - B; b2 = 2 * B
            A = np.c_[R, (org - o) - R @ np.array([w0 / 2, h0 * .985])]
            if k < .6:
                f = 2 ** int(np.floor(np.log2(1 / k))); c0, m0, n0 = (cv2.resize(v, (max(2, w0 // f), max(2, h0 // f)), interpolation=cv2.INTER_AREA) for v in (c0 * m0[..., None], m0, n0)); c0 = c0 / np.maximum(m0, .05)[..., None]; A[:, :2] *= np.array([w0 / m0.shape[1], h0 / m0.shape[0]])
            W = lambda v: cv2.warpAffine(v, A, (b2, b2), flags=cv2.INTER_LINEAR)
            nn = W(n0); nn = np.dstack([ct * nn[..., 0] - st_ * -nn[..., 1], -(st_ * nn[..., 0]) + ct * nn[..., 1]])
            nn += np.array([np.sin(roll) * ct, -np.sin(roll) * st_]) * .7 + np.array([st_, ct]) * (1 - tilt) * .6
            cv.put(W(m0), W(c0) * gain, nn.astype(np.float32), thr, int(o[0]), int(o[1]), .42, max(3, int(size * px * .09)))
        def compound(a, q, sg, c, thr):         # pairs of leaflets on a common stalk and one at its end
            p, th = turned(a, q, sg); k = s["pin"]; ln = s["leaf"] * (1.0 + .62 * k) * g.uniform(.8, 1.1); d = np.array([np.sin(th), np.cos(th)]); r = bez(p, p + ln * d - np.array([0, ln * .12]), sg * g.uniform(0, .2)); stalk(r, .0022, .0014, c * .9)
            for j in range(k, 0, -1):
                i = int(23 * (.28 + .70 * j / k)); t = r[i] - r[i - 1]; t = np.arctan2(t[0], t[1])
                for w in ([-1, 1, 0] if j == k else [-1, 1]): leaf(0, 0, 0, s["leaf"] * g.uniform(.8, 1.12) * (1.1 if w == 0 else 1), (c * g.uniform(.88, 1.12) / mean).astype(np.float32), thr, pose=(r[i], t + w * g.uniform(.75, 1.15)))
        for a, q, sg in items:
            c, thr = colour()
            if s.get("pin"): compound(a, q, sg, c, thr); continue
            leaf(a, q, sg, s["leaf"] * g.uniform(.65, 1.2), (c / mean).astype(np.float32), thr)
        if s.get("bract"):
            br = hexc(s["bract"])
            for _ in range(s["bn"] // (3 if thin else 1)):
                a = g.integers(len(axes)); q = g.uniform(.45, 1); c = br * np.exp(g.normal(0, .22)) * np.exp(g.normal(0, [.05, .3, .12]))
                grey = np.array([.9, .9, .9]); leaf(a, q, g.choice([-1, 1]), .036 * g.uniform(.8, 1.2), (c / mean * grey).astype(np.float32), 1.0, 1.15)
    f = lambda v: cv2.resize(v, (n // SS, n // SS), interpolation=cv2.INTER_AREA)
    a = f(cv.a); c = f(cv.c * cv.a[..., None]) / np.maximum(a, 1e-3)[..., None]; return c, a, f(cv.nm), f(cv.t), f(cv.o)

def bleed(c, a):                    # spread colour into the clear part so mipmaps have no dark rim
    w = (a > .02).astype(np.float32); acc, ww = c * w[..., None], w.copy()
    for s in (2, 6, 20, 80):
        b, bw = cv2.GaussianBlur(c * w[..., None], (0, 0), s), cv2.GaussianBlur(w, (0, 0), s); k = np.clip(1 - ww * 4, 0, 1); acc = acc + (b * k[..., None]); ww = ww + bw * k
    return acc / np.maximum(ww, 1e-6)[..., None]

def bake(name):
    s = T[name]; lib = None if s.get("needle") or s.get("fern") else fan(s) if s.get("fan") else leaves(s); N = 2 * C
    A, NN = np.zeros((N, N, 4), np.uint8), np.zeros((N, N, 4), np.uint8); cover = []
    for k in range(4):
        c, a, nm, t, o = shoot(s, np.random.default_rng([zlib.crc32(name.encode()), k]), C * SS, k == 3, lib)
        a[:, :3] = a[:, -3:] = 0; a[:3] = 0; c = bleed(c, a); y, x = k // 2 * C, k % 2 * C; l = np.linalg.norm(nm, axis=2, keepdims=True); nm = nm / np.maximum(1, l / .9)
        A[y:y + C, x:x + C] = np.dstack([srgb(np.clip(c, 0, 1))[..., ::-1], a]) * 255 + .5
        NN[y:y + C, x:x + C] = np.dstack([t, nm[..., 1] * .5 + .5, nm[..., 0] * .5 + .5, np.clip(o, .12, 1)]) * 255 + .5; cover.append(round(float((a > .5).mean()), 3))
    os.makedirs(OUT, exist_ok=True); cv2.imwrite(f"{OUT}/{name}_a.png", A); cv2.imwrite(f"{OUT}/{name}_n.png", NN); return name, dict(m=s["m"], cover=cover)

if __name__ == "__main__":
    names = sys.argv[1:] or list(T); p = f"{OUT}/twigs.json"; J = json.load(open(p)) if os.path.exists(p) else {}
    with cf.ProcessPoolExecutor(4) as ex:
        for n, r in ex.map(bake, names): J[n] = r; print(n, r["cover"], flush=True)
    json.dump(J, open(p, "w"), indent=0)
    tl = []
    for n in names:
        a = cv2.imread(f"{OUT}/{n}_a.png", -1); o = cv2.imread(f"{OUT}/{n}_n.png", -1)[..., 3:] / 255.; k = a[..., 3:] / 255.; a = cv2.resize((a[..., :3] * o * k + 215 * (1 - k)).astype(np.uint8), (440, 440), interpolation=cv2.INTER_AREA); cv2.putText(a, n, (5, 18), 0, .6, (0, 0, 200), 2); tl.append(a)
    while len(tl) % 5: tl.append(np.zeros_like(tl[0]))
    cv2.imwrite(f"{OUT}/sheet.jpg", np.vstack([np.hstack(tl[i:i + 5]) for i in range(0, len(tl), 5)]))
