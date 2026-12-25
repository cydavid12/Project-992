"""Second pass of the Amalfi lap: worn road, gutter dust, rock nets, dry plants, lemon terraces, street life, sea life. Hooks into place.py / dress.py."""
import math, random
import bpy
import numpy as np
import layout
from dress import mesh, simple, leaf_material, masonry

smooth = layout.smooth


# ------------------------------------------------------------------ surfaces
def _link_after(t, sock, fn):
    """Put fn(source socket or colour) between a shader input and whatever feeds it."""
    src = sock.links[0].from_socket if sock.links else tuple(sock.default_value)[:3]
    out = fn(src); t.links.new(out, sock)


def sun_road(m, tracks=True):
    """Bleached, patched, dusty asphalt: UV is (metres right of the centre line, metres along)."""
    from terrain_mat import NT
    t = m.node_tree; nt = NT(t); uv = nt("ShaderNodeUVMap", 0); sp = nt("ShaderNodeSeparateXYZ", None, None, _0=uv); u, v = sp.outputs[0], sp.outputs[1]; P = nt("ShaderNodeTexCoord", "Object")
    R = layout.surface().length / (2 * math.pi); ang = nt.m("DIVIDE", v, R); ring = nt("ShaderNodeCombineXYZ", 0, None, _0=u, _1=nt.mul(nt.m("COSINE", ang), R), _2=nt.mul(nt.m("SINE", ang), R))      # the lap bent into a ring: the wear closes with it
    N = lambda sc, d=4.0, st=(1, 1), r=.6: nt("ShaderNodeTexNoise", 0, None, Vector=nt.v("MULTIPLY", ring, (sc * st[0], sc * st[1], sc * st[1])), Scale=1.0, Detail=d, Roughness=r)
    big, midn, fine, run = N(.085, 5), N(.55, 5), N(6.0, 4), N(.9, 4, (3.2, .16))
    a = nt.m("ABSOLUTE", nt.sub(nt.m("ABSOLUTE", u), 1.5)); wheel = nt.ramp(nt.m("ABSOLUTE", nt.sub(a, .74)), .34, .06)          # 1 in the four wheel tracks
    drip = nt.ramp(a, .42, .05); edge = nt.ramp(nt.add(nt.m("ABSOLUTE", u), nt.mul(nt.sub(midn, .5), 1.5)), 1.95, 3.15); mid_ = nt.ramp(nt.add(nt.m("ABSOLUTE", u), nt.mul(nt.sub(midn, .5), .5)), .42, .10)
    old = nt.ramp(big, .46, .56)
    def f(src):
        c = nt.v("MULTIPLY", src, nt("ShaderNodeMix", 1, dict(data_type="VECTOR"), _0=old, _4=(.86, .82, .77), _5=(2.35, 2.14, 1.84)))              # older, bleached stretches against newer ones
        c = nt.scale(c, nt.ramp(midn, .32, .68, .66, 1.24)); c = nt.scale(c, nt.ramp(run, .35, .65, .82, 1.14))
        c = nt.scale(c, nt.lerp(nt.mul(wheel, nt.ramp(run, .3, .6, .5, 1.0)), 1.0, .62)); c = nt.scale(c, nt.lerp(nt.mul(drip, nt.ramp(fine, .4, .7)), 1.0, .52))
        dust = nt.mul(nt.m("MAXIMUM", edge, nt.mul(mid_, .5)), nt.ramp(nt.add(nt.mul(fine, .5), nt.mul(midn, .5)), .36, .62, .25, .92))
        return nt.col(dust, c, nt.scale((.40, .335, .235), nt.ramp(fine, .3, .7, .75, 1.15)))
    bs = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED"); _link_after(t, bs.inputs["Base Color"], f); return m


def dusty(m, col=(.40, .335, .24)):
    """Kerb-side concrete under a film of blown limestone dust and needles."""
    from terrain_mat import NT
    t = m.node_tree; nt = NT(t); P = nt("ShaderNodeTexCoord", "Object"); a = nt("ShaderNodeTexNoise", 0, None, Vector=P, Scale=1.3, Detail=6.0, Roughness=.65); b = nt("ShaderNodeTexNoise", 0, None, Vector=P, Scale=26.0, Detail=3.0)
    k = nt.ramp(nt.add(nt.mul(a, .8), nt.mul(b, .25)), .40, .60, .2, .95); bs = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    _link_after(t, bs.inputs["Base Color"], lambda s: nt.col(nt.mul(nt.ramp(b, .62, .70), k), nt.col(k, s, col), (.085, .055, .028))); return m


