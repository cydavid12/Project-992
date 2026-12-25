"""The ten themed link tunnels: linings, ribs, dressing, lamps, partitions. numpy only. See TUNNEL_API.md.

Everything is a function of d = distance from the JOIN, so both halves of a link are the same tunnel seen from two ends:
    d < 45/50      neutral dark section, the same for every link (vault / walls)
    45/50 .. 90/75 the NEXT place's lining, in both halves
    beyond         outbound half: the place being left; inbound half: the next place, to its mouth
"""
import math
import zlib
import numpy as np
import tunnel as tn
import tunnel_sign
from road import LINK, smooth
from road_mesh import Mesh, placement

ORDER = ("tokyo", "nocturne", "norway", "iceland", "alps", "amalfi", "elysium", "miami", "dubai", "newyork")
LEFT_HAND = ("tokyo",)
VAULT, WALL = (45.0, 90.0), (50.0, 75.0)                    # shared | next | own, measured from the join
DARK_LAMP = 46.0
#            lining on the walls / vault, section in metres above the walkway, rock relief, lamps, portal
PLACES = dict(
    tokyo=dict(wall_m="TL_TileTokyo", vault_m="TL_VaultGrey", wall=3.3, crown=5.8, power=2.7, lamp="twin_cool", portal="headwall", face="TL_VaultGrey"),
    nocturne=dict(wall_m="TL_Brick", vault_m="TL_BrickVault", wall=3.6, crown=6.4, power=2.1, lamp="cage_amber", portal="headwall", face="TL_Brick", trim="TL_VaultGrey"),
    norway=dict(wall_m="TL_Granite", vault_m="TL_Granite", wall=2.4, crown=6.4, power=2.0, relief="blasted", amp=.42, lamp="line_warm", portal="hood", face="TL_VaultGrey"),
    iceland=dict(wall_m="TL_Basalt", vault_m="TL_Basalt", wall=2.4, crown=6.4, power=2.0, relief="columns", amp=.40, lamp="sodium", portal="headwall", face="TL_Basalt", trim="TL_VaultGrey"),
    alps=dict(wall_m="TL_PalePanel", vault_m="TL_PaleVault", wall=3.0, crown=6.2, power=2.2, lamp="line_white", portal="hood", face="TL_PaleVault"),
    amalfi=dict(wall_m="TL_Limestone", vault_m="TL_Limestone", wall=2.8, crown=6.2, power=2.0, relief="rubble", amp=.05, lamp="lantern", portal="headwall", face="TL_Limestone", trim="TL_Dressed"),
    elysium=dict(wall_m="TL_CaveRock", vault_m="TL_CaveRock", wall=2.2, crown=6.6, power=2.0, relief="cave", amp=.60, lamp="uplight", portal="headwall", face="TL_CaveRock", trim="TL_CaveRock"),
    miami=dict(wall_m="TL_WhitePanel", vault_m="TL_VaultDark", wall=3.4, crown=5.8, power=3.2, lamp="strip_white", portal="headwall", face="TL_PaleVault"),
    dubai=dict(wall_m="TL_Brushed", vault_m="TL_VaultDark", wall=3.5, crown=6.0, power=2.8, lamp="arch_gold", portal="headwall", face="TL_Sand"),
    newyork=dict(wall_m="TL_TileNY", vault_m="TL_VaultSoot", wall=3.1, crown=6.0, power=2.4, lamp="twin_warm", portal="headwall", face="TL_Limestone", trim="TL_Dressed"))
#            pitch, colour (linear), watts per light, radiance of the visible lens
LAMPS = dict(
    twin_cool=dict(pitch=10.0, rgb=(.80, .92, 1.0), watts=209, lens=34), twin_warm=dict(pitch=10.0, rgb=(1.0, .78, .50), watts=198, lens=30),
    cage_amber=dict(pitch=10.0, rgb=(1.0, .60, .24), watts=264, lens=60), line_warm=dict(pitch=12.5, rgb=(1.0, .80, .56), watts=418, lens=36),
    sodium=dict(pitch=12.5, rgb=(1.0, .55, .20), watts=430, lens=60), line_white=dict(pitch=10.0, rgb=(1.0, .95, .87), watts=330, lens=34),
    lantern=dict(pitch=10.0, rgb=(1.0, .66, .32), watts=209, lens=45), uplight=dict(pitch=10.0, rgb=(.86, 1.0, .72), watts=260, lens=40),
    strip_white=dict(pitch=5.0, rgb=(.90, .97, 1.0), watts=154, lens=26), arch_gold=dict(pitch=10.0, rgb=(1.0, .80, .52), watts=154, lens=20))
SLOT = dict(length=2.7, lo=1.12, hi=2.20, depth=.55, near=62.0)   # openings in the partition of a traffic-side change


def rng(*k):
    return np.random.default_rng(zlib.crc32("|".join(map(str, k)).encode()))


def next_of(slug):
    return ORDER[(ORDER.index(slug) + 1) % 10]


def plan(surf, t):
    """Theme of a tunnel: spec of tunnel.py plus own place, next place and zone limits."""
    sp = tn.spec(surf, t)
    here = tn.slug_of(surf.seg.location) or "alps"
    to = tn.slug_of(t.get("to")) or next_of(here)
    fro = tn.slug_of(t.get("from")) or ORDER[ORDER.index(here) - 1]
    out = sp["role"] == "link_out"
    P = PLACES[here]
    for k in ("wall", "crown", "power", "portal"):
        sp[k] = t.get(k) if t.get(k) is not None else P[k]
    sp.update(here=here, near=to if out else here, dest=to if out else None, link=sp["role"] != "internal", rough=0.0, kind="concrete")
    span = sp["s1"] - sp["s0"]
    sp["zv"] = (VAULT[0], max(VAULT[0], min(VAULT[1], 5 * math.floor((span - 20) / 5)))) if sp["link"] else (-1.0, -1.0)
    sp["zw"] = (WALL[0], max(WALL[0], min(WALL[1], sp["zv"][1] - 10))) if sp["link"] else (-1.0, -1.0)
    # t["lamp_rgb"], t["lamp_pitch"]: street lighting of the place, used from the mouth inward; t["daylight"] 0..1 strengthens the first lamps
    sp.update(lamp_rgb=t.get("lamp_rgb"), lamp_pitch=t.get("lamp_pitch"), daylight=float(t.get("daylight") or 0))
    pair = {here, to if out else fro}
    sp["twin"] = t.get("twin")                              # see twin()
    sp["swap"] = ("right" if here in LEFT_HAND else "left") if sp["link"] and len(pair & set(LEFT_HAND)) == 1 else None
    return sp


def twin(surf, t, loop_surf, loop_t, sign=False):
    """Make the outer part of link tunnel t the same tunnel as a loop's own `internal` one, seen from the mouth both share (link_out: the loop tunnel's
    s0, link_in: its s1): lamps, rock, joints and fittings stand at the same distance behind the mouth. The overhead sign, which the loop does not
    have, is left out unless sign=True; the small plate before the dark section stays. Call it before building; build_link(match=...) does."""
    q = tn.spec(loop_surf, loop_t)
    t["twin"] = dict(shift=(loop_t["s0"] - t["s0"]) if t["role"] == "link_out" else (loop_t["s1"] - t["s1"]), join=q["join"], s0=q["s0"], s1=q["s1"], role="internal",
                     lap=q["lap"], fit=q["fit"], sign=bool(sign))
    if loop_t.get("lamp_pitch") and not t.get("lamp_pitch"):
        t["lamp_pitch"] = loop_t["lamp_pitch"]


def _own(sp, lo):
    """The loop tunnel to copy from distance lo outward, or None."""
    return sp["twin"] if sp.get("twin") and (sp["near"] == sp["here"] or lo >= sp["zv"][1]) else None


def _stations(sp, pitch, phase, lo):
    q = _own(sp, lo)
    return tn.places(sp, pitch, phase) if q is None else tn.places(q, pitch, phase) - q["shift"]


def dist(sp, s):
    return np.abs(np.asarray(s, float) - sp["join"]) if sp["link"] else np.full(np.shape(s), 1e3)


