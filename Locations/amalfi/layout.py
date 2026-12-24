"""The 60 s Amalfi lap in numbers (numpy only): plan, road segments, shoreline, land and drive.

    python3 Locations/amalfi/layout.py out_dir     # writes track files, prints the checks, saves a plan picture

Frame: lap metres, sea level 0, +Y = heading at frame 0. The sea is on the right. The lap ends one rigid step further
along the coast (total turn 0), so world, road and drive repeat exactly.
"""
import json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (ROOT + "/World", ROOT + "/Motion"):
    if p not in sys.path:
        sys.path.append(p)
import road  # noqa: E402

FRAMES, FPS, SEED = 1800, 30, 163
EASE, DS = 20.0, 0.25
S, T = (lambda L: (float(L), 0.0)), (lambda R, deg: (R * abs(math.radians(deg)), math.radians(deg)))   # deg > 0 = left
PLAN = [("approach", S(92)), ("tunnel", T(150, -32)), ("exit", S(124)), ("corner", T(46, 68)), ("bridge", S(58)), ("cove", T(38, -124)),
        ("village", S(30)), ("alley", T(90, 24)), ("village2", S(10)), ("point", T(52, 64)), ("last", S(26))]
MARK, _s = {}, 0.0
for _n, (_L, _a) in PLAN:
    MARK[_n] = (_s, _s + _L); _s += _L
