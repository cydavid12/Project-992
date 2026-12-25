"""Original advertisements for the big screens: invented names only. Ray-marched product shots, CC0 sky photographs (Poly Haven) and OFL type.
    python3 Locations/new-york/ny_ads.py        -> cache/new-york/ads/*.jpg and ads.json (about a minute, once)"""
import json, math, os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
OUT = ROOT + "/cache/new-york/ads"
SIZE = dict(T=(640, 960), W=(1080, 720), C=(384, 1280), R=(1600, 400))
FONT = {"os": "new-york/font/Oswald.ttf", "bu": "new-york/font/Bungee.ttf", "li": "new-york/font/Limelight.ttf", "pa": "new-york/font/Pacifico.ttf",
        "be": "stores/font/BebasNeue-Regular.ttf", "se": "stores/font/DMSerifDisplay-Regular.ttf", "jo": "stores/font/JosefinSans.ttf", "ye": "stores/font/Yellowtail-Regular.ttf", "de": "stores/font/DelaGothicOne-Regular.ttf"}
VERSION = 4


# ------------------------------------------------------------------ tiny ray marcher
def rbox(p, b, r):
    q = np.abs(p) - (np.array(b) - r); return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r
def cyl(p, r, h, e=.02, ax=1):
    o = [i for i in range(3) if i != ax]; q = np.stack([np.hypot(p[..., o[0]], p[..., o[1]]) - r + e, np.abs(p[..., ax]) - h + e], -1)
    return np.minimum(q.max(-1), 0) + np.linalg.norm(np.maximum(q, 0), axis=-1) - e
def tor(p, R, r, ax=1):
    o = [i for i in range(3) if i != ax]; return np.hypot(np.hypot(p[..., o[0]], p[..., o[1]]) - R, p[..., ax]) - r
sph = lambda p, r: np.linalg.norm(p, axis=-1) - r
at = lambda p, *c: p - np.array(c)
def rot(p, a, ax=1):
    c, s = math.cos(a), math.sin(a); i, j = [k for k in range(3) if k != ax]; q = p.copy(); q[..., i], q[..., j] = c * p[..., i] - s * p[..., j], s * p[..., i] + c * p[..., j]; return q

# each: list of (distance function, colour, metal, gloss); y up, camera looks along -z
def bottle(c):
    return [(lambda p: rbox(at(rot(p, .5), 0, -.25, 0), (.52, .7, .24), .07), c, .15, 60), (lambda p: cyl(at(p, 0, .56, 0), .13, .14, .01), (.9, .7, .35), 1, 40), (lambda p: rbox(at(rot(p, .5), 0, .9, 0), (.24, .24, .24), .03), (.05, .05, .06), .4, 90),
            (lambda p: rbox(at(rot(p, .5), 0, -.25, .235), (.3, .2, .015), .01), (.92, .78, .45), 1, 30)]
def can(c):
    return [(lambda p: cyl(rot(p, .22, 2), .42, .82, .07), c, .55, 50), (lambda p: cyl(at(rot(p, .22, 2), 0, .84, 0), .36, .04, .02), (.85, .86, .9), 1, 40), (lambda p: tor(at(rot(p, .22, 2), 0, .86, 0), .36, .022), (.9, .9, .92), 1, 60)] + \
           [(lambda p, a=a: sph(at(rot(p, .22, 2), .425 * math.cos(a * 2.4), -.75 + a * .085, .425 * math.sin(a * 2.4)), .018 + .012 * (a % 3)), (.9, .95, 1.), .2, 120) for a in range(18)]
def phones(c):
    return [(lambda p: np.maximum(tor(rot(p, .55), .78, .065, 2), -rot(p, .55)[..., 1] - .1), c, .2, 60), (lambda p: cyl(at(rot(p, .55), -.8, -.2, 0), .34, .13, .07, 0), c, .3, 70), (lambda p: cyl(at(rot(p, .55), .8, -.2, 0), .34, .13, .07, 0), c, .3, 70),
            (lambda p: tor(at(rot(p, .55), -.68, -.2, 0), .24, .1, 0), (.04, .04, .045), 0, 12), (lambda p: tor(at(rot(p, .55), .68, -.2, 0), .24, .1, 0), (.04, .04, .045), 0, 12), (lambda p: cyl(at(rot(p, .55), .945, -.2, 0), .2, .02, .01, 0), (.9, .75, .4), 1, 40)]
