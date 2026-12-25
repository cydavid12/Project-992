"""Spray tags and throw-up lettering. The can slows on corners, so pressure, width and mist follow the hand.
Centerlines only: nothing here is a filled glyph with an outline."""
import os
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")

import hashlib
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, gaussian_filter1d


def rng(*key):
    n = int.from_bytes(hashlib.sha256(repr((992,) + key).encode()).digest()[:8], "little")
    return np.random.Generator(np.random.PCG64(n))


def smooth(pts, per=8):
    """Catmull-Rom through a few hand points, so a bowl is a curve and a corner stays a corner."""
    p = np.asarray(pts, np.float32)
    if len(p) < 3:
        return p
    ext = np.vstack([p[0] + (p[0] - p[1]), p, p[-1] + (p[-1] - p[-2])])
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for t in np.linspace(0, 1, per, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(p[-1])
    return np.asarray(out, np.float32)


def letter_paths(ch):
    """Unit box, y down. Curves are control polygons; straights stay polylines."""
    S = {
        "S": [smooth([(0.78, 0.14), (0.42, 0.02), (0.16, 0.18), (0.22, 0.40), (0.55, 0.50),
                      (0.84, 0.62), (0.80, 0.84), (0.46, 0.98), (0.16, 0.84)])],
        "O": [smooth([(0.50, 0.06), (0.86, 0.22), (0.90, 0.55), (0.72, 0.90), (0.40, 0.98),
                      (0.12, 0.78), (0.10, 0.40), (0.28, 0.10), (0.50, 0.06)], per=6)],
        "C": [smooth([(0.78, 0.18), (0.48, 0.04), (0.16, 0.24), (0.12, 0.55), (0.22, 0.84), (0.52, 0.98), (0.80, 0.82)])],
        "U": [smooth([(0.16, 0.06), (0.14, 0.48), (0.22, 0.78), (0.50, 0.98), (0.78, 0.78), (0.86, 0.48), (0.84, 0.06)])],
        "B": [np.array([(0.26, 0.05), (0.26, 0.97)], np.float32),
              smooth([(0.26, 0.08), (0.58, 0.02), (0.82, 0.20), (0.70, 0.40), (0.28, 0.48)]),
              smooth([(0.28, 0.48), (0.72, 0.50), (0.90, 0.70), (0.68, 0.96), (0.26, 0.94)])],
        "D": [np.array([(0.24, 0.06), (0.24, 0.96)], np.float32),
              smooth([(0.24, 0.08), (0.62, 0.04), (0.92, 0.40), (0.70, 0.92), (0.24, 0.94)])],
        "R": [np.array([(0.24, 0.05), (0.24, 0.97)], np.float32),
              smooth([(0.24, 0.08), (0.60, 0.02), (0.84, 0.22), (0.62, 0.46), (0.24, 0.50)]),
              np.array([(0.46, 0.48), (0.88, 0.97)], np.float32)],
        "Q": [smooth([(0.48, 0.08), (0.82, 0.22), (0.86, 0.55), (0.64, 0.88), (0.36, 0.94),
                      (0.12, 0.70), (0.12, 0.36), (0.30, 0.12), (0.48, 0.08)], per=6),
              np.array([(0.58, 0.68), (0.90, 0.98)], np.float32)],
        "A": [np.array([(0.12, 0.98), (0.48, 0.04), (0.88, 0.98)], np.float32),
              np.array([(0.28, 0.60), (0.74, 0.58)], np.float32)],
        "E": [np.array([(0.82, 0.08), (0.20, 0.06), (0.18, 0.96), (0.80, 0.94)], np.float32),
              np.array([(0.20, 0.50), (0.66, 0.48)], np.float32)],
        "H": [np.array([(0.18, 0.05), (0.18, 0.97)], np.float32),
              np.array([(0.82, 0.05), (0.82, 0.97)], np.float32),
              np.array([(0.18, 0.50), (0.82, 0.50)], np.float32)],
        "P": [np.array([(0.24, 0.05), (0.24, 0.98)], np.float32),
              smooth([(0.24, 0.08), (0.62, 0.02), (0.86, 0.24), (0.58, 0.48), (0.24, 0.52)])],
        "I": [np.array([(0.30, 0.08), (0.72, 0.06)], np.float32),
              np.array([(0.50, 0.08), (0.48, 0.94)], np.float32),
              np.array([(0.26, 0.96), (0.74, 0.94)], np.float32)],
        "K": [np.array([(0.22, 0.04), (0.22, 0.98)], np.float32),
              np.array([(0.80, 0.06), (0.30, 0.52), (0.86, 0.98)], np.float32)],
        "L": [np.array([(0.22, 0.04), (0.22, 0.86), (0.84, 0.96)], np.float32)],
        "M": [np.array([(0.08, 0.98), (0.10, 0.08), (0.50, 0.72), (0.90, 0.08), (0.92, 0.98)], np.float32)],
        "N": [np.array([(0.16, 0.98), (0.16, 0.08), (0.84, 0.90), (0.84, 0.06)], np.float32)],
        "T": [np.array([(0.08, 0.10), (0.92, 0.06)], np.float32),
              np.array([(0.50, 0.08), (0.46, 0.98)], np.float32)],
        "V": [np.array([(0.08, 0.06), (0.48, 0.98), (0.92, 0.05)], np.float32)],
        "X": [np.array([(0.10, 0.06), (0.90, 0.98)], np.float32),
              np.array([(0.88, 0.06), (0.10, 0.98)], np.float32)],
        "Y": [np.array([(0.08, 0.05), (0.48, 0.48), (0.90, 0.05)], np.float32),
              np.array([(0.48, 0.48), (0.42, 0.98)], np.float32)],
        "Z": [np.array([(0.10, 0.10), (0.88, 0.06), (0.14, 0.94), (0.90, 0.96)], np.float32)],
    }
    return S[ch]


def resample(pts, step):
    p = np.asarray(pts, np.float32)
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    total = float(seg.sum()) if len(p) > 1 else 0.0
    if total < step:
        return p
    d = np.concatenate([[0], np.cumsum(seg)])
    t = np.linspace(0, total, int(total / step) + 1)
    return np.stack([np.interp(t, d, p[:, 0]), np.interp(t, d, p[:, 1])], 1)


def gesture(pts):
    p = resample(pts, 2.0)
    d = np.gradient(p, axis=0)
    ang = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
    curv = gaussian_filter1d(np.abs(np.gradient(ang)), 1.0)
    t = np.linspace(0, 1, len(p))
    ends = np.clip(np.minimum(t, 1.0 - t) / 0.16, 0, 1)
    speed = (0.20 + 0.80 * ends) / (0.28 + curv * 2.2)
    return p, gaussian_filter1d(speed, 1.2)


def over(rgb, al, col, a):
    src = np.clip(a, 0, 1)
    dst = al / 255.0
    out = src + dst * (1.0 - src)
    c = np.asarray(col, np.float32)
    rgb[:] = np.where(out[..., None] > 1e-4,
                      (c * src[..., None] + rgb * (dst * (1.0 - src))[..., None]) / np.maximum(out, 1e-4)[..., None],
                      rgb)
    al[:] = out * 255.0


def spray(rgb, al, pts, g, col, base_w, skip=True):
    """Pressure is high where the hand slows. Fast stretches go thin and throw mist."""
    if len(np.asarray(pts)) < 2:
        return
    p, speed = gesture(pts)
    sp = speed / (np.percentile(speed, 78) + 1e-6)
    pressure = np.clip(1.20 - 0.82 * sp, 0.16, 1.0)
    mask = Image.new("L", (rgb.shape[1], rgb.shape[0]), 0)
    dr = ImageDraw.Draw(mask)
    for i in range(1, len(p)):
        pr = float(pressure[i])
        if skip and pr < 0.30 and (i % 3 == 0):
            continue
        w = max(1, int(round(base_w * (0.28 + 1.15 * pr))))
        dr.line([(float(p[i - 1, 0]), float(p[i - 1, 1])), (float(p[i, 0]), float(p[i, 1]))],
                fill=int(50 + 205 * pr), width=w)
    m = gaussian_filter(np.asarray(mask, np.float32), 0.45) / 255.0
    wide = gaussian_filter(np.asarray(mask, np.float32), max(1.1, base_w * 0.7))
    mist = ((wide > 5) & (wide < 42) & (g.random(wide.shape) < 0.22)).astype(np.float32)
    over(rgb, al, col, np.clip(m * 0.95 + mist * 0.18, 0, 1))


def drip(rgb, al, x, y, length, g, col):
    n = 14
    ys = np.linspace(y, y + length, n)
    xs = x + np.cumsum(g.normal(0, 0.35, size=n))
    mask = Image.new("L", (rgb.shape[1], rgb.shape[0]), 0)
    dr = ImageDraw.Draw(mask)
    for i in range(1, n):
        w = max(1, int(round(base_w_of(length) * (1.05 - i / n))))
        dr.line([(float(xs[i - 1]), float(ys[i - 1])), (float(xs[i]), float(ys[i]))], fill=220, width=w)
    m = gaussian_filter(np.asarray(mask, np.float32), 0.4) / 255.0
    over(rgb, al, col, m * 0.9)


def base_w_of(length):
    return 2.2 + min(3.0, length / 28.0)


def wobble(pts, g, amt):
    p = np.asarray(pts, np.float32).copy()
    nse = gaussian_filter1d(g.normal(0, 1, size=(len(p), 2)).astype(np.float32), 1.5, axis=0)
    return p + nse * amt


def place(path, x, y, lw, lh, g, slant):
    p = np.asarray(path, np.float32).copy()
    p[:, 0] += (1.0 - p[:, 1]) * slant
    p = wobble(p, g, 0.010)
    return np.stack([x + p[:, 0] * lw, y + p[:, 1] * lh], 1)


INK = [
    (232, 48, 42), (28, 108, 220), (18, 150, 78), (245, 176, 28),
    (186, 36, 150), (18, 18, 22), (246, 242, 232), (255, 104, 18),
    (20, 168, 170), (120, 48, 200),
]


def tag_array(word, g, w=420, h=200):
    rgb = np.zeros((h, w, 3), np.float32)
    al = np.zeros((h, w), np.float32)
    col = np.clip(np.array(INK[int(g.integers(0, len(INK)))], np.float32) + g.normal(0, 8, 3), 0, 255)
    n = len(word)
    margin = 16
    lw = (w - 2 * margin) / n * 0.96
    lh = h * 0.62
    slant = float(g.uniform(0.10, 0.32))
    top = h * 0.10
    lows = []
    for i, ch in enumerate(word):
        x = margin + i * (w - 2 * margin) / n
        y = top + h * 0.03 * np.sin(i * 0.85 + float(g.uniform(0, 1.2)))
        bw = 2.1 + (3.4 if n <= 3 else 1.6) * (h / 200.0)
        for path in letter_paths(ch):
            pts = place(path, x, y, lw, lh, g, slant)
            spray(rgb, al, pts, g, col, base_w=bw, skip=True)
            if g.random() < 0.35:
                spray(rgb, al, pts + g.normal(0, 0.6, size=pts.shape), g, col, base_w=bw * 0.65, skip=True)
            lows.append((float(pts[:, 0].mean()), float(pts[:, 1].max())))
    # drips only off a letter, short, so they do not cross a bar into a plus-sign
    order = g.permutation(len(lows))[: int(g.integers(1, 3))]
    for k in order:
        x, y = lows[k]
        if y > h * 0.92:
            continue
        drip(rgb, al, x, y, float(g.uniform(h * 0.08, h * 0.16)), g, col)
    return np.dstack([np.clip(rgb, 0, 255), np.clip(al, 0, 255)]).astype(np.uint8)


def ribbon(mask_img, pts, width):
    if len(pts) < 2:
        return
    dr = ImageDraw.Draw(mask_img)
    seq = [(float(p[0]), float(p[1])) for p in pts]
    ww = max(1, int(width))
    dr.line(seq, fill=255, width=ww)
    r = ww / 2.0
    step = max(1, len(pts) // 18)
    for p in pts[::step]:
        dr.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=255)


def shift(m, dx, dy):
    out = np.roll(np.roll(m, int(dy), axis=0), int(dx), axis=1)
    if dy > 0:
        out[:int(dy), :] = 0
    elif dy < 0:
        out[int(dy):, :] = 0
    if dx > 0:
        out[:, :int(dx)] = 0
    elif dx < 0:
        out[:, int(dx):] = 0
    return out


def wild_array(word, w, h, g, cols, bg_path=None, crop_y=0.15):
    """Readable throw-up on a painted ground. Counters stay open. The block is a short stack, not a halo."""
    if bg_path and os.path.isfile(bg_path):
        im = Image.open(bg_path).convert("RGB")
        sw, sh = im.size
        scale = max(w / sw, h / sh)
        im = im.resize((max(w, int(sw * scale) + 1), max(h, int(sh * scale) + 1)), Image.LANCZOS)
        left = max(0, (im.width - w) // 2)
        topc = int(max(0, im.height - h) * crop_y)
        rgb = np.asarray(im.crop((left, topc, left + w, topc + h)), np.float32)
    else:
        rgb = np.zeros((h, w, 3), np.float32) + np.array(cols[0], np.float32)
    al = np.full((h, w), 255.0, np.float32)
    n = len(word)
    margin = int(w * 0.04)
    lw = (w - 2 * margin) / n
    lh = h * 0.68
    top = h * 0.12
    slant = 0.18
    body = np.array(cols[1], np.float32)
    block = np.array(cols[2], np.float32)
    paths = []
    for i, ch in enumerate(word):
        x = margin + i * lw * 0.98
        y = top + h * 0.012 * np.sin(i * 0.9)
        for path in letter_paths(ch):
            paths.append(place(path, x, y, lw * 0.90, lh, g, slant))
    bar_y = top + lh * 0.52
    # the connector is thinner than the letters, so it ties them and does not erase them
    paths.append(np.stack([np.linspace(margin * 0.5, w * 0.80, 24), np.full(24, bar_y)], 1).astype(np.float32))
    thick = max(8, int(lw * 0.175))
    bar_w = max(4, int(thick * 0.42))
    mask = Image.new("L", (w, h), 0)
    for pts in paths[:-1]:
        ribbon(mask, resample(pts, 2.2), thick)
    ribbon(mask, resample(paths[-1], 2.2), bar_w)
    arrow = Image.new("L", (w, h), 0)
    ribbon(arrow, np.array([[w * 0.78, bar_y], [w * 0.985, bar_y - h * 0.015]], np.float32), bar_w)
    ribbon(arrow, np.array([[w * 0.90, bar_y - h * 0.11], [w * 0.985, bar_y], [w * 0.90, bar_y + h * 0.10]], np.float32), max(3, int(bar_w * 0.85)))
    hard = (np.asarray(mask, np.float32) / 255.0 > 0.5).astype(np.float32)
    arm = (np.asarray(arrow, np.float32) / 255.0 > 0.5).astype(np.float32)
    hard = np.clip(hard + arm, 0, 1)
    dx, dy = max(1, int(w * 0.0035)), max(1, int(h * 0.018))
    acc = np.zeros((h, w), np.float32)
    for k in range(5, 0, -1):
        acc = np.maximum(acc, shift(hard, dx * k, dy * k) * (hard < 0.5))
    over(rgb, al, block, acc * 0.95)
    over(rgb, al, body, hard)
    edge = (gaussian_filter(hard, 0.8) > 0.04) & (hard < 0.5)
    mist = edge & (g.random(edge.shape) < 0.40)
    over(rgb, al, body, mist.astype(np.float32) * 0.5)
    for _ in range(4):
        x = float(g.uniform(margin, w * 0.75))
        drip(rgb, al, x, bar_y + lh * 0.22, float(g.uniform(h * 0.05, h * 0.12)), g, body)
    return np.dstack([np.clip(rgb, 0, 255), np.clip(al, 0, 255)]).astype(np.uint8)


