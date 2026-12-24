"""Tunnel mouths set into their place: cut, hillside, dune, street or sea wall, with retaining walls, build-up and hooks.
numpy only. Blender side: tunnel_build.build_mouth. See TUNNEL_API.md, "Mouths".

Local frame of a mouth: o = metres into the open air along the road (negative = over the bore), a = metres outward from the
road's outer edge, z = metres above the road edge at that station.
"""
import math
import numpy as np
import tunnel as tn
import tunnel_theme as tt
from road import smooth
from road_mesh import placement

# wall angle, height it falls to at the far end (share), outward slope, slope over the bore, rock relief and depth, materials: face, top, foot wall
KINDS = dict(
    rock_cut=dict(deg=73, end=0.0, out=.42, behind=.62, relief="blasted", amp=.80, foot=2.6, rough=.8),
    hillside=dict(deg=40, end=0.0, out=.30, behind=.42, relief="soil", amp=.35, foot=4.6, rough=.6),
    dune=dict(deg=31, end=0.0, out=.10, behind=.27, relief=None, amp=0.0, foot=4.6, rough=.9),
    street=dict(deg=89, end=.18, out=0.0, behind=0.0, relief=None, amp=0.0, foot=0.0, rough=0.0),
    sea_wall=dict(deg=88, end=.16, out=0.0, behind=0.0, relief=None, amp=0.0, foot=0.0, rough=0.0))
#            kinds (left, right), face, top, retaining wall, coping, extras
PLACES = dict(
    tokyo=dict(kind=("street", "street"), face="TO_Cast", top="TO_Paving", wall="TO_Cast", cope="TO_CastPale", facade="TO_TileWall"),
    nocturne=dict(kind=("street", "street"), face="TO_Brick", top="TO_Paving", wall="TO_Brick", cope="TO_Cast", facade="TO_Brick"),
    norway=dict(kind=("rock_cut", "rock_cut"), face="TO_Granite", top="TO_Turf", wall="TO_RockWall", cope="TO_RockWall", plants=dict(crest={"birch_dwarf": 3, "fern": 3, "grass_tussock": 5}, foot={"grass_tussock": 4, "fern": 1})),
    iceland=dict(kind=("rock_cut", "hillside"), face="TO_Basalt", top="TO_Moss", wall="TO_Basalt", cope="TO_Basalt", relief="columns", plants=dict(crest={"moss_cushion": 6, "grass_tussock": 4}, foot={"moss_cushion": 3, "grass_tussock": 2})),
    alps=dict(kind=("rock_cut", "hillside"), face="TO_Granite", top="TO_Turf", wall="TO_CastPale", cope="TO_CastPale", plants=dict(crest={"grass_tussock": 5, "birch_dwarf": 1}, foot={"grass_tussock": 4}, trees={"spruce": 3, "larch": 1})),
    amalfi=dict(kind=("rock_cut", "sea_wall"), face="TO_Limestone", top="TO_DryTurf", wall="TO_StoneWall", cope="TO_Dressed", plants=dict(crest={"scrub_salt": 5, "grass_tussock": 3, "bougainvillea": 1}, foot={"scrub_salt": 2, "grass_tussock": 3}, trees={"cypress": 1, "olive": 2})),
    elysium=dict(kind=("hillside", "hillside"), face="TO_Cave", top="TO_Moss", wall="TO_StoneWall", cope="TO_StoneWall", plants=dict(crest={"fern": 6, "moss_cushion": 3, "grass_meadow": 3}, foot={"fern": 4, "moss_cushion": 2}, trees={"cedar_sugi": 1})),
    miami=dict(kind=("sea_wall", "sea_wall"), face="TO_CastPale", top="TO_Turf", wall="TO_CastPale", cope="TO_CastPale", plants=dict(crest={"scrub_salt": 3, "grass_lawn": 2}, trees={"palm_coconut": 1, "palm_royal": 1})),
    dubai=dict(kind=("dune", "dune"), face="TO_Sand", top="TO_Sand", wall="TO_SandCast", cope="TO_SandCast", plants=dict(crest={"camel_grass": 1}, foot={"camel_grass": 1})),
    newyork=dict(kind=("street", "street"), face="TO_StoneWall", top="TO_Paving", wall="TO_StoneWall", cope="TO_Dressed", facade="TO_Brick"))


