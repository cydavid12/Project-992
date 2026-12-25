#!/usr/bin/env python3
"""What stands on Miami's roofs -> rooftops.bin (read by rooftops.gd).

    python3 Runtime/rooftops/build.py [--out FILE]        after Runtime/worldgen (cache/worldgen/miami/buildings.json); about a minute
    python3 Runtime/rooftops/build.py --test [--out FILE]  without the city: laser roofs and far towers of this repository as plain blocks (also writes test_city.json)

Sizes and places of large plant, stair and lift houses are the laser scan's (Runtime/data/lidar); the rest is drawn by house id, always the same.
Only roofs the drive can see (Runtime/worldgen/seen_miami.json), only things that stand above their own roof edge from some point of it, and only parts big enough from there."""
import argparse
import gzip
import json
import math
import os
import struct
import sys
import time
import zlib

import mapbox_earcut
import numpy as np
import shapely
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

import kit as K

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
T = 256
TIER = {"big": (600, 1e9), "mid": (330, 600), "small": (0, 330)}   # a tile has three meshes by the reach of their parts; rooftops.gd hides each beyond its reach
EYE = 2.3


def ear(q):
    q = np.asarray(q, float)
    return q, mapbox_earcut.triangulate_float64(q, np.array([len(q)], np.uint32)).reshape(-1, 3).astype(np.int64)


