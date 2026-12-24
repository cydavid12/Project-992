"""Road tunnels: lining, portals, lamps, walkway rail, cables, fans. numpy only (no bpy). See ROAD_API.md.

Every link tunnel ends in the same shared section, and everything that repeats (rings, lamps, brackets,
reflectors, texture phase) is measured from the JOIN, so the two halves meet as one tube.
"""
import math
import numpy as np
from road import LINK, smooth, seed_of
from road_mesh import Mesh, placement

RING = 5.0
BRACKET = 2.5
KINDS = dict(                                               # default cross-sections; metres above the walkway
    concrete=dict(wall=2.6, crown=6.1, power=2.2, rough=0.0),
    tiled=dict(wall=3.3, crown=5.7, power=3.0, rough=0.0),
    rock=dict(wall=2.2, crown=6.5, power=2.0, rough=.42))
LOCATIONS = dict(                                           # lining, lamp type, portal, portal material
    tokyo=("tiled", "strip_cool", "headwall", "Concrete"), nocturne=("concrete", "strip_cool", "headwall", "Concrete"),
    norway=("rock", "strip_warm", "hood", "Concrete"), iceland=("rock", "flood_sodium", "hood", "Concrete"),
    alps=("concrete", "strip_warm", "hood", "Concrete"), amalfi=("rock", "flood_sodium", "headwall", "Stone"),
    elysium=("concrete", "strip_cool", "hood", "Concrete"), miami=("concrete", "strip_cool", "headwall", "Concrete"),
    dubai=("tiled", "strip_cool", "headwall", "Concrete"), newyork=("tiled", "strip_warm", "headwall", "Stone"))
LAMPS = dict(strip_cool=dict(pitch=8.0, rows=2, size=(.16, 1.40, .09)), strip_warm=dict(pitch=10.0, rows=2, size=(.16, 1.40, .09)),
             flood_sodium=dict(pitch=12.0, rows=2, size=(.34, .46, .20)))
N_WALL, N_ARC = 7, 40


def slug_of(name):
    n = str(name or "").lower().replace("-", "").replace("_", "").replace(" ", "")
    return next((k for k in LOCATIONS if k in n), "alps" if "swiss" in n else "")


def spec(surf, t):
    """Tunnel dict with every default filled in."""
    loc = LOCATIONS.get(slug_of(surf.seg.location), ("concrete", "strip_warm", "headwall", "Concrete"))
    kind = str(t.get("lining") or t.get("lining_name") or loc[0]).lower()
    if kind not in KINDS:
        kind = "tiled" if "til" in kind or "panel" in kind else "rock" if "rock" in kind or "shot" in kind or "stone" in kind else "concrete"
    k = KINDS[kind]
    out = dict(kind=kind, wall=k["wall"], crown=k["crown"], power=k["power"], rough=k["rough"], lamp=loc[1], portal=loc[2],
               portal_material=loc[3], lamp_scale=1.0, day_boost=1.0, fans=0.0, handrail=True, cables=True)
    if t.get("shape") == "box":
        out.update(wall=4.7, crown=5.3, power=9.0)
    alias = dict(wall_height="wall", crown_height="crown", height="crown", clear_height="crown", clear_height_m="crown")
    for a, v in t.items():
        a = alias.get(a, a)
        if a in out and a != "kind" and v is not None:
            out[a] = v
    if out["lamp"] not in LAMPS:
        out["lamp"] = loc[1]
    out["wall"] = min(out["wall"], out["crown"] - .3)
    out["role"], out["s0"], out["s1"], out["id"] = t["role"], t["s0"], t["s1"], t["id"]
    span = t["s1"] - t["s0"]
    lap = surf.seg.loop and t["s0"] <= 1e-6 and t["s1"] >= surf.length - 1e-6
    link = t["role"] != "internal"
    out["lap"] = lap
    out["join"] = surf.length if t["role"] == "link_out" else t["s0"]
    out["fit"] = (lambda x: x) if link else (lambda x: span / max(1, round(span / x)))
    return out