class Bore(tn.Bore):
    """Section that also eases from this place's dimensions to the next place's, so the last 75 m mirror each other."""

    def dims(self, s):
        l, r, zl, zr, *_, k = super().dims(s)
        sp, q = self.sp, PLACES[self.sp["near"]]
        w = smooth((dist(sp, s) - sp["zw"][1]) / 18) if sp["link"] else 1.0
        mix = lambda n, m: (sp[n] * w + q[n] * (1 - w)) * (1 - k) + LINK[m] * k
        return l, r, zl, zr, mix("wall", "wall_h"), mix("crown", "crown_h"), mix("power", "power"), k


# ------------------------------------------------------------------ rock faces: metres pushed out of the bore, 0..1
def cells(x, y, seed):
    """Voronoi: random value and tilt of the nearest cell, offset to its centre, distance to the border."""
    i, j = np.floor(x), np.floor(y)
    best, second = np.full(x.shape, 9.0), np.full(x.shape, 9.0)
    keep = [np.zeros(x.shape) for _ in range(5)]
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            ci, cj = i + a, j + b
            dx, dy = x - ci - .5 - .8 * (tn._hash(ci, cj, seed) - .5), y - cj - .5 - .8 * (tn._hash(ci, cj, seed + 1) - .5)
            q = np.hypot(dx, dy)
            near = q < best
            second = np.where(near, best, np.minimum(second, q))
            best = np.where(near, q, best)
            for n, v in enumerate((tn._hash(ci, cj, seed + 2), tn._hash(ci, cj, seed + 3) - .5, tn._hash(ci, cj, seed + 4) - .5, dx, dy)):
                keep[n] = np.where(near, v, keep[n])
    return (*keep, second - best)


def relief(kind, x, y, h):
    if kind == "blasted":                                   # flat facets at odd angles, half-round drill marks between them
        v, tx, ty, dx, dy, _ = cells(x / 1.15 + .35 * tn.noise(x / 2, y / 2, 3), y / .85, 21)
        w, sx, sy, ex, ey, _ = cells(x / .46, y / .40, 31)
        return np.clip(.08 + .50 * v + .75 * (tx * dx + ty * dy) + .20 * w + .30 * (sx * ex + sy * ey) + .22 * tn.noise(x / 3.7, y / 3.1, 5), 0, 1)
    if kind == "columns":                                   # six-sided columns on the walls, their broken ends overhead
        up = smooth((h - 2.3) / 1.1)
        lean = .10 * np.sin(x * .21) * y
        a = cells((x + lean) / .52, y / 2.6, 41)
        b = cells(x / .55, y / .55, 51)
        col = .15 + .55 * a[0] + .28 * np.clip(np.abs(a[3]) * 2, 0, 1) ** 2 + .25 * (1 - smooth(a[5] / .10))
        end = .10 + .70 * b[0] + .25 * (1 - smooth(b[5] / .10))
        return np.clip(col * (1 - up) + end * up, 0, 1.1)
    if kind == "cave":                                      # soft, water-worn hollows
        q = .8 * tn.noise(x / 4.1, y / 2.3, 61)
        return np.clip(.55 * tn.noise(x / 2.6 + q, y / 1.9, 62) + .30 * (1 - np.abs(2 * tn.noise(x / 1.1 + q, y / .8, 63) - 1))
                       + .15 * tn.noise(x / .42, y / .36, 64), 0, 1)
    v, *_, e = cells(x / .62, y / .34, 71)                   # rubble
    return .6 * v + .6 * (1 - smooth(e / .12))


def _index(rough):
    """Fractional positions along the native outline: finer where rock needs it. Returns positions and number of wall bands."""
    nw, na = (13, 66) if rough else (7, tn.N_ARC)
    wall = np.r_[0, np.linspace(1, tn.N_WALL - 1, nw)]
    e = tn.N_WALL - 1
    return np.r_[wall, np.linspace(e, e + tn.N_ARC, na + 1)[1:], (2 * e + tn.N_ARC - wall[::-1])[1:]], nw


def _take(A, f):
    if f.ndim == 2:                                         # one position per station
        i = np.minimum(f.astype(int), A.shape[1] - 2)
        return np.take_along_axis(A, i, 1) * (1 - (f - i)) + np.take_along_axis(A, i + 1, 1) * (f - i)
    i = np.minimum(f.astype(int), A.shape[1] - 2)
    return A[:, i] * (1 - (f - i)) + A[:, i + 1] * (f - i)