def polys(g):
    return [q for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon" and q.area > 1] if g is not None and not g.is_empty else []


def path():
    d = json.load(open(os.path.join(ROOT, "Runtime/director/paths/miami.json")))
    q = np.array(d["line"], float)[::4]
    return np.c_[q[:, 0], -q[:, 2], q[:, 1] + EYE]


class House:
    def __init__(self, b, seen, scan):
        self.id, self.style, self.z, self.top, self.base = b["id"], b["style"], b["roof"], b["top"], b["base"]
        self.p = Polygon(b["footprint"]).buffer(0)
        self.p = max(polys(self.p), key=lambda q: q.area, default=Polygon())
        self.ring = np.asarray(b["footprint"], float)
        if len(self.ring) > 1 and np.allclose(self.ring[0], self.ring[-1]):
            self.ring = self.ring[:-1]
        self.b, self.scan, self.part = b, scan, b.get("part_of")
        self.seen = seen
        self.pitched = b.get("pitched", "pitch" in scan and "#" not in self.id)
        self.wall = np.array(b.get("wall", [.72, .7, .66]))
        self.above = []
        self.area = self.p.area
        q = np.asarray(self.p.minimum_rotated_rectangle.exterior.coords) if self.area else np.zeros((4, 2))
        d = max((q[1] - q[0], q[2] - q[1]), key=lambda v: np.hypot(*v))
        self.yaw = math.atan2(d[1], d[0])
        self.far = min([v[2] for k, v in seen.items() if k == "roof"] + [seen[k] for k in ("top",) if k in seen] + [1e9]) if seen else 0
        self.H = self.top - self.base


def load(test):
    seen = json.load(open(os.path.join(ROOT, "Runtime/worldgen/seen_miami.json")))["houses"]
    scan = json.load(gzip.open(os.path.join(ROOT, "Runtime/data/lidar/roofs_miami.json.gz")))["houses"]
    if test:
        import testcity
        B = testcity.city(ROOT, scan)
        json.dump({"buildings": B}, open(os.path.join(HERE, "test_city.json"), "w"))
        return [House(b, {}, scan.get(b["id"].split("#")[0], {})) for b in B]
    for r in (ROOT, "/home/user/Project-992"):
        f = os.path.join(r, "cache/worldgen/miami/buildings.json")
        if os.path.exists(f):
            break
    else:
        sys.exit("STOP: no cache/worldgen/miami/buildings.json (Runtime/worldgen/build.sh miami all), or --test")
    H = [House(b, seen.get(b["id"], {}), scan.get(b["id"].split("#")[0], {})) for b in json.load(open(f))["buildings"]]
    return H


class Sight:
    """Nearest metres from which a point on a roof shows above that roof's own edge."""

    def __init__(self, P):
        self.P = P

    def near(self, h, x, y, top, reach=1500):
        E = self.P[np.hypot(self.P[:, 0] - x, self.P[:, 1] - y) < reach]
        if not len(E):
            return 1e9
        a = h.ring - [x, y]
        d = np.roll(a, -1, 0) - a
        e = E[:, :2] - [x, y]
        den = e[:, None, 0] * d[None, :, 1] - e[:, None, 1] * d[None, :, 0]
        with np.errstate(all="ignore"):
            t = (a[None, :, 0] * d[None, :, 1] - a[None, :, 1] * d[None, :, 0]) / den      # along item -> eye
            u = (a[None, :, 0] * e[:, None, 1] - a[None, :, 1] * e[:, None, 0]) / den
        t = np.where((u >= 0) & (u <= 1) & (t > 0) & (t <= 1), t, 0).max(1)
        z = top + (E[:, 2] - top) * t
        ok = (z > h.top) | (t == 0)
        return float(np.hypot(e[ok, 0], e[ok, 1]).min()) if ok.any() else 1e9


class Roofs:
    def __init__(self, H, sight):
        self.sight, self.cells, self.count = sight, {}, {}
        self.flags = 0

    def mesh(self, h):
        c = h.p.centroid
        k = (math.floor(c.x / T), math.floor(-c.y / T))
        return self.cells.setdefault(k, K.Mesh())

    def say(self, what):
        self.count[what] = self.count.get(what, 0) + 1

    def house(self, h):
        r = np.random.default_rng([992, zlib.crc32(h.id.encode())])
        m = self.mesh(h)
        deck = h.p.buffer(-.3, join_style=2)
        if h.above:
            deck = deck.difference(unary_union([o.p for o in h.above]).buffer(.3))
        deck = max(polys(deck), key=lambda q: q.area, default=None)
        if deck is None or deck.area < 25:
            return
        safe, used, z = deck.buffer(-.7), [], h.z

        def put(name, fn, w, d, hh, yaw=None, tries=16, edge=False, at=None, tall=None):
            a = h.yaw + (0 if r.random() < .5 else math.pi) if yaw is None else yaw
            if max(w, d) > 3 and yaw is None and r.random() < .25:
                a += math.pi / 2
            x0, y0, x1, y1 = safe.bounds if not safe.is_empty else deck.bounds
            for _ in range(tries if at is None else 1):
                if at is not None:
                    c = np.array(at, float)
                elif edge:                                         # against the edge that the drive sees best
                    q = self.edges(h)
                    if not q:
                        return False
                    p0, p1, _ = q[int(r.integers(min(2, len(q))))]
                    t = (p1 - p0) / np.hypot(*(p1 - p0))
                    c = p0 + (p1 - p0) * r.uniform(.15, .85) + np.array([-t[1], t[0]]) * (d / 2 + .75)
                    a = math.atan2(t[1], t[0])
                else:
                    c = np.array([r.uniform(x0, x1), r.uniform(y0, y1)])
                R = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])
                f = Polygon(np.array([[-w, -d], [w, -d], [w, d], [-w, d]]) / 2 @ R + c)
                if at is None and not (deck if edge else safe).contains(f):
                    continue
                if any(f.distance(o) < .45 for o in used):
                    if at is None:
                        continue
                    return False
                used.append(f)
                n = max(self.sight.near(h, *c, z + (tall or hh)), .8 * h.far)
                if n > 1400:
                    return True                                    # the place is taken, nobody sees it
                m.at(*c, z, a, n)
                fn(m, r, w, d, hh)
                self.say(name)
                return True
            return False

        paint = np.clip(h.wall ** (1 / 2.2), 0, .93)
        house = lambda m, r, w, d, hh: K.stair(m, r, w, d, hh, paint)
        # the laser scan's own plant first, at its place and size
        found = 0
        for cx, cy, wx, wy, hh, zz in h.scan.get("plant", []):
            if not deck.contains(Point(cx, cy)) or min(wx, wy) < .8 or abs(zz - z) > 3:
                continue
            found += 1
            hh = min(hh, 9)
            sx = h.scan.get("axis", h.yaw)
            if hh > 2.1 and max(wx, wy) > 9:
                ok = put("screen", K.screen, wx, wy, hh, sx, at=(cx, cy))
                if ok:
                    for i in range(int(max(wx, wy) / 5)):          # what looks over the louvres
                        t = (i + .5) / int(max(wx, wy) / 5) - .5
                        o = np.array([t * wx, 0] if wx > wy else [0, t * wy])
                        c = np.array([cx, cy]) + [o[0] * math.cos(sx) - o[1] * math.sin(sx), o[0] * math.sin(sx) + o[1] * math.cos(sx)]
                        m.at(*c, z, sx, max(self.sight.near(h, *c, z + hh + 1), .8 * h.far))
                        K.tower_cooler(m, r, 3.0, min(3, min(wx, wy) - 1), hh + .1)
            elif hh > 2.1:
                put("stair", house, wx, wy, hh, sx, at=(cx, cy))
            elif max(wx, wy) > 2.4 and min(wx, wy) > 1.2:
                put("rtu", K.rtu, max(wx, wy), min(wx, wy), max(hh, 1.1), sx + (math.pi / 2 if wy > wx else 0), at=(cx, cy))
            else:
                put("condenser", K.condenser, max(wx, wy, 1.1), max(min(wx, wy), 1), max(hh, 1.1), sx + (math.pi / 2 if wy > wx else 0), at=(cx, cy))
        A, H = deck.area, h.H
        beach = h.p.centroid.x > 2000
        tower, low = H > 32, H < 8.5
        lot = lambda n: int(r.integers(max(1, int(n)))) if n >= 1 else 0
        if tower:
            if not found:
                b = min(A, 1600)
                s = math.sqrt(b) * .5
                if A > 260 and r.random() < .62:
                    hh = r.uniform(3.2, 5)
                    if put("screen", K.screen, s * 1.5, s * .8, hh, h.yaw, 24):
                        c = used[-1].centroid
                        for i in (-1, 0, 1):
                            q = np.array([c.x, c.y]) + np.array([math.cos(h.yaw), math.sin(h.yaw)]) * i * s * .42
                            m.at(*q, z, h.yaw, max(self.sight.near(h, *q, z + hh + 1), .8 * h.far))
                            K.tower_cooler(m, r, 3.2, 3.0, hh + .15)
                elif A > 120:
                    put("cooler", K.tower_cooler, 6.4, 3.0, 4.2, h.yaw)
                put("stair", house, r.uniform(4.5, 7), r.uniform(3.4, 5), r.uniform(3.2, 5.4), h.yaw)
            if H > 45 and r.random() < .42:
                g = r.uniform(7, 15)
                lamp = H > 60
                put("mast", lambda m, r, w, d, hh: K.mast(m, r, hh, lamp), 1.2, 1.2, g)
            for _ in range(1 + lot(3)):
                put("whip", lambda m, r, w, d, hh: K.whip(m, r, (0, 0, 0), hh), .5, .5, r.uniform(3, 8))
            if r.random() < .5:
                put("rtu", K.rtu, 5.2, 2.3, 2.1)
            if H > 60:                                             # corner lights
                q = np.asarray(h.p.minimum_rotated_rectangle.exterior.coords)[:4]
                for c in q[::2]:
                    p = np.asarray(shapely.ops.nearest_points(deck, Point(c))[0].coords[0])
                    m.at(*p, z, 0, .8 * h.far, 9000)
                    m.tube((0, 0, 0), (0, 0, h.top - z + .9), .03, "metal", K.GREY, 300)
                    m.gem((0, 0, h.top - z + 1), .13, "red", K.rgb("ff2a18"), K.FAR)
        elif low:
            for _ in range(int(min(6, A / 170 + r.random()))):
                put("rtu", K.rtu, r.uniform(2.3, 4.4), r.uniform(1.4, 2.2), r.uniform(1.2, 1.9))
            if r.random() < .4:
                put("condenser", K.condenser, r.uniform(1.2, 4.2), 1.2, 1.1)
            if h.style in ("shop", "deco") and r.random() < .5:
                put("kitchen", K.kitchen, r.uniform(3, 5.5), 1.0, 2.0)
            if A > 260 and r.random() < .09:
                put("solar", K.solar, min(12, math.sqrt(A) * .5), min(8, math.sqrt(A) * .4), .8, h.yaw)
        else:
            if not found:
                put("stair", house, r.uniform(3, 4.4), r.uniform(2.6, 3.4), r.uniform(2.6, 3.2), h.yaw)
                if A > 300:
                    put("lift", house, r.uniform(2.6, 3.4), r.uniform(2.4, 3.2), r.uniform(3.4, 4.6), h.yaw)
            for _ in range(int(min(5, A / 260 + r.random()))):
                put("rtu", K.rtu, r.uniform(2.3, 5), r.uniform(1.5, 2.3), r.uniform(1.3, 2.1))
            for _ in range(int(min(4, A / 220 + r.random()))):
                put("condenser", K.condenser, r.uniform(1.2, 6), 1.3, 1.25)
            if h.style in ("deco", "apart", "condo") and r.random() < .16:
                put("tank", K.tank, 2.8, 2.8, r.uniform(2.6, 3.8))
            if A > 400 and H > 16 and r.random() < .35:
                put("cooler", K.tower_cooler, r.uniform(3, 6), 2.6, r.uniform(2.8, 3.8), h.yaw)
            if H > 18 and r.random() < .16:
                put("mast", lambda m, r, w, d, hh: K.mast(m, r, hh, False), 1, 1, r.uniform(4, 8))
        for _ in range(int(min(3, A / 200 + r.random()))):
            put("vents", K.vents, r.uniform(1.5, 4), r.uniform(1, 2.4), .8)
        if r.random() < .22 and A > 90:
            put("dish", K.dish, 2.4, 2.4, 2.4, 0.0 + r.uniform(-.5, .5))
        if 12 < H < 60 and r.random() < .16:
            put("cells", K.cells, r.uniform(3, 4.5), 1.6, 2.9, edge=True)
        if 9 < H < 70 and r.random() < (.14 if h.style in ("deco", "glass") else .05):
            put("flag", lambda m, r, w, d, hh: K.flagpole(m, r, hh), .6, .6, r.uniform(5.5, 8), edge=True)
            self.flag(m, r)
        # terraces: hotel roofs at the beach, podium decks below the towers of downtown
        podium = bool(h.above) and A > 420 and 9 < H < 45
        if podium and r.random() < .75 or beach and h.style in ("deco", "condo", "apart") and 9 < H < 60 and A > 260 and r.random() < .3:
            self.terrace(h, m, r, deck, used, podium)
        elif not h.b.get("own") and (h.top - z) < .95 and H > 9 and r.random() < .4:
            for a, b, near in self.edges(h)[:4]:
                t = (b - a) / np.hypot(*(b - a))
                q = np.array([-t[1], t[0]]) * .75
                K.rail(m, a + q + t * .75, b + q - t * .75, z, "pipe", max(near, .8 * h.far, self.sight.near(h, *((a + b) / 2 + q), z + 1.06)))
                self.say("rail")
        if not h.b.get("own"):
            self.coping(h, m, r)

    def edges(self, h):
        """Roof edges the drive sees, longest view first: (a, b, nearest metres). Outline runs anticlockwise: outside on the right."""
        if hasattr(h, "_edges"):
            return h._edges
        q = h.ring
        if Polygon(q).exterior.is_ccw is False:
            q = q[::-1]
        out = []
        for a, b in zip(q, np.roll(q, -1, 0)):
            L = np.hypot(*(b - a))
            if L < 2.2:
                continue
            n = np.array([b[1] - a[1], a[0] - b[0]]) / L
            c = (a + b) / 2
            if any(o.p.distance(Point(c)) < .3 for o in h.above):
                continue
            e = self.sight.P[:, :2] - c
            d = np.hypot(*e.T)
            ok = (e @ n > .06 * d) & (d < 900)
            if ok.any():
                out.append((a, b, float(d[ok].min())))
        out.sort(key=lambda t: t[2] - .4 * np.hypot(*(t[1] - t[0])))
        h._edges = out
        return out

    def coping(self, h, m, r):
        """Metal cap on the parapet, a finger proud of the wall: the thin bright line and its shade that end a real wall."""
        c = K.tone(r, K.rgb(str(r.choice(["cfcfc9", "a9adad", "8b8f90", "e2dfd6", "6f7476"]))))
        for a, b, near in self.edges(h)[:6]:
            L = float(np.hypot(*(b - a)))
            near = max(near, .7 * h.far)
            if near > 420:
                continue
            m.at(*(a + b) / 2, h.top - .015, math.atan2(*(b - a)[::-1]), near)
            m.box((0, .13, -.045), (L + .1, .36, .075), "metal", c, 480, faces="flrbtu")
            self.say("coping")

    def flag(self, m, r):
        for *p, H in getattr(m, "flags", []):
            w, h = H * .36, H * .19
            n = 10
            X = np.linspace(0, 1, n + 1)
            off = np.r_[np.c_[X * w, 0 * X - h, 0 * X], np.c_[X * w, 0 * X, 0 * X]]              # already Godot's (along, up): the shader turns it with the wind
            off = np.c_[off[:, 0], 0 * off[:, 0], off[:, 1]]                                   # (x, north, up) here
            i = np.arange(n)
            F = np.r_[np.c_[i, i + 1, i + n + 2], np.c_[i, i + n + 2, i + n + 1]]
            near = m.near
            col = K.rgb("ffffff") if r.random() < .62 else K.rgb(str(r.choice(["1f6f8b", "d9603b", "2c3e63", "e0a93a"])))
            m.at(*p, 0, near)
            for f in (F, F[:, ::-1]):
                m.add(off, np.tile([0, -1., 0], (len(off), 1)), np.c_[np.r_[X, X], np.r_[0 * X, 0 * X + 1]], f, off, 800, "flag", col)
            self.flags += 1
        m.flags = []

    def terrace(self, h, m, r, deck, used, podium):
        """Pool deck: glass or white rail at the edge, tubs, palms, umbrellas, cabanas, a string of lamps. The pool itself lies too low to be seen."""
        E = self.edges(h)[:4]
        if not E:
            return
        col = K.rgb(str(r.choice(["f1ece0", "e8b23a", "2f7f93", "d9573f", "efe9dc", "3d5f4f"])))
        z = h.z
        taken = unary_union(used).buffer(.3) if used else None
        free = deck if taken is None else deck.difference(taken)
        self.say("terrace")
        for a, b, near in E:
            t = (b - a) / np.hypot(*(b - a))
            L, q = float(np.hypot(*(b - a))), np.array([-t[1], t[0]])
            far = max(.8 * h.far, near)
            K.rail(m, a + q * .5 + t * .6, b + q * .5 - t * .6, max(z, h.top - .55), "glass" if podium or r.random() < .5 else "white", far)
            x = 1.2
            while x < L - 1.2:
                k = r.random()
                step = r.uniform(1.6, 3.2)
                in_ = 1.7 if k > .3 else 1.15
                p = a + t * x + q * in_
                if free.buffer(-.2).contains(Point(p)):
                    n = max(far, self.sight.near(h, *p, z + 2.4))
                    m.at(*p, z, math.atan2(t[1], t[0]), n)
                    if n < 1400:
                        if k < .3:
                            K.palm(m, r, r.uniform(2.4, 4.2))
                            self.say("palm")
                        elif k < .62:
                            K.umbrella(m, r, col * r.uniform(.94, 1), r.uniform(1.25, 1.6))
                            self.say("umbrella")
                        elif k < .74 and L > 12:
                            m.at(*(a + t * x + q * 2.6), z, math.atan2(t[1], t[0]), n)
                            K.cabana(m, r, col)
                            step = 4.2
                            self.say("cabana")
                        else:                                      # hedge in a trough
                            w = min(step, 2.4)
                            m.box((0, -.5, 0), (w, .5, .7), "concrete", K.rgb("c9c5bb"), 600)
                            for i in range(int(w / .4)):
                                m.ball((-w / 2 + .2 + i * .4, -.5 + r.uniform(-.06, .06), 1.0), r.uniform(.3, .42), "leaf", K.rgb("3f5f30") * r.uniform(.8, 1.15), 520, 6, (1, .8, 1.25), foot=(0, -.5, .7))
                x += step
            if r.random() < .8 and L > 6:                          # lamps on a sagging wire, between poles
                n = int(L / 5) + 1
                X = np.linspace(.8, L - .8, n + 1)
                m.at(*a, z, math.atan2(t[1], t[0]), max(far, .7 * self.sight.near(h, *(a + t * L / 2 + q * 2.3), z + 3.1)))
                for x0, x1 in zip(X, X[1:]):
                    m.tube((x0, 2.3, 0), (x0, 2.3, 3.2), .025, "dark", K.DARK, 420)
                    s = np.linspace(0, 1, 9)
                    W = np.c_[x0 + (x1 - x0) * s, 0 * s + 2.3, 3.1 - 1.4 * s * (1 - s)]
                    for p0, p1 in zip(W, W[1:]):
                        m.tube(p0, p1, .006, "dark", K.DARK, 130, 3)
                        m.gem(p1 - [0, 0, .05], .035, "warm", K.rgb("fff0d0"), 400)


