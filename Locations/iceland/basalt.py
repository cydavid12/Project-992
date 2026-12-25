"""The rock cut around the tunnel mouth: columnar basalt on one shared honeycomb, broken into steps, leaning and fanned in groups,
under a turf-covered top that runs up into the headland; fallen columns at the foot. Plan coordinates: y along the road (0 at the mouth,
positive into the hill), u across (right positive), z above the road at the mouth."""
import math

import bpy
import numpy as np

import air
import terrain as T
from terrain_core import fbm, rand2, smooth

R = .47                                    # column radius, m: 0.8 to 0.9 m across
CROWN, HALF = 6.9, 5.6                     # space kept clear for the bore


def corridor(y, side, seed):
    """Half width of the cut: narrow at the mouth, opening outward, with buttresses and bays."""
    o = np.maximum(-y, 0)
    return 7.5 + .16 * np.minimum(o, 12) + .11 * np.maximum(o - 12, 0) + smooth(1, 8, o) * (1.5 * fbm(y / 7.5, 0 * y + 9.1 * side, 3, seed=seed) + .5 * fbm(y / 2.3, 0 * y + 3.7 * side, 2, seed=seed + 1))


def crest(u, y, seed):
    """Height of the colonnade's top: tall by the mouth, running out along the approach, broken into blocks of different height."""
    q = 1.0 * fbm(u / 13, y / 13, 3, seed=seed + 2); side = np.sign(u)
    block = np.round(2.2 * fbm(u / 6.5 + 4, y / 8.0, 2, seed=seed + 3)) * .8
    end = smooth(-50 - 7 * side, -7, y) ** .8
    return np.maximum(.4, (11.2 + 4.2 * q + block + .10 * np.clip(np.abs(u) - 8, 0, 20)) * end)


def lean(u, y, z, seed):
    """Smooth sideways drift with height: columns fan out from a few centres and curve a little."""
    z = np.minimum(z, 11 + .25 * np.maximum(z - 11, 0))
    a = (.34 if seed == 5 else .17) * np.sin(u / 7.5 + 1.8 * fbm(u / 24, y / 24, 2, seed=seed + 4) + .9) * smooth(3, 9, np.abs(u) + np.maximum(y, 0)); b = .20 * np.sin(y / 6.2 + 1.1 + np.sign(u))
    a = np.where(a * np.sign(u) < 0, a * .3, a)                      # never far in over the road
    k = z + .035 * z * z
    return a * k * .62, b * k * .62


def lattice(u0, u1, y0, y1, seed, R=R):
    """Honeycomb with every corner moved by its own amount, so that neighbours share walls. Returns centres and six corners each."""
    dx, dy = R * math.sqrt(3), R * 1.5; i = np.arange(int(u0 / dx) - 1, int(u1 / dx) + 2); j = np.arange(int(y0 / dy) - 1, int(y1 / dy) + 2); I, J = [q.ravel() for q in np.meshgrid(i, j, indexing="ij")]
    c = np.c_[(I + .5 * (J % 2)) * dx, J * dy]; a = np.radians(30 + 60 * np.arange(6)); v = c[:, None] + R * np.stack([np.cos(a), np.sin(a)], -1)[None]
    k = np.round(v / (R * .25)).astype(np.int64); w = np.stack([rand2(k[..., 0], k[..., 1], seed + 8), rand2(k[..., 0], k[..., 1], seed + 9)], -1) - .5
    return c, v + w * R * .62


