"""The headland tunnel's mouths, built into the Norway rock: broken cliff around the bore, an arch of cut granite, low retaining walls,
snow on every ledge, icicles, lanterns, drifted snow and wet tracks that carry on inside. Coordinates at a mouth: u right, z up, o out into the open."""
import math, random
import bpy
import numpy as np
from mathutils import Vector
import dress, layout as P
import tunnel_theme as tt
from terrain_core import facets, fbm, smooth


class Mouth:
    def __init__(self, surf, s, d):
        t = surf.seg.tunnels[0]; self.b = tt.Bore(surf, tt.plan(surf, t)); self.s, self.d = s, d; one = np.array([float(s)])
        U, Z, _ = self.b.outline(one); self.U, self.Z = U[0], Z[0]; self.surf = surf
        y = float(np.squeeze(surf.frame(s)["yaw"])); self.yaw = y; self.f = np.array([-math.sin(y), math.cos(y), 0.]) * d
        self.o0 = self.b.world(one, np.zeros((1, 1)), np.zeros((1, 1)))[0, 0]; self.r = np.array([math.cos(y), math.sin(y), 0.])

    def at(self, u, z, o):
        u, z, o = np.broadcast_arrays(*(np.asarray(q, float) for q in (u, z, o)))
        return self.o0 + u[..., None] * self.r + z[..., None] * np.array([0, 0, 1.]) + o[..., None] * self.f


def obj(name, V, F, mats, col, idx=None, smooth_=False, attrs=None):
    me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(V).reshape(-1, 3).tolist(), [], [tuple(map(int, f)) for f in F])
    for m in mats:
        me.materials.append(m)
    if idx is not None:
        me.polygons.foreach_set("material_index", idx)
    me.polygons.foreach_set("use_smooth", [smooth_] * len(me.polygons))
    for k, a in (attrs or {}).items():
        me.attributes.new(k, "FLOAT", "POINT").data.foreach_set("value", np.asarray(a, np.float32).ravel())
    o = bpy.data.objects.new(name, me); col.objects.link(o); return o


def quads(a, b, flip=False):
    i, j = np.meshgrid(np.arange(a - 1), np.arange(b - 1), indexing="ij"); k = (i * b + j).ravel(); q = np.c_[k, k + b, k + b + 1, k + 1]; return q[:, ::-1] if flip else q


def block(c, half, axes, rnd, ch=.035):
    """A hammered granite block: chamfered box, corners pushed about."""
    V, F = [], []; X, Y, Z = axes
    for sz in (-1, 1):
        for k in (0, 1):
            e = ch if (k == (sz > 0)) else 0; h = sz * (half[2] - (0 if (k == (sz > 0)) else ch))
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                V.append(c + X * (sx * (half[0] - e) + rnd.uniform(-.014, .014)) + Y * (sy * (half[1] - e) + rnd.uniform(-.014, .014)) + Z * (h + rnd.uniform(-.01, .01)))
    for r in range(3):
        F += [(r * 4 + i, r * 4 + (i + 1) % 4, r * 4 + 4 + (i + 1) % 4, r * 4 + 4 + i) for i in range(4)]
    F += [(3, 2, 1, 0), (12, 13, 14, 15)]
    return V, F


def snow_cap(V, F, M, c, half, axes, rnd, thick):
    """A rounded pillow of snow on top of a block row."""
    X, Y, Z = axes; g = np.linspace(-1, 1, 7); n = len(V)
    for a in g:
        for b in g:
            k = max(0., 1 - max(abs(a), abs(b)) ** 6); V.append(c + X * a * half[0] * 1.05 + Y * b * half[1] * 1.10 + Z * (half[2] - .015 + thick * k ** .5 * (1 + rnd.uniform(-.12, .12))))
    q = quads(7, 7) + n; F += q.tolist(); M += [1] * len(q)


