"""Building kit (owner w25). See BUILDINGS_API.md. Plain Python + numpy until Kit.build()/set_env(), which need bpy."""
import math
import os
import random
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import buildings_light as light                                            # noqa: E402
from buildings_mesh import Mesh, offset_path, rect                         # noqa: E402
from buildings_parts import PARTS, accepts                                 # noqa: E402
import buildings_shops                                                     # noqa: E402,F401  registers its pieces
from buildings_styles import STYLES, DEFAULTS                              # noqa: E402
import buildings_civic                                                     # noqa: E402,F401  registers its styles
from buildings_dress import DRESS, dress, swing                            # noqa: E402

LOD_RANGES = [40.0, 160.0, 600.0]
COMMON = {"width", "depth", "floors", "floor_h", "seed", "lod", "wall", "tint", "trim", "accent", "use", "lit", "ground", "rooftop", "blank",
          "height", "form", "stilts", "sign", "snow", "roof", "wear", "clutter"}
lit_fraction = light.lit_fraction


def face(x, y, tx, ty):
    """Yaw that turns a front (facing -Y at yaw 0) at (x, y) towards (tx, ty)."""
    return math.atan2(ty - y, tx - x) + math.pi / 2


def set_env(frame=None, **kw):
    import buildings_mat
    buildings_mat.set_env(frame, **kw)


class Frame:
    """A vertical wall plane inside a building: origin at the wall's centre, x to the right seen from outside."""
    def __init__(self, x, y, yaw, length, name=""):
        self.x, self.y, self.yaw, self.length, self.name = x, y, yaw, length, name

    def at(self, x, z, out=0.0):
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        return (self.x + x * c + out * s, self.y + x * s - out * c, z)


def sides(x0, x1, y0, y1):
    mx, my, w, d = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0
    return {"front": Frame(mx, y0, 0, w, "front"), "right": Frame(x1, my, math.pi / 2, d, "right"),
            "back": Frame(mx, y1, math.pi, w, "back"), "left": Frame(x0, my, -math.pi / 2, d, "left")}


