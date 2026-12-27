#!/usr/bin/env python3
"""Test street for fronts on a machine without the built city: the REAL line of the set path and the REAL roof heights of the laser scan, but INVENTED plots (the map's outlines are not here).
Not a picture of Miami; only for judging fronts, light and cost.   python3 Runtime/facades/bench/street.py   ->  cache/worldgen/bench, cache/facades/bench, user://worlds/bench/shared
Then: Tools/draw --path Runtime/app -s <abs>/Runtime/facades/godot/pack.gd -- bench   and   bench/street.gd (see there)."""
import gzip, json, math, os, random, sys, types
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); F = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(F)); sys.path.insert(0, F)
import build
from places import collins, miami

LINE = np.array(json.load(open(ROOT + "/Runtime/director/paths/miami.json"))["line"]); L = LINE[-5928:, [0, 2]] * [1, -1]      # 5 m apart, x east, y north. Kilometres in this file count on a drive of 29.64 km: the end stays, whatever is built into the drive before it
SEEN = json.load(open(collins.SEEN))["houses"]; ROOF = json.load(gzip.open(ROOT + "/Runtime/data/lidar/roofs_miami.json.gz"))["houses"]


def heights(k0, k1):
    out = []
    for i, q in SEEN.items():
        v = [x for x in q.values() if isinstance(x, list)]
        if i in ROOF and "roof" in ROOF[i] and v and min(x[2] for x in v) < 45 and k0 <= min(x[4] for x in v) < k1: out.append(ROOF[i]["roof"] + ROOF[i].get("par", 0.4) - 1.1)
    return sorted(h for h in out if h > 3)


def plots():
    B = []; rows = {}; R = random.Random(41)
    for name, k0, k1, half, lo in (("41st Street", 25.62, 26.22, 10.5, 0.55), ("Indian Creek Drive", 26.75, 27.2, 6.5, 0.4), ("Collins Avenue", 28.02, 28.72, 6.5, 0.55)):
        H = heights(*{"41st Street": (25.3, 26.6), "Indian Creek Drive": (26.6, 27.9), "Collins Avenue": (27.9, 29.7)}[name]); R.shuffle(H); hi = iter(H * 9)
        P = L[int(k0 * 200):int(k1 * 200)]; s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; at = lambda q: np.array([np.interp(q, s, P[:, 0]), np.interp(q, s, P[:, 1])])
        for side in (-1, 1):
            if name == "Indian Creek Drive" and side > 0: continue      # the creek
            q = 6.0; prev = 0.0
            while q < s[-1] - 40:
                h = next(hi); low = h < 7.5; w = R.uniform(14, 40) if low else R.uniform(16, 30) if h < 15 else R.uniform(34, 52); dep = R.uniform(18, 30); back = R.uniform(3.6, 4.6) if low or R.random() < 0.4 else R.uniform(5, 8) if h < 15 else R.uniform(8, 15)
                gap = 0.0 if low and R.random() < 0.6 else R.uniform(3, 7)
                a, b = at(q), at(q + w); t = (b - a) / np.hypot(*(b - a)); n = np.array([t[1], -t[0]]) * side; o = a + n * (half + back) if np.dot(at(q + w / 2) - (a + b) / 2, n) < 1.5 else a + n * (half + back + 2)
                T, N = t, n; c = lambda u, v: (o + T * u + N * v).round(2).tolist()
                if not low and R.random() < 0.4 and w > 20: fp = [c(0, 0), c(w * .4, 0), c(w * .4, 6), c(w, 6), c(w, dep), c(0, dep)]; sh = [5000, 900, 5000, 900, 0, 900 if prev > 1 else 0]      # stepped back on one half
                else: fp = [c(0, 0), c(w, 0), c(w, dep), c(0, dep)]; sh = [5000, 900 if gap > 1 else 0, 0, 900 if prev > 1 else 0]
                bid = "%08x-bench" % R.getrandbits(32); B.append(dict(id=bid, footprint=fp + fp[:1], base=1.1, roof=1.1 + h - .6, top=1.1 + h, storeys=max(1, round((h - 1.4) / 3.0)), style="x", tile=[0, 0])); rows[bid] = {str(i): [v, v, 20, 200, 26.0, 28.0] for i, v in enumerate(sh) if v}
                if h > 18 and R.random() < 0.5: k = [c(w * .25, 5), c(w * .75, 5), c(w * .75, dep - 3), c(w * .25, dep - 3)]; B.append(dict(id=bid + "#1", part_of=bid, footprint=k + k[:1], base=1.1 + h - .6, roof=1.1 + h + 3, top=1.1 + h + 3.6, storeys=1, style="x", tile=[0, 0])); rows[bid + "#1"] = {str(i): [600, 600, 30, 200, 26.0, 28.0] for i in range(4)}
                q += w + gap; prev = gap
    return B, rows