def pack(m, pick):
    """One block of a mesh: deflated arrays, faces chosen by the reach of their part."""
    a = m.arrays() if isinstance(m, K.Mesh) else m
    if a is None:
        return None
    P, N, U, O, C, F = a
    F = F[pick(np.abs(O[F[:, 0], 3]))]
    if not len(F):
        return None
    u, inv = np.unique(F, return_inverse=True)
    F = inv.reshape(F.shape)
    raw = P[u].astype("<f4").tobytes() + N[u].astype("<f4").tobytes() + U[u].astype("<f4").tobytes() + O[u].astype("<f2").tobytes() + C[u].tobytes() + F.astype("<i4").tobytes()
    return {"nv": len(u), "ni": F.size, "raw": len(raw)}, zlib.compress(raw, 9), P[u]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--out", default=os.path.join(HERE, "rooftops.bin"))
    a = ap.parse_args()
    t0 = time.time()
    H = load(a.test)
    own = os.path.join(ROOT, "Runtime/facades/replace_miami.json")     # houses with a hand-made front: machinery only, their own cornice stays
    own = set(json.load(open(own)).get("skip", [])) if os.path.exists(own) else set()
    by = {h.id: h for h in H}
    tree = STRtree([h.p for h in H])
    for h in H:
        h.b["own"] = h.id in own
        for i in tree.query(h.p):
            o = H[i]
            if o is not h and o.z > h.z + .8 and o.p.intersection(h.p).area > 2:
                h.above.append(o)
    see = Sight(path())
    R = Roofs(H, see)
    S = [h for h in H if (a.test or "roof" in h.seen or "top" in h.seen) and not h.pitched and h.style not in ("canopy", "hut", "villa") and h.area > 60]
    # ---- building sites with their crane, one crane more on a finished core
    sites, cranes, extra = [], [], K.Mesh()
    score = lambda h: sum(np.hypot(see.P[:, 0] - h.p.centroid.x, see.P[:, 1] - h.p.centroid.y) < 1800)
    marks = [(-2799, 843), (-2528, 522), (-2769, 378)]                  # known buildings stay finished
    T_ = sorted((h for h in S if 45 < h.H < 150 and 550 < h.area < 2600 and not h.above and h.p.area > .72 * h.p.minimum_rotated_rectangle.area
                 and all(math.hypot(h.p.centroid.x - x, h.p.centroid.y - y) > 90 for x, y in marks)), key=lambda h: (-score(h), h.id))
    for h in T_:
        c = h.p.centroid
        if all(math.hypot(c.x - s.p.centroid.x, c.y - s.p.centroid.y) > 420 for s in sites):
            sites.append(h)
        if len(sites) == 6:
            break
    for i, h in enumerate(sites):
        r = np.random.default_rng([992, 7, i])
        q = np.asarray(shapely.geometry.polygon.orient(h.p).exterior.coords)[:-1]
        top = K.frame(extra, r, q, h.top, int(r.integers(3, 6)), 3.4, ear, 0) if i != 4 else h.top
        rect = np.asarray(h.p.minimum_rotated_rectangle.exterior.coords)[:4]
        c = h.p.centroid
        e = np.array([c.x, c.y]) + (rect[i % 4] - [c.x, c.y]) * .42      # climbing crane, stands in the building
        kind = "luff" if i % 2 == 0 else "flat"
        col = K.rgb(["e2b51f", "d8d8d2", "c4402c", "e2b51f", "3f6fa0", "d8d8d2"][i])
        cranes.append({"p": [float(e[0]), h.top, -float(e[1])], "h": round(float(top - h.top + r.uniform(16, 26)), 1), "kind": kind, "col": col, "seed": i})
    busy = {h.id for h in sites}
    for h in S:
        if h.id not in busy:
            R.house(h)
    # ---- cradles: towers near the road, wall that faces it
    cradles = []
    for h in sorted(S, key=lambda h: h.id):
        if h.id in busy or h.b["own"] or h.H < 38 or h.style not in ("glass", "condo"):
            continue
        for p, q, near in R.edges(h)[:1]:
            L = np.hypot(*(q - p))
            c = (p + q) / 2
            if L < 11 or near > 260 or any(math.hypot(c[0] - k["p"][0], -c[1] - k["p"][2]) < 330 for k in cradles):
                continue
            r = np.random.default_rng([992, zlib.crc32(h.id.encode()), 3])
            t = (q - p) / L
            n = np.array([t[1], -t[0]])
            s = p + t * r.uniform(5, L - 5) + n * (.85 if h.style == "glass" else 2.4)
            reach = 1.0 if h.style == "glass" else 2.55
            for x in (-2.1, 2.1):                                       # beams with their counterweight on the roof
                b = s + t * x
                extra.at(*b, h.top, math.atan2(t[1], t[0]), 0, 900)
                extra.tube((0, 0, .7), (0, reach + 2.2, .7), .07, "paint", K.rgb("d8a62a"), 900)
                extra.tube((0, reach, 0), (0, reach, 1.5), .06, "paint", K.rgb("d8a62a"), 700)
                extra.tube((0, 0, .75), (0, reach, 1.5), .02, "dark", K.DARK, 420)
                extra.tube((0, reach, 1.5), (0, reach + 2.2, .75), .02, "dark", K.DARK, 420)
                extra.box((0, reach + 2.2, h.z - h.top), (.7, .6, .75 + h.top - h.z), "concrete", K.rgb("a5a29b"), 700)
            low = max(h.base + 9, h.top - 90)
            cradles.append({"p": [round(float(s[0]), 2), round(h.top + .7, 2), round(-float(s[1]), 2)], "yaw": round(math.atan2(t[1], t[0]), 4), "drop": round(h.top - low, 1), "phase": round(float(r.random()), 3)})
    # ---- write
    blocks, head = [], {"schema": "p992.rooftops/1", "source": "test" if a.test else "worldgen", "credit": "Outlines © OpenStreetMap contributors and Overture Maps (ODbL 1.0); heights and roof plant USGS 3DEP, NOAA (public domain)", "cells": [], "cranes": [], "cradles": cradles}
    at = 0

    def write(m, pick, org=None):
        nonlocal at
        b = m.arrays()
        if b is None:
            return None
        if org is not None:
            b = (b[0] - org, *b[1:])
        b = pack(b, pick)
        if b is None:
            return None
        h, z, P = b
        h.update(at=at, size=len(z), lo=P.min(0).round(2).tolist(), hi=P.max(0).round(2).tolist())
        at += len(z)
        blocks.append(z)
        return h

    # sites and beams sit in the tile they stand in, but stay drawn when the tile is not loaded
    for k in sorted(R.cells):
        org = np.array([k[0] * T + T / 2, 0, k[1] * T + T / 2])
        c = {n: write(R.cells[k], lambda q, a=a, b=b: (q > a) & (q <= b), org) for n, (a, b) in TIER.items()}
        if any(c.values()):
            head["cells"].append({"x": k[0], "y": k[1], **c})
    everything = lambda q: q > 0
    head["sites"] = write(extra, everything, np.array([-2700., 0, 0]))
    m = K.Mesh()
    K.cradle(m, np.random.default_rng(5))
    head["cradle"] = write(m, everything)
    for c in cranes:
        r = np.random.default_rng([992, 11, c["seed"]])
        a0, a1 = K.Mesh(), K.Mesh()
        K.crane_mast(a0, c["h"], c["col"])
        K.crane_top(a1, r, c["kind"], c["col"])
        head["cranes"].append({"p": [round(v, 2) for v in c["p"]], "h": c["h"], "kind": c["kind"], "mast": write(a0, everything), "top": write(a1, everything)})
    j = json.dumps(head, separators=(",", ":"), default=float).encode()
    with open(a.out, "wb") as f:
        f.write(b"RTP1" + struct.pack("<I", len(j)) + j + b"".join(blocks))
    tr = lambda b: b["ni"] // 3 if b else 0
    print("%d roofs of %d houses, %d tiles, %.1f MB, %.0f s" % (len(S), len(H), len(head["cells"]), os.path.getsize(a.out) / 1e6, time.time() - t0))
    print("triangles:", {n: sum(tr(c[n]) for c in head["cells"]) for n in TIER}, "most in a tile", max(sum(tr(c[n]) for n in TIER) for c in head["cells"]), "sites", tr(head["sites"]), "cranes", [tr(c["mast"]) + tr(c["top"]) for c in head["cranes"]])
    # what a picture costs: tiles in reach and inside a view 70 degrees wide along the drive
    P, V = see.P[::5], []
    D = np.roll(P, -1, 0) - P
    c = np.array([[(k["x"] + .5) * T, -(k["y"] + .5) * T] for k in head["cells"]])
    for p, d in zip(P, D):
        e = c - p[:2]
        far = np.maximum(np.abs(e) - T / 2, 0)
        far = np.hypot(*far.T)
        w = np.hypot(*e.T)
        ok = (e @ d[:2] / max(np.hypot(*d[:2]), 1e-6) > .82 * w - 170)
        n = t = 0
        for i in np.nonzero(ok & (far < 1500))[0]:
            for k, r in (("big", 1500), ("mid", 600), ("small", 330)):
                b = head["cells"][i][k]
                if b and far[i] < r:
                    n, t = n + 1, t + tr(b)
        V.append((t, n))
    V = np.array(V)
    print("a picture on the drive, without cranes: triangles median %d, worst %d; draw calls median %d, worst %d" % (np.median(V[:, 0]), V[:, 0].max(), np.median(V[:, 1]), V[:, 1].max()))
    print("things:", dict(sorted(R.count.items())), "flags", R.flags, "cradles", len(cradles), "cranes", len(cranes))
    print("video memory if all were loaded: %.0f MB" % (sum((b["nv"] * 36 + b["ni"] * 4) for c in head["cells"] for b in (c["big"], c["mid"], c["small"]) if b) / 1e6))


if __name__ == "__main__":
    main()
