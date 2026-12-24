"""The 60 s Dubai lap in numbers (no Blender): python3 Locations/dubai/layout.py [out_dir]

Station q runs 0..LAP along the middle of the driver's carriageway; the world repeats every LAP metres by the vector STEP.
Heading +Y is compass 225 (south-west, away from the old centre), so the winter sun sets ahead and slightly right.
  0..285 corridor | 285..425 ramp down under two flyovers | 425..600 tunnel, bending right | 600..755 ramp up, bending left
  755..1200 corridor with the metro station. Loop frame 0 is at q = START, frame 720 at about q = 780.
u is the lateral offset, + to the driver's right.
"""
import json, os, sys
import numpy as np

LAP, START, FRAMES, FPS = 1200., 300., 1800, 30
MOUTH, EXIT, DEPTH = 425., 600., 7.0
LANE, LANES = 3.65, 5
HALF = LANE * LANES / 2                     # 9.125: lane edge
EGO_U = LANE                                # fourth lane of five
OPP = -23.05                                # middle of the opposing carriageway
WALL_R, WALL_L = 13.0, OPP - 13.0           # faces of the ramp retaining walls
RAIL_U, RAIL_Z = -48.0, 10.6                # elevated line: middle of the deck, rail height
NORTH = 225.
WHEN, WEATHER = "2026-12-24T17:22", "haze"

smooth = lambda x: (lambda t: t * t * (3 - 2 * t))(np.clip(x, 0, 1))
_DS = .5
_q = np.arange(0, LAP + _DS / 2, _DS)


def _bump(q, a, b, e):
    return smooth((q - a) / e) * smooth((b - q) / e)


def _curve():
    r, l = _bump(_q, 412., 610., 45.), _bump(_q, 618., 772., 45.)
    ang = .335                              # radians turned inside the tunnel and back outside it
    k = -r * ang / r.sum() / _DS + l * ang / l.sum() / _DS
    yaw = np.concatenate([[0], np.cumsum((k[1:] + k[:-1]) / 2) * _DS])
    yaw -= yaw[-1] * _q / LAP
    dx, dy = -np.sin(yaw), np.cos(yaw)
    x = np.concatenate([[0], np.cumsum((dx[1:] + dx[:-1]) / 2) * _DS])
    y = np.concatenate([[0], np.cumsum((dy[1:] + dy[:-1]) / 2) * _DS])
    i = int(START / _DS)
    return x - x[i], y - y[i], yaw, k


_x, _y, _yaw, _k = _curve()
STEP = np.array([_x[-1] - _x[0], _y[-1] - _y[0], 0.])


def z_at(q):
    q = np.asarray(q, float) % LAP
    return -DEPTH * smooth((q - 285) / 170) * (1 - smooth((q - 585) / 170))


def at(q, u=0., z=None):
    """World point(s) at station q, offset u. z None: height of the road; a number: that height above the ground."""
    q, u = np.broadcast_arrays(np.asarray(q, float), np.asarray(u, float))
    n = np.floor(q / LAP); r = q - n * LAP
    a = np.interp(r, _q, _yaw)
    x = np.interp(r, _q, _x) + n * STEP[0] + u * np.cos(a)
    y = np.interp(r, _q, _y) + n * STEP[1] + u * np.sin(a)
    h = z_at(r) if z is None else np.broadcast_to(np.asarray(z, float), q.shape)
    return np.stack([x, y, h], -1)


def yaw(q):
    return np.interp(np.asarray(q, float) % LAP, _q, _yaw)


def spec():
    n = 240
    q = START + np.arange(n + 1) * LAP / n
    dep = START + np.arange(0, 301, 2.)      # the departure keeps this ramp, then runs level and straightens for the join
    g = np.where(dep < 455, -np.gradient(DEPTH * smooth((dep - 285) / 170), dep), 0.)
    g0 = -np.gradient(DEPTH * smooth((_q - 285) / 170), _q)
    blend = 1 - smooth((dep - START) / 40)   # Motion fades the loop's own grade out over 40 m; add only the rest
    g = g - np.interp(np.minimum(dep, START + 40), _q, g0) * blend
    k = np.interp(dep, _q, _k) * (1 - smooth((dep - 455) / 25))
    d = np.arange(0, 301, 2.)                # arrival, measured back from frame 720: level, then down into the service bore
    return dict(id="dubai_loop", points=at(q, EGO_U).round(5).tolist(), yaw_step=0., smooth=.8, duration=FRAMES / FPS, speed_limit=22., surface="dry",
                mood="flow", seed=971, stops=[], indicators=[],
                tunnel=dict(departure=dict(grade=np.column_stack([dep - START, g]).round(6).tolist(), kappa=np.column_stack([dep - START, k]).round(7).tolist())))


