"""Original procedural masks (no third-party data): python3 masks.py -> cache/streets/pack/{wear,glyph}.png
wear.png  16 m tile, 2048 px: r = cracks, g = tar snakes (sealed cracks), b = blotchy stains, a = small dark spots
glyph.png 4x4 atlas of signed distance fields for road symbols (0.5 = edge, range +-0.25 m on a 5 m cell)"""
import os, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); P = os.path.join(ROOT, "cache", "streets", "pack")
N = 2048

def fbm(rng, n, beta, lo=1):
    f = np.fft.fftfreq(n) * n; r = np.hypot(*np.meshgrid(f, f)); r[0, 0] = 1
    s = np.fft.fft2(rng.standard_normal((n, n))) * np.where(r < lo, 0, r ** -beta); x = np.fft.ifft2(s).real; return (x - x.mean()) / x.std()

def walk(rng, x, y, a, length, step, wob):
    p = [(x, y)]; a0 = a
    for _ in range(int(length / step)):
        a = a0 + (a - a0) * .82 + rng.normal(0, wob); x += np.cos(a) * step; y += np.sin(a) * step; p.append((x, y))
    return p

def lines(items, ss=2):
    im = Image.new("L", (N * ss, N * ss)); d = ImageDraw.Draw(im); k = N * ss / 16.
    for p, w, v in items:
        q = np.array(p)
        for ox in (-16, 0, 16):
            for oy in (-16, 0, 16):
                r = q + (ox, oy)
                if r[:, 0].max() < 0 or r[:, 0].min() > 16 or r[:, 1].max() < 0 or r[:, 1].min() > 16: continue
                if np.isscalar(w): d.line([tuple(t) for t in r * k], fill=v, width=max(1, int(w * k)), joint="curve")
                else:
                    for (a, b, ww) in zip(r[:-1] * k, r[1:] * k, w): d.line([tuple(a), tuple(b)], fill=v, width=max(1, int(ww * k)))
    return im.resize((N, N), Image.BOX)

def wear():
    rng = np.random.default_rng(992); H = np.pi / 2; c, t = [], []
    for _ in range(26):   # transverse (u) and longitudinal (s) cracks with side branches; texture x runs along the road
        x, y = rng.uniform(0, 16, 2); a = rng.choice([H, 0], p=[.6, .4]) + rng.normal(0, .10); L = rng.uniform(1.5, 7)
        p = walk(rng, x, y, a, L, .05, .34); w = .004 + .007 * rng.random() * np.sin(np.linspace(.2, 3, len(p) - 1)); c.append((p, w, 255))
        for _ in range(rng.integers(0, 4)):
            q = p[rng.integers(len(p))]; c.append((walk(rng, *q, a + rng.choice([-1, 1]) * rng.uniform(.5, 1.3), rng.uniform(.2, 1.0), .04, .6), .004, 200))
    for _ in range(9):
        x, y = rng.uniform(0, 16, 2); a = rng.choice([H, 0], p=[.4, .6]) + rng.normal(0, .04); p = walk(rng, x, y, a, rng.uniform(4, 13), .08, .10)
        t.append((p, .045 + .012 * np.convolve(rng.standard_normal(len(p) - 1), np.ones(7) / 4, "same"), 255))
    cr = np.asarray(lines(c), np.float32) / 255; ts = np.asarray(lines(t).filter(ImageFilter.GaussianBlur(.8)), np.float32) / 255
    st = np.clip(fbm(rng, N, 1.9, 3) * .22 + .5, 0, 1)
    im = Image.new("L", (N * 2, N * 2)); d = ImageDraw.Draw(im)
    for _ in range(620):
        x, y = rng.uniform(0, 16, 2) * N / 8; r = np.exp(rng.normal(-4.1, .55)) * N / 8; v = int(255 * rng.uniform(.3, 1) ** .7); e = rng.uniform(.6, 1.6); t = np.sort(rng.uniform(0, 2 * np.pi, 9)); q = r * rng.uniform(.6, 1.25, 9)   # chipped, not round
        for ox in (-2 * N, 0, 2 * N):
            for oy in (-2 * N, 0, 2 * N): d.polygon(list(zip(x + ox + np.cos(t) * q * e, y + oy + np.sin(t) * q / e)), fill=v)
    sp = np.asarray(im.resize((N, N), Image.BOX).filter(ImageFilter.GaussianBlur(.6)), np.float32) / 255
    sp *= np.clip(.75 + .35 * fbm(rng, N, .7), 0, 1)
    Image.fromarray((np.dstack([cr, ts, st, sp]) * 255).astype(np.uint8), "RGBA").save(os.path.join(P, "wear.png"))