def places(sp, pitch, phase=.5):
    """Stations at a pitch counted from the join (links) or fitted between the mouths."""
    p = sp["fit"](pitch)
    n = int(math.ceil((sp["s1"] - sp["s0"]) / p)) + 1
    sg = -1 if sp["role"] == "link_out" else 1
    s = sp["join"] + sg * (np.arange(n) + phase) * p
    return np.sort(s[(s >= sp["s0"] - 1e-6) & (s <= sp["s1"] + (-1e-6 if sp["lap"] else 1e-6))])


# ------------------------------------------------------------------ cross-section
class Bore:
    def __init__(self, surf, sp):
        self.surf, self.sp = surf, sp

    def dims(self, s):
        """left, right wall offsets; floor z at both; wall, crown, power, link weight."""
        lat, f = self.surf.c.lerp, self.surf
        l, r = lat(f.side_t["left"]["cum"][5], s), lat(f.side_t["right"]["cum"][5], s)
        zl, zr = f.point(s, -l, patches=False)[..., 2], f.point(s, r, patches=False)[..., 2]
        k = lat(f.link, s)
        mix = lambda n, m: self.sp[n] * (1 - k) + LINK[m] * k
        return l, r, zl, zr, mix("wall", "wall_h"), mix("crown", "crown_h"), mix("power", "power"), k

    def outline(self, S, out=0.0, lo=0.0):
        """u, height (above the chord between walkways), arc length; order: right floor, crown, left floor."""
        l, r, zl, zr, wh, ch, pw, k = [np.asarray(x)[:, None] for x in self.dims(S)]
        W = (l + r) / 2
        w = np.r_[0, .02, np.linspace(.30, 1, N_WALL - 2)]
        a = np.linspace(0, np.pi, N_ARC + 1)
        c, q = np.cos(a), np.sin(a)
        x = np.sign(c) * np.abs(c) ** (2 / pw) * W
        z = wh + np.maximum(q, 0) ** (2 / pw) * (ch - wh)
        z[:, [0, -1]] = wh
        one = np.ones_like(W)
        X = np.concatenate([W * np.ones((1, len(w) - 1)), x, -W * np.ones((1, len(w) - 1))], 1)
        Z = np.concatenate([wh * w[None, :-1], z, wh * w[None, :-1][:, ::-1]], 1)
        if np.any(out):
            tx, tz = np.gradient(X, axis=1), np.gradient(Z, axis=1)
            m = np.maximum(np.hypot(tx, tz), 1e-9)
            nx, nz = tz / m, -tx / m                        # points out of the bore
            X, Z = X + nx * out, Z + nz * out
        d = np.hypot(np.diff(X, axis=1), np.diff(Z, axis=1))
        arc = np.concatenate([0 * one, np.cumsum(d, 1)], 1)
        return X + (r - l) / 2, Z, arc

    def world(self, S, U, Z):
        l, r, zl, zr = [np.asarray(x)[:, None] for x in self.dims(S)[:4]]
        x, y, _ = self.surf.plan(S[:, None], U)
        return np.stack([x, y, zl + (zr - zl) * (U + l) / (l + r) + Z], -1)

    def on_wall(self, S, side, h, off=0.0):
        """World points on the lining `h` above the walkway, `off` into the bore, plus inward normals (u, z)."""
        S = np.atleast_1d(np.asarray(S, float))
        U, Z, _ = self.outline(S)
        mid = U.shape[1] // 2
        h = np.broadcast_to(np.asarray(h, float), S.shape)
        u, z, n = np.empty(len(S)), np.empty(len(S)), np.empty((len(S), 2))
        for i in range(len(S)):
            uu, zz = (U[i, :mid + 1], Z[i, :mid + 1]) if side == "right" else (U[i, mid:][::-1], Z[i, mid:][::-1])
            u[i], z[i] = np.interp(h[i], zz, uu), h[i]
            e = .05
            t = np.array([np.interp(h[i] + e, zz, uu) - np.interp(h[i] - e, zz, uu),
                          min(h[i] + e, zz[-1]) - max(h[i] - e, 0)])
            t /= np.linalg.norm(t)
            n[i] = (-t[1], t[0]) if side == "right" else (t[1], -t[0])
        P = self.world(S, (u + n[:, 0] * off)[:, None], (z + n[:, 1] * off)[:, None])[:, 0]
        return P, n


# ------------------------------------------------------------------ periodic value noise
def _hash(i, j, seed):
    h = (i.astype(np.int64) * 374761393 + j.astype(np.int64) * 668265263 + seed * 144665) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF) / 0xFFFFFF


