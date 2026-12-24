"""New York alignment, signals and motion plan. Pure numpy, deterministic, no bpy.

Local frame: metres, +X = grid east, +Y = grid north (true bearing 29 deg), Z up, river surface z = 0.
The reference line of every segment is the EGO LANE CENTRE, so joins never need a lateral offset.
Horizontal: PI corners with clothoid-arc-clothoid fillets. Vertical: PVI grades with parabolic curves.
"""
import math
import numpy as np

G = 9.80665
MPH = 0.44704
CYCLE, GREEN, YELLOW, ALLRED = 90.0, 54.0, 3.0, 2.0
CROSS_GREEN = CYCLE - GREEN - 2 * (YELLOW + ALLRED)          # 26 s
START, LAND, END = 19 * 3600 + 720.0, 20 * 3600.0, 21 * 3600 + 2160.0
BLOCK, STREET_HALF = 80.0, 5.2
STOP_SETBACK = 15.1            # node centre -> ego rear axle when stopped (nose 1.2 m behind the line)
HERO_NODE = 19                 # y = 1560, the 20:00 red light
RED_AT_HERO = LAND - 10.0      # avenue red begins 19:59:50
REACT = 1.2                    # green to first movement


def node_y(k):
    return 40.0 + BLOCK * k


# corners: (x, y, radius, clothoid length); vertical: (station, z, curve length), negative station = from end
SEGMENTS = {
    "ny-a0-entry-tunnel": dict(d="A", v=40, start=(3020, -1500), end=(2900, -500),
        pis=[(3020, -1180, 500, 60), (2900, -860, 500, 60)], z0=-10.0, g0=0.0, z1=2.0, g1=0.015),
    "ny-a1-river-approach": dict(d="A", v=40, start=(2900, -500), end=(1950, -90),
        pis=[(2900, -90, 220, 70)], z0=2.0, g0=0.015, z1=24.4, g1=0.03),
    "ny-a2-cable-bridge": dict(d="A", v=35, start=(1950, -90), end=(600, -90), pis=[],
        pvis=[(0, 24.4, 0), (720, 46.0, 640), (1350, 23.32, 0)]),
    "ny-a3-bridge-descent": dict(d="A", v=30, start=(600, -90), end=(0, 0), pis=[(0, -90, 75, 24)],
        z0=23.32, g0=-0.036, z1=8.0, g1=0.0),
    "ny-b1-avenue-south": dict(d="B", v=25, start=(0, 0), end=(0, 1040), pis=[],
        pvis=[(0, 8, 0), (100, 8, 80), (900, 12, 80), (1040, 12, 0)]),
    "ny-b2-theater": dict(d="B", v=25, start=(0, 1040), end=(0, 2000), pis=[],
        pvis=[(0, 12, 0), (960, 12, 0)]),
    "ny-bx-warehouse": dict(d="B-alternate", v=25, start=(0, 1040), end=(0, 2000),
        pis=[(0, 1080, 320, 12), (6.55, 1155, 320, 12), (6.55, 1240, 12.5, 4), (260, 1240, 14, 4),
             (260, 1800, 14, 4), (6.55, 1800, 12.5, 4), (6.55, 1885, 320, 12), (0, 1960, 320, 12)],
        pvis=[(0, 12, 0), (225, 12, 30), (520, 9.2, 60), (880, 9.2, 60), (1175, 12, 30), (-1, 12, 0)]),
    "ny-b3-avenue-north": dict(d="B", v=25, start=(0, 2000), end=(0, 2880), pis=[],
        pvis=[(0, 12, 0), (80, 12, 60), (430, 14.5, 120), (780, 11, 60), (880, 11, 0)]),
    "ny-c1-riverside-ramp": dict(d="C", v=40, start=(0, 2880), end=(760, 2700),
        pis=[(0, 3160, 160, 50), (760, 3160, 170, 50)],
        pvis=[(0, 11, 0), (70, 11, 60), (420, 16, 180), (950, 4, 120), (-1, 4, 0)]),
    "ny-c2-departure-tunnel": dict(d="C", v=40, start=(760, 2700), end=(-620, 2150),
        pis=[(760, 2640, 420, 40), (746, 2510, 420, 40), (746, 2150, 180, 60)],
        pvis=[(0, 4, 0), (170, 4, 100), (570, -15, 140), (-1, -15, 0)]),
    "ny-r1-riverside-south": dict(d="C", v=40, start=(760, 2700), end=(760, -200),
        pis=[(760, 2060, 600, 70), (690, 1660, 600, 70), (690, 1060, 600, 70), (760, 660, 600, 70)],
        pvis=[(0, 4, 0), (620, 4, 120), (900, 7, 160), (1200, 4, 120), (-1, 4, 0)]),
    "ny-r2-downtown-link": dict(d="C", v=30, start=(760, -200), end=(0, 0),
        pis=[(760, -420, 60, 24), (0, -420, 30, 12)],
        pvis=[(0, 4, 0), (180, 4, 60), (700, 8, 80), (-1, 8, 0)]),
    "ny-r3-river-tunnel": dict(d="C", v=40, start=(760, -200), end=(2900, -500),
        pis=[(760, -820, 200, 60), (2900, -820, 200, 60)],
        pvis=[(0, 4, 0), (110, 4, 100), (650, -20, 160), ("solve", 0.015, 160), (-1, 2, 0)]),
}
SUCC = {
    "ny-a0-entry-tunnel": ["ny-a1-river-approach"],
    "ny-a1-river-approach": ["ny-a2-cable-bridge"],
    "ny-a2-cable-bridge": ["ny-a3-bridge-descent"],
    "ny-a3-bridge-descent": ["ny-b1-avenue-south"],
    "ny-b1-avenue-south": ["ny-b2-theater", "ny-bx-warehouse"],
    "ny-b2-theater": ["ny-b3-avenue-north"],
    "ny-bx-warehouse": ["ny-b3-avenue-north"],
    "ny-b3-avenue-north": ["ny-c1-riverside-ramp"],
    "ny-c1-riverside-ramp": ["ny-r1-riverside-south", "ny-c2-departure-tunnel"],
    "ny-r1-riverside-south": ["ny-r2-downtown-link", "ny-r3-river-tunnel"],
    "ny-r2-downtown-link": ["ny-b1-avenue-south"],
    "ny-r3-river-tunnel": ["ny-a1-river-approach"],
    "ny-c2-departure-tunnel": [],
}