def weathered_wall(m):
    """Parapet: lichen rosettes, black drip stains below the cap, pale scrapes and paint from cars at bumper height. UV = (across, along)."""
    from terrain_mat import NT
    t = m.node_tree; nt = NT(t); P = nt("ShaderNodeTexCoord", "Object"); sp = nt("ShaderNodeSeparateXYZ", None, None, _0=nt("ShaderNodeUVMap", 0)); h, s = sp.outputs[0], sp.outputs[1]
    n = lambda v, sc, d=4.0, r=.6: nt("ShaderNodeTexNoise", 0, None, Vector=v, Scale=sc, Detail=d, Roughness=r)
    hs = nt("ShaderNodeCombineXYZ", 0, None, _0=nt.mul(h, 34.0), _1=nt.mul(s, .55)); dr = nt("ShaderNodeCombineXYZ", 0, None, _0=nt.mul(h, .7), _1=nt.mul(s, 7.0))
    band = nt.mul(nt.ramp(h, .92, .98), nt.ramp(h, 1.16, 1.08)); zone = nt.ramp(n(nt("ShaderNodeCombineXYZ", 0, None, _1=s), .10, 3.0), .55, .62)
    scrape = nt.mul(nt.mul(band, zone), nt.ramp(n(hs, 1.0, 3.0), .50, .60)); drip = nt.mul(nt.ramp(n(dr, 1.0, 3.0), .54, .68), nt.ramp(h, .75, 1.15)); lic = nt.mul(nt.ramp(n(P, 9.0, 5.0, .7), .60, .66), nt.ramp(n(P, .8, 3.0), .48, .58))
    bs = next(q for q in t.nodes if q.type == "BSDF_PRINCIPLED")
    def f(c):
        c = nt.scale(c, nt.lerp(drip, 1.0, .46)); c = nt.col(nt.mul(lic, .8), c, nt.col(nt.ramp(n(P, 2.1), .45, .55), (.50, .50, .43), (.42, .25, .055))); return nt.col(nt.mul(scrape, .8), c, (.66, .63, .57))
    _link_after(t, bs.inputs["Base Color"], f); return m


def rusty(m):
    from terrain_mat import NT
    t = m.node_tree; nt = NT(t); P = nt("ShaderNodeTexCoord", "Object"); a = nt("ShaderNodeTexNoise", 0, None, Vector=P, Scale=2.6, Detail=6.0, Roughness=.7); k = nt.ramp(a, .52, .60); bs = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    _link_after(t, bs.inputs["Base Color"], lambda s: nt.col(k, s, nt.col(nt.ramp(a, .60, .72), (.21, .085, .032), (.10, .038, .016)))); t.links.new(nt.lerp(k, .45, .9), bs.inputs["Roughness"]); return m


def macro_land(m, step):
    """The slopes: thin dry turf over pale stones instead of one smooth green."""
    from terrain_mat import NT
    from terrain_mat import Coords
    t = m.node_tree; nt = NT(t); C = Coords(nt, step[:2]); n = lambda sc, d, r=.62: C.noise(1 / sc, d, r, seed=20 + sc)
    g = nt.attr("grass"); a, b, c_ = n(.35, 7.0, .7), n(2.4, 6.0, .72), n(9.0, 4.0); st = nt.mul(nt.ramp(nt.add(nt.mul(a, .5), nt.mul(b, .5)), .50, .57), nt.ramp(g, .15, .45)); straw = nt.mul(nt.ramp(nt.add(nt.mul(a, .35), nt.mul(b, .65)), .40, .52), nt.ramp(g, .1, .4))
    bs = next(q for q in t.nodes if q.type == "BSDF_PRINCIPLED"); rk = nt.ramp(nt.attr("rock"), .35, .75); j1, j2 = n(.55, 7.0, .66), n(1.9, 7.0, .7); run = C.noise(1.6, 6, .66, squash=11, seed=41); red = n(.12, 4.0)
    def stone(c):
        """Limestone as it is: joints, black algae runs, rust-coloured seeps, freshly broken pale faces."""
        joint = nt.m("MAXIMUM", nt.ramp(nt.m("ABSOLUTE", nt.sub(j1, .5)), .020, .003), nt.mul(nt.ramp(nt.m("ABSOLUTE", nt.sub(j2, .5)), .022, .004), .7)); q = nt.scale(c, nt.ramp(j2, .32, .68, .66, 1.22)); q = nt.v("MULTIPLY", q, nt.col(nt.mul(nt.ramp(run, .52, .66), nt.ramp(red, .40, .55)), (1, 1, 1), (.40, .41, .42)))
        q = nt.v("MULTIPLY", q, nt.col(nt.mul(nt.ramp(red, .52, .64), nt.ramp(j1, .40, .60)), (1, 1, 1), (1.02, .72, .46))); return nt.col(rk, c, nt.scale(q, nt.lerp(joint, 1.0, .34)))
    def f(c):
        c = nt.col(nt.mul(straw, .62), c, nt.scale((.235, .185, .088), nt.ramp(c_, .3, .7, .6, 1.35))); return stone(nt.col(nt.mul(st, .80), c, nt.scale((.37, .33, .265), nt.ramp(c_, .3, .7, .62, 1.25))))
    _link_after(t, bs.inputs["Base Color"], f)