class Building:
    def __init__(self, kit, style, at, yaw, p, rng, lod):
        self.kit, self.style, self.at, self.yaw, self.p, self.rng, self.lod = kit, style, tuple(map(float, at)), yaw, p, rng, lod
        self.shell, self.places, self.lights, self.anchors = Mesh(), [], [], {}
        self.width, self.depth, self.height = p["width"], p["depth"], 0.0
        self.var = random.Random(f"{kit.name}/{kit.seed}/{len(kit.buildings)}/{style}/{p.get('seed')}")      # for surface detail only
        self.id, self.roofs = self.var.random(), []
        light_, warm_ = self.var.uniform(.93, 1.07), self.var.uniform(-.035, .035)
        self.shade = (light_ * (1 + warm_), light_, light_ * (1 - warm_))                 # no two paint pots match, even for the same listed colour
        if p.get("wear") is None:
            p["wear"] = DRESS.get(style, {}).get("wear", .5) * self.var.uniform(.7, 1.3)

    # -- placing ------------------------------------------------------------
    def put(self, fr, part, x, z, out=0.0, turn=0.0, use=None, lod=None, **kw):
        """Instance a kit piece on a wall frame."""
        self.place(part, fr.at(x, z, out), fr.yaw + turn, use, lod, **kw)

    def place(self, part, pos, yaw=0.0, use=None, lod=None, **kw):
        lod = min(self.lod, 2) if lod is None else lod
        kw = {k: tuple(v) if isinstance(v, list) else v for k, v in kw.items()}
        if part == "window" and lod < 2 and kw.get("kind") == "shuttered" and "swing" not in kw:
            kw["swing"] = swing(self, kw)
        self.places.append((part, lod, tuple(sorted(kw.items())), pos, yaw, use or self.p["use"]))

    # -- shell --------------------------------------------------------------
    def wall(self, fr, x0, x1, z0, z1, mat, holes=(), out=0.0):
        """Wall rectangle with rectangular openings (x0, x1, z0, z1)."""
        m = Mesh()
        zs = sorted({z0, z1, *(z for h in holes for z in h[2:4] if z0 < z < z1)})
        for a, b in zip(zs, zs[1:]):
            x = x0
            for h in sorted(h for h in holes if h[2] < b - 1e-6 and h[3] > a + 1e-6):
                if h[0] > x + 1e-6:
                    m.wall_poly([(x, a), (h[0], a), (h[0], b), (x, b)], 0, mat)
                x = max(x, h[1])
            if x < x1 - 1e-6:
                m.wall_poly([(x, a), (x1, a), (x1, b), (x, b)], 0, mat)
        self.shell.merge(m, fr.at(0, 0, out), fr.yaw)

    def storey(self, fr, z0, z1, mat, openings=(), x0=None, x1=None):
        """One storey of wall; openings are (part, x, sill height, w, h, params)."""
        x0, x1 = -fr.length / 2 if x0 is None else x0, fr.length / 2 if x1 is None else x1
        holes = []
        for part, x, sill, w, h, kw in openings:
            holes.append((x - w / 2, x + w / 2, z0 + sill, z0 + sill + h))
            kw = dict(kw)
            use = kw.pop("use", None)
            if accepts(part, "wall"):
                kw.setdefault("wall", mat)
            self.put(fr, part, x, z0 + sill, use=use, w=round(w, 3), h=round(h, 3), **kw)
        self.wall(fr, x0, x1, z0, z1, mat, holes)

    def box(self, x0, x1, y0, y1, z0, z1, mat, bevel=.012, **k):
        self.shell.box(x0, x1, y0, y1, z0, z1, mat, bevel if self.lod == 0 else 0, **k)

    def on(self, fr, fn, x=0.0, z=0.0, out=0.0):
        """Run fn(mesh) in the wall frame and merge the result into the shell."""
        m = Mesh()
        fn(m)
        self.shell.merge(m, fr.at(x, z, out), fr.yaw)

    def band(self, fr, z, kind, mat="trim_stone", brackets=False, scale=1.0, grow=0.0):
        self.on(fr, lambda m: PARTS["cornice"](m, min(self.lod, 2), length=fr.length + grow, kind=kind, mat=mat, brackets=brackets, scale=scale), z=z)

    def far(self, path, z0, z1, cw, ch, kind, use=None, closed=True, top=None, mat="far"):
        """Shader facade round a counter-clockwise XY path (optionally a different path at the top)."""
        on, off, chance = light.far_params(use or self.p["use"], self.p["lit"])[0]
        mat = {"far": ("far", "far_wall", "far_wall", "far_crown")[int(kind)]}.get(mat, mat)
        q = path if top is None else top
        n, u, seed = len(path), 0.0, self.rng.random() * 50
        rows = max(1, round((z1 - z0) / ch))
        total = sum(math.dist(path[i], path[(i + 1) % n]) for i in range(n if closed else n - 1))
        mean = total / n
        for i in range(n if closed else n - 1):
            a, b, c, d = path[i], path[(i + 1) % n], q[(i + 1) % n], q[i]
            L = math.dist(a, b)
            if L < 1e-3:
                continue
            smooth = mean < 3.0                                       # curved outline: let cells run round the corner
            w = total / max(1, round(total / cw)) if smooth else L / max(1, round(L / cw))
            ua, sd = (u, seed) if smooth else (0.0, seed + i)
            u += L
            uv = [(ua, 0, sd), (ua + L, 0, sd), (ua + L, rows * ch, sd), (ua, rows * ch, sd)]
            if top is None or abs(math.dist(c, d) - L) < .02 and abs((b[0] - a[0]) * (c[1] - d[1]) - (b[1] - a[1]) * (c[0] - d[0])) < .02 * L:
                self.shell.add([(*a, z0), (*b, z0), (*c, z1), (*d, z1)], [(0, 1, 2, 3)], mat, far_uv=uv, far_a=(w, ch, kind), far_b=(on, off, chance))
                continue
            nx, nz = max(1, round(L / (3.0 if self.lod < 3 else 7.0))), max(1, round((z1 - z0) / 12.0))      # tapered or twisted: small pieces keep mullions straight
            s, t = np.meshgrid(np.linspace(0, 1, nx + 1), np.linspace(0, 1, nz + 1))
            s, t = s.ravel()[:, None], t.ravel()[:, None]
            A, B2, C, D = (np.array(q2, float) for q2 in (a, b, c, d))
            xy = (A * (1 - s) + B2 * s) * (1 - t) + (D * (1 - s) + C * s) * t
            g = (np.arange(nx)[None] + np.arange(nz)[:, None] * (nx + 1)).ravel()
            self.shell.add(np.concatenate([xy, z0 + (z1 - z0) * t], 1), np.stack([g, g + 1, g + nx + 2, g + nx + 1], 1), mat,
                           far_uv=np.concatenate([ua + L * s, rows * ch * t, np.full_like(s, sd)], 1), far_a=(w, ch, kind), far_b=(on, off, chance))

    def flat_roof(self, x0, x1, y0, y1, z, parapet=.9, wall="brick_brown", coping="trim_stone", t=.3, floor="roof_felt", front_mat=None):
        self.shell.cap(rect(x0, x1, y0, y1), z, floor)
        if parapet:
            for n, f in sides(x0, x1, y0, y1).items():
                self.on(f, lambda m: m.box(-f.length / 2, f.length / 2, 0, t, z, z + parapet, (front_mat or wall) if n == "front" else wall, 0, skip=("-z",)))
                self.on(f, lambda m: m.box(-f.length / 2 - .05, f.length / 2 + .05, -.05, t + .05, z + parapet, z + parapet + .09, coping, .015 if self.lod == 0 else 0))

    def extrude(self, prof, y0, y1, mat, axis="y"):
        """Prism of an outline [(across, z)] counter-clockwise seen from the front, running from y0 back to y1."""
        n = len(prof)
        p = lambda a, y, z: (a, y, z) if axis == "y" else (-y, a, z)
        v = [p(a, y0, z) for a, z in prof] + [p(a, y1, z) for a, z in prof]
        self.shell.add(v, [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)], mat)

    def gable(self, half, y0, y1, z, rise, over=.5, t=.16, mat="slate", edge="timber_dark", axis="y", snow=0.0, cx=0.0, cy=0.0, slats=True):
        """Pitched roof with its ridge along `axis`; `half` is the wall half-width across the ridge, z the wall top."""
        k = rise / half
        e = half + over
        nrm = math.hypot(1, k)
        up = t * nrm
        off = lambda pr: [(a + (cx if axis == "y" else cy), zz) for a, zz in pr]
        for s in (-1, 1):
            q = [(0, z + rise), (s * e, z - over * k), (s * e, z - over * k + up), (0, z + rise + up)]
            q = q if s > 0 else q[::-1]
            self.extrude(off(q), y0, y1, edge, axis)
            c = [(0, z + rise + up), (s * (e + .05), z - (over + .05) * k + up), (s * (e + .05), z - (over + .05) * k + up + .05), (0, z + rise + up + .05)]
            self.extrude(off(c if s > 0 else c[::-1]), y0 - .04, y1 + .04, mat, axis)
        if snow > 0:                                               # one drift over both slopes with a rounded, slightly hanging eave
            b, r = z + rise + up + .05, snow
            eave = [(e + .02, b - k * (e + .02)), (e + .10, b - k * e + r * .15), (e + .11, b - k * e + r * .5), (e + .02, b - k * e + r * .88), (e - .18, b - k * (e - .18) + r * nrm)]
            prof = eave + [(.35, b - k * .35 + r * nrm), (0, b + r * nrm - k * .13)] + [(-a, zz) for a, zz in [(.35, b - k * .35 + r * nrm)] + eave[::-1]] + [(0, b)]
            self.extrude(off(prof), y0 + .02, y1 - .02, "snow", axis)
        self.height = max(self.height, z + rise + up)

    def glazing(self, path, z0, z1, depth=8.0, pitch=3.0, frame="metal_alu", mat="pane_lobby", closed=True):
        """Tall clear glazing with a continuous room behind each side; path runs counter-clockwise."""
        n = len(path)
        for i in range(n if closed else n - 1):
            a, b = path[i], path[(i + 1) % n]
            L = math.dist(a, b)
            if L < .05:
                continue
            f = Frame((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, math.atan2(b[1] - a[1], b[0] - a[0]), L)
            k = max(1, round(L / pitch))

            def fn(m):
                for j in range(k):
                    x0, x1 = -L / 2 + L * j / k, -L / 2 + L * (j + 1) / k
                    m.pane([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], 0, (max(L, 6.0), z1 - z0, depth), (-max(L, 6.0) / 2, z0), mat, j)
                    if self.lod < 3:
                        m.box(x0 - .03, x0 + .03, -.07, .02, z0, z1, frame, 0)
                if self.lod < 3:
                    m.box(-L / 2, L / 2, -.05, .02, z0 + 2.5, z0 + 2.58, frame, 0)
                    m.box(-L / 2, L / 2, -.06, .02, z0, z0 + .12, frame, 0)
            self.on(f, fn)

    def fresh(self, key, pool):
        """A choice this kit has not made lately: used where a repeat would be noticed, such as posters and theatre fronts."""
        seen = self.kit.__dict__.setdefault("fresh_" + key, [])
        pool = [q for q in pool if q not in seen[-max(1, len(pool) - 1):]] or list(pool)
        seen.append(self.var.choice(pool))
        return seen[-1]

    def light(self, pos, **k):
        self.lights.append(dict(pos=pos, **k))

    def world(self, pos, yaw=0.0):
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        x, y, z = pos
        return (self.at[0] + x * c - y * s, self.at[1] + x * s + y * c, self.at[2] + z), self.yaw + yaw

    def attrs(self):
        return dict(org=self.at, tint=tuple(a * b for a, b in zip(self.p["tint"], self.shade)), trim=self.p["trim"], accent=self.p["accent"], bld=(self.id, self.p.get("wear", .5), 0.0))


class Kit:
    def __init__(self, name, seed=0, route=None):
        self.name, self.seed, self.buildings, self._n = name, seed, [], 0
        self.route = None if route is None else np.array([list(p)[:2] for p in route], float)

    def _lod(self, at, reach):
        if self.route is None:
            return 0
        p = np.asarray(at[:2], float)
        if len(self.route) < 2:
            d = float(np.linalg.norm(self.route[0] - p))
        else:
            a, b = self.route[:-1], self.route[1:]
            ab = b - a
            t = np.clip(((p - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-9), 0, 1)
            d = float(np.linalg.norm(a + ab * t[:, None] - p, axis=1).min())
        d -= reach
        return next((i for i, r in enumerate(LOD_RANGES) if d < r), 3)

    def _rng(self, seed):
        self._n += 1
        return random.Random(f"{self.name}/{self.seed}/{self._n if seed is None else 's%s' % seed}")

    def add(self, style, at, yaw=0.0, **params):
        fn, base = STYLES[style], DEFAULTS[style]
        bad = set(params) - COMMON
        if bad:
            raise TypeError(f"unknown building parameters {sorted(bad)}")
        rng = self._rng(params.get("seed"))
        p = {k: rng.choice(v) if isinstance(v, list) else v for k, v in base.items()}   # a list in DEFAULTS is a choice
        p.update({k: v for k, v in params.items() if v is not None})
        for k, v in dict(use="home", lit=1.0, ground="door", rooftop=True, blank=(), floor_h=3.2, trim=(.45, .42, .36), accent=(.05, .09, .07), sign=None, snow=0.0).items():
            p.setdefault(k, v)
        lod = params.get("lod", "auto")
        lod = self._lod(at, p["width"] / 2) if lod == "auto" else lod
        b = Building(self, style, at, yaw, p, rng, lod)
        b.given = {k for k, v in params.items() if v is not None}
        fn(b)
        dress(b)
        if style not in ("glass_tower", "super_tower") and not p.get("stilts") and lod < 3:       # footing hides small ground errors
            m = {"amalfi": "rubble_stone", "chalet": "rubble_stone", "alpine_hotel": "rubble_stone"}.get(style, "concrete")
            b.shell.box(-b.width / 2 - .02, b.width / 2 + .02, -.02, b.depth + .02, -1.2, .015, m, 0, skip=("-z", "+z"))
        self.buildings.append(b)
        return b

    def part(self, name, at, yaw=0.0, tint=(.3, .12, .07), trim=(.45, .42, .36), accent=(.05, .09, .07), use="home", lit=1.0, lod="auto", **params):
        PARTS[name]
        lod = self._lod(at, 0) if lod == "auto" else lod
        b = Building(self, "part", at, yaw, dict(width=0, depth=0, tint=tint, trim=trim, accent=accent, use=use, lit=lit), self._rng(None), lod)
        b.place(name, (0, 0, 0), 0.0, **params)
        self.buildings.append(b)
        return b

    def street(self, line, side="right", styles=None, floors=None, gap=0.0, setback=0.0, width=None, **params):
        """Terrace along a polyline. `side` is the side of travel the buildings stand on."""
        styles = {styles: 1} if isinstance(styles, str) else dict(styles)
        rng, pts, out = self._rng(None), [np.array(p, float) for p in line], []
        last = None
        for a, b in zip(pts, pts[1:]):
            L = float(np.linalg.norm((b - a)[:2]))
            d = (b - a) / L
            n = np.array([d[1], -d[0], 0]) * (1 if side == "right" else -1)
            todo, s = [], 0.0
            while s < L - 3:
                pool = {k: w * (.25 if k == last else 1) for k, w in styles.items()} if len(styles) > 1 else styles
                st = rng.choices(list(pool), list(pool.values()))[0]
                dw = DEFAULTS[st]["width"]
                w = (width if width else dw) * rng.uniform(.92, 1.1)
                if s + w > L - 3:
                    w = L - s
                    if w > dw * 1.45 or w < dw * .5:
                        w = min(w, dw * 1.45)
                todo.append((st, s + w / 2, w))
                s += w + gap
                last = st
            for i, (st, c, w) in enumerate(todo):
                q = a + d * c + n * setback
                kw = dict(params)
                if gap < 1.0:
                    ends = {"left", "right"} - ({"right" if side == "left" else "left"} if i == 0 else set()) - ({"left" if side == "left" else "right"} if i == len(todo) - 1 else set())
                    kw["blank"] = tuple(set(kw.get("blank", ())) | ends | {"back"})
                if floors:
                    kw["floors"] = rng.randint(*floors)
                out.append(self.add(st, tuple(q), math.atan2(-n[1], -n[0]) + math.pi / 2, width=round(w, 2), **kw))
        return out

    def skyline(self, centre, radius, count, styles=None, height=(60, 240), keep_clear=None, **params):
        """Far towers in a ring (radius number or (near, far)), LOD 3."""
        rng, out, tries = self._rng(None), [], 0
        styles = {"glass_tower": 1} if styles is None else {styles: 1} if isinstance(styles, str) else dict(styles)
        r0, r1 = (radius * .8, radius * 1.2) if isinstance(radius, (int, float)) else radius
        spots = []
        while len(out) < count and tries < count * 40:
            tries += 1
            a, r = rng.uniform(-math.pi, math.pi), rng.uniform(r0, r1)
            if any(abs((a - k + math.pi) % (2 * math.pi) - math.pi) < w for k, w in keep_clear or ()):
                continue
            x, y = centre[0] + r * math.cos(a), centre[1] + r * math.sin(a)
            if any(math.hypot(x - u, y - v) < 62 for u, v in spots):
                continue
            spots.append((x, y))
            h = height[0] + (height[1] - height[0]) * rng.random() ** 1.9
            st = rng.choices(list(styles), list(styles.values()))[0]
            out.append(self.add(st, (x, y, centre[2] if len(centre) > 2 else 0), face(x, y, *centre[:2]) + rng.uniform(-.5, .5), height=h,
                                **{"lod": 3, **params}))
        return out

    # -- output -------------------------------------------------------------
    def lights(self):
        out, seen = [], {}
        for b in self.buildings:
            for l in b.lights:
                p, _ = b.world(l["pos"])
                out.append(self._light(l, p, b.yaw, b))
            for name, lod, kw, pos, yaw, use in b.places:
                key = (name, lod, kw)
                if key not in seen:
                    seen[key] = PARTS[name](Mesh(), lod, **dict(kw)) if name in PARTS and name in ("shopfront", "canopy", "wall_lamp", "clock_face", "beacon", "roof_sign_frame", "marquee", "blade_sign", "street_awning", "blade_box") else None
                p, y = b.world(pos, yaw)
                for l in seen[key] or ():
                    c, s = math.cos(y), math.sin(y)
                    q = l["pos"]
                    out.append(self._light(l, (p[0] + q[0] * c - q[1] * s, p[1] + q[0] * s + q[1] * c, p[2] + q[2]), y, b))
        return out

    @staticmethod
    def _light(l, pos, yaw, b):
        c, s = math.cos(yaw), math.sin(yaw)
        d = l["dir"]
        shop = l["kind"] in ("shop_spill", "fascia")
        return {**l, "pos": pos, "dir": (d[0] * c - d[1] * s, d[0] * s + d[1] * c, d[2]), "on": 16.0 if shop else 17.2, "off": 23.5 if shop else 6.4, "building": b.style}

    def _instances(self):
        """{(part, lod, params): [(pos, yaw, building, use)]}, stable order."""
        out = {}
        for b in self.buildings:
            for name, lod, kw, pos, yaw, use in b.places:
                p, y = b.world(pos, yaw)
                out.setdefault((name, lod, kw), []).append((p, y, b, use))
        return out

    def stats(self):
        inst, uniq, total, n = self._instances(), 0, 0, 0
        for (name, lod, kw), rows in inst.items():
            if name == "sign":
                continue
            m = Mesh()
            PARTS[name](m, lod, **dict(kw))
            uniq, total, n = uniq + m.tris(), total + m.tris() * len(rows), n + len(rows)
        shell = sum(b.shell.tris() for b in self.buildings)
        lods = [sum(b.lod == i for b in self.buildings) for i in range(4)]
        return dict(unique_tris=uniq + shell, instanced_tris=total + shell, instances=n, unique_parts=len(inst), buildings_by_lod=lods)

    def build(self, collection=None):
        import buildings_bpy
        return buildings_bpy.build(self, collection)