def build(surf, land, s, d, col, rock, gain, seed):
    m = Mouth(surf, s, d); rnd = random.Random(seed); out = []; up = np.array([0, 0, 1.]); stone = dress.mat("NOR_Granite", (.165, .163, .160), .86, noise=.45); snow = dress.mat("NOR_SnowCap", (.78, .82, .88), .6)
    U, Z = m.U, m.Z; cu, top = (U.max() + U.min()) / 2, Z.max(); half = (U.max() - U.min()) / 2; c = np.array([cu, top * .40]); nm = f"NOR_Mouth{seed}"
    # 1. the cliff around the hole: starts at the arch, breaks forward in blocks, runs back into the hill on every side
    ang = np.linspace(-.52, math.pi + .52, 150); q = np.unwrap(np.arctan2(Z - c[1], U - c[0])); rad = np.interp(np.clip(ang, q[0], q[-1]), q, np.hypot(U - c[0], Z - c[1]))
    low = c[1] / np.maximum(-np.sin(np.minimum(ang, 0) * (ang < 0) + (math.pi - ang) * (ang > math.pi)), 1e-3); rad = np.where((ang < 0) | (ang > math.pi), np.maximum(rad, half + .1), rad)
    t = np.linspace(0, 1, 62) ** 1.25; A, T = np.meshgrid(ang, t); R = rad[None] + .30 + T * (15.5 + 3 * fbm(A * 1.3 + seed, 0 * A, 3, seed=6)); x, z = c[0] + np.cos(A) * R, c[1] + np.sin(A) * R; z = np.maximum(z, -1.6)
    # where the real cliff stands behind every point: the surround follows it, so that there is no edge between the two
    gu, go = np.linspace(cu - 24, cu + 24, 97), np.linspace(4, -44, 97); GU, GO = np.meshgrid(gu, go, indexing="ij"); W = m.at(GU, 0 * GU, GO); H = np.maximum.accumulate(land.height(W[..., 0], W[..., 1]) - m.o0[2], axis=1)
    face = np.stack([np.interp(np.linspace(-2, 24, 53), h + np.arange(97) * 1e-6, go) for h in H]); fu, fz = np.clip((x - gu[0]) / .5, 0, 95.99), np.clip((z + 2) / .5, 0, 51.99); a_, b_ = fu.astype(int), fz.astype(int); ru, rz = fu - a_, fz - b_
    o_land = (face[a_, b_] * (1 - ru) + face[a_ + 1, b_] * ru) * (1 - rz) + (face[a_, b_ + 1] * (1 - ru) + face[a_ + 1, b_ + 1] * ru) * rz
    grow = smooth(0, .12, T); rel = .95 * facets(x / 3.8 + seed, z / 3.1, 21 + seed, .8) + .42 * facets(x / 1.25, z / 1.0 + seed, 22, .7) + .5 * fbm(x / 6 + seed, z / 5, 4, seed=23) + .09 * fbm(x / .5, z / .5, 3, seed=24)
    edge = T + .16 * fbm(x / 3.1, z / 3.1, 3, seed=27); to = smooth(.02, .42, edge); o = .12 * (1 - to) + np.minimum(o_land, 1.) * to + grow * rel + .55 * to - 2.4 * smooth(.55, .9, edge)
    Pn = m.at(x, z, o); n = np.cross(np.gradient(Pn, axis=0), np.gradient(Pn, axis=1)); n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9); flip = (n @ m.f).mean() < 0; n = -n if flip else n
    lie = smooth(.60, .80, n[..., 2] + .16 * fbm(x / .8, z / .8, 3, seed=26)); zero = 0 * x
    out.append(obj(nm + "_Rock", Pn, quads(*x.shape, flip=flip), [rock], col, smooth_=True, attrs=dict(rock=1 - lie, snow=lie, scree=zero, moss=zero, grass=zero, sand=zero, wet=.35 * smooth(.25, 0, T), retaining=zero, road_d=zero + 6.)))
    # 2. arch of cut blocks, each a little different, carried round the lining
    V, F, M = [], [], []; k0, k1 = np.searchsorted(-Z * 0 + np.arange(len(Z)), 0), len(Z) - 1; arc = np.r_[0, np.cumsum(np.hypot(np.diff(U), np.diff(Z)))]; nb = 2 * int(arc[-1] / 1.15) // 2 + 1
    def add(cen, hf, ax, cap=0.):
        v, f = block(cen, hf, ax, rnd); b = len(V); V.extend(v); F.extend([tuple(b + i for i in g) for g in f]); M.extend([0] * len(f))
        if cap:
            snow_cap(V, F, M, cen, hf, ax, rnd, cap)
    for i in range(nb):
        a = (i + .5) / nb * arc[-1]; w = arc[-1] / nb; p = np.array([np.interp(a, arc, U), np.interp(a, arc, Z)]); e = np.array([np.interp(a + .1, arc, U), np.interp(a + .1, arc, Z)]) - np.array([np.interp(a - .1, arc, U), np.interp(a - .1, arc, Z)]); e /= np.hypot(*e); no = np.array([e[1], -e[0]])
        dp = .66 + rnd.uniform(-.05, .09) + (.16 if i == nb // 2 else 0); q = p + no * (dp / 2 + .015); pr = .56 + rnd.uniform(-.05, .05) + (.08 if i == nb // 2 else 0)
        ax = (m.r * e[0] + up * e[1], m.f, m.r * no[0] + up * no[1]); cen = m.at(q[0], q[1], pr - .55)
        add(cen, (w / 2 - .012, .55, dp / 2), ax, .13 if no[1] > .72 else 0.)
    # 3. dry-laid retaining walls lead the road in; they step down and end in the snow bank
    for sd in (-1, 1):
        for i in range(13):
            o1 = 1.0 + i * .82; h = 2.5 - .17 * i + rnd.uniform(-.1, .1); z0 = -.5; g = abs(cu + sd * half) + .55
            while z0 < h - .15:
                hh = rnd.uniform(.19, .27); top_ = z0 + 2 * hh >= h - .15; j = rnd.uniform(-.09, .09)
                add(m.at(cu + sd * (half + .62 + .10 * (z0 + hh) + .045 * i) + rnd.uniform(-.03, .03), z0 + hh, o1 + j), (.40, .41 + rnd.uniform(-.015, .03), hh - .006), (m.r, m.f, up), .15 if top_ else 0.); z0 += 2 * hh
    out.append(obj(nm + "_Stone", V, F, [stone, snow], col, M))
    # 4. icicles hang where meltwater runs off the crown
    ice = bpy.data.materials.get("NOR_Ice")
    if ice is None:
        ice = bpy.data.materials.new("NOR_Ice"); ice.use_nodes = True; b = ice.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.62, .74, .80, 1); b.inputs["Roughness"].default_value = .12; b.inputs["IOR"].default_value = 1.31; b.inputs["Transmission Weight"].default_value = .55
    V, F = [], []
    for i in range(70):
        a = arc[-1] * min(max(rnd.gauss(.5, .15), .2), .8); L = rnd.uniform(.12, .5) * (1.9 if rnd.random() < .16 else 1); p = np.interp(a, arc, U), np.interp(a, arc, Z); oo = rnd.uniform(.32, .52); r0 = .018 + .035 * L; n0 = len(V)
        if p[1] - L < 4.7 and abs(p[0] - cu) < half - .9:
            L = max(.1, p[1] - 4.8)
        for z_, k in ((.06, 1.5), (0, 1.), (-.35 * L, .72), (-.7 * L, .4), (-L, .05)):
            for h in range(7):
                q = h / 7 * math.tau; V.append(m.at(p[0] + math.cos(q) * r0 * k, p[1] + z_, oo + math.sin(q) * r0 * k))
        F += [(n0 + r * 7 + h, n0 + r * 7 + (h + 1) % 7, n0 + r * 7 + 7 + (h + 1) % 7, n0 + r * 7 + 7 + h) for r in range(4) for h in range(7)]
    out.append(obj(nm + "_Ice", V, F, [ice], col, smooth_=True))
    # 5. snow blown a few metres in along both walls, thinning to nothing
    V, F = [], []
    for sd in (-1, 1):
        oo = np.linspace(2.5, -15, 60); w = np.linspace(0, 1, 9); O, W = np.meshgrid(oo, w, indexing="ij"); fade = smooth(-15, -1, O); wid = (.25 + 1.15 * fade) * (1 + .3 * fbm(O / 1.7 + 9 * sd, 0 * O, 3, seed=41 + seed))
        z = (.30 * fade) * (1 - W) ** 1.3 * (1 + .5 * fbm(O / 1.1, W * 3 + sd, 3, seed=42)) - .035 * W - .02; n0 = len(V); V += m.at(cu + sd * (half + .05 - W * wid), z, O).reshape(-1, 3).tolist(); F += (quads(60, 9, flip=(sd * d) < 0) + n0).tolist()
    out.append(obj(nm + "_Drift", V, F, [bpy.data.materials["NOR_PloughSnow"]], col, smooth_=True))
    # 6. wet tyre tracks and slush go in with the traffic and dry out over 45 m
    V, F, al = [], [], []
    for lane in (-1.75, 1.75):
        for w in (-.80, .80):
            S = np.linspace(0, 45, 91) * -d + s; k = np.linspace(-1, 1, 7); SS, K = np.meshgrid(S, k, indexing="ij"); far = np.abs(SS - s) / 45; wd = .24 * (1 + .18 * fbm(SS / 1.3, 0 * SS + lane + w, 3, seed=51)); p = np.asarray(surf.point(SS.ravel(), (lane + w + K * wd).ravel())).reshape(-1, 3); p[:, 2] += .004
            n0 = len(V); V += p.tolist(); F += (quads(91, 7, flip=d < 0) + n0).tolist(); al += ((1 - np.abs(K) ** 3) * (1 - far) ** 1.2 * np.clip(.85 + .8 * fbm(SS / 2.2, K + lane, 3, seed=52), 0, 1)).ravel().tolist()
    w = bpy.data.materials.get("NOR_WetTrack")
    if w is None:
        w = bpy.data.materials.new("NOR_WetTrack"); w.use_nodes = True; t_ = w.node_tree; b = t_.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.012, .012, .013, 1); b.inputs["Roughness"].default_value = .16; a = t_.nodes.new("ShaderNodeAttribute"); a.attribute_name = "wetness"; x_ = t_.nodes.new("ShaderNodeMath"); x_.operation = "MULTIPLY"; x_.inputs[1].default_value = .8; t_.links.new(a.outputs[2], x_.inputs[0]); t_.links.new(x_.outputs[0], b.inputs["Alpha"])
    out.append(obj(nm + "_Tracks", V, F, [w], col, smooth_=True, attrs=dict(wetness=al)))
    # 7. a lantern on each side of the arch, warm on the wet stone
    iron, glow = dress.mat("NOR_Iron", (.03, .03, .032), .5, .8), dress.mat("NOR_LampGlow", (1., .60, .28), .4, emit=34 * gain)
    for sd in (-1, 1):
        u = cu + sd * (half + 1.05); B, G = dress.Beams(), dress.Beams(); q = lambda du, z, o_: m.at(u + du, z, o_)
        B.add(q(0, 3.45, .2), q(0, 3.45, 1.0), .05); B.add(q(0, 3.1, .3), q(0, 3.43, .85), .04); B.add(q(0, 3.42, .95), q(0, 3.34, .95), .24); G.add(q(0, 3.33, .95), q(0, 3.06, .95), .15); B.add(q(0, 3.05, .95), q(0, 3.0, .95), .2)
        out += [B.obj(nm + f"_Bracket{sd}", col, iron), G.obj(nm + f"_Lantern{sd}", col, glow)]
        l = bpy.data.lights.new(nm + "_Light", "POINT"); l.energy, l.color, l.shadow_soft_size = 150 * gain, dress.WARM, .12; o_ = bpy.data.objects.new(nm + f"_Light{sd}", l); o_.location = q(-sd * .1, 3.15, 1.25); o_.visible_camera = False; col.objects.link(o_); out.append(o_)
    return out