def noise(x, y, seed, nx=None):
    """Value noise in 0..1. nx = whole number of cells per lap in x (exact wrap)."""
    i, j = np.floor(x), np.floor(y)
    a, b = smooth(x - i), smooth(y - j)
    w = (lambda q: q % nx) if nx else (lambda q: q)
    g = lambda p, q: _hash(w(i + p), j + q, seed)
    return (g(0, 0) * (1 - a) + g(1, 0) * a) * (1 - b) + (g(0, 1) * (1 - a) + g(1, 1) * a) * b


def rock_relief(sp, S, arc, length):
    out = np.zeros(arc.shape)
    x = (S - sp["join"])[:, None]
    span = sp["s1"] - sp["s0"]
    for i, (lam, amp) in enumerate(((3.1, .40), (1.45, .35), (.82, .25))):
        n = max(1, round(span / lam)) if sp["lap"] else None
        f = n / span if n else 1 / lam
        y = arc / lam + .37 * i
        v = noise(x * f, y, 11 + i, n)
        out += amp * (1 - np.abs(2 * v - 1) if i else v)    # ridged: blasted faces rather than dunes
    return out


# ------------------------------------------------------------------ lining
def lining(surf, sp, a, b, m, lod=0):
    """Rings between stations a and b."""
    bore = Bore(surf, sp)
    a, b = max(a, sp["s0"]), min(b, sp["s1"])
    if b - a < .05:
        return
    p = sp["fit"](RING)
    J = places(sp, RING, 0.0)                               # joint stations
    J = J[(J > sp["s0"] + .1) & (J < sp["s1"] - .1)]
    step = (.42, .8, 2.5)[lod] if sp["rough"] else (1.25, 2.5, 5.0)[lod]
    n = max(1, int(math.ceil((b - a) / step)))
    S = np.linspace(a, b, n + 1)
    if lod < 2:
        S = S[[np.min(np.abs(J - s), initial=9) > .03 or s in (a, b) for s in S]]
        S = np.r_[S, [x for j in J for x in (j - .010, j - .006, j + .006, j + .010) if a < x < b]]
    S = np.unique(np.round(S, 6))
    k = bore.dims(S)[7][:, None]
    U, Z, arc = bore.outline(S)
    hgt = np.minimum(arc, arc[:, -1:] - arc)
    cx = arc - arc[:, -1:] / 2                              # measured from the crown: steady while the bore tapers
    groove = np.zeros(len(S))
    if lod < 2:
        d = np.min(np.abs(S[:, None] - J[None]), 1, initial=9)
        groove = np.where(d < .0065, .012, 0.0)
        if sp["join"] in (surf.length, 0.0) and sp["role"] != "internal":   # both halves share the joint at the join
            groove = np.where(np.abs(S - sp["join"]) < .0065, .012, groove)
    disp = groove[:, None] * (hgt > .05)
    if sp["rough"]:
        disp = disp * k + sp["rough"] * (1 - k) * rock_relief(sp, S, cx + 20, surf.length) * smooth((hgt - .02) / .5)
    if np.any(disp):
        U, Z, _ = bore.outline(S, disp)
    P = bore.world(S, U, Z)
    rv = (S - sp["join"]) / p
    mid = (S[1:] + S[:-1]) / 2
    ring = np.floor((mid - sp["join"]) / p)
    # own lining gives way to the shared one ring by ring, wall panels and vault separately
    kk = bore.dims(mid)[7]
    ncol = P.shape[1] - 1
    wall = np.array([j < N_WALL - 1 or j >= ncol - (N_WALL - 1) for j in range(ncol)])
    r0, r1 = _hash(ring, ring * 0 + 1, 5), _hash(ring, ring * 0 + 2, 5)
    share = np.where(wall[None], (kk > .06 + .8 * r0)[:, None], (kk > .06 + .8 * r1)[:, None])
    own = np.where(wall, {"tiled": "LiningTile", "rock": "LiningRock"}.get(sp["kind"], "LiningConcrete"),
                   {"rock": "LiningRock"}.get(sp["kind"], "LiningConcrete"))
    mats = np.where(share, "LiningConcrete", own[None]).astype(object)
    D = np.broadcast_to(surf.dist(S)[:, None], cx.shape)
    m.grid(P, np.stack([cx, D], -1), mats, dict(hgt=hgt, rv=np.broadcast_to(rv[:, None], cx.shape)))


