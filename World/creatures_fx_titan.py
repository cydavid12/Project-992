"""creatures_fx_titan: skyline_colossus, rock_giant and holo_fish, second version."""
import math
import numpy as np
import people_core as K
from heroes_core import *  # noqa
from heroes_sculpt import kf, ik
from creatures_fx_winged import panel, bl_mist


def nodes_of(m):
    nt = m.node_tree; N, L = nt.nodes, nt.links

    def mth(op, a, b=None, clamp=False):
        n = N.new("ShaderNodeMath"); n.operation = op; n.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if v is not None:
                if isinstance(v, (int, float)): n.inputs[i].default_value = v
                else: L.new(v, n.inputs[i])
        return n.outputs[0]
    return N, L, mth


# ================================================================ colossus: a four-legged walker as high as the towers
def colossus_field():
    """Unit height at the shoulder hump, facing +Y (its own forward). A long-legged grazer with a hanging mantle and a crown of branching horn."""
    E, B, U = K.ellipsoid, K.limb, K.union
    f = [E((0, .10, .800), (.150, .235, .165)), E((0, .16, .905), (.095, .150, .090)), E((0, -.20, .715), (.125, .210, .130)), E((0, -.02, .700), (.130, .280, .100)),
         B((0, .26, .845), (0, .485, .735), (0, .4, 1), (.105, .078, .056), bow=(0, 0, .035)), B((0, -.36, .720), (0, -.60, .470), (0, .3, 1), (.055, .026, .007), bow=(0, -.05, .03))]
    f += [E((0, .530, .705), (.046, .072, .050)), B((0, .555, .690), (0, .650, .610), (0, .5, 1), (.041, .032, .024)), B((0, .540, .665), (0, .615, .592), (0, 1), (.026, .015))]
    for m in (1, -1):
        f += [E((m * .110, .19, .790), (.062, .100, .135)), B((m * .125, .20, .740), (m * .145, .245, .400), (0, .3, 1), (.072, .058, .040), bow=(0, .015, 0)), B((m * .145, .245, .400), (m * .140, .215, .045), (0, .12, .5, 1), (.043, .044, .031, .037)), E((m * .140, .235, .024), (.049, .066, .028)),
              E((m * .095, -.26, .690), (.060, .110, .120)), B((m * .100, -.26, .660), (m * .125, -.215, .380), (0, .35, 1), (.070, .055, .036)), B((m * .125, -.215, .380), (m * .120, -.300, .180), (0, .15, 1), (.038, .036, .026)), B((m * .120, -.300, .180), (m * .120, -.270, .035), (0, 1), (.026, .034)), E((m * .120, -.252, .022), (.044, .060, .026))]
    g = U(f, .055); horn = []
    for m in (1, -1):                                                                     # crown: one sweeping beam each side with tines
        p = [np.array(q) * [m, 1, 1] for q in ((.022, .520, .745), (.085, .470, .830), (.165, .440, .890), (.225, .470, .970), (.235, .520, 1.050))]
        for i in range(4): horn.append(B(p[i], p[i + 1], (0, 1), (.0165 - .003 * i, .0138 - .003 * i)))
        for a, d in ((1, (.012, .070, .085)), (2, (.060, .010, .110)), (2, (-.012, .080, .060)), (3, (.070, .030, .050)), (3, (-.030, .060, .080))): horn.append(B(p[a], p[a] + np.array(d) * [m, 1, 1], (0, 1), (.0095, .0016)))
        horn.append(B((m * .034, .500, .712), (m * .085, .470, .690), (0, .5, 1), (.010, .016, .003), flat=.5, side=(0, 0, 1)))
    ridge = [B((0, y, z - .02), (0, y - .035, z + h), (0, 1), (.020, .004)) for y, z, h in zip(np.linspace(.24, -.34, 10), np.interp(np.linspace(.24, -.34, 10), [-.34, -.2, .0, .16, .24], [.79, .835, .88, .99, .97]), (.02, .035, .045, .05, .045, .04, .035, .03, .025, .02))]
    rng = np.random.RandomState(8); hang = []                                               # mantle: matted growth hanging under belly, neck and jaw
    for i in range(54):
        y = rng.uniform(-.34, .60); x = rng.uniform(-1, 1)
        if y > .50: x *= .028; z = .640; h = rng.uniform(.03, .10)
        elif y > .28: x *= .06; z = np.interp(y, [.28, .5], [.72, .70]); h = rng.uniform(.05, .16)
        else: x *= .125; z = .665; h = rng.uniform(.05, .17)
        hang.append(B((x, y, z), (x * 1.05, y - .012, z - h), (0, .4, 1), (.017, .011, .0015)))
    return U([U([g] + ridge, .02)] + [U(hang, .008)] + [U(horn, .006)], .012)


