"""Hero stores with full depth for World/buildings.py streets. API: STORES_API.md.

A store is a real room: floor, walls, ceiling, fittings, goods, lamps and glass, front on the pavement line, room behind it.
Planning is plain Python; only build() needs Blender. Files: stores.py (engine, materials), stores_fit.py (fittings and goods),
stores_shops.py + stores_places.py (the shops), stores_tex.py + stores_signs.py (printed matter), stores_sheet.py (test scenes).
"""
import json
import math
import os
import random
import subprocess
import sys

import numpy as np

import buildings_mesh
from buildings_mesh import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "..", "cache", "stores")
OVERRIDE = os.path.join(HERE, "..", "cache", "signs")                       # user's own pictures, never in git: STORES_API.md
buildings_mesh.ATTR_WIDTH.setdefault("tuv", 3)


# ---------------------------------------------------------------- surfaces
def C(r, g=None, b=None, rough=.5, metal=0.0, emit=0.0, k="solid"):
    """Surface name: sRGB 0..255 colour, roughness, metalness, own light, kind (solid wood woodz tile tile10 checker terrazzo fabric out brick)."""
    if g is None:
        r, g, b = r
    lin = [((v / 255 + .055) / 1.055) ** 2.4 if v > 10 else v / 255 / 12.92 for v in (r, g, b)]
    return f"{k}:{lin[0]:.4f},{lin[1]:.4f},{lin[2]:.4f},{rough:.3f},{metal:.2f},{emit:.3f}"


WHITE, OFF, GREY, DARK, BLACK = C(236, 236, 232, rough=.45), C(222, 216, 202, rough=.6), C(140, 142, 144, rough=.5), C(52, 54, 58, rough=.45), C(20, 20, 22, rough=.4)
STEEL, ALU, CHROME, BRASS = C(170, 172, 174, rough=.28, metal=1), C(180, 182, 184, rough=.38, metal=.9), C(215, 217, 220, rough=.08, metal=1), C(200, 160, 84, rough=.25, metal=1)
OAK, WALNUT, PINE = C(176, 132, 84, rough=.5, k="wood"), C(88, 56, 36, rough=.42, k="wood"), C(204, 164, 108, rough=.55, k="wood")
TUBE, WARM = C(236, 244, 255, emit=9.0), C(255, 214, 160, emit=12.0)
KELVIN = {2400: (1, .54, .20), 2700: (1, .63, .30), 3000: (1, .70, .40), 3500: (1, .79, .55), 4000: (1, .86, .68), 5000: (1, .95, .88), 6500: (.94, .96, 1.0)}


