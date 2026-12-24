"""Original stroke lettering and the plate and sign atlas (traffic2). numpy only. All wording is invented."""
import numpy as np
from traffic_geo import Mesh, tube

_a = lambda cx, cy, rx, ry, a0, a1, n=9: [(cx + rx * np.cos(np.radians(t)), cy + ry * np.sin(np.radians(t))) for t in np.linspace(a0, a1, n)]
# strokes in a 0..1 (x) by 0..1.6 (y) box
G = {"A": [[(0, 0), (.5, 1.6), (1, 0)], [(.2, .55), (.8, .55)]], "B": [[(0, 0), (0, 1.6), *_a(.55, 1.22, .4, .38, 90, -90), (0, .84)], [(.55, .84), *_a(.55, .42, .45, .42, 90, -90), (0, 0)]],
     "C": [_a(.52, .8, .52, .8, 50, 310, 15)], "D": [[(0, 0), (0, 1.6), *_a(.4, .8, .6, .8, 90, -90, 13), (0, 0)]], "E": [[(.95, 1.6), (0, 1.6), (0, 0), (.95, 0)], [(0, .82), (.8, .82)]],
     "F": [[(.95, 1.6), (0, 1.6), (0, 0)], [(0, .82), (.78, .82)]], "G": [[*_a(.52, .8, .52, .8, 50, 330, 15), (1, .75), (.6, .75)]], "H": [[(0, 0), (0, 1.6)], [(1, 0), (1, 1.6)], [(0, .82), (1, .82)]],
     "I": [[(.5, 0), (.5, 1.6)]], "J": [[(.85, 1.6), (.85, .45), *_a(.45, .42, .4, .42, 0, -170)]], "K": [[(0, 0), (0, 1.6)], [(.95, 1.6), (0, .65)], [(.32, .95), (1, 0)]], "L": [[(0, 1.6), (0, 0), (.9, 0)]],
     "M": [[(0, 0), (0, 1.6), (.5, .7), (1, 1.6), (1, 0)]], "N": [[(0, 0), (0, 1.6), (1, 0), (1, 1.6)]], "O": [_a(.5, .8, .5, .8, 0, 360, 21)], "P": [[(0, 0), (0, 1.6), *_a(.5, 1.17, .5, .43, 90, -90), (0, .74)]],
     "R": [[(0, 0), (0, 1.6), *_a(.5, 1.17, .48, .43, 90, -90), (0, .74)], [(.5, .74), (1, 0)]], "S": [[*_a(.5, 1.2, .46, .4, 40, 270, 11), *_a(.5, .4, .5, .4, 90, -140, 11)]], "T": [[(0, 1.6), (1, 1.6)], [(.5, 1.6), (.5, 0)]],
     "U": [[(0, 1.6), (0, .5), *_a(.5, .5, .5, .5, 180, 360, 11), (1, 1.6)]], "V": [[(0, 1.6), (.5, 0), (1, 1.6)]], "W": [[(0, 1.6), (.25, 0), (.5, 1.0), (.75, 0), (1, 1.6)]], "X": [[(0, 0), (1, 1.6)], [(0, 1.6), (1, 0)]],
     "Y": [[(0, 1.6), (.5, .8), (1, 1.6)], [(.5, .8), (.5, 0)]], "Z": [[(0, 1.6), (1, 1.6), (0, 0), (1, 0)]], "0": [_a(.5, .8, .46, .8, 0, 360, 21)], "1": [[(.2, 1.25), (.55, 1.6), (.55, 0)]],
     "2": [[*_a(.5, 1.15, .46, .45, 160, -35, 11), (0, 0), (1, 0)]], "3": [[*_a(.45, 1.2, .45, .4, 150, -90, 11)], [*_a(.45, .42, .5, .42, 90, -150, 11)]], "4": [[(.72, 0), (.72, 1.6), (0, .5), (1, .5)]],
     "5": [[(.9, 1.6), (.15, 1.6), (.08, .88), *_a(.47, .5, .48, .5, 120, -145, 12)]], "6": [[(.8, 1.6), (.12, .75), *_a(.5, .48, .46, .48, 165, -195, 19)]], "7": [[(0, 1.6), (1, 1.6), (.35, 0)]],
     "8": [_a(.5, 1.2, .4, .4, 0, 360, 17), _a(.5, .41, .48, .41, 0, 360, 17)], "9": [[(.2, 0), (.88, .85), *_a(.5, 1.12, .46, .48, -15, 345, 19)]], "-": [[(.2, .8), (.8, .8)]], ".": [[(.5, .02), (.5, .06)]], " ": [], "/": [[(.1, 0), (.9, 1.6)]]}