def plan_colossus(seed=1, fps=30, height=230.0, duration=18.0, walk=3.5, haze=.42, flashes=3, sink=.35, **_):
    """Origin: ground under the path centre, +Y towards the viewer; it strides along +X behind the towers and turns its head to look. height = top of its back.
    haze = share of its darkness lost to the air at shoulder height (the picture behind shows through, so any sky or fog gives the right colour);
    flashes = number of lightning strokes behind it (0 for none). sink = how far below the ground line it starts and ends (share of height); keep towers 0.3 * height tall in front."""
    t = np.arange(0, duration + 1e-6, 1.0 / fps); H, D, T = height, duration, len(t); s = t / D; stride = .46 * H; cyc = max(7.5, stride / max(walk, 1) * .28); ph = t / cyc + h01(seed, 1); sp = stride * .80 / cyc
    rise = sstep(s, 0, .30) * (1 - sstep(s, .72, 1.0)); x = sp * (t - D / 2); fw = np.array([1.0, 0, 0]); rt = np.array([0, -1.0, 0])
    R0 = rz(np.full(T, -math.pi / 2)); base = np.stack([x, 0 * t, -sink * H * (1 - rise)], 1); sk = Skel(); a = lambda *q: np.array(q, float) * H
    sk.add("hip", None, a(0, -.26, .72), a(0, .02, .78)).add("chest", "hip", a(0, .02, .78), a(0, .26, .84)).add("neck", "chest", a(0, .26, .84), a(0, .49, .735)).add("head", "neck", a(0, .49, .735), a(0, .65, .61)).add("tail", "hip", a(0, -.36, .72), a(0, -.60, .47))
    dn = .014 * np.cos(4 * np.pi * ph); roll = .035 * np.sin(2 * np.pi * ph)
    look = kf(s, [(0, 0), (.34, .05), (.50, 1.05), (.66, 1.05), (.84, .1), (1, 0)])
    Gd = {"hip": R0 @ ry(-roll) @ rz(.05 * np.sin(2 * np.pi * ph)) @ rx(.012 * np.sin(4 * np.pi * ph))}; Gd["chest"] = Gd["hip"] @ ry(1.7 * roll) @ rz(-.09 * np.sin(2 * np.pi * ph)) @ rx(-.015 * np.sin(4 * np.pi * ph))
    Gd["neck"] = Gd["chest"] @ rz(-.45 * look) @ rx(.10 * look + .055 * np.sin(4 * np.pi * ph - .8)); Gd["head"] = Gd["neck"] @ rz(-.60 * look) @ rx(.12 * look - .05 * np.sin(4 * np.pi * ph - 1.3)) @ ry(.07 * np.sin(2 * np.pi * ph))
    Gd["tail"] = Gd["hip"] @ rz(.16 * np.sin(2 * np.pi * ph - 1.0)) @ rx(.06 * np.sin(4 * np.pi * ph - 1))
    legs = {}
    for nm, m, y, off in (("FR", 1, .20, .0), ("FL", -1, .20, .5), ("BR", 1, -.26, .75), ("BL", -1, -.26, .25)):
        k = (a(m * .125, .20, .74), a(m * .145, .245, .40), a(m * .14, .215, .045)) if y > 0 else (a(m * .10, -.26, .66), a(m * .125, -.215, .38), a(m * .12, -.285, .04))
        sk.add("u" + nm, "chest" if y > 0 else "hip", k[0], k[1]).add("l" + nm, "u" + nm, k[1], k[2]); q = np.mod(ph + off, 1.0); st = .70                       # share of the stride on the ground
        fy = np.where(q < st, .5 - q / st, -.5 + sstep((q - st) / (1 - st))) * sp * cyc * st; lift = np.where(q > st, np.sin(np.pi * np.clip((q - st) / (1 - st), 0, 1)) ** 1.3, 0) * .085 * H
        legs[nm] = (base + fw * (k[2][1] + fy)[:, None] + rt * k[2][0] + UP * (k[2][2] + lift)[:, None], y > 0)
    root = base + fw * (-.26 * H) + UP * ((.72 + dn) * H)[:, None]
    for nm in legs: Gd["u" + nm] = Gd["chest" if legs[nm][1] else "hip"]; Gd["l" + nm] = Gd["u" + nm]
    J = sk.solve({"hip": root}, Gd)
    for nm, (ft, front) in legs.items(): ik(sk, Gd, J, ("u" + nm, "l" + nm), "chest" if front else "hip", ft, fw * (1 if front else .8))
    # lightning: bursts of two to four strokes, each a sharp rise and a slower fall
    fl = np.zeros(T); times = []
    for i in range(flashes):
        t0 = D * (.30 + .44 * (i + .35 * h01(seed, 50 + i)) / max(flashes, 1)); times.append(t0)
        for j in range(2 + int(3 * h01(seed, 60 + i))):
            q = t - t0 - j * (.07 + .11 * h01(seed, 70 + i, j)); fl += np.where(q >= 0, np.exp(-np.maximum(q, 0) / (.045 + .08 * h01(seed, 80 + i, j))), 0) * (.45 + .75 * h01(seed, 90 + i, j))
    c = [dict(t=float(.30 * D), id="colossus_up", pos=(0, 0, .9 * H)), dict(t=float(.5 * D), id="head_turn", pos=(0, 0, .9 * H))] + [dict(t=float(q), id="lightning", pos=(0, -3 * H, 2 * H)) for q in times]
    c += [dict(t=float(t[i]), id="footfall", pos=tuple(base[i])) for i in np.flatnonzero(np.diff(np.floor(ph * 2)) > 0)]
    return dict(t=t, path=J["neck"], duration=float(D), radius=.4 * H, sk=sk, G=Gd, J=J, H=H, haze=haze, flash=np.minimum(fl, 1.6), cues=sorted(c, key=lambda q: q["t"]), bounds=(np.array([x[0] - .7 * H, -.4 * H, 0]), np.array([x[-1] + .7 * H, .4 * H, 1.15 * H])))


