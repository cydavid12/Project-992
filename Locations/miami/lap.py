"""The 60 s Miami lap in numbers (no Blender): python3 Locations/miami/lap.py out_dir -> track files and spec.

s = plan distance along the car's carriageway (reference line: middle of three lanes), u = metres to the driver's right.
    0..104 low causeway   104..292 land tunnel under a planted island   316..476 palm boulevard with hotels   480 signal and crossing
    505..685 channel bridge, crest 595   685..850 causeway with palms, port to the south
Frame 0 lies about 6 s before the tunnel mouth, frame 720 (arrival join) about 6 s after its exit. The world repeats every lap.
"""
import json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (ROOT + "/World", ROOT + "/Motion"):
    if p not in sys.path:
        sys.path.append(p)

LAP, MOUTH, EXIT = 850.0, 104.0, 292.0
W, Z0, SAG, RISE = 3.65, 3.2, 1.5, 4.6
BR0, BR1 = 505.0, 685.0                      # abutments
OFF2 = -19.35                                # centre of the opposing carriageway
CHANGE = ((544., 616., W, 0.), (700., 775., 0., W))   # lane changes: from s, to s, u before, u after
FRAMES, FPS = 1800, 30
LAMP = 1.5                                   # daylight tunnels run their lamps high
NORTH = 74.0                                 # compass bearing of +Y: eastbound over the bay, the late summer sun behind on the left

BLV0, BLV1 = 316.0, 476.0                    # palm boulevard on the right
LINE, STOP, HOLD = 480.0, 475.6, 2.4         # stop line, where our rear axle rests, seconds at rest
RED = (20.0, 35.8)                           # loop seconds in which the signal is red for both carriageways
ease = lambda a, b, x: (lambda t: t * t * t * (t * (6 * t - 15) + 10))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))


def zc(s):
    s = np.mod(s, LAP)
    hump = np.where((s > 470) & (s < 720), .5 * (1 - np.cos(2 * np.pi * (s - 470) / 250)), 0)
    return Z0 + RISE * hump - SAG * (ease(80, 160, s) - ease(236, 316, s))


def _axis():
    s = np.arange(0, LAP + .01, .5)
    turn = lambda a, b, deg: math.radians(deg) * ease(a, b, s)
    yaw = turn(96, 316, -25) + turn(330, 520, 16) + turn(570, 770, 9)
    yaw = yaw + math.radians(6)
    m = (yaw[1:] + yaw[:-1]) / 2
    return s, np.r_[0, np.cumsum(-np.sin(m) * .5)], np.r_[0, np.cumsum(np.cos(m) * .5)], yaw


AX = _axis()


def line(off=0.0, reverse=False):
    s = np.r_[0, 22, 44, np.arange(74, LAP - 60, 30.0), LAP - 44, LAP - 22, LAP]
    x, y, yaw = (np.interp(s, AX[0], a) for a in AX[1:])
    p = np.c_[x + off * np.cos(yaw), y + off * np.sin(yaw), zc(s)]
    return (p[::-1] if reverse else p).tolist()


def segment(which="ego"):
    ego = which == "ego"
    lanes = [dict(id=i, width=W, dir=1, use=w) for i, w in (("R3", .6), ("R2", .7), ("R1", .8))]
    m = (lambda a, b: (a, b)) if ego else (lambda a, b: (LAP - b, LAP - a))
    sp = lambda a, b: dict(zip(("s0", "s1"), m(a, b)))
    return dict(id="mia-" + which, location="miami", loop=True, control_points=line(0. if ego else OFF2, not ego), traffic_side="right", lanes=lanes, ego_lane="R1",
                shoulder=dict(left=1.2, right=3.0), bank=0.0, speed_limit=22.3, surface="asphalt_worn", marking_style="us",
                edges=dict(left=dict(gutter=.3, kerb="barrier", verge=.6), right=dict(gutter=.3, kerb="barrier", verge=.6)), seed=31 if ego else 47, drain_spacing=30,
                patches=dict(per_km=11), kerb_drops=[dict(side=k, **sp(LINE + 1.2, LINE + 5.8)) for k in ('left', 'right')],
                marks=[dict(type='stop_line', s=LINE if ego else LAP - LINE - 7., dir=1), dict(type='crosswalk', s=(LINE + 2.) if ego else LAP - LINE - 5., length=3.)], bridges=[dict(type="beam", ground=-3.0, **sp(BR0, BR1))],
                tunnels=[dict(id="mia-land-" + which, role="internal", lining="concrete", lamp="strip_cool", lamp_scale=LAMP, portal="headwall", **sp(MOUTH, EXIT))])