def _fillet(delta, R, Ls):
    """Local curve starting along +x, turning by delta. Returns s, x, y, heading, curvature, tangent length."""
    sg, a = math.copysign(1, delta), abs(delta)
    Lc = (a - Ls / R) * R
    assert Lc >= 0, "clothoids longer than the corner allows"
    L = Lc + 2 * Ls
    n = max(200, int(L / 0.1))
    s = np.linspace(0, L, n + 1)
    k = np.interp(s, [0, Ls, Ls + Lc, L], [0, 1 / R, 1 / R, 0])
    def hd(t):
        t = np.asarray(t, float)
        return np.where(t < Ls, t * t / (2 * R * Ls), np.where(t <= Ls + Lc, Ls / (2 * R) + (t - Ls) / R,
                        a - (L - t) ** 2 / (2 * R * Ls)))
    h, hm, ds = hd(s), hd((s[1:] + s[:-1]) / 2), s[1] - s[0]
    def simpson(f):
        return np.concatenate([[0], np.cumsum(ds / 6 * (f(h[:-1]) + 4 * f(hm) + f(h[1:])))])
    x, y = simpson(np.cos), simpson(np.sin)
    return s, x, sg * y, sg * h, sg * k, y[-1] / math.sin(a)


class Alignment:
    """Dense sampled alignment. Curvature is positive for LEFT turns; heading is CCW from +X."""

    def __init__(self, sid):
        c = SEGMENTS[sid]
        self.id, self.vlimit = sid, c["v"] * MPH
        pts = [np.array(c["start"], float)] + [np.array(p[:2], float) for p in c["pis"]] + [np.array(c["end"], float)]
        S, X, Y, H, K = [], [], [], [], []
        cur, st = pts[0], 0.0
        self.curves = []
        def line(a, b, st):
            d = b - a
            L = float(np.hypot(*d))
            n = max(1, int(math.ceil(L)))
            t = np.linspace(0, 1, n + 1)
            S.append(st + t * L); X.append(a[0] + t * d[0]); Y.append(a[1] + t * d[1])
            H.append(np.full(n + 1, math.atan2(d[1], d[0]))); K.append(np.zeros(n + 1))
            return st + L
        for i, p in enumerate(c["pis"]):
            u = pts[i + 1] - pts[i]; w = pts[i + 2] - pts[i + 1]
            h0 = math.atan2(u[1], u[0])
            dl = (math.atan2(w[1], w[0]) - h0 + math.pi) % (2 * math.pi) - math.pi
            s, x, y, h, k, T = _fillet(dl, p[2], p[3])
            u = u / np.hypot(*u)
            a = pts[i + 1] - u * T
            assert np.dot(a - cur, u) > -1e-6, f"{sid}: corner {i} tangents overlap"
            st = line(cur, a, st)
            co, si = math.cos(h0), math.sin(h0)
            S.append(st + s); X.append(a[0] + x * co - y * si); Y.append(a[1] + x * si + y * co)
            H.append(h0 + h); K.append(k)
            self.curves.append(dict(pi=list(p[:2]), radius_m=p[2], clothoid_m=p[3], start_s=round(st, 3),
                                    end_s=round(st + s[-1], 3), turn="left" if dl > 0 else "right"))
            st += s[-1]
            cur = np.array([X[-1][-1], Y[-1][-1]])
        st = line(cur, pts[-1], st)
        S, X, Y, H, K = map(np.concatenate, (S, X, Y, H, K))
        keep = np.concatenate([[True], np.diff(S) > 1e-9])
        self.s, self.x, self.y, self.k = S[keep], X[keep], Y[keep], K[keep]
        self.h = np.unwrap(H[keep])
        self.L = float(st)
        self._vertical(c)
        self.z = self.zf(self.s)
        self.g = (self.zf(np.minimum(self.s + .01, self.L)) - self.zf(np.maximum(self.s - .01, 0))) / (
            np.minimum(self.s + .01, self.L) - np.maximum(self.s - .01, 0))
        v2 = np.minimum(self.vlimit ** 2, 1.8 / np.maximum(abs(self.k), 1e-9))
        street = c["v"] <= 25
        # bank > 0 lowers the RIGHT edge (right turn). City streets keep crown and crossfall only.
        self.bank = np.zeros_like(self.s) if street else np.clip(-0.45 * v2 * self.k / G, -0.06, 0.06)

    def _vertical(self, c):
        L = self.L
        if "pvis" in c:
            p = [list(q) for q in c["pvis"]]
            if p[-1][0] == -1:
                p[-1][0] = L
            for i, q in enumerate(p):
                if q[0] == "solve":       # sag on a level floor, leaving at grade q[1] to hit the final elevation
                    zf = p[i - 1][1]
                    p[i] = [L - (p[-1][1] - zf) / q[1], zf, q[2]]
        else:
            z0, g0, z1, g1 = c["z0"], c["g0"], c["z1"], c["g1"]
            sp = (z1 - z0 - g1 * L) / (g0 - g1)
            assert 0 < sp < L, (self.id, "vertical solution outside segment", sp, L)
            p = [[0, z0, 0], [sp, z0 + g0 * sp, 1.6 * min(sp, L - sp, 160)], [L, z1, 0]]
        assert abs(p[-1][0] - L) < 1e-3, (self.id, p[-1][0], L)
        self.pvis = p
        for a, b in zip(p, p[1:]):
            assert b[0] - a[0] >= (a[2] + b[2]) / 2 - 1e-6, (self.id, "vertical curves overlap", a, b)

    def zf(self, s):
        s = np.asarray(s, float)
        p = self.pvis
        z = np.interp(s, [q[0] for q in p], [q[1] for q in p])
        for a, b, c in zip(p, p[1:], p[2:]):
            Lv = b[2]
            if Lv <= 0:
                continue
            A = (c[1] - b[1]) / (c[0] - b[0]) - (b[1] - a[1]) / (b[0] - a[0])
            d = np.abs(s - b[0])
            z = np.where(d < Lv / 2, z + A * (Lv / 2 - d) ** 2 / (2 * Lv), z)
        return z

    def at(self, s):
        f = lambda a: float(np.interp(s, self.s, a))
        h, g = f(self.h), f(self.g)
        n = math.hypot(1, g)
        return dict(position=[f(self.x), f(self.y), f(self.z)],
                    tangent=[math.cos(h) / n, math.sin(h) / n, g / n], heading=h, grade=g,
                    curvature=f(self.k), bank=f(self.bank))