def materials(M):
    """Adds the sun-worn versions to dress.materials()."""
    import road_build
    def own(name, fn):
        q = bpy.data.materials.get("AM_" + name)
        if not q:
            q = road_build.material(name, "amalfi", 1.0).copy(); q.name = "AM_" + name; fn(q)
        return q
    for n in ("AsphaltWorn", "PatchAsphalt"):
        M[n] = own(n, sun_road)
    for n in ("Gutter", "Verge"):
        M[n] = own(n, dusty)
    def paint(m):                                                              # sun-chalked, cracked and rubbed off by tyres
        from terrain_mat import NT
        t = m.node_tree; nt = NT(t); P = nt("ShaderNodeTexCoord", "Object"); a = nt("ShaderNodeTexNoise", 0, None, Vector=P, Scale=14.0, Detail=6.0, Roughness=.72); b = nt("ShaderNodeTexNoise", 0, None, Vector=P, Scale=.7, Detail=3.0); bs = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
        _link_after(t, bs.inputs["Base Color"], lambda s: nt.col(nt.ramp(nt.add(nt.mul(a, .6), nt.mul(b, .5)), .52, .62, 0, .85), nt.v("MULTIPLY", s, (.90, .86, .78)), (.19, .175, .15)))
    M["PaintWhite"] = own("PaintWhite", paint)
    return M