def surfaces():
    import road
    out = []
    for w in ("ego", "opp"):
        s = road.Surface(road.Segment(segment(w))); out.append(s)
    return out


def link(meta, clip):
    """Segments of a link tunnel under the car's own branch path: [(segment, station range to build)]; the join is where the car ends (departure) or starts."""
    b = np.array(meta["branches"][clip])[:, :4]; dep = clip == "departure"; sf = surfaces()[0]
    s, _ = sf.project(b[:, 0], b[:, 1]); b = b[s > MOUTH + 1] if dep else b[s < EXIT - 1]
    q = MOUTH - .8 if dep else EXIT + .8; m = np.r_[sf.point(q, float(ego_u(q))), float(sf.frame(q)["yaw"])][None]
    d = np.hypot(*np.diff(b[:, :2], axis=0).T); st = np.r_[0, np.cumsum(d)]; b = np.stack([np.interp(np.linspace(0, st[-1], 11), st, c) for c in b.T], 1)
    b = np.r_[m, b[1:]] if dep else np.r_[b[:-1], m]
    out = []                                                     # the segment keeps 0.8 m of open road: only then does the library build the portal

    def seg(path, role, tag, mouth):
        P = np.c_[path[:, 0] - W * np.cos(path[:, 3]), path[:, 1] - W * np.sin(path[:, 3]), path[:, 2]]
        for _ in range(4):                                       # settle the height so that the car's lane lies on the track
            g = segment("ego"); g.update(id="mia-%s-%s" % (clip[:3], tag), loop=False, control_points=P.tolist(), bridges=[], patches=dict(per_km=0)); g["tunnels"] = []
            import road
            g["tunnels"] = [dict(id="x", role=role, lining="concrete", lamp="strip_cool", lamp_scale=LAMP, portal="headwall", s0=0., s1=1.)]
            L = road.Surface(road.Segment(dict(g, tunnels=[]))).length; g["tunnels"][0].update(id="mia-link-" + tag, s0=.8 if role == "link_out" and mouth else 0., s1=L - .8 if role == "link_in" and mouth else L)
            f = road.Surface(road.Segment(g)); ss, u = f.project(path[:, 0], path[:, 1]); P[:, 2] += path[:, 2] - f.point(ss, u)[..., 2]
        return f
    out.append((seg(b, "link_out" if dep else "link_in", "main", q), None))
    e = b[-1] if dep else b[0]; t = np.linspace(0, 130, 6); t = t if dep else t[::-1] * -1
    ext = np.c_[e[0] - np.sin(e[3]) * t, e[1] + np.cos(e[3]) * t, 0 * t + e[2], 0 * t + e[3]]
    out.append((seg(ext, "link_in" if dep else "link_out", "past", None), (0., 42.) if dep else (88., 130.)))
    return out, e


def drive(free, t, line, lane_lead=None, red=RED, vmax=27., gap=7.6):
    """Front-to-line and car-following motion of one background car that would like to be at free(t): station of its rear axle for every time in t.
    It stops for the red light at each lap's `line` (rear-axle station when at rest) and closes up again afterwards. Periodic to well under a millimetre."""
    dt = 1 / 60; T = np.arange(-180, t[-1] + 1 + dt, dt); F = free(T); V = np.gradient(F, dt); S = np.empty(len(T)); s, v = F[0], V[0]; L = None if lane_lead is None else lane_lead(T)
    for i, q in enumerate(T):
        a = np.clip(.55 * (F[i] - s) + 1.5 * (V[i] - v), -1.8, 1.7); w = q % 60.; stop = np.inf
        if red[0] <= w < red[1]:
            x = line + LAP * np.ceil((s - line - .05) / LAP); need = v * v / (2 * max(x - s, .05))
            if need < 3.2 or v < .5:
                stop = x
        if L is not None and L[i] - gap > s - 1:
            stop = min(stop, L[i] - gap + (max(L[i] - L[i - 1], 0) / dt * .8 if i else 0))
        if stop < s + v * v / 3.4 + 2.5 * v * .5 + .5:       # brake so that the car comes to rest there
            x = stop - s; a = min(a, -v * v / (2 * max(x, .15)) if x > .02 else -4.) if v * v / (2 * max(x, .15)) > 1.1 or v < 2 else min(a, .15)
        v = float(np.clip(v + a * dt, 0, vmax)); s += v * dt; S[i] = s
    return np.interp(t, T, S)


