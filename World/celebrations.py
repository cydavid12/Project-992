"""Fireworks, meteors, fireball, lightning, rainbow and floating lanterns. Plans are numpy, builders need Blender. Street dressing: celebrations_dress.py.
Every object has pose(frame) that depends on the frame alone. See INCIDENTS_API.md, part 2."""
import math
import numpy as np
from incidents_sim import Puffs, smooth

G = 9.81


def bearing(az, north_deg=0.):
    """Unit xy vector for a compass azimuth (rad) when the scene's +Y points to compass bearing north_deg."""
    a = az - math.radians(north_deg); return np.array([math.sin(a), math.cos(a)])


# ------------------------------------------------------------------------------------------------ plans
class Shell:
    """One firework: rise, burst, falling stars. Input is a record of season.fireworks_schedule (t is the burst time)."""
    KIND = dict(peony=(130, 2.3, 1., .34), willow=(110, 1.5, 1.9, .55), ring=(60, 2.4, 1., .24), palm=(16, 1.7, 1.45, .60), crossette=(26, 2.0, 1.05, .30))      # stars, drag, life factor, tail seconds

    def __init__(self, s, seed=0, observer=(0, 0, 0), north_deg=0.):
        g = np.random.default_rng([seed, int(s["t"] * 1000) & 0xffffff, int(s["dist_m"])]); self.s = s; self.t = s["t"]; self.R = float(s["radius_m"]); n, self.k, lf, self.tail = self.KIND[s["kind"]]; self.kind = s["kind"]
        self.p = np.array([*(np.array(observer[:2]) + bearing(s["az"], north_deg) * s["dist_m"]), observer[2] + s["height_m"]]); self.life = s["life_s"] * lf * g.uniform(.88, 1.1, n)
        i = np.arange(n) + .5; ph = np.arccos(1 - 2 * i / n); th = math.pi * (1 + 5 ** .5) * i; d = np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], 1) + g.normal(0, .05, (n, 3))
        if self.kind == "ring":
            a = np.linspace(0, 2 * np.pi, n, endpoint=False); u = g.normal(0, 1, 3); u /= np.linalg.norm(u); v = np.cross(u, [0, 0, 1.]); v /= np.linalg.norm(v); d = np.outer(np.cos(a), v) + np.outer(np.sin(a), np.cross(u, v))
        if self.kind == "palm":
            d[:, 2] = np.abs(d[:, 2]) * .8 + .15
        self.d = d / np.linalg.norm(d, axis=1, keepdims=True) * g.uniform(.90, 1.08, (n, 1)); c = np.array(s["color"], float) ** 1.5; self.c0 = c if self.kind != "willow" else np.array([1., .62, .22]); two = g.random() < .4 and self.kind == "peony"
        self.c = np.tile(self.c0, (n, 1)); self.c1 = np.array([[1., .75, .35], [.85, .9, 1.]][g.integers(2)])
        if two:
            self.c[g.random(n) < .4] = self.c1
        self.ph = g.uniform(0, 6.283, n); self.rise = math.sqrt(2 * s["height_m"] / G) * .8; self.x0 = self.p + [g.normal(0, 14), g.normal(0, 14), -s["height_m"]]; self.split = g.uniform(0, 6.283, n); self.end = self.t + self.life.max() + self.tail

    def path(self, a):
        """Star positions at ages a (k,) -> (n,k,3)."""
        a = np.maximum(np.asarray(a, float), 0); e = (1 - np.exp(-self.k * a)) / self.k; P = self.p + self.d[:, None] * (self.R * self.k * e)[None, :, None]; P[..., 2] -= G * .75 / self.k * (a - e); return P

    def flux(self, t):
        """Relative light output 0..1: quick smooth rise, slow fall, never a flicker."""
        a = t - self.t; L = float(self.life.mean())
        return float(smooth(0, .10, a) * (1 - smooth(.25 * L, 1.05 * L, a)) * (.75 + .25 * math.exp(-max(a, 0) * 5))) * (self.R / 90.) ** 1.2 if a > 0 else 0.

    def ribbons(self, t, m=9):
        """[(P (n,m,3), colour (n,m,3))]; the last point of each line is the head."""
        out = []; a = t - self.t; r = a + self.rise
        if 0 < r and a < 0:                                 # rising tail
            u = np.linspace(max(0, r - .45), r, m) / self.rise; z = 1 - (1 - u) ** 2; P = self.x0 + (self.p - self.x0) * z[:, None]; P[:, 0] += 1.2 * np.sin(u * 40); f = np.linspace(0, 1, m) ** 2; out.append((P[None], (np.array([1., .55, .2]) * .9 * f[:, None])[None]))
        if a <= 0:
            return out
        q = a / self.life; f = np.linspace(0, 1, m); P = self.path(a - self.tail * (1 - f) * min(1, a / self.tail)); fade = (1 - smooth(.55, 1., q)) * smooth(-.02, .03, a); tw = 1 + .35 * smooth(.45, .8, q) * np.sin(self.ph + t * 9.); hot = math.exp(-a * 6)
        col = self.c * (1 - hot * .7) + np.array([1., .92, .8]) * hot * .7; tailc = np.array([1., .45, .12]) if self.kind in ("willow", "palm") else self.c0 * .8
        C = (col[:, None] * (f ** 5)[None, :, None] * 4.2 + tailc * (f ** 1.6)[None, :, None] * (1.5 if self.kind in ("willow", "palm") else .55)) * (fade * tw)[:, None, None]
        if self.kind == "crossette" and a > .55:
            b = a - .55; base = self.path(np.array([.55 + (b - .3 * (1 - x)).clip(0) * .5 for x in f])); C = C * .4
            for j in range(4):
                w = self.split + j * math.pi / 2; dd = np.stack([np.cos(w), np.sin(w), .3 * np.sin(2 * w)], 1); out.append((base + dd[:, None] * (self.R * .34 * (1 - np.exp(-3 * (b - .25 * (1 - f)).clip(0))))[None, :, None], C * 1.6))
        else:
            out.append((P, C))
        return out


