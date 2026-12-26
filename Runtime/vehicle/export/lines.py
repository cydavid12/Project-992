#!/usr/bin/env python3
"""What is too fine for triangles, as one picture per kind of car: panel gaps, rolled edges, pressed creases, the hollow of the plate. Called by vehicles.py; `lines.py marks|sheet` makes the shared pictures.
The gaps are the ones World/traffic_cars.py and supercars_designs.py describe: their distance fields are asked at the points a ray from the side, above, front and rear meets, so a line has the
same width everywhere and stays a line at every level of detail. The mesh no longer carries them, which halves it.
Layout, 1024 by 1024: rows 0-391 right flank (nose at the right), 392-631 from above (one half; for buses and lorries the left flank), 632-1023 front (left) and rear (right), 4 texels of margin.
R, G: slope of the surface along and up the view, .5 = none, B: shade, A: distance to the next gap, 0 to 16 mm."""
import glob, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..")); sys.path[:0] = [HERE, os.path.join(ROOT, "World")]
OUT = os.path.join(ROOT, "cache", "runtime", "vehicle", "traffic"); S = 1024; VIEW = dict(side=(0, 0, 1024, 392), top=(0, 392, 1024, 240), front=(0, 632, 512, 392), rear=(512, 632, 512, 392)); FAR = .016; SLOPE = .4; COLS = 4
# rear emblem height, name (x, height, size), front emblem height; 0 = none
MARKS = {"sedan": (.885, .300, .735, .024, .735), "taxi_cream": (.885, .300, .735, .024, .735), "taxi_yellow": (.885, .300, .735, .024, .735), "compact": (.930, .330, .930, .024, .800), "hatch": (.930, .400, .930, .024, .845), "estate": (.890, .300, .735, .024, .735), "taxi_white": (.890, .300, .735, .024, .735),
         "suv": (1.030, .330, .800, .026, .975), "taxi_suv": (1.030, .330, .800, .026, .975), "suv_large": (0, .480, .800, .030, 0), "pickup": (0, 0, 1.010, .085, 1.130), "sedan_old": (.905, .230, .810, .022, .725), "van": (0, .45, .80, .030, 0), "delivery_van": (0, .45, .80, .030, 0)}


def hooked(build, seam):
    """build() with every panel gap handed to seam(field(P, N), half width) instead of being cut into the mesh."""
    import traffic_geo as tg, supercars_geo as sg
    a, b = tg.Mesh.groove, sg.Mesh.groove
    tg.Mesh.groove = lambda self, field, w=.0025, depth=.007, mat="Gap", only=None: seam(lambda P, N: field(P))
    def g(self, fn, w=.004, depth=.004, mat="Gap", only=("Paint",), where=None, flat=False):
        if "Helmet" in only:
            return
        seam(fn if where is None else lambda P, N: np.where(where(P, N), fn(P, N), .3))
    sg.Mesh.groove = g
    try:
        return build()
    finally:
        tg.Mesh.groove, sg.Mesh.groove = a, b


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def relief(kind, name, a, b, sheet):
    """Pressed shapes in metres outward; a, b: the two coordinates of the view (along or across, height)."""
    h = np.zeros(a.shape); p = sheet.get("plate_z")
    if sheet["group"] not in ("car",):
        return h
    if name == "rear" and p and kind not in ("pickup", "suv_large", "van", "delivery_van"):
        d = np.maximum(np.abs(a) - .185, np.abs(b - p) - .102); r = np.hypot(np.maximum(np.abs(a) - .165, 0), np.maximum(np.abs(b - p) - .082, 0)) - .020; h -= .010 * (1 - smooth(-.012, .012, np.where(d > -.03, r, -.03)))
        h += .005 * smooth(-.02, .02, b - (p + .135)) * smooth(.80, .70, np.abs(a)) if kind != "sedan_old" else 0
    if kind == "pickup" and name == "rear":                      # pressed field of the tailgate
        r = np.hypot(np.maximum(np.abs(a) - .60, 0), np.maximum(np.abs(b - .955) - .085, 0)) - .03; h -= .006 * (1 - smooth(-.014, .014, r))
    if name in ("side", "left") and kind not in ("van", "delivery_van", "kei_van"):
        y0, y1 = .42, sheet["WB"] - .42; z = {"suv": .60, "taxi_suv": .60, "suv_large": .74, "pickup": .66}.get(kind, .40 if kind != "sedan_old" else .56); end = smooth(y0 - .1, y0 + .25, a) * smooth(y1 + .1, y1 - .25, a); h += .006 * smooth(-.022, .022, z + .035 * a / sheet["WB"] - b) * end
    if name in ("side", "left") and kind == "pickup":            # wheel arch beads
        for y in (0., sheet["WB"]):
            h += .004 * np.exp(-((np.hypot(a - y, b - .385) - .505) / .012) ** 2) * smooth(.2, .5, b)
    return h


