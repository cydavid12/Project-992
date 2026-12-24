"""The 60 s Miami lap in numbers (no Blender): python3 Locations/miami/lap.py out_dir -> track files and spec.

s = plan distance along the car's carriageway (reference line: middle of three lanes), u = metres to the driver's right.
    0..104 low causeway   104..238 land tunnel under a planted island   238..470 causeway with palms   470..930 channel bridge, crest 700
Frame 0 lies about 6 s before the tunnel mouth, frame 720 (arrival join) about 6 s after its exit. The world repeats every lap.
"""
import json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (ROOT + "/World", ROOT + "/Motion"):
    if p not in sys.path:
        sys.path.append(p)

LAP, MOUTH, EXIT = 1060.0, 104.0, 238.0
W, Z0, SAG, RISE = 3.65, 3.2, 1.5, 7.3
BR0, BR1 = 505.0, 895.0                      # abutments
OFF2 = -19.35                                # centre of the opposing carriageway
CHANGE = ((470., 545., W, 0.), (905., 985., 0., W))   # lane changes: from s, to s, u before, u after
FRAMES, FPS = 1800, 30
LAMP = 1.5                                   # daylight tunnels run their lamps high
NORTH = 110.0                                # compass bearing of +Y: eastbound over the bay

ease = lambda a, b, x: (lambda t: t * t * t * (t * (6 * t - 15) + 10))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))


def zc(s):
    s = np.mod(s, LAP)
    hump = np.where((s > 450) & (s < 950), .5 * (1 - np.cos(2 * np.pi * (s - 450) / 500)), 0)
    return Z0 + RISE * hump - SAG * (ease(80, 160, s) - ease(182, 262, s))


def _axis():
    s = np.arange(0, LAP + .01, .5)
    turn = lambda a, b, deg: math.radians(deg) * ease(a, b, s)
    yaw = turn(96, 262, -25) + turn(330, 520, 16) + turn(700, 960, 9)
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
                patches=dict(per_km=5), bridges=[dict(type="beam", ground=-3.0, **sp(BR0, BR1))],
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
    limit = [[0, 16.5], [90, 16], [130, 15], [220, 15], [300, 17.5], [420, 21], [560, 23.5], [700, 23], [820, 22.5], [900, 20], [990, 17.5], [1060, 16.5]]
    return dict(id="miami_loop", points=np.round(p, 4).tolist(), yaw_step=0., smooth=.8, duration=60, speed_limit=limit, surface="dry", mood="flow", seed=305,
                joints=[MOUTH, EXIT, BR0, 603, 700, 798, BR1], indicators=ch)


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