class Fireworks:
    """Whole show. shells: season.fireworks_schedule(...). Seen best at 1.5 km or more, off the road axis."""

    def __init__(self, shells, seed=0, observer=(0, 0, 0), north_deg=0., wind=(3., 1.)):
        self.shells = [Shell(s, seed, observer, north_deg) for s in shells]; g = np.random.default_rng([seed, 5]); rows = []
        for s in self.shells:
            for _ in range(9):
                d = g.normal(0, 1, 3); rows.append([s.t + .1, *(s.p + d * s.R * .22), *(d * s.R * .10), 1.7e2 * (s.R / 90) ** 2 * g.uniform(.5, 1.3), s.R * .20])
        self.smoke = Puffs(rows, wind=wind, rise=.4, grow=s.R * .07 if self.shells else 5., life=14., drag=.8, floor=False)

    def lights(self, t, n=5):
        """Brightest bursts now: [(position, colour, strength)]."""
        q = [(s.flux(t), s) for s in self.shells if 0 < t - s.t < 5]; q = sorted((x for x in q if x[0] > .003), key=lambda x: -x[0])[:n]; return [(s.p - [0, 0, .08 * s.R], s.c0 * .9 + .1, f) for f, s in q]


def season_show(slug, when, duration, seed=0, layers=3, size=1.7, near=.62, weather="clear"):
    """Shell list for a fuller show: `layers` interleaved copies of season.fireworks_schedule (same date, weather and darkness gates), display-size shells
    (bursts of 150-400 m, as large shells really make) and a nearer barge, never closer than 1.5 km."""
    import season
    out = []
    for i in range(layers):
        for s in season.fireworks_schedule(slug, when, duration, seed * 17 + i, weather):
            if i:                                            # every layer shares the first one's site
                s = {**s, "az": s["az"] - base + az0} if (base := _site(slug, when, seed * 17 + i, weather)) is not None else s
            else:
                az0 = _site(slug, when, seed * 17, weather)
            r = s["radius_m"] * size; out.append({**s, "radius_m": r, "height_m": max(s["height_m"] * 1.15, r * 1.5 + 90), "dist_m": max(1500., s["dist_m"] * near)})
    return sorted(out, key=lambda q: q["t"])


def _site(slug, when, seed, weather):
    import season
    q = season.fireworks_schedule(slug, when, 600, seed, weather); return float(np.median([x["az"] for x in q])) if q else None


