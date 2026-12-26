"""What decides a front at street level: porches, steps, awnings, umbrellas, hedges, planters, tables, signs and the lamps of the night."""
import math, os
import numpy as np
from .mesh import lin, mixc
from .parts import rnd, dark, CHROME

WHITE = lin("#f1efe8")


class Signs:
    """One sheet of invented lettering per place: red = letters, green = their halo. Fonts are the project's open ones (cache/stores/font).
    The sheet is 4096 px wide and grows downwards, shelf by shelf, as lettering is added (texel density stays), up to VH rows. V is stored against VH;
    neon.gdshader multiplies it by v_scale = VH / height of the saved sheet (godot/pack.gd sets it)."""
    W = 4096; VH = 8192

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

    def text(self, txt, font="Limelight-Regular", px=120, vertical=False, spacing=0, weight=None):
        from PIL import Image, ImageDraw, ImageFont
        k = (txt, font, px, vertical, spacing, weight)
        if k in self.done: return self.done[k]
        f = ImageFont.truetype(os.path.join(self.root, "cache/stores/font", font + ".ttf"), px); pad = 22
        if weight: f.set_variation_by_axes([weight])      # variable fonts open at their thinnest
        if vertical:
            bs = [f.getbbox(c) for c in txt]; w = max(b[2] - b[0] for b in bs) + 2 * pad; hs = [int(px * 1.02)] * len(txt); h = sum(hs) + 2 * pad
            g = Image.new("L", (w, h), 0); d = ImageDraw.Draw(g); y = pad
            for c, b in zip(txt, bs): d.text(((w - (b[2] - b[0])) / 2 - b[0], y - f.getbbox("H")[1]), c, 255, f); y += hs[0]
        else:
            b = f.getbbox(txt); extra = spacing * (len(txt) - 1); w = b[2] - b[0] + 2 * pad + extra; h = b[3] - b[1] + 2 * pad
            g = Image.new("L", (w, h), 0); d = ImageDraw.Draw(g)
            if spacing:
                x = pad - b[0]
                for c in txt: d.text((x, pad - b[1]), c, 255, f); x += f.getlength(c) + spacing
            else: d.text((pad - b[0], pad - b[1]), txt, 255, f)
        x, y = self._place(w, h); self.pieces.append((g, x, y)); S = float(self.W); T = float(self.VH)
        r = (x / S, (y + h) / T, (x + w) / S, y / T, w / h); self.done[k] = r; return r

    def save(self, path):
        from PIL import Image, ImageFilter
        H = max(1024, -(-self.bottom // 512) * 512); im = Image.new("L", (self.W, H), 0)
        for g, x, y in self.pieces: im.paste(g, (x, y))
        halo = im.filter(ImageFilter.GaussianBlur(8)).point(lambda v: min(255, int(v * 1.5)))
        Image.merge("RGB", (im.filter(ImageFilter.GaussianBlur(1.2)), halo, Image.new("L", im.size, 0))).save(path); return H


def lettering(m, signs, txt, c, right, up, height, col, neon=True, glow=None, **kw):
    """Letters on a board: c = centre, right/up = unit vectors, height in metres. Neon lights the surface behind it."""
    r = signs.text(txt, **kw); c = np.asarray(c, float); right = np.asarray(right, float); up = np.asarray(up, float)
    w = height * r[4]; n = np.cross(right, up); col = list(col[:3]) + [1.0 if neon else 0.0]
    q = [c - right * w / 2 - up * height / 2, c + right * w / 2 - up * height / 2, c + right * w / 2 + up * height / 2, c - right * w / 2 + up * height / 2]
    keep = m.lod; m.lod = (0, 2)
    m.quad("neon", [p + n * 0.05 for p in q], col, ((r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])), uv2=(float(len(txt)) * 0.37, 0))
    if neon and glow is not False:
        g = 1.9; m.lod = (0, 2)
        q2 = [c - right * w / 2 * 1.25 - up * height * g, c + right * w / 2 * 1.25 - up * height * g, c + right * w / 2 * 1.25 + up * height * g, c - right * w / 2 * 1.25 + up * height * g]
        m.quad("glow", [p + n * 0.012 for p in q2], col, ((-1, -1), (1, -1), (1, 1), (-1, 1)), uv2=(0.55, 1))
    m.lod = keep; return w


def bulb(m, p, col=None, r=0.07, power=1.0, bead=0.009):
    """One small lamp of a string of lights: a grey glass bead (day) and a round warm point with a soft halo turned to the camera (night, bulb.gdshader).
    r = reach of the halo in metres. The four corners sit a millimetre round p; the shader opens them towards the camera."""
    p = np.asarray(p, float); col = col or lin("#ffc98a"); keep = m.lod
    if bead:
        m.lod = (0, 0); m.lathe("lamp", p - (0, bead, 0), [(0.0, 0.0), (bead * 0.8, bead * 0.4), (bead, bead), (bead * 0.8, bead * 1.6), (0.0, bead * 2)], col, 6, uv2=(0.03, 0))
    m.lod = (0, 1); c = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    m.add("bulb", [p + (u * 0.001, 0, v * 0.001) for u, v in c], [(0, 1, 0)], c, [(0, 1, 2), (0, 2, 3)], list(col[:3]) + [1.0], [(r, power)] * 4); m.lod = keep


def awning(m, plan, a, b, h, out, drop, col, key, stripes=0.0, second=0.8, valance=0.24, bay=1.3, frame=True, d=0.0):
    """Canvas awning from the wall at h out to h - drop: sagging panels between ribs, scalloped loose valance, steel frame."""
    r = rnd(key, "awn"); nb = max(1, round((b - a) / bay)); per = 6; cols = nb * per + 1; rows = 7; P = np.zeros((rows, cols, 3)); C = np.zeros((rows, cols, 4)); UV = np.zeros((rows, cols, 2))
    sagv = [r.uniform(0.05, 0.13) for _ in range(nb)]
    for j in range(cols):
        s = a + (b - a) * j / (cols - 1); fb = (j % per) / per if j < cols - 1 else 0.0; sag = sagv[min(j // per, nb - 1)] * math.sin(math.pi * fb)
        for i in range(rows):
            f = i / (rows - 1); P[i, j] = plan.P(s, h - drop * f - sag * math.sin(math.pi * min(f * 1.15, 1.0)), d + 0.03 + out * f); C[i, j] = col; UV[i, j] = (s, f)
    keep = m.lod; m.lod = (1, 3); ends = list(range(0, cols, per)); m.grid("cloth", P[[0, rows - 1]][:, ends], C[[0, rows - 1]][:, ends], UV[[0, rows - 1]][:, ends], uv2=(stripes, second))      # from 170 m: one plain sheet a bay
    m.lod = (0, 0.5); m.grid("cloth", P, C, UV, uv2=(stripes, second))
    if valance:
        V = np.zeros((3, cols, 3)); CV = np.zeros((3, cols, 4)); UVv = np.zeros((3, cols, 2))
        for j in range(cols):
            s = a + (b - a) * j / (cols - 1); sc = abs(math.sin(math.pi * (s - a) / 0.42)) * 0.07; top = P[rows - 1, j]
            wav = 0.025 * math.sin(s * 5.0 + r.random() * 0.3)
            for i, (dh, al) in enumerate(((0.0, 1.0), (valance * 0.5, 0.5), (valance - sc, 0.0))):
                V[i, j] = top + (0, -dh, 0) + plan.V(s, (0, 0, 1)) * wav * (i / 2); CV[i, j] = list(col[:3]) + [al]; UVv[i, j] = (s, 1 + dh)
        m.grid("cloth", V, CV, UVv, uv2=(stripes, second))
    for s in (a, b):      # side wings
        e = [plan.P(s, h, d + 0.03), plan.P(s, h - drop, d + 0.03 + out), plan.P(s, h - drop, d + 0.03)]
        m.add("cloth", e, [plan.V(s, (1, 0, 0))], [(s, 0), (s, 1), (s, 1)], [(0, 1, 2)], col, [(0.0, 0.0)] * 3)
    if frame:
        m.lod = (0, 0); fc = lin("#d7d4cc")
        for k in range(nb + 1):
            s = a + (b - a) * k / nb; m.tube("metal", [plan.P(s, h - 0.03, d + 0.03), plan.P(s, h - drop - 0.02, d + out)], 0.016, fc, 5)
            m.tube("metal", [plan.P(s, h - drop - 0.5, d + 0.03), plan.P(s, h - drop - 0.02, d + out)], 0.014, fc, 5)
        m.tube("metal", [plan.P(s, h - drop - 0.02, d + out) for s in plan.breaks(a, b)], 0.016, fc, 5)
        nbulb = int((b - a) / 0.7)
        for k in range(nbulb): s = a + (k + 0.5) * (b - a) / nbulb; bulb(m, plan.P(s, h - drop - 0.07 - 0.02 * math.sin(k * 1.3), d + out - 0.03), r=0.08)
    m.lod = keep


def umbrella(m, c, r, h, col, key, n=8, stripes=0.0, second=0.8, pole=None, lamp=True, rot=None):
    """Market umbrella: canopy with straight edges between ribs, a little sag, loose valance, pole, ribs, base."""
    rr = rnd(key, "umb"); c = np.asarray(c, float); rot = (rr.uniform(0, 2 * math.pi) if n > 4 else math.pi / 4 + rr.uniform(-0.1, 0.1)) if rot is None else rot + math.pi / n + rr.uniform(-0.03, 0.03)
    per = 4; cols = n * per + 1; rows = 5; rise = 0.33 * r if n > 4 else 0.28 * r; tilt = np.array([rr.uniform(-0.03, 0.03), 0, rr.uniform(-0.03, 0.03)])
    P = np.zeros((rows + 2, cols, 3)); C = np.zeros((rows + 2, cols, 4)); UV = np.zeros((rows + 2, cols, 2))
    for j in range(cols):
        t = 2 * math.pi * j / (cols - 1); tm = (t % (2 * math.pi / n)) - math.pi / n; edge = r * math.cos(math.pi / n) / math.cos(tm); mid = 1 - abs(tm) / (math.pi / n)
        for i in range(rows + 2):
            f = min(i, rows - 1) / (rows - 1); q = edge * f; y = h - rise * f ** 1.15 - 0.035 * mid * math.sin(math.pi * f); dv = (i - rows + 1) * 0.11 if i >= rows else 0.0
            P[i, j] = c + (math.cos(t + rot) * q, y - dv, math.sin(t + rot) * q) + tilt * q * math.cos(t); C[i, j] = list(col[:3]) + [1.0 if i < rows else (0.4 if i == rows else 0.0)]; UV[i, j] = (j / (cols - 1) * n, f)
    keep = m.lod; k, e = [0, rows - 1, rows + 1], list(range(0, cols, per)); m.lod = (1, 3); m.grid("cloth", P[k][:, e], C[k][:, e], UV[k][:, e], uv2=(stripes, second)); m.lod = (0, 0.5); m.grid("cloth", P, C, UV, uv2=(stripes, second)); m.lod = (0, 2)
    shade(m, c, r * 1.05, r * 1.05, 0.3); shade(m, c, 0.5, 0.5, 0.5)
    pc = pole or lin("#6b4a2f"); m.lod = (0, 2); m.cyl("metal", c, c + (0, h + 0.12, 0), 0.028, 0.028, pc, 7, (0, 1)); m.lod = (0, 1)
    m.lathe("metal", c, [(0.3, 0.0), (0.3, 0.05), (0.07, 0.09), (0.05, 0.4)], lin("#3a3a3a"), 12); m.lod = (0, 0)
    for k in range(n):
        t = 2 * math.pi * k / n + rot; tip = c + (math.cos(t) * r, h - rise, math.sin(t) * r)
        m.tube("metal", [c + (0, h - 0.02, 0), tip], 0.011, pc, 4); m.tube("metal", [c + (0, h - rise - 0.45, 0), c + (math.cos(t) * r * 0.5, h - rise * 0.52, math.sin(t) * r * 0.5)], 0.009, pc, 4)
    if lamp and rr.random() < 0.6:
        for k in range(4): t = k * math.pi / 2 + rot; bulb(m, c + (math.cos(t) * 0.25, h - rise - 0.38, math.sin(t) * 0.25), lin("#ffd9a0"), r=0.11, power=1.2, bead=0.016)
    m.lod = keep


def cafe_rows(m, S, plan, x0, x1, d0, d1, cols, key, half=1.5, cloth=None):
    """The pavement cafe of the real street: square market umbrellas edge to edge, in rows from the front out towards the kerb, the tables in their shade."""
    rr = rnd(key, "rows"); nrow = max(1, round((d1 - d0) / (2 * half))); ncol = max(1, round((x1 - x0) / (2 * half))); ps = (x1 - x0) / ncol; pd = (d1 - d0) / nrow
    v = plan.V((x0 + x1) / 2, (1, 0, 0)); yaw = math.atan2(v[2], v[0]); keep = m.lod
    for i in range(nrow):
        for j in range(ncol):
            s = x0 + (j + 0.5) * ps; d = d0 + (i + 0.5) * pd; c = plan.P(s, 0.0, d); col = cols[(j // 3 + i) % len(cols)] if len(cols) > 2 else cols[i % len(cols)]
            m.lod = (0, 3); umbrella(m, c, min(half, ps / 2 - 0.04, pd / 2 - 0.04) / math.cos(math.pi / 4), 2.95 + rr.uniform(-0.12, 0.12), col, (key, i, j), n=4, lamp=False, pole=lin("#d8d6cf"), rot=yaw)
            for sg in (-1, 1):       # two tables under each canopy, clear of its pole
                ts = s + sg * ps * 0.25 + rr.uniform(-0.1, 0.1); td = d + rr.uniform(-0.35, 0.35); p = plan.P(ts, 0.0, td); m.lod = (0, 1)
                if rr.random() < 0.3: S.obj("ph_cafe_set", p, plan.yaw(ts) + rr.uniform(-0.2, 0.2)); continue
                table(m, p, (key, "rt", i, j, sg), cloth if rr.random() < 0.6 else None)
                for q in (-1, 1):
                    cp = plan.P(ts + rr.uniform(-0.08, 0.08), 0.0, td + q * 0.6); cy = plan.yaw(ts) + (math.pi if q > 0 else 0) + rr.uniform(-0.4, 0.4)
                    if rr.random() < 0.5: S.obj("chair_wood", cp, cy)
                    else: chair(m, cp, cy, key=(key, i, j, sg, q))
    m.lod = keep; return d0 + nrow * pd


def hedge(m, plan, a, b, d0, d1, h0, h1, col=None, key=0):
    """Clipped hedge: a dark core and four shells of small leaves."""
    col = col or lin("#35501f"); keep = m.lod; m.lod = (0, 2)
    m.slab(plan, "solid_matt", a + 0.1, b - 0.1, h0, h1 - 0.1, d0 + 0.1, d1 - 0.1, dark(col, 0.35), "ftek")
    for i, (ins, al) in enumerate(((0.0, 1.0), (0.035, 0.72), (0.07, 0.46))):
        m.lod = (0, 1 if i else 2); m.slab(plan, "leaf", a + ins, b - ins, h0, h1 - ins, d0 + ins, d1 - ins, list(col[:3]) + [al], "ftek")
    m.lod = keep


def bush(m, c, r, h, col=None, key=0):
    """Rounded pot plant or shrub in shells."""
    col = col or lin("#3f6a25"); c = np.asarray(c, float); keep = m.lod
    for i, (k, al) in enumerate(((1.0, 1.0), (0.86, 0.6))):
        m.lod = (0, 0 if i else 1); prof = [(r * k * math.sin(math.pi * t / 6) * (0.75 + 0.25 * (t < 5)), h * (1 - k) / 2 + h * k * (1 - math.cos(math.pi * t / 6)) / 2) for t in range(1, 7)]
        m.lathe("leaf", c, [(r * 0.3 * k, 0.0)] + prof, list(col[:3]) + [al], 8)
    m.lod = keep


def planter(m, c, w, dpt, h, col, plant=0.5, yaw=0.0, key=0, plant_col=None):
    """Stucco or terracotta trough with a shrub."""
    c = np.asarray(c, float); keep = m.lod; shade(m, c, w / 2 + 0.22, dpt / 2 + 0.22, 0.55, yaw, True); m.lod = (0, 1); m.box("stucco", c + (0, h / 2, 0), (w, h, dpt), col, yaw)
    m.lod = (0, 0); m.box("stucco", c + (0, h + 0.02, 0), (w + 0.06, 0.05, dpt + 0.06), dark(col, 1.08), yaw)
    n = max(1, round(w / 0.55)); ex = np.array([math.cos(yaw), 0, -math.sin(yaw)])
    for i in range(n): bush(m, c + ex * ((i + 0.5) / n - 0.5) * (w - 0.1) + (0, h, 0), min(dpt, w / n) * 0.62, plant * rnd(key, i).uniform(0.8, 1.25), plant_col)
    m.lod = keep


def table(m, c, key, cloth=None, r=0.4):
    """Bistro table: pedestal, top and, when cloth is given, a tablecloth hanging in folds with a menu card and a candle glass."""
    c = np.asarray(c, float); rr = rnd(key, "tab"); keep = m.lod; shade(m, c, 0.75, 0.75, 0.38); m.lod = (0, 0)
    m.lathe("metal", c, [(0.22, 0.0), (0.22, 0.02), (0.03, 0.05), (0.03, 0.71)], lin("#2c2c2c"), 10)
    if cloth is None:
        m.lathe("metal", c, [(0.0, 0.74), (r, 0.74)], lin("#d8d6cf"), 16, uv2=(0.3, 0)); m.lathe("metal", c, [(r, 0.71), (r, 0.74)], lin("#8a8a86"), 16)
    else:
        n = 33; P = np.zeros((4, n, 3)); ph = rr.uniform(0, 6)
        for j in range(n):
            t = 2 * math.pi * j / (n - 1); f = 0.05 * math.sin(t * 7 + ph)
            for i, (q, y) in enumerate(((0.001, 0.745), (r, 0.745), (r + 0.03 + f * 0.6, 0.6), (r + 0.05 + f, 0.42))): P[i, j] = c + (math.cos(t) * q, y, math.sin(t) * q)
        m.grid("cloth", P, cloth, uv2=(0.0, 0.0))
    m.lod = (0, 0)
    m.box("solid_matt", c + (rr.uniform(-0.1, 0.1), 0.80, rr.uniform(-0.1, 0.1)), (0.1, 0.1, 0.012), lin("#f3f0e6"), rr.uniform(0, 3))
    m.cyl("lamp", c + (0.08, 0.75, -0.05), c + (0.08, 0.82, -0.05), 0.03, 0.03, lin("#ffb060"), 6, uv2=(0.35, 0))
    m.lod = keep


def chair(m, c, yaw, col=None, key=0):
    """Light cafe chair: frame of tube, seat and back slats (stand-in where no scanned chair is placed)."""
    c = np.asarray(c, float); col = col or lin("#c9c5b8"); cs, sn = math.cos(yaw), math.sin(yaw); keep = m.lod; m.lod = (0, 0)
    def L(x, y, z): return c + (x * cs + z * sn, y, -x * sn + z * cs)
    for x in (-0.2, 0.2):
        m.tube("metal", [L(x, 0, 0.2), L(x, 0.45, 0.18)], 0.012, col, 4); m.tube("metal", [L(x, 0, -0.22), L(x, 0.45, -0.2), L(x, 0.88, -0.26)], 0.012, col, 4)
    m.box("metal", L(0, 0.46, 0), (0.42, 0.025, 0.4), col, yaw); m.lod = (0, 0)
    for y in (0.62, 0.72, 0.82): m.box("metal", L(0, y, -0.225 - (y - 0.45) * 0.14), (0.4, 0.05, 0.015), col, yaw)
    m.lod = keep


def menu_stand(m, signs, c, yaw, key, title="MENU", col=None):
    """Lectern with a lit menu and a host's lamp."""
    c = np.asarray(c, float); col = col or lin("#2b2622"); cs, sn = math.cos(yaw), math.sin(yaw); keep = m.lod; m.lod = (0, 1)
    m.box("solid_matt", c + (0, 0.55, 0), (0.07, 1.1, 0.07), col, yaw); m.lathe("metal", c, [(0.2, 0), (0.2, 0.03), (0.04, 0.05)], col, 10)
    right = np.array([cs, 0, -sn]); fw = np.array([sn, 0, cs]); up = _n(np.array([0, 0.9, 0]) - fw * 0.45)
    cc = c + (0, 1.2, 0) + fw * 0.03
    m.quad("solid_matt", [cc - right * 0.2 - up * 0.28, cc + right * 0.2 - up * 0.28, cc + right * 0.2 + up * 0.28, cc - right * 0.2 + up * 0.28], lin("#f2ecd9"))
    lettering(m, signs, title, cc + up * 0.19, right, up, 0.07, lin("#7a1f1f"), neon=False, font="Limelight-Regular", px=48)
    m.lod = (0, 0)
    for i in range(7): m.box("solid_matt", cc - up * (0.02 + i * 0.035) + np.cross(right, up) * 0.004, (0.3 - 0.06 * (i % 3 == 1), 0.008, 0.002), lin("#55504a"), yaw)
    m.box("lamp", cc + up * 0.31 + np.cross(right, up) * 0.05, (0.3, 0.025, 0.04), lin("#ffe0b0"), yaw, uv2=(0.5, 0)); m.lod = keep


def _n(v): return v / np.linalg.norm(v)


def porch(m, plan, a, b, depth, floor, roof_h, col, trim, key, steps=(None, 3.0), posts="round", wall_h=0.8, roof_th=0.28, lamp_col=None, rad=0.9, tint=None, motif="rings", roofed=True):
    """One-storey porch in front of a flat part of the wall: terrazzo floor and steps, low front wall with ornament, columns, roof slab with rounded corners, ceiling lamps."""
    r = rnd(key, "porch"); tz = tint or lin("#c9b9a3"); sc, sw = steps; sc = (a + b) / 2 if sc is None else sc; keep = m.lod
    m.lod = (0, 3); m.deck(plan, "terrazzo", [(a, 0), (b, 0), (b, depth), (a, depth)], 0.0, floor, tz, "ts")
    nst = max(1, round(floor / 0.165)); m.lod = (0, 2)
    for i in range(nst):   # steps run out onto the pavement, widening downwards
        e = 0.25 * (nst - 1 - i); h1 = floor * (i + 1) / nst; d1 = depth + 0.32 * (nst - i)
        m.deck(plan, "terrazzo", [(sc - sw / 2 - e, depth), (sc + sw / 2 + e, depth), (sc + sw / 2 + e, d1), (sc - sw / 2 - e, d1)], h1 - floor / nst, h1, mixc(tz, lin("#7d2f2a"), 0.25 * (i % 2)), "ts")
    # low wall either side of the steps, with openings as ornament
    from .parts import wall as wall_
    for (x0, x1) in ((a, sc - sw / 2), (sc + sw / 2, b)):
        if x1 - x0 < 0.4: continue
        holes = []; n = max(1, int((x1 - x0 - 0.5) / 1.9))
        if motif == "rings":
            for i in range(n): cx = x0 + (x1 - x0) * (i + 0.5) / n; holes.append(dict(a=cx - 0.26, b=cx + 0.26, lo=floor + wall_h * 0.5 - 0.26, hi=floor + wall_h * 0.5 + 0.26, rev=0.18, round=0.2))
        m.lod = (0, 3)
        for dd, flip in ((depth, 1), (depth - 0.18, -1)):
            if flip > 0: wall_(m, plan, "stucco", x0, x1, 0.0, floor + wall_h, holes, lambda s, h: col, d=dd)
            else: m.strip(plan, "stucco", (x0, floor, dd), (x1, floor, dd), (x0, floor + wall_h, dd), (x1, floor + wall_h, dd), dark(col, 0.9), (0, 0, -1))
        m.slab(plan, "stucco", x0 - 0.03, x1 + 0.03, floor + wall_h, floor + wall_h + 0.07, depth - 0.22, depth + 0.04, trim, "ftbek")
        m.lod = (0, 1)
        if motif == "rings":
            for o in holes:
                cx = (o["a"] + o["b"]) / 2
                for hh in (-0.07, 0.07): m.slab(plan, "stucco", cx - 0.2, cx + 0.2, floor + wall_h * 0.5 + hh - 0.02, floor + wall_h * 0.5 + hh + 0.02, depth - 0.14, depth - 0.04, trim, "ftb")
        else:
            for i in range(3): m.slab(plan, "stucco", x0 + 0.15, x1 - 0.15, floor + 0.18 + i * 0.17, floor + 0.25 + i * 0.17, depth, depth + 0.03, trim, "ftbe")
        for e in (x0, x1):
            if a + 0.01 < e < b - 0.01: m.slab(plan, "stucco", e - 0.17, e + 0.17, 0.0, floor + wall_h + 0.22, depth - 0.26, depth + 0.08, trim, "ftek")
    # side walls
    m.lod = (0, 3)
    for x in (a, b):
        m.slab(plan, "stucco", x - (0.18 if x == a else 0), x + (0.18 if x == b else 0), 0.0, floor + wall_h, 0.0, depth, col, "ftek" if x == a else "ftek")
    if not roofed: m.lod = keep; return []
    # columns and roof
    n = max(2, round((b - a) / 4.2)); xs = [a + 0.35 + (b - a - 0.7) * i / n for i in range(n + 1)]; xs = [x for x in xs if abs(x - sc) > sw / 2 - 0.2 or True]
    for x in xs:
        base = plan.P(x, floor + wall_h, depth - 0.11); top = roof_h - roof_th
        if abs(x - sc) < sw / 2 - 0.05: base = plan.P(x, floor, depth - 0.11)
        m.lod = (0, 3)
        if posts == "none": continue      # cantilevered canopy
        if posts == "round": m.cyl("stucco", base, plan.P(x, top, depth - 0.11), 0.15, 0.15, trim, 12, (0, 0))
        elif posts in ("piers", "arches"):      # heavy piers with a stepped head
            m.box("stucco", (base + plan.P(x, top, depth - 0.11)) / 2, (0.62, top - base[1], 0.5), col, plan.yaw(x)); m.lod = (0, 1)
            for q in range(3): m.box("stucco", plan.P(x, top - 0.12 - q * 0.16, depth - 0.11), (0.7 + 0.0 * q, 0.06, 0.58), trim, plan.yaw(x))
            continue
        else: m.box("stucco", (base + plan.P(x, top, depth - 0.11)) / 2, (0.32, top - base[1], 0.32), trim, plan.yaw(x))
        m.lod = (0, 1); m.cyl("stucco", plan.P(x, top - 0.1, depth - 0.11), plan.P(x, top, depth - 0.11), 0.2, 0.2, trim, 12, (1, 0))
    if posts == "arches":      # shallow arches spring from pier to pier
        top = roof_h - roof_th; m.lod = (0, 3)
        for xa, xb in zip(xs[:-1], xs[1:]):
            xa, xb = xa + 0.3, xb - 0.3; hw = (xb - xa) / 2; rise = min(0.7, hw * 0.45)
            poly = [(xa, top), (xa, top - 0.1 - rise)] + [((xa + xb) / 2 + hw * math.sin(u), top - 0.1 - rise * (1 - math.cos(u))) for u in np.linspace(-math.pi / 2, math.pi / 2, 13)][1:-1] + [(xb, top - 0.1 - rise), (xb, top)]
            m.prism(plan, "stucco", poly, depth - 0.34, depth + 0.12, col, "fs")
    R = rad; e = 0.45; poly = [(a - 0.1, 0.0)]
    for cx, cz, t0 in ((a - 0.1 + R, depth + e - R, math.pi), (b + 0.1 - R, depth + e - R, math.pi / 2)):
        for k in range(7): t = t0 - k * math.pi / 12; poly.append((cx + math.cos(t) * R, cz + math.sin(t) * R))
    poly.append((b + 0.1, 0.0)); m.lod = (0, 3)
    m.deck(plan, "stucco", poly, roof_h - roof_th, roof_h, trim, "ts"); m.deck(plan, "stucco", poly, roof_h - roof_th, roof_h, dark(trim, 0.7), "b")
    m.lod = (0, 1)
    for i in range(3):   # racing stripes on the fascia
        hh = roof_h - roof_th + 0.05 + i * 0.075; m.slab(plan, "stucco", a + R, b - R, hh, hh + 0.035, depth + e, depth + e + 0.02, col, "ftb")
    lc = lamp_col or lin("#ffd6a0"); nl = max(2, round((b - a) / 2.6))
    for i in range(nl):
        x = a + (b - a) * (i + 0.5) / nl; c = plan.P(x, roof_h - roof_th, depth * 0.55)
        m.lod = (0, 1); m.cyl("lamp", c - (0, 0.05, 0), c, 0.13, 0.15, lc, 10, (1, 0), uv2=(0.8, 0)); m.cyl("metal", c - (0, 0.012, 0), c, 0.17, 0.17, lin("#c9c2ae"), 10, (1, 0))
        m.lod = (0, 2); q = [plan.P(x - 1.5, floor + 0.01, depth * 0.55 - 1.5), plan.P(x + 1.5, floor + 0.01, depth * 0.55 - 1.5), plan.P(x + 1.5, floor + 0.01, depth * 0.55 + 1.5), plan.P(x - 1.5, floor + 0.01, depth * 0.55 + 1.5)]
        m.quad("glow", q, list(lc[:3]) + [1], ((-1, -1), (1, -1), (1, 1), (-1, 1)), uv2=(0.5, 0))
    m.lod = keep; return xs


def flood_lamps(m, plan, a, b, h, spacing, col, d=0.6):
    """Visible fittings of the night flood, one under each pool the stucco shader draws ((k + 0.5) * spacing)."""
    keep = m.lod; k = math.floor(a / spacing)
    while (k + 0.5) * spacing < b:
        s = (k + 0.5) * spacing; k += 1
        if s < a: continue
        m.lod = (0, 0); m.box("metal", plan.P(s, h + 0.05, d), (0.22, 0.1, 0.14), lin("#3b3b3b"), plan.yaw(s))
        m.lod = (0, 2); m.box("lamp", plan.P(s, h + 0.105, d - 0.01), (0.18, 0.012, 0.1), col, plan.yaw(s), uv2=(1.4, 0))
    m.lod = keep


def shade(m, c, rx, rz, depth=0.45, yaw=0.0, band=False, h=0.025):
    """Contact shade on the ground under something: a soft dark patch, c = its middle on the ground."""
    c = np.asarray(c, float); cs, sn = math.cos(yaw), math.sin(yaw); ex = np.array([cs, 0, -sn]) * rx; ez = np.array([sn, 0, cs]) * rz; keep = m.lod; m.lod = (0, 1)
    m.quad("shade", [c - ex - ez + (0, h, 0), c + ex - ez + (0, h, 0), c + ex + ez + (0, h, 0), c - ex + ez + (0, h, 0)], [1, 1, 1, 1], ((-1, -1), (1, -1), (1, 1), (-1, 1)), uv2=(depth, 1.0 if band else 0.0)); m.lod = keep


def pavement_light(m, plan, a, b, d0, d1, col, strength=0.5, h=0.03, band=False):
    """Light on the ground in front of a house: one soft pool (strongest in its middle, nothing at its rim) between a..b along the front and d0..d1 out from it;
    band=True is strongest at d0 and gone at d1. Keep d1 short of the kerb: the sheet lies flat and would hang over the gutter."""
    if b - a < 1.0 or d1 - d0 < 1.0: return
    keep = m.lod; m.lod = (0, 2)
    q = [plan.P(a, h, d0), plan.P(b, h, d0), plan.P(b, h, d1), plan.P(a, h, d1)]
    m.quad("glow", q, list(col[:3]) + [1], ((-1, 0), (1, 0), (1, 1), (-1, 1)) if band else ((-1, -1), (1, -1), (1, 1), (-1, 1)), uv2=(strength, 1 if band else 0)); m.lod = keep
