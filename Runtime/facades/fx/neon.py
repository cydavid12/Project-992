"""Everything on a front that gives its own light: lettering, neon tubes, small pictures in neon, and what they throw on wall, pavement and cars.
No real lamp anywhere: the wall works out its nearest tubes in its own shader (stucco.gdshader), the ground and the cars read one small picture of the
district seen from above (bake() here, neon_city.gd, neon_light.gdshaderinc)."""
import json, math, os, zlib
import numpy as np
from .mesh import lin, mixc

PAINTED, TUBE, FACE, ACRYLIC, HALO = 0, 1, 2, 3, 4      # what a piece of lettering is (whole part of UV2.x, neon.gdshader)
R_FACE, R_TUBE = 12.0, 22.0                              # reach of the two distances in the sheet, in its pixels
CD = {"tube": 26.0, "acrylic": 14.0}                    # candela a metre of tube gives square to itself; about 250 lumens a metre


def _edt(a):
    from scipy.ndimage import distance_transform_edt
    return distance_transform_edt(a)


class Signs:
    """One sheet of invented lettering per place, kept as distances so that a letter stays sharp however near it is:
    red = how far inside the letter (0.5 at its edge), green = how far from the glass tube that follows it (1 on the tube). Thin strokes get one tube down their
    middle, thick ones a tube round their inside, as sign makers bend them. Fonts are the project's open ones (cache/stores/font).
    The sheet is 4096 px wide and grows downwards, shelf by shelf, as lettering is added (texel density stays), up to VH rows. V is stored against VH;
    neon.gdshader multiplies it by v_scale = VH / height of the saved sheet (godot/pack.gd sets it)."""
    W = 4096; VH = 8192; SC = 4; PAD = 22

    def __init__(self, root):
        self.root = root; self.done = {}; self.shelves = []; self.pieces = []; self.bottom = 8

    def _place(self, w, h):
        if w > self.W - 16: raise SystemExit("sign is wider than the sheet: %d px" % w)
        best = None
        for sh in self.shelves:      # [y, height, next x]: the lowest shelf that fits without wasting more than a quarter of its height
            if h <= sh[1] and sh[1] - h <= max(12, 0.25 * sh[1]) and sh[2] + w <= self.W - 8 and (best is None or sh[1] < best[1]): best = sh
        if best is None:
            if self.bottom + h + 8 > self.VH: raise SystemExit("sign sheet is full (%d x %d px)" % (self.W, self.VH))
            best = [self.bottom, h, 8]; self.shelves.append(best); self.bottom += h + 8
        x = best[2]; best[2] += w + 8; return x, best[0]

    def _tubes(self, ink):
        """Pixels of the glass inside a filled shape: its middle line where it is thin, a line round the inside where it is thick."""
        from scipy.ndimage import maximum_filter
        S = self.SC; d = _edt(ink) / S; gy, gx = np.gradient(d * S); ridge = (np.hypot(gx, gy) < 0.8) & ink; wide = maximum_filter(np.where(ridge, d, 0.0), size=int(9 * S))
        ring = 2.6; thick = wide > ring * 1.75
        return (ridge & ~thick & (d > 0.55 * wide)) | (thick & (np.abs(d - ring) < 0.5 / S * 1.5) & ink)

    def _put(self, key, ink, tube, cuts, turn=False):
        """ink, tube: masks SC times too large. cuts: where one letter ends and the next begins, 0..1 along the reading direction.
        turn: words written downwards lie on their side in the sheet, so that they share the low shelves of the others."""
        S = self.SC; sd = (_edt(ink) - _edt(~ink)) / S; td = _edt(~tube) / S if tube.any() else np.full(ink.shape, 99.0)
        h, w = ink.shape[0] // S, ink.shape[1] // S; small = lambda a: a[:h * S, :w * S].reshape(h, S, w, S).mean((1, 3))
        a = np.dstack([np.clip(0.5 + small(sd) / (2 * R_FACE), 0, 1), np.clip(1 - small(td) / R_TUBE, 0, 1)]); a = np.rot90(a) if turn else a; x, y = self._place(*(h, w) if turn else (w, h)); self.pieces.append(((a * 255 + 0.5).astype(np.uint8), x, y))
        W, VH = self.W, self.VH; uv = (lambda a, b: ((x + b * h) / W, (y + w - a * w) / VH)) if turn else (lambda a, b: ((x + a * w) / W, (y + b * h) / VH))
        r = (uv, 0, 0, 0, w / h, cuts, float(tube.sum()) / S / 1.5, h); self.done[key] = r; return r

    def text(self, txt, font="Limelight-Regular", px=56, vertical=False, spacing=0, weight=None):
        """-> [0] place in the sheet of a point (0..1 from the left, 0..1 from the top), [4] width / height, [5] cuts between letters, [6] tube length in pixels (about), [7] height in pixels"""
        from PIL import Image, ImageDraw, ImageFont
        k = (txt, font, px, vertical, spacing, weight)
        if k in self.done: return self.done[k]
        S = self.SC; f = ImageFont.truetype(os.path.join(self.root, "cache/stores/font", font + ".ttf"), px * S); (f.set_variation_by_axes([weight]) if weight else None); pad = self.PAD * S; spacing *= S; cuts = [0.0]; up = lambda v: -(-v // S) * S
        if vertical:
            bs = [f.getbbox(c) for c in txt]; w = max(b[2] - b[0] for b in bs) + 2 * pad; st = int(px * S * 1.02); h = st * len(txt) + 2 * pad
            g = Image.new("L", (up(w), up(h)), 0); d = ImageDraw.Draw(g); y = pad
            for c, b in zip(txt, bs): d.text(((w - (b[2] - b[0])) / 2 - b[0], y - f.getbbox("H")[1]), c, 255, f); y += st; cuts.append((y - 0.12 * st) / h)
        else:
            b = f.getbbox(txt); extra = spacing * (len(txt) - 1); w = b[2] - b[0] + 2 * pad + extra; h = b[3] - b[1] + 2 * pad
            g = Image.new("L", (up(w), up(h)), 0); d = ImageDraw.Draw(g); script = font.split("-")[0] in ("Pacifico", "Lobster", "Yellowtail")
            if spacing:
                x = pad - b[0]
                for c in txt: d.text((x, pad - b[1]), c, 255, f); x += f.getlength(c) + spacing; cuts.append((x - spacing / 2) / w)
            else:
                d.text((pad - b[0], pad - b[1]), txt, 255, f)
                if not script: cuts += [(pad - b[0] + f.getlength(txt[:i])) / w for i in range(1, len(txt))] + [1.0]      # joined writing is one tube: it fails as a whole
                else: cuts.append(1.0)
        cuts[-1] = 1.0; ink = np.asarray(g) > 127; return self._put(k, ink, self._tubes(ink), cuts, vertical)

    def picture(self, name, part, lines, px=110, size=(1.0, 1.0)):
        """A small picture bent from tubes: lines = lists of points in a box 0..size (y up), one part per colour."""
        from PIL import Image, ImageDraw
        k = ("picture", name, part, px)
        if k in self.done: return self.done[k]
        S = self.SC; pad = self.PAD * S; q = px * S; g = Image.new("L", (int(size[0] * px + 2 * self.PAD) * S, int(size[1] * px + 2 * self.PAD) * S), 0); d = ImageDraw.Draw(g)
        for L in lines: d.line([(pad + x * q, pad + (size[1] - y) * q) for x, y in L], 255, 2, "curve")
        t = np.asarray(g) > 127; return self._put(k, np.zeros_like(t), t, [0.0, 1.0])

    def save(self, path):
        from PIL import Image
        H = max(1024, -(-self.bottom // 512) * 512); im = np.zeros((H, self.W, 3), np.uint8)
        for a, x, y in self.pieces: im[y:y + a.shape[0], x:x + a.shape[1], :2] = a
        Image.fromarray(im).save(path); return H


def lamp(m, a, b, col, cd, out=None, edge=False):
    """Notes a straight source of light from a to b (local metres), cd = candela per metre square to it. out = the way it faces, None all round. edge: see tube()."""
    if not hasattr(m, "lamps"): m.lamps = []
    o = (0.0, 0.0, 0.0) if out is None else out
    m.lamps.append([*[round(float(v), 3) for v in (*a, *b)], *[round(float(v), 4) for v in col[:3]], round(float(cd), 3), *[round(float(v), 3) for v in o], int(edge)])


def lettering(m, signs, txt, c, right, up, height, col, neon=True, glow=None, style=None, face=None, box=None, seed=None, picture=None, last=3, **kw):
    """Letters: c = centre, right/up = unit vectors, height in metres. neon=True: glass tubes in front of letters of painted sheet metal.
    style: ACRYLIC (faces lit from inside) or HALO (dark letters, light thrown on the wall behind) instead of tubes. glow: no longer used."""
    r = signs.picture(*picture) if picture else signs.text(txt, **kw); c = np.asarray(c, float); right = np.asarray(right, float); up = np.asarray(up, float); vertical = kw.get("vertical", False)
    w = height * r[4]; n = np.cross(right, up); style = (TUBE if neon else PAINTED) if style is None else style; col = list(col[:3]); ppm = r[7] / height
    seed = (zlib.crc32(("%s%.1f%.1f%.1f" % (txt, *c)).encode()) % 997) / 1000.0 if seed is None else seed; keep = m.lod; m.lod = (0, 2)
    def layer(kind, d, tone, split):
        cuts = r[5] if split else [0.0, 1.0]
        for i, (a, b) in enumerate(zip(cuts[:-1], cuts[1:])):
            if vertical: x0, x1, y0, y1 = -0.5, 0.5, 0.5 - b, 0.5 - a
            else: x0, x1, y0, y1 = a - 0.5, b - 0.5, -0.5, 0.5
            P = [c + right * w * x + up * height * y + n * d for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]; t = lambda x, y: r[0](x + 0.5, 0.5 - y)
            m.quad("neon", P, tone[:3] + [min(ppm / 512.0, 1.0)], (t(x0, y0), t(x1, y0), t(x1, y1), t(x0, y1)), uv2=(kind + seed, float(i)))
    if style == TUBE:
        if not picture: layer(FACE, 0.07, list((face or mixc(lin("#e9e6dc"), col + [1.0], 0.25))[:3]), False); m.lod = (0, 3)
        layer(TUBE, 0.1, col, True); ln = r[6] / ppm; ax = up * height * 0.45 if vertical else right * w * 0.45; L = 2 * float(np.linalg.norm(ax)); lamp(m, c - ax + n * 0.12, c + ax + n * 0.12, col, min(ln * CD["tube"] / max(L, 0.1), 170.0), n)
    elif style in (ACRYLIC, HALO):
        layer(style, 0.12, col, True); ax = up * height * 0.45 if vertical else right * w * 0.45; lamp(m, c - ax + n * 0.14, c + ax + n * 0.14, col, CD["acrylic"] * min(height, w) * (1.0 if style == ACRYLIC else 0.5), n)
    else: m.lod = (0, min(2, last)); layer(PAINTED, 0.05, col, False)
    m.lod = keep; return w


def tube(m, pts, col, seed=0.0, r=0.009, cd=None, light=True, out=None, edge=False):
    """Neon tube along pts: a flat ribbon that always turns to the camera (tube.gdshader), two triangles a piece, never thinner than a pixel. seed as in lettering:
    pieces with the same seed go on and off together. edge=True: one of many along the eyebrows; the wall gets those from S.edges."""
    pts = [np.asarray(p, float) for p in pts]; s = 0.0; V = []; N = []; UV = []; F = []
    for i, p in enumerate(pts):
        t = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]; t = t / max(np.linalg.norm(t), 1e-9)
        if i: s += float(np.linalg.norm(p - pts[i - 1]))
        for side in (-1, 1): V.append(p + np.cross(t, (0.31, 0.67, 0.67)) * side * 0.001); N.append(t); UV.append((side, s))
        if i: k = 2 * i; F += [(k - 2, k - 1, k + 1), (k - 2, k + 1, k)]
    keep = m.lod; m.lod = (keep[0], max(keep[1], 2)); m.add("tube", V, N, UV, F, list(col[:3]) + [1.0], [(float(seed), r)] * len(V)); m.lod = keep
    if light:
        for a, b in zip(pts[:-1], pts[1:]):
            if np.linalg.norm(b - a) > 0.4: lamp(m, a, b, col, CD["tube"] if cd is None else cd, out, edge)


# ---- the light plan of a hotel: which edges carry tubes, in which gas, and what washes the wall
# tubes along the storeys, tubes of the crown, fin and doorway, lamps at the foot of the wall. Two gases a house, as sign makers do it
SCHEMES = [("#ff2f86", "#1fd6e8", "#ff2a86"), ("#1fd6e8", "#ff3a90", "#1d5cff"), ("#ff9226", "#ff3a90", "#ff7618"), ("#3a78ff", "#1fd6e8", "#2a46ff"), ("#9a4cff", "#ff58b4", "#7428ff"),
           ("#ff4022", "#ffae48", "#ff4a24"), ("#22e6c0", "#8f5cff", "#10b8c8"), ("#ffb868", "#1fd6e8", "#ff9c50"), ("#ff58b4", "#ffae48", "#a03cff"), ("#ff2f86", "#4a7dff", "#ffd2a0"), ("#1fd6e8", "#ff9226", "#ffdcb4")]      # the last two: white-washed walls under coloured tubes


def lights(r, before=(), wide=0.0):
    """before: the plans of the houses just built; neither their gases nor their wash come again. wide: metres of front; a wide one is never left dark, it would be a hole in the street, and the widest carry everything. -> storeys, crown, wash (colours or None), power 0..1, ribs, porch, name of the plan"""
    near = {q["n"] for q in before[-3:]}; last = before[-1] if before else {}; n = r.choice([i for i in range(len(SCHEMES) - (2 if wide > 24 else 0)) if i not in near])      # a long white wall stays grey at night: colour for those
    a, b, w = SCHEMES[n]; quiet = wide > 16 or any(q["mode"] in ("dark", "wash") for q in before[-5:])
    mode = r.choices(["both", "tubes", "wash", "dark"], [46, 38, 0 if quiet else 12, 0 if quiet else 14])[0]
    if mode == last.get("mode") == "tubes" or wide > 24: mode = "both"
    return dict(n=n, mode=mode, storeys=a if mode in ("both", "tubes") else None, crown=b if mode != "dark" else None, sign=b if r.random() < 0.6 else a, flood=w,
                power={"both": 0.40, "tubes": 0.03, "wash": 0.75, "dark": 0.02}[mode] * r.uniform(0.75, 1.2), reach=r.uniform(2.2, 3.4) if mode == "both" else r.uniform(3.6, 5.0), ribs=mode in ("both", "tubes") and r.random() < 0.6, porch=mode != "dark" and r.random() < 0.7)


def crown_line(plan, cx, cw, par, crown, steps, d=0.07):
    """The stepped outline over the middle of a front, from its left foot over the top to its right foot."""
    L = []; h = par + 0.05
    for wf, hf in steps:
        x = cw / 2 * wf + 0.02; L += [(x, h), (x, par + crown * hf + 0.09)]; h = L[-1][1]
    return [plan.P(cx - x, y, d) for x, y in L] + [plan.P(cx + x, y, d) for x, y in L[::-1]]


def strongest(m, n=3):
    """The n sources that matter most to the wall, for the instance values of stucco.gdshader: 7 x 4 numbers (ends, colour x candela a metre)."""
    best = {}
    for q in getattr(m, "lamps", []):
        if not q[13]: k = tuple(q[:6]); best[k] = best.get(k, 0) + np.array([v * q[9] for v in q[6:9]])      # the parts of a picture share one place
    top = sorted(best.items(), key=lambda e: -float(e[1].sum()) * max(np.linalg.norm(np.subtract(e[0][3:], e[0][:3])), 0.3))[:n]; out = []; blue = [0.0] * 4
    for i in range(n):
        p, c = top[i] if i < len(top) else ((0.0,) * 6, np.zeros(3)); out += [*p[:3], float(c[0]), *p[3:], float(c[1])]; blue[i] = float(c[2])
    return [round(v, 4) for v in out + blue]


# ---- small pictures: every line a bent tube. (colour, lines) per part; box 1 high
def _arc(cx, cy, rx, ry, a, b, n=22): return [(cx + rx * math.cos(math.radians(a + (b - a) * i / n)), cy + ry * math.sin(math.radians(a + (b - a) * i / n))) for i in range(n + 1)]


def _spline(p, n=8):
    p = [np.array(q, float) for q in p]; q = [p[0]] + p + [p[-1]]; out = []
    for i in range(1, len(q) - 2):
        for k in range(n):
            t = k / n; out.append(tuple(0.5 * ((2 * q[i]) + (q[i + 1] - q[i - 1]) * t + (2 * q[i - 1] - 5 * q[i] + 4 * q[i + 1] - q[i + 2]) * t * t + (3 * q[i] - q[i - 1] - 3 * q[i + 1] + q[i + 2]) * t ** 3)))
    return out + [tuple(p[-1])]


PICTURES = {
    "flamingo": ((0.8, 1.0), [("#ff5a9c", [_spline([(.30, .86), (.24, .93), (.32, .98), (.42, .93), (.43, .82), (.36, .70), (.33, .60), (.42, .52), (.58, .53), (.74, .44), (.62, .40), (.48, .37), (.36, .42), (.33, .52)]), [(.50, .37), (.52, .20), (.49, .03), (.42, .02)], _spline([(.56, .38), (.66, .27), (.57, .20)])]),
                               ("#ffb04a", [_spline([(.30, .87), (.22, .84), (.19, .76)])])]),
    "palm": ((0.9, 1.0), [("#3cff8c", [_spline([(.50, .72), (.36, .86), (.18, .80), (.08, .64)]), _spline([(.50, .72), (.32, .73), (.20, .60), (.17, .48)]), _spline([(.50, .72), (.64, .88), (.82, .80), (.90, .64)]), _spline([(.50, .72), (.68, .73), (.78, .60), (.80, .48)]), _spline([(.50, .72), (.50, .90), (.60, .97)])]),
                           ("#ffb04a", [_spline([(.50, .70), (.53, .46), (.47, .22), (.42, .04)]), _spline([(.30, .04), (.44, .07), (.62, .04)])])]),
    "cocktail": ((0.8, 1.0), [("#4fd0ff", [[(.10, .84), (.70, .84), (.40, .46), (.10, .84)], [(.40, .46), (.40, .10)], _spline([(.22, .06), (.40, .10), (.58, .06)])]), ("#ff5a48", [[(.18, .74), (.62, .74)], [(.34, .60), (.60, .97)]]), ("#9cff5a", [_arc(.53, .87, .05, .05, 0, 360, 14)])]),
    "sun": ((1.2, 0.8), [("#ffb04a", [_arc(.6, .20, .30, .34, 0, 180)] + [[(.6 + .37 * math.cos(math.radians(a)), .20 + .42 * math.sin(math.radians(a))), (.6 + .52 * math.cos(math.radians(a)), .20 + .58 * math.sin(math.radians(a)))] for a in (15, 45, 75, 105, 135, 165)]),
                          ("#4fd0ff", [_spline([(.06, .10), (.20, .17), (.34, .08), (.48, .16), (.62, .08), (.76, .16), (.90, .08), (1.04, .16), (1.15, .10)])])]),
    "fish": ((1.3, 0.8), [("#48ffd0", [_spline([(1.2, .62), (.98, .42), (.70, .62), (.40, .60), (.12, .40), (.40, .20), (.70, .20), (.98, .40), (1.2, .18), (1.12, .40), (1.2, .62)]), _arc(.33, .46, .035, .035, 0, 360, 10)]), ("#ff6fb8", [_spline([(.52, .56), (.58, .40), (.52, .25)]), _spline([(.68, .54), (.73, .40), (.68, .26)])])]),
    "star": ((1.0, 1.0), [("#ffd65a", [[(.5 + (.46 if i % 2 == 0 else .19) * math.sin(i * math.pi / 5), .5 + (.46 if i % 2 == 0 else .19) * math.cos(i * math.pi / 5)) for i in range(11)]])]),
    "arrow": ((1.4, 0.7), [("#ff4a3c", [_spline([(.08, .60), (.50, .64), (.95, .48), (1.10, .20)]), [(.90, .26), (1.12, .10), (1.26, .32)]]), ("#ffd65a", [_spline([(.12, .46), (.48, .50), (.84, .38), (.95, .24)])])]),
}


def picture(m, signs, name, c, right, up, height, seed=0.5):
    """A neon picture on glass or wall, all its colours together."""
    size, parts = PICTURES[name]
    for i, (col, lines) in enumerate(parts): lettering(m, signs, name, np.asarray(c, float), right, up, height * (size[1] + 2 * signs.PAD / 110.0) / size[1], lin(col), picture=(name, i, lines, 110, size), seed=seed)


# ---- light on the ground and on cars, seen from above
def _sources(info, prefer=1.6):
    """Point sources of one front in local metres: position, the way they face (0 = all round), colour * candela."""
    P, O, I = [], [], []
    for q in info.get("lamps", []):
        a, b, col, cd, o = np.array(q[:3]), np.array(q[3:6]), np.array(q[6:9]), q[9], np.array(q[10:13]); L = float(np.linalg.norm(b - a)); n = max(1, math.ceil(L / prefer))
        for k in range(n): P.append(a + (b - a) * (k + 0.5) / n); O.append(o); I.append(col * cd * L / n)
    for x0, x1, y0, y1, z, *col in info.get("panels", []):      # a lit piece of front: nits of its colour, thrown forward
        nx, ny = max(1, round((x1 - x0) / 2.0)), max(1, round((y1 - y0) / 2.0)); dA = (x1 - x0) * (y1 - y0) / nx / ny
        for i in range(nx):
            for j in range(ny): P.append(np.array([x0 + (x1 - x0) * (i + .5) / nx, y0 + (y1 - y0) * (j + .5) / ny, z])); O.append(np.array([0, 0, 1.0])); I.append(np.array(col) * dA)
    return (np.array(P), np.array(O), np.array(I)) if P else None


TILE, TOP = 256, 8.0      # metres of one picture, brightest white on the ground (nits) it can hold
def bake(infos, out):
    """What all fronts throw on the ground, one metre a pixel, in pictures of 256 m: left half colour (square root of nits on white, against TOP), right half where it
    comes from (x, z, and how much more an upright surface gets than the ground). A house keeps its light on its own side of its wall. -> list of tiles"""
    from PIL import Image
    T = {}
    for info in infos:
        s = _sources(info)
        if s is None: continue
        P, O, I = s; c, sn = math.cos(info["yaw"]), math.sin(info["yaw"]); R = np.array([[c, 0, sn], [0, 1, 0], [-sn, 0, c]]); P = P @ R.T + np.array([info["origin"][0], 0, info["origin"][2]]); O = O @ R.T; wall = R @ np.array([0, 0, 1.0]); w0 = float(np.array([info["origin"][0], 0, info["origin"][2]]) @ wall)
        reach = 34.0; lo = np.floor(P.min(0)[[0, 2]] - reach); hi = np.ceil(P.max(0)[[0, 2]] + reach); X, Z = np.meshgrid(np.arange(lo[0], hi[0]) + 0.5, np.arange(lo[1], hi[1]) + 0.5); G = np.stack([X.ravel(), np.zeros(X.size), Z.ravel()], 1); G = G[G @ wall > w0 - 0.5]
        E = np.zeros((len(G), 3)); H = np.zeros((len(G), 3)); Y = np.array([0.33, 0.45, 0.22])
        for p, o, i in zip(P, O, I):
            d = p - G; d[:, 1] = max(p[1], 0.3); q = np.sum(d * d, 1) + 0.15; l = np.sqrt(q); f = np.clip(-(d @ o) / l, 0, 1) if o.any() else np.ones(len(G)); f = f / q * np.clip((reach - np.hypot(d[:, 0], d[:, 2])) / 8.0, 0, 1) / math.pi
            up = f * d[:, 1] / l; E += up[:, None] * i; side = f * np.hypot(d[:, 0], d[:, 2]) / l * float(i @ Y); H[:, 0] += side * d[:, 0] / np.maximum(np.hypot(d[:, 0], d[:, 2]), 1e-6); H[:, 1] += side * d[:, 2] / np.maximum(np.hypot(d[:, 0], d[:, 2]), 1e-6); H[:, 2] += side
        for k in np.unique(np.floor(G[:, [0, 2]] / TILE).astype(int), axis=0):
            t = T.setdefault((int(k[0]), int(k[1])), np.zeros((TILE, TILE, 6))); u = np.floor(G[:, 0]).astype(int) - k[0] * TILE; v = np.floor(G[:, 2]).astype(int) - k[1] * TILE; ok = (u >= 0) & (u < TILE) & (v >= 0) & (v < TILE); t[v[ok], u[ok], :3] += E[ok]; t[v[ok], u[ok], 3:] += H[ok]
    os.makedirs(out, exist_ok=True); names = []
    for f in os.listdir(out): os.remove(os.path.join(out, f))
    for (x, z), t in sorted(T.items()):
        if t[..., :3].max() < 0.004: continue
        lum = t[..., :3] @ np.array([0.33, 0.45, 0.22]); side = np.maximum(t[..., 5], 1e-6); dark = lum < 1e-4
        d = np.dstack([t[..., 3] / side * 0.5 + 0.5, t[..., 4] / side * 0.5 + 0.5, np.clip(t[..., 5] / np.maximum(lum, 1e-6) / 8.0, 0, 1)]); d[dark] = (0.5, 0.5, 0.0)
        im = np.concatenate([np.sqrt(np.clip(t[..., :3] / TOP, 0, 1)), d], 1); Image.fromarray((im * 255 + 0.5).astype(np.uint8)).save(os.path.join(out, "%d_%d.png" % (x, z))); names.append([x, z])
    json.dump({"schema": "p992.neon/1", "tile": TILE, "top": TOP, "tiles": names}, open(os.path.join(out, "neon.json"), "w")); return names