class Fireball:
    """One bright bolide: path between two sky directions, soft flares, fragments, a glowing train and a trail that the winds bend for a minute."""

    def __init__(self, start, end, t0=1., dur=4.2, seed=0, radius=30000., sunlit=False):
        self.a, self.b = (np.asarray(q, float) / np.linalg.norm(q) for q in (start, end)); self.t0, self.dur, self.D, self.sunlit = t0, dur, radius, sunlit; g = np.random.default_rng([seed, 8]); self.g = g.normal(0, 1, (4, 3)); self.fl = np.sort(g.uniform(.45, .86, 3)); self.frag = np.stack([g.uniform(.55, .78, 6), g.uniform(.10, .30, 6), g.normal(0, .006, 6)], 1)

    def dir(self, u):
        d = self.a[None] + (self.b - self.a)[None] * np.asarray(u, float).reshape(-1, 1); return d / np.linalg.norm(d, axis=1, keepdims=True)

    def u(self, t):
        x = (t - self.t0) / self.dur; return x * (1.12 - .12 * x) if x < 1 else 1. + .1 * (x - 1)          # slows a little in the lower air

    def flux(self, u):
        u = np.asarray(u, float); f = .55 * smooth(0, .45, u) + sum(.40 * np.exp(-((u - c) / .045) ** 2) for c in self.fl) + .5 * np.exp(-((u - .90) / .05) ** 2); return f * (1 - smooth(.93, 1.0, u)) * (u > 0)

    def ribbons(self, t):
        """[(P (n,m,3) relative to the observer, colour, width m or None)]"""
        out = []; u = self.u(t); D = self.D
        if 0 < u < 1:
            q = np.linspace(max(0, u - .10), u, 24); f = np.linspace(0, 1, 24); I = float(self.flux(u)); C = (np.array([.55, 1., .72]) * (f ** 5)[:, None] * 26 + np.array([1., .62, .30]) * (f ** 1.4)[:, None] * 5) * (.25 + I); out.append(((self.dir(q) * D)[None], C[None], D * (.0004 + .0014 * I) * (.25 + .75 * f ** 2)[None]))
            side = np.cross(self.a, self.b); side /= np.linalg.norm(side)
            for s0, lag, off in self.frag:
                if u > s0:
                    v = u - (u - s0) * lag; q = np.linspace(max(s0, v - .05), v, 12); k = 1 - smooth(.90, 1.02, u); out.append((((self.dir(q) + side * off * (q - s0)[:, None] / .2) * D)[None], (np.array([1., .55, .22]) * (np.linspace(0, 1, 12) ** 2)[:, None] * 7 * k)[None], None))
        # lingering train: each point starts when the head passes, then drifts with height-dependent wind
        m = 90; s = np.linspace(.05, min(max(u, .051), .97), m); born = self.t0 + self.dur * s; age = t - born
        if u > .06:
            w = sum(np.outer(np.sin(s * (5 + 4 * i) + i), self.g[i]) for i in range(4)) * .00042; w[:, 2] *= .3; P = self.dir(s) + w * np.maximum(age, 0)[:, None]; glow = np.exp(-np.maximum(age, 0) / 3.2) * smooth(0, .25, s); I = .3 + self.flux(s); C = np.array([.30, .85, .55])[None] * (glow * I * .55)[:, None]
            long = np.exp(-np.maximum(age, 0) / 55.) * smooth(0, .3, s) * smooth(.3, 3., age) * (.4 + I); C = C + (np.array([1., .80, .62]) * .30 if self.sunlit else np.array([.55, .62, .70]) * .022)[None] * long[:, None]; e = 1 + .5 * np.sin(s * 70 + 3 * np.sin(s * 23)); out.append(((P * D)[None], (C * (.6 + .4 * e)[:, None])[None], (D * (.0006 + .00055 * np.sqrt(np.maximum(age, 0))) * (.7 + .3 * e))[None]))
        return out


def meteor_ribbons(ms, t, radius=30000., north_deg=0., m=20):
    """Ribbons of sky.meteor_schedule records. sky's vectors are already in the scene frame when the state was made with north_deg."""
    P, C, W = [], [], []
    for q in ms:
        x = (t - q["t"]) / q["dur"]
        if not -.01 < x < 1.6:
            continue
        a, b = np.array(q["start"]), np.array(q["end"]); f = np.linspace(0, 1, m); L = 10 ** (-.4 * (q["mag"] - 1.0)); h = min(x, 1.); u = np.linspace(max(0, h - .45), h, m); d = a + (b - a) * u[:, None]; d /= np.linalg.norm(d, axis=1, keepdims=True); body = np.sin(np.clip(u, 0, 1) * math.pi) ** .8 * (.7 + .8 * np.exp(-((u - .78) / .1) ** 2)); lit = 1. if x <= 1 else math.exp(-(x - 1) * 7)
        c = (np.array([.75, 1., .85]) * (f ** 4)[:, None] * 3 * (x <= 1) + np.array([.85, .90, 1.]) * (f ** 1.3)[:, None]) * (body * lit * min(L, 8) ** .6 * 2.6)[:, None]; P.append(d * radius); C.append(c); W.append(radius * .00035 * (1 + .5 * min(L, 4)) * (.3 + .7 * f))
    return [(np.array(P), np.array(C), np.array(W))] if P else []


