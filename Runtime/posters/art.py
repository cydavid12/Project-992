"""Everything printed, painted and stuck on the streets of Miami: billboards, shelter posters, gig posters, flyers, letting signs, menus, door cards, stickers, tags.
    python3 Runtime/posters/art.py [out folder]     -> bills_a.png (paper and panels, 4096 x 4096), ink_a.png (tags and stickers with soft edges, 2048 x 2048), bills.json (committed: place in the atlas, metres, kind)
All names, texts and layouts are invented for this project; telephone numbers use 555-01xx, which belongs to nobody. Pictures in them are crops of the project's own paintings (Runtime/facades/mural_src).
Fonts: SIL OFL or Apache, from the Google Fonts repository, checked by sha256, only ever used as pixels. Needs numpy, scipy, Pillow. The same input gives the same picture."""
import hashlib, json, math, os, sys, urllib.request
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", "..")); CACHE = os.path.join(ROOT, "cache", "posters"); SRC = os.path.join(ROOT, "Runtime", "facades", "mural_src")
URL = "https://raw.githubusercontent.com/google/fonts/main/"
F = {   # short name: (path in the font repository, weight or None, first 16 digits of the sha256)
    "anton": ("ofl/anton/Anton-Regular.ttf", None, "a4ba3a92350ebb03"), "bebas": ("ofl/bebasneue/BebasNeue-Regular.ttf", None, "08e4623805102d81"), "cond": ("ofl/oswald/Oswald%5Bwght%5D.ttf", 600, "5b38c246e255a12f"), "condl": ("ofl/oswald/Oswald%5Bwght%5D.ttf", 350, "5b38c246e255a12f"),
    "script": ("ofl/pacifico/Pacifico-Regular.ttf", None, "5b6c0d5334a7bf77"), "marker": ("apache/permanentmarker/PermanentMarker-Regular.ttf", None, "28f82c8a7943cb8e"), "fat": ("ofl/abrilfatface/AbrilFatface-Regular.ttf", None, "5971d4a3758a922a"), "tube": ("ofl/monoton/Monoton-Regular.ttf", None, "951c4cea65ffede7"),
    "black": ("ofl/archivoblack/ArchivoBlack-Regular.ttf", None, "dd9a89a019b4849f"), "didone": ("ofl/dmserifdisplay/DMSerifDisplay-Regular.ttf", None, "8cc3643535edf039"), "deco": ("ofl/limelight/Limelight-Regular.ttf", None, "f5bf8a9159adfc5b"), "type": ("apache/specialelite/SpecialElite-Regular.ttf", None, "a776fcb4ceb8bdf0"),
    "mono": ("ofl/spacemono/SpaceMono-Bold.ttf", None, "405e73d41afb7e59"), "bungee": ("ofl/bungee/Bungee-Regular.ttf", None, "c4f5361ce120af3e"), "hand": ("ofl/sedgwickavedisplay/SedgwickAveDisplay-Regular.ttf", None, "3b9c295a146bafb9"), "hand2": ("ofl/sedgwickave/SedgwickAve-Regular.ttf", None, "9c3633e56a8a104e"),
    "rock": ("apache/rocksalt/RockSalt-Regular.ttf", None, "c5421d1ced194948"), "chalk": ("ofl/caveatbrush/CaveatBrush-Regular.ttf", None, "e565bd7bffd895ca"), "right": ("ofl/righteous/Righteous-Regular.ttf", None, "2ffb3fe5c27d7e65"), "geo": ("ofl/josefinsans/JosefinSans%5Bwght%5D.ttf", 500, "9255abdb5f393bc5"),
    "shrik": ("ofl/shrikhand/Shrikhand-Regular.ttf", None, "8ba32f6d6a96fb8d"), "yes": ("ofl/yesevaone/YesevaOne-Regular.ttf", None, "88362b33820f0011"), "swash": ("apache/yellowtail/Yellowtail-Regular.ttf", None, "3e06841b13000975"), "ultra": ("apache/ultra/Ultra-Regular.ttf", None, "9ee63cffbc379e5d"),
    "sans": ("ofl/worksans/WorkSans%5Bwght%5D.ttf", 700, "f50f61f2ba738e23"), "light": ("ofl/worksans/WorkSans%5Bwght%5D.ttf", 400, "f50f61f2ba738e23"), "ital": ("ofl/playfairdisplay/PlayfairDisplay-Italic%5Bwght%5D.ttf", 500, "a5e26dc5e2e77fb2"), "play": ("ofl/playfairdisplay/PlayfairDisplay%5Bwght%5D.ttf", 600, "c40f2293766a503b"),
    "syne": ("ofl/syne/Syne%5Bwght%5D.ttf", 800, "ce5ac77142a65cab"), "unb": ("ofl/unbounded/Unbounded%5Bwght%5D.ttf", 800, "323b511be380c8d4"), "bowl": ("ofl/bowlbyone/BowlbyOne-Regular.ttf", None, "c46a806d7b51fd49")}
SS = 2; _f = {}; _src = {}; PIECES = []                                     # drawn at twice the size
W_ = (246, 243, 235); K_ = (22, 21, 24)

def font(k, px):
    px = max(5, int(px))
    if (k, px) not in _f:
        path, w, sha = F[k]; p = os.path.join(CACHE, "font", os.path.basename(path).replace("%5Bwght%5D", ""))
        if not os.path.exists(p):
            os.makedirs(os.path.dirname(p), exist_ok=True); b = urllib.request.urlopen(urllib.request.Request(URL + path, headers={"User-Agent": "asset-fetch/1.0"}), timeout=90).read()
            if hashlib.sha256(b).hexdigest()[:16] != sha: raise SystemExit("font changed: " + path)
            open(p, "wb").write(b)
        f = ImageFont.truetype(p, px)
        if w: f.set_variation_by_axes([w])
        _f[k, px] = f
    return _f[k, px]