def watch(c):
    q = lambda p: rot(rot(p, .35), -.25, 0)
    return [(lambda p: cyl(q(p), .62, .11, .04, 2), (.86, .7, .42), 1, 70), (lambda p: cyl(at(q(p), 0, 0, .1), .53, .025, .005, 2), c, .1, 90), (lambda p: rbox(at(q(p), 0, 1.0, -.05), (.3, .55, .05), .04), (.16, .07, .03), 0, 10), (lambda p: rbox(at(q(p), 0, -1.0, -.05), (.3, .55, .05), .04), (.16, .07, .03), 0, 10),
            (lambda p: rbox(at(rot(q(p), .9, 2), 0, .18, .135), (.02, .2, .008), .005), (.95, .95, .95), 1, 30), (lambda p: rbox(at(rot(q(p), -1.05, 2), 0, .13, .14), (.026, .15, .008), .005), (.95, .95, .95), 1, 30)] + \
           [(lambda p, a=a: rbox(at(rot(q(p), a * math.pi / 6, 2), 0, .45, .13), (.016, .045, .006), .003), (.95, .9, .8), 1, 30) for a in range(12)]
def stick(c):
    q = lambda p: rot(p, -.3, 2)
    return [(lambda p: cyl(at(q(p), 0, -.55, 0), .24, .42, .02), (.03, .03, .035), .3, 90), (lambda p: cyl(at(q(p), 0, .02, 0), .2, .2, .01), (.95, .75, .42), 1, 60), (lambda p: np.maximum(cyl(at(q(p), 0, .5, 0), .165, .34, .05), (at(q(p), 0, .68, 0) @ np.array([.0, .77, .64]))), c, 0, 40)]
def ring(c):
    r = np.random.default_rng(4); A = r.uniform(0, 6.28, (26, 2)); C = [(1, .9, .3), (.3, .8, 1), (1, 1, 1), (.5, 1, .5)]; q = lambda p: rot(p, .85, 0)
    return [(lambda p: tor(q(p), .58, .27), (.72, .42, .16), 0, 10), (lambda p: np.maximum(tor(at(q(p), 0, .035, 0), .58, .275), -(q(p)[..., 1] - .03 - .05 * np.sin(6 * np.arctan2(q(p)[..., 0], q(p)[..., 2])))), c, 0, 50)] + \
           [(lambda p, a=a, b=b: sph(at(q(p), (.58 + .2 * math.cos(b)) * math.cos(a), .06 + .27 * abs(math.sin(b)), (.58 + .2 * math.cos(b)) * math.sin(a)), .035), C[i % 4], 0, 30) for i, (a, b) in enumerate(A)]
def orbs(c):
    r = np.random.default_rng(9); S = [(*r.uniform(-.9, .9, 2), r.uniform(-.8, .3), r.uniform(.12, .42)) for _ in range(9)]
    return [(lambda p, s=s: sph(at(p, *s[:3]), s[3]), tuple(np.clip(np.array(c) * k, 0, 1)), m, 90) for s, k, m in zip(S, (1, .3, 1.4, .8, 2, .5, 1.2, .2, .9), (0, 1, 0, 0, 1, 0, 0, 1, 0))]
def slab(c):
    return [(lambda p: rbox(rot(rot(p, .45), .12, 2), (.46, .95, .045), .04), (.12, .12, .13), .8, 60), (lambda p: rbox(at(rot(rot(p, .45), .12, 2), 0, 0, .042), (.42, .9, .008), .006), c, 0, 200)]
SHOT = dict(bottle=bottle, can=can, phones=phones, watch=watch, stick=stick, ring=ring, orbs=orbs, slab=slab)