def rainbow_colors(theta, sun_blur=.27):
    """Added light against the angle from the antisolar point (degrees). Red lies outside in the primary bow (42.4) and inside in the secondary (50.3)."""
    th = np.asarray(theta, float); wl = np.linspace(400, 690, 60); bump = lambda c, a, b: np.exp(-.5 * ((wl - c) / np.where(wl < c, a, b)) ** 2)
    X, Y, Z = 1.056 * bump(599.8, 37.9, 31.) + .362 * bump(442., 16., 26.7), .821 * bump(568.8, 46.9, 40.5) + .286 * bump(530.9, 16.3, 31.1), 1.217 * bump(437., 11.8, 36.) + .681 * bump(459., 26., 13.8); M = np.array([[3.2406, -1.5372, -.4986], [-.9689, 1.8758, .0415], [.0557, -.2040, 1.0570]]); rgb = (M @ np.stack([X, Y, Z])).T
    x = (1 / wl ** 2 - 1 / 690. ** 2) / (1 / 400. ** 2 - 1 / 690. ** 2); p1 = 42.4 - 1.8 * x; p2 = 50.3 + 3.2 * x; out = np.zeros((len(th), 3))
    for pos, s, k in ((p1, sun_blur, 1.), (p2, sun_blur * 1.8, .43 * 1.8 / 3.2 * 1.8)):
        out += k * np.exp(-.5 * ((th[:, None] - pos[None]) / s) ** 2) @ rgb / 60 / s * .55
    out = np.maximum(out, 0) + np.where(th < 42.2, .30 * np.exp(-np.maximum(41 - th, 0) / 9.), 0)[:, None] * smooth(42.6, 41., th)[:, None] * .5
    return out + (.05 * smooth(50.5, 53., th) * smooth(60, 54, th))[:, None]


def shower(state, duration, seed=0, boost=1.):
    """sky.meteor_schedule, optionally denser: boost 10 packs ten minutes of real meteors into one. Peak nights give about 1.5 a minute over the whole sky."""
    import sky
    return [{**q, "t": q["t"] / boost} for q in sky.meteor_schedule(state, duration * boost, seed)]


class Lanterns:
    """Paper sky lanterns let go in turn: they climb, drift and thin out into the distance. Closed form."""

    def __init__(self, n=140, area=((-40, 40), (120, 260)), rise=1.7, wind=(1.1, .7), t_span=(-70, 60), seed=0, ground=0.):
        g = np.random.default_rng([seed, 14]); self.n = n; self.x = np.stack([g.uniform(*area[0], n), g.uniform(*area[1], n), np.full(n, ground + 1.6)], 1); self.t0 = np.sort(g.uniform(*t_span, n)); self.r = rise * g.uniform(.75, 1.25, n); self.wind = np.array([*wind, 0]); self.ph = g.uniform(0, 6.283, (n, 4)); self.size = g.uniform(.85, 1.15, n)

    def at(self, t):
        a = t - self.t0; k = a > 0; A = np.maximum(a, 0); P = self.x + self.wind * (A - 3 * (1 - np.exp(-A / 3)))[:, None]; P[:, 2] += self.r * (A - 1.2 * (1 - np.exp(-A / 1.2))); amp = np.minimum(A * .06, 2.2); P[:, 0] += amp * np.sin(A * .31 + self.ph[:, 0]); P[:, 1] += amp * np.sin(A * .23 + self.ph[:, 1]); tilt = .07 * np.sin(A * .9 + self.ph[:, 2]); glow = smooth(-.1, 1.5, a) * (.88 + .12 * np.sin(t * 5.3 + self.ph[:, 3]) * np.sin(t * 2.1 + self.ph[:, 2])) * (1 - smooth(110, 130, a)); return P, tilt, glow, k


# ------------------------------------------------------------------------------------------------ Blender
def _fx():
    import incidents_fx
    return incidents_fx