def ego_u(s):
    s = np.mod(s, LAP); u = np.full(np.shape(s), W)
    for a, b, u0, u1 in CHANGE:
        u = u + (u1 - u0) * ease(a, b, s)
    return u


def spec(surf):
    n = 216; s = np.linspace(0, surf.length, n + 1); k = LAP / surf.length
    p = surf.point(s % surf.length, ego_u(s * k))
    p = np.array(p); p[-1] = p[0] + surf.c.step
    ch = [dict(side="l", s0=CHANGE[0][0] - 30, s1=CHANGE[0][1] - 15), dict(side="r", s0=CHANGE[1][0] - 30, s1=CHANGE[1][1] - 15)]
    early, top = 17.2, 25.
    limit = [[0, early + .6], [90, early + .2], [130, early - .4], [235, early], [370, early + .3], [460, early], [520, 20], [550, top - 1], [590, top], [660, top], [720, top - 1], [800, early + 3], [850, early + .6]]
    return dict(id="miami_loop", points=np.round(p, 4).tolist(), yaw_step=0., smooth=.8, duration=60, speed_limit=limit, surface="dry", mood="brisk", seed=305,
                stops=[dict(s=STOP, hold=HOLD)], joints=[MOUTH, EXIT, BR0, 550, 595, 640, BR1], indicators=ch)


def export(out):
    """Write loop, departure and arrival tracks. The branches follow the loop's own curve and grade while in view of the mouth, then run straight and level."""
    import track
    sf = surfaces()[0]; sp = spec(sf)
    clips, meta = track.build(sp)
    path = track.LoopPath(sp["points"], 0., 0., .8); s0, s1 = 0., float(clips["loop"]["s"][track.PRE + 2880])
    d = np.arange(0, 301, 2.0)
    def prof(sg, base, fade):
        a = path.at(base + sg * d); w = 1 - ease(fade, fade + 35, d); held = ease(0, 40, d)
        return [dict(kappa=np.c_[d, a["kappa"] * w * held].tolist(), grade=np.c_[d, a["grade"] * w * held].tolist())]
    sp["tunnel"] = dict(departure=prof(1, s0, MOUTH + 55)[0], arrival=prof(-1, s1, s1 - EXIT + 24)[0])
    clips, meta = track.build(sp)
    os.makedirs(out, exist_ok=True)
    json.dump(sp, open(os.path.join(out, "spec.json"), "w")); track.export(clips, meta, out)
    return clips, meta, sf, sp


if __name__ == "__main__":
    clips, meta, sf, sp = export(os.path.abspath(sys.argv[1]))
    import road, track
    for s in surfaces():
        print(s.seg.id, round(s.length, 2), "step", np.round(s.c.step, 3), "problems", road.validate(s))
    lp = clips["loop"]; S = lp["s"][track.PRE:track.PRE + 7201:4]; v = lp["v"][track.PRE:track.PRE + 7201:4]
    print("lap %.2f pace %.3f  s at 720 %.1f  v0 %.1f v720 %.1f  min/max %.1f %.1f" % (meta["loop_length"], meta["pace"], S[720], v[0], v[720], v.min(), v.max()))
    print("mouth frame", int((S < MOUTH).sum()), "exit frame", int((S < EXIT).sum()), "crest frame", int((S < 700).sum()), meta["mouth_from_join"], {k: c["rendered"] for k, c in meta["clips"].items()})
    print("a", lp["a"].min().round(2), lp["a"].max().round(2), "yaw deg", np.degrees([AX[3].min(), AX[3].max()]).round(1))