class Ctx:
    def __init__(self, surf, sp, a, b, m, lod=0):
        self.surf, self.sp, self.m, self.lod = surf, sp, m, lod
        self.a, self.b = max(a, sp["s0"]), min(b, sp["s1"])
        self.bore = Bore(surf, sp)
        self.rough = bool(PLACES[sp["here"]].get("relief") or PLACES[sp["near"]].get("relief"))

    # -- stations
    def at(self, pitch, phase=.5, lo=0.0, hi=1e9, edge=1.0):
        """Stations on the pitch counted from the join with lo <= d < hi, inside this chunk and `edge` clear of the mouth."""
        s, sp = _stations(self.sp, pitch, phase, lo), self.sp
        d = dist(sp, s)
        mouth = np.minimum(np.where(sp["role"] != "link_in", s - sp["s0"], 1e9), np.where(sp["role"] != "link_out", sp["s1"] - s, 1e9))
        return s[(d >= lo) & (d < hi) & (s >= max(self.a, sp["s0"])) & (s < self.b) & (mouth >= edge)]

    def run(self, lo, hi, step=.5, extra=()):
        """Dense stations of the part of this chunk with lo <= d <= hi, or None."""
        sp = self.sp
        if sp["link"]:
            q = (sp["join"] - hi, sp["join"] - lo) if sp["role"] == "link_out" else (sp["join"] + lo, sp["join"] + hi)
        else:
            q = (sp["s0"], sp["s1"])
        a, b = max(q[0], self.a), min(q[1], self.b)
        if b - a < .05:
            return None
        k = sp["join"] + np.arange(math.ceil((a - sp["join"]) / step), math.floor((b - sp["join"]) / step) + 1) * step
        return np.unique(np.round(np.r_[a, k[(k > a) & (k < b)], [x for x in extra if a < x < b], b], 5))

    # -- section
    def depth(self, S, cx, hgt, wallh):
        """Rock depth at the given points; grows over 6 m from each zone limit, zero at the floor and beside smooth linings."""
        sp, D = self.sp, np.broadcast_to(dist(self.sp, S)[:, None], cx.shape)
        x = np.broadcast_to((S - sp["join"])[:, None], cx.shape)
        out, up = np.zeros(cx.shape), smooth((hgt - wallh + .15) / .5)
        for place, near in ((sp["near"], True), (sp["here"], False)):
            P = PLACES[place]
            if not P.get("relief") or (sp["near"] == sp["here"] and not near):
                continue
            q = _own(sp, 1e9) if place == sp["here"] else None
            w = 0
            for (lo, hi), part in ((sp["zw"], 1 - up), (sp["zv"], up)):
                e = np.minimum(D - lo, hi - D) if near and sp["near"] != sp["here"] else D - (lo if near else hi)
                w = w + smooth((e - .3) / 5) * part
            # the same rock on both sides of the join: use the distance, so the halves mirror
            out = out + P["amp"] * w * relief(P["relief"], x + q["shift"] + sp["join"] - q["join"] + 900 if q else np.abs(x) + 500 if near and sp["link"] else x + 900, cx + 30, hgt)
        return out * smooth((hgt - .05) / .6)

    def section(self, S, f=None, extra=0.0):
        """U, Z, arc, hgt, cx, push for stations S at outline positions f. extra pushes further out (negative = into the bore)."""
        U, Z, arc = self.bore.outline(S)
        tx, tz = np.gradient(U, axis=1), np.gradient(Z, axis=1)
        q = np.maximum(np.hypot(tx, tz), 1e-9)
        if f is None:
            f = _index(self.rough)[0]
        U, Z, A, nx, nz = (_take(v, f) for v in (U, Z, arc, tz / q, -tx / q))
        hgt, cx = np.minimum(A, arc[:, -1:] - A), A - arc[:, -1:] / 2
        push = self.depth(S, cx, hgt, self.bore.dims(S)[4][:, None]) if self.rough else np.zeros(U.shape)
        e = push + extra
        return U + nx * e, Z + nz * e, hgt, cx, push

    def on_arc(self, s, f, off=0.0):
        """World points for paired arrays: stations s, position f (0 right foot .. .5 crown .. 1 left foot), `off` above the real rock face."""
        s, f = np.atleast_1d(np.asarray(s, float)), np.atleast_1d(np.asarray(f, float))
        g = f * (tn.N_ARC + 2 * (tn.N_WALL - 1))
        U, Z, *_ = self.section(s, g[:, None], -np.broadcast_to(off, s.shape)[:, None])
        return self.bore.world(s, U, Z)[:, 0]

    # -- parts
    def mount(self, s, side, h, off=0.0, flat=True):
        return tn._mount(self.surf, self.bore, float(s), side, h, off, flat)

    def box(self, M, xyz, size, mat, bv=.004):
        self.m.box(M @ tunnel_sign._shift(*xyz), size, mat, bv)

    def rod(self, M, a, b, r, mat, n=10, r1=None):
        w = lambda q: (M @ [*q, 1.0])[:3]
        self.m.cylinder(w(a), w(b), r, r if r1 is None else r1, mat, n)

    def tube(self, S, side, h, off, r, mat, n=10, sag=0.0, pitch=2.5):
        if S is not None and len(S) > 1:
            tn.tube(self.surf, self.bore, side, h, off, r, S, mat, self.m, sag, pitch, n)

    def sweep(self, S, side, prof, mat):
        """Closed section [(height, distance from the wall)] swept along the wall."""
        if S is None:
            return
        P = np.stack([self.bore.on_wall(S, side, h, o)[0] for h, o in prof + prof[:1]], 1)
        ln = np.r_[0, np.cumsum([math.hypot(a[0] - b[0], a[1] - b[1]) for a, b in zip(prof, prof[1:] + prof[:1])])]
        P = np.repeat(P, 2, 1)[:, 1:-1]                     # split corners: flat shading
        self.m.grid(P, np.stack(np.broadcast_arrays(np.repeat(ln, 2)[None, 1:-1], self.surf.dist(S)[:, None]), -1), mat, flip=side == "left")

    def rib(self, s, width, proud, mat, part="all", rv0=0.0):
        """Arch across the bore: `proud` into it, reaching back behind the deepest rock."""
        f, nw = _index(False)
        f = f if part == "all" else f[:nw + 1] if part == "right" else f[-nw - 1:] if part == "left" else f[nw:len(f) - nw]
        b = min(.03, proud / 2)
        prof = [(-width / 2, .7), (-width / 2, -proud + b), (-width / 2 + b, -proud), (width / 2 - b, -proud), (width / 2, -proud + b), (width / 2, .7)]
        S = np.array([s + q[0] for q in prof])
        U, Z, hgt, cx, push = self.section(S, f, np.array([[q[1]] for q in prof]))
        flat = self.section(S, f, 0.0)                       # ribs ignore the rock depth itself
        U, Z = U - (flat[0] - self._plain(S, f)[0]), Z - (flat[1] - self._plain(S, f)[1])
        Z[:, hgt[0] < .01] = -.02
        u = np.cumsum(np.r_[0, [math.hypot(a[0] - c[0], a[1] - c[1]) for a, c in zip(prof, prof[1:])]])
        P = self.bore.world(S, U, Z)
        ar = np.broadcast_to(cx, P.shape[:2])
        self.m.grid(P, np.stack([ar, np.broadcast_to(u[:, None] + s, ar.shape)], -1), mat,
                    dict(hgt=hgt, rv=ar / .42, tu=np.broadcast_to(u[:, None] + 7.3 * s, ar.shape), tv=ar + 40))

    def _plain(self, S, f):
        U, Z, _ = self.bore.outline(S)
        return _take(U, f), _take(Z, f)


class TMesh(Mesh):
    """Mesh whose vertices always carry tu, tv: texture metres along and across, counted from the join."""

    def __init__(self, zero=0.0):
        super().__init__()
        self.zero = zero

    def add(self, v, uv, faces, mat, attrs=None, normals=None):
        at = dict(attrs or {})
        uv = np.asarray(uv, float).reshape(-1, 2)
        at.setdefault("tu", uv[:, 1] - (self.zero if len(uv) > 24 else 0)), at.setdefault("tv", uv[:, 0])
        return super().add(v, uv, faces, mat, at, normals)


def _twin_from(sp):
    """Distance from the join beyond which a twinned tunnel copies the loop's."""
    return sp["zv"][1] if sp["near"] != sp["here"] else sp["zv"][0]


# ------------------------------------------------------------------ lining
def lining(c):
    sp, surf = c.sp, c.surf
    P, Q = PLACES[sp["here"]], PLACES[sp["near"]]
    J = tn.places(sp, tn.RING, 0.0)
    if sp["twin"]:
        z0 = _twin_from(sp)
        J = np.sort(np.r_[J[dist(sp, J) < z0], (lambda x: x[dist(sp, x) >= z0])(_stations(sp, tn.RING, 0.0, 1e9))])
    J = J[(J > sp["s0"] + .1) & (J < sp["s1"] - .1)]
    rough = c.rough and c.lod < 2
    step = (.21, .42, 2.5)[c.lod] if rough else (1.25, 2.5, 5.0)[c.lod]
    slots = slot_list(c)
    S = np.linspace(c.a, c.b, max(1, int(math.ceil((c.b - c.a) / step))) + 1)
    cut = [x for s0, s1 in slots for x in (s0, s1)]
    if c.lod < 2:
        S = S[[np.min(np.abs(J - s), initial=9) > .03 or s in (c.a, c.b) for s in S]]
        S = np.r_[S, [x for j in J for x in (j - .010, j - .006, j + .006, j + .010) if c.a < x < c.b]]
    if sp["twin"]:                                          # the texture shifts under the rib
        sg = -1 if sp["role"] == "link_out" else 1
        cut = cut + [sp["join"] + sg * (z + e) for z in {_twin_from(sp), sp["zw"][1] if sp["near"] != sp["here"] else sp["zw"][0]} for e in (-.01, .01)]
    S = np.unique(np.round(np.r_[S, [x for x in cut if c.a < x < c.b]], 6))
    f, nw = _index(c.rough)
    d = np.min(np.abs(S[:, None] - J[None]), 1, initial=9)
    if sp["link"]:
        d = np.minimum(d, np.abs(S - sp["join"]))
    U, Z, hgt, cx, push = c.section(S, f, 0.0)
    if c.lod < 2:                                           # ring joints, only in cast linings
        g = np.where(d < .0065, .012, 0.0)[:, None] * (hgt > .05) * (push < 1e-4)
        U, Z, hgt, cx, push = c.section(S, f, g)
    V = c.bore.world(S, U, Z)
    rv = (S - sp["join"]) / sp["fit"](tn.RING)
    mid = (S[1:] + S[:-1]) / 2
    D, n = dist(sp, mid)[:, None], len(f) - 1
    wall = np.arange(n) < nw
    wall = wall | wall[::-1]
    pick = lambda z, k: np.where(D < z[0], "TL_Shared", np.where(D < z[1], Q[k], P[k]))
    mats = np.where(wall[None], pick(sp["zw"], "wall_m"), pick(sp["zv"], "vault_m")).astype(object)
    mask = None
    if slots:
        mask = np.ones(mats.shape, bool)
        hm = (hgt[1:, 1:] + hgt[:-1, 1:] + hgt[1:, :-1] + hgt[:-1, :-1]) / 4
        cols = np.arange(n) < nw if sp["swap"] == "right" else np.arange(n) >= n - nw
        for s0, s1 in slots:
            mask &= ~((mid > s0) & (mid < s1))[:, None] | ~cols[None] | (hm < SLOT["lo"]) | (hm > SLOT["hi"])
    tu = np.broadcast_to(rv[:, None] * tn.RING, cx.shape)
    if sp["twin"]:
        q, side = sp["twin"], np.arange(len(f)) <= nw
        rw = (S + q["shift"] - q["join"]) / q["fit"](tn.RING) * tn.RING
        far = lambda z: (dist(sp, S) > z)[:, None]
        tu = np.where(np.where((side | side[::-1])[None], far(sp["zw"][1] if sp["near"] != sp["here"] else sp["zw"][0]), far(_twin_from(sp))), rw[:, None], tu)
    c.m.grid(V, np.stack([cx, np.broadcast_to(surf.dist(S)[:, None], cx.shape)], -1), mats,
             dict(hgt=hgt, rv=tu / tn.RING, tu=tu, tv=hgt, deep=push), mask=mask)


