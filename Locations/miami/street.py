"""Boulevard, signal, road wear, litter, cloud shadows and the cruise ship of the Miami lap. Functions take the Place; s along the lane, u to the right."""
import math
import bpy
import numpy as np
import lap, geo, road_build

E, W = lap.ease, lap.W
FRONT = 19.6                                                      # hotel fronts; the pavement runs from the kerb to here
PASTEL = ((.80, .56, .47), (.55, .71, .66), (.83, .76, .56), (.58, .66, .76), (.84, .80, .73), (.77, .60, .62), (.66, .74, .60), (.84, .68, .46))


# ---------------------------------------------------------------- materials
def bleach(m, a, b):
    """Turn the stretch a..b (metres along the UV) of an asphalt material into an old concrete deck: tined slabs, tarred joints, tyre-grey lanes."""
    n = road_build.N(m.node_tree); bsdf = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED"); L = m.node_tree.links
    uv = n.node("ShaderNodeUVMap"); uv.uv_map = "UVMap"; sp = n.node("ShaderNodeSeparateXYZ"); L.new(uv.outputs[0], sp.inputs[0]); x, y = sp.outputs[0], sp.outputs[1]
    on = n.mul(n.step(a - .02, a + .02, y), n.step(b + .02, b - .02, y)); cell = n.m("DIVIDE", y, 6.0); f = n.m("FRACT", cell); d = n.mul(n.m("MINIMUM", f, n.inv(f)), 6.0)
    slab = n.node("ShaderNodeTexWhiteNoise"); cx = n.node("ShaderNodeCombineXYZ"); n.put(cx.inputs[0], n.m("FLOOR", cell)); n.put(cx.inputs[1], n.m("FLOOR", n.m("DIVIDE", n.add(x, 1.825), 3.65))); L.new(cx.outputs[0], slab.inputs["Vector"])
    big, mid, fine = n.noise(.5, 6., .66), n.noise(3.1, 6., .7), n.noise(130., 2.)
    c = n.gain((.40, .375, .325), n.mul(n.lerp(.80, 1.14, slab.outputs["Value"]), n.lerp(.68, 1.26, big), n.lerp(.80, 1.18, mid), n.lerp(.86, 1.12, fine)))
    c = n.gain(c, n.lerp(1., .58, n.mul(n.attr("wear"), n.lerp(.55, 1.2, n.noise(1., 3., .6, n.rc(.1, 4.))))))
    c = n.gain(c, n.lerp(1., .42, n.mul(n.attr("oil"), n.step(.34, .66, n.noise(1.9, 5., .65)))))
    ragged = n.mul(n.m("SUBTRACT", n.noise(5., 4., .7), .5), .10); tar = n.step(.075, .045, n.add(d, ragged)); gap = n.step(.012, .006, d)
    c = n.mix(c, (.022, .021, .020), n.mul(tar, n.step(.30, .42, n.noise(.6, 2.)))); c = n.mix(c, (.006, .006, .006), gap)
    crack = n.voronoi(.42, "DISTANCE_TO_EDGE", None).outputs["Distance"]; c = n.gain(c, n.lerp(1., .35, n.mul(n.step(.006, .001, crack), n.step(.52, .60, big))))
    old = bsdf.inputs["Base Color"].links[0].from_socket
    cut = n.node("ShaderNodeTexWhiteNoise"); cz = n.node("ShaderNodeCombineXYZ"); n.put(cz.inputs[0], n.m("FLOOR", n.m("DIVIDE", n.add(x, 5.475), 1.825))); n.put(cz.inputs[1], n.m("FLOOR", n.m("DIVIDE", y, 8.7))); L.new(cz.outputs[0], cut.inputs["Vector"]); pick = n.split(cut.outputs["Color"])
    old = n.gain(old, n.lerp(1., n.lerp(.50, 1.22, pick[1]), n.step(.86, .861, cut.outputs["Value"])))                    # rectangular repairs of different ages
    old = n.gain(old, n.mul(n.lerp(.70, 1.20, n.step(.30, .70, n.noise(.075, 5., .62))), n.lerp(.80, 1.12, n.step(.3, .7, n.noise(.9, 5., .7, n.rc(.06, 2.2)))), n.lerp(1., .70, n.attr("wear"))))
    L.new(n.mix(old, c, on), bsdf.inputs["Base Color"])
    r = bsdf.inputs["Roughness"]; ro = r.links[0].from_socket if r.links else r.default_value; L.new(n.lerp(ro, n.lerp(.86, .62, tar), on), r)
    return m


def sunburnt(m):
    """Real verges in June: olive and straw, not lawn green; the sand is grey shell grit."""
    b = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED"); i = b.inputs["Base Color"]
    if i.links and "MIA_burnt" not in m:
        n = road_build.N(m.node_tree); old = i.links[0].from_socket; k = n.noise(.33, 5., .66); k2 = n.noise(2.7, 5., .7); m.node_tree.links.new(n.gain(n.gain(old, (1.22, .84, .80)) if False else n.mix(old, n.mix((.060, .062, .024), (.19, .155, .075), n.mul(n.step(.34, .66, k), n.lerp(.5, 1.2, k2))), .62), n.lerp(.72, 1.12, k2)), i); m["MIA_burnt"] = 1
    return m