def maps(kind, build, sheet, body):
    """The picture of one kind and its box (rear end, length, height, half width; metres from the middle between the axles, forward)."""
    import cv2, cull
    from embreex import rtcore_scene as rs
    from embreex.mesh_construction import TriangleMesh
    V, _, F, M = body; T = V[F]; q = np.abs(T[..., 0]).max(1) < sheet["W"] / 2 + .012; T = T[q]; sc = rs.EmbreeScene(); TriangleMesh(sc, T.astype(np.float32))
    y0, y1 = T[..., 1].min() - .01, T[..., 1].max() + .01; H, W = sheet["H"] + .06, sheet["W"] / 2 + .02; img = np.full((S, S, 4), (.5, .5, 1., 1.), np.float32); pts = {}; large = sheet["group"] == "large"; sheet["flank"] = int(large)
    for n, (cx, cy, w, h) in VIEW.items():
        X, Y = np.meshgrid((np.arange(w) - 3.5) / (w - 8), 1 - (np.arange(h) - 3.5) / (h - 8)); n = "left" if n == "top" and large else n
        a = {"side": y0 + X * (y1 - y0), "left": y0 + X * (y1 - y0), "top": y0 + X * (y1 - y0)}.get(n, (2 * X - 1) * W); b = Y * W if n == "top" else Y * H; one = np.ones_like(a)
        O, D = {"side": ((one * 4, a, b), (-1, 0, 0)), "left": ((-one * 4, a, b), (1, 0, 0)), "top": ((b, a, one * 9), (0, 0, -1)), "front": ((a, one * 20, b), (0, -1, 0)), "rear": ((a, -one * 20, b), (0, 1, 0))}[n]
        O = np.stack(O, -1).reshape(-1, 3).astype(np.float32); D = np.tile(np.float32(D), (len(O), 1)); r = sc.run(O, D, query="INTERSECT", output=1); i, t = r["primID"], r["tfar"]; ok = i >= 0
        N = cull.unit(np.cross(T[i, 1] - T[i, 0], T[i, 2] - T[i, 0])) if hasattr(cull, "unit") else np.cross(T[i, 1] - T[i, 0], T[i, 2] - T[i, 0]); N = N / np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]; N *= -np.sign((N * D).sum(1) + 1e-12)[:, None]
        pts[n] = [O + D * np.where(ok, t, 0)[:, None], N, ok, np.full(len(O), 1.), a, b, (cx, cy, w, h)]

    def seam(field):
        for n, p in pts.items():
            d = np.abs(field(p[0], p[1])); p[3] = np.minimum(p[3], d)
    if isinstance(build, list):                                  # the supercars' fields hold their own numbers: ask them now. The other cars' fields change with the loop that made them, so those are built once more
        for f in build:
            seam(f)
    else:
        hooked(build, seam)
    for n, (P, N, ok, d, a, b, (cx, cy, w, h)) in pts.items():
        d = np.where(ok, d, 1.).reshape(h, w); ok = ok.reshape(h, w); da, db = a[0, 1] - a[0, 0], b[0, 0] - b[1, 0]
        z = relief(kind, n, a, b, sheet) - .0026 * np.exp(-(d / .0062) ** 2); z = cv2.GaussianBlur(z, (0, 0), .7); gb, ga = np.gradient(z); shade = 1 - .30 * np.exp(-(d / .006) ** 2) - np.clip(-relief(kind, n, a, b, sheet) * 22, 0, .25)
        o = np.stack([.5 + np.clip(ga / da / SLOPE, -1, 1) / 2, .5 + np.clip(-gb / db / SLOPE, -1, 1) / 2, shade, np.clip((d - .0009) / FAR, 0, 1)], -1)
        if not ok.all() and ok.any():                            # beyond the outline the nearest point goes on, so that small copies do not bleed
            _, lab = cv2.distanceTransformWithLabels((~ok).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL); at = np.zeros(lab.max() + 1, np.int64); at[lab[ok]] = np.nonzero(ok.ravel())[0]; o = o.reshape(-1, 4)[at[lab]]
        img[cy:cy + h, cx:cx + w] = o
    c = sheet["WB"] / 2; sheet["box"] = [round(float(x), 4) for x in (y0 - c, y1 - y0, H, W)]; m = MARKS.get(kind, (0, 0, 0, 0, 0)); sheet["marks"] = list(m)
    cv2.imwrite(os.path.join(OUT, kind + "_lines.png"), (img[..., [2, 1, 0, 3]] * 255 + .5).astype(np.uint8))


