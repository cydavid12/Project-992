"""Leaves and flowers of the low plants, drawn from botany instead of scans (own work, no download): python3 Runtime/nature/low_leaf.py [name ...]
Same files as twigs.py: cache/nature/twigs/<name>_a.png (colour, opacity), <name>_n.png (tangent normal, light through the leaf, occlusion), twigs.json.
2 x 2 cells: 0 and 1 leafy shoots growing up from the middle of the bottom edge, 2 a shoot in flower or in fresh growth, 3 closed foliage seen from outside without any hole. Cell 3 clothes the body of a bush
(low.py), so that a hedge needs few cut-out cards and has no see-through or black places."""
import concurrent.futures as cf, json, os, sys, zlib
import cv2, numpy as np
from twigs import Canvas, OUT, C, SS, hexc, srgb, bleed, bez
N = C * SS; H = 320          # pixels of a drawn leaf
grid = lambda: tuple(v.astype(np.float32) for v in np.meshgrid((np.arange(H) + .5) / H - .5, 1 - (np.arange(H) + .5) / H))
soft = lambda a, b, v: np.clip((v - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((v - a) / (b - a), 0, 1))

def finish(col, m, hgt, k=5.):
    """Colour (linear), opacity and relief -> one sprite; the relief also shades the colour a little, as skylight does."""
    hgt = cv2.GaussianBlur(hgt.astype(np.float32), (0, 0), 1.2); gy, gx = np.gradient(hgt); n = np.dstack([-gx, gy]) * H / k; l = np.linalg.norm(n, axis=2, keepdims=True); n /= np.maximum(1, l / .85)
    return np.clip(col, 0, 1).astype(np.float32), cv2.GaussianBlur(m.astype(np.float32), (0, 0), .8), n.astype(np.float32)

def blade(g, wide=.45, widest=.45, tip=1.3, base=.8, veins=9, vein=.10, fold=.35, stalk=.06, wave=.0, colour=None, rib="a9b46a"):
    """A leaf: outline by its widest place and the sharpness of tip and base, midrib, side veins that arch forward, blade folded along the rib."""
    x, y = grid(); bend = g.normal(0, .05); x = x - bend * np.sin(y * np.pi); t = np.clip((y - stalk) / (1 - stalk), 0, 1)
    w = np.where(t < widest, np.sin(t / widest * np.pi / 2).clip(0) ** base, np.cos((t - widest) / (1 - widest) * np.pi / 2).clip(0) ** tip) * wide / 2 * (1 + wave * np.sin(t * 40 + g.uniform(0, 6)))
    m = (np.abs(x) < w) & (y > stalk) | (np.abs(x) < .010 + .004 * (1 - y)) & (y < .5); u = np.abs(x) / np.maximum(w, .01)
    ph = (t - .55 * np.abs(x) / wide * 1.1) * veins + (x > 0) * .5; vn = np.exp(-((ph - np.round(ph)) / .10) ** 2) * (1 - u).clip(0) ** .3 * (np.abs(x) > .006); mid = np.exp(-(np.abs(x) / (.011 + .008 * (1 - t))) ** 2)
    hgt = -fold * .5 * np.abs(x) * -1 + vein * .05 * np.cos(ph * 2 * np.pi) * (1 - u).clip(0) + .015 * mid - .03 * u.clip(0, 1) ** 6 + .012 * cv2.GaussianBlur(g.normal(0, 1, (H, H)).astype(np.float32), (0, 0), 9) * 9
    c = colour(g, x, y, t, u, vn, mid) if colour else np.ones((H, H, 3)); r = hexc(rib); c = c * (1 + .22 * vn[..., None]) * (1 - .12 * u[..., None].clip(0, 1) ** 3); c = c * (1 - .6 * mid[..., None]) + r * .6 * mid[..., None]
    return finish(c, m, hgt)

def plain(hexes, var=.12):
    def f(g, x, y, t, u, vn, mid):
        a, b = hexc(hexes[g.integers(len(hexes))]), hexc(hexes[g.integers(len(hexes))]); k = soft(0, 1, t)[..., None]; c = a * (1 - k) + b * k
        n = cv2.GaussianBlur(g.normal(0, 1, (H, H)).astype(np.float32), (0, 0), 14) * 24; c = c * np.exp(var * n)[..., None]
        if g.random() < .25: s = cv2.GaussianBlur(g.normal(0, 1, (H, H)).astype(np.float32), (0, 0), 3) * 10; k = soft(1.9, 2.5, s)[..., None] * .6; c = c * (1 - k) + hexc("6a5230") * k          # brown spots
        return c
    return f
def croton(g, x, y, t, u, vn, mid):          # Codiaeum: old leaves red to near black, young ones yellow with green, colour runs along the veins
    k = g.random(); base, vein = [("3c5a22", "d8b52c"), ("5a2418", "d4582a"), ("a8862a", "4c6a24"), ("7a2a1c", "e0a030"), ("2f4a20", "c8a83a")][int(k * 5)]; blot = cv2.GaussianBlur(g.normal(0, 1, (H, H)).astype(np.float32), (0, 0), 11) * 20
    w = np.clip(vn * 1.2 + np.exp(-(np.abs(x) / .05) ** 2) * .9 + soft(.3, 1.2, blot) * .8, 0, 1)[..., None]; return hexc(base) * (1 - w) + hexc(vein) * w
def bract(g, x, y, t, u, vn, mid):           # paper: nearly even colour, darker net of veins, paler toward the stalk
    c = hexc(["b8246e", "c42a78", "cc3a86", "a81e66"][g.integers(4)]); net = cv2.GaussianBlur(np.abs(g.normal(0, 1, (H, H))).astype(np.float32), (0, 0), 2.2); net = (net - net.mean()) / net.std(); k = (.25 * (1 - soft(0, .45, t)))[..., None]
    return (c * (1 - k) + hexc("e8b8cc") * k) * (1 + .10 * net)[..., None] * (1 - .25 * vn)[..., None]

def ixora(g):
    """Flower head from the side and above: a dome of some fifty four-petalled florets, buds between them."""
    x, y = grid(); c, m, h = np.zeros((H, H, 3)), np.zeros((H, H)), np.zeros((H, H)); hues = ["d63a1e", "e0502a", "c92c1a", "e8703a"]; p = [(g.uniform(-1, 1), g.uniform(0, 1)) for _ in range(110)]; p = sorted((q for q in p if q[0] ** 2 + (q[1] * .95 + .05) ** 2 < 1), key=lambda q: q[1])
    for a, b in p:
        cx, cy = a * .40, .40 + b * .42 - .10 * a * a; r = .085 * g.uniform(.75, 1.1); th = g.uniform(0, 1.6); X, Y = (x - cx), (y - cy) / (.55 + .35 * b); R, A = np.hypot(X, Y), np.arctan2(Y, X) + th; bud = g.random() < .18; e = r * (.35 if bud else .30 + .70 * np.abs(np.cos(2 * A)) ** .6)
        k = soft(1.06, .94, R / e); col = hexc(hues[g.integers(4)]) * g.uniform(.75, 1.15) * (.55 + .45 * b) * (1 + .25 * np.exp(-(R / (r * .16)) ** 2))[..., None]; under = soft(1.5, .9, np.hypot(x - cx, y - cy + .02) / r)[..., None]; c = c * (1 - .45 * under * (1 - k[..., None])); c = c * (1 - k[..., None]) + col * k[..., None]; m = np.maximum(m, k); h = h * (1 - k) + (.10 * b + .05 - .4 * R) * k
    s = (np.abs(x) < .018) & (y < .5); c[s & (m < .5)] = hexc("6d5a35"); return finish(c, np.maximum(m, s), h, 7.)
def daisy(g):
    """Wedelia: eight to twelve toothed yellow rays round an orange middle, seen half from the side."""
    x, y = grid(); X, Y = x, (y - .5) / g.uniform(.6, .95); R, A = np.hypot(X, Y), np.arctan2(Y, X) + g.uniform(0, 1); n = g.integers(8, 13); e = .47 * (.62 + .38 * np.abs(np.cos(A * n / 2)) ** .35); m = R < e; c = hexc("e3b414") * (.8 + .5 * R)[..., None] * (1 - .25 * (np.abs(np.cos(A * n / 2)) < .25))[..., None]; k = soft(.15, .12, R)[..., None]
    c = c * (1 - k) + hexc("b8720e") * k * (.8 + .5 * np.sin(x * 240) * np.sin(y * 240))[..., None]; return finish(c, m, .1 * np.cos(R * 6) + .02 * np.cos(A * n))
def tube(g):
    """The true, small white flower between the bracts."""
    x, y = grid(); R = np.hypot(x, y - .72); m = (R < .24 * (.75 + .25 * np.cos(np.arctan2(x, y - .72) * 5))) | (np.abs(x) < .05) & (y < .72); return finish(np.where((R < .08)[..., None], hexc("d8c060"), hexc("ece6d2")), m, .1 * (1 - R))

# m: metres across a cell; leaf, wide: length m and share; n: leaves per shoot; bloom: (sprite, size m, how many on the flowering shoot, on the others, on the closed cell); up: how steeply side twigs stand
T = {
    "hedge":   dict(m=.30, leaf=.056, n=88, shoots=8, up=.75, tile=.42, art=[dict(wide=.44, widest=.52, tip=.9, base=.8, veins=9, vein=.05, colour=plain(["35541f", "3d5f24", "2f4b1e", "466a2a"]))] * 5, fresh=dict(wide=.42, widest=.5, tip=.9, colour=plain(["7c9a3a", "6b8c32"])), old="8a7a34"),
    "ixora":   dict(m=.40, leaf=.080, n=46, shoots=6, up=.8, tile=.55, art=[dict(wide=.42, widest=.55, tip=.8, veins=10, vein=.10, colour=plain(["3f5e25", "4b6c2b", "36531f"]))] * 5, fresh=dict(wide=.4, colour=plain(["8a8a3a", "7a9440"])), old="93803a", bloom=(ixora, .115, 5, 0, 9)),
    "croton":  dict(m=.46, leaf=.150, n=30, shoots=4, up=1., tile=.70, art=[dict(wide=.30, widest=.55, tip=.9, base=.9, veins=13, vein=.08, wave=.05, colour=croton, rib="d0a040")] * 9, fresh=dict(wide=.30, widest=.55, veins=13, colour=plain(["c0a434", "a8b03c"])), old="5a2a1a"),
    "wedelia": dict(m=.36, leaf=.060, n=54, shoots=8, up=.35, tile=.50, art=[dict(wide=.55, widest=.5, tip=1.1, veins=5, vein=.10, wave=.10, colour=plain(["4a6f2a", "557c30", "3f6225"]))] * 5, fresh=dict(wide=.5, colour=plain(["84a546"])), old="9a8a40", bloom=(daisy, .026, 5, 1, 9)),
    "bougain": dict(m=.40, leaf=.052, n=62, shoots=6, up=.5, tile=.55, art=[dict(wide=.62, widest=.36, tip=1.4, base=.5, veins=5, vein=.08, colour=plain(["4e6b2c", "5a7832", "425e27"]))] * 5, fresh=dict(wide=.6, widest=.36, tip=1.4, colour=plain(["86a04a"])), old="968a3c", bracts=(38, 14, 170)),
}
class Sprites:
    def __init__(s, t, g):
        s.leaf = [blade(g, **a) for a in t["art"]]; s.fresh = [blade(g, **t["fresh"]) for _ in range(3)]; s.old = hexc(t["old"]); s.bloom = [t["bloom"][0](g) for _ in range(4)] if "bloom" in t else []
        s.bract = [blade(g, wide=.74, widest=.40, tip=1.15, base=.45, veins=6, vein=.14, fold=.5, stalk=0, colour=bract, rib="c890a8") for _ in range(4)] if "bracts" in t else []; s.tube = [tube(g)] if s.bract else []
def stamp(cv, sp, p, th, size, wide, tilt, roll, gain, thr, shade=.42):
    """One sprite: foot at p (pixels), pointing toward angle th (0 up), seen under a tilt and rolled about its rib."""
    c, m, n = sp; k = size / H; sx, sy = k * wide * max(.16, abs(np.cos(roll))), k * tilt; ct, st = np.cos(th), np.sin(th); B = max(8, int(1.2 * size)); o = np.floor(p).astype(int) - B; A = np.c_[np.array([[ct * sx, -st * sy], [st * sx, ct * sy]]), 0 * p]
    if k < .6: f = 2 ** int(np.floor(np.log2(1 / k))); c, m, n = (cv2.resize(v, (H // f, H // f), interpolation=cv2.INTER_AREA) for v in (c * m[..., None], m, n)); c = c / np.maximum(m, .05)[..., None]; A[:, :2] *= f
    h = m.shape[0]; A[:, 2] = p - o - A[:, :2] @ np.array([h / 2, h - .5]); W = lambda v: cv2.warpAffine(v, A, (2 * B, 2 * B), flags=cv2.INTER_LINEAR); nn = W(n); nn = np.dstack([ct * nn[..., 0] + st * nn[..., 1], -st * nn[..., 0] + ct * nn[..., 1]]) + np.array([np.sin(roll) * ct, -np.sin(roll) * st]) * .7 + np.array([st, ct]) * (1 - tilt) * .5
    cv.put(W(m), np.clip(W(c) * gain, 0, 1).astype(np.float32), nn.astype(np.float32), thr, int(o[0]), int(o[1]), shade, max(3, int(size * .08)))

def draw(t, S, g, cell):
    cv = Canvas(N); M = t["m"]; full = cell == 3; items = []; gain = lambda v=.16: np.exp(g.normal(0, v)) * np.exp(g.normal(0, [.05, .02, .06]))
    def leaf(p, th, size, light, px, new=.10):
        q = S.fresh if g.random() < new else S.leaf; sp = q[g.integers(len(q))]; dead = g.random() < .025; c = gain() * light
        if dead: c = c * S.old / np.maximum((sp[0] * sp[1][..., None]).sum((0, 1)) / sp[1].sum(), .01)
        stamp(cv, sp, p, th, size * px * g.uniform(.7, 1.15), 1., g.uniform(.5, 1.), g.normal(0, .55), c.astype(np.float32), .35 if dead else .9)
    def flower(p, th, light, px):
        if S.bract:
            th = th + g.normal(0, .5)          # three bracts round one flower
            for k in (-1, 1, 0): stamp(cv, S.bract[g.integers(4)], p, th + k * g.uniform(.6, 1.1), .043 * px * g.uniform(.8, 1.15), 1., g.uniform(.6, 1), g.normal(0, .5), (gain(.14) * light).astype(np.float32), 1.)
            if g.random() < .5: stamp(cv, S.tube[0], p, th, .020 * px, 1., 1., 0, np.float32([light] * 3), .8)
        else: s = t["bloom"][1] * px * g.uniform(.8, 1.12); th = th * .5 if t["bloom"][0] is ixora else g.uniform(-.6, .6); stamp(cv, S.bloom[g.integers(4)], p, th, s, 1., 1., 0., (gain(.08) * light).astype(np.float32), .6)
    if full:          # from deep and dark to the outermost leaves; no hole anywhere
        px = N / t["tile"]; cv.c[:] = hexc("141c0c"); cv.a[:] = 1; cv.t[:] = .1; cv.o[:] = .25; L = t["leaf"] * px; K = int(8.5 * (N / L) ** 2)
        for i in range(K): q = i / K; leaf(g.uniform(-.05, 1.05, 2) * N + [0, L * .4], g.normal(0, 1.), t["leaf"], .30 + .70 * q ** .9, px, .04 + .12 * (q > .8))
        n = t["bloom"][4] if "bloom" in t else t["bracts"][2] if S.bract else 0
        for _ in range(n): flower(g.uniform(.06, .94, 2) * N, g.normal(0, .5), 1., px)
        cv.a[:] = 1
    else:
        px = N / M; ax = [bez(np.array([M / 2, 0]), np.array([M * (.5 + g.normal(0, .05)), M * .88]), g.normal(0, .08))]; ns = t["shoots"]
        for k in range(ns): q = .15 + .7 * (k + g.random() * .6) / ns; p = ax[0][int(q * 23)]; sg = 1 if k % 2 else -1; a = np.radians(g.uniform(30, 55)) / t["up"] ** .5; ax.append(bez(p, p + M * (.56 - .24 * q) * g.uniform(.8, 1.1) * np.array([sg * np.sin(a), np.cos(a)]), sg * .1))
        lay = np.zeros((N, N), np.uint8)
        for i, a in enumerate(ax):
            for j in range(len(a) - 1): cv2.line(lay, *(tuple(int(v * 16) for v in (q[0] * px, N - q[1] * px)) for q in (a[j], a[j + 1])), 255, max(2, int((.0035 if i == 0 else .002) * px * (1 - .6 * j / len(a)))), cv2.LINE_AA, 4)
        cv.put(lay / 255., np.ones((N, N, 3), np.float32) * hexc("4c4a2c").astype(np.float32), np.zeros((N, N, 2), np.float32), 0, 0, 0, 0)
        def at(i, q): a = ax[i]; f = q * 22.9; j = int(f); p = a[j] + (a[j + 1] - a[j]) * (f - j); d = a[j + 1] - a[j]; return np.array([p[0] * px, N - p[1] * px]), np.arctan2(d[0], d[1])
        ln = np.array([1.4] + [1.] * ns); n = int(t["n"] * 2.1); items = sorted(((g.choice(len(ax), p=ln / ln.sum()), g.uniform(.12, 1) ** .8, i % 2 * 2 - 1) for i in range(n)), key=lambda q: q[1] + g.random() * .5)
        for k, (i, q, sg) in enumerate(items): p, th = at(i, q); leaf(p, th + sg * g.uniform(.3, 1.15) * (1 - .6 * (q > .93)), t["leaf"], .50 + .50 * (k / n) ** .7, px, .06 + (.30 if cell == 2 and not S.bloom else .10) * (q > .8))
        n = (t["bloom"][2] if cell == 2 else t["bloom"][3]) if "bloom" in t else t["bracts"][0 if cell == 2 else 1] if S.bract else 0
        for k in range(n): i = (k % len(ax)) if S.bloom else g.integers(len(ax)); p, th = at(i, g.uniform(.86, 1) if S.bloom else g.uniform(.35, 1)); flower(p, th, g.uniform(.85, 1.05), px)
    f = lambda v: cv2.resize(v, (C, C), interpolation=cv2.INTER_AREA); a = f(cv.a); return f(cv.c * cv.a[..., None]) / np.maximum(a, 1e-3)[..., None], a, f(cv.nm), f(cv.t), f(cv.o)

def bake(name):
    t = T[name]; s0 = zlib.crc32(name.encode()); S = Sprites(t, np.random.default_rng(s0)); A, B, cover = np.zeros((2 * C, 2 * C, 4), np.uint8), np.zeros((2 * C, 2 * C, 4), np.uint8), []
    for k in range(4):
        c, a, nm, th, o = draw(t, S, np.random.default_rng([s0, k]), k); y, x = k // 2 * C, k % 2 * C
        if k < 3: a[:, :3] = a[:, -3:] = 0; a[:3] = 0; c = bleed(c, a)
        l = np.linalg.norm(nm, axis=2, keepdims=True); nm = nm / np.maximum(1, l / .9); A[y:y + C, x:x + C] = np.dstack([srgb(np.clip(c, 0, 1))[..., ::-1], a]) * 255 + .5; B[y:y + C, x:x + C] = np.dstack([th, nm[..., 1] * .5 + .5, nm[..., 0] * .5 + .5, np.clip(o, .12, 1)]) * 255 + .5; cover.append(round(float((a > .5).mean()), 3))
    os.makedirs(OUT, exist_ok=True); cv2.imwrite(f"{OUT}/{name}_a.png", A); cv2.imwrite(f"{OUT}/{name}_n.png", B); return name, dict(m=t["m"], tile=t["tile"], cover=cover)
def main(names):
    p = f"{OUT}/twigs.json"; J = json.load(open(p)) if os.path.exists(p) else {}
    with cf.ProcessPoolExecutor(2) as ex:
        for n, r in ex.map(bake, names): J[n] = r; print(n, r["cover"], flush=True)
    json.dump(J, open(p, "w"), indent=0)
if __name__ == "__main__": main(sys.argv[1:] or list(T))