# ------------------------------------------------------------------ rock nets
def nets(A):
    """Steel netting draped over the cut above the road, held by cables and plated bolts, with rust runs below the bolts."""
    from terrain_mat import NT
    surf, land = A.surf, A.land; m = bpy.data.materials.new("AM_Net"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); nt = NT(t); sp = nt("ShaderNodeSeparateXYZ", None, None, _0=nt("ShaderNodeUVMap", 0)); u, v = sp.outputs[0], sp.outputs[1]
    w = lambda q: nt.m("ABSOLUTE", nt.sub(nt.m("FRACT", nt.mul(q, 9.0)), .5)); d = nt.m("MINIMUM", w(nt.add(u, nt.mul(v, .62))), w(nt.sub(u, nt.mul(v, .62)))); wire = nt.ramp(d, .060, .045)
    nt("ShaderNodeOutputMaterial", None, None, Surface=nt("ShaderNodeMixShader", 0, None, _0=wire, _1=nt("ShaderNodeBsdfTransparent", 0), _2=nt("ShaderNodeBsdfPrincipled", 0, None, Base_Color=(.20, .185, .17), Metallic=.5, Roughness=.6)))
    steel = rusty(simple("AM_NetCable", (.22, .21, .20), .5, .6).copy()); steel.name = "AM_NetSteel"; CV, CF, n = [], [], 0
    def tube(p, r=.011):
        nonlocal n
        p = np.asarray(p); d_ = np.gradient(p, axis=0); d_ /= np.linalg.norm(d_, axis=1)[:, None]; a = np.cross(d_, [0, 0, 1.0]) + 1e-6; a /= np.linalg.norm(a, axis=1)[:, None]; b = np.cross(d_, a); k = len(p)
        for i in range(4):
            CV.append(p + r * (math.cos(i * math.pi / 2) * a + math.sin(i * math.pi / 2) * b))
        CF.extend((n + i * k + j, n + ((i + 1) % 4) * k + j, n + ((i + 1) % 4) * k + j + 1, n + i * k + j + 1) for i in range(4) for j in range(k - 1)); n += 4 * k
    for i, (s0, s1, hi) in enumerate(((216.0, 244.0, 11.0), (306.0, 348.0, 13.0), (424.0, 452.0, 10.0))):
        S = np.arange(s0, s1 + .1, .5); U = -np.linspace(4.0, 26, 120); rows = []
        for s in S:
            p = np.asarray(surf.point(np.full(120, s), U)); z = land.ground(p[:, 0], p[:, 1]); q = np.c_[p[:, :2], z]; arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; a = np.linspace(.7, hi, 34); rows.append(np.stack([np.interp(a, arc, q[:, k]) for k in range(3)], 1))
        R = np.stack(rows)
        for _ in range(2):                                                              # taut netting spans the hollows
            R[1:-1, 1:-1] = np.maximum(R[1:-1, 1:-1], (R[:-2, 1:-1] + R[2:, 1:-1] + R[1:-1, :-2] + R[1:-1, 2:]) / 4)
        gx, gy = np.gradient(R, axis=0), np.gradient(R, axis=1); N = np.cross(gx, gy); N /= np.linalg.norm(N, axis=2)[..., None]; N *= np.sign(N[..., 2:3] + 1e-9); R = R + N * .10
        a, b = R.shape[:2]; F = [(j * b + k, (j + 1) * b + k, (j + 1) * b + k + 1, j * b + k + 1) for j in range(a - 1) for k in range(b - 1)]; ob = mesh(f"AM_Net_{i}", R.reshape(-1, 3), F, m, A.lap, np.stack(np.meshgrid(S, np.linspace(.7, hi, b), indexing="ij"), -1).reshape(-1, 2)); ob.visible_shadow = False
        for k in range(0, b, 8):
            tube(R[:, k])
        for j in range(0, a, 8):
            tube(R[j])
            for k in range(0, b, 8):                                                      # plates
                c, nn = R[j, k] + N[j, k] * .02, N[j, k]; e = np.cross(nn, [0, 0, 1.0]); e /= np.linalg.norm(e); g = np.cross(nn, e); q = [c + x * e * .10 + y * g * .10 + z * nn for z in (0, .03) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] + [c + x * e * .025 + y * g * .025 + .10 * nn for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                CV.append(np.array(q)); CF.extend(tuple(n + o for o in f) for f in ((4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (8, 9, 10, 11), (4, 5, 9, 8), (5, 6, 10, 9), (6, 7, 11, 10), (7, 4, 8, 11))); n += 12
    mesh("AM_NetCables", np.concatenate(CV), CF, steel, A.lap)


# ------------------------------------------------------------------ plants of the dry slope
def _emit(name, V, F, tone, mats, mi=None, sm=False):
    me = bpy.data.meshes.new(name); me.from_pydata(np.concatenate(V).tolist(), [], np.concatenate(F).tolist()); me.attributes.new("tone", "FLOAT", "POINT").data.foreach_set("value", np.concatenate(tone).astype("f"))
    for m in mats:
        me.materials.append(m)
    if mi is not None:
        me.polygons.foreach_set("material_index", np.concatenate(mi).astype("i"))
    if sm:
        me.shade_smooth()
    me.update(); return me


def opuntia(name, seed, mats, n=26):
    """Prickly pear: flat pads growing out of pads, some with red fruit on the rim."""
    g = np.random.default_rng(seed); a, b = 14, 7; th, ph = np.meshgrid(np.arange(a) * 2 * np.pi / a, np.linspace(.04, np.pi - .04, b)); ball = np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], -1).reshape(-1, 3); BF = np.array([(y * a + x, y * a + (x + 1) % a, (y + 1) * a + (x + 1) % a, (y + 1) * a + x) for y in range(b - 1) for x in range(a)])
    V, F, T, MI, k = [], [], [], [], 0; pads = []
    for i in range(n):
        if i < 5:
            o = np.array([g.normal(0, .35), g.normal(0, .35), -.05]); up = np.array([g.normal(0, .35), g.normal(0, .35), 1.0])
        else:
            q = pads[int(g.integers(max(0, i - 13), i))]; an = g.uniform(-1.0, 1.0); o = q[0] + (q[1] * math.cos(an) * q[3] * 1.9 + q[2] * math.sin(an) * q[3] * .75); up = q[1] * math.cos(an) + q[2] * math.sin(an) + [g.normal(0, .25), g.normal(0, .25), .35]
        up = up / np.linalg.norm(up); sd = np.cross(up, g.normal(size=3)); sd /= np.linalg.norm(sd); r = g.uniform(.15, .24) * (1 if i < 14 else .8); pads.append((o, up, sd, r)); nn = np.cross(up, sd); c = o + up * r
        p = c + ball[:, :1] * sd * r * .74 + ball[:, 2:] * up * r * 1.08 + ball[:, 1:2] * nn * .019; V.append(p); F.append(BF + k); k += len(p); T.append(np.full(len(p), g.uniform(.3, .85))); MI.append(np.zeros(len(BF), int))
        if i > 9 and g.random() < .22:
            for an in g.uniform(-1, 1, int(g.integers(1, 5))):
                e = up * math.cos(an) + sd * math.sin(an) * .74; p = c + e * r * 1.12 + (ball * [.024, .024, .036]); V.append(p); F.append(BF + k); k += len(p); T.append(np.full(len(p), .5)); MI.append(np.ones(len(BF), int))
    return _emit(name, V, F, T, mats, MI, True)


