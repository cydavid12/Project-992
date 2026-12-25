"""Terrain: macro field + style detail + exact road carving -> adaptive mesh. See TERRAIN_API.md."""
import numpy as np
from terrain_core import (TAU, blur, facets, fbm, grad, gullies, perlin, polyline_query, rand2, resample, smax, smin, smooth)
from terrain_forms import Field, coast, dunes, fjord, hills, lava_field, mountains, plain, snow_field
from terrain_mesh import (Frame, MeshData, adaptive_grid, basalt_columns, boulder, boulder_set, cliff, clump, floating_rock, instance,
                          merge, scatter_faces, tuft)

MASKS = ("rock", "grass", "scree", "snow", "sand", "wet", "moss")
# outer distance from the camera path, cell size
BANDS = {"final": ((5, .25), (14, .5), (36, 1), (100, 2), (260, 4), (800, 8), (2000, 16), (1e9, 32)),
         "draft": ((7, .5), (18, 1), (60, 2), (200, 4), (700, 8), (2000, 16), (1e9, 32))}
# rock_lo/hi: slope (rise/run) where bare rock starts and is complete. fac, soft: relief of rock joints and of soil, per metre of wavelength.
_S = dict(rock_lo=.75, rock_hi=1.15, fac=.16, soft=.035, gully=1.4, scree=.85, grass=1.0, moss=0.0, sand=0.0, bare=0.0, snowline=None, crag=1.0, waves=(90, 30, 9, 3, 1))
STYLES = {"alpine": dict(_S, treeline=2300), "norway": dict(_S, moss=.35, fac=.18), "iceland": dict(_S, moss=.75, grass=.55, bare=.35, soft=.045),
          "lava": dict(_S, crag=0, rock_lo=.05, rock_hi=.4, fac=.34, soft=.05, gully=0, scree=.6, grass=.15, moss=.7, bare=.75),
          "limestone": dict(_S, rock_lo=.6, rock_hi=1.0, fac=.17, grass=.8, bare=.25), "desert": dict(_S, crag=.5, fac=.13, soft=.012, gully=.35, sand=1.0, grass=0, scree=.5),
          "snow": dict(_S, soft=.015, snowline=-1e6), "tropical": dict(_S, sand=.35, soft=.02), "floating": dict(_S), "urban": dict(_S, crag=0, soft=.01, gully=0)}


class _Road:
    """One carved road. Far points use a coarse polyline, near points the exact surface when there is one."""
    def __init__(self, surf=None, points=None, half_width=5.5, bank=0.0, cut_deg=62, fill_deg=34, ditch=0.45, clearance=0.35,
                 tunnels=(), bridges=(), bridge_drop=6, tunnel_height=6.5, laps=3):
        self.surf, self.cut, self.fill = surf, np.tan(np.radians(cut_deg)), np.tan(np.radians(fill_deg))
        self.ditch, self.clear, self.drop, self.tall = ditch, clearance, bridge_drop, tunnel_height
        self.loop = bool(surf is not None and surf.seg.loop); self.L = surf.length if surf is not None else None
        if surf is not None:
            k = laps if self.loop else 0
            n = max(2, int(round(self.L / 4))); st = np.arange(-k * n, (k + 1) * n + 1) * (self.L / n)
            p = surf.c.pos(st); c = surf.side_t
            self.hw = np.stack([surf.c.lerp(c[q]["cum"][5], st) for q in ("left", "right")], 1)
            tunnels = [(t["s0"], t["s1"]) for t in surf.seg.tunnels]; bridges = [(b["s0"], b["s1"]) for b in surf.seg.bridges]
            self.bank = np.zeros(len(st))
        else:
            p0 = np.asarray(points, float)
            b = np.broadcast_to(np.asarray(bank, float), len(p0))
            q, st = resample(np.c_[p0, b], 4.0); p, self.bank = q[:, :3], np.tan(q[:, 3]); self.L = st[-1]
            self.hw = np.full((len(st), 2), float(half_width))
        self.p, self.st, self.tunnels, self.bridges = p, st, list(tunnels), list(bridges)
        if self.loop and np.hypot(*surf.c.step[:2]) > 1:          # queries arrive wrapped into one lap
            k = (st >= -1.2 * self.L) & (st <= 2.2 * self.L); self.p = p = p[k]; self.st = st = st[k]; self.hw = self.hw[k]; self.bank = self.bank[k]
        self.cp = p[::4] if (len(p) - 1) % 4 == 0 else np.r_[p[::4], p[-1:]]

    def _span(self, s, spans, pad=0):
        s = np.mod(s, self.L) if self.loop else s
        return np.any([(s > a - pad) & (s < b + pad) for a, b in spans] or [np.zeros(np.shape(s), bool)], axis=0)

    def query(self, x, y):
        """distance outside the formation, edge height, station, side, tunnel, bridge, centreline distance"""
        d, _, sd, i, t = polyline_query(x, y, self.cp)
        m = d < 75
        if m.any():
            d2, _, s2, i2, t2 = polyline_query(x[m], y[m], self.p)
            w = smooth(75, 60, d2)
        j = np.minimum(i * 4, len(self.st) - 1); j1 = np.minimum(j + 4, len(self.st) - 1)
        f = lambda a: a[j] * (1 - t) + a[j1] * t
        st = f(self.st); z = f(self.p[:, 2]); hw = np.where(sd > 0, f(self.hw[:, 1]), f(self.hw[:, 0])); bk = f(self.bank)
        if m.any():
            g = lambda a: a[i2] * (1 - t2) + a[i2 + 1] * t2
            mix = lambda a, b: a[m] * (1 - w) + b * w
            d[m] = mix(d, d2); sd[m] = np.where(w > 0, s2, sd[m]); st[m] = np.where(w > 0, g(self.st), st[m])
            z[m] = mix(z, g(self.p[:, 2])); hw[m] = np.where(sd[m] > 0, g(self.hw[:, 1]), g(self.hw[:, 0])); bk[m] = g(self.bank)
        out = d - hw
        z = z - bk * sd * np.minimum(d, hw)
        if self.surf is not None:
            n = np.flatnonzero(out < 24)
            if len(n):
                s, u = self.surf.project(x[n], y[n], s_hint=st[n]); T = self.surf.side_t; L = self.surf.c.lerp
                lim = np.where(u >= 0, L(T["right"]["cum"][5], s), L(T["left"]["cum"][5], s))
                uc = np.clip(np.abs(u), 0, lim) * np.where(u >= 0, 1, -1)
                e = self.surf.c.pos(s)[..., 2] + self.surf.rel_height(s, uc)
                over = self.surf._over; gap = np.abs(u) - lim
                o = np.where(over > .01, np.hypot(over, np.maximum(gap, 0)), gap)
                w = smooth(24, 14, np.maximum(out[n], o))
                out[n] = out[n] * (1 - w) + o * w; z[n] = z[n] * (1 - w) + e * w
        return out, z, st, sd, self._span(st, self.tunnels), self._span(st, self.bridges), d


