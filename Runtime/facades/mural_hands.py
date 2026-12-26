"""Six painted hands made by code, in place of the flat clip-art animals of the first set: flowing bands, sprayed orbs, big leaves, hard-edge fields, halftone, block letters.
Each takes (w, h, g) and returns (RGB picture, alpha picture). Own designs; no copied work, no names of artists."""
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates

hexa = lambda s: np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


def out(rgb):
    h, w = rgb.shape[:2]
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB"), Image.new("L", (w, h), 255)


def grid(w, h):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    return x / h, y / h                                                    # one unit is the height of the wall


def soft(g, w, h, cell, amp=1.0):
    """Smooth random field, cell in heights."""
    n = max(3, int(np.ceil(1 / cell)) + 3)
    k = max(3, int(np.ceil(w / h / cell)) + 3)
    a = g.normal(0, 1, (n, k)).astype(np.float32)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    return map_coordinates(a, [y / h / cell + 1, x / h / cell + 1], order=3, mode="nearest") * amp


def spray(g, a, reach):
    """Edge of a can instead of a masked edge: soft, with a halo of droplets."""
    s = gaussian_filter(a.astype(np.float32), reach)
    d = (g.random(a.shape, np.float32) < s * .5) * (s > .02) * (s < .6)
    return np.clip(s + .35 * d * (1 - s), 0, 1)


def over(rgb, col, a):
    rgb += (np.asarray(col, np.float32) - rgb) * a[..., None]