def build_colossus(plan, ctx):
    import bpy
    sk, H = plan["sk"], plan["H"]; arm = bl_armature(ctx, "rig", sk); V, Q = K.mesh_field(colossus_field(), (-.33, -.63, -.02), (.33, .70, 1.13), .0095, relax=1); V = V * H; me = bl_mesh(f"{ctx.name}_body", V, Q)
    x, y, z = (V / H).T; names = list(sk.n); D = np.stack([seg_dist(V, sk.h[i], sk.tl[i]) for i in range(len(names))], 1) / H; off = dict(hip=.10, chest=.12, neck=.05, head=.05)
    for i, n in enumerate(names):
        D[:, i] = np.maximum(D[:, i] - off.get(n, 0), 0)
        if n[0] in "ul" and n != "tail": D[(np.sign(x) != (1 if n[2] == "R" else -1)) | (z > .74), i] = 9; D[(np.abs(x) < .06), i] += .05
        if n in ("hip", "chest"): D[z < .50, i] = 9
        if n == "head": D[(y > .42), i] = 0; D[(y > .47) & (z > .55), i] = -.05
    W = np.exp(-((D - D.min(1, keepdims=True)) / .035) ** 2); W[W < .03] = 0; W /= W.sum(1, keepdims=True)
    m = bpy.data.materials.new(f"{ctx.name}_Silhouette"); m.use_nodes = True; N, L, mth = nodes_of(m); out = N["Material Output"]; bs = N["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (.012, .013, .016, 1); bs.inputs["Roughness"].default_value = 1.0; bs.inputs["Specular IOR Level"].default_value = 0.0
    geo = N.new("ShaderNodeNewGeometry"); at = N.new("ShaderNodeAttribute"); at.attribute_name = "Col"; tr = N.new("ShaderNodeBsdfTransparent"); mix = N.new("ShaderNodeMixShader")
    ns = N.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 2.2 / H; ns.inputs["Detail"].default_value = 3.0; L.new(geo.outputs["Position"], ns.inputs["Vector"])      # the air is uneven: banks of it drift across
    fl = N.new("ShaderNodeValue"); fl.name = "Flash"
    dens = mth("MULTIPLY", at.outputs["Fac"], mth("ADD", .55, mth("MULTIPLY", ns.outputs[0], .9)), True); dens = mth("MULTIPLY", dens, mth("SUBTRACT", 1.0, geo.outputs["Backfacing"])); lp = N.new("ShaderNodeLightPath"); dens = mth("MULTIPLY", dens, mth("LESS_THAN", lp.outputs["Transparent Depth"], .5))      # only the nearest surface darkens: no x-ray overlaps
    L.new(dens, mix.inputs[0]); L.new(tr.outputs[0], mix.inputs[1]); L.new(bs.outputs[0], mix.inputs[2]); L.new(mix.outputs[0], out.inputs[0]); me.materials.append(m)
    clear = (1 - plan["haze"]) * np.interp(z, [0, .25, .55, .9, 1.1], [.12, .35, .72, 1.12, 1.30]); bl_color(me, np.repeat(clear[:, None], 3, 1)); ob = ctx.obj("body", me); ob.visible_shadow = False; bl_skin(ob, arm, names, W); bl_key_armature(arm, sk, plan["G"], plan["J"], ctx.frames)
    if plan["flash"].max() > 0:                                                              # cloud lit from inside, far behind; a soft sheet with no visible edge
        n = 40; gx, gz = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n), indexing="ij"); V = np.stack([gx.ravel() * 6.5 * H, np.full(n * n, -4.0 * H), 1.35 * H + gz.ravel() * 3.4 * H], 1)
        me = bl_mesh(f"{ctx.name}_flash", V, [(i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1) for i in range(n - 1) for j in range(n - 1)]); bl_color(me, np.repeat((np.clip(1 - ((gx.ravel() / .72) ** 2 + (gz.ravel() / .8) ** 2), 0, 1) ** 1.9)[:, None], 3, 1))
        m = bpy.data.materials.new(f"{ctx.name}_Flash"); m.use_nodes = True; N, L, mth = nodes_of(m); N.remove(N["Principled BSDF"]); at = N.new("ShaderNodeAttribute"); at.attribute_name = "Col"; tc = N.new("ShaderNodeNewGeometry"); a = N.new("ShaderNodeTexNoise"); a.inputs["Scale"].default_value = .55 / H; a.inputs["Detail"].default_value = 5; a.inputs["Roughness"].default_value = .5; a.inputs["Distortion"].default_value = .12
        L.new(tc.outputs["Position"], a.inputs["Vector"]); v = N.new("ShaderNodeValue"); v.name = "Flash"; em = N.new("ShaderNodeEmission"); em.inputs[0].default_value = (.60, .68, 1.0, 1); tp = N.new("ShaderNodeBsdfTransparent"); ad = N.new("ShaderNodeAddShader")
        L.new(mth("MULTIPLY", mth("MULTIPLY", v.outputs[0], at.outputs["Fac"]), mth("POWER", mth("MULTIPLY", mth("SUBTRACT", a.outputs[0], .28, True), 2.3, True), 1.6)), em.inputs[1]); L.new(em.outputs[0], ad.inputs[0]); L.new(tp.outputs[0], ad.inputs[1]); L.new(ad.outputs[0], N["Material Output"].inputs[0])
        Anim(m.node_tree).key('nodes["Flash"].outputs[0].default_value', 0, ctx.frames, plan["flash"] * .55); me.materials.append(m); o = ctx.obj("flash", me); o.visible_shadow = False


register("skyline_colossus", plan_colossus, build_colossus, doc="230 m antlered walker behind a skyline, silhouette in haze and lightning; strides along +X and turns its head")


# ================================================================ rock giant
def giant_field():
    """Seated figure of layered stone, about 32 units high, facing +Y; head separate, pivot at the neck."""
    E, B, U = K.ellipsoid, K.limb, K.union; f = [E((0, -1.5, 8), (8.0, 6.5, 8.5)), E((0, .5, 17.5), (8.8, 5.2, 6.0)), E((0, -2.2, 21), (7.5, 4.6, 4.2)), E((0, 3.6, 18.6), (6.6, 2.6, 3.6)), E((0, 3.0, 11.0), (6.0, 4.4, 4.6))]
    for m in (1, -1):
        f += [E((m * 9.0, -.2, 21.0), (3.9, 3.9, 3.6)), B((m * 10.0, .2, 20.5), (m * 12.0, 3.4, 11.8), (0, .4, 1), (3.0, 3.3, 2.4)), B((m * 12.0, 3.4, 11.8), (m * 7.2, 11.2, 11.0), (0, .35, 1), (2.6, 2.7, 1.9)), E((m * 6.4, 12.6, 10.6), (2.3, 2.2, 1.5)),
              B((m * 4.2, 1.5, 5.6), (m * 7.6, 12.0, 8.0), (0, .4, 1), (4.0, 3.9, 3.0)), B((m * 7.6, 12.0, 7.6), (m * 7.8, 13.0, .5), (0, .3, 1), (2.9, 2.9, 2.5)), E((m * 8.0, 15.6, .9), (2.9, 4.4, 1.5))]
        for i in range(4): f.append(B((m * (5.0 + 1.0 * i), 13.6, 10.4), (m * (5.0 + 1.05 * i), 15.0, 8.4), (0, 1), (.72, .55)))
    body = U(f, 1.1)
    h = [E((0, .4, 3.6), (3.0, 3.5, 3.6)), E((0, 1.4, 1.6), (2.7, 2.7, 2.0)), B((-2.5, 3.2, 4.4), (2.5, 3.2, 4.4), (0, .25, .5, .75, 1), (.75, 1.1, .85, 1.1, .75)), B((0, 3.6, 4.2), (0, 4.9, 2.5), (0, 1), (.55, .95)), E((0, 3.4, .5), (2.0, 1.4, 1.25)), E((0, 3.7, -.6), (1.3, 1.2, .9))]
    for m in (1, -1): h += [E((m * 2.0, 2.6, 2.4), (1.1, 1.3, 1.0)), B((m * 2.9, .4, 3.4), (m * 3.8, -.4, 4.6), (0, 1), (.8, .3))]
    face = U(h, .7); cut = U([E((m * 1.25, 4.35, 3.25), (.85, 1.0, .55)) for m in (1, -1)] + [B((-1.5, 4.7, 1.25), (1.5, 4.7, 1.25), (0, .5, 1), (.16, .26, .16))], .1)
    return body, (lambda p: K.smax(face(p), -cut(p), .35))