def agave(name, seed, mats, n=34):
    """Century plant: a rosette of thick grey-green swords, the outer ones drooping."""
    g = np.random.default_rng(seed); V, F, T, MI, k = [], [], [], [], 0; t = np.linspace(0, 1, 9)
    for i in range(n):
        q = i / n; an = i * 2.39996; L = g.uniform(.85, 1.2) * (1.05 - .25 * q); el = .15 + 1.25 * q; r = t * L; dr = (1 - q) * g.uniform(.1, .45); x = r * math.cos(el) + .05; z = r * math.sin(el) + .25 * np.sin(t * np.pi) * (1 - q) * L - dr * t ** 3 * L; w = .085 * (np.sin(np.clip(t * 1.05 + .16, 0, 1) * np.pi) ** .7 + .02) * (1 - t ** 5)
        o = np.array([math.cos(an), math.sin(an), 0]); s = np.array([-math.sin(an), math.cos(an), 0]); c = o * x[:, None] + [0, 0, 1] * z[:, None]; v = np.concatenate([c - s * w[:, None] + [0, 0, .035], c - [0, 0, .012], c + s * w[:, None] + [0, 0, .035]]); f = np.array([(a_ * 9 + j, a_ * 9 + j + 1, (a_ + 1) * 9 + j + 1, (a_ + 1) * 9 + j) for a_ in (0, 1) for j in range(8)]); V.append(v); F.append(f + k); k += 27; T.append(np.tile(.3 + .5 * t, 3) * g.uniform(.8, 1.2)); MI.append(np.full(16, 1 if i < 4 else 0))
    return _emit(name, V, F, T, mats, MI, True)


def tuft(name, seed, mat, r=.55, blades=420, h=.42):
    """Dry grass: bunches of thin arching blades, some still green at the foot, with seed heads."""
    g = np.random.default_rng(seed); c = g.normal(0, r * .5, (7, 2)); i = g.integers(0, 7, blades); p = c[i] + g.normal(0, .055, (blades, 2)); a = g.random(blades) * 6.283; L = h * g.uniform(.45, 1.35, blades); b = g.uniform(.15, .75, blades); w = g.uniform(.0025, .006, blades); d = np.c_[np.cos(a), np.sin(a)]; s = np.c_[-np.sin(a), np.cos(a)]; V = []
    for t, ww in ((0, 1), (.5, .8), (1, .15)):
        x = p + d * (b * L * t ** 2)[:, None]; z = L * t * (1 - .35 * b * t); V += [np.c_[x - s * (w * ww)[:, None], z], np.c_[x + s * (w * ww)[:, None], z]]
    V = np.stack(V, 1).reshape(-1, 3); q = np.arange(blades)[:, None] * 6; F = np.concatenate([q + [0, 1, 3, 2], q + [2, 3, 5, 4]]); T = np.tile([.2, .2, .55, .55, .9, .9], blades) * np.repeat(g.uniform(.6, 1.25, blades), 6); return _emit(name, [V], [F], [T], [mat])