def glow_material(name="CEL_Glow"):
    """Light that is added to whatever is behind it: soft across the ribbon, no shadow, never sampled as a lamp."""
    X = _fx(); m, n = X._new(name)
    if n:
        u = X._geo(n, "u"); k = n.m("POWER", n.m("SUBTRACT", 1., n.m("MULTIPLY", u, u), clamp=True), 1.6); e = n("Emission", Color=X._geo(n, "glow", "Color"), Strength=k); n.out(n("AddShader", i0=e, i1=n("BsdfTransparent"))); m.cycles.emission_sampling = "NONE"; m["p992_nohaze"] = True
    return m


class Ribbons:
    """Camera-facing glowing lines, rebuilt for every frame."""

    def __init__(self, name, col=None):
        import bpy
        self.me = bpy.data.meshes.new(name); self.ob = _fx().obj(name, self.me, None, col); self.me.materials.append(glow_material()); self.ob.visible_shadow = self.ob.visible_diffuse = False

    def set(self, groups, cam, px, offset=(0, 0, 0)):
        """groups: [(P (n,m,3), C (n,m,3), width (n,m) or None)]; px: angle of one pixel. Lines never get thinner than 1.6 pixels."""
        V, F, C, U = [], [], [], []; k = 0; off = np.asarray(offset, float)
        for g in groups:
            P, c = np.asarray(g[0], float) + off, np.asarray(g[1], float); w = g[2] if len(g) > 2 and g[2] is not None else np.zeros(P.shape[:2]); n, m = P.shape[:2]; d = P - cam; r = np.linalg.norm(d, axis=2); T = np.gradient(P, axis=1); s = np.cross(T, d); L = np.linalg.norm(s, axis=2, keepdims=True); s = np.where(L > 1e-9, s / np.maximum(L, 1e-9), [1., 0, 0]); w = np.maximum(w, r * px * .62); V.append(np.stack([P - s * w[..., None], P, P + s * w[..., None]], 2).reshape(-1, 3)); C.append(np.repeat(c.reshape(-1, 3), 3, 0)); U.append(np.tile([-1., 0., 1.], n * m))
            i = (np.arange(n)[:, None] * m + np.arange(m - 1)[None]).ravel() * 3 + k; F += [np.stack([i + a, i + a + 1, i + a + 4, i + a + 3], 1) for a in (0, 1)]; k += 3 * n * m
        self.me.clear_geometry(); self.ob.hide_render = not V
        if not V:
            return
        V, F, C, U = np.concatenate(V), np.concatenate(F), np.concatenate(C), np.concatenate(U); me = self.me; me.vertices.add(len(V)); me.vertices.foreach_set("co", V.astype(np.float32).ravel()); me.loops.add(4 * len(F)); me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel()); me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, 4 * len(F), 4, dtype=np.int32))
        me.attributes.new("u", "FLOAT", "POINT").data.foreach_set("value", U.astype(np.float32)); me.attributes.new("glow", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.column_stack([C, np.ones(len(C))]).astype(np.float32).ravel()); me.update(calc_edges=True)


SLOTS = 5