def lava_coast(shore, size=(5000, 5000), center=(0, 0), land_side="left", kind="rocky", cliff=14, relief=140, lava=5, lobe=45, age=.45, seed=0, cell=None):
    """Lava flows over an eroded coastal plain, ending in a broken black shore."""
    c = coast(shore, size, center, land_side, kind, cliff, relief, 40, cell, seed); X, Y = c.coords()
    l = lava_field(size, center, lava, lobe, 0, age, None, c.cell, seed + 5); e = c.layers["shore"]
    c.z = c.z + l.sample(X, Y) * smooth(-12, 45, e); c.layers["lobe_edge"] = l.sample_layer("lobe_edge", X, Y) * (e > 0); c.layers["age"] = np.full(c.z.shape, age)
    return c


def loop_axis(surf, laps=2, step=25):
    """Centreline of a repeated lap, extended `laps` each way: use as axis/shore for the macro field."""
    n = int(surf.length / step); return surf.c.pos(np.arange(-laps * n, (laps + 1) * n + 1) * (surf.length / n))


class Terrain:
    def __init__(self, field, style="alpine", seed=0, loop=None):
        """loop: a loop road.Surface (or its [dx, dy] lap step). The land then repeats exactly once per lap."""
        self.f, self.style, self.seed, self.p = field.copy(), style, int(seed), dict(STYLES[style])
        self.roads, self.channels, self.pads, self.snow, self.wet = [], [], [], None, []
        self.step = None; self.fr = Frame(); self.far_detail = False; self._skin_ = (None, None)
        if loop is not None:
            st = np.asarray(loop.c.step if hasattr(loop, "c") else loop, float)
            if hasattr(loop, "c") and abs(loop.c.turn) > 1e-6:
                st = np.zeros(3)                                       # closed circuit: the world simply stands still
            if len(st) > 2 and abs(st[2]) > .02:
                raise ValueError("a lap must end at the height it started; route climbs %.2f m" % st[2])
            if np.hypot(*st[:2]) > 1:
                self.step = st[:2].copy(); self.lap = float(np.hypot(*self.step))
                o = loop.c.p[0][:2] if hasattr(loop, "c") else (0, 0)
                self.fr = Frame(o, np.arctan2(self.step[1], self.step[0]))

    # -------------------------------------------------- macro edits
    def fit_to_route(self, route, radius=500, offset=0):
        if hasattr(route, "c"):
            r = _Road(surf=route); p = r.p[(r.st >= -2 * r.L) & (r.st <= 3 * r.L)]
        else:
            p = resample(np.asarray(route, float), 20)[0]
        p = p[::max(1, int(20 / max(np.linalg.norm(p[1, :2] - p[0, :2]), 1)))]
        x0, y0, x1, y1 = self.f.bounds; m = 1.2 * radius
        p = p[(p[:, 0] > x0 - m) & (p[:, 0] < x1 + m) & (p[:, 1] > y0 - m) & (p[:, 1] < y1 + m)]
        dz = p[:, 2] + offset - self._macro(p[:, 0], p[:, 1])
        X, Y = self.f.coords(); add = np.zeros(X.shape).ravel(); X, Y = X.ravel(), Y.ravel()
        near = polyline_query(X, Y, p[::3] if len(p) > 6 else p)[0]; k = np.flatnonzero(near < radius)
        for a in range(0, len(k), 20000):
            q = k[a:a + 20000]; D = (X[q, None] - p[:, 0]) ** 2 + (Y[q, None] - p[:, 1]) ** 2
            w = 1 / (D + 30.0 ** 2) ** 2
            add[q] = (w @ dz) / w.sum(1) * smooth(radius, .15 * radius, near[q])
        self.f.z += add.reshape(self.f.z.shape)
        return self

    def carve_road(self, points, **k):
        self.roads.append(_Road(points=points, **k)); return self

    def carve_surface(self, surf, **k):
        self.roads.append(_Road(surf=surf, **k)); return self

    def carve_channel(self, points, half_width=8, depth=2.0, bank_deg=30):
        self.channels.append((resample(points, 4.0)[0], half_width, depth, np.tan(np.radians(bank_deg)))); return self

    def pad(self, x, y, z, radius, blend=12):
        self.pads.append((x, y, z, radius, blend)); return self

    def add_snow(self, depth=0.5, line=None, band=150, wind_deg=20, clear_road=True):
        self.snow = dict(depth=depth, line=-1e9 if line is None else line, band=band, a=np.radians(wind_deg), clear=clear_road); return self

    # -------------------------------------------------- evaluation
    def _macro(self, x, y):
        return self._wrap(lambda X, Y: self.f.sample(X, Y), x, y)

    def _wrap(self, fn, x, y, *extra):
        """Evaluate fn so that the result repeats with the lap: the last 35 % of a lap fades into the lap before it."""
        if self.step is None:
            return fn(x, y, *extra)
        a, b = self.fr.local(x, y); a = np.mod(a, self.lap); X, Y = self.fr.world(a, b)
        r = fn(X, Y, *extra); w = smooth(.65, 1.0, a / self.lap); k = np.flatnonzero(w > 0)
        if len(k):
            q = fn(X[k] - self.step[0], Y[k] - self.step[1], *[e[k] for e in extra]); w = w[k]
            one = lambda u, v: _put(u, k, u[k] * (1 - w) + v * w)
            r = tuple(one(u, v) for u, v in zip(r, q)) if isinstance(r, tuple) else one(r, q)
        return r

    def _skin(self):
        """Land wider than 5 km that stands still gets the eroded mountains of terrain_far from 300 m (full at 800 m) off the road. Opt in with far_detail = True or a region name."""
        if not self.far_detail or self.step is not None or not self.roads or min(self.f.size) < 5000 or self.style in ("urban", "snow", "floating"):
            return None
        z = self.f.z; k = (float(z.sum()), float(z[::7, ::5].std()), repr(self.snow))
        if self._skin_[0] != k:
            import terrain_far as TF
            region = self.far_detail if self.far_detail is not True else None; self._skin_ = (k, TF.bake(self.f, self.style, region, self.seed + 1, self.snow, TF.sea_level(self.f, self.style), mesh=False))
        return self._skin_[1]

    def _far_blend(self, x, y, d, z):
        k = np.flatnonzero(d > 300)
        if len(k):
            s = self._skin()
            if s is not None:
                w = smooth(300, 800, d[k]); z = _put(z, k, z[k] * (1 - w) + s.height(x[k], y[k]) * w)
        return z

    def _natural(self, x, y, d):
        """Field plus relief at every wavelength the mesh can hold at distance d from the road."""
        p, sd = self.p, self.seed
        z, gx, gy = self.f.sample(x, y, True); sl = np.hypot(gx, gy)
        lim = lambda wl: next((D for D, c in reversed(BANDS["final"]) if c <= wl / 3.2), 0)
        W = lambda wl: smooth(1.0, .55, d / max(lim(wl), 1e-3))
        und = smooth(-4, .5, z) if self.f.layers.get("shore") is not None else 1.0
        if p["gully"]:
            wls = [w for w in (120, 60, 30, 15) if w < 5 * self.f.cell]
            z = z + gullies(x, y, gx, gy, wls, W, sd + 100, p["gully"]) * und
        r = smooth(p["rock_lo"], p["rock_hi"], sl + .45 * fbm(x / 60, y / 60, 4, seed=sd + 3))
        sand = np.clip(self.f.sample_layer("sand", x, y), 0, 1); r = r * (1 - sand)
        if p["bare"]:
            r = np.maximum(r, p["bare"] * smooth(-.1, .25, fbm(x / 45, y / 45, 4, seed=sd + 4)) * (1 - sand))
        if r.max() > .01 and p["crag"]:                                       # ridges and buttresses that the eroded grid is too coarse to hold
            k = np.flatnonzero(r > .01); w = r[k] * p["crag"] * (und if np.isscalar(und) else und[k]) * smooth(30, 160, d[k])
            z[k] += w * (30 * fbm(x[k] / 330, y[k] / 330, 5, .52, seed=sd + 30, ridged=True) + 26 * facets(x[k] / 150, y[k] / 150, sd + 31, .8))
        keep = 1.0 - (.8 * self._snowfall(x, y, z, sl) if self.snow else 0)
        for i, wl in enumerate(p["waves"]):
            w = W(wl) * keep; k = np.flatnonzero(w > .001)
            if not len(k):
                continue
            X, Y, R = x[k], y[k], r[k]
            f = np.zeros(len(k)); m = R > .01
            if m.any():
                f[m] = R[m] * p["fac"] * min(wl, 70) * facets(X[m] / wl + .3 * Y[m] / wl, Y[m] / wl - .2 * X[m] / wl, sd + 200 + i)
            s = p["soft"] * wl ** .8 * (1 - R) * (1 - .8 * sand[k]) * perlin(X / wl, Y / wl, sd + 220 + i)
            z[k] += (f + s) * w[k] * (und if np.isscalar(und) else und[k])
        return z, sl, r, sand

    def _snowfall(self, x, y, z, sl):
        s = self.snow; u, v = x * np.cos(s["a"]) + y * np.sin(s["a"]), -x * np.sin(s["a"]) + y * np.cos(s["a"])
        n = fbm(u / 70, v / 28, 4, seed=self.seed + 300)
        return smooth(-.5, .5, (z - s["line"]) / s["band"] + .9 * n) * smooth(1.9, 1.1, sl + .5 * n)

    def _eval(self, x, y, full=True):
        """dict of flat arrays: z, d (outside the nearest formation), and what the masks need."""
        x, y = np.asarray(x, float).ravel(), np.asarray(y, float).ravel()
        rx, ry = x, y
        if self.step is not None:
            a, b = self.fr.local(x, y); rx, ry = self.fr.world(np.mod(a, self.lap), b)
        roads = [r.query(rx, ry) for r in self.roads]
        d = np.min([q[0] for q in roads], axis=0) if roads else np.zeros(len(x))
        if full:
            z, sl, r, sand = self._wrap(self._natural, x, y, np.maximum(d, 0)); z = self._far_blend(x, y, d, z)
        else:
            z = self._far_blend(x, y, d, self._macro(x, y)); sl = r = sand = np.zeros(len(x))
        out = dict(sl=sl, r=r, sand=sand, d=d if roads else np.full(len(x), 1e4), cut=np.zeros(len(x)), hole=np.zeros(len(x), bool), wall=np.zeros(len(x)))
        for P, hw, dep, bk in self.channels:
            c, _, _, i, t = polyline_query(x, y, P); wz = P[i, 2] * (1 - t) + P[i + 1, 2] * t
            e = c - hw * (1 + .18 * fbm(x / 22, y / 22, 3, seed=self.seed + 60))
            z = np.where(e < 0, np.minimum(z, wz - dep * (1 - (np.clip(1 + e / hw, 0, 1)) ** 2)), smin(z, wz + .05 + e * bk + .02 * np.maximum(e, 0) ** 1.5, 1.5))
            z = np.where(e >= 0, np.maximum(z, wz + .12 * np.minimum(e, 3)), z); out["r"] = np.where((e > -2) & (e < 5), np.maximum(out["r"], .3), out["r"])
        for px, py, pz, R, B in self.pads:
            w = smooth(R + B, R, np.hypot(x - px, y - py)); z = z * (1 - w) + pz * w
        if self.snow:
            cov = self._wrap(lambda X, Y, Z, S: self._snowfall(X, Y, Z, S), x, y, z, sl); out["snow"] = cov
            z = z + self.snow["depth"] * cov * (.75 + .5 * self._wrap(lambda X, Y: fbm(X / 14, Y / 5, 3, seed=self.seed + 310), x, y))
        jag = self._wrap(lambda X, Y: 1.5 * facets(X / 5, Y / 5, self.seed + 81) + .55 * facets(X / 1.7, Y / 1.7, self.seed + 82)
                         + 2.2 * perlin(X / 17, Y / 17, self.seed + 83), x, y) if full and roads else 0
        crag = self._wrap(lambda X, Y: 11 * facets(X / 46, Y / 46, self.seed + 85, .8) + 4.5 * facets(X / 16, Y / 16, self.seed + 86) + 9 * fbm(X / 70, Y / 70, 4, seed=self.seed + 87), x, y) if full and roads else 0
        ledge = self._wrap(lambda X, Y: 1.6 * fbm(X / 120, Y / 120, 4, seed=self.seed + 88), x, y) if full and roads else 0
        for k, (o, zr, st, side, tun, bri, dc) in enumerate(roads):
            R = self.roads[k]
            e = o - 2.4; soil = smooth(0, 5, e)
            hi = np.maximum(e, 0) * R.cut; big = smooth(4, 45, hi) * crag if full else 0          # above about 18 m a cut becomes natural cliff
            hi = np.maximum(e + soil * jag + big, 0) * R.cut * (.35 + .65 * smooth(0, 3, e)); hi = hi + .85 * np.maximum(hi - 18, 0)
            if full:                                                       # benches between beds keep a tall face from reading as a curtain
                t = hi / 15 + ledge; fr = t - np.floor(t); hi = hi + 15 * .75 * smooth(8, 30, hi) * (np.where(fr < .4, fr * .3, .12 + (fr - .4) * .88 / .6) - fr)
            up = zr + .15 + hi
            dn = zr - .10 - np.maximum(o - .7 + .4 * soil * jag, 0) * R.fill
            zc = np.maximum(smin(z, up, .8), dn)
            under = bri * smooth(36 + 1.5 * R.drop, 10 + R.drop, o)            # 1 below and beside a deck, 0 for hills that merely share its stations
            cutting = smooth(.3, 2.0, z - up); out["cut"] = np.maximum(out["cut"], np.where(o > 1.6, cutting * smooth(1.6, 3.2, o), 0) * ~tun * (1 - under))
            out["wall"] = np.maximum(out["wall"], np.where((o > 0) & (z - up > 25), 1.0, 0))
            bank = self.snow["depth"] * 1.3 * out["snow"] * np.exp(-((o - 1.5) / .75) ** 2) * (1 + .5 * (jag / 2 if full else 0)) if self.snow and self.snow["clear"] else 0
            prof = zr - .03 - R.ditch * smooth(.1, 1.1, o) * smooth(2.7, 1.5, o) * (0 if self.snow else 1) + bank + .03 * smooth(.1, .8, o) * (jag if full else 0)
            w = smooth(1.4, 3.0, o); zn = prof * (1 - w) + zc * w
            zn = np.where(o < 0, zr - .03 - (R.clear - .03) * smooth(-.05, -.45, o), zn)
            zn = np.where(bri, np.minimum(z, zr - R.drop + .6 * np.maximum(o, 0)) * under + smin(z, up, .8) * (1 - under), zn)
            out["hole"] |= tun & (o < .6) & (z < zr + R.tall)
            z = np.where(tun, z, zn)
            if self.snow and self.snow["clear"]:
                out["snow"] = np.where(o < 0, 0, out["snow"])
        out["z"] = z
        return out

    def height(self, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        z = self._eval(x, y)["z"].reshape(x.shape); return float(z) if z.ndim == 0 else z

    def ground(self, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        z = self._eval(x, y, False)["z"].reshape(x.shape); return float(z) if z.ndim == 0 else z

    def normal(self, x, y, e=0.25):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        n = np.stack([self.height(x - e, y) - self.height(x + e, y), self.height(x, y - e) - self.height(x, y + e), np.full(x.shape, 2 * e)], -1)
        return n / np.linalg.norm(n, axis=-1, keepdims=True)

    def slope_deg(self, x, y):
        return np.degrees(np.arccos(np.clip(self.normal(x, y)[..., 2], -1, 1)))

    def masks(self, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); n = self.normal(x, y, .6)
        M = self._masks(x.ravel(), y.ravel(), self._eval(x, y), n[..., 2].ravel()); return {k: M[k].reshape(x.shape) for k in MASKS}

    def route_info(self, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); q = [r.query(x.ravel(), y.ravel()) for r in self.roads]
        i = np.argmin([a[6] for a in q], axis=0); r = np.arange(x.size)
        return tuple(np.array([a[k] for a in q])[i, r].reshape(x.shape) for k in (6, 2, 3))

    def _masks(self, x, y, e, nz):
        p = self.p; sl = np.sqrt(np.maximum(1 / np.maximum(nz, .02) ** 2 - 1, 0)); z, d = e["z"], e["d"]

        def fields(X, Y):
            return (fbm(X / 38, Y / 38, 5, seed=self.seed + 400), fbm(X / 210, Y / 210, 4, seed=self.seed + 401), fbm(X / 6, Y / 6, 4, seed=self.seed + 402),
                    *(self.f.sample_layer(k, X, Y) for k in ("sediment", "curv", "flow", "lobe_edge")))
        n, big, fine, sed, curv, flow, edge = self._wrap(fields, x, y)
        # Broken ground reads as rock where the macro slope is steep and where the built face itself is steep.
        rock = np.maximum(smooth(p["rock_lo"] - .1, p["rock_hi"], .55 * sl + .45 * np.maximum(e["sl"], 0) + .22 * n), e["r"] * smooth(-.35, .25, fine + .5 * (sl - .5)))
        if p["bare"] < .5:
            rock = np.maximum(rock * smooth(.25, .62, sl + .1 * n), 0)
        e["cut"] = e["cut"] * (1 - np.maximum(p["sand"], e["sand"])); rock = np.maximum(rock, e["cut"] * smooth(.35, .75, sl + .2 * fine))
        scree = p["scree"] * smooth(.42, .6, sl + .1 * n) * smooth(1.05, .75, sl) * np.clip(.35 + 1.6 * sed - .8 * curv + .8 * n + .5 * flow, 0, 1)
        scree = np.maximum(scree, .8 * smooth(.35, .6, fine + .9 * flow - .3) * smooth(.15, .4, sl))
        scree = np.maximum(scree, smooth(1.7 + .7 * fine, .4 + .7 * fine, d) * (d > -1) * (1 - .85 * (p["sand"] > .9)))                   # gravel shoulder at the road edge
        scree = np.maximum(scree, .75 * e["cut"] * smooth(5, 2, d) * (d > 0))
        tl = p.get("treeline"); alt = smooth(tl - 250, tl + 350, z + 250 * n) if tl else 0
        green = p["grass"] * (1 - alt) * smooth(-.95, -.35, n + .6 * big + (p["grass"] - .5)); moss = p["moss"] * smooth(-.35, .3, big + .5 * n + .3 * (p["moss"] - .5) - 1.2 * edge * (p["bare"] > .5) + .25)
        sand = np.maximum(p["sand"], e["sand"]) * (1 - .0 * rock)
        snow = np.zeros(len(x))
        if self.snow:
            snow = smooth(.25, .6, e["snow"] + .25 * fine) * smooth(1.9, 1.2, sl)
        elif p["snowline"] is not None or "snowpack" in self.f.layers:
            snow = smooth(1.3, .9, sl)
        snow = np.where(d < 0, 0, snow)
        wet = np.zeros(len(x))
        for lv, reach in self.wet:
            wet = np.maximum(wet, smooth(lv + reach * (1 + .6 * n), lv + .25 * reach, z))
        # priority: snow, rock, scree, moss, sand, grass; whatever is left is thin stony soil
        M = {}; left = np.ones(len(x))
        for k, v in (("snow", snow), ("rock", rock), ("scree", scree), ("sand", sand), ("moss", moss), ("grass", green)):
            M[k] = np.clip(v, 0, 1) * left; left = left - M[k]
        M["scree"] += left
        M["wet"] = wet; q = 1 - .5 * wet                                         # the seven sum to 1; the shader undoes this
        for k in MASKS:
            if k != "wet":
                M[k] = M[k] * q
        M["wet"] = .5 * wet; M["retaining"] = e["wall"]; M["road_d"] = np.clip(d, -20, 1e4)
        return M

    # -------------------------------------------------- meshes
    def _focus(self, s_range, focus):
        if focus is not None:
            f = np.asarray(focus, float).reshape(-1, np.shape(focus)[-1])[:, :2]
            return np.r_[f, f + .01] if len(f) == 1 else f
        P = []
        for r in self.roads:
            a, b = s_range or (0, r.L)
            if r.loop and self.step is not None:
                a, b = -r.L * 1.2, r.L * 2.2
            P.append(r.p[(r.st >= a - 4) & (r.st <= b + 4), :2][::2])
        return max(P, key=len) if P else np.array([[self.f.bounds[0] + self.f.size[0] / 2, self.f.bounds[1] + self.f.size[1] / 2]] * 2) + [[0, 0], [.01, 0]]

    def _target(self, quality, focus):
        s = self._skin(); seen = None
        if s is not None:
            import terrain_far as TF
            p = self.roads[0].p; E = p[np.linspace(0, len(p) - 1, 8).astype(int)] + [0, 0, 3]; Z = np.load(s.maps["z"], mmap_mode="r"); seen = TF.view_target(np.asarray(Z), s.rect[2], s.rect[0], s.rect[1], E, 300.)
        B = BANDS[quality]; D, C = np.array([b[0] for b in B]), np.array([b[1] for b in B])

        def fn(x, y, r):
            d = polyline_query(x, y, focus)[0] - r
            for q in self.roads[1:]:
                d = np.minimum(d, np.maximum(polyline_query(x, y, q.p[::2])[0] - r, polyline_query(x, y, focus)[0] * .15))
            c = C[np.searchsorted(D, np.maximum(d, 0))]; k = np.flatnonzero(d > 700)
            if seen is not None and len(k):                              # mountainsides in view get finer cells than hidden ones
                c = np.array(c, float); c[k] = np.minimum(c[k], np.maximum(seen(x[k], y[k], r), 12. if quality == "final" else 24.))
            return c
        return fn

    def mesh(self, quality="draft", s_range=None, focus=None, extent=None, band=2200):
        """extent = (x0, y0, x1, y1). On a lap the mesh is one lap long and `band` metres to each side."""
        foc = self._focus(s_range, focus); tg = self._target(quality, foc)
        lap = self.step is not None
        if lap:
            na = max(1, round(self.lap / 32)); root = self.lap / na; b = int(np.ceil(band / root)); fr = self.fr
            a, c, size, F = adaptive_grid(fr, 0.0, -b * root, root, na, 2 * b, tg, 7, True); x, y = fr.world(a, c)
        else:
            x0, y0, x1, y1 = extent or self.f.bounds; root = 32.0
            a, c, size, F = adaptive_grid(Frame(), x0, y0, root, int((x1 - x0) // root), int((y1 - y0) // root), tg, 7); x, y = a, c
        # nudge vertices off the lattice so that no grid direction shows; lap ends move alike
        j = .22 * size * np.where(np.abs(a - (0 if lap else x[0])) < 1e-6, 0, 1)
        if lap:
            j = np.where((a < 1e-6) | (a > self.lap - 1e-6), 0, j)
        i = np.round(a * 8).astype(np.int64), np.round(c * 8).astype(np.int64)
        x, y = x + j * (rand2(*i, 7) * 2 - 1), y + j * (rand2(*i, 8) * 2 - 1)
        N = 200000; E = [self._eval(x[k:k + N], y[k:k + N]) for k in range(0, len(x), N)]
        e = {k: np.concatenate([q[k] for q in E]) for k in E[0]}
        if lap:                                                      # sink the outer rim behind its last ridge; the far ring takes over
            e["z"] = e["z"] - 500 * smooth(band * .86, band, np.abs(c)) ** 2 * self._sink
        md = MeshData(np.c_[x, y, e["z"]], F, {}, np.c_[x, y]); n = md.normals()
        md.attrs = {k: v for k, v in self._masks(x, y, e, n[:, 2]).items()}
        if e["hole"].any():
            md.faces = [f[~e["hole"][f].any(1)] for f in md.faces]
        return md
    _sink = 1.0

    def build(self, collection, name, quality="draft", s_range=None, focus=None, extent=None, material=None, origin=(0, 0, 0),
              band=2200, laps=(-2, 5), far=None, far_period=60.0):
        """Returns objects. On a lap: one mesh shared by tiles laps[0]..laps[1], plus `far` (a wider Field) as a ring that travels with the car."""
        import bpy, terrain_mat
        mat = material or terrain_mat.material(self.style, self.step, self._skin(), origin)
        md = self.mesh(quality, s_range, focus, extent, band); ob = md.build(collection, name, mat, origin); out = [ob]
        if self.step is None:
            return out
        for k in range(laps[0], laps[1] + 1):
            if k:
                t = bpy.data.objects.new(f"{name}_t{k}", ob.data); t.location = np.asarray(origin) + [*(k * self.step), 0]; collection.objects.link(t); out.append(t)
        if far is not None:
            out.append(self.far_ring(collection, name + "_far", far, band, laps, origin, far_period))
        return out

    def far_ring(self, collection, name, far, band=2200, laps=(-2, 5), origin=(0, 0, 0), period=60.0, fps=30, region=None, texels=4096, eyes=None, sea="auto"):
        """Eroded far land (terrain_far) with a hole for the near laps. It rides with the car, so its mesh is fine only where the car can see it.
        region: a key of terrain_far.REGIONS or a dict of changes. sea: water level, None for dry land. eyes: extra (x, y, z) viewpoints at frame 0."""
        import terrain_far as TF
        g = self.fr                                                    # the hole follows the car, which starts the loop at a = 0

        def inside(x, y):
            a, b = g.local(x, y); return np.maximum(np.maximum(a - laps[1] * self.lap, laps[0] * self.lap - a), np.abs(b) - band * .84)

        def edge(X, Y):                                                # the rim dips under the near land
            q = inside(X, Y); w = smooth(700, 50, q); lo = np.full(X.shape, 1e9); k = (w > 0) & (q > -900); lo[k] = self._macro(X[k], Y[k]) - 60; return w, lo
        if self.roads:
            r = self.roads[0]; st = np.array([0., -.25 * r.L, .25 * r.L]); E = np.stack([np.interp(st, r.st, r.p[:, k]) for k in range(3)], 1) + [0, 0, 3]
        else:
            x, y = g.world(np.array([0., -200., 200.]), np.zeros(3)); E = np.c_[x, y, self._macro(x, y) + 3]
        if eyes is not None:
            E = np.r_[E, np.asarray(eyes, float).reshape(-1, 3)]
        key = repr([band, tuple(laps), np.round(self.step, 2).tolist(), np.round(self.fr.o, 2).tolist(), round(float(self.f.z.sum()), 1)])
        f = TF.bake(far, self.style, region, self.seed + 1, self.snow, TF.sea_level(far, self.style, sea), E, texels, inside, edge, key=key)
        ob = MeshData(f.verts, f.faces).build(collection, name, TF.material(f, origin), origin)
        for i in range(2):                                            # rides along by exactly one lap per loop
            fc = ob.driver_add("location", i); fc.driver.expression = f"{float(origin[i])!r}+{float(self.step[i])!r}*(frame/{period * fps!r}%1)"
        return ob

    def tile_offsets(self, laps=(-2, 5)):
        return [np.zeros(3)] if self.step is None else [np.r_[k * self.step, 0] for k in [0] + [k for k in range(laps[0], laps[1] + 1) if k]]

    # -------------------------------------------------- placement
    def place(self, x, y, embed=0.0):
        x, y = np.asarray(x, float).ravel(), np.asarray(y, float).ravel(); n = self.normal(x, y)
        return np.c_[x, y, self.height(x, y) - embed], n

    def scatter(self, count, region=None, mask="grass", slope=(0, 30), road_gap=3.0, min_dist=0, seed=0, z_range=None):
        rng = np.random.default_rng(seed); x0, y0, x1, y1 = region or self.f.bounds; out = np.zeros((0, 3))
        for _ in range(14):
            x, y = rng.uniform(x0, x1, 2 * count), rng.uniform(y0, y1, 2 * count); n = self.normal(x, y, .6)[:, 2]
            e = self._eval(x, y); s = np.degrees(np.arccos(np.clip(n, -1, 1))); ok = (s >= slope[0]) & (s <= slope[1]) & (e["d"] > road_gap)
            if mask:
                ok &= rng.uniform(0, 1, len(x)) < self._masks(x, y, e, n)[mask]
            if z_range:
                ok &= (e["z"] >= z_range[0]) & (e["z"] <= z_range[1])
            out = np.r_[out, np.c_[x, y, e["z"]][ok]]
            if min_dist > 0 and len(out):                             # keep the first point of each neighbourhood
                g = np.floor(out[:, :2] / min_dist).astype(int); _, i = np.unique(g[:, 0] * 10**7 + g[:, 1], return_index=True); out = out[np.sort(i)]
                cell = {}; good = []
                for i, (p, q) in enumerate(zip(out[:, :2], np.floor(out[:, :2] / min_dist).astype(int))):
                    if all(np.hypot(*(p - out[j, :2])) >= min_dist for a in (-1, 0, 1) for b in (-1, 0, 1) for j in cell.get((q[0] + a, q[1] + b), ())):
                        cell.setdefault(tuple(q), []).append(i); good.append(i)
                out = out[good]
            if len(out) >= count:
                break
        return out[:count]

    def ground_cover(self, collection, name, s_range=None, width=16, stones=5.0, grass=26.0, road=0, seed=0, laps=(0, 1), origin=(0, 0, 0)):
        """Loose stones and short tufts beside the road, per square metre at the verge, thinning outwards. Face-instanced."""
        import terrain_mat
        r = self.roads[road]; a, b = s_range or (0, r.L); rng = np.random.default_rng(seed + 9); out = []
        off = self.tile_offsets(laps)
        jobs = (("stone", stones * .16, None), ("pebble", stones / 20, 1), ("tuft", grass / 14, 1))
        for kind, rho, _ in jobs:
            if rho <= 0:
                continue
            n = int((b - a) * 2 * width * rho); s = rng.uniform(a, b, n); sg = rng.choice([-1, 1], n); o = width * rng.uniform(0, 1, n) ** 1.7 + .05
            f = lambda q: np.interp(s, r.st, q)
            tx, ty = f(np.gradient(r.p[:, 0], r.st)), f(np.gradient(r.p[:, 1], r.st)); L = np.hypot(tx, ty)
            u = sg * (o + np.where(sg > 0, f(r.hw[:, 1]), f(r.hw[:, 0]))); x, y = f(r.p[:, 0]) + u * ty / L, f(r.p[:, 1]) - u * tx / L
            e = self._eval(x, y); h = .25; zx, zy = self._eval(x + h, y)["z"], self._eval(x, y + h)["z"]
            N = np.stack([e["z"] - zx, e["z"] - zy, np.full(n, h)], 1); N /= np.linalg.norm(N, axis=1, keepdims=True); M = self._masks(x, y, e, N[:, 2])
            green = kind == "tuft"; q = 1 / np.maximum(1 - M["wet"], .5)
            if green:
                pr = np.clip(1.3 * M["grass"] + .25 * M["moss"], 0, 1) * smooth(-.35, .25, self._wrap(lambda X, Y: fbm(X / 2.4, Y / 2.4, 3, seed=self.seed + 420), x, y)) * (1 - 1.6 * M["wet"])
                size = rng.uniform(.75, 1.35, n) * (1 + .4 * smooth(1, 5, o))
            else:
                pr = np.clip(M["scree"] * 1.1 + .3 * M["rock"] + .04 * (M["grass"] + M["moss"]) + .03 * M["sand"], 0, 1) * q
                size = np.minimum(.04 * (1 - rng.uniform(0, .97, n)) ** -.62 * (1 + 1.1 * smooth(1.2, 5, o)), .5) if kind == "stone" else rng.uniform(.8, 1.25, n)
            pr = pr * (1 - .9 * M["snow"]) * ~e["hole"] * (e["d"] > (.35 if kind != "stone" else .06)) * (N[:, 2] > (.6 if green else .78))
            k = rng.uniform(0, 1, n) < pr
            up = (N + [0, 0, .6]) / np.linalg.norm(N + [0, 0, .6], axis=1, keepdims=True) if green else N
            P = np.c_[x, y, e["z"]] - N * (size * .12 if kind == "stone" else 0 * size)[:, None]
            if kind == "stone":
                proto = boulder_set(6, seed + 3, 2, .55)
            elif kind == "pebble":
                peb = [b.transformed(1.0, 0, (0, 0, .12)) for b in boulder_set(5, seed + 5, 1, .4)]; proto = [clump(peb, 24, .26, seed + i, (.010, .034)) for i in range(4)]
            else:
                proto = [clump([tuft(seed + i) for i in range(5)], 14, .30, seed + i) for i in range(5)]
            out += scatter_faces(collection, f"{name}_{kind}", proto, P[k], up[k], size[k], seed, terrain_mat.cover("tuft" if green else "stone", self.style), off, origin)
        return out


    def scans(self, collection, name, ids, **k):
        """Scanned boulders, shoreline or rock faces; see terrain_scans.place."""
        import terrain_scans
        return terrain_scans.place(self, collection, name, ids, **k)


def _put(a, k, v):
    a = np.array(a, float); a[k] = v; return a


def material(style="alpine", step=None):
    import terrain_mat
    return terrain_mat.material(style, step)