def prisms(c, v, lo, hi, seed, shift):
    """One mesh of many columns. Worn edges (two points per corner), uneven cross joints with lost chips, tilted broken tops."""
    n = len(c); r = np.random.default_rng(seed); K = 12; h = np.maximum(hi - lo, .2); tint = r.uniform(0, 1, n); J = 6
    w = r.uniform(.09, .24, (n, 6, 1)); nx, pv = np.roll(v, -1, 1), np.roll(v, 1, 1); v = np.stack([v + (pv - v) * w, v + (nx - v) * w], 2).reshape(n, K, 2); d = v - c[:, None]
    t = np.linspace(0, 1, J + 1)[None] + np.c_[np.zeros(n), r.uniform(-.075, .075, (n, J - 1)), np.zeros(n)]; e = np.minimum(.05 / h, .02)[:, None]
    lev = np.sort(np.concatenate([t[:, :1]] + [np.c_[t[:, k:k + 1] - e, t[:, k:k + 1], t[:, k:k + 1] + e] for k in range(1, J)], 1), 1); m = lev.shape[1]
    open_ = np.clip(r.normal(.045, .035, (n, J - 1)), .005, .16); inset = np.ones((n, m)); inset[:, 2::3] = 1 - open_
    seg = np.r_[0, np.repeat(np.arange(J - 1), 3)] + np.r_[0, np.tile([0, 0, 1], J - 1)]                                    # which length of the column a ring belongs to
    step = np.cumsum(r.normal(0, .026, (n, J, 2)), 1)[:, seg]; wear = 1 + r.normal(0, .035, (n, J, K))[:, seg] + r.normal(0, .014, (n, m, K))
    lost = (r.uniform(0, 1, (n, m, 6)) < .07) * r.uniform(.10, .34, (n, m, 6)); lost = np.repeat(lost, 2, 2)                    # spalled corners
    rings = c[:, None, None] + d[:, None] * (inset[:, :, None] * wear * (1 - lost))[..., None] * .985 + step[:, :, None]; z = (lo[:, None] + lev * h[:, None])[:, :, None] + r.normal(0, .02, (n, m, K)); z[:, 0] = lo[:, None]
    chip = r.uniform(-.12, .06, (n, K)) + np.einsum("nkd,nd->nk", d, r.normal(0, .30, (n, 2))); cor = np.where(np.repeat(r.uniform(0, 1, (n, 6)) < .30, 2, 1), -np.repeat(r.uniform(.15, .8, (n, 6)), 2, 1), 0) * np.minimum(1, h[:, None] / 2); zt = hi[:, None] + chip + cor
    q = [c[:, None] + d * f * (1 + r.normal(0, .06, (n, K)))[..., None] + step[:, -1:] for f in (.95, .66, .30)] + [np.broadcast_to(c[:, None] + step[:, -1:], (n, K, 2))]; mid = hi + chip.mean(1) + .4 * cor.mean(1)
    zq = [zt, hi[:, None] + .8 * chip + .55 * cor + r.normal(0, .05, (n, K)), mid[:, None] + r.normal(0, .05, (n, K)), np.broadcast_to(mid[:, None] + .02, (n, K))]
    P = np.concatenate([rings] + [k[:, None] for k in q], 1); Z = np.concatenate([z] + [k[:, None] for k in zq], 1); M = m + 4; dx, dy = shift(P[..., 0], P[..., 1], np.maximum(Z, 0)); P = np.stack([P[..., 0] + dx, P[..., 1] + dy, Z], -1)
    k = np.arange(K); q = np.stack([(np.arange(M - 1)[:, None] * K + k), (np.arange(M - 1)[:, None] * K + (k + 1) % K), (np.arange(1, M)[:, None] * K + (k + 1) % K), (np.arange(1, M)[:, None] * K + k)], -1).reshape(-1, 4)
    F = (q[None] + (np.arange(n) * M * K)[:, None, None]).reshape(-1, 4)
    return P.reshape(-1, 3), F, np.repeat(tint, M * K), np.tile(np.repeat(np.r_[np.zeros(m + 1), 1, 1, 1], K), n)


