"""Water shots for craft_sheet.py."""
import math
import numpy as np


def shots(X):
    K = X.K; out = {}

    def sea(sc, focus, wind=6, deg=20, size=2400):
        import water as W
        o = W.ocean(size=(size, size), center=focus[0], wind=wind, wind_deg=deg, focus=focus, quality="draft"); T = float(X.OPT.get("t", 5)); ob = o.build(sc.collection, "sea", T); return o, ob

    def add(name, make, path, cam, aim, fov, wind=6, deg=20, focus=None, size=2400):
        def f(sc, t, lv):
            import craft_water as W
            o, ob = sea(sc, focus or [[0, 0], [cam[0], cam[1]]], wind, deg, size); c = make(W, sc.collection, path, o, ob); X.camera(sc, cam, aim, fov); c = c if isinstance(c, list) else [c]; [q.set_lights(lv) for q in c]; return c
        out[name] = f
    L = [(0, -500, 0), (0, 0, 0), (0, 500, 0)]; at = lambda v, t=5: 500 - v * t
    add("fishing", lambda W, c, p, o, ob: W.fishing_boat(c, p, o, ob, start=at(4.6)), L, (24, 16, 5), (0, -2, 1.6), 42)
    add("ferry", lambda W, c, p, o, ob: W.small_ferry(c, p, o, ob, start=at(8)), L, (48, 34, 9), (0, -4, 2.5), 42)
    add("bigferry", lambda W, c, p, o, ob: W.large_ferry(c, p, o, ob, start=at(10)), L, (560, 330, 30), (0, -40, 10), 24, 7, 20, None, 4000)
    add("speedboat", lambda W, c, p, o, ob: W.speedboat(c, p, o, ob, start=at(17)), L, (20, 13, 4), (0, -3, .6), 42)
    add("wake_high", lambda W, c, p, o, ob: W.fishing_boat(c, p, o, ob, start=at(4.6)), L, (110, -40, 75), (0, -70, 0), 60, 4)
    add("wake_fast", lambda W, c, p, o, ob: W.speedboat(c, p, o, ob, start=at(17)), L, (130, -60, 85), (0, -100, 0), 60, 4)
    add("longship", lambda W, c, p, o, ob: W.longship(c, p, o, ob, start=at(3.8)), L, (30, 22, 5), (0, 0, 3.6), 46, 7, 70)
    H = [(-260, -120, 0), (-120, -60, 0), (0, 0, 0), (90, 80, 0), (110, 220, 0), (80, 380, 0)]
    add("sailboats", lambda W, c, p, o, ob: W.sailboats(c, p, o, ob, start=330), H, (120, -60, 12), (-10, 0, 5), 50, 7, -40)

    def plane(sc, t, lv):
        import craft_water as W
        o, ob = sea(sc, [[0, 0], [40, 20]], 5, 200); b = W.seaplane_bearing(o); c = W.seaplane(sc.collection, (0, 0), b, o, ob, 5.).set_lights(lv); p = c.motion.pos(t); r = np.array([math.cos(b), -math.sin(b)]); f = np.array([math.sin(b), math.cos(b)]); q = p[:2] + r * 30 + f * 24; X.camera(sc, (*q, 5), (p[0], p[1], 1.6 + max(0, 5 - t)), 42); return [c]
    out["seaplane"] = plane
    return out