def rocky(f, seed, scale, off=(0, 0, 0), chip=1.0):
    """Turn a smooth field to stone: flat facets from random planes, tilted bedding ledges, chips."""
    rng = np.random.RandomState(seed); D1 = K.unit(rng.randn(26, 3)); w = [(D * rng.uniform(1.4, 3.6), rng.uniform(0, 6.3)) for D in D1]; bed = K.unit(np.array([.16, .10, 1.0])); off = np.asarray(off, float)

    def g(p):
        q = (p + off).astype(float); n = np.zeros(len(p)); warp = np.stack([np.sin(q[:, 1] * .31 + 1), np.sin(q[:, 2] * .27 + 2), np.sin(q[:, 0] * .29)], 1) * .8; e = q + warp
        for i, (k, a) in enumerate(w[:9]): n += np.abs(((e @ k) * .16 / scale + a) % 2 - 1) - .5
        s = (e @ bed) / 1.45; led = np.abs(s - np.floor(s) - .5) * 2; crack = np.clip(1 - led * 7, 0, 1)
        m = np.zeros(len(p))
        for i, (k, a) in enumerate(w[9:20]): m += np.abs(((e @ k) * .62 / scale + a) % 2 - 1) - .5
        return f(p) + chip * (.30 * n + .095 * m + .34 * crack)
    return g


def plan_rockgiant(seed=1, fps=30, height=32.0, duration=14.0, turn=0.85, snow=0.0, **_):
    """Origin: ground at the foot of a seated rock figure facing +Y, elbows on its knees. At rest it is a crag; it lifts its head, turns once, breathes,
    and settles back so the last frame equals the first. Dust and small stones fall while it moves."""
    t = np.arange(0, duration + 1e-6, 1.0 / fps); D, k = duration, height / 31.0; s = t / D
    lift = kf(s, [(0, 0), (.10, 0), (.24, 1), (.76, 1), (.93, 0), (1, 0)]); yaw = kf(s, [(0, 0), (.20, 0), (.46, 1), (.62, 1), (.86, 0), (1, 0)]); br = np.sin(np.pi * np.clip((s - .40) / .34, 0, 1)) ** 2
    mv = np.abs(np.gradient(yaw, t)) + np.abs(np.gradient(lift, t)); grind = .004 * noise(t * 5, seed, 1.0, 2) * sstep(mv, .02, .08); births = [float(x) for x in t[mv > .05][::int(fps * .33)]]
    neck = np.array([0, 2.6, 23.2]) * k
    return dict(t=t, path=np.tile(neck + [0, 0, 1.5 * k], (len(t), 1)), duration=float(D), radius=7 * k, snow=snow, R=rz(turn * yaw + grind) @ rx(.30 * lift - .30 + grind), breath=br, k=k, neck=neck, births=births,
                cues=[dict(t=float(.10 * D), id="rock_grind", pos=tuple(neck)), dict(t=float(.62 * D), id="rock_grind", pos=tuple(neck))], bounds=(np.array([-16, -12, 0]) * k, np.array([16, 20, 33]) * k))


def rock_mat(name, k):
    import bpy
    m = bpy.data.materials.get(name)
    if m: return m
    m = bl_mat(name, rough=.92, spec=.25); N, L, mth = nodes_of(m); bs = N["Principled BSDF"]; at = N["Attribute"]; tc = N.new("ShaderNodeTexCoord")
    def nz(sc, det, ro=.62):
        n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = sc / k; n.inputs["Detail"].default_value = det; n.inputs["Roughness"].default_value = ro; L.new(tc.outputs["Object"], n.inputs["Vector"]); return n.outputs[0]
    a, b = nz(.35, 8), nz(3.0, 8, .7); vo = N.new("ShaderNodeTexVoronoi"); vo.feature = "DISTANCE_TO_EDGE"; vo.inputs["Scale"].default_value = .55 / k; L.new(tc.outputs["Object"], vo.inputs["Vector"])
    v = mth("ADD", mth("MULTIPLY", a, .9), mth("MULTIPLY", b, 1.0)); mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 1; L.new(at.outputs["Color"], mx.inputs[6]); L.new(v, mx.inputs[7]); L.new(mx.outputs[2], bs.inputs["Base Color"])
    h = mth("ADD", mth("ADD", mth("MULTIPLY", a, 1.6), mth("MULTIPLY", b, .45)), mth("MULTIPLY", mth("MINIMUM", vo.outputs[0], .10), 4.0)); bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .8; bp.inputs["Distance"].default_value = .55 * k; L.new(h, bp.inputs["Height"]); L.new(bp.outputs[0], bs.inputs["Normal"])
    return m