LENGTH = _s
MOUTH, EXIT = 83.0, 203.0                         # stations of the tunnel mouths
Z0 = 27.0
HEIGHTS = [(0, Z0), (300, Z0), (400, Z0 - 1.2), (520, Z0 - 2.2), (620, Z0 - .6), (LENGTH - 45, Z0), (LENGTH, Z0)]


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def plan(ds=DS):
    n = int(round(LENGTH / ds)); ds = LENGTH / n
    ed = np.arange(n + 1) * ds
    cs = np.r_[0, np.cumsum([p[1][0] for p in PLAN])]; ca = np.r_[0, np.cumsum([p[1][1] for p in PLAN])]
    k = np.diff(np.interp(ed, cs, ca)) / ds
    m = int(EASE / ds) | 1; w = np.hanning(m + 2)[1:-1]; w /= w.sum()
    k = np.convolve(np.pad(k, m // 2, mode="wrap"), w, "valid")
    k -= k.mean()
    h = np.r_[0, np.cumsum(k) * ds]; hm = (h[1:] + h[:-1]) / 2
    x, y = np.r_[0, np.cumsum(-np.sin(hm)) * ds], np.r_[0, np.cumsum(np.cos(hm)) * ds]
    hs, hz = np.array(HEIGHTS).T
    z = np.interp(ed, hs, hz); g = int(40 / ds) | 1; w = np.hanning(g + 2)[1:-1]; w /= w.sum()
    z = np.convolve(np.pad(z, g // 2, mode="wrap"), w, "valid")
    return ed, np.c_[x, y, z], h


def segment():
    s, P, h = plan()
    n = 100                                            # about 8 m between control points
    i = np.round(np.linspace(0, len(s) - 1, n + 1)).astype(int)
    v0, v1 = MARK["village"][0] - 12, MARK["village2"][1] + 6
    b0, b1 = MARK["bridge"][0] + 8, MARK["bridge"][1] - 4
    return {"id": "amalfi_loop", "location": "amalfi", "control_points": np.round(P[i], 4).tolist(), "loop": True, "traffic_side": "right",
            "lanes": [{"id": "L1", "width": 3.0, "dir": -1, "use": .7}, {"id": "R1", "width": 3.0, "dir": 1, "use": .8}], "ego_lane": "R1",
            "shoulder": {"left": .3, "right": .3}, "speed_limit": 13.9, "surface": "asphalt_worn", "marking_style": "it", "seed": SEED, "crown": .015,
            "edges": {"left": {"gutter": .3, "kerb": "none", "verge": .5}, "right": {"gutter": .25, "kerb": "none", "verge": .4}},
            "barriers": [], "drain_spacing": 32, "roughness": 1.0, "patches": {"per_km": 11},
            "bridges": [{"type": "arch", "s0": b0, "s1": b1, "ground": -3.0, "rail": None}],
            "tunnels": [{"id": "head", "role": "internal", "s0": MOUTH, "s1": EXIT, "lining": "rock", "portal": "headwall", "portal_material": "Stone",
                         "lamp": "flood_sodium", "lamp_scale": 1.0, "handrail": False}]}, (v0, v1), (b0, b1)


_surf = None
def surface():
    global _surf
    if _surf is None:
        _surf = road.Surface(road.Segment(segment()[0]))
    return _surf


def spec():
    surf = surface(); n = int(surf.length / 2)
    st = np.linspace(0, surf.length, n + 1); u = surf.lane_center("R1", st)
    pts = np.asarray(surf.point(st, u)); step = surf.c.matrix(1)
    pts[-1] = (step @ np.r_[pts[0], 1])[:3]
    v = MARK["village"][0], MARK["village2"][1]
    lim = [[0, 13.2], [282, 13.2], [304, 15], [v[0] - 34, 15], [v[0] - 6, 9.8], [v[1], 9.8], [v[1] + 14, 15]]
    k = surf.frame(st)["kappa"]
    return dict(id="amalfi_loop", points=np.round(pts, 4).tolist(), yaw_step=0.0, smooth=.8, duration=60, speed_limit=lim, surface="dry", mood="brisk", seed=SEED,
                stops=[], indicators=[])


SPUR = (176.0, 377.0, 60.0, 47.0)                  # x, y, radius at the water, height


# ------------------------------------------------------------------ shoreline and macro land
def shore(laps=(-2, 4)):
    """Waterline over several laps, travelling with the road (land on the left)."""
    s, P, h = plan(); step = P[-1, :2] - P[0, :2]
    at = lambda q, d: np.array([np.interp(q, s, P[:, 0]) + d * math.cos(np.interp(q, s, h)), np.interp(q, s, P[:, 1]) + d * math.sin(np.interp(q, s, h))])
    M = lambda n, f: MARK[n][0] + f * (MARK[n][1] - MARK[n][0])
    line = [at(8, 40), at(70, 44), at(100, 92), at(118, 132), at(150, 138), at(180, 118), at(202, 66), at(235, 38), at(M("exit", .75), 36), at(M("corner", .1), 38),
            at(M("corner", .5), 40), at(M("corner", 1.), 42), at(M("bridge", .28), 32), at(M("bridge", .5), -6), at(M("bridge", .72), 24), at(M("bridge", 1), 34),
            at(M("village", .15), 42), at(M("village", .7), 70), at(M("alley", .5), 96), at(M("village2", .8), 82), at(M("point", .4), 52), at(M("point", .9), 42)]
    line = np.array(line)
    return np.concatenate([line + k * step for k in range(laps[0], laps[1] + 1)]), step


def field(cell=4.0, band=1500):
    """Limestone coast as a terrain Field, periodic by construction apart from the fine noise (terrain.py closes that)."""
    import terrain as TR
    from terrain_core import polyline_query, resample, fbm
    from terrain_forms import _finish
    s, P, h = plan(); line, step = shore((-3, 4))
    line = resample(np.asarray(line, float), 6)[0]
    for _ in range(3):
        line[1:-1] = (line[:-2] + 2 * line[1:-1] + line[2:]) / 4
    lo, hi = np.minimum(P[:, :2].min(0), 0) - band, np.maximum(P[:, :2].max(0), step) + band
    x = np.arange(lo[0], hi[0] + cell, cell); y = np.arange(lo[1], hi[1] + cell, cell); X, Y = np.meshgrid(x, y)
    d = np.empty(X.size); sd = np.empty(X.size); fx, fy = X.ravel(), Y.ravel()
    for a in range(0, X.size, 60000):
        q = polyline_query(fx[a:a + 60000], fy[a:a + 60000], line); d[a:a + 60000] = q[0] * -np.sign(q[2] + 1e-9)
    e = d.reshape(X.shape)                                                      # + inland
    r = np.hypot(*step); ax, ay = step / r
    along = ((X * ax + Y * ay) / r) * 2 * np.pi
    per = lambda k, p: np.cos(k * along + p)
    e2 = e + 5 * fbm(X / 60, Y / 60, 4, seed=SEED)
    # village bowl: gentler ground above and below the street
    mid = np.array([np.interp((MARK["village"][0] + MARK["village2"][1]) / 2, s, P[:, i]) for i in (0, 1)])
    vil = np.zeros(X.shape)
    for k in range(-3, 5):
        c = mid + k * step; vil = np.maximum(vil, np.exp(-(((X - c[0]) / 105) ** 2 + ((Y - c[1]) / 120) ** 2)))
    t = np.maximum(e2, 0)
    steep = 4 * np.tanh(t / 3) + np.where(t < 40, t * .62, 24.8 + (t - 40) * .92)
    gentle = 2.5 * np.tanh(t / 3) + t * .40 + np.maximum(t - 95, 0) * .22
    low = steep * (1 - vil) + gentle * vil
    ridge = 1 + .22 * per(1, .6) + .12 * per(2, 2.0)
    top = 90 + 420 * ridge * (1 - np.exp(-t / 620)) + 110 * fbm(X / 420, Y / 420, 5, seed=SEED + 1, ridged=True) * smooth(60, 400, t)
    z = -np.log(np.exp(-low / 22) + np.exp(-top / 22)) * 22
    z = np.where(e2 > 0, np.maximum(z, .1), -0.4 - .085 * np.minimum(-e2, 170) - .16 * np.clip(-e2 - 170, 0, 250) - .02 * np.maximum(-e2 - 420, 0))
    # ravine under the bridge, running inland
    b = (MARK["bridge"][0] + MARK["bridge"][1]) / 2; c0 = np.array([np.interp(b, s, P[:, i]) for i in (0, 1)]); th = np.interp(b, s, h)
    rt = np.array([math.cos(th), math.sin(th)]); fw = np.array([-math.sin(th), math.cos(th)])
    for k in range(-3, 5):
        q0 = c0 + k * step; u = (X - q0[0]) * rt[0] + (Y - q0[1]) * rt[1]; v = (X - q0[0]) * fw[0] + (Y - q0[1]) * fw[1]
        inl = np.maximum(-u - 12, 0); floor = -1.5 + inl * .30
        wob = 16 * np.sin(inl / 55) * smooth(0, 60, inl)
        cut = floor + np.maximum(np.abs(v + wob) - (9 + .02 * inl), 0) * 1.5
        z = np.where((u < 40) & (u > -520), np.minimum(z, cut + 400 * smooth(330, 520, inl)), z)
    # two humps: the headland that carries the tunnel, and the rocky spur with the old village across the cove
    tm = (MOUTH + EXIT) / 2; tc = np.array([np.interp(tm, s, P[:, i]) for i in (0, 1)]); ta = np.interp(tm, s, h)
    for k in range(-3, 5):
        c = tc + k * step; u = (X - c[0]) * math.cos(ta) + (Y - c[1]) * math.sin(ta); v = -(X - c[0]) * math.sin(ta) + (Y - c[1]) * math.cos(ta)
        q = np.hypot((u - 18) / 92, v / 74) + .07 * fbm(X / 38, Y / 38, 4, seed=SEED + 7)
        z = np.maximum(z, np.where(q < 1, 4 + 84 * (1 - q ** 1.7), -200))
        c = np.array(SPUR[:2]) + k * step; q = np.hypot(X - c[0], (Y - c[1]) * .92) / SPUR[2] + .10 * fbm(X / 34, Y / 34, 4, seed=SEED + 8)
        z = np.maximum(z, np.where(q < 1, 3 + (SPUR[3] - 3) * (1 - np.maximum(q, .1) ** 1.15) / (1 - .1 ** 1.15), -200))
        z = np.where((z < 0) & (q < 2.2), np.maximum(z, -1.0 - 10 * np.maximum(q - 1, 0)), z)
    sand = np.where(e2 < 0, .9 * smooth(-2, -20, e2), .5 * smooth(7, 1, e2) * smooth(.25, .6, vil))
    return _finish(x[0], y[0], cell, z, None, X, Y, {"sand": sand, "shore": e2})


def main(out):
    import track
    surf = surface(); os.makedirs(out, exist_ok=True)
    print("road problems:", road.validate(surf), "length %.1f" % surf.length, "step", np.round(surf.c.step, 3))
    sp = spec(); clips, meta = track.build(sp); track.export(clips, meta, out)
    json.dump(sp, open(os.path.join(out, "spec.json"), "w"))
    lp = clips["loop"]; k = slice(track.PRE, track.PRE + 7200, 4); st, v = lp["s"][k], lp["v"][k]
    print("mouth_from_join", meta["mouth_from_join"], "frame720 s %.1f v0 %.1f v720 %.1f vmin %.1f vmax %.1f" % (st[720], v[0], v[720], v.min(), v.max()),
          "rendered", {q: c["rendered"] for q, c in meta["clips"].items()})
    for n in ("tunnel", "exit", "corner", "bridge", "cove", "village", "point", "last"):
        print(n, "s %.0f frame %d" % (MARK[n][0], np.searchsorted(st, MARK[n][0])), end="; ")
    print()
    return clips, meta


if __name__ == "__main__":
    out = os.path.abspath(sys.argv[1]); clips, meta = main(out)
    if len(sys.argv) > 2:
        import cv2
        f = field(6.0, 420); z = f.z; g = np.gradient(z, f.cell); sh = np.clip(.65 + .35 * (g[1] - g[0]), .1, 1.2)
        im = np.where(z[..., None] < 0, np.array([170, 150, 40.]) + z[..., None] * 1.2, np.array([120, 160, 180.]) * sh[..., None] + (z[..., None] * .1))
        im = cv2.resize(np.clip(im, 0, 255).astype(np.uint8)[::-1], None, fx=2, fy=2); s, P, h = plan()
        px = lambda p: (np.c_[(p[:, 0] - f.x0) / f.cell * 2, im.shape[0] - (p[:, 1] - f.y0) / f.cell * 2]).astype(np.int32)
        st = surface().c.step
        for q in (-1, 0, 1):
            cv2.polylines(im, [px(P[:, :2] + q * st[:2])], False, (0, 0, 255) if q == 0 else (90, 90, 200), 2)
        for n in MARK:
            i = np.searchsorted(s, MARK[n][0]); a = px(P[i:i + 1, :2])[0]; cv2.putText(im, n, (int(a[0]) + 5, int(a[1])), 0, .4, (0, 0, 0), 1)
        cv2.imwrite(sys.argv[2], im); print("land z range", z.min().round(1), z.max().round(1))