def rng(*key): return np.random.default_rng(int.from_bytes(hashlib.sha256(repr((992,) + key).encode()).digest()[:8], "little"))
def hexc(s): return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4)) if isinstance(s, str) else s
def noise(h, w, cell, g): return np.asarray(Image.fromarray(g.random((max(2, h // cell + 2), max(2, w // cell + 2))).astype(np.float32)).resize((w, h), Image.BICUBIC))

class Art:
    """A sheet w x h final pixels; every measure is a share of the width (x) or height (y), type sizes a share of the height."""
    def __init__(s, w, h, bg): s.w, s.h = w * SS, h * SS; s.im = Image.new("RGB", (s.w, s.h), hexc(bg)); s.d = ImageDraw.Draw(s.im)
    def P(s, x, y): return x * s.w, y * s.h
    def text(s, x, y, t, k, size, col, fit=None, a="mm", track=0., rot=0, out=None, ow=0., sh=None):
        """size: height of the em as a share of the sheet's height; fit: largest width as a share of the width"""
        px = size * s.h; f = font(k, px); W = lambda f: f.getlength(t) + track * f.size * max(0, len(t) - 1)
        if fit and W(f) > fit * s.w: px *= fit * s.w / W(f); f = font(k, px)
        tw = W(f); pad = int(px * .7) + 8; L = Image.new("L", (int(tw) + 2 * pad, int(px * 1.5) + 2 * pad)); d = ImageDraw.Draw(L); cy = L.height / 2; st = int(ow * px)
        def put(d, st):
            if track:
                x0 = pad
                for c in t: d.text((x0, cy), c, 255, f, "lm", stroke_width=st); x0 += f.getlength(c) + track * f.size
            else: d.text((pad, cy), t, 255, f, "lm", stroke_width=st)
        put(d, 0); layers = [(L, col, 0)]
        if out: O = Image.new("L", L.size); put(ImageDraw.Draw(O), max(1, st)); layers.insert(0, (O, out, 0))
        if sh: layers.insert(0, (layers[0][0], sh, int(px * .05) + 1))
        for m, c, o in layers:
            if rot: m = m.rotate(rot, Image.BICUBIC, expand=True)
            X, Y = s.P(x, y); hx = {"l": pad, "m": m.width / 2, "r": m.width - pad}[a[0]] if not rot else m.width / 2; s.im.paste(hexc(c), (int(X - hx + o), int(Y - m.height / 2 + o)), m)
        return tw / s.w
    def lines(s, x, y, T, k, size, col, step=None, **o): [s.text(x, y + i * (step or size * 1.12), t, k, size, col, **o) for i, t in enumerate(T)]
    def rect(s, x0, y0, x1, y1, c, r=0): a, b = s.P(x0, y0), s.P(x1, y1); s.d.rounded_rectangle((*a, *b), r * s.h, hexc(c)) if r else s.d.rectangle((*a, *b), hexc(c))
    def line(s, x0, y0, x1, y1, c, t=.004): s.d.line((*s.P(x0, y0), *s.P(x1, y1)), hexc(c), max(1, int(t * s.h)))
    def disc(s, x, y, r, c, ring=0.): X, Y = s.P(x, y); R = r * s.h; s.d.ellipse((X - R, Y - R, X + R, Y + R), None if ring else hexc(c), hexc(c) if ring else None, max(1, int(ring * s.h)))
    def poly(s, P, c): s.d.polygon([s.P(*p) for p in P], hexc(c))
    def grad(s, stops, y0=0., y1=1.):
        a, b = int(y0 * s.h), int(y1 * s.h); t = np.linspace(0, 1, b - a); k = [q[0] for q in stops]; c = np.stack([np.interp(t, k, [hexc(q[1])[i] for q in stops]) for i in range(3)], -1)
        c = np.repeat(c[:, None], s.w, 1) + rng("g", s.w).normal(0, 1.2, (b - a, s.w, 1)); s.im.paste(Image.fromarray(c.clip(0, 255).astype(np.uint8)), (0, a)); s.d = ImageDraw.Draw(s.im)
    def pic(s, name, box, c=(.5, .5), z=1., how=None, ink=(K_, W_), mask=None):
        """crop of a painting around c (shares), z = zoom; how: None, duo, dots (halftone), cut (two hard tones), riso (two inks, badly registered)"""
        x0, y0, x1, y1 = [int(v) for v in (*s.P(*box[:2]), *s.P(*box[2:]))]; w, h = x1 - x0, y1 - y0
        if name not in _src: _src[name] = Image.open(os.path.join(SRC, name + ".jpg")).convert("RGB")
        S = _src[name]; k = max(w / S.width, h / S.height) * z; cw, ch = w / k, h / k; a = min(max(c[0] * S.width - cw / 2, 0), S.width - cw); b = min(max(c[1] * S.height - ch / 2, 0), S.height - ch)
        q = S.resize((w, h), Image.LANCZOS, (a, b, a + cw, b + ch)); g = np.asarray(q.convert("L"), np.float32) / 255; lo, hi = np.percentile(g, (2, 98)); g = ((g - lo) / max(hi - lo, .05)).clip(0, 1); A, B = (np.array(hexc(i), np.float32) for i in ink[:2])
        if how == "duo": t = g[..., None] ** .9; q = A * (1 - t) + B * t
        elif how == "cut": g = ndimage.gaussian_filter(g, w / 260); t = 1 / (1 + np.exp(-(g - .45) * 60)); q = A * (1 - t[..., None]) + B * t[..., None]
        elif how in ("dots", "riso"):
            def dots(g, ang, p): yy, xx = np.mgrid[0:h, 0:w]; u, v = xx * math.cos(ang) + yy * math.sin(ang), yy * math.cos(ang) - xx * math.sin(ang); r = (np.cos(u * 2 * math.pi / p) + np.cos(v * 2 * math.pi / p)) / 4 + .5; return 1 / (1 + np.exp(-((1 - g) - (1 - r)) * 9))
            p = max(5., w / 74); t = dots(g, .6, p)[..., None]; q = B * (1 - t) + A * t
            if how == "riso": C = np.array(hexc(ink[2]), np.float32); u = np.roll(dots((g * 1.5).clip(0, 1), 1.2, p), (3, 5), (0, 1))[..., None]; q = q * (1 - u) + q * C / 255 * u
        else: q = np.asarray(q, np.float32)
        q = Image.fromarray(np.asarray(q).clip(0, 255).astype(np.uint8)); m = None
        if mask == "disc": m = Image.new("L", (w, h)); ImageDraw.Draw(m).ellipse((0, 0, w - 1, h - 1), 255)
        if mask == "arch": m = Image.new("L", (w, h)); dr = ImageDraw.Draw(m); dr.ellipse((0, 0, w - 1, w - 1), 255); dr.rectangle((0, w // 2, w, h), 255)
        if mask == "fadel": m = Image.fromarray(np.broadcast_to((np.linspace(0, 1, w) * 3.2).clip(0, 1) * 255, (h, w)).astype(np.uint8))
        if mask == "fadet": m = Image.fromarray(np.broadcast_to(((np.linspace(0, 1, h) * 3.).clip(0, 1) * 255)[:, None], (h, w)).astype(np.uint8))
        if mask == "fadeb": m = Image.fromarray(np.broadcast_to(((np.linspace(1, 0, h) * 3.).clip(0, 1) * 255)[:, None], (h, w)).astype(np.uint8))
        s.im.paste(q, (x0, y0), m); s.d = ImageDraw.Draw(s.im)
    def palm(s, x, y, H, c, lean=.12, seed=0):
        g = rng("palm", seed); X, Y = s.P(x, y); H *= s.h; t = np.linspace(0, 1, 14); px, py = X + lean * H * t ** 1.7, Y - H * t; w = H * .022 * (1.25 - .6 * t)
        s.d.polygon([(a - b, q) for a, b, q in zip(px, w, py)] + [(a + b, q) for a, b, q in reversed(list(zip(px, w, py)))], hexc(c)); x1, y1 = px[-1], py[-1]
        for a in np.linspace(-.25, math.pi + .25, 13):
            a += g.normal(0, .09); L = H * g.uniform(.34, .46); u = np.linspace(0, 1, 16); fx, fy = x1 + math.cos(a) * L * u, y1 - math.sin(a) * L * u * .75 + L * .62 * u ** 2.1; s.d.line(list(zip(fx, fy)), hexc(c), max(1, int(H * .006)))
            for i in range(1, 16):
                l = L * .27 * math.sin(math.pi * min(1, u[i] * .86 + .12)); tx, ty = fx[i] - fx[i - 1], fy[i] - fy[i - 1]; n = math.hypot(tx, ty) + 1e-6
                for sg in (-1, 1): s.d.polygon([(fx[i - 1], fy[i - 1]), (fx[i], fy[i]), (fx[i] + tx / n * l * .55 - sg * ty / n * l * .75, fy[i] + ty / n * l * .55 + sg * tx / n * l * .75 + l * .35)], hexc(c))
    def glass(s, x, y, H, liquid, line, kind="martini"):
        k = H * s.h / s.w; w = {"martini": .42, "high": .2}[kind]
        if kind == "martini": s.poly([(x - w * k * .82, y + .06 * H), (x + w * k * .82, y + .06 * H), (x, y + .5 * H)], liquid); [s.line(*q, line, H * .012) for q in ((x - w * k, y, x, y + .52 * H), (x + w * k, y, x, y + .52 * H), (x - w * k, y, x + w * k, y), (x, y + .52 * H, x, y + H), (x - .24 * k, y + H, x + .24 * k, y + H))]
        else: s.poly([(x - w * k * .94, y + .2 * H), (x + w * k * .94, y + .2 * H), (x + w * k * .8, y + H), (x - w * k * .8, y + H)], liquid); [s.line(*q, line, H * .012) for q in ((x - w * k, y, x - w * k * .8, y + H), (x + w * k, y, x + w * k * .8, y + H), (x - w * k * .8, y + H, x + w * k * .8, y + H), (x + .02 * k, y + .7 * H, x + .16 * k, y - .25 * H))]
    def city(s, y, hmax, c, seed, lit=None, x0=-.01):
        g = rng("city", seed); x = x0
        while x < 1:
            w = g.uniform(.012, .032); H = hmax * (g.uniform(.15, .55) + .45 * math.exp(-((x - .62) / .2) ** 2) * g.uniform(.4, 1)); s.rect(x, y - H, x + w, y, c)
            if lit:
                for _ in range(int(H / hmax * 34)): u, v = g.uniform(x + .002, x + w - .003), y - H * g.uniform(.03, .97); s.rect(u, v, u + .0016, v + .008, lit)
            x += w * g.uniform(.85, 1.15)
    def done(s): return s.im.resize((s.w // SS, s.h // SS), Image.LANCZOS)

def piece(kind, w, h, m, bg, nits=0., **o):
    """kind, final pixels, metres, ground colour; o: tags for the placement"""
    def deco(fn): PIECES.append((fn.__name__, kind, w, h, m, bg, nits, o, fn)); return fn
    return deco
BB, SH, GP, FL, LS, BN, MN, DR = (1190, 350, (14.6, 4.3)), (400, 600, (1.2, 1.8)), (272, 404, (.61, .91)), (172, 222, (.216, .28)), (300, 200, (.9, .6)), (640, 160, (3.6, .9)), (262, 372, (.42, .6)), (152, 212, (.2, .28))
# ---------------------------------------------------------------- billboards, 14.6 x 4.3 m
@piece("board", *BB, "f3b61f", 170)
def mango(a): a.pic("market", (.46, 0, 1, 1), (.42, .45), 1.05); a.poly([(0, 0), (.56, 0), (.47, 1), (0, 1)], "f3b61f"); a.text(.045, .25, "PEEL SLOWLY.", "bowl", .36, "b3281a", .46, a="lm"); a.text(.045, .56, "Palmito", "script", .34, W_, a="lm", sh="b87508"); a.text(.05, .83, "COLD PRESSED FRUIT, NO WATER, NO HURRY", "sans", .062, "7a1410", .4, a="lm")
@piece("board", *BB, "0d2340", 170)
def lawyer(a): a.pic("face_elder", (.0, 0, .36, 1), (.5, .42), 1.1); a.poly([(.31, 0), (1, 0), (1, 1), (.36, 1)], "0d2340"); a.poly([(.30, 0), (.315, 0), (.365, 1), (.35, 1)], "e8b923"); a.text(.39, .3, "HURT?", "anton", .4, "e8b923", .2, a="lm"); a.lines(.63, .2, ["CAR. BOAT. SCOOTER.", "NO WIN, NO FEE."], "cond", .15, W_, .19, a="lm", fit=.35); a.rect(.35, .56, 1, .86, "c4161c"); a.text(.68, .705, "305-555-0142", "anton", .3, W_, .6, track=.02); a.text(.68, .925, "PONCE VILA & DAUGHTER   INJURY ATTORNEYS   SE HABLA ESPAÑOL", "sans", .055, W_, .6)
@piece("board", *BB, "f7b48a", 170)
def tower(a):
    a.grad([(0, "2c3f73"), (.45, "d9789a"), (.72, "ffc58a"), (1, "ffe3b0")], 0, .74); a.disc(.535, .7, .1, "fff0c8"); a.city(.74, .13, "6b4a78", 8); a.city(.74, .55, "3a3357", 3, "ffd98a", x0=.56); a.grad([(0, "e8a07c"), (1, "3a3f6b")], .74, 1); g = rng("sea")
    [a.rect(x := g.uniform(.5, .95), y := g.uniform(.76, .98), x + g.uniform(.01, .05), y + .008, "ffd9a6") for _ in range(60)]; a.text(.04, .36, "Alba Tidewater", "didone", .32, W_, .47, a="lm"); a.text(.045, .585, "91 HOMES ABOVE THE BAY.  NONE BELOW THE 9TH FLOOR.", "geo", .066, W_, .46, a="lm", track=.04); a.rect(.045, .8, .25, .93, W_); a.text(.1475, .872, "305-555-0118", "geo", .085, "2c3f73", .18)
@piece("board", *BB, "ffd23f", 170)
def radio(a): a.pic("face_style", (0, 0, .5, 1), (.52, .45), 1.0); a.poly([(.44, 0), (1, 0), (1, 1), (.52, 1)], "19123a"); a.text(.755, .3, "SOLARA", "unb", .3, "ffd23f", .42); a.text(.76, .56, "island radio, all night", "swash", .2, "ff5fa8", .4); [a.rect(.56 + i * .0135, .86 - h, .568 + i * .0135, .86, "ff5fa8") for i, h in enumerate(np.abs(np.sin(np.arange(30) * 1.7) * np.sin(np.arange(30) * .31 + .4)) * .16 + .01)]
@piece("board", *BB, "0a5a72", 170)
def reef(a): a.pic("reef", (0, 0, 1, 1), (.5, .5)); a.text(.04, .28, "DOWN HERE NOBODY", "anton", .24, W_, .55, a="lm", sh="083848"); a.text(.04, .54, "HAS SIGNAL.", "anton", .24, W_, .5, a="lm", sh="083848"); a.rect(.04, .76, .4, .92, "ffcf33"); a.text(.22, .845, "CAYO AZUL DIVERS   DAILY 8 AM", "cond", .1, "083848", .34)
@piece("board", *BB, "1b2f8c", 170)
def ballet(a): a.pic("dancer", (0, 0, 1, 1), (.4, .36)); a.text(.31, .3, "TORMENTA", "play", .3, W_, .26, a="rm", track=.05); a.text(.31, .53, "a dance in two storms", "ital", .13, "ffb58a", .28, a="rm"); a.text(.31, .82, "TEATRO LA CONCHA   JAN 9 TO FEB 1", "sans", .058, W_, .28, a="rm", track=.04)
@piece("board", *BB, "f1e4cf", 170)
def cafecito(a):
    a.rect(0, .84, 1, 1, "b3202c"); X = .2; [a.disc(X, .47, r, c) for r, c in ((.4, "e6d2b2"), (.33, W_), (.29, "dccaa8"), (.25, "3a1c10"), (.22, "8a4b22"), (.185, "a9642f"))]; a.d.arc((*a.P(.262, .3), *a.P(.315, .64)), -90, 90, W_, int(.045 * a.h)); a.disc(X - .012, .42, .05, "d39a5a")
    a.text(.66, .33, "IT IS 3:05 SOMEWHERE.", "ultra", .27, "3a1c10", .6); a.text(.66, .62, "Cafetal Trigueño", "swash", .24, "b3202c", .5); a.text(.5, .925, "TOSTADO EN HIALEAH          ROASTED WHERE YOU CAN SMELL IT", "sans", .06, W_, .9, track=.05)
@piece("board", *BB, "e9e6dd", 170)
def vacant(a): a.text(.5, .34, "THIS SPACE IS LOOKING AT YOU", "bebas", .3, K_, .9, track=.02); a.text(.5, .68, "305-555-0177", "anton", .28, "c4161c"); a.text(.5, .91, "MERIDIAN 80 OUTDOOR", "sans", .055, "6d6a63", track=.2)
@piece("board", *BB, "1a120b", 170)
def nightzoo(a): a.pic("jaguar", (.28, 0, 1, 1), (.5, .42), 1., mask="fadel"); a.text(.03, .3, "HE DOES NOT", "anton", .25, "f0a030", .32, a="lm"); a.text(.03, .56, "SLEEP EITHER", "anton", .25, "f0a030", .32, a="lm"); a.text(.032, .82, "Night walks, Friday & Saturday. Gladewood Animal Park", "sans", .06, W_, .36, a="lm")
@piece("board", *BB, "bfe6ee", 170)
def aircon(a):
    a.grad([(0, "eaf8fa"), (1, "8fd0e2")]); g = rng("ice"); [a.disc(g.uniform(0, 1), g.uniform(0, 1), g.uniform(.008, .03), W_) for _ in range(90)]; a.text(.42, .36, "AC OUT?", "black", .42, "0c3f7a", .6); a.text(.42, .73, "We are already on the causeway.", "swash", .2, "d4371f", .7); a.rect(.78, 0, 1, 1, "0c3f7a"); a.text(.89, .3, "BRISA", "shrik", .26, W_, .19); a.text(.89, .5, "AIR & COOLING", "sans", .07, "8fd0e2", .18); a.text(.89, .76, "305-555-0163", "cond", .14, "ffcf33", .19)
# ---------------------------------------------------------------- bus shelters and kiosks, 1.2 x 1.8 m, lit from behind
@piece("tall", *SH, "0a5a72", 320)
def t_marea(a): a.grad([(0, "f9d9c0"), (1, "ef8f7a")]); a.rect(0, .7, 1, 1, "d9655c"); a.glass(.5, .3, .46, "ffb93f", "7a2438", "high"); [a.poly([(x, y), (x + .1, y - .02), (x + .13, y + .045), (x + .03, y + .066)], "ffe7b8") for x, y in ((.39, .44), (.5, .5), (.42, .57))]; a.disc(.6, .31, .06, "f6b62a"); a.disc(.6, .31, .048, "fbe08a"); [a.line(.6, .31, .6 + math.cos(t) * .066, .31 + math.sin(t) * .044, "f6b62a", .004) for t in np.arange(0, 6.2, .785)]; a.text(.5, .1, "MAREA", "syne", .13, "7a2438", .86); a.text(.5, .82, "iced tea with a", "geo", .05, "fff1dc"); a.text(.5, .875, "beach problem", "geo", .05, "fff1dc")
@piece("tall", *SH, "111111", 320)
def t_film(a): a.pic("face_warm", (0, 0, 1, .82), (.5, .42), 1.25, "duo", ("10162e", "f2b27c"), "fadeb"); a.d = ImageDraw.Draw(a.im); a.text(.5, .72, "NORDLYS", "yes", .12, W_, .84, track=.08); a.text(.5, .8, "she left the light on", "ital", .042, "f2b27c"); a.lines(.5, .885, ["A FILM BY NOBODY YOU KNOW", "WITH IDA HALVARD   TOMAS REY   OONA LISK"], "condl", .022, "b8b2a4", .028, track=.08); a.text(.5, .955, "IN CINEMAS JANUARY 15", "cond", .034, W_, track=.08)
@piece("tall", *SH, "f4efe4", 320)
def t_swiss(a): [a.disc(.9, .95, r, c, .028) for r, c in ((.58, "e23d28"), (.49, "1c3a8a"), (.4, "f2b61c"), (.31, "e23d28"), (.22, "1c3a8a"), (.13, "f2b61c"))]; a.lines(.07, .08, ["Museum", "of Shade"], "sans", .095, K_, .09, a="lm"); a.lines(.07, .275, ["Open where it is cool.", "Tuesday to Sunday, 11 to 7", "214 Flamingo Walk"], "light", .03, K_, .038, a="lm")
@piece("tall", *SH, "f7cad0", 320)
def t_perfume(a): a.pic("hibiscus", (0, 0, 1, 1), (.33, .5), 1.3, "duo", ("5a0f2e", "ffd2cf")); a.rect(.32, .4, .68, .8, "f7e3da", .02); a.rect(.42, .32, .58, .4, "d9a441"); a.rect(.35, .44, .65, .77, "f2c3b2", .012); a.text(.5, .58, "sal", "didone", .13, "5a0f2e"); a.text(.5, .68, "EAU DE PEAU", "geo", .024, "5a0f2e", track=.15); a.text(.5, .91, "skin, sun, eleven o'clock", "ital", .042, W_)
@piece("tall", *SH, "ffd400", 320)
def t_transit(a): a.text(.5, .17, "YOU MISSED", "anton", .15, K_, .88); a.text(.5, .31, "THE LAST ONE.", "anton", .15, K_, .88); a.rect(.12, .45, .88, .7, K_, .03); a.rect(.16, .485, .84, .6, "bfe0ea", .012); [a.rect(x, .485, x + .012, .6, K_) for x in (.32, .49, .66)]; [a.disc(x, .7, .035, K_) for x in (.27, .73)]; [a.disc(x, .7, .018, "ffd400") for x in (.27, .73)]; a.text(.5, .81, "NEXT ONE: 7 MIN", "mono", .055, K_, .84); a.text(.5, .92, "Night buses now run every night.", "sans", .032, K_)
@piece("tall", *SH, "0e1b3c", 320)
def t_jazz(a): a.grad([(0, "0e1b3c"), (1, "55205e")]); a.disc(.5, .4, .27, "f2603c"); a.palm(.42, .69, .42, "0b1024", .16, 2); a.palm(.6, .7, .3, "0b1024", -.12, 5); a.rect(0, .69, 1, .71, "0b1024"); a.text(.5, .1, "BISCAYNE", "tube", .1, "ffcf6b", .9); a.text(.5, .79, "JAZZ NIGHTS", "deco", .1, W_, .86); a.text(.5, .87, "ON THE GRASS. BRING A BLANKET.", "geo", .03, "ffcf6b", track=.08); a.text(.5, .93, "THURSDAYS 8 PM  FREE", "geo", .036, W_, track=.08)
@piece("tall", *SH, "e8e4da", 320)
def t_shoe(a): a.pic("geo_field", (0, .0, 1, .62), (.5, .5), 1.2); a.poly([(0, .54), (1, .42), (1, 1), (0, 1)], "1b1b1d"); a.text(.5, .68, "RUN LATE", "black", .15, W_, .9); a.text(.5, .8, "Vento 4. Made for people who said ten minutes.", "sans", .028, "d8d4c8", .86); a.text(.5, .91, "vento", "shrik", .09, "f04a24")
@piece("tall", *SH, "103c2c", 320)
def t_rum(a): a.pic("humming", (0, 0, 1, .72), (.4, .42), 1.02); a.rect(0, .7, 1, 1, "0b2018"); a.text(.5, .79, "Colibrí", "script", .14, "f2c14e"); a.text(.5, .89, "aged nine years, gone by midnight", "ital", .036, W_, .88); a.text(.5, .955, "PLEASE DRINK RESPONSIBLY. 40% ALC. BY VOL.", "sans", .018, "9fb5a6", track=.05)
@piece("tall", *SH, "ffffff", 320)
def t_phone(a): a.grad([(0, "f05a78"), (.5, "f7a35c"), (1, "f9d976")]); a.d.rounded_rectangle((*a.P(.28, .2), *a.P(.72, .76)), .03 * a.h, hexc("101014")); a.pic("koi", (.3, .213, .7, .747), (.42, .5), 1.2); a.text(.5, .11, "Hola again.", "sans", .1, W_, .84); a.text(.5, .86, "unlimited, for less than lunch", "sans", .038, "5a1830", .84); a.text(.5, .93, "hilo mobile", "unb", .04, "5a1830")
@piece("tall", *SH, "12343b", 320)
def t_gala(a): a.rect(.06, .04, .94, .96, "e1b382"); a.rect(.08, .053, .92, .947, "12343b"); [a.poly([(.5, .62), (.5 + math.cos(t) * .4, .62 - math.sin(t) * .4), (.5 + math.cos(t + .07) * .4, .62 - math.sin(t + .07) * .4)], "e1b382") for t in np.arange(.1, math.pi - .1, .157)]; a.disc(.5, .62, .12, "12343b"); a.disc(.5, .62, .1, "e1b382", .008); a.rect(0, .62, 1, 1, "12343b"); a.rect(.06, .62, .08, .96, "e1b382"); a.rect(.92, .62, .94, .96, "e1b382"); a.rect(.06, .947, .94, .96, "e1b382"); a.text(.5, .7, "THE CORAL ROOM", "deco", .075, "e1b382", .74); a.text(.5, .78, "NEW YEAR SUPPER DANCE", "geo", .034, W_, .72, track=.06); a.text(.5, .86, "3 orchestras, 1 sunrise", "ital", .042, "e1b382")
@piece("tall", *SH, "dfe9ec", 320)
def t_bank(a): a.pic("surreal_boat", (0, 0, 1, .74), (.52, .5), 1.4); a.rect(0, .74, 1, 1, W_); a.text(.07, .81, "Money that floats.", "didone", .075, "17402f", .86, a="lm"); a.text(.07, .88, "Checking without the small print.", "light", .031, "17402f", a="lm"); a.text(.07, .945, "BAYFRONT MUTUAL", "sans", .032, "17402f", a="lm", track=.1)
@piece("tall", *SH, "ffffff", 320)
def t_beachclean(a): a.pic("macaw", (0, 0, 1, .66), (.5, .4), 1.25, "riso", ("0f3d8c", "f6f1e0", "f25c54")); a.rect(0, .66, 1, 1, "f6f1e0"); a.text(.5, .75, "PICK IT UP", "bungee", .11, "0f3d8c", .88); a.lines(.5, .84, ["beach clean, first Sunday, 7 am", "bags and coffee on us"], "sans", .034, "f25c54", .042); a.text(.5, .95, "AMIGOS DE LA ARENA", "mono", .028, "0f3d8c")
# ---------------------------------------------------------------- posters pasted on walls, 24 x 36 inches
@piece("poster", *GP, "f2e9d8")
def g_wave(a): [a.d.line([(x * a.w, (.16 + i * .035 + .028 * math.sin(x * 9 + i * .55) * math.exp(-((x - .5) / .28) ** 2) * 3 * (1 - abs(i - 9) / 12)) * a.h) for x in np.linspace(.08, .92, 160)], hexc("1f3fb5"), int(.006 * a.h)) for i in range(19)]; a.text(.5, .87, "OLAS NEGRAS", "syne", .075, "1f3fb5", .86); a.text(.5, .94, "FRI 9 JAN  DOORS 9  THE BOILER, NW 5TH", "mono", .024, "1f3fb5", .86)
@piece("poster", *GP, "f0338c")
def g_iguana(a): a.pic("iguana", (0, .2, 1, .74), (.3, .45), 1.25, "cut", ("191919", "f6e94a")); a.text(.5, .1, "COLD BLOOD", "anton", .16, "f6e94a", .92); a.text(.5, .83, "PUNK MATINEE", "anton", .11, W_, .92); a.text(.5, .93, "SUN 2 PM   5 BANDS   $8   ALL AGES", "cond", .034, "191919", .9)
@piece("poster", *GP, "16a596")
def g_salsa(a): a.pic("dancer", (0, 0, 1, .78), (.4, .45), 1.35, "duo", ("7a0c2e", "ffcf5c")); a.rect(0, .7, 1, 1, "7a0c2e"); a.text(.5, .77, "¡DESCARGA!", "bowl", .12, "ffcf5c", .92); a.text(.5, .87, "ORQUESTA CALLE NUEVE Y MEDIA", "cond", .04, W_, .9); a.text(.5, .94, "SÁBADO 10 PM   SALÓN LUCERO", "cond", .036, "ffcf5c", .9)
@piece("poster", *GP, "101014")
def g_techno(a): g = rng("t"); [a.rect(x / 9 + .01, .06 + y / 14 * .84, x / 9 + .1, .06 + y / 14 * .84 + .05, "d8ff36") for x in range(9) for y in range(10) if g.random() < (.15 + .75 * abs(math.sin(x * .8 + y * .45)))]; a.text(.5, .77, "SUBTROPIC", "unb", .1, W_, .9); a.lines(.05, .85, ["23:00 - 08:00", "WAREHOUSE 27, REAR DOOR", "NO PHOTOS. DRINK WATER."], "mono", .026, "d8ff36", .035, a="lm")
@piece("poster", *GP, "f7f3ea")
def g_art(a): a.pic("face_style", (.08, .06, .92, .66), (.52, .45), 1.1, "dots", ("e0382a", "f7f3ea")); a.text(.08, .74, "FACES", "black", .12, K_, .84, a="lm"); a.lines(.08, .83, ["group show, 14 painters", "Galería Norte, 26th St", "opens Sat 6 pm, cheap wine"], "sans", .03, K_, .04, a="lm")
@piece("poster", *GP, "ffcc00")
def g_wrestle(a): [a.poly([(.5, .42), (.5 + math.cos(t) * 1.6, .42 + math.sin(t) * 1.1), (.5 + math.cos(t + .13) * 1.6, .42 + math.sin(t + .13) * 1.1)], "f58a07") for t in np.arange(0, 6.28, .26)]; a.pic("shutter_2", (.1, .2, .9, .64), (.5, .45), 1.1, "dots", ("1b1b1b", "fff3c0"), "disc"); a.text(.5, .1, "LUCHA LIBRE", "bungee", .13, "c4161c", .92, out=W_, ow=.07); a.text(.5, .73, "EL BÚHO", "anton", .16, K_, .9); a.text(.5, .84, "VS. DOCTOR MAREA", "anton", .075, "c4161c", .9); a.text(.5, .94, "DOM 11 ENE  GIMNASIO FLAGLER OESTE  $15", "cond", .032, K_, .9)
@piece("poster", *GP, "e9e0cf")
def g_missing(a): a.pic("face_warm", (.12, .1, .88, .6), (.5, .42), 1.4, "dots", (K_, "e9e0cf")); a.text(.5, .7, "WHO WAS", "type", .085, K_, .8); a.text(.5, .78, "ADELA?", "type", .1, K_, .8); a.text(.5, .89, "a true story podcast, 8 parts", "type", .034, "a3211b", .84)
@piece("poster", *GP, "ff6b35")
def g_food(a): a.pic("market", (.0, .28, 1, .86), (.42, .5), 1.4, "riso", ("0b4f6c", "fff1d0", "ff6b35")); a.text(.5, .11, "MERCADO", "ultra", .13, "fff1d0", .92); a.text(.5, .21, "NOCTURNO", "ultra", .1, "0b4f6c", .92); a.text(.5, .925, "40 stands, last Friday, 6 till the rice is gone", "sans", .028, "fff1d0", .92)
@piece("poster", *GP, "2b2d6e")
def g_surf(a): a.pic("shutter_3", (0, 0, 1, .72), (.5, .5), 1.2, "duo", ("16184a", "ffb3c7")); a.text(.5, .8, "LONG PERIOD", "right", .11, "ffb3c7", .9); a.text(.5, .89, "surf films on a bedsheet", "ital", .046, W_, .88); a.text(.5, .95, "WED 8 PM  LOT 14", "geo", .032, "ffb3c7", track=.1)
@piece("poster", *GP, "f5f1e6")
def g_type(a): [a.text(.5, .11 + i * .155, "RENT", "anton", .19, c, .96) for i, c in enumerate(("1b1b1b", "1b1b1b", "e0382a", "1b1b1b", "1b1b1b"))]; a.text(.5, .87, "IS NOT A PERSONALITY", "sans", .05, K_, .92); a.text(.5, .94, "tenants' meeting, Tuesday 7 pm, the library", "sans", .026, K_, .9)
@piece("poster", *GP, "18604b")
def g_plant(a): a.pic("hibiscus", (.1, .16, .9, .7), (.62, .4), 1.6, None, mask="arch"); a.text(.5, .09, "Jungle Sale", "shrik", .1, "f8e7a1", .9); a.lines(.5, .78, ["ferns, orchids, things that climb", "Saturday 9 to 2"], "sans", .036, W_, .05, fit=.88); a.text(.5, .92, "VIVERO DOÑA INÉS", "sans", .034, "f8e7a1", track=.1)
@piece("poster", *GP, "e8dcff")
def g_synth(a): a.grad([(0, "24104f"), (.6, "c2308f"), (.62, "ff9a5a")], 0, .62); a.disc(.5, .5, .2, "ffd36b"); [a.rect(.2, .5 + .024 * i, .8, .5 + .024 * i + .0022 * (i + 1), "e0607a") for i in range(1, 5)]; a.rect(0, .62, 1, 1, "0f0a26"); [a.line(.5 + (x - .5) * .3, .62, .5 + (x - .5) * 3.2, 1, "ff4fc3", .003) for x in np.linspace(-.6, 1.6, 23)]; [a.line(0, .62 + .38 * t ** 2.2, 1, .62 + .38 * t ** 2.2, "ff4fc3", .003) for t in np.linspace(.12, 1, 9)]; a.text(.5, .13, "Neón Lejano", "swash", .16, W_, .9); a.rect(.14, .84, .86, .93, "0f0a26"); a.text(.5, .885, "THE VIOLET ROOM  SAT", "geo", .046, "ffd36b", .68)
@piece("poster", *GP, "d9d4c7")
def g_bill(a): a.rect(.05, .035, .95, .965, "16161a"); a.rect(.065, .045, .935, .955, "d9d4c7"); a.text(.5, .12, "BOXING", "ultra", .13, "16161a", .82); a.text(.5, .22, "12 ROUNDS UNDER THE OVERPASS", "cond", .036, "a3211b", .8); a.text(.5, .4, "KID ALMENDRA", "anton", .12, "a3211b", .82); a.text(.5, .5, "vs", "ital", .07, "16161a"); a.text(.5, .61, "“SLOW” MO FELDT", "anton", .12, "16161a", .82); [a.text(.5, .73 + i * .045, t, "cond", .034, "16161a", .8) for i, t in enumerate(("IRMA CRUZ  vs  PAT O'DELL", "THE TWINS  vs  EACH OTHER"))]; a.text(.5, .89, "THUR JAN 22   7:30 PM   RINGSIDE $40", "cond", .036, "a3211b", .8)
@piece("poster", *GP, "ffffff")
def g_cat(a): a.pic("shutter_7", (0, 0, 1, .7), (.5, .5), 1.05, "riso", ("3b1d6e", "ffe5d0", "ff8f3f")); a.rect(0, .7, 1, 1, "3b1d6e"); a.text(.5, .79, "GATO", "bowl", .15, "ff8f3f", .8); a.text(.5, .9, "new album. nine lives, ten songs.", "sans", .036, W_, .9)
@piece("poster", *GP, "8ecae6")
def g_vote(a): a.rect(0, 0, 1, .5, "d62828"); a.text(.5, .25, "SHADE", "anton", .3, W_, .9); a.text(.5, .66, "FOR EVERY BUS STOP", "anton", .12, "14213d", .9); a.palm(.5, .985, .17, "14213d", .08, 9); a.text(.5, .74, "ask your commissioner about trees", "sans", .032, "14213d", .88)
@piece("poster", *GP, "f3efe2")
def g_koi(a): a.pic("koi", (.0, .0, 1, .8), (.34, .5), 1.35, "cut", ("0f1c2e", "f0683c")); a.text(.5, .87, "still water", "didone", .1, "0f1c2e", .9); a.text(.5, .945, "PRINTS BY N. ODERO, UNTIL MARCH", "geo", .026, "0f1c2e", .88, track=.05)
@piece("poster", *GP, "1d1d1f")
def g_octo(a): a.pic("octopus", (0, .1, 1, .8), (.5, .45), 1.25, "duo", ("1d1d1f", "b9f2e4")); a.text(.5, .1, "8 ARMS", "bebas", .17, "b9f2e4", .9); a.text(.5, .84, "0 RHYTHM", "bebas", .16, "b9f2e4", .9); a.text(.5, .945, "COMEDY  THURSDAYS  BASEMENT OF LA TROYA", "cond", .028, W_, .9)
@piece("poster", *GP, "f9c80e")
def g_fair(a): a.disc(.5, .46, .27, "ea3546", .02); [(a.line(.5, .46, .5 + math.cos(t) * .4, .46 + math.sin(t) * .27, "ea3546", .008), a.disc(.5 + math.cos(t) * .4, .46 + math.sin(t) * .27, .032, c)) for t, c in zip(np.arange(0, 6.2, math.pi / 5), ["662e9b", "43bccd", "ea3546", "f86624", W_] * 2)]; a.poly([(.5, .46), (.32, .8), (.37, .8)], "662e9b"); a.poly([(.5, .46), (.63, .8), (.68, .8)], "662e9b"); a.text(.5, .1, "BAY FAIR", "right", .15, "662e9b", .9); a.text(.5, .87, "rides, corn, regret", "script", .06, "ea3546"); a.text(.5, .95, "JAN 16 TO 25", "sans", .038, "662e9b", track=.1)
# ---------------------------------------------------------------- letter-size paper on poles, doors, walls
def flyer(name, bg, head, body, col=K_, k="black", tabs=None, pic=None, ink=K_):
    @piece("flyer", *FL, bg)
    def f(a):
        y = .12
        for t in head: a.text(.5, y, t, k, .16, col, .88); y += .145
        if pic: a.pic(pic[0], (.14, y - .05, .86, y + .37), pic[1], pic[2], "dots", (ink, hexc(bg))); y += .43
        for t in body: a.text(.5, y, t, "sans", .052, ink, .88); y += .068
        if tabs: [(a.line(i / 9, .84, i / 9, 1, "8a867c", .004), a.text((i + .5) / 9, .92, tabs, "sans", .034, ink, rot=90)) for i in range(9)]
    f.__name__ = name; PIECES[-1] = (name,) + PIECES[-1][1:]
flyer("f_cat", "f6f4ee", ["LOST CAT"], ["answers to Mofongo, or cheese", "305-555-0129"], "b3202c", pic=("shutter_7", (.5, .5), 1.1))
flyer("f_move", "f7e86a", ["2 MEN", "1 TRUCK"], ["same day, same two men", "", "305-555-0151"], tabs="555-0151"); flyer("f_room", "f4f2ec", ["ROOM", "FOR RENT"], ["$1,150, AC, no drama", "near the Brickell loop"], "1c3a8a", tabs="555-0194"); flyer("f_guitar", "bfe3c8", ["GUITAR", "LESSONS"], ["all ages, first one free", "", "patient teacher"], k="chalk", tabs="555-0110")
flyer("f_yard", "ff9f45", ["YARD SALE", "SATURDAY"], ["8 to noon", "", "everything must go,", "including the parrot cage"], k="marker"); flyer("f_dog", "f5f3ec", ["FOUND DOG"], ["small, loud, wearing a scarf", "305-555-0186"], k="marker", pic=("iguana", (.2, .4), 2.)); flyer("f_cash", "ffe23a", ["WE BUY", "OLD CARS"], ["RUNNING OR NOT", "", "305-555-0133"], "b3202c", "anton"); flyer("f_yoga", "f0dce8", ["Yoga on", "the sand"], ["sunrise, by the 10th St tower", "", "pay what you can"], "7a2c62", "script")
flyer("f_notice", "f8f7f3", ["NOTICE"], ["WATER WILL BE SHUT OFF", "TUESDAY 9 AM TO 1 PM", "", "Fill a pot tonight.", "", "The management"], k="sans"); flyer("f_band", "a7d8f0", ["DRUMMER", "WANTED"], ["must own drums,", "must own van", "", "no jazz (sorry)"], k="rock", tabs="555-0107"); flyer("f_english", "fbfaf5", ["INGLÉS", "YA"], ["clases gratis, lunes y miércoles", "7 pm, sala 3, la biblioteca"], "0f6b4f", "bowl", tabs="555-0172"); flyer("f_paint", "f3b5c0", ["OPEN", "STUDIOS"], ["2nd Saturday, 6 to 11", "", "follow the pink arrows"], "2b1b4d", "bungee")
# ---------------------------------------------------------------- letting signs, boards and banners
@piece("board_s", *LS, "f7f6f1")
def l_lease(a): a.rect(0, 0, 1, .34, "b3202c"); a.text(.5, .18, "FOR LEASE", "black", .25, W_, .9); a.text(.5, .5, "RETAIL  1,850 SF", "cond", .15, K_, .9); a.text(.5, .75, "305-555-0121", "anton", .22, K_, .9); a.text(.5, .93, "CORDERO & LYNE REALTY", "sans", .06, "6b675f", track=.08)
@piece("board_s", *LS, "0f4c5c")
def l_rent(a): a.text(.5, .24, "FOR RENT", "anton", .34, W_, .9); a.text(.5, .52, "1 AND 2 BEDROOMS", "sans", .11, "f2c14e", .86); a.text(.5, .76, "305-555-0168", "sans", .17, W_, .88); a.line(.08, .63, .92, .63, "f2c14e", .012)
@piece("board_s", *LS, "f7d21e")
def l_seal(a): a.text(.5, .22, "SE RENTA", "black", .26, K_, .9); a.text(.5, .47, "local comercial", "chalk", .18, K_); a.rect(.08, .6, .92, .92, W_); a.text(.5, .77, "305-555-0155", "marker", .2, "1c3a8a", .8)
@piece("board_s", *LS, "ffffff")
def l_sale(a): a.rect(0, 0, .3, 1, "14315c"); a.text(.15, .5, "FOR SALE", "anton", .3, W_, rot=90, fit=.56); a.text(.65, .24, "MIMOSA", "yes", .19, "14315c", .62); a.text(.65, .42, "PROPERTIES", "geo", .09, "14315c", track=.2); a.text(.65, .66, "0.31 ACRE, T6-8", "cond", .11, K_); a.text(.65, .85, "305-555-0103", "cond", .16, "c4161c", .64)
@piece("board_s", *LS, "e8e5dc")
def l_tow(a): a.rect(0, 0, 1, .3, "c4161c"); a.text(.5, .16, "TOW AWAY ZONE", "black", .17, W_, .92); a.lines(.5, .44, ["CUSTOMER PARKING ONLY", "ALL OTHERS TOWED AT", "OWNER'S EXPENSE"], "cond", .13, "c4161c", .15, fit=.9); a.text(.5, .9, "24 HRS   305-555-0199", "sans", .075, K_, .88)
@piece("board_s", *LS, "ffffff")
def l_camera(a): a.rect(.02, .03, .98, .97, "1c3a8a"); a.rect(.04, .06, .96, .94, W_); a.d.rounded_rectangle((*a.P(.09, .36), *a.P(.3, .6)), .03 * a.h, hexc("1c3a8a")); a.poly([(.3, .43), (.37, .37), (.37, .59), (.3, .53)], "1c3a8a"); a.lines(.67, .3, ["SMILE", "24 HOUR", "VIDEO"], "black", .16, "1c3a8a", .2, fit=.52)
@piece("board_s", *LS, "3d3a36")
def l_valet(a): a.text(.5, .34, "VALET", "yes", .34, "ecd9a8", .84, track=.06); a.line(.2, .55, .8, .55, "ecd9a8", .01); a.text(.5, .75, "$25   KEYS WITH THE HOST", "geo", .1, W_, .86)
@piece("board_s", *LS, "f1efe8")
def l_hire(a): a.text(.5, .26, "HELP WANTED", "marker", .22, "c4161c", .92); a.text(.5, .58, "cook + dishwasher", "chalk", .2, K_, .9); a.text(.5, .83, "ask for Rosa", "chalk", .19, "1c3a8a")
@piece("banner", *BN, "ffffff")
def b_leasing(a): a.grad([(0, "0b7a75"), (1, "0a5f6d")]); a.text(.33, .42, "NOW LEASING", "sans", .52, W_, .58); a.text(.33, .8, "studios to 3 bedrooms, two months free", "light", .15, "d7f3ee", .58); a.rect(.66, 0, 1, 1, "f2603c"); a.text(.83, .5, "305-555-0147", "cond", .34, W_, .3)
@piece("banner", *BN, "c4161c")
def b_opening(a): a.text(.5, .4, "GRAND OPENING", "bungee", .56, "ffd400", .92); a.text(.5, .82, "GRAN APERTURA   FREE COFFEE UNTIL THE MACHINE BREAKS", "sans", .13, W_, .9)
@piece("banner", *BN, "f4f1e8")
def b_event(a): a.pic("letter_ground", (0, 0, .26, 1), (.5, .5), 1.); a.pic("letter_ground", (.86, 0, 1, 1), (.3, .5), 1.); a.text(.56, .38, "OPEN STUDIOS WEEKEND", "syne", .4, K_, .54); a.text(.56, .74, "10 warehouses, 90 artists, one toilet", "ital", .2, "c2187a", .54)
@piece("banner", *BN, "1d2a5b")
def b_space(a): a.text(.27, .5, "WAREHOUSE", "anton", .62, W_, .46); a.text(.72, .34, "FOR LEASE  12,000 SF", "cond", .28, "ffd23f", .46); a.text(.72, .7, "305-555-0121", "cond", .36, W_, .44)
# ---------------------------------------------------------------- menus in lit cases and on boards
def menu(name, bg, title, tk, ink, acc, rows, chalk=False):
    @piece("menu", *MN, bg, 45)
    def f(a):
        k, k2 = ("chalk", "chalk") if chalk else ("play", "light"); a.text(.5, .095, title, tk, .1, acc, .84); a.line(.14, .165, .86, .165, acc, .004); y = .215
        for t, p in rows:
            if p is None: a.text(.5, y + .012, t, k, .04, acc); y += .058
            else: a.text(.08, y, t, k2, .034 if chalk else .029, ink, .66, a="lm"); a.text(.92, y, p, k2, .034 if chalk else .029, ink, a="rm"); y += .043
        a.text(.5, .955, "18% service added. Ask about nuts.", k2, .02, ink)
    f.__name__ = name; PIECES[-1] = (name,) + PIECES[-1][1:]
menu("m_sea", "faf6ec", "Casa Bruma", "didone", K_, "1c4f7a", [("RAW", None), ("Oysters, half dozen", "24"), ("Snapper ceviche, lime, corn", "19"), ("Tuna, avocado, sesame", "21"), ("FROM THE GRILL", None), ("Octopus, smoked paprika", "26"), ("Whole snapper for two", "62"), ("Skirt steak, chimichurri", "38"), ("Lobster, butter, no shame", "71"), ("SIDES", None), ("Yuca fries", "9"), ("Tomatoes, sea salt", "12"), ("SWEET", None), ("Key lime pie", "11"), ("Flan of the house", "10")])
menu("m_cuban", "f7e9c8", "Ventanita Luz", "script", "3a1c10", "b3202c", [("CAFÉ", None), ("Cafecito", "1.75"), ("Colada, to share", "3.25"), ("Cortadito", "2.75"), ("Café con leche", "4.00"), ("PAN", None), ("Tostada con mantequilla", "3.50"), ("Pan con bistec", "11.50"), ("Medianoche", "10.75"), ("Media luna", "3.00"), ("FRITURAS", None), ("Croqueta de jamón", "1.50"), ("Empanada de carne", "4.25"), ("Pastelito de guayaba", "2.50")])
menu("m_chalk", "23282a", "TODAY", "chalk", "ece8da", "ffd166", [("Grouper sandwich", "17"), ("Shrimp tacos (3)", "16"), ("Mango gazpacho", "9"), ("Conch fritters", "13"), ("Rice & beans", "7"), ("DRINKS", None), ("Frozen passion fruit", "14"), ("Cold beer", "6"), ("Colder beer", "7"), ("Coconut, whole", "10"), ("HAPPY HOUR", None), ("4 to 7, all smiles", "½")], True)
menu("m_brunch", "f3d9d2", "BRUNCH ALL DAY", "right", "4a2430", "c2305a", [("Eggs any way but raw", "14"), ("Avocado toast, yes, still", "16"), ("Lemon ricotta pancakes", "17"), ("Burger, pickles, fries", "19"), ("Chopped salad", "18"), ("BOTTOMLESS", None), ("Mimosas, 90 minutes", "35"), ("Bloody Mary, one is enough", "15"), ("COFFEE", None), ("Flat white", "5.5"), ("Iced, large", "6")])
menu("m_drinks", "14323a", "Las Horas", "yes", "f0e4c4", "f2a65a", [("COCKTAILS", None), ("Mojito, mint from the yard", "17"), ("Old Havana daiquiri", "18"), ("Smoked negroni", "19"), ("Guava spritz", "17"), ("Two-person fishbowl", "42"), ("WINE BY THE GLASS", None), ("Albariño", "15"), ("Rosé, very pale", "14"), ("Malbec", "15"), ("BITES", None), ("Olives", "8"), ("Pork belly buns", "16")])
menu("m_pizza", "fdfbf4", "Pizza Quattro Venti", "swash", "2a2a2a", "0f6b3f", [("ROSSE", None), ("Margherita", "16"), ("Diavola", "19"), ("Anchovy, caper, brave", "18"), ("BIANCHE", None), ("Four cheeses, one night", "20"), ("Potato, rosemary", "17"), ("BY THE SLICE", None), ("Cheese", "4"), ("Pepperoni", "5"), ("Slice + soda", "7"), ("DOLCE", None), ("Tiramisù", "10")])
# ---------------------------------------------------------------- cards on shop doors
def card(name, bg, rows):
    @piece("card", *DR, bg)
    def f(a): [a.text(.5, y, t, k, s, c, .86) for t, k, s, c, y in rows]
    f.__name__ = name; PIECES[-1] = (name,) + PIECES[-1][1:]
R = "c4161c"; N = "1c3a8a"
card("c_open", "c4161c", [("OPEN", "black", .34, W_, .38), ("ABIERTO", "sans", .15, W_, .7)]); card("c_hours", "f7f5ee", [("HOURS", "black", .13, K_, .12)] + [(t, "mono", .062, K_, .27 + i * .085) for i, t in enumerate(("MON-THU 10-7", "FRI     10-9", "SAT     11-9", "SUN     12-6"))] + [("no refunds on ice cream", "chalk", .075, R, .72)]); card("c_back", "ffe36e", [("Back in", "chalk", .2, N, .2), ("10 min", "chalk", .28, N, .45), ("(real minutes)", "chalk", .12, N, .72)])
card("c_sale", "ffffff", [("SALE", "anton", .42, R, .33), ("30-50%", "anton", .26, K_, .7)]); card("c_noshirt", "f7f5ee", [("NO SHIRT", "sans", .14, K_, .2), ("NO SHOES", "sans", .14, K_, .38), ("NO SERVICE", "sans", .14, R, .56), ("dogs welcome", "chalk", .12, N, .8)]); card("c_closed", "2b2b2e", [("SORRY", "deco", .16, "ecd9a8", .25), ("WE'RE", "deco", .13, "ecd9a8", .43), ("CLOSED", "deco", .22, "ecd9a8", .65)])

# ---------------------------------------------------------------- brown paper and old newspaper inside the windows of an empty shop
@piece("paper", 360, 560, (1.2, 1.8), "b98f5e")
def p_kraft(a):
    g = rng("kraft"); [a.line(g.uniform(0, 1), 0, g.uniform(0, 1), 1, c, .0016) for c in ["a67d4e", "c9a272"] * 14]; [a.rect(x, 0, x + .004, 1, "8f6a40") for x in (.34, .69)]; [a.poly([(x - .05, y), (x + .06, y - .012), (x + .07, y + .022), (x - .045, y + .034)], "d8cdb0") for x, y in ((.34, .12), (.34, .5), (.69, .3), (.69, .82), (.08, .02), (.9, .03))]
@piece("paper", 360, 560, (1.2, 1.8), "cfcabb")
def p_news(a):
    g = rng("news")
    for x in (0, .5):
        for y in (0, .34, .68):
            c = int(g.integers(196, 216)); a.rect(x, y, x + .5, y + .34, (c, c - 5, c - 19)); a.text(x + .25, y + .035, ["The Causeway Post", "Diario de la Bahía"][int(g.integers(2))], "didone", .03, "3a3935", .42); a.text(x + .25, y + .075, ["RAIN EXPECTED, AGAIN", "BRIDGE STUCK OPEN", "IGUANA ELECTED", "MANGO PRICES HOLD"][int(g.integers(4))], "cond", .03, "3a3935", .44); a.rect(x + .04, y + .1, x + .24, y + .2, "8d897d")
            [a.rect(x + .04 + .148 * k, y + .215 + r * .0085, x + .04 + .148 * k + .13 * g.uniform(.8, 1), y + .219 + r * .0085, "9a968a") for k in range(3) for r in range(13)]; [a.rect(x + .27, y + .105 + r * .0085, x + .27 + .19 * g.uniform(.8, 1), y + .109 + r * .0085, "9a968a") for r in range(11)]

# ================================================================ ink: tags, throw-ups, drips, stickers (colour with soft alpha)
INK = []
def warp(m, g, amp, cell):
    h, w = m.shape; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); f = lambda: ndimage.zoom(g.normal(0, 1, (max(3, h // cell + 2), max(3, w // cell + 2))), (h / max(3, h // cell + 2), w / max(3, w // cell + 2)), order=3)[:h, :w]
    return ndimage.map_coordinates(m, [yy + f() * amp, xx + f() * amp], order=1, mode="constant")
def tagged(word, k, col, g, w=380, h=190, tool="can", extra=""):
    """A hand with a can or a fat marker: letters joined, slanted, uneven, run dry at the ends, mist and runs. col = the paint"""
    S = 3; W, H = w * S, h * S; L = Image.new("L", (W, H)); d = ImageDraw.Draw(L); px = H * .62; f = font(k, px)
    while sum(f.getlength(c) * .86 for c in word) > W * .74: px *= .94; f = font(k, px)
    x = (W - sum(f.getlength(c) * .86 for c in word)) / 2; base = H * .5
    for i, c in enumerate(word):
        s = 1 + g.normal(0, .12) + (.28 if i == 0 else 0); q = font(k, px * s); t = Image.new("L", (int(px * 2.2), int(px * 2.2))); ImageDraw.Draw(t).text((t.width / 2, t.height / 2), c, 255, q, "mm"); t = t.rotate(g.normal(5, 6), Image.BICUBIC); L.paste(255, (int(x + f.getlength(c) * .43 - t.width / 2), int(base - t.height / 2 + g.normal(0, H * .03) - i * H * .012)), t); x += f.getlength(c) * .86
    r = max(2, int(H * (.011 if tool == "can" else .016)))
    def stroke(P, r1=1.):
        P = np.array(P, float) * (W, H); t = np.linspace(0, 1, 260)[:, None]; n = len(P) - 1; c = sum(math.comb(n, i) * (1 - t) ** (n - i) * t ** i * P[i] for i in range(n + 1)); [d.ellipse((a - q, b - q, a + q, b + q), 255) for (a, b), q in zip(c, r * r1 * (1.35 - np.linspace(0, .9, 260)))]
    if "_" in extra: stroke([(.12, .84), (.4, .74), (.7, .88), (.93, .7)], 1.5)
    if "=" in extra: stroke([(.2, .82), (.6, .8), (.88, .74)]); stroke([(.26, .9), (.6, .88), (.84, .82)])
    if ">" in extra: stroke([(.84, .55), (.97, .5), (.98, .2)]); stroke([(.94, .28), (.98, .2)]); stroke([(1., .3), (.98, .2)])
    if "o" in extra: stroke([(.4, .12), (.45, .02), (.62, .02), (.6, .16), (.44, .2), (.4, .12)], .8)
    if "*" in extra: [stroke([(.1 - a, .24 - b * 2), (.1 + a, .24 + b * 2)], .7) for a, b in ((.03, 0), (.012, .045), (-.02, .04))]
    m = warp(np.asarray(L, np.float32) / 255, g, H * .012, H // 5)
    if tool == "can":
        fine = ndimage.gaussian_filter(m, S * .9); mist = ndimage.gaussian_filter(m, S * 6.) * .33; sp = (g.random((H, W)) < ndimage.gaussian_filter(m, S * 9.) * .05).astype(np.float32); sp = ndimage.gaussian_filter(sp, S * .45) * 3; a = 1 - (1 - (fine * 1.15).clip(0, 1) * (.82 + .3 * noise(H, W, 30, g))) * (1 - mist * noise(H, W, 5, g) * 1.4) * (1 - sp.clip(0, .8))
        run = Image.new("L", (W, H)); dr = ImageDraw.Draw(run); ys, xs = np.nonzero(m > .8)
        for _ in range(int(g.integers(2, 7))):
            i = int(g.integers(len(xs))); X, Y = float(xs[i]), float(ys[i]); l = g.uniform(.1, .4) * H; z = g.uniform(1.4, 2.8); dr.line([(X + math.sin(t * 3) * 1.5, Y + l * t) for t in np.linspace(0, 1, 12)], 235, int(z * 1.6)); dr.ellipse((X - z * 1.3, Y + l - z * 2, X + z * 1.3, Y + l + z * 1.5), 245)
        a = np.maximum(a, ndimage.gaussian_filter(np.asarray(run, np.float32) / 255, 1.2))
    else:
        th = g.normal(-.35, .1); yy, xx = np.mgrid[0:H, 0:W]; dry = noise(H, W, 3, g) * .5 + .5 * noise(H, W, 9, g); a = ndimage.gaussian_filter(m, S * .5) * np.where(noise(H, W, 60, g) > .74, (.55 + dry).clip(.45, .96), .96)
    c = np.array(hexc(col), np.float32) * (1 + .06 * (noise(H, W, 40, g)[..., None] - .5)); im = np.dstack([c.clip(0, 255), a.clip(0, 1) * 255]).astype(np.uint8); return shrink(im, w, h)
def shrink(im, w, h):
    """colour weighted by its cover, so that no dark rim appears in the small mipmaps"""
    q = np.asarray(im, np.float32); a = q[..., 3:] / 255; k = np.dstack([q[..., :3] * a, a]); k = np.stack([np.asarray(Image.fromarray(k[..., i]).resize((w, h), Image.BOX if im.shape[1] % w == 0 else Image.LANCZOS)) for i in range(4)], -1); c = k[..., :3] / np.maximum(k[..., 3:], 1e-3)
    return np.dstack([c, k[..., 3] * 255]).clip(0, 255).astype(np.uint8)
def throwup(word, k, fill, line, hi, g, w=620, h=320):
    """Two colours and an outline, done in four minutes: swollen letters that lean on each other, fill that does not reach the edge"""
    S = 2; W, H = w * S, h * S; px = H * .74; f = font(k, px); adv = lambda f: sum(f.getlength(c) for c in word) * .8
    while adv(f) > W * .84: px *= .95; f = font(k, px)
    x = (W - adv(f)) / 2; out = np.zeros((H, W, 4), np.float32); ln = max(6, H * .022)
    def lay(m, c): a = m.clip(0, 1)[..., None]; out[..., :3] = out[..., :3] * (1 - a) + np.array(hexc(c), np.float32) * a; out[..., 3:] = 1 - (1 - out[..., 3:]) * (1 - a)
    for i, c in enumerate(word):
        L = Image.new("L", (W, H)); t = Image.new("L", (int(px * 2), int(px * 2))); ImageDraw.Draw(t).text((px, px), c, 255, f, "mm"); t = t.rotate(g.normal(0, 7), Image.BICUBIC); L.paste(255, (int(x + f.getlength(c) * .5 - px), int(H * .5 - px + g.normal(0, H * .025))), t); x += f.getlength(c) * .8
        m = np.asarray(L, np.float32) / 255; b = warp((ndimage.gaussian_filter(m, H * .02) > .3).astype(np.float32), g, H * .01, H // 4); dist = ndimage.distance_transform_edt(b > .5); od = ndimage.distance_transform_edt(b <= .5); body = 1 / (1 + np.exp(-(dist - od) / 1.6)); edge = np.exp(-(((dist - od) / ln) ** 4))
        sh = np.roll(np.roll(body, int(H * .035), 0), int(-H * .03), 1); sh[:int(H * .035)] = 0; lay(ndimage.gaussian_filter(np.maximum(sh, body), 1.5), line); patch = (noise(H, W, 34, g) * .7 + .55).clip(0, 1); lay(ndimage.gaussian_filter(body * (dist > ln * .5), 2.) * (.86 + .14 * np.sin((np.mgrid[0:H, 0:W][0] + noise(H, W, 60, g) * 40) * 2 * math.pi / (H * .085))) * patch.clip(.8, 1), fill); lay(edge * .97, line)
        yy = np.linspace(0, 1, H)[:, None]; lay(np.exp(-(((dist - ln * 2.1) / (ln * .35)) ** 4)) * (yy < .42) * .9 * (np.roll(dist, -int(ln), 1) < dist + 2), hi)
    out[..., 3] = 1 - (1 - out[..., 3]) * (1 - ndimage.gaussian_filter(out[..., 3], H * .02) * .22 * noise(H, W, 5, g)); void = out[..., :3].sum(-1) < 1; out[void, :3] = hexc(line); out[..., 3] *= 255; return shrink(out, w, h)
for i, (wd, k, c, t, e) in enumerate([("Kosma", "hand", "14141a", "can", "_*"), ("VELA", "hand2", "e8e6e0", "can", "="), ("nubio", "hand", "c4161c", "can", ">"), ("REXA", "hand", "1c2f9c", "can", "o_"), ("Sola7", "hand2", "14141a", "mark", "_"), ("MIKO", "hand", "7a1fa0", "can", "="), ("ondra", "hand2", "14141a", "can", "*"), ("ZEA", "hand", "f05a1a", "can", "_o"), ("Brujo", "hand", "14141a", "mark", ">"), ("LOKAL", "hand2", "0f7a4a", "can", "_"),
        ("tiva", "hand", "e8e6e0", "can", "o"), ("QUAY", "rock", "14141a", "mark", ""), ("DEMO", "hand", "e63aa0", "can", "=*"), ("sur95", "hand2", "1c2f9c", "mark", "_"), ("Cael", "hand", "9aa0a4", "can", ">_"), ("PIXO", "marker", "14141a", "can", ""), ("noche", "hand2", "14141a", "can", "="), ("RAYA", "hand", "d8c21a", "can", "*_"), ("OLA", "marker", "1590c0", "can", "_"), ("Fenn", "hand", "14141a", "can", "o")]): INK.append(("tag_%02d" % i, "tag", (1.5, .75), lambda g, a=(wd, k, c), t=t, e=e: tagged(*a, g, tool=t, extra=e)))
for i, a in enumerate([("NUBE", "bowl", "d9dde0", "14141a", "ffffff"), ("SOLO", "bowl", "f06ab0", "2a1050", "ffffff"), ("ZEKO", "bungee", "58c4e0", "10203c", "ffffff"), ("RIO", "bowl", "f6e13a", "b0141c", "ffffff"), ("MAK", "bowl", "e9e6de", "0f5a3c", "ffffff")]): INK.append(("throw_%d" % i, "throw", (2.9, 1.5), lambda g, a=a: throwup(*a, g)))
def sticker(i, g):
    """Vinyl and paper labels as they collect on poles: slaps, name tags, bands, shops. Some are half torn off."""
    P = ["e0382a", "1c3a8a", "f2b61c", "0f7a5a", "f05aa0", "14141a", "f4f1e8", "28a0c8", "f07820", "6a2fa0"]; c = P[int(g.integers(10))]; t = W_ if c not in ("f4f1e8", "f2b61c") else K_; K = 120; form = i % 8; w, h = [(K, K), (K, int(K * .68)), (K, K), (K, int(K * .3)), (K, int(K * .68)), (K, K), (int(K * .7), K), (K, int(K * .5))][form]
    a = Art(w, h, c); m = Image.new("L", (a.w, a.h)); d = ImageDraw.Draw(m); n = i // 8
    if form == 0: d.ellipse((2, 2, a.w - 3, a.h - 3), 255); a.disc(.5, .5, .44, t, .025); a.text(.5, .5, ["SAL", "OLA", "305", "MAR", "ZUM", "AYE"][n % 6], ["black", "shrik", "anton", "syne", "bungee", "fat"][n % 6], .4, t, .72)
    if form == 1: d.rounded_rectangle((0, 0, a.w - 1, a.h - 1), 14, 255); a.im.paste((196, 22, 28), (0, 0, a.w, a.h)); a.rect(.04, .36, .96, .9, W_); a.text(.5, .19, "HELLO my name is", "sans", .19, W_, .8); a.text(.5, .62, ["Kosma", "NUBE", "Brujo", "tiva", "ZEA", "Miko"][n % 6], "hand", .56, K_, .84, rot=float(g.normal(3, 3)))
    if form == 2: d.rectangle((0, 0, a.w, a.h), 255); a.pic(["octopus", "jaguar", "koi", "iguana", "shutter_2", "shutter_5"][n % 6], (0, 0, 1, 1), [(.5, .4), (.5, .4), (.42, .5), (.2, .3), (.5, .4), (.5, .4)][n % 6], 1.5, "cut", (c, "f4f1e8" if c != "f4f1e8" else "14141a"))
    if form == 3: d.rectangle((0, 0, a.w, a.h), 255); a.text(.5, .52, ["THE VIOLET ROOM", "OLAS NEGRAS", "SUBTROPIC", "SKATE THE MEDIAN", "NO SLEEP TILL HIALEAH", "GATO"][n % 6], "anton", .72, t, .92)
    if form == 4: d.rounded_rectangle((0, 0, a.w - 1, a.h - 1), 20, 255); a.text(.5, .38, ["Cafetal", "Palmito", "Vivero", "Mareo", "Lucero", "Norte"][n % 6], "script", .42, t, .84); a.text(.5, .77, ["COFFEE", "JUICE", "PLANTS", "SURF CO", "RECORDS", "PRINT SHOP"][n % 6], "sans", .16, t, track=.12)
    if form == 5: q = [(.5 + (.49 if j % 2 else .36) * math.sin(j * math.pi / 12), .5 - (.49 if j % 2 else .36) * math.cos(j * math.pi / 12)) for j in range(24)]; d.polygon([(x * a.w, y * a.h) for x, y in q], 255); a.text(.5, .5, ["YES!", "WOW", "FREE", "¡YA!", "HOT", "NEW"][n % 6], "bowl", .3, t, .62, rot=12)
    if form == 6: d.rectangle((0, 0, a.w, a.h), 255); a.palm(.45, .82, .62, t, .1, n); a.text(.5, .91, ["TROPICAL", "SLOW", "STAY", "SHADE", "HUMID", "LOCAL"][n % 6], "bebas", .15, t, .84)
    if form == 7: d.rounded_rectangle((0, 0, a.w - 1, a.h - 1), a.h // 2, 255); a.text(.5, .52, ["vento", "hilo", "sal", "brisa", "alba", "luz"][n % 6], "unb", .42, t, .74)
    A = np.asarray(m, np.float32) / 255; H, W = A.shape
    if g.random() < .4: yy, xx = np.mgrid[0:H, 0:W]; th = g.uniform(0, 6.28); tear = (xx / W - .5) * math.cos(th) + (yy / H - .5) * math.sin(th) + (noise(H, W, 16, g) - .5) * .28 + (noise(H, W, 5, g) - .5) * .1; q = np.asarray(a.im, np.float32); lim = g.uniform(.05, .32); back = ((tear > lim) & (noise(H, W, 9, g) > .35))[..., None]; q = np.where((tear > lim)[..., None], np.array([214, 209, 198.]), q); A = A * np.where(tear > lim, back[..., 0] * .85, 1)
    else: q = np.asarray(a.im, np.float32)
    fade = g.uniform(0, .45); grey = q.mean(-1, keepdims=True); q = q * (1 - fade) + (grey * .5 + 118) * fade; q = q * (1 - .22 * (noise(H, W, 11, g) > .7)[..., None] * noise(H, W, 3, g)[..., None]); return shrink(np.dstack([q, ndimage.gaussian_filter(A, .8) * 255]), w, h), (w / K, h / K)

def aged(im, g, kind):
    """Print is never clean: ink that is not even, fold lines and paste wrinkles on paper. Dirt, fading and rain come from the shader, different for every copy."""
    q = np.asarray(im, np.float32); h, w = q.shape[:2]; q = q * (.985 + .03 * noise(h, w, 3, g)[..., None])
    if kind in ("poster", "flyer"):
        q = q * (.955 + .07 * noise(h, w, 40, g)[..., None])
        for _ in range(int(g.integers(3, 8))):                                       # wrinkles from the brush: a light and a dark side
            th = g.normal(math.pi / 2, .5); yy, xx = np.mgrid[0:h, 0:w]; d = (xx - g.uniform(0, w)) * math.sin(th) - (yy - g.uniform(0, h)) * math.cos(th) + (noise(h, w, 40, g) - .5) * 26; l = np.exp(-(((xx - g.uniform(0, w)) * math.cos(th) + (yy - g.uniform(0, h)) * math.sin(th)) / (h * g.uniform(.12, .4))) ** 2); q = q * (1 + (.11 * np.exp(-(d / 1.4) ** 2) - .13 * np.exp(-((d - 2.4) / 1.8) ** 2)) * l)[..., None]
        for y in ((h // 2,) if kind == "flyer" else (h // 3, 2 * h // 3)) if g.random() < .5 else (): q[y - 1:y + 1] *= 1.06; q[y + 1:y + 2] *= .93
        if kind == "poster": q = q * .97 + np.array([232, 226, 210]) * .03
    return Image.fromarray(q.clip(0, 255).astype(np.uint8))

def pack(items, W, H, pad=8):
    """shelves by height; the edge is repeated into the gap so that mipmaps do not bleed. items: (name, array)"""
    ch = items[0][1].shape[2]; A = np.zeros((H, W, ch), np.uint8); x = y = row = 0; R = {}
    for n, q in sorted(items, key=lambda i: (-i[1].shape[0], i[0])):
        h, w = q.shape[:2]
        if x + w + 2 * pad > W: x, y, row = 0, y + row, 0
        if y + h + 2 * pad > H: raise SystemExit("atlas full at " + n)
        A[y:y + h + 2 * pad, x:x + w + 2 * pad] = np.pad(q, ((pad, pad), (pad, pad), (0, 0)), "edge") if ch == 3 else np.dstack([np.pad(q[..., :3], ((pad, pad), (pad, pad), (0, 0)), "edge"), np.pad(q[..., 3], pad)]); R[n] = [round(v, 6) for v in ((x + pad) / W, (y + pad) / H, (x + pad + w) / W, (y + pad + h) / H)]; x += w + 2 * pad; row = max(row, h + 2 * pad)
    return A, R, y + row

def main(out):
    os.makedirs(out, exist_ok=True); T = {}; B = []
    for name, kind, w, h, m, bg, nits, o, fn in PIECES: a = Art(w, h, bg); fn(a); B.append((name, np.asarray(aged(a.done(), rng("aged", name), kind)))); T[name] = dict(sheet="bills", kind=kind, m=list(m), nits=nits)
    A, R, used = pack(B, 4096, 4096); [T[n].__setitem__("uv", r) for n, r in R.items()]; Image.fromarray(A).save(os.path.join(out, "bills_a.png")); S = []
    for name, kind, m, fn in INK: S.append((name, fn(rng("ink", name)))); T[name] = dict(sheet="ink", kind=kind, m=list(m), nits=0.)
    for i in range(48): q, (sx, sy) = sticker(i, rng("sticker", i)); n = "stick_%02d" % i; z = [.09, .1, .1, .16, .1, .08, .12, .12][i % 8] * (1.2 if i % 3 == 0 else 1.); S.append((n, q)); T[n] = dict(sheet="ink", kind="sticker", m=[round(z * sx, 3), round(z * sy, 3)], nits=0.)
    I, R, used2 = pack(S, 2048, 2048); [T[n].__setitem__("uv", r) for n, r in R.items()]; Image.fromarray(I).save(os.path.join(out, "ink_a.png"))
    json.dump(T, open(os.path.join(HERE, "bills.json"), "w"), indent=0, sort_keys=True); print(len(T), "pieces; sheet used to row", used, "of 4096, ink to", used2, "of 2048"); return dict(B), dict(S)
if __name__ == "__main__": main(sys.argv[1] if len(sys.argv) > 1 else CACHE)