def alignments():
    return {k: Alignment(k) for k in SEGMENTS}


# ---------------------------------------------------------------- motion and signals
JOINT_V = {}   # boundary speed is a property of the joint, so every branch enters and leaves identically


def joint_speed(sid, end):
    lim = SEGMENTS[sid]["v"] * MPH
    if end == "in":
        others = [k for k, v in SUCC.items() if sid in v]
        # all segments feeding this one, and all their other successors, share the speed
        fam = set(others) | {t for o in others for t in SUCC[o]} | {sid}
    else:
        fam = {sid} | set(SUCC[sid]) | {k for k, v in SUCC.items() if set(v) & set(SUCC[sid])}
    return min(lim, *(SEGMENTS[f]["v"] * MPH for f in fam))


def profile(al, stops=(), scale=1.0, a_up=1.3, a_dn=2.2, a_lat=1.7):
    """Speed profile on a 0.5 m grid. stops: [(station, dwell)]. Returns s, v, t (t includes dwells)."""
    n = int(math.ceil(al.L / 0.5))
    s = np.linspace(0, al.L, n + 1)
    k = np.abs(np.interp(s, al.s, al.k))
    v = np.minimum(al.vlimit * scale, np.sqrt(a_lat / np.maximum(k, 1e-9)))
    v[0], v[-1] = joint_speed(al.id, "in"), joint_speed(al.id, "out")
    if scale < 1:   # ease from the fixed joint speed to the reduced cruising speed
        for i, e in ((0, 1), (n, -1)):
            d = np.abs(s - s[i])
            v = np.maximum(v, np.where(d < 1e-9, v, np.minimum(np.sqrt(np.maximum(v[i] ** 2 - 2 * .5 * d, 0)),
                           np.sqrt(a_lat / np.maximum(k, 1e-9)))))
    idx = []
    for st, dw in stops:
        i = int(round(st / al.L * n)); v[i] = 0.0; idx.append((i, dw))
    ds = al.L / n
    for i in range(1, n + 1):
        v[i] = min(v[i], math.sqrt(v[i - 1] ** 2 + 2 * a_up * ds))
    for i in range(n - 1, -1, -1):
        v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * a_dn * ds))
    t = np.concatenate([[0], np.cumsum(2 * ds / np.maximum(v[1:] + v[:-1], 1e-6))])
    for i, dw in idx:
        t[i + 1:] += dw
    return s, v, t


