"""Swiss Alps loop: route, landform and layout. Pure numpy, no Blender. +Y north, +X east, road level near z = 0.
One closed circuit in a world that stands still: west leg above the reservoir, spur tunnel, wide uphill bend, upper leg, wide bend down."""
import json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
for _p in ("World", "Motion"):
    if os.path.join(ROOT, _p) not in sys.path: sys.path.append(os.path.join(ROOT, _p))

LANE, LAKE_Z = 3.2, -36.0
MOUTH = 92.0                 # loop tunnel, stations on the road centreline
EXIT = 204.0
CLIMB = 15.0
WHEN, WEATHER, SEED = "2027-03-28T09:06", "clear", 7


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def _shape(p, ds=0.5):
    """Integrates turns given as (start, length, angle); each turn has eased ends. Right turns are negative."""
    L1, a2, L2, w, L = p
    M = MOUTH + 28                                              # the bore runs straight for 40 m, so its lamps line up from outside
    turns = [(M + 12, 208, -math.pi - .22), (M + 240 + L1 * .1, 80, .30 + w), (M + 336 + L1, 62, -.30), (M + 402 + L1, 210 + L2, a2)]
    s = np.arange(0, L + ds / 2, ds); k = np.zeros_like(s)
    for a, n, ang in turns:
        e = min(34.0, n / 2.2); q = smooth(a, a + e, s) * smooth(a + n, a + n - e, s); k += ang * q / max(q.sum() * ds, 1e-9)
    yaw = np.concatenate([[0], np.cumsum((k[1:] + k[:-1]) / 2)]) * ds; h = (yaw[1:] + yaw[:-1]) / 2
    return s, np.concatenate([[0], np.cumsum(-np.sin(h))]) * ds, np.concatenate([[0], np.cumsum(np.cos(h))]) * ds, yaw, k


def solve():
    from scipy.optimize import least_squares
    f = lambda p: (lambda r: [r[1][-1], r[2][-1], (r[3][-1] + 2 * math.pi) * 200, (p[2] - 15) * .02, (p[3]) * 3, (p[4] - 758) * .3])(_shape(p))
    r = least_squares(f, [-50, -math.pi, 0, 0, 764], diff_step=1e-3); return r.x


# solved once by solve(); scipy is not in Blender's Python
_P = None
_PFILE = os.path.join(HERE, "loop_shape.json")


def centreline(step=12.0):
    """Control points of the road centreline, closed (last = first)."""
    p = json.load(open(_PFILE))["p"]; s, x, y, yaw, _ = _shape(p, 0.25); L = s[-1]
    x, y = x - s / L * x[-1], y - s / L * y[-1]
    z = CLIMB * (smooth(178, 428, s) - smooth(L - 312, L - 92, s))
    n = int(round(L / step)); q = np.linspace(0, L, n + 1); return np.stack([np.interp(q, s, k) for k in (x, y, z)], 1)


def segment(clip="loop"):
    pts = centreline()
    d = dict(id="alps-loop", location="swiss-alps", loop=True, control_points=pts.tolist(), traffic_side="right",
             lanes=[dict(id="L1", width=LANE, dir=-1, use=.7), dict(id="R1", width=LANE, dir=1, use=.8)], ego_lane="R1",
             shoulder=dict(left=.45, right=.45), bank="auto", speed_limit=18.5, surface="asphalt_worn", marking_style="ch",
             edges=dict(left=dict(kerb="none", verge=1.2), right=dict(kerb="none", verge=1.2)),
             patches=dict(per_km=7), posts=dict(type="snow_pole", spacing=26), seed=992,
             tunnels=[dict(id="spur", role="internal", s0=MOUTH, s1=EXIT, portal="headwall", style="themed")])
    return d


def surface():
    import road
    return road.Surface(road.Segment(segment()))


def spec(surf):
    """Motion spec on the centre of the right lane."""
    n = int(surf.length / 5); s = np.linspace(0, surf.length, n + 1); u = surf.lane_center("R1", s)
    p = np.array([surf.point(a % surf.length, float(b)) for a, b in zip(s, np.broadcast_to(u, s.shape))]); p[-1] = p[0]
    return dict(id="swiss-alps", points=p.tolist(), duration=60, speed_limit=18.5, surface="dry", mood="brisk", seed=992, smooth=.8, roughness=1.1)