def build_rockgiant(plan, ctx):
    import bpy
    k = plan["k"]; body, face = giant_field(); mat = rock_mat("HX_Rock2", k); rng = np.random.RandomState(ctx.seed); parts = {}
    for nm, f, lo, hi, cell, off, chip in (("body", body, (-18, -10.5, -1.5), (18, 21.5, 27), .21, (0, 0, 0), 1.0), ("head", face, (-5.6, -4.6, -3.0), (5.6, 7.0, 8.6), .12, (3, 5, 23.2), .42)):
        V, Q = K.mesh_field(rocky(f, ctx.seed * 3 + 1, 1.0 if nm == "body" else .72, off, chip), lo, hi, cell, relax=0, slack=2.6); me = bl_mesh(f"{ctx.name}_{nm}", V * k, Q, smooth=False); n = np.empty(len(V) * 3); me.vertices.foreach_get("normal", n); n = n.reshape(-1, 3)
        cav = sstep(V[:, 2] % 1.45, .0, .5); C = np.tile([.150, .142, .130], (len(V), 1)) * (.72 + .4 * cav)[:, None]; up = sstep(n[:, 2], .35, .85) * sstep(np.sin(V[:, 0] * .9) + np.sin(V[:, 1] * 1.1 + 2) + np.sin(V[:, 2] * .7), -.8, .8)
        C = C * (1 - .85 * up[:, None]) + np.array([.060, .068, .030]) * .85 * up[:, None]; st = sstep(-n[:, 2], .2, .8)[:, None]; C = C * (1 - .55 * st)
        if plan["snow"]:                                                                       # settled snow on every ledge, clean edges
            sn = plan["snow"] * sstep(n[:, 2] + .12 * np.sin(V[:, 0] * 1.7 + V[:, 1]), .42, .62); C = C * (1 - sn[:, None]) + np.array([.78, .81, .86]) * sn[:, None]
        if nm == "head": sock = (np.abs(np.abs(V[:, 0]) - 1.25) < .75) & (V[:, 1] > 2.6) & (np.abs(V[:, 2] - 3.25) < .5); C[sock] *= .35
        bl_color(me, C); me.materials.append(mat); ob = ctx.obj(nm, me)
        if nm == "head": bl_key_obj(ob, ctx.frames, loc=np.tile(plan["neck"], (len(plan["t"]), 1)), R=plan["R"])
        else:
            w = np.exp(-(((V[:, 2] - 17.5) / 5.0) ** 2)) * sstep(V[:, 1], 14, 6); bl_shape(ob, "breath", V * k + np.stack([V[:, 0] * .018, .28 * w, .22 * w], 1) * w[:, None] * k); bl_key_shape(me, ctx.frames, breath=plan["breath"])
    if plan["births"]:
        dust = bl_mat_soft("HX_Dust", color=(.32, .3, .27), noise_scale=.5 / k); n = len(plan["births"]); an = [2.4 * i for i in range(n)]; pos = [plan["neck"] + np.array([3.4 * math.cos(a), 3.0 * math.sin(a) + .5, -.4]) * k for a in an]
        bl_puffs(ctx, "dust", plan["t"], plan["births"], pos, [(.6, .2, -2.4 * k)] * n, .5 * k, 3.0 * k, 3.2, .5, dust, ctx.seed, stretch=(1, 1, 1.7))
        V, F = ellipsoid((0, 0, 0), (1, .8, .7), nu=6, nv=4); me = bl_mesh("HX_pebble", V, F, smooth=False); bl_color(me, np.tile([.09, .085, .078], (len(V), 1))); me.materials.append(mat); t = plan["t"]
        for i in range(min(n * 2, 26)):                                                      # stones that break loose, fall and bounce once on the chest or knees
            q = np.maximum(t - plan["births"][i % n] - .1 * (i % 3), 0); a = rng.uniform(0, 6.28); p0 = plan["neck"] + np.array([3.6 * math.cos(a), 3.2 + 1.5 * rng.rand(), -.6]) * k; v0 = np.array([1.2 * math.cos(a), 2.2 + rng.rand(), .5]) * math.sqrt(k); p = p0 + np.outer(q, v0) - np.outer(.5 * G * q * q, UP); hit = math.sqrt(2 * 10 * k / G); r = np.maximum(q - hit, 0)
            p = np.where((q > hit)[:, None], p0 + v0 * hit - UP * 10 * k + np.outer(r, v0 * [1.3, 1.4, 0]) + np.outer(3.0 * r - .5 * G * r * r, UP), p); o = ctx.obj(f"stone{i}", me); bl_key_obj(o, ctx.frames, loc=p, R=rot(rng.randn(3), q * rng.uniform(2, 7)), scale=rng.uniform(.16, .48) * k * ((q > 0) & (p[:, 2] > -.5)))


register("rock_giant", plan_rockgiant, build_rockgiant, doc="32 m seated stone giant: lifts and turns its head once, breathes, settles; dust and falling stones")