AL = alignments()


def signal_state(node, clock, table):
    p = (clock - table[node]) % CYCLE
    ped = "walk" if p >= GREEN + YELLOW + ALLRED and p < GREEN + YELLOW + ALLRED + 7 else (
        "flashing" if GREEN + YELLOW + ALLRED + 7 <= p < GREEN + YELLOW + ALLRED + CROSS_GREEN else "dont_walk")
    if p < GREEN: a, c = "green", "red"
    elif p < GREEN + YELLOW: a, c = "yellow", "red"
    elif p < GREEN + YELLOW + ALLRED: a, c = "red", "red"
    elif p < GREEN + YELLOW + ALLRED + CROSS_GREEN: a, c = "red", "green"
    elif p < CYCLE - ALLRED: a, c = "red", "yellow"
    else: a, c = "red", "red"
    return a, c, ped, p


def build_signals():
    """green_start (mod 90 s of local clock) for the avenue phase at each node, set as a green wave through the ego plan."""
    b1, b2, b3 = AL["ny-b1-avenue-south"], AL["ny-b2-theater"], AL["ny-b3-avenue-north"]
    hero_s = node_y(HERO_NODE) - STOP_SETBACK - 1040
    s2, v2, t2 = profile(b2, [(hero_s, 0.0)])
    arrive = float(np.interp(hero_s - 1e-6, s2, t2))
    stop_clock = LAND - 5.0
    b2_in = stop_clock - arrive
    s1, _, t1 = profile(b1)
    b1_in = b2_in - t1[-1]
    green_hero = RED_AT_HERO - GREEN - YELLOW
    dwell = (green_hero + CYCLE + REACT) - stop_clock
    s2, v2, t2 = profile(b2, [(hero_s, dwell)])
    s3, _, t3 = profile(b3)
    b3_in = b2_in + t2[-1]
    tab = {}
    for k in range(36):
        y = node_y(k)
        if k == HERO_NODE:
            tab[k] = green_hero % CYCLE; continue
        if y < 1040: t = b1_in + np.interp(y - 12, s1, t1)
        elif y < 2000: t = b2_in + np.interp(y - 1052, s2, t2)
        else: t = b3_in + np.interp(y - 2012, s3, t3)
        tab[k] = float((t - (22.0 if k < HERO_NODE else 12.0)) % CYCLE)
    return tab, dict(b1_in=b1_in, b2_in=b2_in, b3_in=b3_in, hero_station=hero_s, hero_dwell=dwell, stop_clock=stop_clock)


