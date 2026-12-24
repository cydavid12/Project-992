"""Macro land for the Amalfi pack (numpy only). height(x, y) follows every road, so cuts and fills stay small.
World/terrain.py adds rock detail and does the exact road carving; this file only decides where cliff, sea, ravine and valley are."""
import json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SEA = -92.0
SHORE = {  # distance from road centre to the waterline (start, end) of each coast road
 "s00_alps_join_tunnel": (85, 80), "a1_first_light_bend": (80, 95), "a2_cove_cliffs": (95, 120), "a2_alt_old_gallery": (215, 215), "b1_village_street": (120, 105),
 "b2_above_the_roofs": (190, 175), "c1_parapet_run": (105, 80), "c1_alt_chapel_cut": (190, 170), "c2_high_arched_bridge": (80, 95), "c3_ravine_climb": (95, 230),
 "d1_deepening_arches": (230, 260), "x1_natural_rock_tunnel": (260, 260)}
ALTS = {"a2_alt_old_gallery", "b2_above_the_roofs", "c1_alt_chapel_cut"}


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def value_noise(x, y, seed):
    ix, iy = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64); fx, fy = x - ix, y - iy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    def h(a, b):
        v = np.sin(a * 127.1 + b * 311.7 + seed * 74.7) * 43758.5453
        return v - np.floor(v)
    return (h(ix, iy) * (1 - fx) + h(ix + 1, iy) * fx) * (1 - fy) + (h(ix, iy + 1) * (1 - fx) + h(ix + 1, iy + 1) * fx) * fy


def fbm(x, y, seed=0, octaves=4):
    s, a, f = 0.0, 0.5, 1.0
    for o in range(octaves):
        s = s + a * (2 * value_noise(x * f, y * f, seed + o * 13) - 1); a *= .5; f *= 2.03
    return s