def bands(cols, seed_warp=.55, count=9, line=0.0):
    """Ribbons that flow round slow whirls, each with a darker side: painted by eye along one long gesture."""
    def f(w, h, g):
        x, y = grid(w, h)
        u, v = x + soft(g, w, h, .75, seed_warp), y + soft(g, w, h, .6, seed_warp)
        t = (np.sin(u * 1.9 + 1.4 * np.sin(v * 1.6)) + v * .9 + soft(g, w, h, .9, .35)) * count / 3.2
        i, q = np.floor(t).astype(int), t - np.floor(t)
        C = np.stack([hexa(c) for c in cols])
        # neighbours never share a colour
        order = np.arange(400) * 1
        order = np.array([int(z) for z in g.permutation(len(cols)).tolist() * (400 // len(cols) + 2)])
        c = C[order[(i + 200).clip(0, len(order) - 1)]].copy()
        c *= (1.06 - .34 * q ** 2.2)[..., None]                            # shading to one side of every ribbon
        if line:
            gy, gx = np.gradient(t)
            d = np.minimum(q, 1 - q) / np.maximum(np.hypot(gx, gy), 1e-5)
            over(c, hexa("141416"), np.clip(1.4 - d / (line * h), 0, 1))
        return out(c)
    return f


def orbs(cols, ground):
    """Freehand cans: big glowing discs that overlap, a horizon of mist, speckle."""
    def f(w, h, g):
        x, y = grid(w, h)
        A = w / h
        a, b = hexa(ground[0]), hexa(ground[1])
        t = np.clip(y + soft(g, w, h, .5, .10), 0, 1)[..., None]
        c = a * (1 - t) + b * t
        X = np.linspace(.12, .88, 7) * A + g.normal(0, .10, 7)
        for k in np.argsort(g.random(7)):
            r, cy = g.uniform(.20, .52), g.uniform(.2, .85)
            d = np.hypot(x - X[k], y - cy)
            col, col2 = hexa(cols[int(g.integers(len(cols)))]), hexa(cols[int(g.integers(len(cols)))])
            mask = spray(g, d < r, h * .003)
            lit = np.clip((np.hypot(x - X[k] + r * .35, y - cy + r * .4)) / (1.5 * r), 0, 1)[..., None]
            c += ((col * (1 - lit) + col2 * lit) * (1.12 - .5 * lit) - c) * mask[..., None]
            if g.random() < .6:                                            # a ring thrown round it in one go
                over(c, hexa("f6f1e6"), spray(g, np.abs(d - r * 1.14) < .006, h * .004) * .9)
        for _ in range(26):
            px, py, r = g.uniform(0, A), g.uniform(0, 1), g.uniform(.004, .022)
            over(c, hexa(cols[int(g.integers(len(cols)))]), spray(g, np.hypot(x - px, y - py) < r, h * .002))
        return out(c)
    return f


def leaves(w, h, g):
    """Crossing fronds and split leaves, three tones a leaf, a pale rib, dark gaps: brush work, not a stencil."""
    k = 2
    im = Image.new("RGB", (w * k, h * k), (14, 40, 42))
    dr = ImageDraw.Draw(im)
    pal = [("1d6b4f", "2f8f63"), ("0f4d47", "1f7468"), ("6aa84a", "93c763"), ("d8657c", "ee94a0"), ("17554e", "3a9a7a"), ("e3a13a", "f0c15e"), ("2a7d8c", "55a9b0")]
    H = h * k
    for q in range(int(26 * w / h / 2.4)):
        dark, light = pal[int(g.choice(len(pal), p=[.24, .22, .16, .10, .16, .05, .07]))]
        L, wid = g.uniform(.45, .95) * H, g.uniform(.13, .26) * H
        ang, bend = g.uniform(-2.9, -.2), g.uniform(-.7, .7)
        x0, y0 = g.uniform(-.05, 1.05) * w * k, g.uniform(.35, 1.25) * H
        t = np.linspace(0, 1, 60)
        a = ang + bend * t
        cx, cy = x0 + np.cumsum(np.cos(a)) * L / 60, y0 + np.cumsum(np.sin(a)) * L / 60
        nx, ny = -np.sin(a), np.cos(a)
        prof = np.sin(np.pi * t ** .8) ** .8 * wid
        split = g.random() < .45
        for sd, c in ((1, dark), (-1, light)):
            if split:                                                      # palmate: separate fingers off the rib
                for i in range(4, 56, 5):
                    s = prof[i] * 1.45
                    d = np.array([nx[i] * sd * .86 + np.cos(a[i]) * .55, ny[i] * sd * .86 + np.sin(a[i]) * .55])
                    p = np.array([cx[i], cy[i]])
                    n = np.array([-d[1], d[0]]) * H * .012
                    dr.polygon([tuple(p - n * .7), tuple(p + d * s * .5 - n * 1.5), tuple(p + d * s), tuple(p + d * s * .5 + n * 1.3), tuple(p + n)], fill="#" + c)
            else:
                P = [(cx[i], cy[i]) for i in range(60)] + [(cx[i] + nx[i] * sd * prof[i], cy[i] + ny[i] * sd * prof[i]) for i in range(59, -1, -1)]
                dr.polygon(P, fill="#" + c)
                for i in range(6, 54, 6):                                  # side ribs
                    j = min(59, i + 7)
                    dr.line([(cx[i], cy[i]), (cx[j] + nx[j] * sd * prof[j] * .9, cy[j] + ny[j] * sd * prof[j] * .9)], fill="#" + (light if sd > 0 else dark), width=max(2, int(H * .0035)))
        dr.line(list(zip(cx, cy)), fill=tuple(int(v) for v in hexa(light) * .55 + 110), width=max(3, int(H * .008)))
    c = np.asarray(im.resize((w, h), Image.LANCZOS), np.float32).copy()
    c *= (1 + soft(g, w, h, .08, .05) + soft(g, w, h, .3, .05))[..., None]
    return out(c)


def fields(cols):
    """Hard-edged planes and arcs that lock into each other from corner to corner."""
    def f(w, h, g):
        x, y = grid(w, h)
        A = w / h
        c = np.empty((h, w, 3), np.float32)
        c[:] = hexa(cols[0])
        C = [hexa(q) for q in cols]
        n = max(4, int(round(A / .55)))
        for i in range(n):
            x0 = A * i / n
            s = A / n
            m = (x >= x0) & (x < x0 + s)
            a, b, d = [C[int(q)] for q in g.choice(len(C), 3, replace=False)]
            c[m] = a
            for j in range(2):
                y0 = j * .5
                q = m & (y >= y0) & (y < y0 + .5)
                k = int(g.integers(5))
                cx, cy = x0 + (g.integers(0, 2)) * s, y0 + g.integers(0, 2) * .5
                r = np.hypot((x - cx) / s, (y - cy) / .5)
                if k == 0:
                    c[q & (r < 1)] = b
                    c[q & (r < .55)] = d
                elif k == 1:
                    c[q & (np.abs((x - x0) / s - (y - y0) / .5) < .26)] = b
                elif k == 2:
                    c[q & ((np.floor((y - y0) / .5 * 6) % 2) == 0)] = b
                elif k == 3:
                    c[q & (((x - x0) / s + (y - y0) / .5) < 1)] = b
                    c[q & (np.hypot((x - x0 - s / 2) / s, (y - y0 - .25) / .5) < .24)] = d
                else:
                    c[q & (r < .92) & (np.floor(r * 7) % 2 == 0)] = d
        c *= (1 + soft(g, w, h, .06, .025) + soft(g, w, h, .4, .03))[..., None]
        return out(gaussian_filter(c, (.6, .6, 0)))
    return f


def halftone(bg, dots, field):
    """A sun and its waves built of screen dots, two colours over a flat ground."""
    def f(w, h, g):
        x, y = grid(w, h)
        A = w / h
        c = np.empty((h, w, 3), np.float32)
        c[:] = hexa(bg)
        over(c, hexa(field), spray(g, y > .62 + .05 * np.sin(x * 3.1 + 1) + .03 * np.sin(x * 7.3), h * .002))
        for (cx, cy, r, col, ang, pitch) in ((A * .34, .52, .62, dots[0], .5, .030), (A * .70, .40, .46, dots[1], 1.1, .024), (A * .97, .8, .5, dots[0], .2, .03)):
            tone = np.clip(1.15 - np.hypot(x - cx, y - cy) / r, 0, 1) ** .8
            u, v = (x * np.cos(ang) + y * np.sin(ang)) / pitch, (-x * np.sin(ang) + y * np.cos(ang)) / pitch
            d = np.hypot(u - np.round(u), v - np.round(v))
            over(c, hexa(col), np.clip((tone * .74 - d) * pitch * h * .9, 0, 1))
        return out(c)
    return f


LET = {  # block letters on a 4 x 6 field as (outline, holes); drawn by hand, wide at the foot
    "O": ([(0, .6), (.6, 0), (3.4, 0), (4, .6), (4, 5.4), (3.4, 6), (.6, 6), (0, 5.4)], [[(1.35, 1.5), (2.65, 1.5), (2.65, 4.5), (1.35, 4.5)]]),
    "L": ([(0, 0), (1.5, 0), (1.5, 4.5), (4, 4.3), (4, 6), (0, 6)], []),
    "A": ([(1.1, 0), (2.9, 0), (4.1, 6), (2.6, 6), (2.4, 4.9), (1.6, 4.9), (1.4, 6), (-.1, 6)], [[(1.8, 3.6), (2, 1.9), (2.2, 3.6)]]),
    "M": ([(0, 0), (1.4, 0), (2.1, 2), (2.8, 0), (4.2, 0), (4.3, 6), (3, 6), (2.95, 2.7), (2.1, 4.6), (1.25, 2.7), (1.2, 6), (-.1, 6)], []),
    "R": ([(0, 0), (3.2, 0), (4, .8), (4, 2.9), (3.2, 3.6), (4.2, 6), (2.7, 6), (1.8, 3.8), (1.45, 3.8), (1.45, 6), (0, 6)], [[(1.45, 1.3), (2.6, 1.3), (2.6, 2.5), (1.45, 2.5)]]),
    "B": ([(0, 0), (3.1, 0), (3.8, .7), (3.8, 2.2), (3.3, 2.8), (4.1, 3.5), (4.1, 5.3), (3.4, 6), (0, 6)], [[(1.4, 1.3), (2.5, 1.3), (2.5, 2.2), (1.4, 2.2)], [(1.4, 3.7), (2.7, 3.7), (2.7, 4.7), (1.4, 4.7)]]),
    "U": ([(0, 0), (1.45, 0), (1.45, 4.4), (2.6, 4.4), (2.6, 0), (4, 0), (4, 5.3), (3.3, 6), (.7, 6), (0, 5.3)], []),
    "S": ([(.7, 0), (4, 0), (3.8, 1.5), (1.5, 1.4), (1.5, 2.3), (3.4, 2.4), (4.1, 3.1), (4.1, 5.3), (3.4, 6), (0, 6), (.2, 4.5), (2.6, 4.6), (2.6, 3.7), (.7, 3.6), (0, 2.9), (0, .7)], []),
}


def block(word, fill, side, line, ground):
    """A piece: locked block letters, faded fill, deep side, keyline and a halo, over an old sprayed ground."""
    def f(w, h, g):
        k = 2
        W, H = w * k, h * k
        c, _ = bands(ground, .5, 5)(w, h, g)
        c = np.asarray(c, np.float32) * .8 + 20
        mask = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(mask)
        n = len(word)
        s = min(W * .90 / (n * 4.0 + .4), H * .74 / 6)
        x = (W - (n * 4.0) * s) / 2
        for i, ch in enumerate(word):
            y = H * .13 + (H * .74 - 6 * s) / 2 + g.uniform(-.25, .25) * s
            rot, sc = g.uniform(-.07, .07), g.uniform(1.0, 1.10)
            cx, cy = x + 2 * s, y + 3 * s
            def q(p):
                px, py = (p[0] - 2) * s * sc * 1.05, (p[1] - 3) * s * sc
                px += -py * .10
                return cx + px * np.cos(rot) - py * np.sin(rot), cy + px * np.sin(rot) + py * np.cos(rot)
            one = Image.new("L", (W, H), 0)
            e = ImageDraw.Draw(one)
            e.polygon([q(p) for p in LET[ch][0]], fill=255)
            for hole in LET[ch][1]:
                e.polygon([q(p) for p in hole], fill=0)
            mask.paste(255 if i % 2 else 200, (0, 0), one)
            x += 4.0 * s
        A = np.asarray(mask.resize((w, h), Image.LANCZOS), np.float32) / 255
        face = np.clip(A * 3, 0, 1)
        s1 = s / k
        deep = np.zeros_like(face)
        for t in range(0, int(s1 * .8), 2):                                # the side, thrown down and to the left
            deep = np.maximum(deep, np.roll(np.roll(face, t, 0), -int(t * .8), 1))
        both = np.maximum(face, deep)
        dist = distance_transform_edt(both < .5)
        over(c, hexa("f4efe2"), np.clip((s1 * .40 - dist) / (s1 * .10), 0, 1))
        over(c, hexa(line), np.clip((s1 * .16 - dist) / 1.5, 0, 1))
        yy = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
        over(c, hexa(side), (deep > .5) * 1.0)
        fade = np.clip((yy - .15) / .7 + soft(g, w, h, .3, .12)[..., None], 0, 1)
        col = hexa(fill[0]) * (1 - fade) + hexa(fill[1]) * fade
        c += (col - c) * face[..., None]
        inner = distance_transform_edt(face > .5)
        edge = np.clip((s1 * .10 - inner) / 1.5, 0, 1) * (face > .5)
        over(c, hexa(line), edge)
        seam = np.abs(A - .89) < .06                                       # where two letters lock
        over(c, hexa(line), gaussian_filter((seam & (face > .9)).astype(np.float32), 1))
        shine = (np.roll(np.roll(inner, int(s1 * .05), 0), int(s1 * .05), 1))
        over(c, [255, 255, 255], ((shine > s1 * .17) & (shine < s1 * .23) & (inner > s1 * .13) & (soft(g, w, h, .10) > .9)) * .85)
        for _ in range(16):                                                # cans always run somewhere
            px, py, L = int(g.uniform(.05, .95) * w), int(g.uniform(.6, .86) * h), int(g.uniform(.03, .14) * h)
            c[py:py + L, px:px + max(2, int(h * .003))] = c[py, px]
        return out(c)
    return f


HANDS = {
    "flow_warm": bands(["f05a3c", "f7b32b", "f6ead2", "d83a6b", "2b2f6b", "f28ba0"], .55, 9),
    "flow_cool": bands(["0f6f78", "3fb7b0", "f3e9d2", "1b2a5b", "f0795a", "8fd3c7"], .7, 11, .006),
    "flow_ink": bands(["f2eee4", "17181b"], .6, 16),
    "orbs": orbs(["f4a63a", "e8467c", "33a7b5", "f5e2b8", "7a3f98", "2456a6"], ("2a1f55", "e0637a")),
    "leaves": leaves,
    "fields": fields(["e9dfca", "d9472f", "1d5f73", "f0b43c", "23262b", "86b8a8", "e58f86"]),
    "halftone": halftone("f0c63f", ("d8325a", "1c6f8c"), "f3ead6"),
    "block_a": block("SOLAR", ("ffd23f", "f0533a"), "5a1a4a", "141218", ["1d3b6b", "2f7fa0", "e8dcc0", "c24a6a"]),
    "block_b": block("BRUMA", ("d9fbff", "2aa5c9"), "10316b", "0f1218", ["7b8f3a", "e0b23c", "a33a2a", "e9e2cf"]),
}