def noise(n, octs, r, ch=4):      # tileable smooth noise
    out = np.zeros((n, n, ch))
    for c in range(ch):
        f = np.fft.fftfreq(n) * n; k = np.hypot(*np.meshgrid(f, f)); k[0, 0] = 1; a = np.where(k < octs[1], 1.0 / np.maximum(k, octs[0]) ** octs[2], 0); a[0, 0] = 0
        z = np.fft.ifft2(np.fft.fft2(r.standard_normal((n, n))) * a).real; o = np.argsort(np.argsort(z.ravel())).reshape(n, n) / n ** 2; z = (z - z.mean()) / z.std(); out[..., c] = np.clip(0.5 + z * 0.16, 0, 1) * 0.8 + o * 0.2
    return out


def main():
    from PIL import Image
    B, rows = plots(); W = ROOT + "/cache/worldgen/bench"; os.makedirs(W, exist_ok=True); json.dump({"buildings": B}, open(W + "/buildings.json", "w"))
    seg = lambda a, b: [[float(p[0]), float(p[1]), 1.0] for p in L[int(a * 200):int(b * 200)]]
    json.dump({"links": [{"name": "41st Street", "xyz": seg(25.45, 26.65)}, {"name": "Indian Creek Drive", "xyz": seg(26.66, 27.95)}, {"name": "Collins Avenue", "xyz": seg(27.96, 29.6)}]}, open(W + "/network.json", "w"))
    collins.rows = lambda: rows; mod = types.ModuleType("places.bench"); mod.BUILDINGS = {}; mod.STREET = "Collins Avenue"; mod.auto = lambda B_, st, taken: collins.auto(B_, st, taken); sys.modules["places.bench"] = mod
    if "--old" in sys.argv:      # the kit before fin/collins, for the picture "before"
        src = os.popen("git -C %s show e9d03b0:Runtime/facades/places/miami.py" % ROOT).read(); M = types.ModuleType("places.old"); M.__package__ = "places"; exec(compile(src, "old", "exec"), M.__dict__); mod.auto = lambda B_, st, taken: M._collins({k: v for k, v in B_.items() if "#" not in k}, st("Collins Avenue"), taken, random, __import__("zlib"), np)
    sys.argv = ["build.py", "bench"]; build.main(); os.remove(F + "/replace_bench.json")
    U = os.path.expanduser("~/.local/share/Project 992/worlds/bench"); os.makedirs(U + "/png", exist_ok=True); r = np.random.default_rng(7)
    n = noise(512, (3, 90, 1.5), r); Image.fromarray((n * 255).astype(np.uint8), "RGBA").save(U + "/png/noise_a.png")
    h = noise(1024, (30, 400, 0.9), r, 1)[..., 0]; g = 0.40 * (0.9 + 0.2 * h); s = np.where(g > .0031308, 1.055 * g ** (1 / 2.4) - .055, g); Image.fromarray((np.stack([s, s * .99, s * .97], -1) * 255).astype(np.uint8)).save(U + "/png/plaster_a.png"); Image.fromarray((np.stack([s, s * .98, s * .95], -1) * 255).astype(np.uint8)).save(U + "/png/grime_a.png")
    dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 4, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 4; q = np.stack([-dx, dy, np.ones_like(h)], -1); q /= np.linalg.norm(q, axis=2, keepdims=True); Image.fromarray(((q * .5 + .5) * 255).astype(np.uint8)).save(U + "/png/plaster_n.png")
    json.dump({"tiles": [], "tile_size": 256}, open(U + "/world.json", "w")); json.dump(L[int(25.4 * 200):int(29.7 * 200)].tolist(), open(U + "/line.json", "w"))


if __name__ == "__main__": main()