def collars(c):
    """Ribs where one lining stops and the next begins."""
    sp = c.sp
    if not sp["link"]:
        return
    sg = -1 if sp["role"] == "link_out" else 1
    here = lambda d: c.a <= sp["join"] + sg * d < c.b
    own = sp["near"] != sp["here"]
    for d, part, mat in ((sp["zv"][0], "crown", "TL_Shared"), (sp["zw"][0], "sides", "TL_Shared"),
                         (sp["zw"][1], "sides", "TL_Rib"), (sp["zv"][1], "crown", "TL_Rib")):
        if here(d) and (own or d < 60) and d > 0:
            for q in ("left", "right") if part == "sides" else (part,):
                c.rib(sp["join"] + sg * d, .46, .09, mat, q)


# ------------------------------------------------------------------ traffic-side change
def slot_list(c):
    sp = c.sp
    if not sp["swap"]:
        return []
    s = tn.places(sp, tn.RING, .5)
    d = dist(sp, s)
    mouth = np.minimum(np.where(sp["role"] != "link_in", s - sp["s0"], 1e9), np.where(sp["role"] != "link_out", sp["s1"] - s, 1e9))
    return [(x - SLOT["length"] / 2, x + SLOT["length"] / 2) for x in s[(d > SLOT["near"]) & (mouth > 4)]]


def carriageway(surf, t):
    """Lateral offset u of the middle of the separate opposing carriageway, its width, and the stations where it can be seen."""
    sp = plan(surf, t)
    if not sp["swap"]:
        return None
    sg = -1 if sp["role"] == "link_out" else 1
    a, b = sorted((sp["join"] + sg * (SLOT["near"] - 8), sp["s0"] if sg < 0 else sp["s1"]))
    side = surf.side_t[sp["swap"]]["cum"][5]
    q = 1 if sp["swap"] == "right" else -1
    return dict(side=sp["swap"], s0=float(a), s1=float(b), width=7.0, u=lambda s: q * (surf.c.lerp(side, s) + SLOT["depth"] + .6 + 3.5))


def partition(c):
    """Reveals of the openings and the other carriageway behind them. It ends before the dark section, behind solid wall."""
    q = carriageway(c.surf, dict(role=c.sp["role"], s0=c.sp["s0"], s1=c.sp["s1"], id=c.sp["id"], **c.raw))
    if q is None:
        return
    a, b = max(q["s0"], c.a), min(q["s1"], c.b)
    side = c.sp["swap"]
    for s0, s1 in slot_list(c):
        for s, w in ((s0, .10), (s1, .10)):
            if c.a <= s < c.b:
                M = c.mount(s, side, 1.66, -SLOT["depth"] / 2 + .01)
                c.box(M, (0, 0, 0), (SLOT["depth"], w, 1.36), "TL_Rib", .012)
        s = (s0 + s1) / 2
        if c.a <= s < c.b:
            for h in (SLOT["lo"] - .03, SLOT["hi"] + .05):
                c.box(c.mount(s, side, h, -SLOT["depth"] / 2 + .01), (0, 0, 0), (SLOT["depth"], s1 - s0 + .1, .14), "TL_Rib", .012)
            M = c.mount(s, side, 1.45, -.10)
            c.rod(M, (0, -SLOT["length"] / 2, 0), (0, SLOT["length"] / 2, 0), .024, "Steel")
    if b - a < .1:
        return
    S = np.linspace(a, b, max(2, int((b - a) / 5) + 1))
    sg = 1 if side == "right" else -1
    cen, z = np.abs(q["u"](S)), c.bore.dims(S)[3 if sg > 0 else 2]
    prof = [(-4.05, 0), (-3.5, 0), (-3.5, -.14), (3.5, -.14), (3.5, 0), (4.3, 0), (4.3, 3.6), (3.2, 4.7), (-3.4, 4.7), (-4.05, 4.0), (-4.05, 2.3)]
    col = ["TL_Ground", "TL_Ground", "TL_RoadFlat", "TL_Ground", "TL_Ground", "TL_WhitePanel" if c.sp["here"] != "newyork" else "TL_TileNY",
           "TL_VaultGrey", "TL_VaultGrey", "TL_VaultGrey", "TL_Shared"]
    P = np.stack([np.stack([*c.surf.plan(S, sg * (cen + u))[:2], z + h], -1) for u, h in prof], 1)
    for j, mt in enumerate(col):
        ln = math.hypot(prof[j + 1][0] - prof[j][0], prof[j + 1][1] - prof[j][1])
        tu = np.broadcast_to((S - c.sp["join"])[:, None], (len(S), 2))
        tv = np.broadcast_to([[0, ln]], (len(S), 2))
        c.m.grid(P[:, j:j + 2], np.stack([tv, tu], -1), mt, dict(tu=tu, tv=tv, hgt=tv, rv=tu / 5), flip=sg < 0)
    for s in c.at(10.0, .5, SLOT["near"] - 6):
        M = c.mount(s, side, 1.0)
        u = sg * (float(np.interp(s, S, cen)) + .3)
        x, y, _ = c.surf.plan(np.array([s]), np.array([u]))
        M[:3, 3] = [float(np.ravel(x)[0]), float(np.ravel(y)[0]), float(np.interp(s, S, z)) + 4.6]
        c.box(M, (0, 0, .02), (.22, 1.5, .10), "LampHousing", .01)
        c.box(M, (0, 0, -.035), (.17, 1.42, .015), "TL_Lens_twin_cool", 0)


# ------------------------------------------------------------------ lamps
def fixtures(sp):
    """[(lamp name, lo, hi)] in d."""
    if not sp["link"]:
        return [(PLACES[sp["here"]]["lamp"], -1, 1e9)]
    lo, hi = DARK_LAMP, sp["zv"][1]
    if sp["near"] == sp["here"]:
        return [(PLACES[sp["here"]]["lamp"], lo, 1e9)]
    return [(PLACES[sp["near"]]["lamp"], lo, hi), (PLACES[sp["here"]]["lamp"], hi, 1e9)]


def _from_mouth(sp, s):
    return s - sp["s0"] if sp["role"] == "link_out" else sp["s1"] - s if sp["role"] == "link_in" else min(s - sp["s0"], sp["s1"] - s)