# ================================================================ hologram fish
def plan_holofish(seed=1, fps=30, size=14.0, length=85.0, speed=5.0, light=1.0, beams=(), weave=5.5, **_):
    """Origin: centre of the swim path between buildings, +Y. A projected veil-tailed fish with depth: skin, ribs and spine inside, scan planes sweeping
    through, dropouts, light cast on whatever is near. beams = local points of projectors on roofs (faint cones to the body); light scales the cast light."""
    dur = float(np.clip(length / speed, 5, 20)); t = np.arange(0, dur + 1e-6, 1.0 / fps); L, T = size, len(t); nb = 15; reach = 1.55; sk = Skel(); ys = np.linspace(.5 * L, (.5 - reach) * L, nb + 1)
    for j in range(nb): sk.add(f"sp{j}", None, (0, ys[j], 0), (0, ys[j + 1], 0))
    yy = np.linspace(-length, length * 1.4, 1200); lam = 3.4 * L; cv = np.stack([weave * np.sin(2 * np.pi * yy / lam + h01(seed, 1) * 6), yy, 1.3 * np.sin(yy * .06 + 1)], 1); al = np.r_[0, np.cumsum(np.linalg.norm(np.diff(cv, axis=0), axis=1))]; al -= np.interp(0, yy, al)
    trk = lambda s: np.stack([np.interp(np.asarray(s, float), al, cv[:, i]) for i in range(3)], 1)      # winding, so it shows its side; measured along the curve
    s0 = -length / 2 + .55 * L + speed * t + .25 * np.sin(2 * np.pi * .9 * t); nodes = []
    for j in range(nb + 1):                                                                  # body wave: small at the head, wide and late in the veil
        xi = (.5 * L - ys[j]) / L; p = trk(s0 - xi * L); tg = unit(trk(s0 - xi * L + .5) - trk(s0 - xi * L - .5)); amp = .018 + .085 * xi ** 1.7 / (1 + .35 * xi); w = np.sin(2 * np.pi * .62 * t - 4.4 * xi)
        nodes.append(p + unit(np.cross(tg, UP)) * (amp * L * w)[:, None] + UP * (.02 * L * max(xi - .9, 0) * np.sin(2 * np.pi * .4 * t - 5 * xi))[:, None])
    nodes = np.stack(nodes); Gd, roots = {}, {}
    for j in range(nb): Gd[f"sp{j}"] = frame_fwd(nodes[j] - nodes[j + 1], UP, .10 * np.sin(2 * np.pi * .62 * t - 4.4 * j / nb * reach)); roots[f"sp{j}"] = nodes[j]
    for S, m in (("R", 1), ("L", -1)):
        q = [np.array(v) * L for v in ((m * .070, .215, -.060), (m * .165, .120, -.120), (m * .250, -.010, -.170), (m * .300, -.150, -.200))]
        for i in range(3):
            sk.add(f"p{S}{i}", "sp4" if i == 0 else f"p{S}{i-1}", q[i], q[i + 1]); Gd[f"p{S}{i}"] = Gd["sp4" if i == 0 else f"p{S}{i-1}"] @ ry(-m * (.10 + .34 * np.sin(2 * np.pi * .52 * t - .9 * i + (0 if m > 0 else .6)))) @ rx(.22 * np.sin(2 * np.pi * .52 * t - .9 * i - 1.2))
    J = sk.solve(roots, Gd); on = kf(t, [(0, 0), (.15, 0), (.32, .8), (.40, .15), (.62, .9), (.70, .45), (1.2, 1), (dur - 1.3, 1), (dur - 1.05, .3), (dur - .95, .85), (dur - .45, .5), (dur - .2, 0), (dur, 0)])
    drop_ = 1 - .55 * (noise(t * 2.2, seed + 2, 1.0, 3) > .62) - .10 * (.5 + .5 * np.sin(2 * np.pi * 11.7 * t)); fl = np.clip(on * drop_, 0, 1)
    return dict(t=t, path=nodes[4], duration=dur, radius=L, sk=sk, G=Gd, J=J, L=L, flick=fl, nodes=nodes, light=light, beams=beams, cues=[dict(t=.3, id="holo_on", pos=tuple(nodes[4][0])), dict(t=float(dur - 1.3), id="holo_off", pos=tuple(nodes[4][-1]))])


def holo_mat(name, fl, frames, t, kind, L, glow):
    """Light in the air: it only adds, never hides. Skin: bright where seen edge-on, scan lines at real spacing, a sweep plane, block dropouts and glitch bands."""
    import bpy
    m = bpy.data.materials.new(name); m.use_nodes = True; N, K_, mth = nodes_of(m); N.remove(N["Principled BSDF"]); at = N.new("ShaderNodeAttribute"); at.attribute_name = "Col"; geo = N.new("ShaderNodeNewGeometry"); sep = N.new("ShaderNodeSeparateXYZ"); K_.new(geo.outputs["Position"], sep.inputs[0])
    fv, tv = N.new("ShaderNodeValue"), N.new("ShaderNodeValue"); fv.name, tv.name = "Flick", "Time"; z = sep.outputs["Z"]; pitch = L / 58
    line = mth("ABSOLUTE", mth("SINE", mth("ADD", mth("MULTIPLY", z, math.pi / pitch), mth("MULTIPLY", tv.outputs[0], 1.7)))); line = mth("ADD", .22, mth("MULTIPLY", mth("POWER", line, 5.0), 1.5))
    sw = mth("FRACT", mth("SUBTRACT", mth("MULTIPLY", z, 1 / (.95 * L)), mth("MULTIPLY", tv.outputs[0], .33))); sweep = mth("MULTIPLY", mth("POWER", sw, 14.0), 2.4)
    tcx = N.new("ShaderNodeCombineXYZ"); K_.new(mth("MULTIPLY", z, 5.5 / L), tcx.inputs[2]); K_.new(mth("FLOOR", mth("MULTIPLY", tv.outputs[0], 9.0)), tcx.inputs[0]); wn = N.new("ShaderNodeTexWhiteNoise"); fz = N.new("ShaderNodeVectorMath"); fz.operation = "FLOOR"; K_.new(tcx.outputs[0], fz.inputs[0]); K_.new(fz.outputs[0], wn.inputs["Vector"]); gl = mth("ADD", .42, mth("MULTIPLY", mth("GREATER_THAN", wn.outputs[0], .10), .58))
    dt = N.new("ShaderNodeVectorMath"); dt.operation = "DOT_PRODUCT"; K_.new(geo.outputs["Normal"], dt.inputs[0]); K_.new(geo.outputs["Incoming"], dt.inputs[1]); edge = mth("SUBTRACT", 1.0, mth("ABSOLUTE", dt.outputs["Value"]))
    if kind == "skin":
        tc = N.new("ShaderNodeAttribute"); tc.attribute_name = "suv"; v = N.new("ShaderNodeTexVoronoi"); v.feature = "DISTANCE_TO_EDGE"; v.inputs["Scale"].default_value = 1.0; K_.new(tc.outputs["Vector"], v.inputs["Vector"]); sc = mth("MULTIPLY", mth("SUBTRACT", .10, v.outputs[0], True), 5.0)
        shape = mth("ADD", mth("ADD", .035, mth("MULTIPLY", mth("POWER", edge, 2.6), .95)), mth("MULTIPLY", sc, .30))
    elif kind == "fin": shape = mth("ADD", .05, mth("MULTIPLY", edge, .12))
    else: shape = mth("ADD", .10, mth("MULTIPLY", edge, .30))
    e = mth("MULTIPLY", mth("MULTIPLY", mth("MULTIPLY", shape, mth("ADD", line, sweep)), gl), mth("MULTIPLY", mth("MULTIPLY", fv.outputs[0], at.outputs["Alpha"]), glow)); em = N.new("ShaderNodeEmission"); K_.new(at.outputs["Color"], em.inputs[0]); K_.new(e, em.inputs[1]); tr = N.new("ShaderNodeBsdfTransparent"); ad = N.new("ShaderNodeAddShader"); K_.new(em.outputs[0], ad.inputs[0]); K_.new(tr.outputs[0], ad.inputs[1]); K_.new(ad.outputs[0], N["Material Output"].inputs[0])
    an = Anim(m.node_tree); an.key('nodes["Flick"].outputs[0].default_value', 0, frames, fl); an.key('nodes["Time"].outputs[0].default_value', 0, frames, t); m.cycles.emission_sampling = "NONE"
    return m