class CloudLight:
    """Underside of the cloud deck lit from below or within by up to five sources, with real parallax and inverse-square falloff. Adds light only."""

    def __init__(self, base=900., cover=.6, radius=26000., center=(0, 0), scale=1400., col=None, seed=0):
        X = _fx(); a = np.linspace(0, 2 * np.pi, 64, endpoint=False); r = np.array([0., 1500, 4000, 8000, 14000, radius]); V = [[*center, base]] + [[center[0] + q * math.cos(x), center[1] + q * math.sin(x), base - q * q / 1.27e7] for q in r[1:] for x in a]; F = [[0, 1 + i, 1 + (i + 1) % 64, 0] for i in range(64)]; T = [[0, 1 + i, 1 + (i + 1) % 64] for i in range(64)]
        for j in range(len(r) - 2):
            for i in range(64):
                p, q = 1 + j * 64, 1 + (j + 1) * 64; T += [[p + i, q + i, q + (i + 1) % 64], [p + i, q + (i + 1) % 64, p + (i + 1) % 64]]
        m, n = X._new(f"CEL_CloudLight_{seed}")
        if n:
            pos = n("NewGeometry", _out="Position"); o = n("VectorMath", _set=dict(operation="ADD"), i0=pos, i1=(seed * 731., seed * 317., 0)); big = n("TexNoise", Vector=o, Scale=1. / scale, Detail=9., Roughness=.58, Distortion=.35); c = n.ramp(big, .62 - .34 * cover, .80 - .30 * cover); body = n.ramp(n("TexNoise", Vector=o, Scale=3.1 / scale, Detail=7., Roughness=.6), .25, .8); tex = n.m("MULTIPLY", c, n.m("ADD", .30, n.m("MULTIPLY", body, .9))); tot = None
            for i in range(SLOTS):
                p = n.attr(f"s{i}_p", "Vector"); d = n("VectorMath", _set=dict(operation="SUBTRACT"), i0=pos, i1=p); l2 = n("VectorMath", _out="Value", _set=dict(operation="DOT_PRODUCT"), i0=d, i1=d); h = n.m("ADD", n.m("ABSOLUTE", n("SeparateXYZ", _out="Z", Vector=d)), 320.); f = n.m("DIVIDE", n.m("MULTIPLY", h, 1e6), n.m("POWER", n.m("ADD", l2, n.m("MULTIPLY", h, h)), 1.5)); e = n("VectorMath", _set=dict(operation="SCALE"), i0=n.attr(f"s{i}_c", "Vector"), Scale=f); tot = e if tot is None else n("VectorMath", _set=dict(operation="ADD"), i0=tot, i1=e)
            dist = n("CameraData", _out="View Distance"); far = n.m("EXPONENT", n.m("MULTIPLY", dist, -1 / 13000.)); n.out(n("AddShader", i0=n("Emission", Color=tot, Strength=n.m("MULTIPLY", tex, far)), i1=n("BsdfTransparent"))); m.cycles.emission_sampling = "NONE"; m["p992_nohaze"] = True
        self.ob = X.obj("CEL_CloudLight", X.raw_mesh("CEL_CloudLight", V, T, [m]), None, col); self.ob.visible_shadow = self.ob.visible_diffuse = False; self.set([])

    def set(self, L):
        """L: [(position, rgb, strength)]"""
        for i in range(SLOTS):
            p, c, s = L[i] if i < len(L) else ((0, 0, 1e5), (0, 0, 0), 0.); self.ob[f"s{i}_p"] = [float(q) for q in p]; self.ob[f"s{i}_c"] = [float(q) * float(s) for q in c]
        self.ob.update_tag(); self.ob.hide_render = not L


class _Lamps:
    def __init__(self, n, name, col, size=20.):
        import bpy
        self.o = []
        for i in range(n):
            d = bpy.data.lights.new(f"{name}{i}", "POINT"); d.shadow_soft_size = size; o = _fx().obj(f"{name}{i}", d, None, col); o.visible_camera = o.visible_glossy = False; self.o.append(o)

    def set(self, L, at, level):
        """level: irradiance at the observer for strength 1 at 2500 m; falls with distance as in nature."""
        for i, o in enumerate(self.o):
            on = i < len(L); o.hide_render = not on
            if on:
                p, c, s = L[i]; o.location = p; m = max(c); o.data.color = [float(q) / m for q in c]; o.data.energy = float(s * level * 4 * math.pi ** 2 * 2500. ** 2 / math.pi)


class _Timed:
    def __init__(self, scene, camera, fps, frame0, t0):
        self.sc, self.cam, self.fps, self.f0, self.t0 = scene, camera, fps, frame0, t0

    def time(self, f):
        return (f - self.f0) / self.fps - self.t0

    def eye(self):
        import bpy
        bpy.context.view_layer.update(); return np.array(self.cam.matrix_world.translation), self.cam.data.angle / self.sc.render.resolution_x