def segment(which, clip="loop"):
    """World/road.py segment of one carriageway."""
    q = np.arange(0, LAP + 1, 20.)
    ego = which == "ego"
    lanes = [dict(id=f"{'R' if ego else 'L'}{i + 1}", width=LANE, dir=1 if ego else -1, use=u) for i, u in enumerate((.55, .8, .9, .95, .75) if ego else (.75, .95, .9, .8, .55))]
    out, inn = dict(gutter=0, kerb="none", verge=.5), dict(gutter=0, kerb="none", verge=.2)
    return dict(id="dxb_" + which, control_points=at(q, 0. if ego else OPP).round(6).tolist(), traffic_side="right", loop=True, location="dubai", lanes=lanes,
                ego_lane="R4" if ego else "L1", shoulder=dict(left=1.2, right=2.8) if ego else dict(left=2.8, right=1.2), bank=0., speed_limit=27.8, surface="asphalt_worn",
                marking_style="uae", edges=dict(left=inn if ego else out, right=out if ego else inn), studs=True, drain_spacing=0, roughness=.7, seed=11 if ego else 12,
                patches=dict(per_km=5), barriers=[dict(type="jersey", side="left" if ego else "right", s0=0, s1=LAP, offset=.45)] if ego else [],
                tunnels=[dict(id=which + "_t", role="internal", s0=MOUTH, s1=EXIT, shape="box", portal="headwall", portal_material="Concrete", lamp="strip_cool", day_boost=2., fans=0)])


def tracks(out):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Motion"))
    import track
    clips, meta = track.build(spec())
    track.export(clips, meta, out)
    return clips, meta, track


if __name__ == "__main__":
    import tempfile
    c, m, track = tracks(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp())
    P, lp = track.PRE, c["loop"]
    i = lambda f: P + 4 * f
    print("lap %.2f  STEP %s  v0/720 %.1f %.1f  q720 %.1f  mouth_from_join %s" % (m["loop_length"], STEP.round(1), lp["v"][i(0)], lp["v"][i(720)], START + lp["s"][i(720)], m.get("mouth_from_join")))
    print("yaw max %.3f  lateral g max %.2f m/s2" % (abs(_yaw).max(), abs(lp["v"] ** 2 * np.interp((lp["s"] + START) % LAP, _q, _k)).max()))
    for n in ("departure", "arrival"):
        d = c[n]; print(n, [tuple(np.round([d["x"][i(f)], d["y"][i(f)], d["z"][i(f)], d["yaw"][i(f)]], 2)) for f in (0, 90, 180, 270, 359)])
    print("loop", [tuple(np.round([lp["x"][i(f)], lp["y"][i(f)], lp["z"][i(f)], lp["yaw"][i(f)]], 2)) for f in (0, 90, 180, 360, 540, 720)])
    cam = at(START - 6, EGO_U) + [0, 0, 1.4]          # is the far end of the tunnel hidden at frame 0?
    ex = at(EXIT, np.linspace(-11, 12, 47)); hid = 0
    for p in ex:
        for h in (.2, 2.5, 5.):
            t = np.linspace(.02, .99, 300)[:, None]; w = cam + (p + [0, 0, h] - cam) * t
            qs = np.arange(MOUTH, EXIT, 1.); L, R = at(qs, -11.5), at(qs, 12.)
            yl, yr = np.interp(w[:, 1], L[:, 1], L[:, 0]), np.interp(w[:, 1], R[:, 1], R[:, 0]); ins = w[:, 1] > at(MOUTH)[1]
            hid += bool((ins & ((w[:, 0] < yl) | (w[:, 0] > yr) | (w[:, 2] > np.interp(w[:, 1], at(qs)[:, 1], at(qs)[:, 2]) + 5.9))).any())
    print("tunnel exit samples hidden from frame 0: %d of %d" % (hid, len(ex) * 3))
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "World"))
    import road
    for w in ("ego", "opp"):
        s = road.Surface(road.Segment(segment(w))); print(w, round(s.length, 2), road.validate(s)[:4], [s.side(k, 100.) for k in ("left", "right")][1])