NAMES = ("KELVORN", "DASTRA", "OLVANE", "PRENIX", "TORVELL", "ZEFARO", "BRINDAL", "MORVANE")


def _bold():
    """DejaVu Sans Bold where the system has it (Linux); on macOS the project's own Overpass 800 (SIL OFL), which Runtime/streets/prepare.sh fetches."""
    f = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    return f if os.path.exists(f) else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "cache", "streets", "fonts", "Overpass-800.ttf")


def marks(font=None):
    """marks.png: plate letters, eight invented emblems and names. R ink. noise.png: R mottle, G streaks, B, A slope of the slight waves in every painted panel."""
    import cv2
    from PIL import Image, ImageDraw, ImageFont
    font = font or _bold(); A = np.zeros((1024, 1024), np.float32)
    def text(t, w, h, fill=.86, k=4):
        im = Image.new("L", (w * k * 3, h * k * 2)); f = ImageFont.truetype(font, h * k); d = ImageDraw.Draw(im); d.text((w * k, h * k // 3), t, 255, f); a = np.asarray(im); ys, xs = np.nonzero(a > 40); a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        nw, nh = int(w * fill), int(h * fill); a = cv2.resize(a, (nw, nh), interpolation=cv2.INTER_AREA); o = np.zeros((h, w), np.float32); o[(h - nh) // 2:(h - nh) // 2 + nh, (w - nw) // 2:(w - nw) // 2 + nw] = a / 255.; return o
    for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"):
        g = text(c, 64, 112, .84); 
        if c in "I1":
            s = cv2.resize(g, (64 * (3 if c == "I" else 6) // 10, 112), interpolation=cv2.INTER_AREA); g = np.zeros((112, 64), np.float32); o = (64 - s.shape[1]) // 2; g[:, o:o + s.shape[1]] = s
        A[(i // 16) * 112:(i // 16 + 1) * 112, (i % 16) * 64:(i % 16 + 1) * 64] = g
    k = 4; r = 64 * k; Y, X = np.mgrid[0:2 * r, 0:2 * r]; X = (X + .5 - r) / r; Y = (r - Y - .5) / r; R = np.hypot(X, Y); ring = np.abs(R - .82) < .075; an = np.arctan2(Y, X)
    E = [ring | ((np.abs(X) + np.abs(Y) < .52) & (np.abs(X) + np.abs(Y) > .28)), (np.abs(np.abs(X) - .34) < .20) & (np.abs(np.abs(Y) - .34) < .20) | (np.hypot(X, Y) > .84) & (np.hypot(X, Y) < .94), ring | ((np.abs(Y - np.abs(X) * .8 + .28) < .11) & (np.abs(X) < .62)),
         (np.abs(np.maximum(np.abs(X), np.abs(Y) * 1.0) - .62) < .07) | ((np.abs(X + Y * .5) < .10) & (np.abs(Y) < .5)), ((np.maximum(np.abs(X) * .9 + Y * .5, -Y) < .62) & (np.maximum(np.abs(X) * .9 + Y * .5, -Y) > .44)), (np.abs(np.sin(an * 4)) * R < .07) & (R < .92) & (R > .2),
         ((np.abs(Y) < .13 * (1 - np.abs(X) / .98)) | (np.hypot(X, Y) < .24)) & (np.abs(X) < .98), ((np.abs(R - .55) < .08) & (X > -.35)) | ((np.abs(X + .35) < .08) & (np.abs(Y) < .75))]
    for i, e in enumerate(E):
        A[352:480, i * 128:(i + 1) * 128] = cv2.resize(e.astype(np.float32), (128, 128), interpolation=cv2.INTER_AREA)
    for i, t in enumerate(NAMES):
        A[496 + 64 * (i // 4):560 + 64 * (i // 4), (i % 4) * 256:(i % 4 + 1) * 256] = text(t, 256, 64, .9)
    for i, t in enumerate(("CORAL COAST", "BAY COUNTY", "SUNNY KEYS", "PALM COUNTY")):
        A[640:688, i * 256:(i + 1) * 256] = text(t, 256, 48, .86)
    cv2.imwrite(os.path.join(OUT, "marks.png"), (A * 255 + .5).astype(np.uint8))
    n = 512; g = np.random.default_rng(992); fx, fy = np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n); f = np.hypot(fx, fy)
    def field(shape):
        a = np.fft.ifft2(np.fft.fft2(g.normal(size=(n, n))) * shape).real; return (a - a.mean()) / a.std()
    mott = field(np.where(f > 1.5, 1 / np.maximum(f, 1) ** 1.35, 0)); streak = field(np.exp(-(fy / 5) ** 2) * (np.abs(fx) > 6) / np.maximum(np.abs(fx), 1) ** .8); wave = field(np.exp(-((f - 4) / 2.5) ** 2)) * .0005 + field(np.exp(-((f - 85) / 30) ** 2)) * .0000045        # heights in metres; the picture spans 1.3 m
    gy, gx = np.gradient(np.pad(wave, 1, "wrap")); d = 1.3 / n; t = .03; B = np.stack([.5 + mott / 5, .5 + streak / 5, .5 + gx[1:-1, 1:-1] / d / t / 2, .5 - gy[1:-1, 1:-1] / d / t / 2], -1).clip(0, 1); cv2.imwrite(os.path.join(OUT, "noise.png"), (B[..., [2, 1, 0, 3]] * 255 + .5).astype(np.uint8)); print("slope of the waves", (gx / d).std())


def sheet(kinds):
    """All kinds in one picture, which the engine takes apart into the layers of an array: lines.png and the numbers in traffic.json."""
    import cv2
    kinds = [k for k in kinds if all(os.path.exists(os.path.join(OUT, k + e)) for e in ("_lines.png", ".json")) and "box" in open(os.path.join(OUT, k + ".json")).read()]; rows = -(-len(kinds) // COLS); A = np.zeros((rows * S, COLS * S, 4), np.uint8); A[...] = (255, 128, 128, 255); p = os.path.join(OUT, "traffic.json"); d = json.load(open(p)); d["layers"] = {}; d["grid"] = [COLS, rows]
    for i, k in enumerate(kinds):
        A[i // COLS * S:(i // COLS + 1) * S, i % COLS * S:(i % COLS + 1) * S] = cv2.imread(os.path.join(OUT, k + "_lines.png"), cv2.IMREAD_UNCHANGED); j = json.load(open(os.path.join(OUT, k + ".json"))); d["layers"][k] = dict(at=i, box=j["box"], marks=j["marks"], flank=j["flank"])
    cv2.imwrite(os.path.join(OUT, "lines.png"), A); json.dump(d, open(p, "w")); print("lines.png", COLS, "x", rows)


if __name__ == "__main__":
    marks() if sys.argv[1:] == ["marks"] else sheet(sorted(os.path.basename(f)[:-10] for f in glob.glob(os.path.join(OUT, "*_lines.png"))))