class Mouth:
    """Geometry of one mouth. ground: callable(x, y) -> world z of the location's own land, or None."""

    def __init__(self, surf, t, kind=None, reach=46.0, width=30.0, ground=None, snow=0.0, sand=0.0, seed=1, materials=None):
        self.surf, self.t, self.sp = surf, t, tt.plan(surf, t)
        sp = self.sp
        self.P = dict(PLACES[sp["here"]], **(materials or {}))
        k = kind or self.P["kind"]
        self.kind = dict(zip(("left", "right"), (k, k) if isinstance(k, str) else k))
        self.d = 1 if sp["role"] == "link_in" or (sp["role"] == "internal" and t.get("mouth") == "end") else -1
        self.s0 = sp["s1"] if self.d > 0 else sp["s0"]
        room = (surf.length - self.s0) if self.d > 0 else self.s0
        self.reach, self.width = (reach if surf.seg.loop else min(reach, max(room - .5, 6.0))), width
        self.ground, self.snow, self.sand, self.seed = ground, snow, sand, seed
        bore = self.bore = tt.Bore(surf, sp)
        one = np.array([float(self.s0)])
        self.top = float(bore.outline(one)[1].max())         # crown above the walkway
        l, r = [float(np.ravel(q)[0]) for q in bore.dims(one)[:2]]
        self.half = {"left": l, "right": r}
        self.h0 = self.top + (2.25 if sp["portal"] == "headwall" else 1.7)
        self.back = 34.0

    # -- frame
    def s(self, o):
        return self.s0 + self.d * np.asarray(o, float)

    def edge(self, side, o):
        """Outer edge of the paved road; over the bore it keeps the width at the mouth."""
        o = np.maximum(np.asarray(o, float), 0)
        return self.surf.c.lerp(self.surf.side_t[side]["cum"][5], self.s(o))

    def base(self, side, o):
        s, e = self.s(np.maximum(o, 0)), self.edge(side, o)
        return self.surf.point(s, (e if side == "right" else -e), patches=False)[..., 2]

    def xyz(self, side, o, a, z):
        o, a, z = np.broadcast_arrays(np.asarray(o, float), np.asarray(a, float), np.asarray(z, float))
        u = (self.edge(side, o) + a) * (1 if side == "right" else -1)
        x, y, _ = self.surf.plan(self.s(o), u)
        return np.stack([x, y, self.base(side, o) + z], -1)

    # -- land
    def land(self, side, o, a):
        """Height of the undisturbed land above the road edge."""
        K, o, a = KINDS[self.kind[side]], *np.broadcast_arrays(np.asarray(o, float), np.asarray(a, float))
        f = np.clip(o / self.reach, 0, 1)
        if self.kind[side] == "sea_wall":
            z = 1.12 + (self.h0 - 1.12) * (1 - smooth((o - .6) / 9.0))
            return z - 3.4 * smooth((a - 2.2 - 5.0 * (1 - smooth(o / 7.0))) / 3.5)   # runs behind the headwall first
        if self.kind[side] == "street":
            return self.h0 * (1 - (1 - K["end"]) * smooth((f - .30) / .70))
        z = self.h0 * (1 - smooth(f ** .85)) + K["out"] * np.maximum(a - 1, 0) * (1 - .55 * f) + K["behind"] * np.maximum(-o - .8, 0)
        q = 1.0 * (tn.noise((o + 200) / 9.0, (a + 90 * (side == "left") + 50) / 7.0, self.seed) - .5) + .5 * (tn.noise((o + 200) / 2.9, (a + 90 * (side == "left") + 50) / 2.5, self.seed + 1) - .5)
        z = z + 2.2 * K["rough"] * q * smooth(a / 4) * smooth((np.abs(o + .8) + .2) / 4)
        z = np.maximum(z, -.05 - .10 * a)
        if self.ground is not None:                          # meets the location's own land at the outer rim
            P = self.xyz(side, o, a, 0.0)
            w = np.maximum(smooth((a - self.width * .55) / (self.width * .45)), np.maximum(smooth((f - .62) / .38), smooth((-o - self.back * .5) / (self.back * .5))))
            z = z * (1 - w) + (np.asarray(self.ground(P[..., 0], P[..., 1]), float) - P[..., 2]) * w
        return z

    def foot(self, side, o):
        """Height of the retaining wall along the road, 0 = none."""
        h = KINDS[self.kind[side]]["foot"]
        o = np.asarray(o, float)
        return (h * (1 - smooth(o / 17.0)) + .75 * smooth(o / 17.0)) * (o < min(24.0, self.reach * .7)) if h else 0 * o

    def wing(self, m, side):
        """Cut slope beside the road, from the foot to the land above, and on outward."""
        K = KINDS[self.kind[side]]
        O = np.r_[np.arange(-1.0, 14, .17), np.arange(14, self.reach, .40), self.reach]
        O = O[O <= self.reach]
        hard = self.kind[side] in ("street", "sea_wall")
        steep = max(K["deg"], 80)                            # steep beside the portal, so the land closes against the headwall
        tan = np.tan(np.radians(steep + (K["deg"] - steep) * smooth((O - 1.0) / 13.0)))
        a0 = .62 if not hard else .05
        lo = -.45
        up = self.land(side, O, a0 + self.h0 / tan)          # height where the cut meets the land
        for _ in range(4):
            up = self.land(side, O, a0 + np.maximum(up, 0) / tan)
        up = np.maximum(up, .02)
        n1, n2 = (54, 36) if not hard else (6, 12)
        q = np.linspace(0, 1, n1)[None]
        A1, Z1 = a0 + q * (up / tan)[:, None], lo + q * (up - lo)[:, None]
        r = (np.linspace(0, 1, n2 + 1)[1:] ** 1.7)[None]
        A2 = A1[:, -1:] + r * (self.width - A1[:, -1:])
        Z2 = self.land(side, O[:, None], A2)
        A, Z = np.concatenate([A1, A2], 1), np.concatenate([Z1, Z2], 1)
        rel = K["relief"] if K["relief"] != "blasted" else self.P.get("relief", "blasted")
        tv = np.concatenate([np.zeros((len(O), 1)), np.cumsum(np.hypot(np.diff(A, axis=1), np.diff(Z, axis=1)), 1)], 1)
        if K["amp"]:
            x, off = np.broadcast_to(O[:, None] + 300, A.shape), 60 if side == "left" else 0
            D = tt.relief("cave" if rel == "soil" else rel, x, tv + 20 + off, np.zeros(A.shape))
            if rel == "blasted":                             # knock the sharpest corners off, as frost and rain do
                D = (2 * D + np.roll(D, 1, 0) + np.roll(D, -1, 0) + np.roll(D, 1, 1) + np.roll(D, -1, 1)) / 6
                D = D + .16 * (tn.noise(x / .34, tv / .28, 77) - .5)
            w = smooth((np.concatenate([q * up[:, None], np.full(A2.shape, 9.0)], 1) + .1) / .8) * (1 - .82 * smooth((A - A1[:, -1:]) / 1.5)) * np.minimum(1, up / 2.5)[:, None]
            A, Z = A + K["amp"] * D * w * math.sin(math.radians(K["deg"])), Z - .35 * K["amp"] * D * w
        P = self.xyz(side, O[:, None], A, Z)
        hgt = np.maximum(Z, 0)
        cols = P.shape[1] - 1
        ledge = np.abs(np.diff(Z, axis=1)) < .62 * np.abs(np.diff(A, axis=1))
        face = np.where((np.arange(cols)[None] >= n1 - 1) | (ledge & (np.arange(cols)[None] > n1 * .55)), self.P["top"], self.P["face"])
        face = face[:-1].astype(object)
        self._grid(m, P, O, tv, face, hgt, (side == "right") == (self.d > 0))
        return O, up, A1[:, -1]

    def _grid(self, m, P, O, tv, mat, hgt, flip):
        tu = np.broadcast_to(np.asarray(O, float)[:, None] if np.ndim(O) == 1 else O, tv.shape)
        m.grid(P, np.stack([tv, tu], -1), mat, dict(tu=tu + 100, tv=tv, hgt=hgt), flip=not flip)

    def over(self, m):
        """Land above the bore, and the face between portal and slope."""
        n = 46
        O = -.85 - (np.linspace(0, 1, 34) ** 1.5) * (self.back - .85)
        L, R = self.edge("left", 0.0), self.edge("right", 0.0)
        U = np.concatenate([-L - np.linspace(self.width, 0, 20)[:-1], np.linspace(-L, R, n - 26), R + np.linspace(0, self.width, 20)[1:]])
        a = np.where(U < 0, -U - L, U - R)
        side = np.where(U < (R - L) / 2, 0, 1)
        Z = np.where(side[None] == 0, self.land("left", O[:, None], np.maximum(a, 0)[None]), self.land("right", O[:, None], np.maximum(a, 0)[None]))
        w = smooth((U + L) / (L + R))[None]                  # the two sides may be different land
        mid = (U > -L) & (U < R)
        Zl, Zr = self.land("left", O[:, None], np.zeros((1, len(U)))), self.land("right", O[:, None], np.zeros((1, len(U))))
        Z = np.where(mid[None], Zl * (1 - w) + Zr * w, Z)
        zb = self.base("left", 0.0) * (1 - w) + self.base("right", 0.0) * w
        x, y, _ = self.surf.plan(self.s(O)[:, None], U[None])
        Z = np.maximum(Z, np.where(mid[None], self.top + .9, -9))
        P = np.stack([x, y, zb + Z], -1)
        tv = np.broadcast_to(U[None], P.shape[:2])
        self._grid(m, P, O, tv, self.P["top"], np.full(P.shape[:2], 3.0), self.d > 0)
        # face: rays from the bore outline to the land line
        U0, Z0, _ = self.bore.outline(np.array([float(self.s0)]), .30)
        U0, Z0 = U0[0], np.maximum(Z0[0], -.4)
        c = (R - L) / 2
        lim = np.interp(U, U, Z[0])
        k = np.linspace(0, 1, 15)[None] ** 1.2
        ang = np.arctan2(Z0 - 1.5, U0 - c)
        far = np.empty((len(U0), 2))
        for i, g in enumerate(ang):                          # march out until the land line or the rim
            r = np.linspace(.0, self.width + 12, 240)
            uu, zz = U0[i] + r * math.cos(g), Z0[i] + r * math.sin(g)
            hit = np.flatnonzero((zz > np.interp(uu, U, Z[0]) - .02) | (uu < -L - 9) | (uu > R + 9))
            j = hit[0] if len(hit) else -1
            far[i] = uu[j], min(zz[j], float(np.interp(uu[j], U, Z[0])))
        uu = U0[:, None] * (1 - k) + far[:, :1] * k
        zz = Z0[:, None] * (1 - k) + far[:, 1:] * k
        depth = np.full(uu.shape, -.62)
        rough = [KINDS[self.kind[q]]["amp"] for q in ("left", "right")]
        if max(rough):
            D = tt.relief(self.P.get("relief", "blasted"), uu + 80, zz + 40, np.zeros(uu.shape))
            depth = depth - .9 * np.where(uu < c, rough[0], rough[1]) * D * smooth(k * 4) * smooth((1 - k) * 6)
        x, y, _ = self.surf.plan(self.s(depth), uu)
        w = smooth((uu + L) / (L + R))
        F = np.stack([x, y, self.base("left", 0.0) * (1 - w) + self.base("right", 0.0) * w + zz], -1)
        m.grid(F, np.stack([zz, uu], -1), self.P["face"], dict(tu=uu + 100, tv=zz, hgt=np.maximum(zz, 0)), flip=self.d > 0)

    # -- walls
    def _sweep(self, m, side, O, prof, mat):
        """prof(o) -> list of (a, z) points; swept along the road."""
        Q = np.array([prof(float(o)) for o in O])            # stations x points x 2
        Q = np.repeat(Q, 2, 1)[:, 1:-1]
        P = self.xyz(side, O[:, None], Q[..., 0], Q[..., 1])
        tv = np.concatenate([np.zeros((len(O), 1)), np.cumsum(np.hypot(*np.moveaxis(np.diff(Q, axis=1), -1, 0)), 1)], 1)
        self._grid(m, P, O, tv + .37, mat, np.maximum(Q[..., 1], 0), (side == "right") == (self.d > 0))

    def _box(self, m, side, o, a, z, size, mat, bv=.01):
        """size = (outward, along, up)."""
        c = self.xyz(side, np.array([o]), np.array([a]), np.array([z]))[0]
        m.box(placement(c, float(self.surf.c.lerp(self.surf.c.yaw, float(np.clip(self.s(o), 0, self.surf.length))))), size, mat, bv)

    def walls(self, m, side, up):
        k, g = self.kind[side], tt.rng("wall", side, self.seed)
        if k in ("street", "sea_wall"):
            O = np.unique(np.r_[np.arange(0, self.reach, 1.0), self.reach])
            top = lambda o: float(np.interp(o, up[0], up[1]))
            self._sweep(m, side, O, lambda o: [(-.02, top(o)), (-.09, top(o) + .02), (-.09, top(o) + .22), (.42, top(o) + .22), (.42, top(o))], self.P["cope"])
            W = O[:, None]                                   # paving instead of a soil verge at the foot of the wall
            e4 = (self.surf.c.lerp(self.surf.side_t[side]["cum"][4], self.s(O)) - self.edge(side, O))[:, None]
            A = np.concatenate([e4, e4 * .5, e4 * 0 + .1], 1)
            Q = self.surf.point(self.s(W), (self.edge(side, O)[:, None] + np.minimum(A, 0)) * (1 if side == "right" else -1), patches=False) + [0, 0, .035]
            self._grid(m, Q, O, A + 3, "TO_Paving", np.full(A.shape, 2.0), (side == "right") == (self.d > 0))
            for o in np.arange(3.0, self.reach - .3, 6.0):   # buttress piers, weep pipes
                h = top(o)
                if h > 1.6:
                    self._box(m, side, o, -.02, h / 2 - .2, (.16, .60, h + .3), self.P["wall"], .025)
                    if h > 2.4:
                        c = self.xyz(side, np.array([o + 3.0] * 2), np.array([.12, -.10]), np.array([.55, .52]))
                        m.cylinder(c[0], c[1], .05, .05, "TL_Rusty", 10)
            rail = O[[top(o) > 1.7 for o in O]] if k == "street" else O[:0]
            if len(rail) > 1:                                # railing at street level
                for h, r in ((1.02, .024), (.56, .014), (.16, .014)):
                    tt.pipe(m, self.xyz(side, rail, .16, np.array([top(o) + .22 + h for o in rail])), r, "TL_Iron", 8)
                for o in rail:
                    c = self.xyz(side, np.array([o, o]), .16, np.array([top(o) + .2, top(o) + 1.28]))
                    m.cylinder(c[0], c[1], .022, .022, "TL_Iron", 8)
            return
        O = np.arange(0, 24.01, .8)
        O = O[self.foot(side, O) > 0]
        if len(O) < 2:
            return
        lean = .10
        H = lambda o: float(self.foot(side, o))
        self._sweep(m, side, O, lambda o: [(.16, -.3), (.16 + lean * H(o), H(o)), (.66 + lean * H(o), H(o)), (.70 + lean * H(o), H(o) - 1.2)], self.P["wall"])
        self._sweep(m, side, O, lambda o: [(.10 + lean * H(o), H(o) - .01), (.10 + lean * H(o), H(o) + .15), (.72 + lean * H(o), H(o) + .17), (.72 + lean * H(o), H(o) - .01)], self.P["cope"])
        o = float(O[-1])
        self._box(m, side, o + .2, .42 + lean * H(o), H(o) / 2 - .05, (.62, .5, H(o) + .55), self.P["cope"], .03)

    def drift(self, m, side):
        """Snow or sand: ploughed or blown bank along the road, tapering into the bore, and a cap on the wall and portal."""
        for amount, mat, hmax, wd in ((self.snow, "TO_Snow", .85, .42), (self.sand, "TO_Sand", .20, .30)):
            if amount <= 0:
                continue
            O = np.r_[np.arange(-7, 0, .35), np.arange(0, self.reach + .01, .4)]
            Q = np.linspace(0, 1, 13)[None]
            n = tn.noise((O[:, None] + 60) / 1.7, Q * 3 + 10 * (side == "left"), self.seed + 9) - .5
            n = n + .45 * (tn.noise((O[:, None] + 60) / .45, Q * 7 + 10 * (side == "left"), self.seed + 10) - .5)
            fade = smooth((O + 7) / 9) * (.75 + .5 * tn.noise((O + 60) / 6, O * 0 + 3, self.seed + 11))
            verge = self.edge(side, O) - self.surf.c.lerp(self.surf.side_t[side]["cum"][2 if mat == "TO_Snow" else 3], self.s(np.maximum(O, 0)))
            room = np.where(O < 0, .62, np.maximum(verge, .3) + wd * (.55 + .9 * tn.noise((O + 60) / 3.1, O * 0 + 7, self.seed + 12)) + .2)
            w0 = smooth((O + 1) / 2)                         # in the bore the bank lies on the walkway only
            hh = amount * hmax * fade[:, None] * (np.sin(np.pi * np.clip(Q, 0, 1) ** .72) ** .8) * (1 + .7 * n)
            A = (.22 - room)[:, None] + Q * room[:, None] + .16 * n * w0[:, None]
            A = np.where(O[:, None] < 0, np.minimum(A, -.03), A)
            s, u = self.s(O)[:, None], (self.surf.c.lerp(self.surf.side_t[side]["cum"][5], self.s(O))[:, None] + A) * (1 if side == "right" else -1)
            P = self.surf.point(s, u, patches=False)
            P[..., 2] += hh - .012
            tu = np.broadcast_to(O[:, None], A.shape)
            self._grid(m, P, O, A + 5, mat, np.zeros(A.shape), (side == "right") == (self.d > 0))
            if amount > .15 and self.sp["portal"] == "headwall" and side == "right":   # cap on the coping
                X = np.linspace(-self.half["left"] - 5.4, self.half["right"] + 5.4, 60)
                q = np.linspace(0, 1, 9)
                h = min(amount, 1) * (.34 if mat == "TO_Snow" else .05) * np.sin(np.pi * q)[None] ** .6 * (.8 + .5 * tn.noise(X / 1.3 + 40, X * 0, 3))[:, None]
                o = -.98 + 1.28 * q[None] + 0 * X[:, None]
                x, y, _ = self.surf.plan(self.s(o), X[:, None])
                C = np.stack([x, y, np.broadcast_to(self.base("left", 0.0) + self.top + 2.24, o.shape) + h], -1)
                m.grid(C, np.stack([q[None] + 0 * X[:, None], X[:, None] + 0 * q[None]], -1), mat, flip=self.d < 0)

    def facade(self, m):
        """Street kinds: a deep-windowed service building standing on the portal."""
        mat = self.P.get("facade")
        if not mat or self.sp["portal"] != "headwall":
            return
        W0, W1, z0 = -self.half["left"] - 8.0, self.half["right"] + 8.0, self.top + 2.3
        n, floors, fh, ww, wh = 9, 3, 3.7, 1.55, 2.15
        cw = (W1 - W0) / n
        yaw = float(self.surf.c.lerp(self.surf.c.yaw, float(self.s0)))
        g, zb = tt.rng("facade", self.seed, self.sp["here"]), self.base("left", 0.0)

        def bar(u, z, o, w, dp, h, mt, bv=.012):
            x, y, _ = self.surf.plan(np.array([self.s(o)]), np.array([u]))
            m.box(placement([float(x[0]), float(y[0]), float(zb) + z], yaw), (w, dp, h), mt, bv)
        for f in range(floors):
            z = z0 + f * fh
            bar((W0 + W1) / 2, z + .45, -.95, W1 - W0, .5, .90, mat, 0)
            bar((W0 + W1) / 2, z + (.90 + wh + fh) / 2, -.95, W1 - W0, .5, fh - .90 - wh, mat, 0)
            bar((W0 + W1) / 2, z + fh - .10, -.66, W1 - W0 + .2, .16, .16, self.P["cope"])
            for i in range(n + 1):
                bar(W0 + i * cw, z + .90 + wh / 2, -.95, cw - ww, .5, wh, mat, 0)
                bar(W0 + i * cw, z + fh / 2, -.66, .42, .14, fh, mat)
            for i in range(n):
                u = W0 + (i + .5) * cw
                bar(u, z + .87, -.70, ww + .22, .22, .08, self.P["cope"])
                bar(u, z + .90 + wh / 2, -1.06, ww, .02, wh, "TO_WinLit" if g.random() < .30 else "TO_WinDark", 0)
                for x in (-.5, 0, .5):
                    bar(u + x * (ww - .06), z + .90 + wh / 2, -1.02, .05, .05, wh, "TL_Iron", 0)
                for y in (0, .36, .70, 1):
                    bar(u, z + .90 + .03 + y * (wh - .06), -1.02, ww, .045, .05, "TL_Iron", 0)
        bar((W0 + W1) / 2, z0 + floors * fh + .25, -.90, W1 - W0 + .5, .9, .5, self.P["cope"], .03)
        bar((W0 + W1) / 2, z0 + floors * fh / 2, -4.5, W1 - W0 - .1, 6.6, floors * fh, mat, 0)
        for u in (W0 + 2 * cw, W1 - 3 * cw):                 # rainwater pipes
            x, y, _ = self.surf.plan(np.array([self.s(-.52)]), np.array([u + .34]))
            p = np.array([float(x[0]), float(y[0]), float(zb)])
            m.cylinder(p + [0, 0, z0 + .1], p + [0, 0, z0 + floors * fh], .055, .055, "TL_Rusty", 10)

    # -- what a location needs to attach its own scenery
    def hooks(self):
        """dict: `rim` (outline of the kit on the land, world xyz: end your terrain mesh here or run it 0.3 m below), `keep_out` (xy polygon
        that must stay free of your terrain, plants and props), `plants` {where: (xyz, normals)}, `lamps` [4x4] roadside posts in local style."""
        O = np.linspace(-self.back, self.reach, 40)
        rim = [self.xyz(q, o_, self.width, self.land(q, o_, self.width)) for q, o_ in (("left", O), ("right", O[::-1]))]
        keep = [self.xyz(q, o_, 1.5, 0.0)[:, :2] for q, o_ in (("left", np.linspace(0, self.reach, 20)), ("right", np.linspace(self.reach, 0, 20)))]
        g, plants = tt.rng("plants", self.seed, self.sp["here"]), {}
        for where, n in (("crest", 520), ("foot", 160), ("trees", 26)):
            pts, nrm = [], []
            for side in ("left", "right"):
                if self.kind[side] in ("street",) or (self.kind[side] == "sea_wall" and where == "foot"):
                    continue
                K = KINDS[self.kind[side]]
                o = g.uniform(-self.back * .8, self.reach, n) if where != "foot" else g.uniform(1, self.reach, n)
                up = np.maximum(self.land(side, o, 1.0), 0)
                cut = .62 + up / np.tan(np.radians(max(K["deg"], 80) + (K["deg"] - max(K["deg"], 80)) * smooth((o - 1.0) / 13.0)))
                if where == "foot":
                    a = .75 + .10 * self.foot(side, o) + g.uniform(.05, .7, n)
                    keep_ = self.foot(side, o) < .9
                    o, a = o[keep_], a[keep_]
                    z = np.full(len(o), -.02)
                else:
                    a = np.where(o < 0, 0, cut) + g.uniform(.5, 1, n) * 0 + (g.uniform(0, 1, n) ** (1.8 if where == "crest" else .7)) * (self.width - 4 - cut) + (.5 if where == "crest" else 7.0)
                    ok = a < (2.0 if self.kind[side] == "sea_wall" else self.width - 1)
                    o, a = o[ok], a[ok]
                    z = self.land(side, o, a) - .04
                e = .3
                na = (self.land(side, o, a + e) - self.land(side, o, np.maximum(a - e, 0))) / (2 * e) if where != "foot" else 0 * o
                pts.append(self.xyz(side, o, a, z))
                nrm.append(np.stack([-na, 0 * na, 0 * na + 1], -1))
            plants[where] = (np.concatenate(pts) if pts else np.zeros((0, 3)), np.concatenate(nrm) if nrm else np.zeros((0, 3)))
        lamps = []
        for o in np.arange(12.5, self.reach, 25.0):
            side = "left" if self.sp["here"] in tt.LEFT_HAND else "right"
            c = self.xyz(side, np.array([o]), np.array([.35]), np.array([0.0]))[0]
            lamps.append(placement(c, float(self.surf.c.lerp(self.surf.c.yaw, float(np.clip(self.s(o), 0, self.surf.length))))))
        return dict(rim=np.concatenate(rim), keep_out=np.concatenate(keep), plants=plants, lamps=lamps, crest_z=float(self.base("left", 0.0) + self.h0))

    def mesh(self):
        m = tt.TMesh()
        self.over(m)
        for side in ("left", "right"):
            O, up, _ = self.wing(m, side)
            self.walls(m, side, (O, up))
            self.drift(m, side)
        if "street" in self.kind.values():
            self.facade(m)
        return m