def lamps(c, draw=True):
    """Draws the fittings and returns area lights: dict(M: +Z = direction of the light, size (across, along), rgb, watts, lamp)."""
    out = []
    for name, lo, hi in fixtures(c.sp):
        L, lens = LAMPS[name], "TL_Lens_" + name
        own = hi > 1e8
        pitch = float(c.sp["lamp_pitch"] or L["pitch"]) if own else L["pitch"]
        for s in c.at(pitch, .5, lo, hi):
            tw = _own(c.sp, lo)
            i = int(round(abs(s - c.sp["join"] if tw is None else s + tw["shift"] - tw["join"]) / pitch - .5))
            x = _from_mouth(c.sp, s) if own else 999.0       # metres inside the mouth
            near = 1 - float(smooth((x - 6) / 34)) if c.sp["lamp_rgb"] else 0.0
            tone = tuple(round(a * (1 - near) + b * near, 3) for a, b in zip(L["rgb"], c.sp["lamp_rgb"] or L["rgb"]))
            power = 1 + 3.0 * c.sp["daylight"] * math.exp(-x / 24)
            w, cr = [float(np.ravel(x)[0]) for x in c.bore.dims(np.array([float(s)]))[4:6]]
            both, alt = ("left", "right"), (("left", "right")[i % 2],)

            def light(M, off, size, watts=L["watts"], turn=None):
                M = M @ tunnel_sign._shift(0, 0, off)
                if turn is not None:
                    M = M @ turn
                out.append(dict(M=M, size=size, rgb=tone, watts=round(watts * power, 1), lamp=name))
            if name in ("twin_cool", "twin_warm", "sodium"):
                x, y, z = (.36, .50, .20) if name == "sodium" else (.17, 1.50, .10)
                for side in both if name != "sodium" else alt:
                    M = c.mount(s, side, w + (cr - w) * .76, .20, False)
                    if draw:
                        c.box(M, (0, 0, -.02), (x, y, z), "LampHousing", .012)
                        c.box(M, (0, 0, z / 2 - .012), (x - .035, y - .06, .022), lens, .004)
                        for e in (-1, 1):
                            c.box(M, (0, e * y * .36, -.07 - z / 2), (.05, .04, .16), "Steel", .003)
                            c.box(M, (0, e * (y / 2 - .015), z / 2 - .008), (x + .006, .03, .036), "LampHousing", .004)
                    light(M, z / 2 + .02, (x - .04, y - .06))
            elif name in ("line_warm", "line_white"):         # single row hung near the crown on a cable tray
                M = c.mount(s, "left", cr * .985, .30, False)
                M[:3, 2] = [0, 0, -1]
                M[:3, 0] = np.cross(M[:3, 1], M[:3, 2])
                if draw:
                    c.box(M, (0, 0, -.03), (.24, 1.9, .10), "LampHousing", .014)
                    c.box(M, (0, 0, .026), (.19, 1.82, .02), lens, .004)
                    for e in (-.7, .7):
                        c.rod(M, (0, e, -.05), (0, e, -.42), .010, "Steel", 6)
                light(M, .05, (.19, 1.82))
            elif name == "cage_amber":
                for side in both:
                    M = c.mount(s, side, min(3.05, w - .2), .0)
                    if draw:
                        c.box(M, (.02, 0, 0), (.05, .20, .26), "TL_Iron", .01)
                        c.rod(M, (.05, 0, .02), (.21, 0, .02), .020, "TL_Iron")
                        c.rod(M, (.21, 0, .05), (.21, 0, -.02), .075, "TL_Iron", 14)
                        c.rod(M, (.21, 0, -.02), (.21, 0, -.20), .055, lens, 14, .045)
                        c.rod(M, (.21, 0, .06), (.21, 0, .045), .03, "TL_Iron", 14, .19)
                        for a in np.arange(6) * math.pi / 3:
                            x, y = .068 * math.cos(a), .068 * math.sin(a)
                            c.rod(M, (.21 + x, y, -.02), (.21 + x * .8, y * .8, -.24), .004, "TL_Iron", 5)
                        c.rod(M, (.21, 0, -.235), (.21, 0, -.245), .058, "TL_Iron", 12)
                    N = np.eye(4)
                    N[:3, :3] = np.array([[-.94, 0, .34], [0, 1, 0], [-.34, 0, -.94]])
                    light(M @ tunnel_sign._shift(.24, 0, -.26), 0, (.16, .16), turn=N)
            elif name == "lantern":
                for side in alt:
                    M = c.mount(s, side, min(3.0, w + .1), .0)
                    if draw:
                        c.rod(M, (0, 0, .30), (.44, 0, .36), .014, "TL_Iron", 8)
                        c.rod(M, (0, 0, .02), (.30, 0, .33), .010, "TL_Iron", 8)
                        c.box(M, (.01, 0, .16), (.03, .09, .42), "TL_Iron", .008)
                        c.rod(M, (.42, 0, .36), (.42, 0, .27), .008, "TL_Iron", 6)
                        c.rod(M, (.42, 0, .29), (.42, 0, .20), .03, "TL_Iron", 6, .17)
                        c.rod(M, (.42, 0, .19), (.42, 0, -.14), .125, lens, 6, .085)
                        c.rod(M, (.42, 0, -.14), (.42, 0, -.17), .095, "TL_Iron", 6, .03)
                        for a in np.arange(6) * math.pi / 3:
                            q = np.array([-math.cos(a), math.sin(a)])
                            c.rod(M, (.42 + .134 * q[0], .134 * q[1], .20), (.42 + .092 * q[0], .092 * q[1], -.15), .007, "TL_Iron", 5)
                    N = np.eye(4)
                    N[:3, :3] = np.array([[-.90, 0, .44], [0, 1, 0], [-.44, 0, -.90]])
                    light(M @ tunnel_sign._shift(.46, 0, -.20), 0, (.22, .22), turn=N)
            elif name == "uplight":                           # low fittings that graze the rock and roots
                for side in alt:
                    M = c.mount(s, side, .10, .32)
                    if draw:
                        c.box(M, (0, 0, 0), (.16, .62, .12), "TL_Iron", .012)
                        c.box(M, (0, 0, .062), (.11, .55, .012), lens, 0)
                    N = np.eye(4)
                    N[:3, :3] = np.array([[.88, 0, .47], [0, 1, 0], [-.47, 0, .88]])
                    light(M, .09, (.12, .55), turn=N)
            elif name == "strip_white":                       # sealed tubes, 4.1 m lit and 0.9 m dark, both sides
                for side in both:
                    M = c.mount(s, side, w + .16, .12, False)
                    if draw:
                        c.box(M, (0, 0, -.03), (.15, 4.3, .06), "LampHousing", .012)
                        c.rod(M, (0, -2.05, .015), (0, 2.05, .015), .038, lens, 12)
                        for y in (-2.12, -.7, .7, 2.12):
                            c.rod(M, (0, y - .035, .015), (0, y + .035, .015), .048, "Steel", 12)
                    light(M, .07, (.09, 4.1))
            elif name == "arch_gold":                         # thin arch of light, plus its share as three lights
                f, nw = _index(False)
                f = f[nw - 1:len(f) - nw + 1]
                if draw:
                    for o, wd, mt in ((-.035, .10, "TL_Brass"), (-.047, .045, lens)):
                        S = np.array([s - wd / 2, s - wd / 2, s + wd / 2, s + wd / 2])
                        U, Z, h, cx, _ = c.section(S, f, np.array([[.02], [o], [o], [.02]]))
                        c.m.grid(c.bore.world(S, U, Z), np.stack([cx, np.broadcast_to(S[:, None], cx.shape)], -1), mt)
                M = c.mount(s, "left", cr * .985, .08, False)
                M[:3, 2] = [0, 0, -1]
                M[:3, 0] = np.cross(M[:3, 1], M[:3, 2])
                light(M, .02, (3.0, .06), 210)
                for side in both:
                    light(c.mount(s, side, w + (cr - w) * .45, .08, False), .02, (1.6, .06), 130)
    if c.sp["swap"]:                                        # lights of the other carriageway
        q = carriageway(c.surf, dict(role=c.sp["role"], s0=c.sp["s0"], s1=c.sp["s1"], id=c.sp["id"], **c.raw))
        for s in c.at(10.0, .5, SLOT["near"] - 6):
            u, sg = float(q["u"](s)), 1 if q["side"] == "right" else -1
            x, y, _ = c.surf.plan(np.array([s]), np.array([u + sg * .3]))
            z = float(np.ravel(c.bore.dims(np.array([float(s)]))[3 if sg > 0 else 2])[0]) + 4.5
            t = c.surf.c.lerp(c.surf.c.t, s)
            t = np.array([t[0], t[1], 0]) / math.hypot(t[0], t[1])
            M = np.eye(4)
            M[:3, 1], M[:3, 2] = t, [0, 0, -1]
            M[:3, 0], M[:3, 3] = np.cross(M[:3, 1], M[:3, 2]), [float(np.ravel(x)[0]), float(np.ravel(y)[0]), z]
            out.append(dict(M=M, size=(.5, 1.5), rgb=(.85, .94, 1.0), watts=260, lamp="other_side"))
    return out