def rock_material():
    m = bpy.data.materials.new("P992_Ice_Basalt"); m.use_nodes = True; t = m.node_tree; N = air.Nodes(t); b = t.nodes["Principled BSDF"]
    A = lambda k: N.new("Attribute", 2, props=dict(attribute_name=k)); mix = lambda f, a, c: N.new("MixRGB", 0, i0=f, i1=a, i2=c); obj = N.new("TexCoord", 3)
    def noise(sc, detail=5.0, rough=.6, z=1.0):
        return N.new("TexNoise", 0, Vector=N.new("VectorMath", 0, props=dict(operation="MULTIPLY"), i0=obj, i1=(1, 1, z)), Scale=sc, Detail=detail, Roughness=rough)
    big, mid, fine, run = noise(.22, 3.0), noise(1.7), noise(9.0, 7.0, .68), noise(1.3, 5.0, .6, .09); nz = N.new("SeparateXYZ", 2, i0=N.new("NewGeometry", 1)); up = N.step(.35, .85, nz); tint = A("tint"); low = A("low")
    c = mix(tint, (.030, .030, .033, 1), (.092, .086, .080, 1)); c = mix(N.step(.38, .72, fine), c, (.085, .079, .073, 1)); c = mix(N.m("MULTIPLY", N.step(.52, .70, big), .5), c, (.075, .052, .036, 1))      # iron stain
    wet = N.m("MULTIPLY", N.step(.47, .62, run), N.m("SUBTRACT", 1.0, N.m("MULTIPLY", up, .6)))
    c = mix(N.m("MULTIPLY", wet, .62), c, (.012, .012, .014, 1))
    li = N.m("MULTIPLY", N.step(.545, .62, N.m("ADD", N.m("MULTIPLY", mid, .62), N.m("MULTIPLY", fine, .38))), N.m("SUBTRACT", 1.0, N.m("MULTIPLY", wet, .8))); c = mix(N.m("MULTIPLY", li, .75), c, (.23, .235, .195, 1))      # lichen
    c = mix(N.m("MULTIPLY", N.step(.60, .66, noise(3.1, 6.0, .7)), .45), c, (.20, .135, .040, 1))
    salt = N.m("MULTIPLY", N.step(.56, .70, noise(2.6, 6.0, .7, .14)), .38); c = mix(salt, c, (.27, .265, .25, 1))
    moss = N.m("MULTIPLY", N.m("ADD", N.m("MULTIPLY", up, .95), N.m("MULTIPLY", low, .25)), N.step(.36, .56, mid), clamp=True); c = mix(moss, c, mix(fine, (.10, .115, .035, 1), (.20, .21, .085, 1)))
    t.links.new(c, b.inputs["Base Color"]); rough = N.m("SUBTRACT", N.m("ADD", .78, N.m("MULTIPLY", moss, .15)), N.m("MULTIPLY", wet, .50)); t.links.new(rough, b.inputs["Roughness"])
    h = N.m("ADD", N.m("MULTIPLY", fine, .5), N.m("ADD", N.m("MULTIPLY", mid, .5), N.m("MULTIPLY", moss, .8))); t.links.new(N.new("Bump", 0, Height=h, Distance=.11, Strength=.95), b.inputs["Normal"])
    return m