def decal(name, col, rough, scale, lo, hi, stretch=1., gloss=.4):
    """Stain or film: the mesh attribute `a` times ragged noise is its cover."""
    m = bpy.data.materials.get("MIA_D_" + name)
    if m:
        return m
    m = bpy.data.materials.new("MIA_D_" + name); m.use_nodes = True; t = m.node_tree; n = road_build.N(t); b = next(q for q in t.nodes if q.type == "BSDF_PRINCIPLED") if any(q.type == "BSDF_PRINCIPLED" for q in t.nodes) else t.nodes.new("ShaderNodeBsdfPrincipled")
    uv = n.node("ShaderNodeUVMap"); uv.uv_map = "UVMap"; mp = n.node("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, stretch, 1); t.links.new(uv.outputs[0], mp.inputs[0])
    k = n.noise(scale, 6., .68, mp.outputs[0]); a = n.attr("a"); cover = n.mul(a, n.step(lo, hi, n.add(k, n.mul(n.m("SUBTRACT", a, .5), .35))))
    t.links.new(n.gain(col, n.lerp(.7, 1.25, n.noise(scale * 4.3, 3.))), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = rough; b.inputs["Specular IOR Level"].default_value = gloss
    n.put(b.inputs["Alpha"], cover); out = next((q for q in t.nodes if q.type == "OUTPUT_MATERIAL"), None) or t.nodes.new("ShaderNodeOutputMaterial"); t.links.new(b.outputs[0], out.inputs[0]); return m


class Film:
    """Collects grids of (s, u, alpha) laid on a surface."""
    def __init__(self):
        self.v, self.a, self.uv, self.f, self.n = [], [], [], [], 0

    def grid(self, P, S, U, A):
        i, j = S.shape; k = np.arange(i * j).reshape(i, j) + self.n; self.v.append(P.reshape(-1, 3)); self.a.append(A.ravel()); self.uv.append(np.c_[U.ravel(), S.ravel()]); self.n += i * j
        self.f.append(np.stack([k[:-1, :-1], k[:-1, 1:], k[1:, 1:], k[1:, :-1]], -1).reshape(-1, 4))

    def build(self, name, mat, col):
        v, f, uv = np.concatenate(self.v), np.concatenate(self.f), np.concatenate(self.uv); me = bpy.data.meshes.new(name); me.from_pydata(v.tolist(), [], f.tolist()); me.materials.append(mat)
        me.attributes.new("a", "FLOAT", "POINT").data.foreach_set("value", np.concatenate(self.a).astype(np.float32)); l = me.uv_layers.new(name="UVMap"); l.data.foreach_set("uv", uv[f.ravel()].astype(np.float32).ravel())
        me.shade_smooth(); me.update()
        if me.polygons[0].normal.z < 0:
            me.flip_normals()
        o = bpy.data.objects.new(name, me); o.visible_shadow = False; col.objects.link(o); return o


# ---------------------------------------------------------------- road wear
def wear(P):
    rng = np.random.default_rng(311); kinds = {k: Film() for k in ("tyre", "oil", "tar", "patch", "sand", "rust")}
    zone = lambda s: not (lap.MOUTH - 4 < s < lap.EXIT + 4)

    def band(kind, sf, s0, s1, line, half, lift=.0042, step=.7, amp=1., across=4, fade=2.):
        s = np.linspace(s0, s1, max(4, int((s1 - s0) / step) + 1)); w = np.linspace(-1, 1, across + 1); S = np.repeat(s[:, None], across + 1, 1); U = line(s)[:, None] + half * w[None]
        q = np.minimum(s - s0, s1 - s) / fade; A = np.clip(q, 0, 1)[:, None] * (1 - np.abs(w)[None] ** 3) * amp; X = np.asarray(sf.point(np.mod(S, lap.LAP), U)) + np.floor(S / lap.LAP)[..., None] * sf.c.step; X = X.copy(); X[..., 2] += lift; kinds[kind].grid(X, S, U, A)
    for sf in P.surf:
        ego = sf is P.surf[0]
        for _ in range(46):                                       # braking and swerving marks, always in pairs, most of them old and faint
            s = rng.uniform(0, lap.LAP - 40)
            if not zone(s) or not zone(s + 26):
                continue
            L, u, dr, a = rng.uniform(7, 30), rng.choice([-W, 0, W]) + rng.normal(0, .3), rng.normal(0, .5), rng.uniform(.25, .75)
            for k in (-.79, .79):
                band("tyre", sf, s, s + L * rng.uniform(.8, 1), lambda q, k=k: u + k + dr * ((q - s) / 20) ** 2, .11, amp=a)
        ln = lap.LINE if ego else lap.LAP - lap.LINE - 7
        for u in (-W, 0, W):                                      # rubber and drips before the stop line
            for k in (-.79, .79):
                for _ in range(3):
                    L = rng.uniform(9, 26); b = ln - rng.uniform(.5, 5); d = rng.normal(0, .12); band("tyre", sf, b - L, b, lambda q, k=k, d=d: 0 * q + u + k + d, .12, amp=rng.uniform(.3, .7), fade=5.)
            band("oil", sf, ln - 24, ln - .6, lambda q: 0 * q + u, .55, amp=.95, fade=7.)
        for _ in range(60):
            s, r = rng.uniform(0, lap.LAP - 5), rng.uniform(.12, .5)
            if zone(s):
                band("oil", sf, s, s + 3 * r, lambda q, u=rng.choice([-W, 0, W]) + rng.normal(0, .22): 0 * q + u, r, step=.15, amp=rng.uniform(.5, 1), fade=r)
        for _ in range(26):                                       # hand-laid sealant that wanders along and across the lanes
            s, u, L = rng.uniform(0, lap.LAP - 40), rng.uniform(-5, 5), rng.uniform(6, 32); p = rng.uniform(0, 6, 3)
            if zone(s) and zone(s + L):
                band("tar", sf, s, s + L, lambda q: u + .22 * np.sin(q * .55 + p[0]) + .10 * np.sin(q * 1.7 + p[1]) + .04 * np.sin(q * 5 + p[2]), .045, step=.25, across=2, fade=.3)
        for s in np.r_[rng.uniform(0, lap.MOUTH - 6, 9), rng.uniform(lap.EXIT + 6, lap.BR0 - 2, 14), rng.uniform(lap.BR1 + 4, lap.LAP - 2, 16)]:
            u0, u1 = sorted(rng.choice([-5.4, -1.85, 1.85, 5.5], 2, replace=False)); u = np.linspace(u0, u1, 16); p = rng.uniform(0, 6, 2); c = s + .10 * np.sin(u * 1.3 + p[0]) + .04 * np.sin(u * 5 + p[1])
            S = c[:, None] + np.array([-.05, .05])[None]; U = np.repeat(u[:, None], 2, 1); X = np.array(sf.point(np.mod(S, lap.LAP), U)); X[..., 2] += .0044; kinds["tar"].grid(X, S, U, np.ones_like(S))
        for side, u, half in ((1, 8.25, .62), (-1, -6.55, .42)):    # sand and shell grit swept to the kerbs
            for _ in range(38):
                s = rng.uniform(0, lap.LAP - 30); L = rng.uniform(5, 24)
                if zone(s) and zone(s + L):
                    band("sand", sf, s, s + L, lambda q: 0 * q + u + rng.normal(0, .02), half, amp=rng.uniform(.5, 1), fade=3.)
        for s in np.linspace(lap.BR0, lap.BR1, 7) if ego else lap.LAP - np.linspace(lap.BR0, lap.BR1, 7):     # finger joints of the bridge spans, rust bleeding from the steel
            for ds, h, kd, a in ((0, .05, "tar", 1.), (.0, .42, "rust", .8)):
                u = np.linspace(-6.6, 8.4, 24); w = np.array([-1, -.4, .4, 1.]); S = s + ds + h * w[None] + 0 * u[:, None]; U = np.repeat(u[:, None], 4, 1); X = np.array(sf.point(S, U)); X[..., 2] += .0040 if kd == "rust" else .0050; kinds[kd].grid(X, S, U, np.repeat((a * (1 - w * w * .8))[None], len(u), 0))
    for u in (6.1, 7.95):
        for q in np.arange(lap.BLV0 - 12, lap.LINE - 14, 11.):
            band("tyre", P.surf[0], q, q + 14, lambda v, u=u: 0 * v + u + .05 * np.sin(v / 7), .30, amp=.62, fade=2.5)
    mats = dict(tyre=decal("tyre", (.017, .017, .018), .7, 2.6, .34, .62, .25), oil=decal("oil", (.014, .012, .010), .34, 3.2, .36, .60, 1., .6), tar=decal("tar", (.012, .012, .013), .42, 9., .10, .30, 1., .6),
                patch=None, sand=decal("sand", (.47, .40, .30), .95, 1.7, .40, .72, .4, .2), rust=decal("rust", (.16, .065, .025), .9, 2.4, .42, .74, .3, .2))
    for k, f in kinds.items():
        if f.n and mats[k]:
            f.build("MIA_Wear_" + k, mats[k], P.one)
    paint(P)


def paint(P):
    """Red bus lane with worn lettering and bicycle marks on the outer shoulder of the boulevard."""
    sf = P.surf[0]; f = Film(); s = np.arange(lap.BLV0 - 12, lap.LINE - 3, .8); w = np.linspace(5.72, 8.36, 9); S, U = np.meshgrid(s, w, indexing="ij"); X = np.array(sf.point(S, U)); X[..., 2] += .0030; f.grid(X, S, U, np.ones_like(S) * .97)
    f.build("MIA_BusLane", decal("buslane", (.185, .046, .034), .85, 1.1, .30, .56, .35, .25), P.one)
    glyph = dict(B="1111 1001 1110 1001 1111", U="1001 1001 1001 1001 0110", S="0111 1000 0110 0001 1110", O="0110 1001 1001 1001 0110", N="1001 1101 1011 1001 1001", L="1000 1000 1000 1000 1111", Y="1001 1001 0110 0110 0110")
    g = Film()
    for s0 in np.arange(lap.BLV0 + 6, lap.LINE - 26, 44.):
        for word, ds in (("ONLY", 4.6), ("BUS", 0.)):              # read from the wheel: the first word lies nearer
            x = 7.04 - len(word) * .56 / 2
            for i, ch in enumerate(word):
                for r, row in enumerate(glyph[ch].split()):
                    for c, on in enumerate(row):
                        if on == "1":
                            a, b = np.meshgrid(s0 + ds + (4 - r) * .5 + np.array([0, .5]), x + i * .56 + c * .115 + np.array([0, .115]), indexing="ij"); Q = np.array(sf.point(a, b)); Q[..., 2] += .0046; g.grid(Q, a, b, np.ones_like(a))
    g.build("MIA_BusText", decal("whitepaint", (.62, .60, .55), .7, 7., .18, .36, 1., .3), P.one)


# ---------------------------------------------------------------- pavement, hotels, terraces
def boulevard(P):
    import buildings as B, vegetation_scatter as vs
    rng = np.random.default_rng(88); a, b = lap.BLV0 - 8, lap.BLV1 + 26; g = geo.Geo(); sf = P.surf[0]
    base = lambda s: np.asarray(sf.point(s, 0 * s + 9.44))[..., 2]
    e = np.linspace(a, b, int((b - a) / 1.9)); us = [9.46, 11.9, 14.4, 17., FRONT + 1.]
    for s0, s1 in zip(e, e[1:]):                                  # salt-worn paving bays, each a little off level
        for u0, u1 in zip(us, us[1:]):
            if u0 < 10 and rng.random() < .0:
                continue
            q = np.array([s0 + .007, s1 - .007]); x, y, h = P.land.axis(q); z = base(q) + rng.normal(0, .003) + .012; w = np.array([u0 + .006, u0 + .02, u1 - .02, u1 - .006])
            g.grid(np.stack([np.c_[x + v * np.cos(h), y + v * np.sin(h), z - d - (.012 * (v - 9.4))] for v, d in zip((w[0], w[0], w[1], w[2], w[3], w[3]), (.3, .01, 0, 0, .01, .3))], 1), "path")
    P.one.objects.link(bpy.data.objects.new("MIA_Pavement", g.mesh("MIA_Pavement", P.mats)))
    kit = B.Kit("miablv", seed=61, route=P.cam_path.tolist()); s = lap.BLV0 + 1.; P.fronts = []; names = ("LUNARA", "SEA GRAPE", "MARLOW", "CORALINE", "THE PALMETTO", "AVALINA", "TRADEWIND", "SOL Y SAL", "HALCYON")
    import stores; shops = stores.Street("mia", seed=17); P.shops = shops; ask = {1: "icecream", 3: "surf", 5: "ventanita"}
    i = 0
    while s < lap.BLV1 + 4:
        w = float(rng.uniform(15.5, 22)); fl = int(rng.choice([3, 3, 4, 5])); c = s + w / 2; x, y, h = (float(q) for q in P.land.axis(c)); X, Y = x + FRONT * math.cos(h), y + FRONT * math.sin(h); z = float(base(np.array([c]))[0]) - .10
        yaw = B.face(X, Y, x, y)
        if i in ask:
            sh = shops.add(ask[i], at=(X, Y, z + .10), yaw=yaw); q = shops.over(kit, "deco_hotel", sh, floors=fl, tint=PASTEL[i % 8]); w = float(q.width); P.fronts.append((X, Y, yaw, w, float(q.height))); s += w + 1.2; i += 1; continue
        q = kit.add("deco_hotel", at=(X, Y, z), yaw=yaw, width=w, depth=24., floors=fl, tint=PASTEL[i % 8], sign=names[i % 9], wear=float(rng.uniform(.9, 1.4)), clutter=False)
        P.fronts.append((X, Y, yaw, w, float(q.height))); k = lambda v, d=0.: (X + v * math.cos(yaw) + d * math.sin(yaw), Y + v * math.sin(yaw) - d * math.cos(yaw), z + .10)
        kit.part("street_awning", at=k(0), yaw=yaw, w=2.8, d=3.4)
        for v in (-w * .33, w * .33):
            kit.part("pavement", at=k(v, 1.1), yaw=yaw, kind="tables", seed=i * 3 + int(v > 0), w=min(4.5, w * .28))
        kit.part("pavement", at=k(w * .16, .5), yaw=yaw, kind="planter", seed=i, w=1.6); kit.part("pavement", at=k(-w * .15, .8), yaw=yaw, kind="board", seed=i, w=1.)
        if i % 3 == 1:
            kit.part("pavement", at=k(w * .45, 8.4), yaw=yaw + math.pi / 2, kind="scooter", seed=i, w=3.)
        s += w + float(rng.choice([.4, 1.8, 3.6])); i += 1
    for q, d, hh in ((342., 72, 46.), (398., 78, 62.), (452., 70, 38.)):   # apartment slabs behind the row
        x, y, h = (float(v) for v in P.land.axis(q)); X, Y = x + d * math.cos(h), y + d * math.sin(h); kit.add("condo", at=(X, Y, 2.2), yaw=B.face(X, Y, x, y), floors=int(hh / 3.2), width=30., tint=PASTEL[int(q) % 5])
    kit.build(P.one); P.kits.append(kit); c = P.at((lap.BLV0 + lap.BLV1) / 2, 0.); shops.build(P.one, camera=(float(c[0]), float(c[1]), 3.), season="summer"); shops.set_env(hour=17., grime=.6, gain=.5); umbrellas(P, rng)
    return kit


def umbrellas(P, rng):
    """Terrace parasols, square or round, some furled; cloth lets light through."""
    cols = ((.72, .70, .64), (.05, .22, .24), (.70, .30, .16), (.66, .60, .46), (.55, .10, .08)); mats = dict(P.mats)
    for i, c in enumerate(cols):
        m = bpy.data.materials.new("MIA_cloth%d" % i); m.use_nodes = True; n = road_build.N(m.node_tree); t = m.node_tree; t.nodes.clear(); d, tr, mx, o = (t.nodes.new("ShaderNode" + k) for k in ("BsdfDiffuse", "BsdfTranslucent", "MixShader", "OutputMaterial"))
        col = n.gain(c, n.lerp(.72, 1.1, n.noise(2.2, 5., .65))); t.links.new(col, d.inputs[0]); t.links.new(col, tr.inputs[0]); mx.inputs[0].default_value = .38; t.links.new(d.outputs[0], mx.inputs[1]); t.links.new(tr.outputs[0], mx.inputs[2]); t.links.new(mx.outputs[0], o.inputs[0]); mats["cloth%d" % i] = m
    me = []
    for i in range(7):
        g = geo.Geo(); g.tube([[0, 0, 0], [0, 0, 2.62]], .022, "alu", 8); g.box(-.24, .24, -.24, .24, 0, .07, "concrete_dark", .02); shut = i == 5; n = 8 if i % 2 else 4; r0 = .10 if shut else (1.35 if n == 8 else 1.65); q = np.arange(n) / n * math.tau + math.pi / n
        ring = lambda r, z: np.c_[r * np.cos(q), r * np.sin(q), np.full(n, z)]
        g.grid([ring(.012, 2.68), ring(r0 * .5, 2.52 if not shut else 2.1), ring(r0, 2.28 if not shut else 1.35), ring(r0 * 1.004, 2.12 if not shut else 1.3)], "cloth%d" % (i % 5), True); me.append(g.mesh("MIA_Parasol%d" % i, mats, 20))
    for X, Y, yaw, w, _ in P.fronts:
        for v in (-w * .40, -w * .27, w * .27, w * .40):
            if rng.random() < .8:
                d = 1.9 + rng.uniform(-.3, .4); o = bpy.data.objects.new("MIA_Parasol", me[int(rng.integers(0, 7))]); s, u = P.land.su(np.array([X + v * math.cos(yaw) + d * math.sin(yaw)]), np.array([Y + v * math.sin(yaw) - d * math.cos(yaw)]))
                o.location = (X + v * math.cos(yaw) + d * math.sin(yaw), Y + v * math.sin(yaw) - d * math.cos(yaw), float(lap.zc(s)[0]) + .06); o.rotation_euler = (rng.normal(0, .03), rng.normal(0, .03), rng.uniform(0, 6)); P.one.objects.link(o)


def crowd(P):
    """Guests and passers-by on the pavement, two crossing groups, cyclists in the shared lane. Path ends lie between or behind the hotels."""
    import people
    at = lambda s, u: P.at(np.array([float(s)]), np.array([float(u)]))[0]; up = lambda s, u: [*at(s, u)[:2], float(lap.zc(s)) + .02]
    walk = [up(306, 34), up(309, 15.6)] + [up(s, 15.6 + .5 * math.sin(s / 9)) for s in range(316, 486, 8)] + [up(492, 17), up(495, 34)]
    A = people.loop_walkers(walk, width=2.6, per_100m=5.5, seed=21, season="summer") + people.loop_groups(walk, n=3, seed=6, season="summer", side=.5)
    idle, chat = [], []
    for i, (X, Y, yaw, w, _) in enumerate(P.fronts):
        k = lambda v, d: (X + v * math.cos(yaw) + d * math.sin(yaw), Y + v * math.sin(yaw) - d * math.cos(yaw)); s = float(P.land.su(np.array([X]), np.array([Y]))[0][0]); z = float(lap.zc(s)) + .02
        idle.append((*k(1.5, 1.0 + i % 3 * .4), z, yaw + math.pi + .5)); (chat if i % 2 else idle).append((*k(-w * .20, 2.9), z, yaw + 2.2, 3) if i % 2 else (*k(-w * .24, 2.6), z, yaw + 2.6))
    A += people.plan_idle(idle, seed=5, season="summer", poses=("wait", "phone", "coffee", "hips")) + people.chat_groups(chat, seed=8)
    q = lap.LINE + 3.5; r0, r1 = lap.RED
    A += people.loop_crosswalk(up(q, 9.9), up(q, -8.1), width=2.6, n=6, t_green=r0 + .8, t_clear=r1 - .3, seed=4, season="summer", approach=16.)
    A += people.loop_crosswalk(up(q, -11.4), up(q, -29.6), width=2.6, n=4, t_green=r0 + .8, t_clear=r1 - .3, seed=9, season="summer", approach=16.)
    ride = [[*np.asarray(P.surf[0].point(float(s), 7.6))] for s in range(270, 470, 8)] + [up(474, 10.5), up(488, 18), up(494, 34)]
    A += people.loop_riders(ride, "bicycle", n=4, seed=3, season="summer"); people.check(A); return A


# ---------------------------------------------------------------- signal, signs, poles, cables
def text(g, txt, x, z, size, mat, y):
    import bpy as _b
    c = _b.data.curves.new("t", "FONT"); c.body = txt; c.size = size; c.align_x = "CENTER"; c.align_y = "CENTER"; o = _b.data.objects.new("t", c); dg = _b.context.evaluated_depsgraph_get(); me = o.to_mesh(); v = np.array([q.co[:] for q in me.vertices]); f = [tuple(p.vertices) for p in me.polygons]
    g.add(np.c_[v[:, 0] + x, np.full(len(v), y), v[:, 1] + z], f, mat); o.to_mesh_clear(); _b.data.objects.remove(o); _b.data.curves.remove(c)


def signals(P):
    """Mast arms over both carriageways: three-lens heads, a camera, street-name blade, controller cabinet. Red and green lenses are separate objects switched by time."""
    glow = {}
    for k, c, p in (("red", (1., .045, .02), 7.), ("green", (.02, 1., .42), 5.), ("amber", (1., .40, .02), 7.)):
        m = bpy.data.materials.new("MIA_SignalLamp_" + k); m.use_nodes = True; q = m.node_tree.nodes["Principled BSDF"]; q.inputs["Base Color"].default_value = (*(np.array(c) * .25), 1); q.inputs["Emission Color"].default_value = (*c, 1); q.inputs["Emission Strength"].default_value = p; glow[k] = m
    yellow = bpy.data.materials.new("MIA_signal_yellow"); yellow.use_nodes = True; q = yellow.node_tree.nodes["Principled BSDF"]; q.inputs["Base Color"].default_value = (.60, .34, .03, 1); q.inputs["Roughness"].default_value = .5
    mats = dict(P.mats, yel=yellow, **glow); g = geo.Geo(); h, lift = 5.75, 7.0
    g.tube([[0, 0, -.2], [0, 0, 3.5], [0, 0, 6.9]], [.17, .15, .13], "galv", 14); g.tube([[0, 0, 6.2], [-4, 0, 6.65], [-9.5, 0, 6.85], [-15.2, 0, 6.9]], [.11, .095, .075, .055], "galv", 12); g.box(-.34, .34, -.34, .34, -.2, .10, "concrete", .04)
    heads = (-6.4, -10.05, -13.7)
    for x in heads:
        g.box(x - .19, x + .19, -.16, .10, h, h + 1.08, "yel", .03); g.box(x - .30, x + .30, .10, .12, h - .12, h + 1.20, "black", .0); g.tube([[x, -.02, h + 1.05], [x, 0, 6.8]], .025, "galv", 6)
        for i in range(3):
            zz = h + .20 + .34 * i; q = np.linspace(-.35, math.pi + .35, 9); g.grid([[[x + .15 * math.cos(v), -.16, zz + .15 * math.sin(v)] for v in q], [[x + .15 * math.cos(v), -.36, zz + .15 * math.sin(v)] for v in q]], "yel"); g.tube([[x, -.155, zz], [x, -.165, zz]], .13, "screen", 14)
    g.box(-3.4, -1.1, -.03, .03, 6.75, 7.2, "gel_navy", .01); g.tube([[-8.2, 0, 6.8], [-8.2, 0, 7.35]], .02, "galv", 6); g.box(-8.29, -8.11, -.42, 0, 7.3, 7.44, "ship_white", .02); g.box(.6, 1.35, .3, .95, -.1, 1.55, "alu", .03)
    g.box(-.12, .12, -.30, -.16, 1.0, 1.25, "yel", .02); text(g, "BAYFRONT DR", -2.25, 6.975, .30, "ship_white", -.032); mast = g.mesh("MIA_Mast", mats); lens = {}
    for i, k in ((0, "green"), (1, "amber"), (2, "red")):
        q = geo.Geo()
        for x in heads:
            q.tube([[x, -.168, h + .20 + .34 * i], [x, -.180, h + .20 + .34 * i]], .125, k, 16)
        lens[k] = q.mesh("MIA_Lens_" + k, mats)
    t = np.mod((P.FR + P.f0()) / 30., 60.); red = (t >= lap.RED[0]) & (t < lap.RED[1]); amb = (t >= lap.RED[0] - 4) & (t < lap.RED[0]); on = dict(red=red, amber=amb, green=~red & ~amb)
    for kk in (-1, 0, 1, 2):                                      # real objects, not in the shared lap, because their lamps switch
        for s, u, turn, side in ((lap.LINE + 8.6, 10.5, 0., 1), (lap.LINE - 2., -29.9, math.pi, -1)):
            x, y, a = (float(v) for v in P.land.axis(s)); loc = (x + u * math.cos(a) + kk * P.land.step[0], y + u * math.sin(a) + kk * P.land.step[1], float(lap.zc(s)) + .04)
            for me, hid in ((mast, None), *((lens[k], ~on[k]) for k in on)):
                o = bpy.data.objects.new(me.name, me); o.location = loc; o.rotation_euler.z = a + turn; P.root.objects.link(o)
                if hid is not None:
                    P.keyhide(o, hid)


def signs(P):
    """Speed, bridge, parking, bus-stop and wayfinding signs on ordinary posts, a camera mast, utility poles with sagging wires, traffic cones and litter."""
    rng = np.random.default_rng(404); mats = dict(P.mats)
    for k, c in (("signgreen", (.01, .12, .055)), ("signwhite", (.66, .66, .62)), ("signblue", (.015, .08, .30)), ("signyellow", (.70, .42, .02)), ("signred", (.45, .02, .02)), ("cone", (.75, .13, .02)), ("card", (.35, .25, .15)), ("cup", (.70, .70, .67)), ("frond", (.23, .155, .08))):
        m = bpy.data.materials.new("MIA_" + k); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; n = road_build.N(m.node_tree); m.node_tree.links.new(n.gain(c, n.lerp(.72, 1.08, n.noise(3., 5., .7))), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .55; mats[k] = m

    def stand(me, s, u, turn=0., z=None):
        p = P.at(s, u); o = bpy.data.objects.new(me.name, me); o.location = (p[0], p[1], p[2] if z is None else float(lap.zc(s)) + z); o.rotation_euler.z = float(P.land.axis(s)[2]) + turn; o.rotation_euler.x = rng.normal(0, .012); P.one.objects.link(o)

    def panel(name, w, h, back, lines, z=2.2, posts=1, shape=None):
        g = geo.Geo()
        for x in ((0.,) if posts == 1 else (-w * .32, w * .32)):
            g.tube([[x, .04, -.3], [x, .04, z + h]], .03 if posts == 1 else .06, "galv", 8)
        g.box(-w / 2, w / 2, -.012, .008, z, z + h, back, .0)
        g.box(-w / 2 + .03, w / 2 - .03, -.0135, -.0125, z + .03, z + .036, "signwhite" if back != "signwhite" else "black"); g.box(-w / 2 + .03, w / 2 - .03, -.0135, -.0125, z + h - .036, z + h - .03, "signwhite" if back != "signwhite" else "black")
        for t, zz, sz, c in lines:
            text(g, t, 0, z + zz * h, sz, c, -.0145)
        return g.mesh("MIA_Sign_" + name, mats)
    sp = panel("speed", .61, .76, "signwhite", (("SPEED", .84, .15, "black"), ("LIMIT", .66, .15, "black"), ("40", .30, .40, "black"))); way = panel("way", 3.4, 1.7, "signgreen", (("South Beach", .72, .44, "signwhite"), ("Port   2nd Right", .30, .36, "signwhite")), 2.4, 2)
    bridge = panel("bridge", .75, .6, "signyellow", (("BRIDGE", .68, .16, "black"), ("MAY BE SLICK", .34, .085, "black"))); bus = panel("bus", .46, .6, "signblue", (("BUS", .70, .19, "signwhite"), ("STOP", .32, .15, "signwhite"))); tow = panel("tow", .31, .46, "signwhite", (("NO", .8, .10, "signred"), ("STOPPING", .58, .055, "signred"), ("ANY TIME", .36, .05, "signred")), 2.1)
    stop = panel("stophere", .61, .76, "signwhite", (("STOP", .84, .14, "black"), ("HERE ON", .64, .11, "black"), ("RED", .34, .24, "signred")), 1.6)
    for me, s, u in ((sp, 34., 10.6), (sp, 742., 10.6), (way, 806., 13.2), (bridge, 494., 10.5), (bus, 424., 10.3), (tow, 340., 10.2), (tow, 392., 10.2), (tow, 458., 10.2), (stop, 477.5, 10.2), (sp, 326., 10.2), (tow, 70., 10.5), (tow, 790., 10.5)):
        stand(me, s, u)
    g = geo.Geo(); g.tube([[0, 0, -.3], [0, 0, 8.4]], [.10, .07], "galv", 10); g.box(-.10, .10, -.5, -.05, 8.05, 8.25, "ship_white", .03); g.ball((.35, 0, 8.1), .14, "black"); g.tube([[0, 0, 8.3], [.35, 0, 8.3]], .025, "galv", 6); g.box(-.25, .25, .1, .4, 1.1, 1.9, "alu", .02); g.box(-.4, .4, -.02, .5, 7.2, 7.24, "tower_blue"); cam = g.mesh("MIA_Camera", mats)
    for s, u in ((58., 11.2), (762., 11.4), (308., 13.)):
        stand(cam, s, u)
    # bus shelter
    g = geo.Geo()
    for x in (-1.9, 1.9):
        for y in (0, 1.25):
            g.box(x - .04, x + .04, y - .04, y + .04, 0, 2.45, "alu", .01)
    g.box(-2.1, 2.1, -.35, 1.45, 2.45, 2.56, "alu", .03); g.box(-1.86, 1.86, 1.24, 1.26, .25, 2.3, "tower_blue"); g.box(-1.3, .9, .75, 1.1, .42, .48, "teak", .01); g.box(1.2, 1.84, 1.1, 1.22, .5, 2.2, "gel_blue", .02); sh = g.mesh("MIA_Shelter", mats); stand(sh, 431., 11.1, -math.pi / 2, .02)
    # utility poles across the opposing verge, leaning, with drooping wires
    ps, tops = [s for s in np.arange(706., lap.LAP + 60, 31.)], []
    g = geo.Geo(); g.tube([[0, 0, -.6], [0, 0, 5], [0, 0, 10.6]], [.17, .15, .11], "concrete_dark", 10); g.box(-1.15, 1.15, -.06, .06, 9.7, 9.83, "teak", .01); g.tube([[.33, 0, 7.6], [.33, 0, 8.5]], .19, "galv", 10)
    for x in (-1.05, 0., 1.05):
        g.tube([[x, 0, 9.83], [x, 0, 10.02]], .04, "black", 6)
    pole = g.mesh("MIA_Pole", mats)
    for s in ps:
        q = s % lap.LAP
        if q > lap.MOUTH - 10 and q < lap.BR1:
            tops.append(None); continue
        k = math.floor(s / lap.LAP); x, y, h = (float(v) for v in P.land.axis(s)); u = -30.6; p = np.array([x + u * math.cos(h), y + u * math.sin(h), float(P.land.profile(np.array([q]), np.array([u]))[0])]); tops.append((p, h))
        if s < lap.LAP + 40:
            o = bpy.data.objects.new("MIA_Pole", pole); o.location = p; o.rotation_euler = (rng.normal(0, .02), rng.normal(0, .02), h); P.one.objects.link(o) if k < 1 or q < 90 else None
    g = geo.Geo()
    for a, b in zip(tops, tops[1:]):
        if a and b:
            for off, z in ((-1.05, 10.02), (0., 10.02), (1.05, 10.02), (.12, 7.9), (.12, 7.4)):
                t = np.linspace(0, 1, 12); A = a[0] + [off * math.cos(a[1]), off * math.sin(a[1]), z]; Bp = b[0] + [off * math.cos(b[1]), off * math.sin(b[1]), z]; L = A[None] * (1 - t)[:, None] + Bp[None] * t[:, None]; L[:, 2] -= (.55 if z > 9 else .8) * 4 * t * (1 - t); g.tube(L, .011 if z > 9 else .024, "black", 5, False)
    P.one.objects.link(bpy.data.objects.new("MIA_Wires", g.mesh("MIA_Wires", mats)))
    # litter: cups, paper, cardboard, shed fronds; cones round a repair on the far shoulder
    g = geo.Geo(); g.tube([[0, 0, 0], [0, 0, .11]], [.028, .042], "cup", 9); cup = g.mesh("MIA_Cup", mats); g = geo.Geo(); r = rng.uniform(-.012, .03, 9); g.grid(np.array([[[.10 * (i - 1), .075 * (j - 1), .012 + r[i * 3 + j]] for j in range(3)] for i in range(3)]), "cup"); paper = g.mesh("MIA_Paper", mats)
    g = geo.Geo(); g.grid(np.array([[[.26 * (i - 1), .2 * (j - 1), .02 + .05 * abs(i - 1)] for j in range(3)] for i in range(3)]), "card"); card = g.mesh("MIA_Card", mats)
    g = geo.Geo(); m = 15; L = 2.6; yy = np.linspace(0, L, m); zc = .05 + .10 * np.sin(yy / L * math.pi); g.tube(np.c_[.18 * np.sin(yy), yy, zc], np.linspace(.03, .006, m), "frond", 5)
    for i in range(3, m):
        for sd in (-1, 1):
            c = np.array([.18 * math.sin(yy[i]), yy[i], zc[i]]); l = .55 * math.sin(min(1, (i - 1) / 6) * 1.57) * (1 - .6 * i / m); d = np.array([sd * l, l * .55, -zc[i] * .7]); w = np.array([0, .028, 0]); g.add([c - w, c + w, c + d + w * .2, c + d - w * .2], [(0, 1, 2, 3)], "frond")
    fr = g.mesh("MIA_Frond", mats, 60); g = geo.Geo(); g.box(-.19, .19, -.19, .19, 0, .03, "black", .01); g.tube([[0, 0, .03], [0, 0, .22]], [.145, .112], "cone", 14, False); g.tube([[0, 0, .22], [0, 0, .36]], [.112, .083], "signwhite", 14, False); g.tube([[0, 0, .36], [0, 0, .7]], [.083, .03], "cone", 14); cone = g.mesh("MIA_Cone", mats)
    sf = P.surf[0]
    for i in range(210):
        s = rng.uniform(0, lap.LAP)
        if lap.MOUTH - 3 < s < lap.EXIT + 3:
            continue
        me = (cup, paper, card, fr, paper, fr)[int(rng.integers(0, 6))]; kerb = rng.random() < .45 or lap.BR0 - 3 < s < lap.BR1 + 3; o = bpy.data.objects.new(me.name, me)
        if kerb and me is not fr:
            o.location = np.asarray(sf.point(s, rng.uniform(7.9, 8.6))); o.location.z += .005
        else:
            o.location = P.at(s, rng.choice([rng.uniform(10, 13.4), rng.uniform(-11, -8.4)])); o.location.z += .02
            if lap.BR0 - 6 < s < lap.BR1 + 6 or lap.BLV0 - 8 < s < lap.BLV1 + 26:
                continue
        o.rotation_euler = (math.pi / 2 if me is cup else 0, 0, rng.uniform(0, 6.28)); o.scale = (rng.uniform(.8, 1.3),) * 3; P.near.objects.link(o)
    for i, s in enumerate(np.arange(786., 806., 4.)):
        o = bpy.data.objects.new("MIA_Cone", cone); o.location = np.asarray(sf.point(s, 6.1 + .35 * i)); o.rotation_euler.z = i; P.one.objects.link(o)


# ---------------------------------------------------------------- cloud shadows
def cloud_shadows(P):
    """A sheet high above that only shadow rays see. It drifts 6.5 m/s against the drive and its pattern closes over (lap + drift), so frame 1800 repeats frame 0."""
    v = 6.5; per = P.land.lap + 60 * v; m = bpy.data.materials.new("MIA_CloudShade"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = road_build.N(t); m["p992_nohaze"] = True
    tc = n.node("ShaderNodeTexCoord").outputs["Object"]; sp = n.node("ShaderNodeSeparateXYZ"); t.links.new(tc, sp.inputs[0]); a = n.mul(sp.outputs[1], math.tau / per); R = per / math.tau; cv = n.node("ShaderNodeCombineXYZ")
    n.put(cv.inputs[0], n.mul(n.m("COSINE", a), R)); n.put(cv.inputs[1], n.mul(n.m("SINE", a), R)); n.put(cv.inputs[2], sp.outputs[0])
    big = n.noise(1 / 210., 5., .52, cv.outputs[0]); shade = n.step(.535, .625, big); tr = n.node("ShaderNodeBsdfTransparent"); out = n.node("ShaderNodeOutputMaterial")
    t.links.new(n.mix((1, 1, 1), (.20, .22, .25), shade), tr.inputs[0]); t.links.new(tr.outputs[0], out.inputs[0])
    sun = next(o for o in bpy.data.objects if o.type == "LIGHT" and o.data.type == "SUN" and "un" in o.name); d = sun.matrix_world.to_quaternion() @ __import__("mathutils").Vector((0, 0, 1)); H = 1100.; f = P.land.dir; s0 = P.CLOUD0
    me = bpy.data.meshes.new("MIA_CloudShade"); q = 7000.; me.from_pydata([(-q, -q, 0), (q, -q, 0), (q, q, 0), (-q, q, 0)], [], [(0, 1, 2, 3)]); me.materials.append(m); o = bpy.data.objects.new("MIA_CloudShade", me); P.root.objects.link(o)
    o.rotation_euler.z = math.atan2(-f[0], f[1]); tt = (P.FR + P.f0()) / 30.; c = np.array([d.x / d.z * H, d.y / d.z * H])
    P.key(o, np.c_[c[0] - f[0] * (v * tt + s0), c[1] - f[1] * (v * tt + s0), 0 * tt + H], "location")
    for k in ("camera", "diffuse", "glossy", "transmission", "volume_scatter"):
        setattr(o, "visible_" + k, False)


# ---------------------------------------------------------------- cruise ship at the port, 290 m long
def cruise(mats):
    g = geo.Geo(); L, B = 290., 34.; geo.hull(g, L, B, 9.5, 8., "ship_white", "ship_white", "deck", .10, 40, .92, .10, .8, 1.2); r = np.random.default_rng(5); z = 9.4
    g.box(-B / 2 - .06, B / 2 + .06, -L * .47, L * .30, 3.2, 4.0, "gel_navy")
    for k in range(10):                                            # balcony decks: slab, recessed cabin glass, dividers
        y0, y1, w = -L * .455 + k * 1.0, L * .335 - k * 3.4 - (6 if k > 7 else 0), B - .4 - (3.4 if k > 8 else 0); z1 = z + 2.85; g.box(-w / 2, w / 2, y0, y1, z, z + .32, "ship_white", .1); g.box(-w / 2 + 1.6, w / 2 - 1.6, y0 + 1.4, y1 - 1.4, z + .3, z1 + .02, "tower_glass" if k else "ship_white")
        for x in (-1, 1):
            g.box(x * (w / 2 - .06) - .03, x * (w / 2 - .06) + .03, y0 + 2, y1 - 3, z + .35, z + 1.35, "tower_blue" if k > 1 else "ship_white")
            for y in np.arange(y0 + 3, y1 - 4, 5.6):
                g.box(*sorted((x * (w / 2 - 1.7), x * (w / 2 - .1))), y - .07, y + .07, z + .3, z1, "ship_white")
        z = z1
    for x in (-1, 1):                                              # tenders under the promenade deck
        for y in np.arange(-L * .33, L * .22, 14.5):
            g.box(*sorted((x * (B / 2 - .5), x * (B / 2 + 2.6))), y, y + 11, 11.6, 13.4, "ship_white", .7); g.box(*sorted((x * (B / 2 - .3), x * (B / 2 + 2.5))), y + .3, y + 10.7, 13.4, 14.7, "cone_" if "cone_" in mats else "box4", .5)
    g.box(-B / 2 - 1.4, B / 2 + 1.4, L * .22, L * .245, z - 5.6, z - 2.9, "tower_glass", .3); g.box(-13, 13, L * .10, L * .22, z, z + 3, "ship_white", .5); g.box(-7.5, 7.5, -L * .30, -L * .20, z, z + 13, "gel_navy", 1.5, .72); g.box(-5, 5, -L * .285, -L * .225, z + 13, z + 14.5, "black", .3)
    g.tube([[0, L * .14, z + 3], [0, L * .14, z + 15]], [.5, .15], "ship_white", 8); g.ball((-6, L * .06, z + 5), 2.6, "ship_white", 16); g.ball((6, L * .06, z + 5), 2.6, "ship_white", 16); g.box(-12, 12, -L * .12, L * .03, z, z + .8, "gel_blue"); g.tube([[9, -L * .14, z], [13, -L * .16, z + 7], [6, -L * .19, z + 10], [-7, -L * .17, z + 6], [-10, -L * .13, z]], .75, "box4", 8)
    return g.mesh("MIA_Cruise", mats)