def dry_plants(A, spots, scatter, g, bush, bark):
    """What the slope lacks: straw-coloured grass, rosemary and broom of other shapes, prickly pear and agave by the road."""
    straw = leaf_material("AM_Straw", (.36, .285, .135), (.46, .37, .19), (.20, .20, .075)); fig = leaf_material("AM_Opuntia", (.12, .165, .065), (.17, .205, .085), (.24, .22, .10)); fruit = simple("AM_Pear", (.42, .07, .05), .5); aga = leaf_material("AM_Agave", (.17, .225, .185), (.22, .27, .215), (.28, .27, .16)); dead = simple("AM_AgaveDead", (.27, .19, .10), .9)
    ros = leaf_material("AM_Rosemary", (.105, .13, .075), (.16, .18, .10), (.25, .20, .11)); broom = leaf_material("AM_Broom", (.12, .155, .045), (.19, .20, .07), (.33, .26, .10)); low = [tuft(f"AM_Tuft{i}", 80 + i, straw, .45 + .12 * i, 380 + 60 * i, .30 + .07 * i) for i in range(4)]
    scatter("AM_DryNear", low, spots(80000, -40, 60, (0, 74), .45, clump=-.12, scale=5, far=18, seed=61), (.7, 1.5), g, A.green, .2)
    far = [tuft(f"AM_TuftF{i}", 90 + i, straw, 1.0, 300, .55) for i in range(3)]; [me.transform(__import__("mathutils").Matrix.Diagonal((1, 1, 1, 1))) for me in far]
    scatter("AM_DryFar", far, spots(70000, -120, 170, (0, 62), 14, clump=.0, scale=14, far=80, seed=62), (.8, 1.9), g, A.green, .2)
    odd = [bush("AM_Rosemary0", 120, .55, .55, 9, 3600, .055, ros, bark), bush("AM_Broom0", 121, .50, 1.35, 5, 3000, .085, broom, bark), bush("AM_Rosemary1", 122, .95, .42, 12, 4200, .05, ros, bark), bush("AM_Broom1", 123, .75, .95, 4, 2600, .11, broom, bark)]
    scatter("AM_Odd", odd, spots(34000, -120, 170, (0, 74), .9, clump=-.05, scale=11, far=70, seed=63), (.45, 1.7), g, A.green, .15)
    scatter("AM_PricklyPear", [opuntia(f"AM_Opuntia{i}", 130 + i, [fig, fruit], 22 + 6 * i) for i in range(3)], spots(5200, -60, 70, (0, 72), .9, clump=.03, scale=9, far=34, seed=64), (.8, 1.7), g, A.green, .1)
    scatter("AM_AgavePlant", [agave(f"AM_Agave{i}", 140 + i, [aga, dead]) for i in range(2)], spots(4200, -60, 70, (0, 72), .9, clump=.05, scale=8, far=30, seed=65), (.7, 1.5), g, A.green, .1)


