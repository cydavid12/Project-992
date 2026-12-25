"""Original murals for the Miami km 17-19.5 walls. Eight are painted in this file.
The rest are stored paintings in mural_src/ (the script cannot invent those again) plus spray lettering.
Wide pieces, 2048 px on the long side, plus about forty tags, paste-ups, shutters and doors.
Run: python3 Runtime/facades/murals.py   (under five minutes, two threads).
The atlas goes to cache/ (gitignored). The table is murals.json.
"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "2")          # the machine is shared: this job stays on two cores
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "2")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "2")

import importlib.util
import json
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy.ndimage import gaussian_filter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
CACHE = os.path.join(ROOT, "cache", "facades", "murals")
TEX = os.path.join(ROOT, "cache", "worldgen", "miami", "tex")
HAND = os.path.join(ROOT, "Handoff", "renders", "facades")
JSON_PATH = os.path.join(HERE, "murals.json")
SRC = os.path.join(HERE, "mural_src")
PATH = os.path.join(ROOT, "Runtime", "director", "paths", "miami.json")
SEEN = os.path.join(ROOT, "Runtime", "worldgen", "seen_miami.json")


def _load_spray():
    spec = importlib.util.spec_from_file_location("p992_spray", os.path.join(HERE, "spray.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


spray = _load_spray()
FONT = {
    "bold": "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "serif": "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
    "italic": "/usr/share/fonts/truetype/freefont/FreeSerifItalic.ttf",
    "sans": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
}
SEED = 992
LONG = 2048
KM0, KM1 = 17.0, 19.5
# one atlas, BC7 is 1 byte a pixel and mipmaps add a third: stay under 60 MB for the whole set
ATLAS_W = 4128

# id, metres wide, metres tall, wall kinds, night light in cd/m2, how hard the sun has faded it, painter
# src: and wild: are loaded paintings and spray lettering. The eight named hands below stay as code.
CATALOG = [
    ("coral_cut", 24, 7.0, ["blank", "warehouse"], 7.0, 0.22, "coral"),
    ("two_parrots", 18, 8.0, ["blank", "warehouse"], 4.0, 0.28, "parrots"),
    ("blue_heron", 16, 9.0, ["blank", "warehouse"], 0.0, 0.40, "heron"),
    ("palm_fan", 16, 8.0, ["blank", "warehouse"], 0.0, 0.38, "palm"),
    ("split_leaf", 20, 8.0, ["blank", "warehouse"], 5.0, 0.25, "monstera"),
    ("one_curl", 20, 8.0, ["blank", "warehouse"], 5.5, 0.24, "curl"),
    ("bent_stripes", 24, 7.0, ["blank", "warehouse", "concrete"], 0.0, 0.15, "opbend"),
    ("warp_diamonds", 18, 8.0, ["blank", "warehouse", "concrete"], 3.0, 0.18, "opdiamond"),
    ("warm_face", 16, 8.0, ["blank", "warehouse", "shop"], 8.0, 0.20, "src:face_warm"),
    ("elder_face", 20, 8.0, ["blank", "warehouse"], 4.5, 0.32, "src:face_elder"),
    ("style_face", 18, 8.0, ["blank", "warehouse"], 6.0, 0.16, "src:face_style"),
    ("mango_boat", 22, 8.0, ["blank", "warehouse"], 0.0, 0.28, "src:surreal_boat"),
    ("jaguar", 20, 8.0, ["blank", "warehouse"], 5.0, 0.22, "src:jaguar"),
    ("green_iguana", 18, 7.0, ["blank", "warehouse"], 0.0, 0.34, "src:iguana"),
    ("hibiscus", 18, 7.0, ["blank", "warehouse"], 3.5, 0.24, "src:hibiscus"),
    ("reef_wall", 22, 7.0, ["blank", "warehouse"], 2.5, 0.30, "src:reef"),
    ("cadmium_field", 28, 6.0, ["blank", "warehouse", "concrete"], 0.0, 0.18, "src:geo_field"),
    ("macaw", 16, 8.0, ["blank", "warehouse"], 0.0, 0.36, "src:macaw"),
    ("koi_turn", 20, 7.0, ["blank", "warehouse"], 4.0, 0.22, "src:koi"),
    ("dancer", 22, 8.0, ["blank", "warehouse"], 7.0, 0.18, "src:dancer"),
    ("market_crab", 22, 7.0, ["blank", "warehouse", "shop"], 0.0, 0.33, "src:market"),
    ("humming", 16, 8.0, ["blank", "warehouse"], 0.0, 0.26, "src:humming"),
    ("octopus", 20, 8.0, ["blank", "warehouse"], 3.0, 0.24, "src:octopus"),
    ("word_bruma", 24, 6.0, ["blank", "warehouse", "shop"], 9.0, 0.16, "wild:BRUMA"),
    ("word_solara", 26, 6.0, ["blank", "warehouse", "shop", "concrete"], 6.5, 0.22, "wild:SOLARA"),
]
TAGS = ["KOS", "VELA", "NUB", "REXA", "SOLA", "MIK", "OND", "ZEA", "BRU", "LOK", "TIVA", "QUAY"]
PASTE_WORDS = ["NOCHE", "OLA", "SAL", "LUMEN", "NUBLA", "RAYA", "VESPER", "CAEL", "MIRA", "SUR"]


def rng(*key):
    """Same key, same picture, same wall: a rebuild does not move the paint."""
    import hashlib
    n = int.from_bytes(hashlib.sha256(repr((SEED,) + key).encode()).digest()[:8], "little")
    return np.random.Generator(np.random.PCG64(n))


def px_of(mw, mh):
    if mw >= mh:
        return LONG, max(64, int(round(LONG * mh / mw)))
    return max(64, int(round(LONG * mw / mh))), LONG


def fbm(g, h, w, cells):
    acc = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for c in cells:
        gh, gw = max(2, int(h / c)), max(2, int(w / c))
        n = g.random((gh, gw), dtype=np.float32)
        im = Image.fromarray((n * 255).astype(np.uint8), "L").resize((w, h), Image.BILINEAR)
        acc += np.asarray(im, np.float32) * amp
        tot += 255.0 * amp
        amp *= 0.55
    return acc / tot


def blank(w, h, col):
    im = Image.new("RGB", (w, h), col)
    a = Image.new("L", (w, h), 255)
    return im, a, ImageDraw.Draw(im), ImageDraw.Draw(a)


def both(d, da, fn, col):
    fn(d, col)
    fn(da, 255)


def poly(d, da, pts, col):
    if len(pts) < 3:
        return
    both(d, da, lambda dr, c: dr.polygon(pts, fill=c), col)


def ell(d, da, box, col):
    both(d, da, lambda dr, c: dr.ellipse(box, fill=c), col)


def xy(f, w, h):
    return (f[0] * w, f[1] * h)


def P(fs, w, h):
    return [xy(p, w, h) for p in fs]


def blade(d, da, x, y, ang, length, width, bend, col, n=8):
    """One leaf as a bent tapered strip. Large on the wall, so it does not read as an icon."""
    ctr, left, right = [], [], []
    for i in range(n):
        t = i / (n - 1)
        bx = x + np.cos(ang) * length * t + np.sin(ang) * bend * length * np.sin(t * np.pi)
        by = y + np.sin(ang) * length * t - np.cos(ang) * bend * length * np.sin(t * np.pi)
        ww = width * np.sin(t * np.pi) ** 0.55
        px, py = -np.sin(ang), np.cos(ang)
        ctr.append((bx, by))
        left.append((bx + px * ww, by + py * ww))
        right.append((bx - px * ww, by - py * ww))
    poly(d, da, left + right[::-1], col)
    return ctr


# ---------------------------------------------------------------- painters
def paint_coral(w, h, g):
    im, a, d, da = blank(w, h, (214, 64, 48))
    ell(d, da, (-int(w * 0.18), int(h * 0.05), int(w * 0.46), int(h * 1.15)), (245, 196, 62))
    poly(d, da, P([(0.28, -0.05), (0.62, -0.05), (0.40, 1.05), (0.06, 1.05)], w, h), (22, 18, 20))
    poly(d, da, P([(0.62, 0.18), (1.05, 0.18), (1.05, 0.42), (0.70, 0.42)], w, h), (236, 228, 214))
    ell(d, da, (int(w * 0.72), int(h * 0.55), int(w * 1.05), int(h * 1.08)), (18, 110, 112))
    return im, a


def paint_diamonds(w, h, g):
    im, a, d, da = blank(w, h, (32, 36, 40))
    def dia(cx, cy, rx, ry, col):
        poly(d, da, [(cx, cy - ry), (cx + rx, cy), (cx, cy + ry), (cx - rx, cy)], col)
    dia(int(w * 0.22), int(h * 0.48), int(w * 0.28), int(h * 0.62), (232, 78, 86))
    dia(int(w * 0.52), int(h * 0.42), int(w * 0.30), int(h * 0.70), (20, 132, 138))
    dia(int(w * 0.78), int(h * 0.55), int(w * 0.32), int(h * 0.58), (236, 206, 150))
    dia(int(w * 0.48), int(h * 0.46), int(w * 0.08), int(h * 0.16), (246, 240, 228))
    return im, a


def paint_sun(w, h, g):
    im, a, d, da = blank(w, h, (196, 52, 28))
    cx, cy, r = int(w * 0.46), int(-h * 0.05), int(h * 0.95)
    ell(d, da, (cx - r, cy - r, cx + r, cy + r), (255, 206, 72))
    for i, t in enumerate(np.linspace(-0.15, 1.15, 9)):
        poly(d, da, [(cx + int((t - 0.5) * w * 0.9), int(h * 0.08)),
                     (cx + int((t - 0.42) * w * 0.9), int(h * 1.02)),
                     (cx + int((t - 0.58) * w * 0.9), int(h * 1.02))], (120, 22, 36) if i % 2 == 0 else (168, 36, 28))
    ell(d, da, (cx - int(r * 0.55), cy - int(r * 0.15), cx + int(r * 0.15), cy + int(r * 0.72)), (255, 176, 48))
    return im, a


def _parrot(d, da, w, h, ox, flip, body, wing, beak):
    """One bird big enough to read from the street. flip is 1 or -1. ox is the chest, as a fraction."""
    def X(px, py):
        return ((ox + flip * px) * w, py * h)
    poly(d, da, [X(*p) for p in ((0.00, 0.42), (0.16, 0.36), (0.22, 0.48), (0.14, 0.62), (0.00, 0.66), (-0.06, 0.52))], body)
    poly(d, da, [X(*p) for p in ((-0.02, 0.50), (-0.20, 0.40), (-0.24, 0.52), (-0.16, 0.62), (-0.04, 0.64))], wing)
    poly(d, da, [X(*p) for p in ((-0.16, 0.46), (-0.30, 0.34), (-0.28, 0.48), (-0.14, 0.54))], tuple(max(0, c - 28) for c in wing))
    poly(d, da, [X(*p) for p in ((0.02, 0.40), (0.18, 0.18), (0.28, 0.28), (0.16, 0.46), (0.04, 0.48))], wing)
    poly(d, da, [X(*p) for p in ((0.20, 0.34), (0.34, 0.30), (0.22, 0.42))], beak)
    head = X(0.18, 0.34)
    rr = int(0.055 * h)
    ell(d, da, (head[0] - rr, head[1] - rr, head[0] + rr, head[1] + rr), body)
    eye = X(0.20, 0.32)
    er = max(4, int(0.016 * h))
    ell(d, da, (eye[0] - er, eye[1] - er, eye[0] + er, eye[1] + er), (24, 20, 16))


def paint_parrots(w, h, g):
    im, a, d, da = blank(w, h, (232, 168, 48))
    poly(d, da, P([(0, 0.58), (1, 0.46), (1, 1), (0, 1)], w, h), (28, 108, 96))
    _parrot(d, da, w, h, 0.30, 1, (196, 48, 40), (18, 86, 104), (246, 208, 64))
    _parrot(d, da, w, h, 0.72, -1, (32, 44, 88), (214, 92, 36), (240, 196, 56))
    return im, a


def paint_heron(w, h, g):
    """Planes, not an icon: a long neck, a wing in two slabs, legs into a band of water."""
    im, a, d, da = blank(w, h, (176, 188, 186))
    ell(d, da, (int(-w * 0.08), int(-h * 0.25), int(w * 0.58), int(h * 0.70)), (214, 158, 58))
    poly(d, da, P([(0, 0.70), (1, 0.62), (1, 1), (0, 1)], w, h), (42, 72, 86))
    poly(d, da, P([(0.08, 0.58), (0.34, 0.50), (0.42, 0.66), (0.22, 0.76), (0.06, 0.68)], w, h), (52, 68, 82))
    poly(d, da, P([(0.04, 0.60), (0.00, 0.48), (0.10, 0.52), (0.16, 0.66)], w, h), (36, 50, 64))
    poly(d, da, P([(0.12, 0.54), (0.36, 0.40), (0.40, 0.56), (0.16, 0.64)], w, h), (30, 44, 56))
    poly(d, da, P([(0.16, 0.46), (0.34, 0.32), (0.30, 0.48), (0.14, 0.54)], w, h), (70, 86, 98))
    neck = [(0.36, 0.56), (0.44, 0.38), (0.56, 0.22), (0.68, 0.12)]
    left, right = [], []
    pts = [(p[0] * w, p[1] * h) for p in neck]
    for i, (x, y) in enumerate(pts):
        nxt = pts[min(i + 1, len(pts) - 1)]
        prv = pts[max(i - 1, 0)]
        dx, dy = nxt[0] - prv[0], nxt[1] - prv[1]
        L = (dx * dx + dy * dy) ** 0.5 or 1.0
        px, py = -dy / L, dx / L
        ww = h * 0.055 * (1.05 - 0.35 * i / max(1, len(pts) - 1))
        left.append((x + px * ww, y + py * ww))
        right.append((x - px * ww, y - py * ww))
    poly(d, da, left + right[::-1], (228, 230, 224))
    poly(d, da, P([(0.64, 0.06), (0.78, 0.04), (0.80, 0.16), (0.66, 0.18)], w, h), (232, 232, 226))
    poly(d, da, P([(0.76, 0.07), (0.98, 0.05), (0.97, 0.11), (0.76, 0.13)], w, h), (206, 102, 36))
    eye = (int(w * 0.70), int(h * 0.09))
    er = max(4, int(h * 0.018))
    ell(d, da, (eye[0] - er, eye[1] - er, eye[0] + er, eye[1] + er), (22, 18, 16))
    poly(d, da, P([(0.22, 0.74), (0.24, 0.74), (0.20, 0.96), (0.17, 0.96)], w, h), (48, 52, 56))
    poly(d, da, P([(0.32, 0.72), (0.34, 0.72), (0.38, 0.96), (0.35, 0.96)], w, h), (48, 52, 56))
    return im, a


def paint_flock(w, h, g):
    im, a, d, da = blank(w, h, (214, 122, 64))
    poly(d, da, P([(0, 0.62), (1, 0.50), (1, 1), (0, 1)], w, h), (36, 48, 82))
    cols = [(246, 236, 220), (24, 24, 28), (255, 206, 72), (246, 236, 220), (24, 24, 28)]
    for i in range(9):
        cx, cy = (0.06 + (i % 5) * 0.19 + (i // 5) * 0.08) * w, (0.16 + (i % 3) * 0.16) * h
        s = h * (0.22 + (i % 3) * 0.06)
        col = cols[i % 5]
        poly(d, da, [(cx - s * 1.15, cy), (cx - s * 0.05, cy - s * 0.42), (cx + s * 0.15, cy), (cx - s * 0.05, cy + s * 0.28)], col)
        poly(d, da, [(cx - s * 0.05, cy - s * 0.08), (cx + s * 1.2, cy - s * 0.38), (cx + s * 0.15, cy + s * 0.08)], col)
    return im, a


def paint_banana(w, h, g):
    im, a, d, da = blank(w, h, (232, 214, 170))
    cols = [(22, 92, 48), (48, 130, 62), (18, 64, 40), (86, 150, 54), (30, 78, 44)]
    angs = [-0.4, -0.1, 0.25, 0.55, 0.9, 1.2, -0.7, 0.05]
    for i, ang in enumerate(angs):
        blade(d, da, w * (0.15 + (i % 3) * 0.28), h * 1.05, -1.15 + ang * 0.15, h * (0.85 + (i % 3) * 0.15), w * 0.055, 0.25 - i * 0.02, cols[i % 5])
    return im, a


def paint_palm(w, h, g):
    im, a, d, da = blank(w, h, (222, 168, 92))
    poly(d, da, P([(0, 0.42), (1, 0.28), (1, 1), (0, 1)], w, h), (36, 92, 108))
    # trunk, then a fan that crosses the wall instead of sitting in one corner
    poly(d, da, P([(0.38, 0.55), (0.46, 0.52), (0.50, 1.02), (0.40, 1.02)], w, h), (92, 64, 36))
    cols = [(18, 72, 40), (32, 96, 48), (14, 52, 34), (64, 120, 52)]
    for i, ang in enumerate(np.linspace(-2.75, -0.30, 13)):
        blade(d, da, w * 0.44, h * 0.58, ang, h * (0.78 + (i % 4) * 0.08), w * 0.022, 0.20, cols[i % 4], n=11)
    return im, a


def paint_monstera(w, h, g):
    im, a, d, da = blank(w, h, (240, 228, 206))
    cols = [(16, 78, 52), (28, 110, 64), (12, 54, 40), (46, 128, 70)]
    centers = [(0.18, 0.35), (0.42, 0.55), (0.68, 0.30), (0.88, 0.62)]
    for i, (fx, fy) in enumerate(centers):
        cx, cy = fx * w, fy * h
        rw, rh = w * 0.22, h * 0.42
        pts = []
        for k in range(14):
            t = k / 14 * np.pi * 2
            rad = 1.0 - 0.28 * (k % 2)
            pts.append((cx + np.cos(t) * rw * rad, cy + np.sin(t) * rh * rad))
        poly(d, da, pts, cols[i])
        # splits: cuts of the ground colour, the way a real leaf is a hole not a drawn line
        for s in range(3):
            ang = -0.8 + s * 0.7
            poly(d, da, [(cx, cy), (cx + np.cos(ang) * rw, cy + np.sin(ang) * rh),
                         (cx + np.cos(ang + 0.18) * rw * 0.7, cy + np.sin(ang + 0.18) * rh * 0.7)], (240, 228, 206))
    return im, a


def _planes(d, da, w, h, ox, sc, parts):
    for pts, col in parts:
        poly(d, da, [(ox + px * sc * w, py * h) for px, py in pts], col)


def paint_face(w, h, g):
    im, a, d, da = blank(w, h, (48, 92, 108))
    poly(d, da, P([(0.55, -0.05), (1.05, 0.1), (1.05, 1.05), (0.62, 1.05)], w, h), (214, 78, 48))
    parts = [
        ([(0.06, -0.02), (0.52, -0.04), (0.58, 0.28), (0.46, 0.98), (0.10, 0.96), (0.02, 0.30)], (214, 126, 86)),
        ([(0.08, 0.02), (0.40, 0.00), (0.36, 0.28), (0.10, 0.32)], (236, 186, 140)),
        ([(0.30, 0.22), (0.54, 0.26), (0.48, 0.78), (0.28, 0.70)], (168, 78, 58)),
        ([(0.10, 0.30), (0.32, 0.26), (0.30, 0.72), (0.08, 0.66)], (232, 170, 128)),
        ([(0.22, 0.28), (0.36, 0.30), (0.34, 0.62), (0.24, 0.56)], (196, 140, 102)),
        ([(0.12, 0.32), (0.28, 0.30), (0.26, 0.44), (0.12, 0.46)], (64, 36, 32)),
        ([(0.16, 0.34), (0.24, 0.33), (0.23, 0.40), (0.15, 0.41)], (236, 220, 196)),
        ([(0.22, 0.66), (0.40, 0.64), (0.38, 0.74), (0.24, 0.76)], (168, 48, 52)),
        ([(0.18, 0.76), (0.44, 0.74), (0.40, 0.92), (0.16, 0.94)], (200, 120, 86)),
        ([(0.02, -0.05), (0.36, -0.06), (0.30, 0.22), (0.14, 0.18), (0.02, 0.08)], (36, 24, 22)),
    ]
    _planes(d, da, w, h, 0, 1.0, parts)
    return im, a


def paint_profile_fixed(w, h, g):
    im, a, d, da = blank(w, h, (232, 206, 160))
    poly(d, da, P([(-0.05, 0.1), (0.38, -0.05), (0.42, 1.05), (-0.05, 1.05)], w, h), (28, 48, 72))
    parts = [
        ([(0.40, 0.08), (0.78, 0.14), (0.86, 0.40), (0.70, 0.44), (0.82, 0.50), (0.68, 0.64), (0.74, 0.80), (0.46, 0.94), (0.38, 0.42)], (224, 146, 102)),
        ([(0.50, 0.16), (0.72, 0.18), (0.68, 0.36), (0.52, 0.34)], (240, 196, 154)),
        ([(0.44, 0.42), (0.68, 0.44), (0.64, 0.72), (0.42, 0.68)], (176, 96, 70)),
        ([(0.62, 0.30), (0.80, 0.38), (0.68, 0.50), (0.58, 0.42)], (92, 48, 42)),
        ([(0.66, 0.34), (0.74, 0.36), (0.72, 0.42), (0.64, 0.40)], (244, 232, 214)),
        ([(0.52, 0.60), (0.70, 0.62), (0.68, 0.70), (0.54, 0.68)], (150, 42, 48)),
        ([(0.38, 0.02), (0.66, 0.06), (0.56, 0.30), (0.36, 0.24)], (42, 28, 26)),
    ]
    _planes(d, da, w, h, 0, 1.0, parts)
    return im, a


def paint_heads(w, h, g):
    im, a, d, da = blank(w, h, (36, 34, 40))
    palettes = [
        [(214, 120, 78), (240, 190, 140), (150, 64, 52), (40, 24, 22)],
        [(80, 140, 150), (190, 214, 206), (36, 72, 82), (16, 28, 32)],
        [(196, 64, 58), (240, 180, 120), (110, 32, 36), (48, 16, 18)],
    ]
    for i, pal in enumerate(palettes):
        ox = (i + 0.02) / 3.0
        skin, light, shadow, hair = pal
        parts = [
            ([(ox, 0.02), (ox + 0.30, 0.0), (ox + 0.32, 0.96), (ox + 0.02, 0.98)], skin),
            ([(ox + 0.04, 0.08), (ox + 0.22, 0.06), (ox + 0.20, 0.32), (ox + 0.05, 0.34)], light),
            ([(ox + 0.16, 0.28), (ox + 0.30, 0.32), (ox + 0.28, 0.78), (ox + 0.14, 0.70)], shadow),
            ([(ox + 0.06, 0.36), (ox + 0.16, 0.34), (ox + 0.15, 0.46), (ox + 0.05, 0.48)], hair),
            ([(ox + 0.10, 0.66), (ox + 0.22, 0.64), (ox + 0.20, 0.74), (ox + 0.11, 0.76)], (180, 50, 56)),
            ([(ox, -0.04), (ox + 0.24, -0.02), (ox + 0.18, 0.22), (ox, 0.16)], hair),
        ]
        _planes(d, da, w, h, 0, 1.0, parts)
    return im, a


def paint_bands(w, h, g):
    yy = np.linspace(0, 1, h)[:, None]
    xx = np.linspace(0, 1, w)[None, :]
    field = yy * 7.5 + 0.18 * np.sin(xx * 9.0) + 0.08 * np.sin(xx * 21.0 + 1.2)
    band = np.floor(field).astype(int) % 4
    cols = np.array([[28, 42, 82], [36, 92, 128], [214, 168, 96], [232, 220, 196]], np.uint8)
    rgb = cols[band]
    # a broken foam line on one band, painted not drawn with a ruler
    foam = (np.abs(field - 3.0) < 0.08) & (np.sin(xx * 40.0) > 0)
    rgb = np.where(foam[..., None], np.array([246, 242, 230], np.uint8), rgb)
    im = Image.fromarray(rgb, "RGB")
    a = Image.new("L", (w, h), 255)
    return im, a


def paint_curl(w, h, g):
    im, a, d, da = blank(w, h, (24, 48, 78))
    cols = [(36, 110, 140), (64, 150, 160), (196, 210, 200), (232, 228, 214)]
    for i, rad in enumerate((0.95, 0.72, 0.50, 0.30)):
        box = [int(w * (0.15 - rad * 0.15)), int(h * (0.85 - rad)), int(w * (0.15 + rad * 1.3)), int(h * (0.85 + rad * 0.15))]
        both(d, da, lambda dr, c, box=box: dr.pieslice(box, 200, 400, fill=c), cols[i])
    d.arc([int(w * 0.02), int(h * 0.05), int(w * 0.9), int(h * 1.1)], 210, 390, fill=(246, 244, 236), width=max(4, h // 28))
    da.arc([int(w * 0.02), int(h * 0.05), int(w * 0.9), int(h * 1.1)], 210, 390, fill=255, width=max(4, h // 28))
    return im, a


def paint_opbend(w, h, g):
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    # period about 0.45 m: stripes a person can count, not a noise field
    field = xx * (w / LONG) * 24 / 0.45 + 0.55 * np.sin(yy * 6.0) + 0.35 * np.sin(xx * 8.0 + yy * 3.0)
    on = np.sin(field * np.pi * 2) > 0
    rgb = np.where(on[..., None], np.array([246, 236, 214], np.uint8), np.array([18, 18, 22], np.uint8))
    # one disc breaks the pattern so it is a picture, not a swatch
    cy, cx = int(h * 0.45), int(w * 0.62)
    Y, X = np.ogrid[:h, :w]
    disc = (X - cx) ** 2 / (w * 0.12) ** 2 + (Y - cy) ** 2 / (h * 0.28) ** 2 < 1
    rgb = np.where(disc[..., None], np.array([214, 64, 48], np.uint8), rgb)
    return Image.fromarray(rgb, "RGB"), Image.new("L", (w, h), 255)


def paint_opdiamond(w, h, g):
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    cx = 0.42 + 0.08 * np.sin(yy * 5)
    cy = 0.5
    man = np.abs(xx - cx) * 1.6 + np.abs(yy - cy)
    on = np.sin(man * 28.0) > 0
    rgb = np.where(on[..., None], np.array([245, 196, 62], np.uint8), np.array([20, 72, 92], np.uint8))
    return Image.fromarray(rgb, "RGB"), Image.new("L", (w, h), 255)


def _river(d, da, w, h, x, width, col, g, wobble=0.012, y0=0.0, y1=1.0):
    """x and width are fractions of the wall. An earlier version added pixels to a fraction, so the pour left the picture."""
    pts_l, pts_r = [], []
    steps = 26
    xx = x
    for i in range(steps + 1):
        t = i / steps
        xx += float(g.uniform(-wobble, wobble))
        ww = width * (0.55 + 0.7 * np.sin(t * np.pi) + float(g.uniform(-0.06, 0.06)))
        y = (y0 + (y1 - y0) * t) * h
        pts_l.append(((xx - ww) * w, y))
        pts_r.append(((xx + ww) * w, y))
    poly(d, da, pts_l + pts_r[::-1], col)


def paint_pours(w, h, g):
    im, a, d, da = blank(w, h, (236, 228, 214))
    cols = [(196, 48, 42), (24, 86, 112), (240, 176, 48), (28, 28, 32), (48, 130, 96)]
    xs = [0.10, 0.28, 0.48, 0.66, 0.84]
    for x, col in zip(xs, cols):
        _river(d, da, w, h, x, 0.055, col, g, wobble=0.008, y0=-0.02, y1=1.02)
    return im, a


def paint_dripfield(w, h, g):
    im, a, d, da = blank(w, h, (16, 16, 18))
    poly(d, da, P([(0, 0), (1, 0), (1, 0.16), (0, 0.20)], w, h), (244, 240, 230))
    for i in range(14):
        x = (i + 0.45) / 14 + float(g.uniform(-0.015, 0.015))
        col = (244, 240, 230) if i % 4 else (196, 40, 36)
        _river(d, da, w, h, x, float(g.uniform(0.010, 0.026)), col, g, wobble=0.004, y0=0.10, y1=float(g.uniform(0.38, 1.02)))
    return im, a


def _glyph(text, font_key, px, fill, stroke, sw):
    f = ImageFont.truetype(FONT[font_key], px)
    tmp = Image.new("L", (8, 8), 0)
    b = ImageDraw.Draw(tmp).textbbox((0, 0), text, font=f, stroke_width=sw)
    im = Image.new("L", (b[2] - b[0] + 8, b[3] - b[1] + 8), 0)
    dr = ImageDraw.Draw(im)
    dr.text((4 - b[0], 4 - b[1]), text, fill=255, font=f, stroke_width=sw, stroke_fill=255)
    return im


def _lay_word(im, a, word, font_key, frac, yf, col, g, stroke_frac=0.0):
    """Letters warped and rough: a wall, not a sign cut on a plotter."""
    w, h = im.size
    px = int(h * frac)
    sw = int(px * stroke_frac)
    gly = _glyph(word, font_key, px, 255, 255, sw)
    arr = np.asarray(gly, np.float32) / 255.0
    ys, xs = np.mgrid[0:arr.shape[0], 0:arr.shape[1]].astype(np.float32)
    xs2 = xs + np.sin(ys / 18.0 + float(g.uniform(0, 3))) * px * 0.035
    ys2 = ys + np.sin(xs / 28.0) * px * 0.02
    # sample
    x0 = np.clip(xs2, 0, arr.shape[1] - 1)
    y0 = np.clip(ys2, 0, arr.shape[0] - 1)
    warped = arr[y0.astype(int), x0.astype(int)]
    # a second pass shifted down, the way a spray pass misses the first
    miss = np.roll(np.roll(warped, int(px * 0.04), 0), int(px * 0.02), 1)
    rough = warped * (0.55 + 0.45 * (g.random(warped.shape) > 0.18))
    gw, gh = warped.shape[1], warped.shape[0]
    scale = min((w * 0.92) / gw, (h * 0.78) / gh)
    nw, nh = max(1, int(gw * scale)), max(1, int(gh * scale))
    pic = Image.fromarray((np.clip(rough, 0, 1) * 255).astype(np.uint8), "L").resize((nw, nh), Image.BILINEAR)
    mis = Image.fromarray((np.clip(miss, 0, 1) * 255).astype(np.uint8), "L").resize((nw, nh), Image.BILINEAR)
    ox, oy = (w - nw) // 2, int(h * yf - nh / 2)
    shadow = Image.new("RGB", im.size, (0, 0, 0))
    sm = Image.new("L", im.size, 0)
    # misregistered under-layer in a darker colour
    under = tuple(max(0, c // 3) for c in col)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    solid = Image.new("RGBA", (nw, nh), under + (255,))
    solid.putalpha(mis)
    layer.paste(solid, (ox + int(px * 0.03), oy + int(px * 0.04)), mis)
    top = Image.new("RGBA", (nw, nh), col + (255,))
    top.putalpha(pic)
    layer.alpha_composite(Image.new("RGBA", im.size, (0, 0, 0, 0)))
    base = im.convert("RGBA")
    plate = Image.new("RGBA", im.size, (0, 0, 0, 0))
    plate.paste(solid, (ox + nw // 40, oy + nh // 30), mis)
    plate.paste(top, (ox, oy), pic)
    out = Image.alpha_composite(base, plate)
    am = a.copy()
    da = ImageDraw.Draw(am)
    # alpha follows the letters plus a soft spray halo
    halo = pic.filter(ImageFilter.GaussianBlur(max(1, px // 30)))
    aa = Image.new("L", im.size, 0)
    aa.paste(halo, (ox, oy))
    aa = Image.fromarray(np.maximum(np.asarray(a), np.asarray(aa)))
    return out.convert("RGB"), aa


def paint_bruma(w, h, g):
    im, a = blank(w, h, (20, 64, 92))[:2]
    im, a = _lay_word(im, a, "BRUMA", "italic", 0.72, 0.50, (245, 214, 96), g)
    return im, a


def paint_solara(w, h, g):
    im, a = blank(w, h, (214, 78, 48))[:2]
    im, a = _lay_word(im, a, "SOLARA", "bold", 0.42, 0.50, (246, 236, 214), g, 0.04)
    return im, a


def paint_kaya(w, h, g):
    im, a = blank(w, h, (236, 214, 160))[:2]
    im, a = _lay_word(im, a, "KAYA", "sans", 0.40, 0.36, (28, 48, 78), g)
    im, a = _lay_word(im, a, "NOVA", "italic", 0.34, 0.70, (176, 42, 40), g)
    return im, a


def _grad(h, w, cx, cy, rx, ry, col, power=1.4):
    yy = (np.linspace(0, 1, h) - cy)[:, None] / ry
    xx = (np.linspace(0, 1, w) - cx)[None, :] / rx
    t = np.clip(1.0 - (xx * xx + yy * yy) ** 0.5, 0, 1) ** power
    return t[..., None] * np.array(col, np.float32)


def paint_spraysun(w, h, g):
    acc = np.zeros((h, w, 3), np.float32)
    acc += _grad(h, w, 0.55, 0.45, 0.55, 0.7, (255, 150, 40), 1.1)
    acc += _grad(h, w, 0.30, 0.40, 0.28, 0.45, (255, 220, 80), 1.6)
    acc += _grad(h, w, 0.75, 0.6, 0.4, 0.5, (180, 30, 48), 1.3) * 0.85
    rgb = np.clip(acc, 0, 255)
    # a hard bar cut through the fade, the stencil over the spray
    rgb[:, int(w * 0.08):int(w * 0.14)] = (24, 22, 28)
    rgb[int(h * 0.62):int(h * 0.74), int(w * 0.2):] = (246, 236, 214)
    im = Image.fromarray(rgb.astype(np.uint8), "RGB")
    a = Image.new("L", (w, h), 255)
    return im, a


def paint_sprayorbs(w, h, g):
    base = np.ones((h, w, 3), np.float32) * np.array([32, 34, 48], np.float32)
    base += _grad(h, w, 0.28, 0.4, 0.32, 0.42, (240, 96, 64))
    base += _grad(h, w, 0.62, 0.55, 0.36, 0.48, (64, 160, 170))
    base += _grad(h, w, 0.48, 0.25, 0.2, 0.3, (245, 200, 80)) * 0.8
    rgb = np.clip(base, 0, 255)
    # figure is a gap, not a drawing: the dark ground shows through a body-shaped hole
    Y, X = np.ogrid[:h, :w]
    body = ((X - w * 0.48) / (w * 0.11)) ** 2 + ((Y - h * 0.60) / (h * 0.26)) ** 2 < 1
    head = ((X - w * 0.48) / (w * 0.055)) ** 2 + ((Y - h * 0.30) / (h * 0.11)) ** 2 < 1
    arm_l = ((X - w * 0.34) / (w * 0.08)) ** 2 + ((Y - h * 0.50) / (h * 0.06)) ** 2 < 1
    arm_r = ((X - w * 0.62) / (w * 0.08)) ** 2 + ((Y - h * 0.50) / (h * 0.06)) ** 2 < 1
    rgb[body | head | arm_l | arm_r] = (18, 16, 22)
    return Image.fromarray(rgb.astype(np.uint8), "RGB"), Image.new("L", (w, h), 255)


def paint_stenbird(w, h, g):
    """The bird is a hole in the yellow field. The spray sits in a ring around the cut."""
    im, a, d, da = blank(w, h, (210, 86, 48))
    ell(d, da, (int(w * 0.06), int(-h * 0.05), int(w * 0.94), int(h * 0.95)), (245, 206, 84))
    bird = Image.new("L", (w, h), 0)
    bd = ImageDraw.Draw(bird)
    ox, oy = w * 0.28, h * 0.12

    def X(px, py):
        return (ox + px * w * 0.70, oy + py * h * 0.82)
    # one silhouette: a cut that falls into separate shards does not read as a bird
    bd.polygon([X(*p) for p in (
        (-0.02, 0.62), (0.08, 0.50), (0.22, 0.44), (0.34, 0.18), (0.46, 0.36),
        (0.52, 0.26), (0.62, 0.16), (0.86, 0.12), (0.62, 0.24), (0.50, 0.40),
        (0.36, 0.62), (0.16, 0.70), (0.00, 0.66),
    )], fill=255)
    m = np.asarray(bird, np.float32) / 255.0
    soft = gaussian_filter(m, max(1.0, h / 70.0))
    al = np.asarray(a, np.float32) * (1.0 - np.clip(m * 1.3, 0, 1)) + 220 * np.clip(soft - m, 0, 1)
    return im, Image.fromarray(np.clip(al, 0, 255).astype(np.uint8), "L")


def paint_stenarch(w, h, g):
    """Gold arch bands on a teal field. The opening is a hole, so the plaster shows; the band stays paint."""
    im, a, d, da = blank(w, h, (28, 86, 96))
    band = Image.new("L", (w, h), 0)
    void = Image.new("L", (w, h), 0)
    bd, vd = ImageDraw.Draw(band), ImageDraw.Draw(void)
    n = 5
    for i in range(n):
        cx = int((i + 0.5) / n * w)
        rw, rh = int(w / n * 0.42), int(h * 0.62)
        bd.pieslice((cx - rw, int(h * 0.18), cx + rw, int(h * 0.18) + rh * 2), 180, 360, fill=255)
        bd.rectangle((cx - rw, int(h * 0.18) + rh, cx + rw, int(h * 0.98)), fill=255)
        ir = int(rw * 0.62)
        vd.pieslice((cx - ir, int(h * 0.32), cx + ir, int(h * 0.32) + int(rh * 1.2)), 180, 360, fill=255)
        vd.rectangle((cx - ir, int(h * 0.32) + int(rh * 0.6), cx + ir, int(h * 0.98)), fill=255)
    b = np.clip(np.asarray(band, np.float32) / 255.0 - np.asarray(void, np.float32) / 255.0, 0, 1)
    v = np.asarray(void, np.float32) / 255.0
    rgb = np.where((b > 0.5)[..., None], np.array([236, 196, 120], np.float32), np.asarray(im, np.float32))
    al = np.where(v > 0.5, 0, 255).astype(np.uint8)   # wear() puts the overspray on this cut
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB"), Image.fromarray(al, "L")


HANDS = {
    "coral": paint_coral, "parrots": paint_parrots, "heron": paint_heron, "palm": paint_palm,
    "monstera": paint_monstera, "curl": paint_curl, "opbend": paint_opbend, "opdiamond": paint_opdiamond,
}


def load_src(name, w, h):
    """Cover-crop a stored painting. Do not stretch it."""
    im = Image.open(os.path.join(SRC, name + ".jpg")).convert("RGB")
    sw, sh = im.size
    scale = max(w / float(sw), h / float(sh))
    im = im.resize((max(w, int(round(sw * scale))), max(h, int(round(sh * scale)))), Image.LANCZOS)
    left = max(0, (im.width - w) // 2)
    top = max(0, (im.height - h) // 2)
    im = im.crop((left, top, left + w, top + h))
    if im.size != (w, h):
        im = im.resize((w, h), Image.LANCZOS)
    return im, Image.new("L", (w, h), 255)


def paint_wild(word, w, h, g):
    """Throw-up on the painted ground. Two crops so the two words do not share a patch."""
    bg = os.path.join(SRC, "letter_ground.jpg")
    if word == "BRUMA":
        cols, crop = [(20, 24, 36), (245, 206, 48), (120, 28, 24)], 0.08
    else:
        cols, crop = [(16, 28, 32), (244, 236, 220), (16, 72, 78)], 0.58
    rgba = spray.wild_array(word, w, h, g, cols, bg, crop)
    return Image.fromarray(rgba[..., :3], "RGB"), Image.fromarray(rgba[..., 3], "L")


def wear(im, a, g, mw, mh, fade):
    """What a year of sun, a roller and shoes do. The plaster joints stay thin so the wall can show through."""
    w, h = im.size
    rgb = np.asarray(im, np.float32)
    al = np.asarray(a, np.float32)
    ppm = w / mw if mw >= mh else h / mh
    n = fbm(g, h, w, (max(8, h // 6), max(4, h // 14), 3))
    yy = np.linspace(0, mh, h, dtype=np.float32)[:, None]
    xx = np.linspace(0, mw, w, dtype=np.float32)[None, :]
    # roller: a few percent, the period of a real sleeve, not a stripe pattern
    rgb *= (1.0 + 0.045 * np.sin(yy / 0.42 * np.pi * 2 + float(g.uniform(0, 6))))[..., None]
    # sun lifts the top toward a warm grey; the foot is left for scuffs
    lift = fade * (0.25 + 0.75 * (1.0 - yy / mh)) * (0.65 + 0.35 * n)
    grey = np.array([168, 156, 138], np.float32)
    rgb = rgb * (1 - lift[..., None]) + grey * lift[..., None]
    # paint stays put. It opens on the panel joints, and only where a slow crest of the
    # plaster crosses a joint. A per-pixel noise gate looked like a filter, so it is gone.
    relief = fbm(g, h, w, (max(h * 0.55, 8), max(w * 0.35, 8)))
    vjoint = np.exp(-((xx % 6.2 - 3.1) ** 2) / (0.020 ** 2))
    hjoint = np.exp(-((yy % 3.3 - 1.65) ** 2) / (0.016 ** 2))
    mortar = np.clip(vjoint + hjoint, 0, 1)
    crest = np.clip((relief - 0.80) / 0.14, 0, 1)
    flake = crest * np.clip(mortar * 6.0, 0, 1)
    al *= 1.0 - np.clip(0.82 * mortar + 0.55 * flake, 0, 0.92)
    rgb = rgb * (1 - 0.22 * mortar[..., None]) + np.array([150, 142, 128], np.float32) * (0.22 * mortar[..., None])
    # a few long shoe streaks at the foot, broken along their length, not salt
    sc = np.zeros((h, w), np.float32)
    for _s in range(int(g.integers(2, 5))):
        y0 = float(g.uniform(0.04, 0.55))
        thick = float(g.uniform(0.012, 0.028))
        band = np.exp(-((yy - y0) ** 2) / (thick ** 2))
        gap = (np.sin(xx * float(g.uniform(1.4, 4.0)) + float(g.uniform(0, 6))) > -0.15).astype(np.float32)
        sc = np.maximum(sc, (band * gap * float(g.uniform(0.25, 0.55))).astype(np.float32))
    al *= 1.0 - sc
    rgb *= 1.0 - 0.28 * sc[..., None]
    # a later roll: same picture, a little flatter and off-colour, feathered so it is not a stuck-on rectangle
    if g.random() < 0.85:
        pw, ph = int(g.uniform(0.9, 2.4) * ppm), int(g.uniform(0.55, 1.5) * ppm)
        px0, py0 = int(g.uniform(0.08, 0.65) * w), int(g.uniform(0.12, 0.55) * h)
        ph, pw = min(ph, h - py0), min(pw, w - px0)
        if ph > 6 and pw > 6:
            patch = rgb[py0:py0 + ph, px0:px0 + pw]
            flat = np.clip(patch.mean(axis=(0, 1)) + g.uniform(-14, 14, 3), 0, 255)
            fx = np.linspace(-1, 1, pw)[None, :]
            fy = np.linspace(-1, 1, ph)[:, None]
            feather = np.clip(1.0 - np.maximum(np.abs(fx), np.abs(fy)) ** 2, 0, 1)[..., None]
            rgb[py0:py0 + ph, px0:px0 + pw] = patch * (1 - 0.28 * feather) + flat * (0.28 * feather)
    # drips off a few places the paint is heavy
    ys, xs = np.where(al > 200)
    if len(xs) > 30:
        for i in g.choice(len(xs), size=14, replace=False):
            x, y = int(xs[i]), int(ys[i])
            col = tuple(int(c) for c in rgb[min(y, h - 1), min(x, w - 1)])
            length = int(g.uniform(0.12, 0.7) * ppm)
            width = max(1, int(g.uniform(0.01, 0.03) * ppm))
            yy2, xx2 = y, x
            pts = []
            step = max(width, 1)
            for _s in range(0, length, step):
                xx2 = int(np.clip(xx2 + int(g.integers(-1, 2)), 0, w - 1))
                yy2 = min(h - 1, yy2 + step)
                pts.append((xx2, yy2))
            if len(pts) > 1:
                # paint the run into the array; a slice that runs off the edge must be clipped or the colour will not broadcast
                for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                    nstep = max(abs(x2 - x1), abs(y2 - y1), 1)
                    for t in range(nstep + 1):
                        qx = int(x1 + (x2 - x1) * t / nstep)
                        qy = int(y1 + (y2 - y1) * t / nstep)
                        x1b, y1b = min(w, qx + width), min(h, qy + width)
                        if x1b > qx and y1b > qy:
                            rgb[qy:y1b, qx:x1b] = col
                            al[qy:y1b, qx:x1b] = 255
    # overspray: a soft ring past the hard edge, speckled the way a can throws
    soft = gaussian_filter(al, max(0.8, ppm * 0.035))
    ring = np.clip(soft / 255.0 * 1.3, 0, 1) * (al < 180)
    speck = g.random((h, w)) < 0.45
    al = np.clip(al + ring * speck * 160, 0, 255)
    # feather the outer centimetres so the quad dies into the wall
    edge = np.minimum(np.minimum(xx, mw - xx), np.minimum(yy, mh - yy))
    al *= np.clip(edge / 0.08, 0, 1)
    rgb = np.clip(rgb, 0, 255)
    return np.dstack([rgb, al]).astype(np.uint8)


def render_one(spec):
    i, mw, mh, kinds, night, fade, hand = spec
    w, h = px_of(mw, mh)
    g = rng("mural", i)
    if hand.startswith("src:"):
        im, a = load_src(hand.split(":", 1)[1], w, h)
    elif hand.startswith("wild:"):
        im, a = paint_wild(hand.split(":", 1)[1], w, h, g)
    else:
        im, a = HANDS[hand](w, h, g)
    return wear(im, a, g, mw, mh, fade)


# ---------------------------------------------------------------- small sheet
def tag_piece(word, g):
    """Thin spray, pressure from the speed of the hand. Not a font."""
    return spray.tag_array(word, g, 420, 200)


_PASTE_SRC = ["face_warm", "hibiscus", "reef", "macaw", "koi", "market", "jaguar", "dancer", "humming", "octopus"]


def paste_piece(word, g, k):
    """A torn crop of a real painting. The word is sprayed, same model as the tags."""
    w, h = 220, 300
    im, _ = load_src(_PASTE_SRC[k % len(_PASTE_SRC)], w + 48, h + 48)
    arr = np.asarray(im)
    y0, x0 = int(g.integers(0, 48)), int(g.integers(0, 48))
    base = arr[y0:y0 + h, x0:x0 + w].astype(np.float32)
    tag = spray.tag_array(word, g, w=w, h=64).astype(np.float32)
    a = tag[..., 3:4] / 255.0
    y1 = h - 90
    base[y1:y1 + 64] = base[y1:y1 + 64] * (1 - a) + tag[..., :3] * a
    out = np.zeros((h, w, 4), np.uint8)
    out[..., :3] = np.clip(base, 0, 255).astype(np.uint8)
    yy, xx = np.mgrid[0:h, 0:w]
    edge = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy))
    tear = 6 + 5 * np.sin(yy * 0.4 + k) * (xx < 12) + 4 * np.sin(xx * 0.3) * (yy > h - 14)
    out[..., 3] = np.where(edge < tear, 0, 255).astype(np.uint8)
    crease = (0.92 + 0.08 * np.sin(yy / 7.0)).astype(np.float32)
    out[..., :3] = np.clip(out[..., :3] * crease[..., None], 0, 255).astype(np.uint8)
    return out


def shutter_piece(g, k):
    """A painted roller. Ribs match the metal shader (one slat every 0.11 m) so the picture and the mesh agree."""
    mw, mh = 3.2, 3.0
    ppm = 110
    w, h = int(mw * ppm), int(mh * ppm)
    im, _ = load_src("shutter_%d" % k, w, h)
    rgb = np.asarray(im, np.float32)
    yy = np.arange(h, dtype=np.float32)[:, None] / ppm
    rib = 0.78 + 0.22 * np.cos(yy / 0.11 * np.pi * 2)
    rgb *= rib[..., None]
    rgb[: int(0.12 * ppm)] *= 0.72
    al = np.full((h, w), 255, np.uint8)
    al[-int(0.18 * ppm):] = (al[-int(0.18 * ppm):] * 0.55).astype(np.uint8)
    return np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), al])


def door_piece(g, k):
    """A painted leaf. The handle is the only thing added, so it still reads as a door."""
    mw, mh = 1.05, 2.2
    ppm = 150
    w, h = int(round(mw * ppm)), int(round(mh * ppm))
    im, _ = load_src("door_%d" % k, w, h)
    dr = ImageDraw.Draw(im)
    hx, hy = int(w * 0.78), int(h * 0.52)
    dr.ellipse((hx, hy, hx + int(w * 0.12), hy + int(h * 0.045)), fill=(24, 20, 16))
    arr = np.array(im.convert("RGBA"))
    sc = np.linspace(1, 0.62, h) ** 1.4
    arr[:, :, :3] = np.clip(arr[:, :, :3] * (0.90 + 0.10 * sc)[:, None, None], 0, 255)
    arr[-int(0.16 * h):, :, 3] = (arr[-int(0.16 * h):, :, 3] * 0.5).astype(np.uint8)
    return arr


def build_small(g):
    pieces = []
    for i, word in enumerate(TAGS):
        pieces.append(("tag_%s" % word.lower(), "tag", (2.1, 0.95), 0.0, tag_piece(word, rng("tag", word))))
    for i, word in enumerate(PASTE_WORDS):
        pieces.append(("paste_%s" % word.lower(), "paste", (0.75, 1.05), 0.0, paste_piece(word, rng("paste", word), i)))
    for i in range(8):
        pieces.append(("shutter_%d" % i, "shutter", (3.2, 3.0), 1.5 if i % 2 == 0 else 0.0, shutter_piece(rng("shutter", i), i)))
    for i in range(10):
        pieces.append(("door_%d" % i, "door", (1.05, 2.2), 0.0, door_piece(rng("door", i), i)))
    return pieces


# ---------------------------------------------------------------- atlas
def extrude(arr, pad=8):
    """Edge colour repeated into the gutter so a mipmap does not pick up the neighbour."""
    return np.pad(arr, ((pad, pad), (pad, pad), (0, 0)), mode="edge")


def pack(images):
    """Wide murals in height order, two to a row. Small pieces fill the gap beside a short mural and the rows under them.

    An empty half-row would push BC7 plus mipmaps over 60 MB. UV is top-left origin, v down, as the sign sheet.
    Stored as u0, v_top, u1, v_bottom with v_top < v_bottom.
    """
    pad = 8
    W = ATLAS_W
    big, little = [], []
    for meta, rgba in images:
        (big if rgba.shape[1] >= 1000 else little).append((meta, rgba))
    big.sort(key=lambda t: (-t[1].shape[0], t[0]["id"]))
    little.sort(key=lambda t: (-t[1].shape[0], t[0]["id"]))
    placed, free = [], []
    y, i = 0, 0
    while i < len(big):
        x, row = 0, []
        while i < len(big):
            meta, rgba = big[i]
            pw, ph = rgba.shape[1] + 2 * pad, rgba.shape[0] + 2 * pad
            if x and x + pw > W:
                break
            row.append((meta, rgba, x, pw, ph))
            x += pw
            i += 1
        rh = max(t[4] for t in row)
        for meta, rgba, px, pw, ph in row:
            placed.append((meta, rgba, px, y))
            if rh - ph >= 24:
                free.append([px, y + ph, pw, rh - ph])
        if W - x >= 24:
            free.append([x, y, W - x, rh])
        y += rh

    def take(pw, ph):
        for r in free:
            if r[2] >= pw and r[3] >= ph:
                px, py, rw, rh = r
                r[:] = [px + pw, py, rw - pw, rh]          # beside the piece, full leftover height
                if rh - ph >= 8:
                    free.append([px, py + ph, pw, rh - ph])
                return px, py
        return None

    for meta, rgba in little:
        pw, ph = rgba.shape[1] + 2 * pad, rgba.shape[0] + 2 * pad
        hit = take(pw, ph)
        if hit is None:
            placed.append((meta, rgba, 0, y))
            if W - pw >= 24:
                free.append([pw, y, W - pw, ph])
            y += ph
        else:
            placed.append((meta, rgba, hit[0], hit[1]))
    H2 = (max(y, 4) + 3) // 4 * 4                         # BC7 blocks
    atlas = np.zeros((H2, W, 4), np.uint8)
    out = []
    for meta, rgba, px, py in placed:
        sp = extrude(rgba, pad)
        ph, pw = sp.shape[0], sp.shape[1]
        atlas[py:py + ph, px:px + pw] = sp
        out.append({**meta, "uv": [round((px + pad) / W, 6), round((py + pad) / H2, 6),
                                    round((px + pw - pad) / W, 6), round((py + ph - pad) / H2, 6)]})
    return atlas, out


def memory_mb(shape):
    return shape[0] * shape[1] * (4 / 3) / 1048576


# ---------------------------------------------------------------- placement
def route():
    """Lane centre, worldgen axes (x east, y north), from km 17 to 19.5 only."""
    if getattr(route, "c", None) is None:
        line = json.load(open(PATH))["line"]
        i0, i1 = int(KM0 * 1000 / 5), int(KM1 * 1000 / 5) + 1
        idx = np.arange(i0, min(i1, len(line)))
        route.c = np.array([(line[i][0], -line[i][2]) for i in idx], np.float32)
        route.km = idx * 5 / 1000.0
    return route.c, route.km


def seen_index():
    if getattr(seen_index, "d", None) is None:
        seen_index.d = json.load(open(SEEN))["houses"] if os.path.exists(SEEN) else {}
    return seen_index.d


def overlap(a, b, pad=0.0):
    return a[0] < b[2] + pad and a[2] > b[0] - pad and a[1] < b[3] + pad and a[3] > b[1] - pad


def hits_any(rect, boxes, pad=0.0):
    return any(overlap(rect, b, pad) for b in boxes)


def largest_free(L, top, obstacles, margin=0.12):
    """Biggest empty rectangle on the wall. Windows are obstacles, so the paint cannot cross them."""
    step = 0.25
    x0, y0 = margin, margin
    nx = max(1, int((L - 2 * margin) / step))
    ny = max(1, int((top - 2 * margin) / step))
    occ = np.zeros((ny, nx), np.uint8)
    for a, b, c, d in obstacles:
        ix0, ix1 = int((a - x0) / step), int(np.ceil((b - x0) / step))
        iy0, iy1 = int((c - y0) / step), int(np.ceil((d - y0) / step))
        occ[max(0, iy0):min(ny, iy1), max(0, ix0):min(nx, ix1)] = 1
    best = (0, x0, y0, x0, y0)
    height = np.zeros(nx, np.int32)
    for y in range(ny):
        height = np.where(occ[y] == 0, height + 1, 0)
        stack = []
        ext = list(height) + [0]
        for i, hv in enumerate(ext):
            while stack and ext[stack[-1]] > hv:
                hh = ext[stack.pop()]
                left = stack[-1] + 1 if stack else 0
                if hh * (i - left) > best[0]:
                    best = (hh * (i - left), x0 + left * step, y0 + (y + 1 - hh) * step, x0 + i * step, y0 + (y + 1) * step)
            stack.append(i)
    return best[1:]


def place(walls, table, seed=SEED):
    """Which camera-side wall gets which mural. Long blank walls first. Stable for a seed.

    A wall qualifies when it faces the lane between km 17 and 19.5, the chase camera has seen
    that side, and it stands within 30 m. The mural is the largest design that fits the biggest
    rectangle that does not touch a window. Tags may sit on the paint; shutters and doors may not.
    """
    g = rng("place", seed)
    ranked = []
    for w in walls:
        if not w.get("seen") or w.get("face", 0) < 0.4 or w.get("dist", 99) > 30:
            continue
        if w.get("km", 0) < KM0 or w.get("km", 99) > KM1:
            continue
        obs = [(a - 0.12, b + 0.12, c - 0.12, d + 0.12) for a, b, c, d in w.get("windows") or []]
        rect = largest_free(w["L"], w["top"], obs)
        area = max(0.0, rect[2] - rect[0]) * max(0.0, rect[3] - rect[1])
        ranked.append((area, w, rect, obs))
    ranked.sort(key=lambda t: (-t[0], t[1]["id"], t[1]["k"]))
    unused = list(table)
    plan = {}
    order = list(range(len(ranked)))
    for area, w, rect, obs in ranked:
        rw, rh = rect[2] - rect[0], rect[3] - rect[1]
        fits = [m for m in unused if m["m"][0] <= rw + 0.05 and m["m"][1] <= rh + 0.05 and w["kind"] in m["kinds"]]
        hit = {"mural": None, "rect": None, "uv": None, "night": 0.0, "small": []}
        if fits:
            fits.sort(key=lambda m: -m["m"][0] * m["m"][1])
            m = fits[int(g.integers(0, min(3, len(fits))))]
            unused.remove(m)
            mw, mh = m["m"]
            # sit it in the free rectangle, a little off centre so it is not a stamp
            slack_x, slack_y = max(0.0, rw - mw), max(0.0, rh - mh)
            jx = float(g.uniform(0.15, 0.85)) * slack_x if slack_x > 0.2 else slack_x / 2
            jy = float(g.uniform(0.25, 0.85)) * slack_y if slack_y > 0.2 else slack_y / 2
            u0, v0 = rect[0] + jx, rect[1] + jy
            hit.update(mural=m["id"], rect=(round(u0, 3), round(v0, 3), round(u0 + mw, 3), round(v0 + mh, 3)), uv=m["uv"], night=m["night"])
        plan[(w["id"], w["k"])] = hit
        w["_obs"] = obs
        w["_hit"] = hit
    # small work, after the murals exist, so a door is not painted over a window or across a mural
    small = [m for m in table if m.get("piece")]
    by = {}
    for m in small:
        by.setdefault(m["piece"], []).append(m)
    for area, w, rect, obs in ranked:
        hit = w["_hit"]
        taken = list(w.get("windows") or [])
        if hit["rect"]:
            taken.append(hit["rect"])          # shutter and door stay off the mural; tags are allowed on it
        g2 = rng("small", w["id"], w["k"])
        if w["L"] > 7 and w["top"] > 3.6 and w["kind"] in ("warehouse", "blank") and g2.random() < 0.8 and by.get("shutter"):
            side = int(g2.integers(0, 2))
            su = 0.25 if side == 0 else max(0.25, w["L"] - 3.45)
            srect = (su, 0.12, su + 3.2, 3.12)
            if srect[2] < w["L"] - 0.1 and not hits_any(srect, taken, 0.05):
                pic = by["shutter"][int(g2.integers(0, len(by["shutter"])))]
                hit["small"].append({"id": pic["id"], "piece": "shutter", "rect": tuple(round(x, 3) for x in srect), "uv": pic["uv"], "night": pic["night"]})
                taken.append(srect)
                if by.get("door") and g2.random() < 0.7:
                    du = srect[2] + 0.25 if side == 0 else srect[0] - 1.3
                    drect = (du, 0.08, du + 1.05, 2.28)
                    if drect[0] > 0.1 and drect[2] < w["L"] - 0.1 and not hits_any(drect, taken, 0.05):
                        pic = by["door"][int(g2.integers(0, len(by["door"])))]
                        hit["small"].append({"id": pic["id"], "piece": "door", "rect": tuple(round(x, 3) for x in drect), "uv": pic["uv"], "night": pic["night"]})
                        taken.append(drect)
        # tags along the foot, on the paint is fine, on a window is not
        bare = list(w.get("windows") or []) + [s["rect"] for s in hit["small"]]
        x = 0.4
        ntag = 0
        while x < w["L"] - 2.3 and ntag < 3:
            if g2.random() < 0.6 and by.get("tag"):
                trect = (x, 0.15, x + 2.1, 1.1)
                if not hits_any(trect, bare, 0.02):
                    pic = by["tag"][int(g2.integers(0, len(by["tag"])))]
                    hit["small"].append({"id": pic["id"], "piece": "tag", "rect": tuple(round(v, 3) for v in trect), "uv": pic["uv"], "night": 0.0})
                    bare.append(trect)
                    ntag += 1
            x += float(g2.uniform(2.6, 5.5))
        if g2.random() < 0.55 and by.get("paste") and w["top"] > 3:
            for _try in range(4):
                pu, pv = float(g2.uniform(0.3, max(0.4, w["L"] - 1.2))), float(g2.uniform(1.2, max(1.3, w["top"] * 0.45)))
                prect = (pu, pv, pu + 0.75, pv + 1.05)
                if prect[2] < w["L"] and prect[3] < w["top"] and not hits_any(prect, bare, 0.02):
                    pic = by["paste"][int(g2.integers(0, len(by["paste"])))]
                    hit["small"].append({"id": pic["id"], "piece": "paste", "rect": tuple(round(v, 3) for v in prect), "uv": pic["uv"], "night": 0.0})
                    break
        if not hit["mural"] and not hit["small"]:
            plan.pop((w["id"], w["k"]), None)
    return plan


def self_check(table_small=None):
    table = [
        {"id": "big", "m": [20, 6], "kinds": ["warehouse", "blank"], "night": 1, "uv": [0, 0, 1, 1], "piece": None},
        {"id": "small", "m": [8, 4], "kinds": ["warehouse", "blank"], "night": 0, "uv": [0, 0, 1, 1], "piece": None},
    ]
    walls = [
        {"id": "long", "k": 0, "L": 28, "top": 8, "kind": "warehouse", "km": 18.0, "dist": 10, "face": 0.8, "seen": True, "windows": []},
        {"id": "short", "k": 0, "L": 12, "top": 7, "kind": "blank", "km": 18.2, "dist": 11, "face": 0.8, "seen": True, "windows": []},
        {"id": "away", "k": 0, "L": 30, "top": 9, "kind": "warehouse", "km": 18.0, "dist": 10, "face": 0.1, "seen": True, "windows": []},
        {"id": "early", "k": 0, "L": 30, "top": 9, "kind": "warehouse", "km": 12.0, "dist": 10, "face": 0.9, "seen": True, "windows": []},
        {"id": "hid", "k": 0, "L": 30, "top": 9, "kind": "warehouse", "km": 18.0, "dist": 10, "face": 0.9, "seen": False, "windows": []},
        {"id": "win", "k": 0, "L": 24, "top": 8, "kind": "shop", "km": 18.0, "dist": 10, "face": 0.9, "seen": True, "windows": [(1, 22, 1, 7)]},
    ]
    a, b = place(walls, table), place(walls, table)
    assert a == b, "placement moved between two runs"
    assert a[("long", 0)]["mural"] == "big"
    assert a[("short", 0)]["mural"] == "small"
    for bad in ("away", "early", "hid", "win"):
        assert not a.get((bad, 0), {}).get("mural"), bad
    # a windowed wall still has a free strip: the mural must miss the opening
    hole = largest_free(24, 8, [(0.88, 22.12, 0.88, 7.12)])
    assert hole[3] - hole[1] < 2.0 or hole[2] - hole[0] < 4.0 or not overlap(hole, (1, 22, 1, 7), -0.01)
    fr = largest_free(10, 6, [])
    assert fr[2] - fr[0] > 9 and fr[3] - fr[1] > 5, fr
    print("placement check ok", len(a))


# ---------------------------------------------------------------- street picture of one wall
def srgb(lin):
    a = np.clip(lin, 0, None)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(a, 1 / 2.4) - 0.055)


def to_lin(u8):
    c = u8.astype(np.float32) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def street(atlas_img, mural, shutter, tag, night=False):
    """One warehouse wall from the roadway, 10 m off the plaster, day or night. Software picture of the shader's idea:
    paint over plaster grain, dirt and foot scuffs on top, relief in the normals. Not a shot from the engine."""
    W, H = 1280, 720
    mw, mh = mural["m"]
    # wall a little larger than the mural, a shutter at the left, plaster border
    wall_w, wall_h = mw + 4.6, max(mh + 1.3, 8.0)
    eye = np.array([-8.9, 1.55, 10.0], np.float32)        # 10 m out; aimed so the shutter and the start of the word share the frame
    look = np.array([-8.9, 2.15, 0.0], np.float32)
    fwd = look - eye
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, np.array([0, 1, 0], np.float32))
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    fov = np.tan(np.radians(54) / 2)
    xs = (np.arange(W) + 0.5) / W * 2 - 1
    ys = 1 - (np.arange(H) + 0.5) / H * 2
    dirs = fwd[None, None, :] + right[None, None, :] * (xs[None, :, None] * fov) + up[None, None, :] * (ys[:, None, None] * fov * H / W)
    dirs /= np.linalg.norm(dirs, axis=2, keepdims=True)
    # wall is z = 0, x in [-wall_w/2, wall_w/2], y in [0, wall_h]
    t = np.where(dirs[:, :, 2] < -1e-4, -eye[2] / dirs[:, :, 2], -1)
    hit = eye + dirs * t[..., None]
    on_wall = (t > 0) & (hit[:, :, 1] >= 0) & (hit[:, :, 1] <= wall_h) & (np.abs(hit[:, :, 0]) <= wall_w / 2)
    # ground y = 0
    tg = np.where(dirs[:, :, 1] < -1e-4, -eye[1] / dirs[:, :, 1], -1)
    hg = eye + dirs * tg[..., None]
    on_ground = (tg > 0) & ~on_wall & (hg[:, :, 2] > 0) & (hg[:, :, 2] < 40) & (np.abs(hg[:, :, 0]) < 30)
    g = rng("street")
    grain = fbm(g, 180, 420, (24, 8, 3))
    grain = np.array(Image.fromarray((grain * 255).astype(np.uint8), "L").resize((W, H), Image.BILINEAR), np.float32) / 255.0
    # height of the plaster, a few millimetres, for the normal
    hz = fbm(g, 90, 220, (16, 6))
    hz = np.array(Image.fromarray((hz * 255).astype(np.uint8), "L").resize((W, H), Image.BILINEAR), np.float32) / 255.0
    lin = np.zeros((H, W, 3), np.float32)
    plaster = np.array([0.45, 0.40, 0.34], np.float32)
    # map wall hit to metres from the left, up from the ground
    u = hit[:, :, 0] + wall_w / 2
    v = hit[:, :, 1]
    paint = plaster[None, None, :] * (0.86 + 0.14 * grain[:, :, None])
    cover = np.zeros((H, W), np.float32)
    # shutter on the left, the mural beside it, the tag on the paint at the foot
    mx0 = 3.7
    mural_rect = (mx0, 0.45, mx0 + mw, 0.45 + mh)
    sh_rect = (0.35, 0.1, 3.45, 3.15)
    tag_rect = (mx0 + 0.4, 0.15, mx0 + 2.5, 1.15)

    def sample(uv, rect):
        u0, vt, u1, vb = uv          # vt top of image (small v), vb bottom
        x0, y0, x1, y1 = rect
        fu = np.clip((u - x0) / max(x1 - x0, 1e-4), 0, 1)
        fv = np.clip((v - y0) / max(y1 - y0, 1e-4), 0, 1)       # 0 at the foot of the rect
        su = u0 + fu * (u1 - u0)
        sv = vb + fv * (vt - vb)                                 # up the wall moves toward the top of the image
        px = np.clip((su * atlas_img.shape[1]).astype(int), 0, atlas_img.shape[1] - 1)
        py = np.clip((sv * atlas_img.shape[0]).astype(int), 0, atlas_img.shape[0] - 1)
        return atlas_img[py, px]

    atl = atlas_img
    for rect, meta, is_cut in ((mural_rect, mural, False), (sh_rect, shutter, True), (tag_rect, tag, True)):
        if meta is None:
            continue
        x0, y0, x1, y1 = rect
        inside = on_wall & (u >= x0) & (u <= x1) & (v >= y0) & (v <= y1)
        if not inside.any():
            continue
        pix = sample(meta["uv"], rect).astype(np.float32)
        col = to_lin(pix[..., :3])
        al = pix[..., 3] / 255.0
        if is_cut:
            take = inside & (al > 0.5)
            paint[take] = col[take]
            cover[take] = 1
        else:
            # grain of the wall shows through the paint, the way the shader mixes them
            mixed = col * np.clip(0.55 + 0.45 * grain[..., None], 0.5, 1.2)
            take = inside & (al > 0.04)
            paint[take] = paint[take] * (1 - al[take, None]) + mixed[take] * al[take, None]
            cover[take] = np.maximum(cover[take], al[take])
    # dirt washed from the top, splash at the foot: over the paint, not under it
    dtop = np.clip(wall_h - v, 0, None)
    streak = (grain > 0.72) & (dtop < 2.5) & on_wall
    paint *= np.where(streak[..., None], np.array([0.62, 0.58, 0.52], np.float32), 1.0)
    foot = np.clip(1.0 - v / 0.7, 0, 1) * on_wall
    paint *= (1 - 0.45 * foot)[..., None]
    paint = np.clip(paint, 0, None)
    # normals from the plaster waves (millimetres), plus lambert
    gy, gx = np.gradient(hz)
    nx, ny, nz = -gx * 1.4, -gy * 1.4, np.ones_like(gx)
    nn = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    nx, ny, nz = nx / nn, ny / nn, nz / nn
    if not night:
        sun = np.array([0.45, 0.72, 0.45], np.float32)
        sun /= np.linalg.norm(sun)
        ndot = np.clip(nx * sun[0] + ny * sun[1] + nz * sun[2], 0, 1)
        sky = 0.22 + 0.18 * np.clip(ny, 0, 1)
        # a palm off the left throws a soft broken shadow
        frond = (np.sin(u * 1.7 + v * 0.4) > 0.55) & (u < wall_w * 0.45) & on_wall
        shade = np.where(frond, 0.62, 1.0)
        lit = paint * (sky + ndot * 0.85 * shade)[..., None] * np.array([1.05, 1.0, 0.92], np.float32)
        ground_col = np.array([0.28, 0.26, 0.23], np.float32)
        lin[on_wall] = np.clip(lit[on_wall], 0, 4)
        gshade = np.clip(1.0 - np.exp(-np.clip(hg[:, :, 2], 0, 40) / 6.0), 0.35, 1)
        lin[on_ground] = ground_col * gshade[on_ground, None] * (0.35 + 0.4 * grain[on_ground, None])
        sky_c = np.array([0.45, 0.62, 0.82], np.float32)
        lin[~(on_wall | on_ground)] = sky_c
    else:
        # night exposure: the rig puts about 14 cd/m2 at white. The mural's own flood is `night` cd/m2.
        # white is about 14 cd/m2 on this exposure. A 9-nit wash should glow, not light the street.
        nits = float(mural.get("night") or 0)
        amb = 0.012
        lamp = np.exp(-((u - 4.0) ** 2) / 22.0) * np.exp(-((v - 2.4) ** 2) / 8.0) * on_wall
        emit = paint * nits * np.clip(cover, 0, 1)[..., None]
        street = paint * (amb + lamp * 0.55)[..., None] * np.array([1.0, 0.78, 0.55], np.float32)
        lin[on_wall] = (street[on_wall] + emit[on_wall]) / 14.0
        lin[on_ground] = np.array([0.04, 0.035, 0.03]) * (0.15 + 0.5 * np.exp(-np.clip(hg[:, :, 2], 0, 40) / 8.0))[on_ground, None]
        lin[on_ground] += np.array([0.08, 0.05, 0.02]) * np.exp(-((hg[:, :, 0] - 0) ** 2 + (hg[:, :, 2] - 4) ** 2) / 30.0)[on_ground, None]
        lin[~(on_wall | on_ground)] = np.array([0.015, 0.02, 0.04])
    rgb = np.clip(srgb(lin), 0, 1)
    return (rgb * 255 + 0.5).astype(np.uint8)


def jpg(path, rgb, quality=80):
    im = Image.fromarray(rgb if rgb.shape[2] == 3 else rgb[..., :3], "RGB")
    im.save(path, "JPEG", quality=quality, optimize=True)
    n = os.path.getsize(path)
    if n > 1_500_000:
        im.save(path, "JPEG", quality=60, optimize=True)
        n = os.path.getsize(path)
    if n > 1_500_000:
        im.resize((im.width * 3 // 4, im.height * 3 // 4), Image.LANCZOS).save(path, "JPEG", quality=58, optimize=True)
        n = os.path.getsize(path)
    return n


def contact(paths_rgba, cols, path, labels):
    """Sheet on a plaster ground so a stencil hole reads as wall, not as a missing file."""
    cell_w = 620
    thumbs = []
    for rgba, lab in zip(paths_rgba, labels):
        h, w = rgba.shape[:2]
        sc = cell_w / w
        nh = max(1, int(h * sc))
        im = Image.fromarray(rgba, "RGBA").resize((cell_w, nh), Image.LANCZOS)
        bg = Image.new("RGBA", (cell_w, nh + 28), (168, 156, 140, 255))
        bg.paste(im, (0, 0), im)
        ImageDraw.Draw(bg).text((8, nh + 4), lab, fill=(30, 26, 22))
        thumbs.append(bg)
    rows = []
    for i in range(0, len(thumbs), cols):
        row = thumbs[i:i + cols]
        hh = max(t.height for t in row)
        ww = sum(t.width for t in row) + 8 * (len(row) - 1)
        plate = Image.new("RGB", (ww, hh), (90, 84, 76))
        x = 0
        for t in row:
            plate.paste(t.convert("RGB"), (x, 0))
            x += t.width + 8
        rows.append(plate)
    W = max(r.width for r in rows)
    H = sum(r.height for r in rows) + 8 * (len(rows) - 1)
    sheet = Image.new("RGB", (W, H), (70, 66, 60))
    y = 0
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.height + 8
    return jpg(path, np.asarray(sheet), 78)


def generate():
    t0 = time.time()
    os.makedirs(CACHE, exist_ok=True)
    os.makedirs(TEX, exist_ok=True)
    os.makedirs(HAND, exist_ok=True)
    images = []
    records = []
    for spec in CATALOG:
        rgba = render_one(spec)
        i, mw, mh, kinds, night, fade, hand = spec
        Image.fromarray(rgba, "RGBA").save(os.path.join(CACHE, i + ".png"))
        images.append(({"id": i, "m": [mw, mh], "kinds": kinds, "night": night, "piece": None}, rgba))
        records.append(rgba)
        print(i, rgba.shape[1], "x", rgba.shape[0], flush=True)
    small = build_small(rng("small-build"))
    for i, piece, metres, night, rgba in small:
        images.append(({"id": i, "m": list(metres), "kinds": [piece], "night": night, "piece": piece}, rgba))
    atlas, meta = pack(images)
    mb = memory_mb(atlas.shape)
    print("atlas", atlas.shape[1], "x", atlas.shape[0], "BC7+mips %.1f MB" % mb, flush=True)
    if mb >= 60:
        raise SystemExit("mural sheet is %.1f MB, over the 60 MB budget" % mb)
    Image.fromarray(atlas, "RGBA").save(os.path.join(CACHE, "murals_a.png"))
    tex = os.environ.get("P992_MURAL_TEX", TEX)
    os.makedirs(tex, exist_ok=True)
    Image.fromarray(atlas, "RGBA").save(os.path.join(tex, "murals_a.png"))
    murals = [m for m in meta if not m.get("piece")]
    smalls = [m for m in meta if m.get("piece")]
    doc = {"schema": "p992.murals/1", "seed": SEED, "km": [KM0, KM1], "atlas": "murals_a.png",
           "atlas_px": [int(atlas.shape[1]), int(atlas.shape[0])], "memory_bc7_mip_mb": round(mb, 2),
           "murals": [{"id": m["id"], "m": m["m"], "kinds": m["kinds"], "night": m["night"], "uv": m["uv"]} for m in murals],
           "small": [{"id": m["id"], "m": m["m"], "kinds": m["kinds"], "night": m["night"], "uv": m["uv"]} for m in smalls]}
    json.dump(doc, open(JSON_PATH, "w"), indent=1)
    # contact sheets, plaster behind the holes
    by_id = {m["id"]: im for (m, im) in images}
    ids = [s[0] for s in CATALOG]
    for n, chunk in enumerate((ids[:9], ids[9:17], ids[17:])):
        contact([by_id[i] for i in chunk], 3, os.path.join(HAND, "murals_%d.jpg" % (n + 1)), chunk)
    contact([by_id[m["id"]] for m in smalls], 8, os.path.join(HAND, "murals_small.jpg"), [m["id"] for m in smalls])
    # the test wall: a lit mural, a shutter, a tag, from 10 m
    mural = next(m for m in murals if m["id"] == "word_bruma")
    shutter = next(m for m in smalls if m["id"] == "shutter_0")
    tag = next(m for m in smalls if m["id"] == "tag_kos")
    day = street(atlas, mural, shutter, tag, False)
    nit = street(atlas, mural, shutter, tag, True)
    print("wall day", jpg(os.path.join(HAND, "murals_wall_day.jpg"), day), "night", jpg(os.path.join(HAND, "murals_wall_night.jpg"), nit))
    print("wrote %d murals, %d small, %.1f s" % (len(murals), len(smalls), time.time() - t0))
    return doc


def walls_from_city(city):
    """Camera-side walls of the loaded city. Used by places/miami/style.py while the mesh is built."""
    pts, km = route()
    seen = seen_index()
    out = []
    for h in city.houses:
        if getattr(h, "z_min", 0) or h.H < 3.2:
            continue
        c = np.asarray(h.poly.exterior.coords)[:-1, :2]
        if c[:, 0].min() > -2800 or c[:, 0].max() < -4300 or c[:, 1].min() > 4200 or c[:, 1].max() < 1500:
            continue
        # distance from the footprint to the lane, not from the centroid: a deep warehouse still faces the street
        mid = (c + np.roll(c, -1, 0)) * 0.5
        samples = np.vstack([c, mid])
        d = np.hypot(samples[:, None, 0] - pts[None, :, 0], samples[:, None, 1] - pts[None, :, 1])
        if d.min() > 22:
            continue
        sides = seen.get(h.id, {})
        for w in city.walls(h):
            if w.L < 4 or w.hide > 1.5:
                continue
            row = sides.get(str(w.k))
            if row is None:
                continue
            near, km_a, km_b = row[2], row[4], row[5]
            if km_b < KM0 or km_a > KM1 or near > 55:
                continue
            m = w.a + w.t * (w.L * 0.5)
            j = int(np.argmin(np.hypot(pts[:, 0] - m[0], pts[:, 1] - m[1])))
            rel = pts[j] - m
            dist = float(np.hypot(rel[0], rel[1]))
            face = float(np.dot(w.n, rel) / max(dist, 1e-3))
            rows = city.grid(h, w) if w.L > 2 else []
            windows = []
            for f, a, b, n, cw, hw, kind, v0, fh in rows:
                if hw < 0.25 or b - a < 0.5:
                    continue
                for u in (w.off + cw * (np.arange(n) + 0.5)):
                    windows.append((float(u - hw), float(u + hw), float(a), float(b)))
            kind = "warehouse" if h.style == "masonry" else ("blank" if not windows else ("shop" if w.shop else "plaster"))
            out.append({"id": h.id, "k": int(w.k), "L": float(w.L), "top": float(h.roof_z - h.base + (h.par or 0)),
                        "kind": kind, "km": float(km[j]), "dist": dist, "face": face, "seen": True, "windows": windows,
                        "wall": w, "house": h})
    return out


def plan_for(city):
    """Cached on the city so every wall of a build agrees, and a second tile does not throw the dice again."""
    hit = getattr(city, "_mural_plan", None)
    if hit is not None:
        return hit
    if not os.path.exists(JSON_PATH):
        city._mural_plan = {}
        return {}
    doc = json.load(open(JSON_PATH))
    table = [{**m, "piece": None} for m in doc["murals"]] + [{**m, "piece": m["kinds"][0]} for m in doc["small"]]
    walls = walls_from_city(city)
    placed = place(walls, table, doc.get("seed", SEED))
    city._mural_plan = placed
    city._mural_walls = {(w["id"], w["k"]): w for w in walls}
    return placed


if __name__ == "__main__":
    self_check()
    if len(sys.argv) > 1 and sys.argv[1] == "check":
        raise SystemExit(0)
    generate()