SIGNALS, PLAN = build_signals()
PHASE_B1 = PLAN["b1_in"] % CYCLE
LINK_SIGNAL_S = None


def stops_for(sid, t_in):
    """Signal and stop-sign dwells met when entering sid at local clock t_in (seconds after midnight)."""
    al, stops = AL[sid], []
    cand = []
    if sid.startswith("ny-b") and sid != "ny-bx-warehouse":
        y0 = al.y[0]
        cand = [(node_y(k) - STOP_SETBACK - y0, k, "avenue") for k in range(36)
                if y0 < node_y(k) - STOP_SETBACK < al.y[-1]]
    elif sid == "ny-bx-warehouse":
        at = lambda x, y: float(al.s[np.argmin((al.x - x) ** 2 + (al.y - y) ** 2)])
        cand = [(at(0, node_y(13) - STOP_SETBACK), 13, "avenue"), (at(3, node_y(14) - STOP_SETBACK), 14, "avenue"),
                (at(6.55, node_y(15) - STOP_SETBACK), 15, "avenue"),
                (at(260 - 21, 1240), None, "stop"), (at(260, 1800 - 21), None, "stop"),
                (at(6.55 + 23, 1800), 22, "cross"), (at(6.55, node_y(23) - STOP_SETBACK), 23, "avenue"),
                (at(1, node_y(24) - STOP_SETBACK), 24, "avenue")]
    for st, k, kind in cand:
        s, v, t = profile(al, stops)
        i = np.searchsorted(s, st)
        ta = t_in + t[i]
        if kind == "stop":
            stops.append((st, 2.5)); continue
        def ok(clock):
            a, c, _, p = signal_state(k, clock, SIGNALS)
            return (a if kind == "avenue" else c) in ("green", "yellow")
        if not ok(ta + 0.5):
            sb, _, tb = profile(al, stops + [(st, 0.0)])
            ta = t_in + float(np.interp(st - 1e-6, sb, tb))
            tw = ta
            while not ok(tw) or signal_state(k, tw, SIGNALS)[0 if kind == "avenue" else 1] != "green":
                tw += 0.05
            stops.append((st, round(tw - ta + REACT, 2)))
    return stops