class F:
    """A piece of a shop: mesh + instanced goods + lamps + people, in its own frame (front faces -Y, X right, Z up)."""
    def __init__(self, seed=0):
        self.m, self.items, self.lamps, self.folk, self.extra, self.band = Mesh(), {}, [], [], [], None
        self.rng = random.Random(seed)

    def __getattr__(self, k):                                             # box, tube, lathe ... straight on the mesh
        if k in ("box", "tube", "lathe", "cyl", "beam", "hexa", "add", "sweep", "cap"):
            return getattr(self.m, k)
        raise AttributeError(k)

    def put(self, proto, x, y, z, yaw=0.0, tile=0, col=(1, 1, 1), s=1.0, pitch=0.0, roll=0.0):
        s = (s, s, s) if isinstance(s, (int, float)) else s
        self.items.setdefault(proto, []).append(((x, y, z), (pitch, roll, yaw), s, tile, col))

    def lamp(self, x, y, z, kelvin=4000, watts=30.0, size=(1.0, 1.0), d=(0, 0, -1), spread=180):
        self.lamps.append(dict(pos=(x, y, z), color=KELVIN.get(kelvin, kelvin), watts=watts, size=size, dir=d, spread=spread))

    def person(self, x, y, facing, pose="wait", z=0.0, **force):
        """facing: 0 looks out of the shop to the street, pi into the shop, +pi/2 towards -X, -pi/2 towards +X."""
        self.folk.append((x, y, z, math.pi - facing, pose, force))

    def quad(self, c, w, h, mat, yaw=0.0, pitch=0.0, uv=(0, 0, 1, 1), third=0.0):
        """Flat panel centred at c facing -Y, turned by yaw, leaning back by pitch."""
        cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
        v = []
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            x, z = a * w / 2, b * h / 2
            y, z = z * sp, z * cp
            v.append((c[0] + x * cy - y * sy, c[1] + x * sy + y * cy, c[2] + z))
        self.m.add(v, [(0, 1, 2, 3)], mat, tuv=[(uv[0], uv[1], third), (uv[2], uv[1], third), (uv[2], uv[3], third), (uv[0], uv[3], third)])

    def sign(self, name, x, y, z, w=None, yaw=0.0, emit=0.0, pitch=0.0, back=None, h=None):
        """Printed panel by its name in stores_signs; back = thickness of a board behind it, emit = own light."""
        W, H = size(name)
        k = (w / W) if w else 1.0
        W, H = W * k, (h or H * k)
        self.quad((x, y, z), W, H, f"sign@{name}", yaw, pitch, (0, 0, 1, 1), emit)
        if back:
            f = Mesh()
            f.box(-W / 2 - .012, W / 2 + .012, .004, back, -H / 2 - .012, H / 2 + .012, DARK, .004)
            self.m.merge(f, (x, y, z), yaw)

    def tile(self, t, x, y, z, w, h, yaw=0.0, pitch=0.0):
        """One tile of the print sheet (stores_tex.pack rows) as a flat panel."""
        self.quad((x, y, z), w, h, "print", yaw, pitch, (0, 0, 1, 1), t)

    def fit(self, other, x=0.0, y=0.0, z=0.0, yaw=0.0):
        c, s = math.cos(yaw), math.sin(yaw)
        go = lambda p: (x + p[0] * c - p[1] * s, y + p[0] * s + p[1] * c, z + p[2])
        self.m.merge(other.m, (x, y, z), yaw)
        for k, rows in other.items.items():
            self.items.setdefault(k, []).extend((go(p), (e[0], e[1], e[2] + yaw), *r) for p, e, *r in rows)
        for l in other.lamps:
            d = l["dir"]
            self.lamps.append(dict(l, pos=go(l["pos"]), dir=(d[0] * c - d[1] * s, d[0] * s + d[1] * c, d[2])))
        self.folk += [(*go((a, b, q)), h + yaw, pose, kw) for a, b, q, h, pose, kw in other.folk]
        self.extra += [(kind, go(p), ya + yaw, kw) for kind, p, ya, kw in other.extra]
        return self


# ---------------------------------------------------------------- planning
SHOPS, SIZE = {}, {}


def shop(name, w, d, h=3.4):
    def reg(fn):
        SHOPS[name], SIZE[name] = fn, (w, d, h)
        return fn
    return reg