# ---------------------------------------------------------------- landform
def field(cell=24.0, half=6000.0):
    """Eroded mountains around a hand-shaped shelf: reservoir to the west, open saddle to the east (morning sun), spur over the tunnel."""
    import terrain as T
    c = centreline(); mid = (c[:, 0].min() + c[:, 0].max()) / 2, (c[:, 1].min() + c[:, 1].max()) / 2
    axis = [[900, -5600], [500, -3300], [-60, -1900], [-430, -900], [-500, 0], [-420, 900], [-120, 1800], [250, 3300], [200, 5600]]
    f = T.mountains(size=(2 * half, 2 * half), center=(-300, 300), relief=1650, base=-75, axis=axis, axis_width=420, glacial=.75, strata=.35, seed=23, cell=cell)
    ny, nx = f.z.shape; X, Y = np.meshgrid(f.x0 + np.arange(nx) * f.cell, f.y0 + np.arange(ny) * f.cell)
    lx = np.interp(Y, [-3000, -1900, -1000, -400, 400, 1000, 1800, 3000], [200, -40, -390, -510, -500, -390, -110, 180])     # middle of the lake     # middle of the lake
    e = X - lx; w = smooth(300, 1500, -e) * 520 + smooth(900, 2600, e) * 420
    from terrain_core import fbm
    ends = smooth(1700, 3600, np.abs(Y - 100)); rg = fbm(X / 2300 + .22 * fbm(X / 1100, Y / 1100, 3, seed=5), Y / 2300, 6, .44, seed=44, ridged=True); inner = smooth(1700, 500, np.abs(e))
    z = f.z * (1 + .35 * smooth(500, 2500, np.abs(e))) + w + ends * (inner * (180 + 900 * rg) + 380)
    # saddle to the east: lower the hills in the sun's direction
    az = np.arctan2(X - mid[0], Y - mid[1]); R = np.hypot(X - mid[0], Y - mid[1])
    sun = np.exp(-((np.degrees(az) - 106) / 44) ** 2); cap = 25 + .115 * R
    z = np.where(z > cap, z - (z - cap) * .93 * sun, z)
    # shelf

    bench = np.interp(e, [0, 200, 345, 420, 480, 525, 640, 760, 950, 1400], [-88, -72, LAKE_Z + 1, -19, -7, -1, 8, 17, 27, 70])
    w = smooth(1500, 600, np.abs(X - 40)) * smooth(2000, 900, np.abs(Y - mid[1])) * smooth(-60, 160, e)
    z = z * (1 - w) + bench * w
    # keep the basin open and deep enough for the lake
    b = smooth(345, 250, e) * smooth(-520, -400, e) * smooth(2500, 1700, np.abs(Y - 200)); z = z * (1 - b) + np.minimum(z, -80) * b
    for yd in (2350, -2350):                                    # valley steps that hold the water
        dam = smooth(260, 90, np.abs(Y - yd)) * smooth(900, 500, np.abs(e)); z = np.maximum(z, -20 * dam - 400 * (1 - dam) + 30 * dam * rg)
    # spur over the tunnel, running from the slope above down to the lake
    t = np.array([tunnel_mid()[0], tunnel_mid()[1]]); d = np.array([.93, .37]); q = (X - t[0]) * -d[1] + (Y - t[1]) * d[0]; a = (X - t[0]) * d[0] + (Y - t[1]) * d[1]
    z = z + (27 + .03 * np.clip(a, 0, 400)) * np.exp(-(q / 34) ** 2) * smooth(-130, -10, a) * smooth(330, 120, a)
    # both mouths of the spur tunnel are cut into a snow slope that begins some 30 m before them
    c = centreline(2.0); st = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(c[:, :2], axis=0).T))])
    for sm in (MOUTH + 20, EXIT - 20):
        px, py = np.interp(sm, st, c[:, 0]), np.interp(sm, st, c[:, 1]); z = z + 27 * np.exp(-((X - px) ** 2 + (Y - py) ** 2) / (2 * 26.0 ** 2))
    # hill over the bore of the arrival clip: mouth and heading of Motion's arrival lead, stored by `python3 place.py --solve`
    am = json.load(open(_PFILE)).get("arrival_mouth")
    if am:
        mx, my, nx_, ny_ = am; a = (X - mx) * nx_ + (Y - my) * ny_; q = (X - mx) * ny_ - (Y - my) * nx_
        z = z + 30 * np.exp(-(q / 30) ** 2) * smooth(-28, 14, a) * smooth(260, 170, a)
    f.z = z; return f


def tunnel_mid():
    c = centreline(); s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(c[:, :2], axis=0).T))]); m = (MOUTH + EXIT) / 2
    return np.array([np.interp(m, s, c[:, k]) for k in range(3)])


def land(surf, quality="final", extra=None):
    import terrain as T
    g = T.Terrain(field(), style="alpine", seed=23); g.fit_to_route(surf, 90); g.carve_surface(surf)
    if extra is not None: g.carve_surface(extra)
    g.add_snow(depth=1.0, line=-1200, band=300, wind_deg=20); return g


if __name__ == "__main__":
    if "--solve" in sys.argv:
        p = solve(); json.dump(dict(about="solution of place.solve(): bend lengths that close the circuit", p=[round(float(q), 9) for q in p]), open(_PFILE, "w")); print(p)
        import track
        clips, meta = track.build(spec(surface()), HERE); b = np.array(meta["branches"]["arrival"])[:, :2]; m = b[len(b) // 2]; n = b[0] - b[4]; n /= np.linalg.norm(n)
        d = json.load(open(_PFILE)); d["arrival_mouth"] = [round(float(v), 3) for v in (*m, *n)]; json.dump(d, open(_PFILE, "w")); print("arrival mouth", d["arrival_mouth"])
    import road
    s = surface(); print("length", s.length, road.validate(s)); f = os.path.join(sys.argv[-1], "spec.json"); json.dump(spec(s), open(f, "w"))
    c = centreline(); print("x", c[:, 0].min(), c[:, 0].max(), "y", c[:, 1].min(), c[:, 1].max(), "min R", 1 / np.abs(s.frame(np.arange(0, s.length, 2.))["kappa"]).max())
