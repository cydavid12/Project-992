"""Painted textures for the building kit (owner w25/buildings2): shop shelves and posters. numpy only; to_image() needs bpy.

SHELF atlas: 4 x 2 tiles of 512 px, each a 2.4 x 2.4 m wall of goods. POSTER atlas: 4 x 4 tiles of 256 px, invented print with no real words.
"""
import numpy as np

SHELVES = ["tins", "bottles", "books", "clothes", "bread", "records", "tools", "boxes"]
PAL = {
    "tins": [(.55, .06, .04), (.65, .45, .06), (.08, .22, .10), (.60, .56, .46), (.05, .10, .25), (.40, .16, .05), (.62, .62, .58)],
    "bottles": [(.05, .12, .05), (.16, .06, .02), (.35, .22, .05), (.30, .33, .30), (.04, .05, .03), (.28, .03, .03)],
    "books": [(.22, .05, .04), (.05, .09, .14), (.50, .44, .32), (.08, .13, .08), (.45, .22, .05), (.03, .03, .035), (.40, .38, .36), (.30, .10, .16)],
    "clothes": [(.06, .07, .10), (.38, .34, .28), (.20, .05, .05), (.55, .53, .50), (.10, .12, .09), (.03, .03, .03), (.30, .22, .15), (.20, .26, .34)],
    "bread": [(.42, .22, .08), (.50, .30, .12), (.32, .14, .05), (.58, .42, .22)],
    "records": [(.40, .10, .06), (.06, .16, .22), (.55, .46, .18), (.04, .04, .04), (.42, .40, .38), (.22, .08, .24), (.08, .25, .16)],
    "tools": [(.45, .05, .03), (.05, .05, .05), (.50, .36, .04), (.30, .31, .32), (.06, .14, .28), (.24, .13, .06)],
    "boxes": [(.60, .60, .58), (.30, .48, .56), (.55, .22, .20), (.62, .58, .45), (.14, .30, .22), (.48, .48, .52)]}


