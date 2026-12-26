"""Do the Porsche's four tyres touch the road that is really drawn?  python3 wheels_on_road.py miami [worlds=<repo>/cache/worlds]      about three minutes
The car is set on the driven line every 2 m exactly as director/porsche.gd does it (rear axle and front axle on the lane's height, level from side to side); under each tyre the triangles of the packed tiles are asked for
the surface. + the tyre floats, - it is sunk. Exit code 1 when more than one place in fifty is off by more than 5 cm, or any by more than 12 cm."""
import json, os, subprocess, sys, tempfile, time
import numpy as np, shapely
from tight import HERE
# write=1: also puts the lie of the road (how much higher or lower the car has to stand, and how far to lean) into paths/<slug>.tilt.json; the director sets the Porsche on it. Then run it again without write=1.
A = dict(a.split("=") for a in sys.argv[2:]); slug = sys.argv[1]; R = os.path.abspath(f"{HERE}/../../.."); J = json.load(open(f"{HERE}/../paths/{slug}.json")); L = np.array(J["line"]).reshape(-1, 3); L = np.vstack([L, L[:1]])
s = np.r_[0, np.cumsum(np.hypot(*np.diff(L[:, [0, 2]], axis=0).T))]; at = lambda q: np.stack([np.interp(q % s[-1], s, L[:, k]) for k in range(3)], -1); q = np.arange(3, s[-1], 2.0); F, B = at(q + 1.2285), at(q - 1.2285); h = (F - B)[:, [0, 2]]; h /= np.hypot(*h.T)[:, None]; r = np.stack([-h[:, 1], h[:, 0]], -1)
T = f"{HERE}/../paths/{slug}.tilt.json"; tilt = json.load(open(T)) if os.path.exists(T) and "write" not in A else None
if tilt and tilt["path_md5"] != J["graph"]["md5"]: print("paths/%s.tilt.json belongs to another graph; left out" % slug); tilt = None
W = np.stack([np.c_[p[:, 0] + x * r[:, 0], p[:, 1], p[:, 2] + x * r[:, 1]] for p, half in ((F, .806), (B, .782)) for x in (-half, half)], 1)
if tilt: k = np.arange(len(tilt["up_mm"])) * tilt["step"]; up, lean = np.interp(q, k, tilt["up_mm"]) / 1000, np.interp(q, k, tilt["lean_mm_per_m"]) / 1000; W[:, :, 1] += up[:, None] + lean[:, None] * np.array([-.806, .806, -.782, .782])
P = W.reshape(-1, 3); best = np.full(len(P), np.nan)
c = np.unique(np.floor(P[:, [0, 2]] / 8).astype(np.int32), axis=0).astype(np.int32); D = tempfile.mkdtemp(); c.tofile(f"{D}/cells"); os.mkdir(f"{D}/pipe"); pr = subprocess.Popen(["godot", "--headless", "--path", f"{R}/Runtime/app", "-s", f"{HERE}/through.gd", "--", f"cells={D}/cells", f"out={D}/pipe", "only=ground", f"worlds={A.get('worlds', R + '/cache/worlds')}"], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT); tree = shapely.STRtree(shapely.points(P[:, [0, 2]])); n = 0
while True:
    p = f"{D}/pipe/tile_{n:04d}"
    if not os.path.exists(p):
        if os.path.exists(f"{D}/pipe/tile_done") or pr.poll() is not None: break
        time.sleep(.05); continue
    b = open(p, "rb").read(); os.remove(p); n += 1; i = 0
    while i < len(b):
        k = int.from_bytes(b[i:i + 4], "little"); i += 4 + k; m = int.from_bytes(b[i:i + 4], "little"); i += 4; t = np.frombuffer(b, "<f4", m * 3, i).reshape(-1, 3, 3).astype(float); i += m * 12
        nrm = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); t = t[np.abs(nrm[:, 1]) > .7 * np.linalg.norm(nrm, axis=1)]; u = shapely.polygons(t[:, :, [0, 2]]); a, z = tree.query(u, predicate="intersects")
        if not len(a): continue
        v0, v1, v2 = t[a, 0], t[a, 1], t[a, 2]; g = P[z]; d = (v1[:, 0] - v0[:, 0]) * (v2[:, 2] - v0[:, 2]) - (v2[:, 0] - v0[:, 0]) * (v1[:, 2] - v0[:, 2]); ok = np.abs(d) > 1e-9; v0, v1, v2, g, z, d = v0[ok], v1[ok], v2[ok], g[ok], z[ok], d[ok]
        x = ((g[:, 0] - v0[:, 0]) * (v2[:, 2] - v0[:, 2]) - (v2[:, 0] - v0[:, 0]) * (g[:, 2] - v0[:, 2])) / d; y = ((v1[:, 0] - v0[:, 0]) * (g[:, 2] - v0[:, 2]) - (g[:, 0] - v0[:, 0]) * (v1[:, 2] - v0[:, 2])) / d; e = g[:, 1] - (v0[:, 1] + x * (v1 - v0)[:, 1] + y * (v2 - v0)[:, 1])
        for j, w in zip(z, e):
            if abs(w) < 1.5 and not abs(best[j]) <= abs(w) and not (0 <= best[j] <= .15 and w > best[j]): best[j] = w
o = best.reshape(-1, 4); g = np.nanmax(np.abs(o), 1); some = np.isfinite(g); print(f"{some.mean() * 100:.1f} % of {len(o)} places have road under them; tyres off the road: half under {np.nanmedian(np.abs(o)) * 100:.1f} cm, 95 of 100 under {np.nanquantile(np.abs(o), .95) * 100:.1f}, largest {np.nanmax(g) * 100:.0f} cm")
if "write" in A:
    from scipy.ndimage import gaussian_filter1d, median_filter
    e = np.where(np.isfinite(o), np.clip(o, -.2, .2), 0.0); left, right = -(e[:, 0] + e[:, 2]) / 2, -(e[:, 1] + e[:, 3]) / 2; f = lambda x: gaussian_filter1d(median_filter(x, 3, mode="wrap"), 1.2, mode="wrap"); up, lean = f((left + right) / 2), np.clip(f((right - left) / 1.588), -.09, .09); k = np.arange(0, s[-1], 2.0)
    json.dump(dict(what="where the drawn road lies against the driven line: millimetres up, millimetres higher on the right for each metre across; one figure every `step` metres", step=2.0, path_md5=J["graph"]["md5"], up_mm=np.round(np.interp(k, q, up) * 1000).astype(int).tolist(), lean_mm_per_m=np.round(np.interp(k, q, lean) * 1000).astype(int).tolist()), open(T, "w"), separators=(",", ":")); print("written", T, "up to %.0f mm and %.1f degrees" % (np.abs(up).max() * 1000, np.degrees(np.abs(lean).max())))
bad = np.flatnonzero(g > .05); grp = np.split(bad, np.flatnonzero(np.diff(bad) > 5) + 1) if len(bad) else []
for x in sorted(grp, key=lambda x: -g[x].max())[:25]: w = x[g[x].argmax()]; print(f"   km {q[x[0]] / 1000:.2f} to {q[x[-1]] / 1000:.2f}: FL {o[w, 0] * 100:+.0f} FR {o[w, 1] * 100:+.0f} RL {o[w, 2] * 100:+.0f} RR {o[w, 3] * 100:+.0f} cm")
print(len(grp), "stretches with a tyre more than 5 cm off,", f"{len(bad) / len(g) * 100:.1f} % of the lap"); sys.exit(bool(len(bad) > .02 * len(g) or (g[some] > .12).any()))