class Land:
    def __init__(self, route=None):
        D = route or json.load(open(os.path.join(HERE, "route.json")))
        self.roads = []
        for s in D["segments"]:
            p = s["drive_profile"]; sid = s["id"]; st = np.array(p["s"]); L = st[-1]
            tun = np.zeros(len(st))
            for t in s["tunnels"]:
                tun = np.maximum(tun, smooth(t["s0"] - 1, t["s0"] + 30, st) * (1 - smooth(t["s1"] - 30, t["s1"] + 1, st)) if t["role"] == "internal" else
                                 (1 - smooth(t["s1"] - 30, t["s1"] + 1, st)) if t["role"] == "link_in" else smooth(t["s0"] - 1, t["s0"] + 30, st))
            br = np.array([[b["s0"], b["s1"]] for b in s["bridges"]])
            w = np.interp(st, [0, L], SHORE[sid]) if sid in SHORE else np.full(len(st), np.nan)
            self.roads.append(dict(id=sid, x=np.array(p["x"]), y=np.array(p["y"]), z=np.array(p["z"]), yaw=np.array(p["yaw"]), s=st, tun=tun, shore=w, coast=sid in SHORE, alt=sid in ALTS))
            for a, b in br:
                m = .5 * (a + b); g = lambda k: float(np.interp(m, st, p[k]))
                self.bridge = dict(x=g("x"), y=g("y"), z=g("z"), yaw=g("yaw"), half=.5 * (b - a))

    def _near(self, R, x, y):
        """Nearest road sample plus projection on its tangent: signed lateral d (+ right), distance, z, tunnel, shore width."""
        i = np.empty(x.shape, int)
        for a in range(0, len(x), 20000):
            i[a:a+20000] = np.argmin((x[a:a+20000, None] - R["x"]) ** 2 + (y[a:a+20000, None] - R["y"]) ** 2, 1)
        dx, dy = x - R["x"][i], y - R["y"][i]; c, s = np.cos(R["yaw"][i]), np.sin(R["yaw"][i])
        lat, along = dx * c + dy * s, np.clip(-dx * s + dy * c, -4.5, 4.5)
        sa = np.clip(R["s"][i] + along, 0, R["s"][-1]); f = lambda q: np.interp(sa, R["s"], q)
        rad = np.maximum(np.hypot(dx, dy) if False else np.sqrt(np.maximum(dx * dx + dy * dy - along ** 2, 0)), 0)
        return np.sign(lat + 1e-9) * rad, rad, f(R["z"]), f(R["tun"]), f(R["shore"]) if R["coast"] else None

    def height(self, x, y, detail=True):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); shape = x.shape; x, y = x.ravel(), y.ravel()
        H = np.zeros(len(x)); W = np.zeros(len(x)); near = np.full(len(x), 1e9); sea = np.zeros(len(x)); cover = np.full(len(x), -1e9); bd = np.full(len(x), 1e9)
        rows = []
        for R in self.roads:
            d, rad, z, tun, shore = self._near(R, x, y); u = np.maximum(rad - 7, 0)
            if R["coast"]:
                up = 300 * (1 - np.exp(-u / 330)); t = np.clip(u / np.maximum(shore - 7, 1), 0, None)
                down = np.where(t < 1, z + (SEA - z) * t ** .85, SEA - 5 * smooth(0, 6, u - shore + 7) - np.minimum(.11 * np.maximum(u - shore + 7, 0), 70))
                h = np.where(d < 0, z + up, down); lift = 26 * tun * (1 - smooth(20, 70, np.maximum(d, 0)))
                h = h + lift; w = 1.0
                if not R["alt"]:
                    m = rad < bd; sea = np.where(m, smooth(0, 40, d), sea); bd = np.where(m, rad, bd)
            else:
                h = z + 75 * (1 - np.exp(-u / 110)); w = np.clip(1 - 1.02 * tun, 0, 1)
                cover = np.maximum(cover, np.where(tun > .02, z + 26 * tun - np.maximum(rad - 14, 0) * 1.1, -1e9))
            rows.append((h, w, rad, R)); near = np.minimum(near, np.where(tun > .5, 1e9, rad))
        for h, w, rad, R in rows:
            k = w / (rad * rad + 36.0) ** 3
            if not R["coast"] or R["alt"]: k = k * (1 - sea * smooth(20, 60, rad))
            H += k * h; W += k
        h = H / W; land = np.maximum(h, cover)
        h = np.where(h > SEA + 2, land, h)
        B = self.bridge; dx, dy = x - B["x"], y - B["y"]; c, s = np.cos(B["yaw"]), np.sin(B["yaw"])
        a, b = dx * c + dy * s, -dx * s + dy * c                         # a: toward the sea, b: along the deck
        wob = 14 * fbm(a / 90, np.zeros_like(a), 5)
        floor = SEA - 5 + np.maximum(-a - 25, 0) * .42; ravine = floor + np.maximum(np.abs(b + wob * smooth(20, 90, np.abs(a))) - 12, 0) * 1.12
        h = np.where(a > -430, np.minimum(h, ravine), h)
        if detail:
            amp = smooth(9, 70, near) * smooth(-2, 14, h - SEA + 4)
            h = h + amp * (20 * fbm(x / 130, y / 130, 1) + 7 * fbm(x / 34, y / 34, 2))
        return h.reshape(shape)

    def is_open_water(self, x, y, depth=3.0):
        return self.height(x, y) < SEA - depth

    def clearance_report(self):
        """Per road: worst |land - road| on open stretches, and least rock cover in the middle of tunnels."""
        out = {}
        for R in self.roads:
            h = self.height(R["x"], R["y"]); t = R["tun"]; o = t < .01
            if R["id"] == "c2_high_arched_bridge": o &= (R["s"] < 185) | (R["s"] > 425)
            out[R["id"]] = (float(np.abs(h - R["z"])[o].max()) if o.any() else None, float((h - R["z"])[t > .99].min()) if (t > .99).any() else None)
        return out


if __name__ == "__main__":
    L = Land(); print(L.clearance_report())