class FireworksScene(_Timed):
    """Stars, glow, drifting smoke, light on clouds, water, road and buildings."""

    def __init__(self, show, scene, camera, collection=None, cloud=dict(base=1100., cover=.6), level=.05, cloud_gain=.24, brightness=1., smoke=True, fps=30, frame0=1, t0=0.):
        super().__init__(scene, camera, fps, frame0, t0); self.show, self.level, self.cg, self.b = show, level, cloud_gain, brightness; self.rib = Ribbons("CEL_Stars", collection); self.lamps = _Lamps(SLOTS, "CEL_Burst", collection, 25.); self.cloud = CloudLight(col=collection, **cloud) if cloud else None; self.plume = _fx().Plume("cel_smoke", show.smoke, (.75, .75, .77), 1., None, collection, voxel=9., detail=.9, aniso=.2) if smoke and show.shells else None

    def pose(self, frame):
        t = self.time(frame); cam, px = self.eye(); G_ = []
        for s in self.show.shells:
            if -s.rise < t - s.t and t < s.end:
                G_ += [(P, C * self.b, None) for P, C in s.ribbons(t)]
                f = s.flux(t)
                if f > .01:                                  # scatter in the haze around the burst
                    d = (s.p - cam) / np.linalg.norm(s.p - cam); up = np.array([0, 0, 1.]); P = s.p + up * np.linspace(-1.5, 1.5, 13)[:, None] * s.R; w = s.R * 1.5 * np.sqrt(np.clip(1 - np.linspace(-1, 1, 13) ** 2, 0, 1)) + .1; G_.append((P[None], (s.c0 * (.045 * f * np.cos(np.linspace(-1, 1, 13) * math.pi / 2) ** 2)[:, None] * self.b)[None], w[None]))
        self.rib.set(G_, cam, px); L = self.show.lights(t, SLOTS); self.lamps.set(L, cam, self.level)
        if self.cloud:
            self.cloud.set([(p, c, s * self.cg) for p, c, s in L])
        if self.plume:
            self.plume.pose(t, frame)


class SkyFire(_Timed):
    """Meteors and/or one fireball. The fireball lights the ground from its true direction."""

    def __init__(self, scene, camera, meteors=(), fireball=None, collection=None, brightness=1., light=.10, fps=30, frame0=1, t0=0.):
        import bpy
        super().__init__(scene, camera, fps, frame0, t0); self.m, self.fb, self.b, self.light = list(meteors), fireball, brightness, light; self.rib = Ribbons("CEL_Meteors", collection); self.lamp = None
        if fireball:
            d = bpy.data.lights.new("CEL_Fireball", "SUN"); d.angle = .01; d.color = (.80, 1., .88); self.lamp = _fx().obj("CEL_Fireball", d, None, collection); self.lamp.visible_glossy = False

    def pose(self, frame):
        t = self.time(frame); cam, px = self.eye(); G_ = [(P, C * self.b, W) for P, C, W in meteor_ribbons(self.m, t)]
        if self.fb:
            G_ += [(P, C * self.b, W) for P, C, W in self.fb.ribbons(t)]; u = float(np.clip(self.fb.u(t), 0, 1)); f = float(self.fb.flux(u)) if 0 < self.fb.u(t) < 1 else 0.; self.lamp.data.energy = f * self.light * math.pi; self.lamp.hide_render = f < 1e-3
            from mathutils import Vector
            self.lamp.rotation_euler = Vector(self.fb.dir([u])[0].tolist()).to_track_quat("Z", "Y").to_euler()
        self.rib.set(G_, cam, px, offset=cam)


class LightningScene(_Timed):
    """strikes: sky.lightning_schedule(state, duration, seed). Bolt, cloud glow and scene light all come from the strike's own place."""

    def __init__(self, strikes, scene, camera, collection=None, base=900., cover=.95, level=.35, cloud_gain=3.2, brightness=1., north_deg=0., fps=30, frame0=1, t0=0.):
        super().__init__(scene, camera, fps, frame0, t0); self.s, self.level, self.cg, self.b, self.base = strikes, level, cloud_gain, brightness, base; self.rib = Ribbons("CEL_Bolt", collection); self.lamps = _Lamps(2, "CEL_Strike", collection, 60.); self.cloud = CloudLight(base=base, cover=cover, scale=1900., col=collection, seed=3); self.at = np.array(camera.matrix_world.translation) * [1, 1, 0]

    def pose(self, frame):
        import sky
        t = self.time(frame); cam, px = self.eye(); G_, L = [], []
        for s in self.s:
            e = sky.lightning_envelope(s, t) * s["peak"]
            if e < .002:
                continue
            xy = bearing(s["az"]) * s["dist_m"]; z = min(s["height_m"], self.base + 500.); mid = self.at + [*xy, self.base * .55 if s["kind"] == "ground" else z]; L.append((mid, np.array([.80, .86, 1.]), e * (3. if s["kind"] == "ground" else 1.6))); x = t - s["t"]
            for i, q in enumerate(sky.lightning_bolt(s)):
                P = np.array(q["points"]); P[:, 2] = P[:, 2] * min(1, (self.base + 60) / s["height_m"]); n = len(P); lead = min(1., x / .030) if i else 1.; k = max(2, int(n * lead)); P = P[:k]; c = np.tile([.82, .88, 1.], (k, 1)) * (34 if i == 0 else 9) * e ** (1.7 if i == 0 else 2.6) * self.b
                if i:
                    c = c * np.linspace(1, .15, k)[:, None]
                G_.append(((P + self.at)[None], c[None], np.full((1, k), q["radius"] * 1.5)))
                if i == 0:
                    G_.append(((P + self.at)[None], c[None] * .006, np.full((1, k), 60.)))
        self.rib.set(G_, cam, px); self.lamps.set(L, cam, self.level); self.cloud.set([(p + [0, 0, 300. if p[2] < self.base else 0], c, s * self.cg) for p, c, s in L])