def build_holofish(plan, ctx):
    import bpy
    sk, L, t, fl = plan["sk"], plan["L"], plan["t"], plan["flick"]; arm = bl_armature(ctx, "rig", sk); E, B, U = K.ellipsoid, K.limb, K.union; ix = {n: i for i, n in enumerate(sk.n)}; nW = len(sk.n)
    cy, mg, wh, am = np.array([.05, .62, 1.0]), np.array([1.0, .10, .55]), np.array([.75, .92, 1.0]), np.array([1.0, .50, .10])
    prof = B((0, .455, -.010), (0, -.47, .012), (0, .06, .20, .38, .60, .82, 1), (.030, .066, .110, .126, .088, .042, .026), flat=.60)
    parts = [prof, E((0, .40, -.020), (.046, .070, .052)), E((0, .458, -.034), (.026, .022, .018))]; gill = [E((m * .062, .285, -.010), (.016, .058, .072)) for m in (1, -1)]; eye = [E((m * .045, .372, .016), (.014, .020, .020)) for m in (1, -1)]; mouth = B((0, .47, -.018), (0, .50, -.024), (0, 1), (.007, .012))
    f = U([U(parts, .035)] + gill + eye, .008); V, Q = K.mesh_field(lambda p: K.smax(f(p), -mouth(p), .008), (-.12, -.51, -.15), (.12, .50, .15), .0058, relax=1); x, y, z = V.T; g = np.clip((.40 - y) / .85, 0, 1)[:, None]
    C = cy * (1 - g) + mg * g; back = sstep(z, .03, .10)[:, None]; C = C * (1 - .5 * back) + wh * .5 * back; ey = (np.abs(np.abs(x) - .056) < .012) & (np.abs(y - .372) < .021) & (np.abs(z - .016) < .021); C[ey] = am * 3.5; C = np.hstack([C, np.ones((len(V), 1))])
    me = bl_mesh(f"{ctx.name}_skin", V * L, Q); bl_color(me, C); a = me.attributes.new("suv", "FLOAT_VECTOR", "POINT"); th = np.arctan2(z, x / .6); a.data.foreach_set("vector", np.stack([y * 30, th * 6.0, 0 * y + (np.sign(x) * 9)], 1).ravel()); glow = 2.2
    skin = holo_mat(f"{ctx.name}_HoloSkin", fl, ctx.frames, t, "skin", L, .55 * glow); me.materials.append(skin); spn = [f"sp{j}" for j in range(nb_(sk))]; names, W = bone_weights(V * L, sk, spn, sigma=.045 * L); obs = [ctx.obj("skin", me)]; bl_skin(obs[0], arm, names, W)
    # inside: spine, ribs, heart
    P = []; ysp = np.linspace(.30, -.46, 30); P.append(tube(np.stack([0 * ysp, ysp, .012 + 0 * ysp], 1), .0065, seg=8))
    for yy in np.linspace(.25, -.36, 20):
        h = float(np.interp(yy, [-.47, -.3, -.1, .1, .25, .38], [.020, .036, .070, .098, .088, .06]))
        for m in (1, -1): q = np.linspace(0, 1, 9); P.append(tube(np.stack([m * .55 * h * np.sin(np.pi * q * .86), yy - .035 * q, .012 - h * 1.05 * (1 - np.cos(np.pi * q * .62)) / 1.37 * 1.2], 1), np.interp(q, [0, 1], [.0034, .0010]), seg=6))
        P.append(tube([(0, yy, .012), (0, yy - .022, .012 + .62 * h)], [.0030, .0010], seg=6))
    heart = ellipsoid((0, .20, -.045), (.017, .026, .022)); P.append(heart); V, F = join(P); C = np.tile([*(wh * .8), 1], (len(V), 1)); C[-len(heart[0]):] = (*(am * 2.0), 1); me = bl_mesh(f"{ctx.name}_bones", V * L, F); bl_color(me, C); me.materials.append(holo_mat(f"{ctx.name}_HoloBones", fl, ctx.frames, t, "bone", L, .45 * glow)); names, W = bone_weights(V * L, sk, spn, sigma=.02 * L); o = ctx.obj("bones", me); bl_skin(o, arm, names, W); obs.append(o)
    # veils: rayed fins as thin sheets whose far edge is late
    Vs, Fs, Ws, Cs = [], [], [], []; off = 0

    def spw(yv):
        q = np.clip((.5 - np.asarray(yv)) / 1.55 * 15 - .5, 0, 13.999); i = int(q); r = np.zeros(nW); r[ix[f"sp{i}"]] = 1 - (q - i); r[ix[f"sp{i+1}"]] += q - i; return r

    def fan(root, tipf, rays, nl, wfun, ca, cb):
        nonlocal off
        nu = rays * 6 + 1
        for i in range(nu):
            u = i / (nu - 1); a = np.array(root(u)); b = np.array(tipf(u)); ray = .5 + .5 * math.cos(2 * math.pi * u * rays)
            for j in range(nl):
                v = j / (nl - 1); p = a + (b - a) * v; wob = .010 * math.sin(9 * u + 5 * v) * v; Vs.append((p + [wob, 0, 0]) * L); Ws.append(wfun(p, v)); c = ca * (1 - v) + cb * v; Cs.append((*c, (.30 + 1.5 * ray ** 6) * (1 - .55 * v) * (1.6 if v > .97 else 1)))
        Fs.extend((off + i * nl + j, off + (i + 1) * nl + j, off + (i + 1) * nl + j + 1, off + i * nl + j + 1) for i in range(nu - 1) for j in range(nl - 1)); off += nu * nl
    late = lambda p, v: spw(p[1])
    lob = lambda u: .36 + .22 * abs(2 * u - 1) ** 1.1 + .035 * math.cos(2 * math.pi * u * 7)                  # veil tail, deeply forked, frilled
    fan(lambda u: (0, -.455, .012 + .032 * (2 * u - 1)), lambda u: (0, -.47 - lob(u) * math.cos((2 * u - 1) * .95), .012 + 1.02 * lob(u) * math.sin((2 * u - 1) * .95)), 15, 20, late, mg, wh)
    fan(lambda u: (0, .20 - .42 * u, float(np.interp(.20 - .42 * u, [-.3, 0, .2], [.055, .100, .118]))), lambda u: (0, .06 - .66 * u, .115 + .185 * math.sin(math.pi * min(.18 + u * .78, 1)) + .012 * math.cos(u * 40)), 13, 12, late, cy, mg)
    fan(lambda u: (0, -.12 - .22 * u, -.075 + .03 * u), lambda u: (0, -.34 - .34 * u, -.215 + .10 * u), 8, 10, late, mg, wh)
    for S, m in (("R", 1), ("L", -1)):
        def pw(p, v, S=S):
            r = np.zeros(nW); q = v * 3 - .5
            for i in range(3): r[ix[f"p{S}{i}"]] = max(0, 1 - abs(q - i))
            if q < 0: r[ix[f"p{S}0"]] = 1
            if q > 2: r[ix[f"p{S}2"]] = 1
            return r / r.sum()
        fan(lambda u: (m * .068, .235 - .055 * u, -.050 - .022 * u), lambda u: (m * (.315 - .13 * u), -.08 - .20 * u, -.140 - .145 * u), 9, 14, pw, cy, mg)
        fan(lambda u: (m * .030, .02 - .05 * u, -.105), lambda u: (m * (.10 + .02 * u), -.16 - .10 * u, -.245 + .03 * u), 5, 8, late, cy, wh)
    me = bl_mesh(f"{ctx.name}_veil", np.array(Vs), Fs); bl_color(me, np.array(Cs)); me.materials.append(holo_mat(f"{ctx.name}_HoloFin", fl, ctx.frames, t, "fin", L, glow)); o = ctx.obj("veil", me); bl_skin(o, arm, sk.n, np.array(Ws)); obs.append(o); bl_key_armature(arm, sk, plan["G"], plan["J"], ctx.frames)
    # loose voxels shed along the body
    rng = np.random.RandomState(ctx.seed); n = 420; q = rng.rand(n); an = rng.uniform(0, 6.28, n); yv = .42 - 1.2 * q; rr = np.interp(yv, [-.8, -.45, 0, .2, .42], [.26, .07, .15, .15, .07]) * rng.uniform(.9, 1.35, n); c0 = np.stack([.62 * rr * np.cos(an), yv, rr * np.sin(an)], 1) * L; h = L * .0010 * rng.uniform(.6, 1.8, n)
    cube = np.array([[a, b, c] for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)], float); cf = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]; V = (c0[:, None] + cube[None] * h[:, None, None]).reshape(-1, 3); me = bl_mesh(f"{ctx.name}_dust", V, [tuple(8 * i + k for k in f_) for i in range(n) for f_ in cf], smooth=False)
    bl_color(me, np.repeat(np.hstack([cy * (1 - q[:, None]) + mg * q[:, None], np.full((n, 1), 5.0)]), 8, 0)); me.materials.append(holo_mat(f"{ctx.name}_HoloDust", fl, ctx.frames, t, "fin", L, glow)); o = ctx.obj("dust", me); bl_skin(o, arm, sk.n, np.array([spw(v) for v in np.repeat(yv, 8)])); obs.append(o)
    for i, bp in enumerate(plan["beams"]):                                                   # projector cones, brightest at the lens
        bp = np.asarray(bp, float); T = len(t); d = plan["nodes"][6] - bp; ln = np.linalg.norm(d, axis=1); ns = 40; nr = 12; Vc, Cc = [], []
        for a_ in range(nr + 1):
            for b_ in range(ns): ang = 2 * np.pi * b_ / ns; v = a_ / nr; r = .02 + .98 * v; Vc.append((r * math.cos(ang), r * math.sin(ang), v)); Cc.append((*(wh * .6 + cy * .4), .30 * (1 - v) ** 1.6 * (1.0 if b_ % 5 else 2.4)))
        me = bl_mesh(f"{ctx.name}_beam{i}", Vc, [(a_ * ns + b_, a_ * ns + (b_ + 1) % ns, (a_ + 1) * ns + (b_ + 1) % ns, (a_ + 1) * ns + b_) for a_ in range(nr) for b_ in range(ns)]); bl_color(me, np.array(Cc)); me.materials.append(holo_mat(f"{ctx.name}_HoloBeam{i}", fl, ctx.frames, t, "fin", L * 40, glow)); o = ctx.obj(f"beam{i}", me)
        bl_key_obj(o, ctx.frames, loc=np.tile(bp, (T, 1)), R=align(UP, d), scale=np.stack([np.full(T, .30 * L), np.full(T, .30 * L), ln], 1)); obs.append(o)
    for o in obs: o.visible_shadow = False
    if plan["light"]:                                                                         # what it throws on walls, wet road and car
        for i, (j, c, w) in enumerate(((2, cy, 1.0), (5, cy * .5 + mg * .5, 1.0), (9, mg, 1.1), (12, mg * .7 + wh * .3, .7))):
            d = bpy.data.lights.new(f"{ctx.name}_cast{i}", "POINT"); d.color = tuple(np.clip(c, 0, 1)); d.shadow_soft_size = .10 * L; o = ctx.obj(f"cast{i}", d); o.visible_camera = o.visible_glossy = False; an_ = Anim(o); an_.vec("location", ctx.frames, plan["nodes"][j]); Anim(d).key("energy", 0, ctx.frames, 15.0 * L * L * w * plan["light"] * fl)


def nb_(sk): return sum(n.startswith("sp") for n in sk.n)


register("holo_fish", plan_holofish, build_holofish, doc="14 m volumetric hologram fish with veil fins, swimming along +Y; weave = metres it swings to each side; scan lines, dropouts, casts coloured light (night)")