# ------------------------------------------------------------------ dressing, one function per place; lo..hi in d
def d_tokyo(c, lo, hi):
    for side in ("left", "right"):
        S = c.run(lo, hi)
        c.sweep(S, side, [(2.62, .0), (2.62, .05), (2.74, .05), (2.74, .0)], "TL_BandTeal")
        for h, w in ((3.50, .34), (3.78, .24)):              # cable trays with their loads
            c.sweep(S, side, [(h, .03), (h, w), (h + .07, w), (h + .07, w - .012), (h + .012, w - .012), (h + .012, .03)], "Steel")
            for j in range(3):
                c.tube(S, side, h + .045, .08 + .075 * j, .018 + .006 * (j % 2), "Rubber", 7)
        for s in c.at(5.0, .5, lo, hi):
            c.box(c.mount(s, side, .78, .03), (0, 0, 0), (.05, .12, .09), "TL_Orange", .006)
    for s in c.at(20.0, .5, lo, hi):
        cabinet(c, s, "left", "TL_Red")
    jetfans(c, lo, hi, 40.0)


def d_nocturne(c, lo, hi):
    for s in c.at(5.0, .0, lo, hi):                          # brick piers and arches, with a riveted steel strap on every second
        c.rib(s, .60, .16, "TL_BrickRib")
        if int(round(dist(c.sp, s) / 5)) % 2 == 0:
            c.rib(s, .30, .185, "TL_Riveted", "crown")
            f = np.linspace(.17, .83, 34)
            for e in (-.11, .11):
                P0 = c._rivet(s + e, f, -.183)
                for a, b in P0:
                    c.m.cylinder(a, b, .019, .010, "TL_Riveted", 7)
    S = c.run(lo, hi)
    for side in ("left", "right"):
        c.sweep(S, side, [(3.62, .0), (3.62, .10), (3.70, .13), (3.76, .10), (3.76, .0)], "TL_BrickRib")
    for s in c.at(10.0, .25, lo, hi):                        # exhaust openings with slow fans behind bars (rotors: see rotors())
        M = c.mount(s, "left", 3.02, .0)
        ring(c, M, .50, .60, .10, "TL_Riveted")
        c.rod(M, (-.02, 0, 0), (-.03, 0, 0), .50, "TL_FanGlow", 28)
        for a in np.linspace(-.38, .38, 7):
            y = math.sqrt(.51 ** 2 - a * a)
            c.rod(M, (.085, -y, a), (.085, y, a), .008, "TL_Iron", 6)
        c.rod(M, (.075, 0, -.5), (.075, 0, .5), .012, "TL_Iron", 6)
        for a in np.arange(14) * 2 * math.pi / 14:
            q = (.55 * math.cos(a), .55 * math.sin(a))
            c.rod(M, (.10, *q), (.115, *q), .016, "TL_Riveted", 7)


def d_norway(c, lo, hi):
    for s in c.at(2.5, .5, lo, hi):                          # rock bolts with plates
        g = rng("bolt", round(float(dist(c.sp, s)) if _own(c.sp, lo) is None else 1e3, 1))
        for f in g.uniform(.20, .80, 3):
            for a, b in c._rivet(np.clip(s + g.uniform(-1, 1), c.sp["s0"] + .1, c.sp["s1"] - .1), np.array([f]), 0, .05, real=True):
                n = (b - a) / np.linalg.norm(b - a)
                c.m.cylinder(a - n * .03, a + n * .018, .085, .075, "TL_Rusty", 4)
                c.m.cylinder(a, a + n * .07, .018, .016, "TL_Rusty", 7)
    S = c.run(lo, hi)
    c.sweep(S, "left", [(0, .0), (0, .10), (.62, .07), (.66, .0)], "TL_VaultGrey")       # low cast plinth under the rock
    c.sweep(S, "right", [(0, .0), (0, .10), (.62, .07), (.66, .0)], "TL_VaultGrey")
    tray(c, S, lo, hi)
    for s in c.at(25.0, .5, lo, hi):
        cabinet(c, s, "right", "TL_Orange")


def d_iceland(c, lo, hi):
    S = c.run(lo, hi)
    c.tube(S, "left", 1.72, .34, .17, "TL_PipeClad", 18)     # insulated hot-water main on saddles
    c.tube(S, "left", 1.30, .28, .085, "TL_PipeClad", 14)
    for s in c.at(5.0, .5, lo, hi):
        M = c.mount(s, "left", 1.50, .0)
        c.box(M, (.30, 0, -.42), (.60, .10, .06), "TL_Rusty", .006)
        c.box(M, (.04, 0, -.02), (.08, .12, .86), "TL_Rusty", .006)
        c.rod(M, (.34, -.05, .22), (.34, .05, .22), .185, "Steel", 18)
        c.rod(M, (.28, -.05, -.20), (.28, .05, -.20), .098, "Steel", 14)
    for side in ("left", "right"):
        c.sweep(S, side, [(0, .0), (0, .12), (.50, .09), (.54, .0)], "TL_VaultGrey")
    for s in c.at(12.5, .0, lo, hi):
        delineator(c, s, "TL_Yellow")
    tray(c, S, lo, hi)


def d_alps(c, lo, hi):
    for s in c.at(5.0, .5, lo, hi):                          # snow markers: tall banded poles at the walkway edge
        for side in ("left", "right"):
            M = c.mount(s, side, 0.0, .0)
            x = .62
            for k in range(8):
                c.rod(M, (x, 0, .30 * k), (x, 0, .30 * (k + 1)), .026, "TL_Orange" if k % 2 else "TL_Black", 10)
            c.rod(M, (x, 0, 2.40), (x, 0, 2.44), .026, "TL_Orange", 10, .008)
            c.box(M, (x + .022, 0, 2.02), (.012, .045, .16), "Reflector", 0)
            c.box(M, (x, 0, .012), (.14, .14, .024), "Steel", .004)
    S = c.run(lo, hi)
    for side in ("left", "right"):
        c.sweep(S, side, [(3.02, .0), (3.02, .035), (3.10, .035), (3.10, .0)], "Steel")
    for s in c.at(25.0, .5, lo, hi):
        cabinet(c, s, "right", "TL_Orange")
    jetfans(c, lo, hi, 50.0)


def d_amalfi(c, lo, hi):
    for s in c.at(10.0, .0, lo, hi):
        c.rib(s, .72, .14, "TL_Dressed")
    S = c.run(lo, hi)
    for side in ("left", "right"):
        c.sweep(S, side, [(2.78, .0), (2.78, .09), (2.86, .15), (2.95, .15), (2.95, .0)], "TL_Dressed")
        c.sweep(S, side, [(0, .0), (0, .13), (.55, .11), (.60, .0)], "TL_Dressed")


def d_elysium(c, lo, hi):
    """Roots come through the crown, follow the hollows of the rock and hang free where it overhangs."""
    for s in c.at(2.5, .5, lo, hi, 2.0):
        g = rng("root", round(float(dist(c.sp, s)), 1))
        for _ in range(4):
            side = g.choice([-1, 1])
            n, f0 = 26, .5 + side * g.uniform(.0, .16)
            f1 = .5 + side * g.uniform(.26, .47)
            u = np.linspace(0, 1, n)
            wob = np.cumsum(g.normal(0, .13, n))
            ss = np.clip(s + g.uniform(-1.2, 1.2) + g.uniform(-3.4, 3.4) * u ** 1.3 + wob - wob[0], c.sp["s0"] + .1, c.sp["s1"] - .1)
            f = f0 + (f1 - f0) * u ** .9 + np.cumsum(g.normal(0, .0025, n))
            r = g.uniform(.035, .095) * (1 - .78 * u)
            P = c.on_arc(ss, np.clip(f, .03, .97), r * .45)
            pipe(c.m, P, r, "TL_Root", 9)
            for _ in range(2):                               # a branch leaves lower down
                k = int(g.integers(6, 18))
                j = np.arange(12)
                sb = np.clip(ss[k] + g.choice([-1, 1]) * .10 * j + np.cumsum(g.normal(0, .04, 12)), c.sp["s0"] + .1, c.sp["s1"] - .1)
                fb = np.clip(f[k] + side * .010 * j, .03, .97)
                rb = r[k] * .6 * (1 - j / 13)
                pipe(c.m, c.on_arc(sb, fb, rb * .45), rb, "TL_Root", 6)
        for _ in range(5):                                   # hair roots
            f = .5 + g.uniform(-.17, .17)
            p = c.on_arc([s + g.uniform(-1.2, 1.2)], [f], 0.0)[0]
            ln, j = g.uniform(.25, .95), np.linspace(0, 1, 9)
            q = p + np.c_[np.cumsum(g.normal(0, .016, 9)), np.cumsum(g.normal(0, .016, 9)), .05 - ln * j]
            pipe(c.m, q, .009 * (1 - .8 * j) + .0015, "TL_Root", 5)