class Cut:
    """at(s, u) -> world points on the road plane; near: Terrain. mouth: station. into: +1 when the hill lies ahead of the mouth, -1 behind it."""

    def __init__(self, col, at, near, mouth, name, into=1, seed=5, reach=48.0, headwall=True, rock=None):
        self.at, self.m, self.k, self.seed = at, mouth, into, seed; self.z0 = float(at(mouth, 0)[0][2]); self.rock = rock or rock_material(); self.name, self.col, self.near = name, col, near
        self.obs = [self.columns(reach, headwall), self.cap(reach, headwall)] + self.rubble(reach) + ([self.crags()] if headwall else [])

    def world(self, u, y, z):
        sh = np.shape(u); p = self.at(self.m + self.k * np.ravel(y), np.ravel(u)); p[:, 2] = self.z0 + np.ravel(z); return p.reshape(*sh, 3)

    def land(self, u, y):
        p = self.world(u, y, 0 * u); return self.near.height(p[..., 0], p[..., 1]) - self.z0

    def depth(self, u, y, headwall):
        """Metres into the rock from the open cut (negative = open road)."""
        d = np.abs(u) - corridor(y, np.sign(u), self.seed)
        return np.where(y > .9, np.maximum(d, y - .9), d) if headwall else np.where(y > 0, -9, d)

    def columns(self, reach, headwall):
        sd = self.seed; c, v = lattice(-34, 34, -reach, 11, sd); u, y = c.T; d = self.depth(u, y, headwall)
        face = 3.9 + 1.1 * fbm(u / 5, y / 5, 2, seed=sd + 5); k = (d > 0) & (d < face); H = crest(u, y, sd)
        # steps: whole clumps have come away, most of them at the front
        rnd = rand2(np.round(c[:, 0] * 97).astype(np.int64), np.round(c[:, 1] * 89).astype(np.int64), sd + 6); clump = .5 + .75 * fbm(u / 2.6, y / 2.6, 3, seed=sd + 7)
        fr = smooth(3.4, 0, d); keep = 1 - fr * smooth(.42, .72, clump + .22 * (rnd - .5)) * (.35 + .6 * rnd); H = H * keep + (rnd - .5) * (.5 + 1.1 * fr)
        upper = (d >= face) & (d < face + 9) & (fbm(u / 6.0 + 9, y / 4.0, 2, seed=sd + 10) > .16)                          # a second tier here and there, set back in the turf
        cap = self.top(u, y, headwall); q = fbm(u / 6.0 + 9, y / 4.0, 2, seed=sd + 10); H = np.where(upper, cap + .25 + 2.3 * smooth(.16, .42, q) * (.55 + .45 * rnd), H); k |= upper & (headwall | (y < -.6))
        lo = np.where(upper, cap - 1.5, np.minimum(self.land(u, y), 0) - .8)
        over = (np.abs(u) < HALF + .9) & (y > 0); lo = np.where(over & ~upper, np.maximum(lo, np.interp(np.abs(u), [0, 2, 3.6, 4.8, HALF, 6.4], [7.4, 7.3, 6.9, 6.2, 4.6, 1.5])), lo)
        k &= H > lo + .3; P, F, tint, cp = prisms(c[k], v[k], lo[k], H[k], sd, lambda a, b, z: lean(a, b, z * smooth(.5, 5, np.maximum(np.abs(a) - HALF, z - CROWN)), sd))
        V = self.world(P[:, 0], P[:, 1], P[:, 2]); F = F if self.k > 0 else F[:, ::-1]
        me = T.MeshData(V, [F], {"tint": tint, "low": smooth(3, 0, P[:, 2])}); return me.build(self.col, self.name + "_Columns", self.rock, sharp_deg=30)

    def crags(self):
        """Broken colonnades standing out of the headland's flank at two or three levels, as lava flows do."""
        sd = self.seed + 60; c, v = lattice(-190, 170, -26, 30, sd, 1.05); u, y = c.T; k = (np.abs(u) > 36) & (np.abs(u) + 1.5 * np.maximum(y, 0) < 185); c, v, u, y = c[k], v[k], u[k], y[k]; g = self.land(u, y); e = .5 * (self.land(u, y + 2) - self.land(u, y - 2))
        lev = 6.6; f = g / lev + .5 * fbm(u / 40, y / 40, 3, seed=sd + 1); band = f - np.floor(f); r = rand2(np.round(u * 31).astype(np.int64), np.round(y * 37).astype(np.int64), sd + 2)
        k = (g > 2) & (e > .5) & (band < .62) & (fbm(u / 17, y / 30, 3, seed=sd + 3) > -.16); H = g + (1 - band / .62) * (2.6 + 2.2 * fbm(u / 5, y / 5, 2, seed=sd + 4)) + 1.1 * r - .1
        P, F, tint, cp = prisms(c[k], v[k], g[k] - 2.0, np.maximum(H, g + .2)[k], sd, lambda a, b, z: (.05 * np.sin(a / 9) * z, .04 * np.cos(a / 13) * z)); print("CRAGS", int(k.sum()), flush=True)
        return T.MeshData(self.world(P[:, 0], P[:, 1], P[:, 2]), [F], {"tint": tint, "low": 0 * tint + .3}).build(self.col, self.name + "_Crags", self.rock, sharp_deg=34)

    def top(self, u, y, headwall):
        """Turf surface over the rock: just under the tops of the columns at the edge, climbing into the headland."""
        sd = self.seed; H = crest(u, y, sd); d = np.maximum(self.depth(u, y, True), 0); land = self.land(u, y)
        w = np.maximum.reduce([smooth(9, 24, d), smooth(26, 38, np.abs(u)), smooth(-34, -47, y)]); up = H - .25 + .42 * np.maximum(d - 2.5, 0) + 1.0 * fbm(u / 4.2, y / 4.2, 4, seed=sd + 11) * smooth(1, 6, d)
        z = up * (1 - w) + np.maximum(land + .15, np.where(w > .98, land - .3, -99)) * w
        return np.where((y > .5) & (np.abs(u) < 11), np.maximum(z, CROWN + 2.6 - .35 * np.maximum(np.abs(u) - 7, 0)), z)        # never down into the bore

    def cap(self, reach, headwall):
        g = .33; u = np.arange(-40, 40.01, g); y = np.arange(-reach - 2, 27 if headwall else .1, g); U, Y = np.meshgrid(u, y, indexing="ij"); d = self.depth(U, Y, headwall); Z = self.top(U, Y, headwall)
        lip = 1.5 + 1.3 * fbm(U / 1.8, Y / 1.8, 3, seed=self.seed + 12); Z = Z - 1.1 * smooth(lip + 1.0, lip, d) + .10 * fbm(U / .8, Y / .8, 3, seed=self.seed + 13)
        dx, dy = lean(U, Y, np.clip(Z, 0, 9) * smooth(7, 1, d), self.seed); n = len(y); i, j = np.meshgrid(np.arange(len(u) - 1), np.arange(n - 1), indexing="ij"); q = (i * n + j).ravel(); F = np.c_[q, q + n, q + n + 1, q + 1]
        F = F[((d > lip) & (headwall | (Y < -.8))).ravel()[F].all(1)]; F = F if self.k > 0 else F[:, ::-1]; e = np.hypot(*np.gradient(Z, g)); V = self.world(U + dx, Y + dy, Z)
        rk = smooth(.75, 1.5, e + .5 * fbm(U / 1.5, Y / 1.5, 3, seed=self.seed + 14)); gr = (1 - rk) * smooth(-.1, .35, fbm(U / 3, Y / 3, 3, seed=self.seed + 15))
        return T.MeshData(V.reshape(-1, 3), [F], {"rock": rk.ravel(), "grass": gr.ravel() * .6, "moss": ((1 - rk) - gr * .6).ravel()}).build(self.col, self.name + "_Turf", T.material("lava"))

    def rubble(self, reach):
        """Lengths of fallen column and blocks, thickest under the broken bays."""
        r = np.random.default_rng(self.seed + 3); src = []
        for i in range(7):
            c = np.zeros((1, 2)); a = np.radians(60 * np.arange(6)) + r.uniform(-.2, .2, 6); v = np.stack([np.cos(a), np.sin(a)], -1)[None] * R * r.uniform(.8, 1.1, (1, 6, 1)); L = r.uniform(.6, 2.1)
            P, F, tint, _ = prisms(c, v, np.array([-L / 2]), np.array([L / 2]), i, lambda a, b, z: (0 * a, 0 * b)); low = np.concatenate([np.arange(12)[None, ::-1][:, [0, i, i + 1, i + 2]] for i in (1, 3, 5, 7, 9)])
            src.append(T.MeshData(P[:, [2, 0, 1]], [np.r_[F, low]], {"tint": tint, "low": tint * 0 + .5}).build(self.col, f"{self.name}_Block{i}", self.rock, sharp_deg=30))
        out = []; n = 420; side = r.choice([-1, 1], n); y = -reach * r.uniform(0, 1, n) ** 1.25 - .4; w = np.array([float(corridor(np.array([b]), a, self.seed)[0]) for a, b in zip(side, y)]); u = side * np.maximum(w + .5 - 2.6 * r.uniform(0, 1, n) ** 1.8, 6.6 + .8 * r.uniform(0, 1, n))
        p = self.world(u, y, 0 * u); p[:, 2] = self.near.height(p[:, 0], p[:, 1]); big = r.uniform(0, 1, n) ** 2.2
        for q, b, d in zip(p, big, w - np.abs(u)):
            o = bpy.data.objects.new(f"{self.name}_Fall", src[r.integers(7)].data); k = .22 + .95 * b; o.location = q + [0, 0, .16 * k + .5 * max(0, .7 - d) * r.uniform(0, 1)]; o.rotation_euler = (r.uniform(0, 6.3), r.normal(0, .35), r.uniform(0, 6.3)); o.scale = (k, k * r.uniform(.8, 1.2), k); self.col.objects.link(o); out.append(o)
        for o in src:
            bpy.data.objects.remove(o)
        return out