def render(kind, c, bg, w, h, zoom=1., shift=(0, 0), floor=True):
    """Product before a gradient, with two soft boxes, a rim light, a floor reflection and depth fog. -> linear-ish 0..1 array."""
    F = SHOT[kind](c); W, H = w // 2, h // 2; s = 2.6 / zoom / min(W, H)
    x, y = np.meshgrid((np.arange(W) - W / 2) * s - shift[0], (H / 2 - np.arange(H)) * s - shift[1]); d = np.stack([x, y, -np.full_like(x, 4.)], -1); d /= np.linalg.norm(d, axis=-1, keepdims=True); o = np.array([0, 0, 4.])
    fl = -1.02
    def field(p):
        D = np.stack([f[0](p) for f in F], -1); return D.min(-1), D.argmin(-1)
    def march(o, d, n=46, far=8.):
        t = np.full(d.shape[:-1], .02); hit = np.zeros(t.shape, bool)
        for _ in range(n):
            q, _i = field(o + d * t[..., None]); hit |= q < .003; t = np.where(hit | (t > far), t, t + q * .9)
        return t, hit
    env = lambda r: (1.5 * np.exp(-((r[..., 0] + .75) / .22) ** 2) * (np.abs(r[..., 1]) < .8) + 1.0 * np.exp(-((r[..., 0] - .8) / .12) ** 2) + .9 * np.clip(r[..., 1], 0, 1) ** 6 + .10)[..., None]
    def shade(p, d):
        _, i = field(p); e = .004; n = np.stack([field(p + np.eye(3)[k] * e)[0] - field(p - np.eye(3)[k] * e)[0] for k in range(3)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
        col = np.array([f[1] for f in F])[i]; met = np.array([f[2] for f in F])[i][..., None]; gl = np.array([f[3] for f in F])[i][..., None]
        r = d - 2 * (d * n).sum(-1, keepdims=True) * n; k = np.clip((n @ np.array([-.55, .55, .63])), 0, 1)[..., None]; rim = np.clip(n @ np.array([.8, .2, -.5]), 0, 1)[..., None]; fr = .04 + .96 * np.clip(1 + (d * n).sum(-1, keepdims=True), 0, 1) ** 4
        return col * (.16 + .95 * k + .5 * rim) * (1 - .75 * met) + env(r) * (col * met + (1 - met) * fr) * np.clip(gl / 60, .3, 1.2) + rim ** 3 * .5 * np.array(bg[1])
    v = np.linspace(0, 1, H)[:, None, None]; im = np.array(bg[0]) * (1 - v) + np.array(bg[1]) * v; im = np.broadcast_to(im, (H, W, 3)).copy()
    im *= (1.15 - .5 * np.hypot((x + shift[0]) * 2 / W / s, (y + shift[1]) * 1.6 / H / s))[..., None]
    t, hit = march(o, d)
    if floor:
        tf = (fl - o[1]) / np.where(d[..., 1] < -1e-3, d[..., 1], -1e-3); f = (d[..., 1] < -1e-3) & (tf < t + 9 * ~hit) & (tf < 9)
        p = o + d * tf[..., None]; r = d * np.array([1, -1, 1]); t2, h2 = march(p[f] + 1e-3, r[f], 34, 4.); base = im[f] * .8; sh = np.clip(field(p[f])[0] * 1.6, .25, 1)[..., None]; base = base * sh
        if h2.any():
            base[h2] = base[h2] * .6 + .32 * shade(p[f][h2] + r[f][h2] * t2[h2][:, None], r[f][h2])
        im[f] = base
    if hit.any():
        im[hit] = shade(o + d[hit] * t[hit][:, None], d[hit])
    return Image.fromarray((np.clip(im / (1 + .25 * im), 0, 1) ** .80 * 255).astype("u1")).resize((w, h), Image.LANCZOS)


def hdr(name):
    """Radiance picture, lower resolution copy, linear floats."""
    b = open(f"{ROOT}/cache/polyhaven/{name}", "rb").read(); i = b.index(b"\n\n") + 2; j = b.index(b"\n", i); q = b[i:j].split(); H, W = int(q[1]), int(q[3]); a = np.frombuffer(b, "u1", offset=j + 1); p = 0; step = max(1, H // 1024); rows = []
    for y in range(H):
        assert a[p] == 2 and a[p + 1] == 2; p += 4; keep = y % step == 0; L = np.empty((4, W), "u1") if keep else None
        for c in range(4):
            x = 0
            while x < W:
                n = int(a[p])
                if n > 128:
                    n -= 128
                    if keep: L[c, x:x + n] = a[p + 1]
                    p += 2
                else:
                    if keep: L[c, x:x + n] = a[p + 1:p + 1 + n]
                    p += n + 1
                x += n
        if keep:
            L = L[:, ::step].astype("f"); rows.append((L[:3] * 2. ** (L[3] - 136)).T)
    return np.array(rows)


def sky(name, w, h, az, sat=1.2, ev=1.):
    """Perspective crop just above the horizon of a sky photograph."""
    p = f"{OUT}/_{name}.npy"; a = np.load(p); H, W = a.shape[:2]
    hh = int(H * .42); ww = int(hh * w / h); y0 = int(H * .10); c = np.roll(a, -int(az * W), 1)[y0:y0 + hh, :min(ww, W)]; c = c * ev / np.percentile(c, 90) * .8; c = c / (1 + c * .5); g = c.mean(-1, keepdims=True); c = np.clip(g + (c - g) * sat, 0, 1) ** (1 / 2.2)
    return Image.fromarray((c * 255).astype("u1")).resize((w, h), Image.LANCZOS)


def ridges(im, cols, seed, y=.62, amp=.12):
    r = np.random.default_rng(seed); w, h = im.size; d = ImageDraw.Draw(im); X = np.arange(0, w + 8, 4)
    for k, c in enumerate(cols):
        z = sum(r.uniform(.3, 1) / f * np.sin(X / w * f * 6.28 + r.uniform(0, 6)) for f in (1, 2, 3, 5, 9, 17)); yy = h * (y + .11 * k) - z * h * amp * (1 - .15 * k); d.polygon([(0, h)] + list(zip(X.tolist(), yy.tolist())) + [(w, h)], fill=c)
    return im


def fit(d, s, font, box, fill, anchor="mm", shadow=None, spacing=0):
    x0, y0, x1, y1 = box; n = 400; p = f"{ROOT}/cache/{FONT[font]}"
    while n > 8:
        f = ImageFont.truetype(p, n); b = d.multiline_textbbox((0, 0), s, font=f, align="center", spacing=n * .1)
        if b[2] - b[0] <= x1 - x0 and b[3] - b[1] <= y1 - y0:
            break
        n = int(n * .93)
    q = ((x0 + x1) / 2 - (b[0] + b[2]) / 2, (y0 + y1) / 2 - (b[1] + b[3]) / 2)
    if shadow:
        d.multiline_text((q[0] + n * .04, q[1] + n * .05), s, font=f, fill=shadow, align="center", spacing=n * .1)
    d.multiline_text(q, s, font=f, fill=fill, align="center", spacing=n * .1)


WHITE, BLACK, GOLD = (255, 255, 255), (12, 12, 14), (250, 205, 110)
# name, format, picture, headline (text, font, box in fractions, colour), ...
P = lambda *a, **k: ("shot", a, k)
S = lambda *a, **k: ("sky", a, k)
ADS = [
 ("aurelique", "T", P("bottle", (.85, .30, .42), ((.98, .62, .66), (.55, .10, .22)), 1.0, (0, .2)), ("AURELIQUE", "se", (.08, .06, .92, .17), WHITE), ("the new evening", "ye", (.25, .18, .75, .23), WHITE)),
 ("noirange", "C", P("bottle", (.9, .55, .12), ((.10, .06, .02), (.75, .38, .05)), .95, (0, 0)), ("NOIR\nD'ANGE", "se", (.1, .05, .9, .24), GOLD), ("eau de nuit", "ye", (.2, .86, .8, .92), WHITE)),
 ("fizzbee", "T", P("can", (.95, .75, .05), ((.10, .62, .85), (.02, .20, .55)), 1.05, (0, -.1)), ("FIZZBEE", "bu", (.06, .04, .94, .16), WHITE, (10, 40, 90)), ("ICE COLD", "be", (.2, .88, .8, .96), WHITE)),
 ("voltaro", "W", P("can", (.9, .06, .08), ((.98, .20, .12), (.40, .0, .03)), .95, (.85, 0)), ("VOLTARO", "de", (.04, .22, .60, .50), WHITE), ("WAKE THE CITY", "be", (.06, .56, .56, .72), (255, 225, 60))),
 ("hush", "W", P("phones", (.92, .92, .95), ((.55, .40, .95), (.95, .45, .70)), 1.05, (.6, -.05)), ("hush", "pa", (.05, .2, .45, .6), WHITE), ("HEAR NOTHING ELSE", "os", (.06, .66, .44, .75), WHITE)),
 ("hushred", "T", P("phones", (.85, .08, .10), ((.95, .92, .88), (.80, .72, .66)), 1.1, (0, 0)), ("hush", "pa", (.15, .04, .85, .22), (170, 20, 30)), ("STUDIO 2", "be", (.3, .86, .7, .94), BLACK)),
 ("meridian", "T", P("watch", (.03, .12, .30), ((.02, .04, .10), (.10, .22, .45)), .95, (0, -.05)), ("VAN MEER", "se", (.12, .03, .88, .11), GOLD), ("GENEVE ROAD 1884", "jo", (.2, .92, .8, .96), WHITE)),
 ("rougeline", "T", P("stick", (.80, .02, .10), ((.98, .80, .82), (.92, .35, .45)), 1.1, (.1, 0)), ("ROUGE\nLINE", "se", (.04, .05, .5, .26), (150, 0, 30)), ("say it louder", "ye", (.5, .86, .95, .94), WHITE)),
 ("dozen", "W", P("ring", (.98, .45, .65), ((.30, .85, .82), (.05, .55, .60)), 1.25, (.7, 0)), ("OH,\nDOZEN!", "bu", (.04, .15, .52, .72), WHITE, (190, 40, 110)), ("OPEN ALL NIGHT", "be", (.08, .78, .48, .88), (255, 240, 120))),
 ("dozent", "T", P("ring", (.45, .20, .10), ((1., .78, .20), (.95, .45, .08)), 1.2, (0, .1)), ("OH, DOZEN!", "bu", (.05, .06, .95, .2), (120, 30, 10)), ("HOT AT THE CORNER", "be", (.1, .85, .9, .94), WHITE)),
 ("lumo", "T", P("slab", (.30, .75, 1.), ((.03, .03, .05), (.12, .10, .30)), .98, (0, -.05)), ("lumo 9", "jo", (.25, .03, .75, .13), WHITE)),
 ("lumow", "W", P("slab", (1., .45, .30), ((.96, .96, .97), (.80, .82, .88)), 1., (.75, 0)), ("lumo 9", "jo", (.05, .25, .52, .48), BLACK), ("See in the dark.", "jo", (.06, .54, .5, .64), (90, 90, 100))),
 ("orbit", "W", P("orbs", (.95, .35, .15), ((.10, .05, .35), (.85, .25, .55)), 1.2, (0, 0), floor=False), ("PULSE FEST", "de", (.08, .3, .92, .6), WHITE), ("THREE NIGHTS  -  ON THE PIER", "be", (.2, .68, .8, .79), (255, 230, 90))),
 ("orbitc", "C", P("orbs", (.10, .75, .65), ((.02, .10, .18), (.05, .50, .55)), 1.2, (0, 0), floor=False), ("DEEP\nFIELD", "de", (.08, .1, .92, .3), WHITE), ("STREAMING\nTONIGHT", "be", (.2, .82, .8, .94), (150, 255, 235))),
 ("harbor", "T", S("hdris/qwantani_sunset_puresky.hdr", .20, 1.5), ("ridge", [(60, 25, 60), (35, 12, 40), (12, 5, 18)], 3), ("THE GLASS\nHARBOR", "li", (.06, .06, .94, .3), (255, 236, 200)), ("A NEW MUSICAL", "os", (.2, .32, .8, .37), WHITE), ("NOW PLAYING  -  8 PM", "be", (.2, .9, .8, .96), GOLD)),
 ("farther", "W", S("hdris/qwantani_sunrise_puresky.hdr", .45, 1.7), ("ridge", [(70, 60, 95), (40, 32, 60), (15, 10, 25)], 8), ("FARTHER", "se", (.1, .14, .9, .42), WHITE), ("ONLY IN CINEMAS  -  JANUARY", "os", (.25, .47, .75, .54), WHITE)),
 ("tern", "R", S("hdris/qwantani_sunset_puresky.hdr", .7, 1.6), ("TERN AIR  -  the long way up", "jo", (.08, .28, .92, .72), WHITE)),
 ("ternt", "T", S("hdris/qwantani_sunrise_puresky.hdr", .1, 1.9), ("ridge", [(30, 110, 120), (10, 70, 85), (3, 35, 48)], 21), ("ISLAS\nVERDANA", "li", (.08, .07, .92, .3), WHITE), ("FROM 5 HOURS", "be", (.25, .88, .75, .95), (255, 235, 120))),
 ("lanterns", "C", S("hdris/qwantani_sunset_puresky.hdr", .55, 2.), ("ridge", [(80, 10, 30), (35, 5, 20)], 5), ("PAPER\nLANTERNS", "li", (.06, .06, .94, .24), (255, 225, 150)), ("the play", "ye", (.25, .25, .75, .31), WHITE), ("GRANDEUR\nTHEATRE", "be", (.2, .86, .8, .96), GOLD)),
 ("okapi", "W", ("flat", (250, 210, 0)), ("OKAPI!", "de", (.06, .12, .94, .6), BLACK), ("THE FAMILY MUSICAL  -  45TH ST", "be", (.12, .68, .88, .84), (200, 30, 30))),
 ("kinsley", "T", ("flat", (225, 20, 40)), ("KINSLEY", "be", (.06, .06, .94, .3), WHITE), ("EVERY-\nTHING\nMUST\nGLOW", "de", (.08, .34, .92, .82), WHITE), ("SEVENTH AVENUE", "os", (.2, .88, .8, .94), WHITE)),
 ("saltb", "W", ("bars", ((10, 30, 90), (20, 90, 220), (90, 200, 255))), ("SALTWATER BANK", "os", (.08, .32, .92, .56), WHITE), ("move money like a tide", "jo", (.2, .6, .8, .7), WHITE)),
 ("prism", "T", ("bars", ((255, 60, 120), (255, 170, 40), (60, 60, 230))), ("PRISM\nCASTING\nCALL", "be", (.08, .2, .92, .74), WHITE)),
 ("mono", "C", ("bars", ((15, 15, 18), (90, 90, 100), (235, 235, 240))), ("M\nO\nN\nO", "de", (.2, .12, .8, .8), WHITE), ("DENIM", "be", (.2, .86, .8, .94), WHITE)),
 ("tick1", "R", ("dots", (255, 150, 30)), ("NIGHT EDITION  -  RAIN ENDS BY MIDNIGHT  -  42 F", "be", (.03, .25, .97, .75), (255, 170, 50))),
 ("tick2", "R", ("dots", (60, 200, 255)), ("KZR 214.6 UP 1.2   OVX 88.4 DN 0.3   TQN 61.0 UP 2.1", "be", (.03, .25, .97, .75), (120, 225, 255))),
 ("tick3", "R", ("bars", ((200, 10, 30), (255, 80, 40), (255, 200, 60))), ("OPEN  LATE  EVERY  NIGHT", "de", (.05, .24, .95, .76), WHITE)),
 ("marquis", "W", ("bars", ((120, 10, 60), (240, 40, 90), (255, 170, 90))), ("VELVET\nCIRCUIT", "li", (.1, .12, .9, .66), (255, 240, 200)), ("THE DANCE SENSATION", "os", (.2, .74, .8, .82), WHITE)),
 ("nova", "W", P("orbs", (.95, .85, .30), ((.02, .02, .06), (.08, .18, .55)), .9, (.2, .1), floor=False), ("NOVA PARK", "bu", (.08, .1, .92, .34), WHITE), ("PLAY AT ONE MILLION WATTS", "be", (.2, .8, .8, .9), (120, 220, 255))),
 ("bloom", "T", P("bottle", (.25, .65, .55), ((.90, .96, .90), (.45, .75, .62)), 1.05, (0, .1)), ("verdine", "pa", (.15, .04, .85, .2), (20, 90, 70)), ("SKIN, QUIETLY", "jo", (.2, .9, .8, .95), (20, 70, 60))),
 ("sprint", "W", ("bars", ((0, 0, 0), (60, 60, 65), (255, 90, 0))), ("RUN\nTHE RED", "de", (.05, .12, .7, .78), WHITE), ("CORVO", "bu", (.70, .78, .95, .92), WHITE)),
 ("watchc", "C", P("watch", (.75, .10, .12), ((.92, .90, .86), (.60, .56, .50)), .8, (0, 0)), ("VAN MEER", "se", (.08, .05, .92, .13), BLACK), ("time, kept", "ye", (.2, .86, .8, .93), (150, 20, 20))),
]


def make(ad):
    name, fmt, pic, *rest = ad; w, h = SIZE[fmt]; k = pic[0]
    if k == "shot":
        im = render(*pic[1][:3], w, h, *pic[1][3:], **pic[2])
    elif k == "sky":
        im = sky(os.path.basename(pic[1][0])[:-4], w, h, *pic[1][1:])
    elif k == "flat":
        x, y = np.meshgrid(np.linspace(-1, 1, w), np.linspace(-1, 1, h)); im = Image.fromarray((np.array(pic[1]) * (1 - .22 * np.hypot(x, y))[..., None]).clip(0, 255).astype("u1"))
    elif k == "bars":
        x, y = np.meshgrid(np.arange(w) / h, np.arange(h) / h); f = .5 + .5 * np.sin(5 * (x * .8 + y) + 1.8 * np.sin(2.3 * x - 3.1 * y + len(name))); c = np.array(pic[1], float); im = Image.fromarray(np.stack([np.interp(f, (0, .5, 1), c[:, i]) for i in range(3)], -1).astype("u1"))
    else:
        im = Image.new("RGB", (w, h), (6, 6, 9)); d = ImageDraw.Draw(im); [d.rectangle((x, 0, x + 1, h), fill=(16, 14, 14)) for x in range(0, w, 8)]
    for r in rest:
        if r[0] == "ridge":
            ridges(im, *r[1:])
    lay = Image.new("RGBA", im.size); d = ImageDraw.Draw(lay)
    for r in rest:
        if r[0] != "ridge":
            fit(d, r[0], r[1], (r[2][0] * w, r[2][1] * h, r[2][2] * w, r[2][3] * h), r[3], shadow=r[4] if len(r) > 4 else None)
    glow = lay.filter(ImageFilter.GaussianBlur(h * .02)); im = im.convert("RGBA")
    if k in ("sky", "shot"):
        im = Image.alpha_composite(im, Image.composite(Image.new("RGBA", im.size, (0, 0, 0, 90)), Image.new("RGBA", im.size), glow.split()[3]))
    im = Image.alpha_composite(im, lay).convert("RGB"); im.save(f"{OUT}/{name}.jpg", quality=92); a = np.asarray(im, float) / 255
    return name, fmt, [round(float(v), 4) for v in (a ** 2.2).mean((0, 1))]


def ensure():
    p = OUT + "/ads.json"
    if os.path.exists(p) and json.load(open(p)).get("version") == VERSION:
        return json.load(open(p))
    os.makedirs(OUT, exist_ok=True)
    for n in {a[2][1][0] for a in ADS if a[2][0] == "sky"}:
        q = f"{OUT}/_{os.path.basename(n)[:-4]}.npy"
        if not os.path.exists(q):
            np.save(q, hdr(n).astype("f"))
    with ProcessPoolExecutor() as ex:
        out = dict(version=VERSION, ads={n: dict(fmt=f, mean=m) for n, f, m in ex.map(make, ADS)})
    json.dump(out, open(p, "w")); return out


if __name__ == "__main__":
    if "-f" in sys.argv and os.path.exists(OUT + "/ads.json"): os.remove(OUT + "/ads.json")
    r = ensure(); print(len(r["ads"]), "ads")
    W = Image.new("RGB", (1500, 1000)); x = y = 0
    for n, a in r["ads"].items():
        im = Image.open(f"{OUT}/{n}.jpg"); im.thumbnail((240, 195)); 
        if x + im.width > 1500: x, y = 0, y + 198
        W.paste(im, (x, y)); x += im.width + 4
    W.save(OUT + "/_sheet.jpg")