def d_miami(c, lo, hi):
    S = c.run(lo, hi)
    for side in ("left", "right"):
        c.sweep(S, side, [(.88, .0), (.88, .012), (1.12, .012), (1.12, .0)], "TL_BandAqua")
        c.sweep(S, side, [(3.42, .0), (3.42, .10), (3.46, .10), (3.46, .0)], "Steel")
        for h in (3.90, 4.02):
            c.tube(S, side, h, .06, .030, "TL_PVC", 10)
        for s in c.at(2.5, .5, lo, hi):
            c.box(c.mount(s, side, 3.96, .05), (0, 0, 0), (.10, .04, .24), "Steel", .004)
        for s in c.at(20.0, .25, lo, hi):                     # sealed junction boxes
            c.box(c.mount(s, side, 3.96, .10), (0, 0, 0), (.16, .34, .30), "TL_PVC", .012)
    jetfans(c, lo, hi, 40.0)
    for s in c.at(20.0, .5, lo, hi):
        cabinet(c, s, "right", "TL_Red")


def d_dubai(c, lo, hi):
    S = c.run(lo, hi)
    for side in ("left", "right"):
        for h in (.42, 1.95, 3.44):
            c.sweep(S, side, [(h, .0), (h, .030), (h + .045, .030), (h + .045, .0)], "TL_Brass")
        for s in c.at(2.5, .0, lo, hi):                       # upright fins between the panels
            c.box(c.mount(s, side, 1.94, .045), (0, 0, 0), (.09, .030, 2.96), "TL_Brass", .004)


def d_newyork(c, lo, hi):
    S = c.run(lo, hi)
    for side, h, off, r in (("left", 5.12, .33, .29), ("right", 5.10, .28, .23)):
        c.tube(S, side, h, off, r, "TL_Riveted", 30)
        for s in c.at(2.5, .0, lo, hi):                       # flanged joints, bolts and hangers
            A, n = c.bore.on_wall([s - .035], side, h, off)
            B, _ = c.bore.on_wall([s + .035], side, h, off)
            c.m.cylinder(A[0], B[0], r + .045, r + .045, "TL_Riveted", 30)
            t = (B[0] - A[0]) / np.linalg.norm(B[0] - A[0])
            x = np.cross(t, [0, 0, 1.0])
            for a in np.arange(16) * math.pi / 8:
                o = (r + .022) * (math.cos(a) * x + np.array([0, 0, math.sin(a)]))
                c.m.cylinder(A[0] + o - t * .02, B[0] + o + t * .02, .012, .012, "TL_Rusty", 6)
            c.box(c.mount(s, side, h, off / 2 - .1), (0, 0, r * .5), (off, .05, .05), "TL_Riveted", .004)
        R = np.concatenate([[s + e for e in np.arange(.16, 2.4, .17)] for s in c.at(2.5, .0, lo, hi)] or [[]])
        R = R[(R > S[0]) & (R < S[-1])] if S is not None and len(R) else []
        if len(R):                                           # rivet rows along the seams
            A, _ = c.bore.on_wall(R, side, h, off)
            t = c.surf.c.lerp(c.surf.c.t, float(R[0]))
            x = np.cross(t / np.linalg.norm(t), [0, 0, 1.0])
            for a in (-.35, -1.25) if side == "left" else (math.pi + .35, math.pi + 1.25):
                o = math.cos(a) * x + np.array([0, 0, math.sin(a)])
                for p in A:
                    c.m.cylinder(p + o * (r - .004), p + o * (r + .012), .015, .008, "TL_Riveted", 6)
    for s in c.at(5.0, .0, lo, hi):
        c.rib(s, .16, .10, "TL_Riveted", "crown")
    for side in ("left", "right"):
        c.sweep(S, side, [(3.06, .0), (3.06, .05), (3.15, .05), (3.15, .0)], "TL_TileGreen")
    for s in c.at(25.0, .5, lo, hi):
        cabinet(c, s, "right", "TL_Red")


# ------------------------------------------------------------------ shared small parts
def pipe(m, P, r, mat, n=8):
    P, r = np.asarray(P, float), np.broadcast_to(r, len(P))
    T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1), 1e-9)[:, None]
    up = np.array([0, 0, 1.0]) if np.abs(T[:, 2]).mean() < .8 else np.array([1.0, .3, 0])
    X = np.cross(T, up)
    X /= np.maximum(np.linalg.norm(X, axis=1), 1e-9)[:, None]
    Y = np.cross(X, T)
    t = np.linspace(0, -2 * np.pi, n + 1)
    Q = P[:, None] + r[:, None, None] * (np.cos(t)[None, :, None] * X[:, None] + np.sin(t)[None, :, None] * Y[:, None])
    ln = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    tv = np.broadcast_to(-t[None] * .08, Q.shape[:2])
    tu = np.broadcast_to(ln[:, None], Q.shape[:2])
    m.grid(Q, np.stack([tv, tu], -1), mat, dict(tu=tu, tv=tv))


def _rivet(self, s, f, off, length=.014, real=False):
    """[(base, tip)] of short pins standing on the lining at station s, positions f; off < 0 = already proud of it."""
    out = []
    g = np.atleast_1d(f) * (tn.N_ARC + 2 * (tn.N_WALL - 1))
    S = np.full(1, float(s))
    for q in g:
        P = []
        for e in (off, off - length):
            if real:
                U, Z, *_ = self.section(S, np.array([q]), e)
            else:
                U, Z = self._plain(S, np.array([q]))
                U2, Z2 = self._plain(S, np.array([min(q + .02, tn.N_ARC + 2 * tn.N_WALL - 2.01)]))
                t = np.array([U2 - U, Z2 - Z])[:, 0, 0]
                t /= max(np.hypot(*t), 1e-9)
                U, Z = U + t[1] * e, Z - t[0] * e
            P.append(self.bore.world(S, U, Z)[0, 0])
        out.append((P[0], P[1]))
    return out


Ctx._rivet = _rivet


def ring(c, M, r0, r1, depth, mat, n=28):
    t = np.linspace(0, 2 * np.pi, n + 1)
    prof = [(-.05, r0), (depth, r0), (depth, r1), (-.05, r1)]
    P = np.stack([np.stack([np.full(n + 1, x), r * np.cos(t), r * np.sin(t)], -1) for x, r in prof]) @ M[:3, :3].T + M[:3, 3]
    c.m.grid(P, np.stack(np.broadcast_arrays(t[None] * r1, np.arange(4)[:, None] * .1), -1), mat)


def cabinet(c, s, side, mat):
    """Emergency cabinet with a small lit green panel above it."""
    M = c.mount(s, side, 1.55, .09)
    c.box(M, (0, 0, 0), (.18, .60, .78), mat, .012)
    c.box(M, (.092, 0, .10), (.006, .48, .44), "TL_Black", .002)
    c.box(M, (.097, .22, -.24), (.02, .03, .12), "Steel", .004)
    c.box(M, (.0, 0, .56), (.12, .44, .18), "LampHousing", .008)
    c.box(M, (.062, 0, .56), (.006, .40, .14), "TL_GlowGreen", 0)


def tray(c, S, lo, hi):
    """Cable ladder hung from the rock at the haunch."""
    c.sweep(S, "right", [(4.30, .20), (4.30, .54), (4.37, .54), (4.37, .53), (4.31, .53), (4.31, .21), (4.37, .21), (4.37, .20)], "Steel")
    for j, r in enumerate((.026, .034, .020)):
        c.tube(S, "right", 4.35, .27 + .09 * j, r, "Rubber", 8, .012)
    for s in c.at(2.5, .5, lo, hi):
        c.box(c.mount(s, "right", 4.27, .05), (0, 0, 0), (.96, .045, .035), "Steel", .003)