def tube(surf, bore, side, h, off, r, S, mat, m, sag=0.0, pitch=BRACKET, n=8):
    """Pipe or cable that follows the wall."""
    P, _ = bore.on_wall(S, side, h, off)
    if sag:
        x = (S - bore.sp["join"]) / pitch
        P[:, 2] -= sag * 4 * (x - np.floor(x)) * (1 - (x - np.floor(x)))
    T = np.gradient(P, S, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    X = np.cross(T, [0, 0, 1.0])
    X /= np.linalg.norm(X, axis=1)[:, None]
    Y = np.cross(X, T)
    t = np.linspace(0, -2 * np.pi, n + 1)
    Q = P[:, None] + r * (np.cos(t)[None, :, None] * X[:, None] + np.sin(t)[None, :, None] * Y[:, None])
    m.grid(Q, np.stack(np.broadcast_arrays(-t[None] * r, surf.dist(S)[:, None]), -1), mat)


def _mount(surf, bore, s, side, h, off, flat=False):
    """Matrix at the wall: +Y along the road, +Z into the bore (or +X into the bore, +Z up when flat)."""
    P, n = bore.on_wall([s], side, h, off)
    t = surf.c.lerp(surf.c.t, s)
    t = t / np.linalg.norm(t)
    r = np.array([t[1], -t[0], 0]) / math.hypot(t[0], t[1])
    M = np.eye(4)
    if flat:
        x = r * (-1 if side == "right" else 1)
        z = np.cross(t, x) if side == "right" else np.cross(x, t)
        z = z if z[2] > 0 else -z
        M[:3, 0], M[:3, 2] = x, z
        M[:3, 1] = np.cross(z, x)
    else:
        z = r * n[0, 0] + np.array([0, 0, 1.0]) * n[0, 1]
        z = z - t * (z @ t)
        z /= np.linalg.norm(z)
        M[:3, 1], M[:3, 2] = t, z
        M[:3, 0] = np.cross(t, z)
    M[:3, 3] = P[0]
    return M


def layout(surf, t):
    """dict of placements (4x4 lists): lamps, reflectors, brackets, rails, fans. No signs are generated."""
    if t.get("style") == "themed":                          # own lamps, signs and fans are part of the mesh; see TUNNEL_API.md
        import tunnel_theme
        sp = tunnel_theme.plan(surf, t)
        bore, q, link = tunnel_theme.Bore(surf, sp), LAMPS["strip_cool"], sp["link"]
        lit = lambda s: False
    else:
        sp = spec(surf, t)
        bore, q = Bore(surf, sp), LAMPS[sp["lamp"]]
        link = sp["role"] != "internal"
        lit = lambda s: not link or abs(s - sp["join"]) > LINK["dark"] + 1
    out = dict(lamps=[], reflectors=[], brackets=[], rails=[], fans=[])
    S = places(sp, q["pitch"])
    if sp["day_boost"] > 1:                                 # threshold zone: twice as many fittings by the mouths
        X = places(sp, q["pitch"], 1.0)
        mouths = [] if sp["lap"] else [sp["s0"], sp["s1"]] if not link else [sp["s0"] if sp["role"] == "link_out" else sp["s1"]]
        S = np.sort(np.r_[S, [x for x in X if any(1 < abs(x - e) < 60 for e in mouths)]])
    for s in S:
        if lit(s) and min(s - sp["s0"], sp["s1"] - s) > (-1 if sp["lap"] else 1.0):
            w, c = [float(np.asarray(x)) for x in bore.dims(np.array(float(s)))[4:6]]
            for side in ("left", "right") if q["rows"] == 2 else ("right",):
                out["lamps"].append(_mount(surf, bore, s, side, w + (c - w) * .74, .20))
    for s in places(sp, LINK["reflector_pitch"]):
        out["reflectors"] += [_mount(surf, bore, s, side, .62, .012, True) for side in ("left", "right")]
    for s in places(sp, BRACKET, 0.0):
        if min(s - sp["s0"], sp["s1"] - s) < .3 and not sp["lap"] and abs(s - sp["join"]) > .01 or \
                (sp["role"] == "link_in" and abs(s - sp["join"]) < .01):
            continue                                        # the outbound half owns the bracket at the join
        if sp["cables"]:
            out["brackets"].append(_mount(surf, bore, s, "right", 2.30, 0.0, True))
        if sp["handrail"]:
            out["rails"] += [_mount(surf, bore, s, side, 1.0, 0.0, True) for side in ("left", "right")]
    if sp["fans"]:
        for s in places(sp, float(sp["fans"])):
            if (not link or abs(s - sp["join"]) > LINK["dark"] + LINK["taper"]) and min(s - sp["s0"], sp["s1"] - s) > 20:
                h = sp["wall"] + (sp["crown"] - sp["wall"]) * .97
                out["fans"] += [_mount(surf, bore, s, side, h, .62) for side in ("left", "right")]
    return out


def fixtures(surf, sp, a, b, m, lod=0):
    bore = Bore(surf, sp)
    a, b = max(a, sp["s0"]), min(b, sp["s1"])
    if b - a < .05:
        return
    J = places(sp, BRACKET, 0.0)
    pit = sp["fit"](BRACKET)
    f = np.arange(0, 1, .2 if lod == 0 else .5)
    S = np.unique(np.round(np.r_[a, b, [j + x * pit for j in np.r_[J[0] - pit, J] for x in f if a < j + x * pit < b]], 6))
    if sp["handrail"]:
        for side in ("left", "right"):
            tube(surf, bore, side, 1.0, .105, .021, S, "Steel", m, n=12)
    if sp["cables"]:
        for i, r in enumerate((.026, .019, .031, .014)):
            tube(surf, bore, "right", 2.345 + r, .07 + .068 * i, r, S, "Rubber", m, .012 + .007 * ((i * 7) % 3), pit)
        tube(surf, bore, "left", 2.45, .045, .024, S, "Steel", m)
        tube(surf, bore, "left", .22, .09, .055, S, "PipeRed", m, n=14)      # fire main


def prototypes(lamp):
    out, I = {}, np.eye(4)

    def T(x, y, z):
        M = I.copy()
        M[:3, 3] = x, y, z
        return M
    x, y, z = LAMPS[lamp]["size"]
    m = Mesh()
    m.box(T(0, 0, -.02), (x, y, z), "LampHousing", .012)
    m.box(T(0, 0, z / 2 - .012), (x - .035, y - .06, .022), "Lamp_" + lamp, .006)
    for e in (-1, 1):
        m.box(T(0, e * y * .36, -.02 - z / 2 - .05), (.05, .04, .13), "Steel", .004)
        m.box(T(0, e * (y / 2 - .018), z / 2 - .010), (x + .004, .030, .030), "LampHousing", .005)
    out["TunnelLamp_" + lamp] = m
    m = Mesh()
    m.box(T(.004, 0, 0), (.020, .13, .09), "Rubber", .004)
    m.box(T(.017, 0, 0), (.006, .11, .07), "Reflector", .002)
    out["TunnelReflector"] = m
    m = Mesh()                                              # cable arm
    m.box(T(.006, 0, .02), (.012, .06, .22), "Steel", .002)
    m.box(T(.17, 0, .022), (.34, .042, .010), "Steel", .002)
    m.box(T(.335, 0, .040), (.008, .042, .045), "Steel", .002)
    out["TunnelBracket"] = m
    m = Mesh()
    m.box(T(.005, 0, -.05), (.010, .07, .10), "Steel", .002)
    m.cylinder((.008, 0, -.055), (.105, 0, -.055), .008, .008, "Steel", 8)
    m.cylinder((.105, 0, -.060), (.105, 0, -.015), .008, .008, "Steel", 8)
    out["TunnelRailArm"] = m
    m = Mesh()                                              # jet fan
    m.cylinder((0, -1.0, 0), (0, 1.0, 0), .36, .36, "LampHousing", 40, cap=False)
    m.cylinder((0, 1.0, 0), (0, -1.0, 0), .32, .32, "Pit", 40, cap=False)
    for e in (-1, 1):
        m.cylinder((0, e * .22, 0), (0, e * .50, 0), .13, .05, "LampHousing", 24)
        m.box(T(0, e * .7, -.45), (.10, .08, .30), "Steel", .006)
        t = np.linspace(0, 2 * np.pi, 41)                   # rounded intake lip
        R = np.stack([np.stack([r * np.cos(t), np.full(41, e * q), r * np.sin(t)], -1)
                      for r, q in ((.32, .99), (.315, 1.01), (.33, 1.025), (.35, 1.025), (.365, 1.01), (.36, .99))])
        m.grid(R, np.stack(np.broadcast_arrays(t[None] * .34, np.arange(6)[:, None] * .02), -1), "LampHousing", flip=e > 0)
    for i in range(9):
        an = i * 2 * np.pi / 9
        M = placement((.22 * math.cos(an), 0, .22 * math.sin(an)), 0)
        M[:3, :3] = np.array([[math.cos(an), 0, -math.sin(an)], [0, 1, 0], [math.sin(an), 0, math.cos(an)]]) @ \
            np.array([[1, 0, 0], [0, .77, -.64], [0, .64, .77]])
        m.box(M, (.20, .014, .11), "Steel", .003)
    out["TunnelFan"] = m
    return out


# ------------------------------------------------------------------ portals
def portal(surf, sp, s, d, m):
    """Portal at mouth s. d = +1 when the open air lies at larger stations, -1 at smaller."""
    bore, mat = Bore(surf, sp), sp["portal_material"]
    if mat not in ("Concrete", "Stone"):
        mat = "Stone" if "stone" in str(mat).lower() else "Concrete"
    one = np.array([float(s)])
    U, Z, _ = bore.outline(one)
    U, Z = U[0], Z[0]
    l, r, *_ = [float(np.asarray(x)[0]) for x in bore.dims(one)]
    cu, W = (r - l) / 2, (l + r) / 2
    top = float(Z.max())
    fw = d > 0                                              # face normal along +s

    def pts(u, z, out):
        """Points on the mouth plane, moved `out` metres into the open air."""
        base = bore.world(one, np.asarray(u, float)[None], np.asarray(z, float)[None])[0]
        t = surf.c.lerp(surf.c.t, float(s))
        return base + np.r_[t[:2] / math.hypot(t[0], t[1]), 0] * d * np.asarray(out, float)[:, None]
    if sp["portal"] == "hood":
        ext, N = 5.0, 14
        thick = .42
        Ui, Zi = U.copy(), Z.copy()
        Uo, Zo, _ = bore.outline(one, thick)
        Uo, Zo = Uo[0], Zo[0]
        Zi[[0, -1]], Zo[[0, -1]] = -.6, -.6
        cut = lambda z: ext * (1 - .62 * np.clip(z / top, 0, 1) ** 1.2)
        rings = []
        c = np.cos
        prof = [(0, t) for t in np.linspace(0, 1, N)]       # inner skin, bevelled lip, outer skin
        for f, t in prof[:-1]:
            rings.append((Ui, Zi, cut(Zi) * t))
        for f, o in ((0, -.04), (.06, 0), (.94, 0), (1, -.04)):
            u, z = Ui + (Uo - Ui) * f, Zi + (Zo - Zi) * f
            rings.append((u, z, cut(Zi) + o))
        for t in np.linspace(1, 0, 6)[1:]:
            rings.append((Uo, Zo, cut(Zi) * t - .6 * (1 - t)))
        P = np.stack([pts(*q) for q in rings])
        ln = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, len(U) // 2], axis=0), axis=1))]
        arc = np.r_[0, np.cumsum(np.hypot(np.diff(U), np.diff(Z)))]
        m.grid(P, np.stack(np.broadcast_arrays(arc[None], ln[:, None]), -1), mat, flip=not fw)
        return
    side, up = 5.0, 2.0                                     # headwall reach beyond the bore
    X0, X1, Y0, Y1 = cu - W - side, cu + W + side, -1.4, top + up
    c = np.array([cu, top * .42])
    ang = np.unwrap(np.arctan2(Z - c[1], U - c[0]))
    corner = [math.atan2(Y1 - c[1], X1 - c[0]), math.atan2(Y1 - c[1], X0 - c[0])]
    ang = np.unwrap(ang)
    A = np.unique(np.r_[ang, corner])
    H = np.stack([np.interp(A, ang, U), np.interp(A, ang, Z)], -1)
    H[0, 1], H[-1, 1] = 0.0, 0.0
    collar, proud = .50, .16
    n = H - c
    n[[0, -1], 1] = 0
    n /= np.linalg.norm(n, axis=1)[:, None]
    C1 = H + n * collar
    dirs = np.stack([np.cos(A), np.sin(A)], -1)
    with np.errstate(divide="ignore"):
        tx = np.where(dirs[:, 0] > 0, (X1 - c[0]) / dirs[:, 0], (X0 - c[0]) / dirs[:, 0])
        ty = np.where(dirs[:, 1] > 1e-9, (Y1 - c[1]) / dirs[:, 1], np.inf)
    R = c + dirs * np.minimum(np.abs(tx), ty)[:, None]
    lay = [(H, 0.0), (H, proud - .03), (H + n * .03, proud), (C1 - n * .03, proud), (C1, proud - .03), (C1, .02)] + \
          [(C1 * (1 - f) + R * f, .02) for f in (.25, .5, .75, 1.0)]
    P = np.stack([pts(q[:, 0], q[:, 1], np.full(len(q), o)) for q, o in lay])
    uv = np.stack([np.stack([q[:, 0], q[:, 1] + o], -1) for q, o in lay])
    arc = np.r_[0, np.cumsum(np.hypot(*np.diff(H, axis=0).T))]
    blocks = max(1, 2 * round(arc[-1] / 1.1) + 1)           # odd number of voussoirs gives a keystone
    rv = np.broadcast_to(.5 + arc / arc[-1] * blocks, P.shape[:2])
    m.grid(P[:6], uv[:6], "Concrete" if mat == "Concrete" else "StoneDressed", dict(rv=rv[:6]), flip=not fw)
    m.grid(P[5:], uv[5:], mat, flip=not fw)
    for q in (0, -1):                                       # face below the spreading rays, down to the footing
        lo, hi = lay[-1][0][q], lay[0][0][q]
        u0, u1 = sorted((lo[0], hi[0]))
        za = lambda u: np.interp(u, *zip(*sorted(((float(x[0][q][0]), float(x[0][q][1])) for x in lay), key=lambda v: v[0])))
        uu = np.linspace(u0, u1, 8)
        V = np.stack([pts(uu, np.full(8, Y0), np.full(8, .02)), pts(uu, za(uu), np.full(8, .02))])
        m.grid(V, np.stack([np.stack([uu, np.full(8, Y0)], -1), np.stack([uu, za(uu)], -1)]), mat, flip=fw)
    # body of the wall: top and side returns, then a projecting coping
    yaw = float(surf.c.lerp(surf.c.yaw, float(s)))
    o = lambda u, z, y: pts([u], [z], [y])[0]
    bar = lambda u, z, y, w, dp, h, mm, bv: m.box(placement(o(u, z, y), yaw), (w, dp, h), mm, bv)
    for e, u in ((-1, X0), (1, X1)):
        bar(u + e * .24, (Y0 + Y1) / 2, -.42, .50, 1.0, Y1 - Y0, mat, .03)
    bar(cu, Y1 - .15, -.48, X1 - X0, .98, .30, mat, .0)
    nb = max(1, round((X1 - X0 + 1.2) / 1.5))
    w = (X1 - X0 + 1.2) / nb
    for i in range(nb):
        bar(X0 - .6 + w * (i + .5), Y1 + .12, -.36, w - .008, 1.26, .26, "Concrete" if mat == "Concrete" else "StoneDressed", .03)


def tunnel_chunk(surf, t, a, b, lod=0):
    """Mesh for the part of tunnel t between stations a and b (portals included when a mouth lies there)."""
    if t.get("style") == "themed":
        import tunnel_theme
        return tunnel_theme.chunk(surf, t, a, b, lod)
    sp, m = spec(surf, t), Mesh()
    lining(surf, sp, a, b, m, lod)
    fixtures(surf, sp, a, b, m, lod)
    if not sp["lap"]:
        if sp["role"] != "link_in" and a <= sp["s0"] < b and sp["s0"] > .5:
            portal(surf, sp, sp["s0"], -1, m)
        if sp["role"] != "link_out" and a < sp["s1"] <= b and sp["s1"] < surf.length - .5:
            portal(surf, sp, sp["s1"], 1, m)
    return m