# ------------------------------------------------------------------ light, exposure and weather through the mouth
def inside(surf, t, s):
    """Metres inside the mouth (negative = still outside) for a station."""
    sp = tt.plan(surf, t)
    s = np.asarray(s, float)
    return s - sp["s0"] if sp["role"] == "link_out" else sp["s1"] - s if sp["role"] == "link_in" else np.minimum(s - sp["s0"], sp["s1"] - s)


def exposure(surf, t, s_camera, ev_out, ev_in):
    """Exposure value for the camera: starts to open 14 m before the mouth and settles 52 m inside; no step in value or slope."""
    w = smooth((inside(surf, t, s_camera) + 14.0) / 66.0)
    return ev_out + (ev_in - ev_out) * w


def precipitation(surf, t, xyz, wind=(0.0, 0.0), fall=7.0):
    """0..1 density of rain (fall 7 m/s) or snow (fall 1.2) at world points: full outside, thinning under the roof as far as the
    wind (x, y in m/s) can carry it, nothing beyond."""
    p = np.asarray(xyz, float)
    s, u = surf.project(p[..., 0], p[..., 1])[:2]
    x = inside(surf, t, s)
    c = tt.context(surf, t, -1e9, 1e9)
    tz = surf.c.lerp(surf.c.t, np.clip(s, 0, surf.length))
    d = 1 if c.sp["role"] == "link_out" else -1
    blow = np.maximum((tz[..., 0] * wind[0] + tz[..., 1] * wind[1]) * d, 0) / fall
    drop = np.clip(c.sp["crown"] - (p[..., 2] - surf.point(s, 0 * s)[..., 2]), 0, 8)
    return 1 - smooth((x - blow * drop * .5) / (1.2 + .8 * blow * drop))