def delineator(c, s, mat):
    for side in ("left", "right"):
        M = c.mount(s, side, .0, .0)
        c.rod(M, (.62, 0, 0), (.62, 0, .85), .045, mat, 12, .04)
        c.box(M, (.665, 0, .70), (.010, .055, .12), "Reflector", 0)


def jetfans(c, lo, hi, pitch):
    for s in c.at(pitch, .5, max(lo, 60), hi, 12.0):
        for side in ("left", "right"):
            M = fan_mount(c, s, side)
            lib = tn.prototypes("strip_cool")["TunnelFan"].merged()
            for f, mat in lib["faces"]:
                c.m.add(lib["verts"] @ M[:3, :3].T + M[:3, 3], lib["uv"], f, mat)


def fan_mount(c, s, side):
    M = c.mount(s, side, float(np.ravel(c.bore.dims(np.array([float(s)]))[5])[0]) * .94, .50, False)
    M[:3, 2] = [0, 0, -1]
    M[:3, 0] = np.cross(M[:3, 1], M[:3, 2])
    return M


def rotors(c):
    """[(4x4, radius)] of the turning wall fans; local X is the axle."""
    out = []
    for place, lo, hi in zones(c.sp):
        if place == "nocturne":
            out += [(c.mount(s, "left", 3.02, .035), .47) for s in c.at(10.0, .25, lo, hi)]
    return out


def rotor_mesh():
    m = TMesh()
    m.cylinder((-.03, 0, 0), (.035, 0, 0), .075, .06, "TL_Iron", 16)
    for a in np.arange(5) * 2 * math.pi / 5:
        r, w = np.linspace(.06, .46, 6)[:, None], np.linspace(-.5, .5, 4)[None]
        ang = a + w * (.62 + .15 * np.sin(r * 6))
        P = np.stack([np.broadcast_to(-w * .055, ang.shape), r * np.cos(ang), r * np.sin(ang)], -1)
        m.grid(P, P[..., 1:], "TL_Iron")
    return m


DRESS = {k[2:]: v for k, v in list(globals().items()) if k.startswith("d_")}


def zones(sp):
    """[(place, lo, hi)] in d for the dressing."""
    if not sp["link"]:
        return [(sp["here"], -1, 1e9)]
    if sp["near"] == sp["here"]:
        return [(sp["here"], WALL[0] + .4, 1e9)]
    return [(sp["near"], WALL[0] + .4, sp["zw"][1] - .4), (sp["here"], sp["zv"][1] + .4, 1e9)]


# ------------------------------------------------------------------ assembly (called by tunnel.py)
def context(surf, t, a, b, m=None, lod=0):
    c = Ctx(surf, plan(surf, t), a, b, m if m is not None else TMesh(), lod)
    c.raw = {k: t[k] for k in ("to", "from") if t.get(k) is not None}
    return c


def signs(c):
    """The next place, in the lettering of the place being left: overhead inside the mouth, and a small plate before the dark."""
    sp = c.sp
    if not sp["dest"]:
        return
    span = sp["s1"] - sp["s0"]
    for d, cap, kind in ((min(sp["zv"][1] + 17.0, span - 9.0), .36, "over"), (58.75, .17, "wall")):
        s = sp["join"] - d
        if not c.a <= s < c.b or (kind == "over" and (d < sp["zv"][1] or (sp["twin"] and not sp["twin"]["sign"]))):
            continue
        t = c.surf.c.lerp(c.surf.c.t, s)
        t = np.array([t[0], t[1], 0.0]) / math.hypot(t[0], t[1])
        r = np.array([t[1], -t[0], 0.0])
        l, rr, zl, zr, w, cr, *_ = [float(np.ravel(x)[0]) for x in c.bore.dims(np.array([s]))]
        M = np.eye(4)
        if kind == "over":
            M[:3, 0], M[:3, 1], M[:3, 2] = r, [0, 0, 1], -t
            e = c.surf.ego_pose(s)["pos"]
            M[:3, 3] = [e[0], e[1], (zl + zr) / 2 + cr - .72]
            wd, h = tunnel_sign.panel(c.m, M, sp["here"], cap)
            for x in (-wd * .36, wd * .36):
                c.rod(M, (x, h / 2 - .1, -.05), (x, h / 2 + .9, -.05), .022, "Steel", 8)
            for x in (-wd * .3, wd * .3):                     # two small lamps wash the plate from above
                c.rod(M, (x, h / 2 + .06, -.04), (x, h / 2 + .10, .30), .010, "Steel", 6)
                c.box(M, (x, h / 2 + .09, .30), (.30, .05, .07), "LampHousing", .008)
        else:
            W = c.mount(s, "right" if sp["here"] not in LEFT_HAND else "left", 1.72, .06)
            y = np.array([0, 0, 1.0])
            z = W[:3, 0] * .80 - t * .60                      # turned toward the driver
            z /= np.linalg.norm(z)
            M[:3, 0], M[:3, 1], M[:3, 2] = np.cross(y, z), y, z
            M[:3, 3] = W[:3, 3] + W[:3, 0] * .42
            tunnel_sign.panel(c.m, M, sp["here"], cap)
            c.box(W, (.16, 0, 0), (.40, .05, .05), "Steel", .004)


def sign_lights(c):
    """Small washes for the overhead sign."""
    sp = c.sp
    if not sp["dest"]:
        return []
    d = min(sp["zv"][1] + 17.0, sp["s1"] - sp["s0"] - 9.0)
    s = sp["join"] - d
    if not c.a <= s < c.b or d < sp["zv"][1] or (sp["twin"] and not sp["twin"]["sign"]):
        return []
    t = c.surf.c.lerp(c.surf.c.t, s)
    t = np.array([t[0], t[1], 0.0]) / math.hypot(t[0], t[1])
    zl, zr, w, cr = [float(np.ravel(x)[0]) for x in c.bore.dims(np.array([s]))[2:6]]
    e = c.surf.ego_pose(s)["pos"]
    z = .62 * t + np.array([0, 0, -.785])
    M = np.eye(4)
    M[:3, 0] = np.array([t[1], -t[0], 0.0])
    M[:3, 2] = z / np.linalg.norm(z)
    M[:3, 1] = np.cross(M[:3, 2], M[:3, 0])
    M[:3, 3] = np.array([e[0], e[1], (zl + zr) / 2 + cr - .30]) - t * .45
    return [dict(M=M, size=(1.5, .06), rgb=(1.0, .95, .88), watts=7, lamp="sign")]


def chunk(surf, t, a, b, lod=0):
    """Mesh of a themed tunnel between stations a and b."""
    zero = float(surf.c.d3[-1]) if t["role"] == "link_out" else 0.0
    c = context(surf, t, a, b, TMesh(zero), lod)
    if c.b - c.a < .05:
        return c.m
    lining(c)
    collars(c)
    tn.fixtures(surf, c.sp, a, b, c.m, lod)
    for place, lo, hi in zones(c.sp):
        DRESS[place](c, lo, hi)
    lamps(c)
    signs(c)
    if c.sp["swap"]:
        partition(c)
    sp = c.sp
    if not sp["lap"]:
        P = PLACES[sp["here"]]
        for role, s, d in (("link_in", sp["s0"], -1), ("link_out", sp["s1"], 1)):
            if sp["role"] == role or not (a <= s < b or (d > 0 and s == b)) or not .5 < s < surf.length - .5:
                continue
            q, sp["portal_material"] = TMesh(), "Stone"
            tn.portal(surf, sp, s, d, q)
            names = {"Stone": P["face"], "StoneDressed": P.get("trim", P["face"]), "Concrete": P.get("trim", P["face"])}
            q.f = [(f, names.get(k, k)) for f, k in q.f]
            g = q.merged()
            base = c.m.add(g["verts"], g["uv"], [], "", g["attrs"])
            c.m.f += [(f + base, k) for f, k in g["faces"]]
    return c.m


def lights(surf, t, a=-1e9, b=1e9):
    """Area lights of a themed tunnel (see lamps). Costs far less to render than glowing meshes."""
    c = context(surf, t, a, b)
    return lamps(c, False) + sign_lights(c)