def terraces(A, g):
    """Lemon gardens: dry-stone walls along the contours, a flat bed behind each, chestnut poles and black nets over the trees. -> tree places"""
    surf, land = A.surf, A.land; L = surf.length; wall = masonry("AM_Terrace", 2.8, (.47, .41, .32), .04); soil = simple("AM_Soil", (.19, .135, .085), .95); pole = simple("AM_Pole", (.23, .165, .10), .85); rects = getattr(A, "rects", [])
    from terrain_mat import NT
    m = bpy.data.materials.new("AM_ShadeNet"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); nt = NT(t); n = nt("ShaderNodeTexNoise", 0, None, Vector=nt("ShaderNodeTexCoord", "Object"), Scale=1.1, Detail=4.0)
    nt("ShaderNodeOutputMaterial", None, None, Surface=nt("ShaderNodeMixShader", 0, None, _0=nt.ramp(n, .3, .6, .55, .86), _1=nt("ShaderNodeBsdfTransparent", 0), _2=nt("ShaderNodeBsdfDiffuse", 0, None, Color=(.020, .026, .021)))); trees = []; PV, PF, NV, NF = [], [], [], []
    def bar(a, b, r):
        a, b = np.asarray(a, float), np.asarray(b, float); d = (b - a) / np.linalg.norm(b - a); e = np.cross(d, [.3, .5, .81]); e /= np.linalg.norm(e); f = np.cross(d, e); k = len(PV)
        PV.extend(q + r * (x * e + y * f) for q in (a, b) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))); PF.extend(tuple(k + o for o in z) for z in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)))
    count = 0
    for q, (s0, s1, d0, d1) in enumerate(((356.0, 372.0, 24, 72), (404.0, 486.0, 11, 62), (580.0, 642.0, 13, 60))):
        S = np.arange(s0, s1, 1.6); D = np.linspace(d0, d1, 90); P = np.stack([np.asarray(surf.point(np.full(90, s), -D)) for s in S]); Z = np.stack([land.ground(p[:, 0], p[:, 1]) for p in P]); near = np.stack([land.route_info(p[:, 0], p[:, 1])[0] for p in P])
        Z = np.maximum.accumulate(Z, axis=1); base = np.median(Z[:, 0])
        for k in range(1, 13):
            level = base + k * 2.3; i = (Z < level).sum(1); ok = (i > 2) & (i < 88); ok &= near[np.arange(len(S)), np.minimum(i, 89)] > 7.5; pts = np.stack([P[j, min(i[j], 89)] for j in range(len(S))]); run = np.array([np.interp(level + 1.5, Z[j], D) - np.interp(level, Z[j], D) for j in range(len(S))]); ok &= (run > .9) & (run < 6.5)
            for r in rects:
                c, e = math.cos(r[2]), math.sin(r[2]); u, v = (pts[:, 0] - r[0]) * c + (pts[:, 1] - r[1]) * e, -(pts[:, 0] - r[0]) * e + (pts[:, 1] - r[1]) * c; ok &= ~((np.abs(u) < r[3] / 2 + 1.6) & (v > -4.5) & (v < r[4] + 1.5))
            ok[1:] &= np.linalg.norm(np.diff(pts[:, :2], axis=0), axis=1) < 4.5; j = 0
            while j < len(S):
                e = j
                while e < len(S) and ok[e]:
                    e += 1
                if e - j >= 5:
                    p = pts[j:e].copy(); p[:, 2] = level; w = run[j:e]; inn = np.stack([np.asarray(surf.point(s, -1.0)) - np.asarray(surf.point(s, 0.0)) for s in S[j:e]]); inn[:, 2] = 0; z = np.array([0, 0, 1.0]); o = len(p); top = 1.5 + .06 * np.sin(np.arange(o) * 1.7 + k)
                    V = np.concatenate([p - z * 1.2 - inn * .10, p + z * top[:, None] + inn * .10, p + z * top[:, None] + inn * .45, p + z * (top[:, None] - .06) + inn * .5, p + z * 1.44 + inn * (w[:, None] + .7)]); f = lambda a: [(a * o + x, a * o + x + 1, (a + 1) * o + x + 1, (a + 1) * o + x) for x in range(o - 1)]
                    mesh(f"AM_Terrace_{q}_{k}_{j}", V[:3 * o], f(0) + f(1), wall, A.green); mesh(f"AM_Bed_{q}_{k}_{j}", V[2 * o:], f(0) + f(1), soil, A.green); count += 1; deck = level + 1.44; c = p + inn * (np.minimum(w, 4.5)[:, None] * .5 + .3)
                    for x in range(1, o - 1, 2):
                        trees.append((*(c[x, :2] + g.normal(0, .2, 2)), deck))
                    a, b = p + inn * .7, p + inn * (np.minimum(w, 5.0)[:, None] + .4); a[:, 2] = b[:, 2] = deck; H = 3.3 if (k + q) % 3 else 2.9
                    for x in range(0, o, 2):
                        bar(a[x], a[x] + z * H, .035); bar(b[x], b[x] + z * (H + .2), .035); bar(a[x] + z * H, b[x] + z * (H + .15), .028)
                        if x + 2 < o:
                            bar(a[x] + z * (H - .05), a[x + 2] + z * (H - .05), .026); bar(b[x] + z * (H + .1), b[x + 2] + z * (H + .1), .026)
                    if (k * 7 + q + j) % 3 != 0:                                          # some gardens are covered, some rolled up
                        l = len(NV); sag = .10 * np.sin(np.arange(o) * np.pi / 2) ** 2; NV.extend(a + z * (H + .03 - sag)[:, None]); NV.extend((a + b) / 2 + z * (H - .03 - sag)[:, None]); NV.extend(b + z * (H + .2 - sag)[:, None]); NF.extend(tuple(l + y for y in w_) for w_ in f(0) + f(1))
                j = max(e, j + 1)
    if PV:
        mesh("AM_Poles", PV, PF, pole, A.green)
    if NV:
        mesh("AM_ShadeNets", NV, NF, m, A.green)
    print("lemon terraces", count, "trees", len(trees)); return np.array(trees).reshape(-1, 3)