def _shelf(kind, rng, n=512):
    s = n / 2.4                                                           # pixels per metre
    im = np.empty((n, n, 3), np.float32)
    im[:] = (.055, .045, .038)
    rows = {"clothes": 2, "records": 5, "tins": 7, "books": 7, "bottles": 6, "bread": 5, "tools": 4, "boxes": 7}[kind]
    H, pal = n / rows, PAL[kind]
    yy = np.arange(n, dtype=np.float32)
    for r in range(rows):
        top, bot = int(r * H), int((r + 1) * H)
        x = 3.0
        run, col, wd, hh = 0, None, 0, 0
        while x < n - 6:
            if run <= 0:                                                  # goods stand in runs of the same line
                run = int(rng.integers(1, {"books": 3, "clothes": 4, "records": 2, "tools": 2, "bread": 4}.get(kind, 7)))
                col = np.array(pal[rng.integers(len(pal))]) * rng.uniform(.6, 1.35)
                lo, hi = {"tins": (.07, .11), "bottles": (.06, .09), "books": (.018, .05), "clothes": (.035, .08), "bread": (.12, .26), "records": (.26, .33), "tools": (.06, .22), "boxes": (.06, .2)}[kind]
                wd = rng.uniform(lo, hi) * s
                hh = H * rng.uniform(*{"clothes": (.72, .9), "bread": (.25, .5), "books": (.55, .85), "records": (.74, .78), "tools": (.35, .85)}.get(kind, (.45, .82)))
                band = rng.uniform(.25, .6)
                lab = np.array(pal[rng.integers(len(pal))]) * .5 + .28
            run -= 1
            if rng.random() < .06:
                x += rng.uniform(.03, .16) * s
                continue
            h = hh * rng.uniform(.96, 1.02) if kind != "books" else H * rng.uniform(.5, .86)
            a, b = int(x), int(min(n - 3, x + wd - 1))
            y1 = bot - 5 if kind != "clothes" else int(top + 8 + h)
            y0 = max(top + 4, int(y1 - h))
            if b - a < 2:
                break
            t = (np.arange(a, b) + .5 - a) / (b - a)
            c = np.broadcast_to(col, (y1 - y0, b - a, 3)).astype(np.float32).copy()
            v = np.linspace(0, 1, y1 - y0, dtype=np.float32)[:, None]
            if kind in ("tins", "bottles"):
                m = (v > band - .18) & (v < band + .22)
                c[np.broadcast_to(m, c.shape[:2])] = lab
                shade = .35 + .85 * np.sin(np.pi * (t * .86 + .05)) ** .8
                if kind == "bottles":                                     # narrow neck
                    neck = np.broadcast_to((v < .30) & (abs(t - .5) > .19 + .3 * np.clip((v - .2) * 10, 0, 1)), c.shape[:2])
                    c[neck] = im[y0:y1, a:b][neck]
                    c[:, int((b - a) * .28):int((b - a) * .28) + 1] += .25
            elif kind == "clothes":                                       # folds of hanging cloth
                shade = .45 + .5 * abs(np.sin(t * np.pi * rng.uniform(1, 2.4) + rng.uniform(0, 3)))
            elif kind == "bread":
                r2 = ((t - .5) / .5) ** 2 + ((v - 1) / 1.0) ** 2
                gone = r2 > 1.0
                shade = 1.0
                c *= (1.15 - .75 * r2)[..., None]
                c[gone] = im[y0:y1, a:b][gone]
            elif kind == "records":
                w2 = np.array(pal[rng.integers(len(pal))]) * 1.3
                c[(((t[None] - rng.uniform(.3, .7)) ** 2 + (v - rng.uniform(.3, .7)) ** 2) < rng.uniform(.02, .12))] = w2
                c[np.broadcast_to((v > .82) & (v < .88) & (t > .1) & (t < .7), c.shape[:2])] = .5
                shade = 1.0
            else:
                shade = .82 + .3 * t
                for q in range(rng.integers(1, 4)):
                    z = rng.uniform(.1, .85)
                    c[np.broadcast_to((v > z) & (v < z + rng.uniform(.03, .10)) & (t > .14) & (t < .86), c.shape[:2])] = lab
            c *= np.broadcast_to(shade, c.shape[:2])[..., None]
            im[y0:y1, a:b] = c
            x += wd + (1.2 if kind in ("books", "clothes") else 3)
        ao = np.clip((yy[top:bot] - top) / (H * .42), .22, 1)[:, None, None]
        im[top:bot] *= ao                                                 # each shelf shades the goods below it
        if kind == "clothes":
            im[top + 5:top + 8] = .35
        else:
            im[bot - 5:bot] = (.24, .20, .16)
            for i in range(int(rng.integers(3, 9))) if kind != "records" else ():
                q = int(rng.uniform(4, n - 24))
                im[bot - 5:bot, q:q + 16] = rng.choice([(.75, .72, .60), (.70, .55, .05), (.60, .08, .05)])
    for q in (0, n // 2 - 3, n - 6):
        im[:, q:q + 6] = (.16, .13, .10)
    return np.clip(im, 0, 1)


def _poster(rng, n=256):
    ink4 = [(.42, .07, .03), (.03, .08, .16), (.60, .52, .36), (.05, .05, .05), (.55, .30, .05), (.10, .22, .17), (.62, .58, .50), (.16, .05, .09), (.20, .32, .38)]
    g = [np.array(ink4[i]) for i in rng.permutation(len(ink4))[:4]]
    base = g[0].copy()
    im = np.empty((n, n, 3), np.float32)
    y, x = np.mgrid[0:n, 0:n] / n
    im[:] = base
    im = im * (1 - y[..., None] * .5) + g[1] * y[..., None] * .5
    k = rng.integers(5)
    if k == 0:                                                            # sun over hills
        im[(x - .5) ** 2 + (y - .42) ** 2 < .05] = g[2] * 1.2
        im[y > .55 + .07 * np.sin(x * rng.uniform(5, 11) + 1)] = g[3] * .4
    elif k == 1:                                                          # stripes
        im[((x + y * rng.uniform(-1, 1)) * rng.uniform(4, 9)) % 1 < .45] = g[2]
    elif k == 2:                                                          # head and shoulders
        im[((x - .5) / .13) ** 2 + ((y - .36) / .17) ** 2 < 1] = (.35, .20, .13)
        im[((x - .5) / .34) ** 2 + ((y - .86) / .34) ** 2 < 1] = g[3] * .5
        im[((x - .5) / .15) ** 2 + ((y - .27) / .13) ** 2 < 1] = (.04, .025, .02)
    elif k == 3:                                                          # list, as on a menu or price card
        im[:] = (.62, .59, .50) if rng.random() < .6 else (.03, .035, .03)
    else:
        for _ in range(7):
            a, b, r = rng.uniform(.1, .9, 2).tolist() + [rng.uniform(.04, .2)]
            im[(x - a) ** 2 + (y - b) ** 2 < r * r] = g[rng.integers(4)]
    ink = np.array((.03, .03, .03)) if im.mean() > .3 else np.array((.7, .67, .58))
    rows = np.arange(.12, .92, .055) if k == 3 else np.concatenate([[rng.choice([.06, .74])], np.arange(.84, .95, .035)])
    for i, r in enumerate(rows):                                          # letter-like marks, unreadable on purpose
        big = k != 3 and i == 0
        p, h, w = .1, .09 if big else .022, .055 if big else .016
        while p < (.9 if big else rng.uniform(.5, .92)):
            q = w * rng.uniform(.5, 1.2)
            if rng.random() > .16:
                im[int(r * n):int((r + h * rng.uniform(.7, 1)) * n), int(p * n):int((p + q) * n)] = ink
            p += q + w * .25
    im[:5] = im[-5:] = im[:, :5] = im[:, -5:] = .6 * im.mean() + .25
    return np.clip(im, 0, 1)


def atlas(kind):
    rng = np.random.default_rng(1912)
    if kind == "shelf":
        t = [_shelf(k, rng) for k in SHELVES]
        return np.concatenate([np.concatenate(t[:4], 1), np.concatenate(t[4:], 1)], 0)
    t = [_poster(rng) for _ in range(16)]
    return np.concatenate([np.concatenate(t[i:i + 4], 1) for i in range(0, 16, 4)], 0)


def to_image(kind):
    import bpy
    name = "BLD_tex_" + kind
    im = bpy.data.images.get(name)
    if im:
        return im
    a = atlas(kind)
    h, w = a.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=False)
    enc = np.where(a <= .0031308, a * 12.92, 1.055 * np.maximum(a, 1e-6) ** (1 / 2.4) - .055)      # stored as sRGB
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = enc[::-1]
    im.pixels.foreach_set(px.ravel())
    im.update()
    im.pack()
    return im