def lines(text, h=1., gap=.42):
    """Strokes of a centred word with capital height h. Returns polylines [(n,2)] and the total width."""
    k = h / 1.6; x = 0.; out = []
    for c in text:
        w = .35 if c in ".I" else 1.
        out += [(np.array(s, float) + [x - (.325 if w < 1 else 0), 0]) * k for s in G[c]]; x += w + gap
    W = (x - gap) * k
    return [s - [W / 2, h / 2] for s in out], W


def stroke_mesh(text, h, r, mat):
    """Raised lettering facing +y, reading left to right for a viewer in front (seen from +y, x runs to the left)."""
    m = Mesh()
    for s in lines(text, h)[0]:
        m.add(tube(np.stack([-s[:, 0], 0 * s[:, 0], s[:, 1]], 1), r, mat, 6))
    return m


def raster(img, text, cx, cy, h, r, wmax=None, sx=1.):
    """Draw a word into img (rows upward) with soft edges; pixels."""
    L, W = lines(text, h)
    k = min(1., wmax / (W * sx)) if wmax else 1.
    H_, W_ = img.shape; yy, xx = np.mgrid[0:H_, 0:W_] + .5
    for s in L:
        q = s * [k * sx, 1.] + [cx, cy]
        for a, b in zip(q[:-1], q[1:]):
            x0, x1, y0, y1 = int(min(a[0], b[0]) - r - 2), int(max(a[0], b[0]) + r + 3), int(min(a[1], b[1]) - r - 2), int(max(a[1], b[1]) + r + 3)
            sl = np.s_[max(y0, 0):max(y1, 0), max(x0, 0):max(x1, 0)]; X, Y = xx[sl], yy[sl]
            if not X.size:
                continue
            d = b - a; t = np.clip(((X - a[0]) * d[0] + (Y - a[1]) * d[1]) / max(d @ d, 1e-9), 0, 1)
            img[sl] = np.maximum(img[sl], np.clip(r + .5 - np.hypot(X - a[0] - t * d[0], Y - a[1] - t * d[1]), 0, 1))


CW, CH, NC, STYLES = 256, 64, 8, ("us", "eu", "jp", "gulf", "led", "livery")
WORDS = {"led": ("14 HARBOR ST", "7 HILLCREST", "22 EASTGATE", "3 UNION PIER", "9 MILL LANE", "31 PARK ROW", "5 NORTHSIDE", "18 STATION"),
         "livery": ("NORTHLINE", "PARCELWAY", "FRESHCART", "BRIGHT SUPPLY", "HARBOR FOODS", "SWIFTBOX", "GREEN DAIRY", "CITY LINEN")}


def atlas():
    """Ink mask [rows, cols] in 0..1: one row per style, eight invented texts each. Row 0 at the bottom."""
    A = np.zeros((CH * len(STYLES), CW * NC), np.float32); r = np.random.default_rng(992); L = "ABCDEFGHJKLMNPRSTUVWXYZ"
    let = lambda n: "".join(r.choice(list(L), n)); num = lambda n: "".join(str(q) for q in r.integers(0, 10, n))
    for j, st in enumerate(STYLES):
        for i in range(NC):
            c = np.zeros((CH, CW), np.float32)
            if st == "us":                                  # 2:1 plate, so letters are squeezed here and widen on the plate
                raster(c, let(3) + num(4), CW / 2, 29, 33, 2.4, CW * .84, 1.15); raster(c, ("LAKE STATE", "BAY STATE", "PINE STATE", "ISLE STATE")[i % 4], CW / 2, 56, 7, .8, CW * .5, 1.8)
            elif st == "eu":
                raster(c, let(2) + " " + num(3) + " " + let(2), CW / 2 + 8, 32, 40, 2.7, CW * .80)
                c[4:60, 6:22] = np.maximum(c[4:60, 6:22], .55)
            elif st == "jp":
                raster(c, f"{r.integers(10, 99)}-{r.integers(10, 99)}", CW / 2 + 14, 23, 32, 2.9, CW * .72, 1.5); raster(c, "MIRA " + str(r.integers(300, 599)), CW / 2, 53, 12, 1.2, CW * .5, 1.9)
            elif st == "gulf":
                raster(c, let(1) + "  " + num(5), CW / 2, 32, 38, 2.6, CW * .82)
            else:
                raster(c, WORDS[st][i], CW / 2, 32, 40 if st == "led" else 42, 2.6 if st == "led" else 3.6, CW * .93)
            A[j * CH:(j + 1) * CH, i * CW:(i + 1) * CW] = c
    return A