class Street:
    """Collects hero stores, then builds them. st = Street("tokyo_a"); st.add("konbini", at, yaw); st.build(col)"""
    def __init__(self, name, seed=0):
        self.name, self.seed, self.stores = name, seed, []
        self.lights, self.crowd, self.objects = [], None, {}

    def add(self, kind, at, yaw=0.0, seed=None, people=True, slot=None, **kw):
        """`at` = middle of the shop front at pavement level; yaw as in buildings.py (0 faces -Y). -> dict(size, top, f)
        slot: key for the local sign override, default "<street>_<number>"."""
        import stores_places  # noqa: F401
        import stores_shops  # noqa: F401
        if kind not in SHOPS:
            raise KeyError(f"unknown store {kind}; one of {sorted(SHOPS)}")
        n = len(self.stores)
        f = F(f"{self.name}/{self.seed}/{n if seed is None else seed}/{kind}")
        w, d, h = SIZE[kind]
        SHOPS[kind](f, w, d, h, **kw)
        s = dict(kind=kind, at=tuple(map(float, at)), yaw=yaw, f=f, size=(w, d, h), top=h + 1.25, people=people, slot=slot or f"{self.name}_{n}")
        self.stores.append(s)
        return s

    def over(self, kit, style, store, **kw):
        """Puts a building of a buildings.Kit on top of a store: same width, its footing hidden behind the sign band."""
        if self.objects:
            raise RuntimeError("stores: call over() before build()")       # it still adds wall to the shop
        import landmarks  # noqa: F401  registers deco_floors
        style = {"deco_hotel": "deco_floors"}.get(style, style)            # the kit's hotel always has a street porch of its own
        x, y, z = store["at"]
        w, d, _ = store["size"]
        kw.setdefault("width", w)
        kw.setdefault("depth", max(d, 12.0))
        kw.setdefault("ground", "plain")
        kw.setdefault("clutter", False)
        plinth = {"amalfi": 1.15, "alpine_hotel": 1.15}.get(style)      # their rubble base belongs at street level: the shop's own wall covers it
        if plinth and store["f"].band:
            t = store["top"]
            store["f"].box(-w / 2 - .01, w / 2 + .01, -.12, .2, t - .02, t + plinth, store["f"].band, .012)
            store["f"].box(-w / 2 - .02, w / 2 + .02, -.17, .0, t + plinth, t + plinth + .10, C(214, 204, 186, rough=.8, k="out"), .015)
        return kit.add(style, at=(x, y, z + store["top"]), yaw=store["yaw"], **kw)

    def world(self, s, p):
        c, q = math.cos(s["yaw"]), math.sin(s["yaw"])
        return (s["at"][0] + p[0] * c - p[1] * q, s["at"][1] + p[0] * q + p[1] * c, s["at"][2] + p[2])

    def actors(self, season="autumn"):
        import people
        out = []
        for i, s in enumerate(self.stores):
            for j, (x, y, z, h, pose, kw) in enumerate(s["f"].folk if s["people"] else ()):
                kw = dict(kw)
                sd = kw.pop("seed", sum(map(ord, s["kind"])) * 3 + 31 * i + 7 * j)
                a = people.plan_idle([(*self.world(s, (x, y, z)), h + s["yaw"])], seed=sd, season=season, poses=(pose,))
                if kw:
                    a[0]["variant"] = people.variant(sd * 977 + 5, season, kw.pop("kind", "adult"), **kw)
                out += a
        return out

    def build(self, collection=None, camera=None, season="autumn", lod="auto"):
        import stores_build
        return stores_build.build(self, collection, camera, season, lod)

    def set_env(self, frame=None, **kw):
        """Same names as buildings.set_env (they share one switchboard); also scales this street's lamps by `gain`."""
        import buildings_mat
        buildings_mat.set_env(frame, **kw)
        if "gain" in kw:
            for o in self.lights:
                o.data.energy = o["watts"] * kw["gain"]
                if frame is not None:
                    o.data.keyframe_insert("energy", frame=frame)

    def pose(self, frame):
        """People; before every rendered frame."""
        if self.crowd:
            self.crowd.pose(frame)


_TEX = []


def size(name):
    """Printed size of a sign in metres."""
    return textures()[2][name][4:6]


def textures():
    """Paths of the print sheets; draws them with the system Python (Pillow) when missing or out of date."""
    if _TEX:
        return _TEX[0]
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    r = subprocess.run([os.environ.get("P992_PYTHON", "python3"), os.path.join(HERE, "stores_tex.py")], capture_output=True, text=True, env=env)
    p = [os.path.join(CACHE, n) for n in ("pack.png", "sign.png", "sign.json")]
    if r.returncode or not all(map(os.path.exists, p)):
        raise RuntimeError("stores: textures could not be drawn; run python3 World/stores_tex.py\n" + r.stderr[-800:])
    _TEX.append((p[0], p[1], json.load(open(p[2]))))
    return _TEX[0]


def overrides():
    """{sign or slot name: picture path} from cache/signs (optional map.json: {"slot or slot/sign": "file.png"})."""
    out = {}
    if os.path.isdir(OVERRIDE):
        for n in sorted(os.listdir(OVERRIDE)):
            k, e = os.path.splitext(n)
            if e.lower() in (".png", ".jpg", ".jpeg"):
                out[k.replace("__", "/")] = os.path.join(OVERRIDE, n)
        mp = os.path.join(OVERRIDE, "map.json")
        if os.path.exists(mp):
            out.update({k: os.path.join(OVERRIDE, os.path.basename(v)) for k, v in json.load(open(mp)).items()})
    return {k: v for k, v in out.items() if os.path.exists(v)}


if HERE not in sys.path:
    sys.path.insert(0, HERE)