class Rainbow(_Timed):
    """Bow around the true antisolar point, drawn on a rain curtain `dist` metres from the camera, so nearer buildings and hills hide it."""

    def __init__(self, state, scene, camera, collection=None, dist=2500., strength=None, gain=.22, patchy=.55, seed=0, fps=30, frame0=1, t0=0.):
        import sky
        super().__init__(scene, camera, fps, frame0, t0); q = sky.rainbow(state); self.info = q; s = q["strength"] if strength is None else strength; ax = np.array(q["axis"], float); ax /= np.linalg.norm(ax); u = np.cross(ax, [0, 0, 1.]); u /= np.linalg.norm(u); v = np.cross(u, ax)
        th = np.concatenate([np.linspace(20, 40, 16), np.arange(40.1, 43.2, .06), np.linspace(43.4, 49.4, 10), np.arange(49.6, 55., .1), np.linspace(55.4, 60, 6)]); ph = np.radians(np.arange(0, 360.1, 1.)); c = rainbow_colors(th); T, P = np.meshgrid(np.radians(th), ph, indexing="ij"); D = np.cos(T)[..., None] * ax + np.sin(T)[..., None] * (np.cos(P)[..., None] * v + np.sin(P)[..., None] * u)
        w = 1 - patchy * (.5 + .5 * np.sin(P * 2.3 + seed) * np.sin(P * 5.1 + 2 * seed + 1)); C = c[:, None] * (w * smooth(-.01, .03, D[..., 2]))[..., None] * s * gain; a, b = T.shape; i = np.arange(a * b).reshape(a, b); F = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4); F = F[(D.reshape(-1, 3)[F][:, :, 2] > -.02).all(1)]
        X = _fx(); m, n = X._new("CEL_Rainbow")
        if n:
            n.out(n("AddShader", i0=n("Emission", Color=X._geo(n, "glow", "Color"), Strength=1.), i1=n("BsdfTransparent"))); m.cycles.emission_sampling = "NONE"; m["p992_nohaze"] = True
        self.ob = X.obj("CEL_Rainbow", X.raw_mesh("CEL_Rainbow", (D * dist).reshape(-1, 3), F, [m], attrs=dict(glow=np.concatenate([C, np.ones((a, b, 1))], -1).reshape(-1, 4))), None, collection); self.ob.visible_shadow = self.ob.visible_diffuse = self.ob.visible_glossy = False

    def pose(self, frame):
        self.ob.location = self.eye()[0]


class LanternScene(_Timed):
    """Sky lanterns with glowing paper; a few near ones carry real lamps."""

    def __init__(self, plan, scene, camera, collection=None, gain=1., lamps=4, fps=30, frame0=1, t0=0.):
        super().__init__(scene, camera, fps, frame0, t0); import celebrations_dress as D; import traffic
        D.register_materials(); self.p, self.gain = plan, gain; me = traffic._mesh("CEL_skylantern", D.sky_lantern()); self.o = [_fx().obj(f"CEL_lantern{i}", me, None, collection) for i in range(plan.n)]; self.l = _Lamps(lamps, "CEL_LanternLamp", collection, .15)

    def pose(self, frame):
        t = self.time(frame); P, tilt, g, on = self.p.at(t); cam, _ = self.eye()
        for i, o in enumerate(self.o):
            o.hide_render = not on[i]; o.location = P[i]; o.rotation_euler = (tilt[i], tilt[i] * .6, i * 1.3); o.scale = [self.p.size[i]] * 3; o["glow"] = float(g[i] * self.gain); o.update_tag()
        near = sorted(np.nonzero(on)[0], key=lambda i: np.linalg.norm(P[i] - cam))[:len(self.l.o)]
        for o in self.l.o:
            o.hide_render = True
        for o, i in zip(self.l.o, near):
            o.hide_render = False; o.location = P[i] + [0, 0, .3]; o.data.color = (1., .55, .2); o.data.energy = float(30 * g[i] * self.gain)