def _sign_font():
    """DejaVu Sans Bold where the system has it (Linux); on macOS, the project's own Overpass 800 (SIL OFL), which prepare.sh fetches."""
    try: ImageFont.truetype("DejaVuSans-Bold.ttf", 10); return "DejaVuSans-Bold.ttf"
    except OSError: return os.path.join(ROOT, "cache", "streets", "fonts", "Overpass-800.ttf")

GLYPHS = ["straight", "left", "right", "straight_left", "straight_right", "uturn", "bike", "yield", "ONLY", "STOP", "SLOW", "BUS", "30", "50", "止", "diamond"]
def glyph():
    """Cell = 5 m along travel (up) x 5 m across; shapes drawn from their published proportions, simplified."""
    C, S = 512, 4; out = np.zeros((4 * C, 4 * C), np.uint8); k = C * S / 5.
    font = lambda z, f=_sign_font(): ImageFont.truetype(f, z)
    for i, g in enumerate(GLYPHS):
        im = Image.new("L", (C * S, C * S)); d = ImageDraw.Draw(im); P2 = lambda q: [((x + 2.5) * k, (5 - y) * k) for x, y in q]
        shaft = lambda x0, x1, y0, y1: d.polygon(P2([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]), fill=255)
        if g.startswith("straight"):
            shaft(-.075, .075, .55, 3.3); d.polygon(P2([(-.42, 3.1), (0, 4.45), (.42, 3.1), (.075, 3.3), (-.075, 3.3)]), fill=255)
        if "left" in g or "right" in g:
            m = -1 if "left" in g else 1; y = 1.9 if "straight" in g else 2.6
            if "straight" not in g: shaft(-.075, .075, .55, y + .2)
            d.polygon(P2([(0, y - .55), (m * .55, y + .05), (m * .55, y + .45), (0, y + .15)]), fill=255)
            d.polygon(P2([(m * .5, y - .75), (m * 1.15, y + .5), (m * .5, y + 1.3)]), fill=255)
        if g == "uturn":
            shaft(.3, .45, .6, 3); d.arc([*P2([(-.45, 3.6)])[0], *P2([(.45, 2.4)])[0]], 180, 360, fill=255, width=int(.17 * k)); d.polygon(P2([(-.8, 2.95), (.0, 2.95), (-.38, 1.7)]), fill=255)
        if g == "bike":
            for x in (-.48, .48): d.ellipse([*P2([(x - .33, 1.55)])[0], *P2([(x + .33, .75)])[0]], outline=255, width=int(.085 * k))
            for a, b in [((-.48, 1.15), (-.15, 1.95)), ((-.15, 1.95), (.35, 1.95)), ((.35, 1.95), (.48, 1.15)), ((-.15, 1.95), (0, 1.15)), ((0, 1.15), (.35, 1.95)), ((-.48, 1.15), (0, 1.15)), ((.35, 1.95), (.28, 2.2)), ((.12, 2.2), (.4, 2.2)), ((-.2, 1.95), (-.22, 2.1))]: d.line(P2([a, b]), fill=255, width=int(.08 * k))
            for y in (2.75, 3.35): d.line(P2([(-.5, y), (0, y + .5), (.5, y)]), fill=255, width=int(.12 * k), joint="curve")
        if g == "yield": d.polygon(P2([(-.6, 3.6), (.6, 3.6), (0, .8)]), fill=255); d.polygon(P2([(-.33, 3.2), (.33, 3.2), (0, 1.6)]), fill=0)
        if g == "diamond": d.polygon(P2([(0, .8), (.6, 2.5), (0, 4.2), (-.6, 2.5)]), fill=255); d.polygon(P2([(0, 1.35), (.42, 2.5), (0, 3.65), (-.42, 2.5)]), fill=0)
        if g in ("ONLY", "STOP", "SLOW", "BUS", "30", "50"):
            f = font(400); b = d.textbbox((0, 0), g, font=f); t = Image.new("L", (b[2] - b[0], b[3] - b[1])); ImageDraw.Draw(t).text((-b[0], -b[1]), g, font=f, fill=255)
            w, h = (2.3, 2.5) if len(g) > 2 else (1.6, 2.6); t = t.resize((int(w * k), int(h * k))); im.paste(t, (int((2.5 - w / 2) * k), int((5 - 1 - h) * k)))
        a = np.asarray(im.resize((C, C), Image.BOX), np.float32) / 255
        from scipy.ndimage import distance_transform_edt as E
        s = (E(a > .5) - E(a <= .5)) * 5 / C; r, q = divmod(i, 4); out[r * C:(r + 1) * C, q * C:(q + 1) * C] = np.clip(.5 + s / .5, 0, 1) * 255
    Image.fromarray(out).save(os.path.join(P, "glyph.png"))
wear(); glyph()
