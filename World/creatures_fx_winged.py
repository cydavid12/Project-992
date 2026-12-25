"""creatures_fx_winged: dragon, giant_glider and falcon, second version: sculpted bodies, jointed wings with flexing membranes or real feather blades."""
import math
import numpy as np
import people_core as K
from heroes_core import *  # noqa
from heroes_sculpt import kf


# ---------------------------------------------------------------- shared
def weight_beat(ph, down=.60):
    """Wing angle 1..-1 for phase 0..1: a long loaded downstroke, a quicker unloaded upstroke. Also returns load -1..1."""
    p = np.mod(ph, 1.0); u = np.where(p < down, p / down * .5, .5 + (p - down) / (1 - down) * .5)
    return np.cos(2 * np.pi * u), np.sin(2 * np.pi * u)


def panel(A0, A1, B0, B1, na, nb, bones, W, sag=0.0, scallop=.0):
    """Membrane between two struts: A0->A1 and B0->B1 (rest points). Returns verts (na*nb), weights and the bulge profile."""
    V, w, g = [], [], []
    for i in range(na):
        a = i / (na - 1)
        for j in range(nb):
            b = j / (nb - 1); e = b * (1 - scallop * 4 * a * (1 - a) * b ** 2)
            V.append((A0 + (A1 - A0) * e) * (1 - a) + (B0 + (B1 - B0) * e) * a)
            r = np.zeros(W); sa = float(sstep(a, .02, .98)) * .5 + a * .5
            for (bn, wt), k in [(x, 1 - sa) for x in bones[0]] + [(x, sa) for x in bones[1]]:
                r[bn] += k * (wt(b) if callable(wt) else wt)
            w.append(r / r.sum()); g.append(4 * a * (1 - a) * (.25 + .75 * math.sin(math.pi * min(b * .62 + .1, 1))))
    F = [(i * nb + j, (i + 1) * nb + j, (i + 1) * nb + j + 1, i * nb + j + 1) for i in range(na - 1) for j in range(nb - 1)]
    return np.array(V), F, np.array(w), np.array(g)


def skin_mat(name, scale, rough=.55, bump=.5, wet=.2):
    import bpy
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bl_mat(name, rough=rough, spec=.45, coat=wet); nt = m.node_tree; N, L = nt.nodes, nt.links; bs = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); v = N.new("ShaderNodeTexVoronoi"); v.feature = "DISTANCE_TO_EDGE"; v.inputs["Scale"].default_value = scale
    n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale * .16; n.inputs["Detail"].default_value = 5
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, .55, 1); L.new(tc.outputs["Object"], mp.inputs[0]); L.new(mp.outputs[0], v.inputs["Vector"]); L.new(tc.outputs["Object"], n.inputs["Vector"])
    a = N.new("ShaderNodeMath"); a.operation = "MINIMUM"; a.inputs[1].default_value = .12; L.new(v.outputs["Distance"], a.inputs[0])
    s = N.new("ShaderNodeMath"); s.operation = "MULTIPLY_ADD"; s.inputs[1].default_value = 5.0; L.new(a.outputs[0], s.inputs[0]); L.new(n.outputs[0], s.inputs[2])
    b = N.new("ShaderNodeBump"); b.inputs["Strength"].default_value = bump; b.inputs["Distance"].default_value = 1.2 / scale; L.new(s.outputs[0], b.inputs["Height"]); L.new(b.outputs[0], bs.inputs["Normal"])
    at = N["Attribute"]; mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = .7
    L.new(at.outputs["Color"], mx.inputs[6]); r = N.new("ShaderNodeMapRange"); r.inputs[1].default_value, r.inputs[2].default_value, r.inputs[3].default_value, r.inputs[4].default_value = .3, .7, .45, 1.35
    L.new(n.outputs[0], r.inputs[0]); L.new(r.outputs[0], mx.inputs[7]); L.new(mx.outputs[2], bs.inputs["Base Color"])
    return m


def membrane_mat(name, colour, glow, vein, scale):
    """Thin living skin: lit from behind it glows; 'Col'.r carries the vein and strut darkening, noise adds branching vessels."""
    import bpy
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bl_mat(name, rough=.42, spec=.35); nt = m.node_tree; N, L = nt.nodes, nt.links; bs, at, out = N["Principled BSDF"], N["Attribute"], N["Material Output"]
    tc = N.new("ShaderNodeTexCoord"); d = N.new("ShaderNodeTexNoise"); d.inputs["Scale"].default_value = scale * .8; d.inputs["Detail"].default_value = 4; L.new(tc.outputs["Object"], d.inputs["Vector"])
    ad = N.new("ShaderNodeMix"); ad.data_type = "RGBA"; ad.blend_type = "LINEAR_LIGHT"; ad.inputs[0].default_value = .35 / scale * .5; L.new(tc.outputs["Object"], ad.inputs[6]); L.new(d.outputs["Color"], ad.inputs[7])
    v = N.new("ShaderNodeTexVoronoi"); v.feature = "DISTANCE_TO_EDGE"; v.inputs["Scale"].default_value = scale; L.new(ad.outputs[2], v.inputs["Vector"])
    r = N.new("ShaderNodeMapRange"); r.inputs[1].default_value, r.inputs[2].default_value, r.inputs[3].default_value, r.inputs[4].default_value = .0, .07, vein, 1.0; L.new(v.outputs["Distance"], r.inputs[0])
    q = N.new("ShaderNodeMath"); q.operation = "MULTIPLY"; L.new(r.outputs[0], q.inputs[0]); L.new(at.outputs["Fac"], q.inputs[1])
    q2 = N.new("ShaderNodeMath"); q2.operation = "MULTIPLY"; L.new(q.outputs[0], q2.inputs[0]); r2 = N.new("ShaderNodeMapRange"); r2.inputs[1].default_value, r2.inputs[2].default_value, r2.inputs[3].default_value, r2.inputs[4].default_value = .3, .7, .6, 1.2; L.new(d.outputs[0], r2.inputs[0]); L.new(r2.outputs[0], q2.inputs[1])
    def tint(c):
        x = N.new("ShaderNodeMix"); x.data_type = "RGBA"; x.inputs[6].default_value = (c[0] * .12, c[1] * .10, c[2] * .10, 1); x.inputs[7].default_value = (*c, 1); L.new(q2.outputs[0], x.inputs[0]); return x.outputs[2]
    L.new(tint(colour), bs.inputs["Base Color"]); tr = N.new("ShaderNodeBsdfTranslucent"); L.new(tint(glow), tr.inputs[0])
    mix = N.new("ShaderNodeMixShader"); mix.inputs[0].default_value = .62; L.new(bs.outputs[0], mix.inputs[1]); L.new(tr.outputs[0], mix.inputs[2]); L.new(mix.outputs[0], out.inputs[0])
    return m


def bl_mist(ctx, name, centres, radii, strength=.5, colour=(.93, .95, 1.0), wind=(1.5, .5, 0), fade=1.5):
    """Banks of real-scale mist: soft shells lit evenly from both sides, so they take the colour of the sky and sun. Fade in and out with the event."""
    import bpy
    m = bpy.data.materials.get("HX_Mist")
    if m is None:
        m = bl_mat_soft("HX_Mist", color=colour, noise_scale=1.9); nt = m.node_tree; N, L = nt.nodes, nt.links; bs = N["Principled BSDF"]
        geo = N.new("ShaderNodeNewGeometry"); df = N.new("ShaderNodeBsdfDiffuse"); tr = N.new("ShaderNodeBsdfTranslucent"); tp = N.new("ShaderNodeBsdfTransparent"); mx, m2 = N.new("ShaderNodeMixShader"), N.new("ShaderNodeMixShader")
        for q in (df, tr):
            q.inputs["Color"].default_value = (*colour, 1); L.new(geo.outputs["Incoming"], q.inputs["Normal"])
        mx.inputs[0].default_value = .5; L.new(df.outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2]); al = bs.inputs["Alpha"].links[0].from_socket
        L.new(al, m2.inputs[0]); L.new(tp.outputs[0], m2.inputs[1]); L.new(mx.outputs[0], m2.inputs[2]); L.new(m2.outputs[0], N["Material Output"].inputs[0]); N["Now"].outputs[0].default_value = .9 * 6
        N["Life"].outputs[0].default_value = 60.0; N["Now"].outputs[0].default_value = 30.0
    me = bpy.data.meshes.get("HX_mist_puff")
    if me is None:
        V, F = ellipsoid((0, 0, 0), (1, 1, 1), nu=40, nv=24); me = bl_mesh("HX_mist_puff", V, F); me.materials.append(m)
    t = np.linspace(0, (ctx.frames[-1] - ctx.frames[0]) / ctx.fps, len(ctx.frames)); env = bump(t, 0.05, fade, t[-1] - fade, t[-1] - .05)
    for i, (c, r) in enumerate(zip(centres, radii)):
        ob = ctx.obj(f"{name}{i}", me); r = np.broadcast_to(np.asarray(r, float), (3,)); ob.scale = r; ob.rotation_euler = (.3 * h01(i, 1), .3 * h01(i, 2), 6.28 * h01(i, 3)); ob.visible_shadow = False
        bl_key_obj(ob, ctx.frames, loc=np.asarray(c, float) + np.outer(t, wind), alpha=2 * strength * env)


def flight(seed, fps, length, speed, swx, swz, fx=.5, fz=.8):
    dur = float(np.clip(length / speed, 5, 20)); t = np.arange(0, dur + 1e-6, 1.0 / fps); s = t / dur
    P = np.stack([swx * np.sin(2 * np.pi * (fx * s + h01(seed, 1))), -length / 2 + length * s, swz * np.sin(2 * np.pi * (fz * s + h01(seed, 2)))], 1)
    vel = deriv(P, 1 / fps); acc = smooth_t(deriv(vel, 1 / fps), int(fps * .5))
    return t, P, vel, np.clip(np.arctan2((acc * unit(np.cross(vel, UP))).sum(1), G) * 1.6, -.7, .7)


# ================================================================ dragon
SPY = np.array([.43, .37, .30, .23, .16, .07, -.03, -.12, -.20, -.28, -.36, -.44, -.51, -.57])          # spine joints, head to tail tip, unit length
WR = dict(S=(.040, .115, .022), E=(.150, .060, .030), W=(.275, .165, .030), f1=(.585, .045, .02), f2=(.545, -.150, .02), f3=(.415, -.265, .02), f4=(.250, -.285, .02), H=(.030, -.170, .0))


def dragon_body(L):
    E, B, U = K.ellipsoid, K.limb, K.union
    sp = lambda y: (0, y, 0)
    torso = U([E((0, .075, -.008), (.047, .105, .052)), E((0, -.055, -.002), (.036, .10, .036)), E((0, .10, -.040), (.018, .075, .022)),
               B((0, .16, .004), (0, .37, .030), (0, .3, .75, 1), (.036, .024, .018, .017), bow=(0, 0, -.006)),
               B((0, -.12, 0), (0, -.57, .004), (0, .25, .6, 1), (.030, .019, .010, .0025))], .030)
    head = U([E((0, .392, .036), (.018, .030, .0165)), B((0, .400, .034), (0, .455, .024), (0, .6, 1), (.0140, .0100, .0072)), B((0, .392, .020), (0, .447, .013), (0, 1), (.0100, .0052))], .008)
    gap = B((0, .418, .0205), (0, .470, .0165), (0, 1), (.0012, .0034), flat=5.0)
    extra = []
    for m in (1, -1):
        extra += [B((m * .012, .380, .046), (m * .030, .318, .066), (0, .5, 1), (.0052, .0038, .0008), bow=(0, 0, -.004)), B((m * .015, .386, .030), (m * .030, .350, .028), (0, 1), (.0040, .0006)),
                  B((m * .010, .398, .046), (m * .012, .415, .041), (0, 1), (.0048, .0030)),
                  E((m * .040, .110, .012), (.026, .040, .026)),
                  B((m * .026, -.125, -.006), (m * .050, -.185, -.022), (0, .5, 1), (.024, .021, .013)), B((m * .050, -.185, -.022), (m * .042, -.262, -.010), (0, .3, 1), (.014, .012, .006)),
                  B((m * .042, -.262, -.010), (m * .044, -.300, -.016), (0, 1), (.007, .005))]
        for d in (-.012, 0, .012):
            extra.append(B((m * .044 + d * .4, -.296, -.016), (m * .044 + d, -.330, -.024), (0, 1), (.0040, .0008)))
    ridge = [B((0, y, .030 if y > .15 else .040 * (1 - abs(y - .06) * 1.6)), (0, y - .028, (.030 if y > .15 else .040 * (1 - abs(y - .06) * 1.6)) + .016 * (1 - abs(y) * 1.1)), (0, 1), (.0050, .0008)) for y in np.linspace(.35, -.40, 26)]
    f0 = U([torso, head] + extra, .010)
    f1 = lambda p: K.smax(U([f0] + ridge, .004)(p), -gap(p), .002)
    V, Q = K.mesh_field(f1, (-.085, -.60, -.075), (.085, .48, .095), .0042, relax=1)
    return V * L, Q


def plan_dragon(seed=1, fps=30, size=38.0, length=380.0, speed=22.0, mist=.6, **_):
    """Origin: centre of a weaving pass along +Y at flight height. Body length `size` nose to tail tip, span about 1.15 * size. Best at 200 to 400 m."""
    t, path, vel, bank = flight(seed, fps, length, speed, 26.0, 9.0, fx=.7, fz=.9); L, T = size, len(t); dur = t[-1]
    fq = .30 * math.sqrt(38 / L); eff = 1 - .85 * np.clip(bump(t % 9.5, 5.2, 6.2, 8.0, 9.2), 0, 1)                    # three heavy beats, then a glide
    ph = np.cumsum(np.full(T, fq / fps)) + h01(seed, 5); a, load = weight_beat(ph)
    heave = .032 * L * eff * np.sin(2 * np.pi * (ph - .60)); path = path + np.outer(heave, UP); path[:, 2] -= heave.mean()
    sk = Skel(); nb = len(SPY) - 1; J0 = np.stack([0 * SPY, SPY, np.interp(SPY, [-.57, .16, .30, .37, .43], [0, 0, .018, .030, .030])], 1) * L
    iw = 5                                                                              # bone under the wings
    order = [iw] + list(range(iw - 1, -1, -1)) + list(range(iw + 1, nb))
    for j in order:                                                                     # head side hangs on the chest one way, tail the other
        if j == iw: sk.add("sp5", None, J0[iw], J0[iw + 1])
        elif j < iw: sk.add(f"sp{j}", f"sp{j+1}", J0[j + 1], J0[j])
        else: sk.add(f"sp{j}", f"sp{j-1}", J0[j], J0[j + 1])
    chest = frame_fwd(vel, UP, bank) @ rx(.05 + .07 * eff * np.sin(2 * np.pi * (ph - .1)))
    Gd = {"sp5": chest}; turn = np.gradient(np.unwrap(np.arctan2(-vel[:, 0], vel[:, 1])), 1 / fps)
    for j in range(iw - 1, -1, -1):                                                      # neck keeps the head level and looks into the turn
        k = iw - j; Gd[f"sp{j}"] = Gd[f"sp{j+1}"] @ rz(.16 * turn * k / 2 + .05 * noise(t, seed + 20, .13) * (j < 3)) @ rx((-.055 * eff * np.sin(2 * np.pi * (ph - .1)) + (.07 if k < 3 else -.05)) - (.02 * k if j == 0 else 0)) @ ry(-bank * .13)
    for j in range(iw + 1, nb):
        k = j - iw; dl = delayed(np.stack([turn, eff * np.sin(2 * np.pi * (ph - .1))], 1), k * .13 * fps)
        Gd[f"sp{j}"] = Gd[f"sp{j-1}"] @ rz(-.12 * dl[:, 0] - .05 * np.sin(2 * np.pi * .21 * t - .55 * k + seed) * min(k / 3, 1)) @ rx(.045 * dl[:, 1] + .012)
    q = {k: np.array(v) * L for k, v in WR.items()}
    fold = np.clip(.10 + .62 * eff * np.clip(-load, 0, 1) ** .8 + .10 * (1 - eff), 0, 1); amp = eff * .62; rest = .10 + .10 * (1 - eff)
    for S, m in (("R", 1), ("L", -1)):
        p = {k: v * [m, 1, 1] for k, v in q.items()}
        sk.add(f"h{S}", "sp5", p["S"], p["E"]).add(f"r{S}", f"h{S}", p["E"], p["W"])
        for i in range(1, 5): sk.add(f"f{i}{S}", f"r{S}", p["W"], p[f"f{i}"])
        al, ld = weight_beat(ph - .055); a2, _l = weight_beat(ph - .13)
        Gd[f"h{S}"] = chest @ ry(-m * (rest + amp * a + .10 * bank * -m)) @ rz(-m * .42 * fold)
        Gd[f"r{S}"] = Gd[f"h{S}"] @ ry(-m * (.34 * amp * al + .18 * fold - .03)) @ rz(m * .80 * fold)
        for i in range(1, 5):
            base = Gd[f"r{S}"] @ ry(-m * (.50 * amp * a2 - .26 * fold - .05)) @ rz(-m * (.95 - .20 * (i - 1)) * fold)
            Gd[f"f{i}{S}"] = base @ rx(.10 * load * eff * (i - 1) * .4)
    J = sk.solve({"sp5": path + np.einsum("tij,j->ti", chest, J0[iw] - [0, .02 * L, 0])}, Gd)
    return dict(t=t, path=path, duration=float(dur), radius=L * .7, sk=sk, G=Gd, J=J, L=L, load=load * eff, mist=mist, kind="dragon",
                cues=[dict(t=float(dur / 2), id="dragon_pass", pos=tuple(path[T // 2]))] + [dict(t=float(t[i]), id="wing_beat", pos=tuple(path[i])) for i in np.flatnonzero((np.diff(np.floor(ph)) > 0) & (eff[1:] > .6))])


def strut_parts(p, L, m):
    """Arm and finger bones as slim tubes with knuckles, tagged with the bone that carries them."""
    def st(a, b, r0, r1, bone, bow=.0):
        s = np.linspace(0, 1, 9)[:, None]; pth = a + (b - a) * s + np.array([0, 0, bow]) * 4 * s * (1 - s); r = np.interp(s[:, 0], [0, .08, .5, .92, 1], [r0 * 1.25, r0, (r0 + r1) * .46, r1, r1 * .8])
        return tube(pth, r * L, right=(0, 0, 1), seg=10), bone
    out = [st(p["S"], p["E"], .0165, .0105, "h"), st(p["E"], p["W"], .0110, .0070, "r")]
    for i, r in ((1, .0062), (2, .0050), (3, .0046), (4, .0044)): out.append(st(p["W"], p[f"f{i}"], r, .0009, f"f{i}", bow=.006 * L))
    out.append((tube([p["W"], p["W"] + np.array([m * .010, .030, .004]) * L, p["W"] + np.array([m * .004, .046, -.006]) * L], np.array([.0050, .0032, .0004]) * L, right=(1, 0, 0), seg=8), "r"))
    return out


def build_dragon(plan, ctx):
    import bpy
    sk, L = plan["sk"], plan["L"]; arm = bl_armature(ctx, "rig", sk); spn = [n for n in sk.n if n.startswith("sp")]
    V, Q = dragon_body(L); me = bl_mesh(f"{ctx.name}_body", V, Q); names, W = bone_weights(V, sk, spn, sigma=.045 * L)
    x, y, z = (V / L).T; C = np.tile([.030, .036, .030], (len(V), 1)); belly = sstep(-z, -.004, .022) * (np.abs(x) < .05); C += np.outer(belly, [.11, .085, .050])
    C[(z > .036) & (np.abs(x) < .010) & (y < .36)] = (.075, .035, .018); C[(y > .31) & (np.abs(x) > .017) & (z > .048)] = (.13, .115, .09)
    eye = (np.abs(np.abs(x) - .0145) < .0035) & (np.abs(y - .404) < .0045) & (np.abs(z - .0385) < .0035); C[eye] = (.75, .32, .03)
    bl_color(me, C); hide = skin_mat("HX_Dragon", 95 / L); me.materials.append(hide); ob = ctx.obj("body", me); bl_skin(ob, arm, names, W)
    ix = {n: i for i, n in enumerate(sk.n)}; nW = len(sk.n); Vs, Fs, Ws, Gs, Cs = [], [], [], [], []; off = 0; sV, sF, sW = [], [], []
    for S, m in (("R", 1), ("L", -1)):
        p = {k: np.array(v) * L * [m, 1, 1] for k, v in WR.items()}; b = lambda n: ix[n + S]
        up = lambda e: 1 - e
        pans = [panel(p["W"], p["f1"], p["W"], p["f2"], 9, 15, ([(b("f1"), 1)], [(b("f2"), 1)]), nW, scallop=.17), panel(p["W"], p["f2"], p["W"], p["f3"], 9, 15, ([(b("f2"), 1)], [(b("f3"), 1)]), nW, scallop=.17),
                panel(p["W"], p["f3"], p["W"], p["f4"], 9, 15, ([(b("f3"), 1)], [(b("f4"), 1)]), nW, scallop=.15),
                panel(p["W"], p["f4"], p["E"], p["E"] + (p["f4"] - p["W"]) * [.60, .84, 1], 9, 15, ([(b("f4"), lambda q: .15 + .85 * q), (b("r"), lambda q: .85 * (1 - q))], [(b("r"), lambda q: .55 - .35 * q), (b("h"), lambda q: .45 - .20 * q), (b("f4"), lambda q: .30 * q), (ix["sp6"], lambda q: .25 * q)]), nW, scallop=.13),
                panel(p["E"], p["E"] + (p["f4"] - p["W"]) * [.60, .84, 1], p["S"], p["H"], 9, 15, ([(b("r"), lambda q: .55 - .35 * q), (b("h"), lambda q: .45 - .20 * q), (b("f4"), lambda q: .30 * q), (ix["sp6"], lambda q: .25 * q)], [(ix["sp5"], lambda q: 1 - q), (ix["sp6"], lambda q: q)]), nW, scallop=.10),
                panel(p["S"] + np.array([0, .035 * L, 0]), p["E"], p["S"] + np.array([0, .055, -.0]) * L, p["W"], 5, 13, ([(ix["sp5"], lambda q: 1 - min(q * 3, 1)), (b("h"), lambda q: min(q * 3, 1))], [(ix["sp5"], lambda q: 1 - min(q * 3, 1)), (b("h"), lambda q: min(q * 3, 1) * (1 - q)), (b("r"), lambda q: q)]), nW)]
        for V1, F1, W1, g in pans:
            na = len(V1); Vs.append(V1); Fs += [tuple(i + off for i in f) for f in F1]; Ws.append(W1); Gs.append(g); Cs.append(np.tile((.35 + .65 * np.clip(g * 1.8, 0, 1))[:, None], (1, 3))); off += na
        for (v, f), bn in strut_parts(p, L, m):
            o = sum(len(q) for q in sV); sV.append(v); sF += [tuple(i + o for i in q) for q in f]; w = np.zeros((len(v), nW)); w[:, b(bn)] = 1; sW.append(w)
    # tail fin: a small upright kite on the last bones
    V1, G1 = np.vstack(Vs), np.concatenate(Gs); me = bl_mesh(f"{ctx.name}_membrane", V1, Fs); bl_color(me, np.vstack(Cs)); me.materials.append(membrane_mat("HX_DragonSkin", (.050, .028, .022), (.40, .135, .055), .68, 34 / L))
    ob = ctx.obj("membrane", me); bl_shape(ob, "up", V1 + np.outer(G1, [0, 0, .030 * L])); bl_shape(ob, "down", V1 - np.outer(G1, [0, 0, .022 * L])); fl = plan["load"]; t = plan["t"]
    ripple = .10 * noise(t, ctx.seed + 4, 2.1); bl_key_shape(me, ctx.frames, up=np.clip(.30 + .70 * fl + ripple, 0, 1), down=np.clip(-fl * .8 - .15, 0, 1)); bl_skin(ob, arm, sk.n, np.vstack(Ws))
    s = ob.modifiers.new("sub", "SUBSURF"); s.levels = s.render_levels = 1
    v = np.vstack(sV); me = bl_mesh(f"{ctx.name}_struts", v, sF); bl_color(me, np.tile([.045, .040, .032], (len(v), 1))); me.materials.append(hide); ob = ctx.obj("struts", me); bl_skin(ob, arm, sk.n, np.vstack(sW))
    bl_key_armature(arm, sk, plan["G"], plan["J"], ctx.frames); around(plan, ctx)


def around(plan, ctx):
    """Mist banks along the pass, so the creature goes in and out of them."""
    if not plan["mist"]:
        return
    P, L = plan["path"], plan.get("L", plan.get("span", 46.0)); n = 9; c, r = [], []
    for i in range(n):
        k = int((i + .5) / n * len(P)); c.append(P[k] + np.array([(h01(ctx.seed, i, 1) - .5) * 1.5, (h01(ctx.seed, i, 2) - .5) * .8, -.28 - .42 * h01(ctx.seed, i, 3)]) * L); q = L * (.55 + .5 * h01(ctx.seed, i, 4)); r.append((q, q * 1.25, q * .30))
    bl_mist(ctx, "mist", c, r, strength=plan["mist"])


register("dragon", plan_dragon, build_dragon, doc="38 m dragon-like creature: heavy wing beats, flexing translucent wings, mist banks")


# ================================================================ giant glider: a living sail
def plan_glider(seed=1, fps=30, span=46.0, length=420.0, speed=24.0, mist=.6, **_):
    """Origin: centre of the crossing at flight height, travels +Y with one slow bank; one deep stretch of the wings. Best at 250 to 450 m."""
    t, path, vel, bank = flight(seed, fps, length, speed, 40.0, 6.0, fx=.45, fz=.5); T, D = len(t), t[-1]; k = span; sk = Skel()
    sk.add("body", None, (0, .10 * k, 0), (0, -.06 * k, 0)).add("neck", "body", (0, .10 * k, 0), (0, .19 * k, .004 * k)).add("head", "neck", (0, .19 * k, .004 * k), (0, .25 * k, .0))
    for i in range(5): sk.add(f"tl{i}", "body" if i == 0 else f"tl{i-1}", (0, (-.06 - .075 * i) * k, 0), (0, (-.135 - .075 * i) * k, 0))
    turn = np.gradient(np.unwrap(np.arctan2(-vel[:, 0], vel[:, 1])), 1 / fps); st = bump(t, .34 * D, .46 * D, .50 * D, .66 * D); dive = bump(t, .28 * D, .38 * D, .42 * D, .52 * D)
    Gd = {"body": frame_fwd(vel, UP, bank) @ rx(.04 + .05 * noise(t, seed + 2, .10))}; Gd["neck"] = Gd["body"] @ rz(.5 * turn + .10 * noise(t, seed + 3, .11)) @ rx(-.06); Gd["head"] = Gd["neck"] @ rz(.8 * turn + .22 * noise(t, seed + 5, .13)) @ rx(-.10 + .06 * noise(t, seed + 6, .15)) @ ry(-.4 * bank)
    for i in range(5): Gd[f"tl{i}"] = Gd["body" if i == 0 else f"tl{i-1}"] @ rz(-.35 * delayed(turn, (i + 1) * 5) - .035 * np.sin(2 * np.pi * .17 * t - .6 * i)) @ rx(.03 * np.sin(2 * np.pi * .13 * t - .7 * i))
    ns = 5; x0 = .022; hx = (.5 - x0) / ns
    for S, m in (("R", 1), ("L", -1)):
        for j in range(ns):
            sk.add(f"w{S}{j}", "body" if j == 0 else f"w{S}{j-1}", (m * (x0 + j * hx) * k, .055 * k, .006 * k), (m * (x0 + (j + 1) * hx) * k, .055 * k, .006 * k))
            flex = (.09, .03, .015, .03, .09)[j] + .018 * np.sin(2 * np.pi * .16 * t - .8 * j + (0 if m > 0 else .5)) + .012 * noise(t, seed + 10 + j, .35) + (.16, .06, .0, -.10, -.18)[j] * st - (.10, .05, .02, .05, .08)[j] * dive * .6 - m * bank * .05
            Gd[f"w{S}{j}"] = Gd["body" if j == 0 else f"w{S}{j-1}"] @ ry(-m * flex) @ rz(-m * .03 * j * st) @ rx(.02 * noise(t, seed + 30 + j, .3) * j)
    J = sk.solve({"body": path}, Gd)
    return dict(t=t, path=path, duration=float(D), radius=span * .6, sk=sk, G=Gd, J=J, span=span, mist=mist, load=.55 + .45 * st - .5 * dive + .12 * noise(t, seed + 8, .5), cues=[dict(t=float(D / 2), id="glider_pass", pos=tuple(path[T // 2]))])


def build_glider(plan, ctx):
    sk, k = plan["sk"], plan["span"]; arm = bl_armature(ctx, "rig", sk); E, B = K.ellipsoid, K.limb
    fs = [E((0, .035, 0), (.030, .110, .022)), B((0, .09, .001), (0, .195, .004), (0, .5, 1), (.020, .0125, .0110)), E((0, .212, .003), (.0135, .026, .0095)), B((0, .222, .001), (0, .262, -.003), (0, 1), (.0085, .0022), flat=1.5),
          B((0, -.05, 0), (0, -.435, 0), (0, .3, 1), (.018, .0085, .0018))]
    for m in (1, -1):
        fs += [E((m * .030, .035, .002), (.035, .070, .012)), B((m * .008, .200, .009), (m * .017, .150, .022), (0, 1), (.0040, .0008)), B((0, -.39, 0), (m * .050, -.455, .002), (0, .6, 1), (.0040, .0060, .0010), flat=.28, side=(0, 0, 1))]
    fs += [B((0, y, .018), (0, y - .02, .030 - .02 * abs(y - .03)), (0, 1), (.0040, .0010)) for y in np.linspace(.12, -.10, 9)]
    V, Q = K.mesh_field(K.union(fs, .012), (-.075, -.47, -.04), (.075, .275, .05), .0036, relax=1); V = V * k
    me = bl_mesh(f"{ctx.name}_body", V, Q); names, W = bone_weights(V, sk, [n for n in sk.n if n[0] != "w"], sigma=.03 * k); x, y, z = (V / k).T
    C = np.tile([.17, .15, .115], (len(V), 1)); C[z > .012] = (.075, .070, .062); C[(np.abs(np.abs(x) - .0115) < .003) & (np.abs(y - .218) < .004) & (z > 0)] = (.01, .01, .01)
    bl_color(me, C); hide = skin_mat("HX_GliderHide", 70 / k, rough=.6, bump=.35); me.materials.append(hide); bl_skin(ctx.obj("body", me), arm, names, W)
    ns, x0 = 5, .022; nr = 11; nu, nv = nr * 4 + 1, 13; ix = {n: i for i, n in enumerate(sk.n)}; Vs, Ws, Cs, Gs, F, sV, sF, sW = [], [], [], [], [], [], [], []; off = 0
    le = lambda s: .125 + .055 * math.sin(math.pi * min(s * 1.05, 1)) - .20 * s ** 2.4                                        # swept, slightly hooked leading edge
    ch = lambda s: .235 * (1 - s ** 2.2) ** .62 + .012

    def wfn(ax):
        q = np.clip((ax - x0) / (.5 - x0), 0, 1) * ns; w = np.zeros(len(sk.n))
        for j in range(ns): w[ix[f"w{S}{j}"]] = max(0, 1 - abs(q - (j + .5)))
        if q < .5: w[ix[f"w{S}0"]] = .5 + q; w[ix["body"]] = .5 - q
        if q > ns - .5: w[ix[f"w{S}{ns-1}"]] = 1
        return w / w.sum()
    for S, m in (("R", 1), ("L", -1)):
        for i in range(nu):
            s = i / (nu - 1); ax = x0 + s * (.5 - x0); r = (s * nr) % 1.0; bul = math.sin(math.pi * r)
            for j in range(nv):
                v = j / (nv - 1); c = ch(s) * (1 - .16 * bul * v ** 3); z = .10 * ch(s) * math.sin(math.pi * v ** .7) - .02 * s * v
                Vs.append((m * ax * k, (le(s) - c * v) * k, (.006 + z * .55) * k)); Ws.append(wfn(ax)); Gs.append(bul * math.sin(math.pi * min(v * .75 + .12, 1)) + .35 * math.sin(math.pi * v)); Cs.append(.45 + .55 * min(1, bul * 2.2))
        F += [(off + i * nv + j, off + (i + 1) * nv + j, off + (i + 1) * nv + j + 1, off + i * nv + j + 1) for i in range(nu - 1) for j in range(nv - 1)]; off += nu * nv
        parts = []
        for i in range(nr + 1):
            s = i / nr; ax = x0 + s * (.5 - x0); v = np.linspace(0, .98, 8); pt = np.stack([np.full(8, m * ax), le(s) - ch(s) * v, .0065 + .055 * ch(s) * np.sin(np.pi * v ** .7) - .011 * s * v], 1) * k
            parts.append((tube(pt, np.interp(v, [0, .4, 1], [.0030, .0020, .0005]) * k * (1.15 - .6 * s), right=(1, 0, 0), seg=8), wfn(ax)[None]))
        ss = np.linspace(0, 1, 30); pt = np.array([[m * (x0 + s * (.5 - x0)), le(s) + .001, .0065] for s in ss]) * k; v, f = tube(pt, np.interp(ss, [0, .5, 1], [.0085, .0055, .0008]) * k, right=(0, 1, 0), seg=10); parts.append(((v, f), None))
        for (v, f), w in parts:
            o = sum(len(q) for q in sV); sV.append(v); sF += [tuple(i + o for i in q) for q in f]; sW.append(np.repeat(w, len(v), 0) if w is not None else np.array([wfn(min(abs(q[0]) / k, .5)) for q in v]))
    Vs, G1 = np.array(Vs), np.array(Gs); me = bl_mesh(f"{ctx.name}_sail", Vs, F); bl_color(me, np.repeat(np.array(Cs)[:, None], 3, 1)); me.materials.append(membrane_mat("HX_GliderSail", (.26, .20, .115), (.80, .52, .20), .55, 26 / k))
    ob = ctx.obj("sail", me); bl_shape(ob, "fill", Vs + np.outer(G1, [0, 0, .013 * k])); bl_key_shape(me, ctx.frames, fill=np.clip(plan["load"], 0, 1)); bl_skin(ob, arm, sk.n, np.array(Ws)); s = ob.modifiers.new("sub", "SUBSURF"); s.levels = s.render_levels = 1
    v = np.vstack(sV); me = bl_mesh(f"{ctx.name}_ribs", v, sF); bl_color(me, np.tile([.085, .070, .050], (len(v), 1))); me.materials.append(hide); bl_skin(ctx.obj("ribs", me), arm, sk.n, np.vstack(sW))
    bl_key_armature(arm, sk, plan["G"], plan["J"], ctx.frames); around(plan, ctx)


register("giant_glider", plan_glider, build_glider, doc="46 m living sail with ribbed translucent wings, slow banked crossing along +Y")


# ================================================================ falcon
def plan_falcon(seed=1, fps=30, length=150.0, duration=6.5, drop=24.0, pace=None):
    """Origin: lowest point of the stoop. Without pace: cruises in high along +Y, stoops through the origin and pulls up (150 m of travel).
    pace = speed (m/s along +Y) or [(t, x, y, z, yaw), ...] of a moving car: the bird stoops to that car's side, flies level with it and climbs away;
    the origin is then the point it reaches beside the car, riding with it."""
    t = np.arange(0, duration + 1e-6, 1.0 / fps); D = duration; s = t / D; T = len(t)
    if pace is None:
        u = s + .07 * np.sin(2 * np.pi * (s - .15)); z = drop * (1 - sstep(s, .18, .52)) ** 1.3 + 11 * sstep(s, .55, 1.0) + .3 * noise(t, seed, .4)
        P = np.stack([3 * np.sin(2.4 * s + h01(seed, 1) * 6), -length / 2 + length * u, z], 1); fold = .95 * bump(s, .16, .27, .47, .6); beat = sstep(s, .55, .66)
    else:
        k = D / 6.5
        rel = kf(t, [(0, (17, 46, drop)), (1.0 * k, (11.5, 31, drop * .52)), (1.9 * k, (5.6, 14, 4.6)), (2.5 * k, (2.6, 6.0, .9)), (3.2 * k, (-.6, 2.4, .05)), (3.9 * k, (-2.9, 1.8, .25)), (4.6 * k, (-4.9, 3.6, 1.1)), (5.5 * k, (-9.5, 12, 6.0)), (D, (-22, 32, 19))])
        rel = smooth_t(rel, int(fps * .35))
        if np.ndim(pace) == 0:
            base, yw = np.outer(t, [0, float(pace), 0]), 0 * t
        else:
            q = np.array(pace, float); base = np.stack([np.interp(t, q[:, 0], q[:, i]) for i in (1, 2, 3)], 1); yw = np.interp(t, q[:, 0], q[:, 4])
        P = base + np.einsum("tij,tj->ti", rz(yw), rel) + np.stack([.05 * noise(t, seed + i, .8) for i in range(3)], 1)
        fold = .92 * bump(t, .15 * k, .7 * k, 1.8 * k, 2.6 * k); beat = np.maximum(bump(t, 3.0 * k, 3.2 * k, 3.7 * k, 3.95 * k), sstep(t, 4.5 * k, 4.9 * k))
    vel = deriv(P, 1 / fps); acc = smooth_t(deriv(vel, 1 / fps), int(fps * .25)); xr = unit(np.cross(vel, UP)); bank = np.clip(np.arctan2((acc * xr).sum(1), G) * 1.15, -1.15, 1.15)
    Rb = frame_fwd(vel, UP, smooth_t(bank, int(fps * .2))) @ rx(.06 + .10 * bump(s, .36, .44, .5, .6) + (0 if pace is None else .52 * bump(s, .37, .44, .56, .70) + .30 * sstep(s, .70, .82)))          # pulls out with the wings held against the air
    ph = np.cumsum(4.4 * (.8 + .4 * beat)) / fps; a, load = weight_beat(ph, .55)
    sk = Skel(); sk.add("body", None, (0, .10, 0), (0, -.13, 0)).add("head", "body", (0, .13, .012), (0, .235, .012)).add("tail", "body", (0, -.13, .004), (0, -.33, .0)); Gd = {"body": Rb}; Gd["head"] = Rb @ ry(-bank * .55) @ rz(.18 * noise(t, seed + 7, .5)) @ rx(-.05)
    Gd["tail"] = Rb @ ry(.25 * noise(t, seed + 8, .7) - bank * .2) @ rx(.10 * bump(s, .36, .44, .5, .62)); f = fold; amp = beat * (1 - f) * .62; dih = .10 * (1 - f)
    for S, m in (("R", 1), ("L", -1)):
        sk.add("h" + S, "body", (m * .035, .075, .022), (m * .125, .050, .026)).add("r" + S, "h" + S, (m * .125, .050, .026), (m * .245, .100, .026)).add("m" + S, "r" + S, (m * .245, .100, .026), (m * .350, .070, .026))
        a2, _ = weight_beat(ph - .06, .55); a3, _ = weight_beat(ph - .13, .55); tuck = np.clip(-load, 0, 1) * beat * .35
        Gd["h" + S] = Rb @ ry(-m * (dih + amp * a - .28 * f)) @ rz(-m * (.95 * f + .22 * tuck)); Gd["r" + S] = Gd["h" + S] @ ry(-m * (.30 * amp * a2 - .05 * f)) @ rz(m * (1.15 * f + .55 * tuck)); Gd["m" + S] = Gd["r" + S] @ ry(-m * (.45 * amp * a3 - .02 - .05 * f)) @ rz(-m * (1.52 * f + .60 * tuck))
        for i in range(10):
            an = PRIM[i]; b0 = np.array([m * (.245 + .105 * (i / 9)), .098 - .030 * (i / 9), .024]); sk.add(f"p{S}{i}", "m" + S, b0, b0 + .1 * np.array([m * math.sin(an), -math.cos(an), 0]))
            cl = an - PRIM[9]; Gd[f"p{S}{i}"] = Gd["m" + S] @ rz(m * -cl * (.80 * f + .30 * tuck)) @ rx(.10 * load * beat * (i / 9)) @ ry(-m * .12 * (1 - f) * (i / 9) ** 2)
    J = sk.solve({"body": P + np.einsum("tij,j->ti", Rb, [0, .10, 0])}, Gd)
    return dict(t=t, path=P, duration=float(D), radius=1.2, sk=sk, G=Gd, J=J, fold=f, cues=[dict(t=float(t[np.argmin(np.linalg.norm(P - P[0] * 0, axis=1))] if pace is None else 2.9 * D / 6.5), id="stoop_bottom", pos=tuple(P[int(.45 * T)]))])


PRIM = np.radians(np.interp(np.arange(10), [0, 4, 9], [14, 38, 74]))           # splay of the ten primaries from straight back towards the tip


def blade(root, d, side, n, ln, w, curve=0.0, tip=.35, cup=.10):
    """One feather: a cupped plate 4 points wide with a rounded tip."""
    s = np.linspace(0, 1, 13); rows = []
    for q in s:
        c = root + d * ln * q + side * curve * ln * q * q; k = w * (min(1, .45 + 2.6 * q) if q < .5 else 1) * (1 - max(0, (q - (1 - tip)) / tip) ** 2.2 * .93)
        rows.append([c + side * k * a - n * cup * w * (abs(a - .15) * 1.4) ** 1.6 for a in (-.42, -.12, .18, .62)])
    V = np.array(rows); return sheet(V)[0], sheet(V)[1], np.repeat(s, 4)


def build_falcon(plan, ctx):
    sk = plan["sk"]; arm = bl_armature(ctx, "rig", sk); E, B = K.ellipsoid, K.limb
    fs = [E((0, .045, -.004), (.056, .125, .054)), E((0, -.075, .002), (.038, .100, .034)), B((0, .13, .004), (0, .185, .014), (0, 1), (.044, .034)), E((0, .195, .016), (.0315, .038, .0305)), B((0, .218, .012), (0, .240, .006), (0, .6, 1), (.0135, .0095, .004)), B((0, .238, .008), (0, .243, -.004), (0, 1), (.0055, .0012))]
    for m in (1, -1): fs += [E((m * .040, .078, .014), (.028, .042, .022)), E((m * .017, -.085, -.026), (.011, .026, .011))]
    V, Q = K.mesh_field(K.union(fs, .022), (-.09, -.20, -.08), (.09, .27, .07), .0055, relax=1); x, y, z = V.T; me = bl_mesh(f"{ctx.name}_body", V, Q); names, W = bone_weights(V, sk, ["body", "head", "tail"], sigma=.03)
    slate, cream, dark = np.array([.115, .132, .158]), np.array([.72, .65, .52]), np.array([.018, .018, .020]); under = sstep(-z, -.010, .012)[:, None]; C = slate * (1 - under) + cream * under
    bar = (np.sin(y * 330 + 2 * np.sin(x * 90)) > .35) & (under[:, 0] > .6) & (y < .10); C[bar] = (.10, .085, .07); C[(y > .165)] = np.where(under[y > .165] > .75, cream, dark); C[(np.abs(x) > .018) & (y > .178) & (y < .212) & (z < .012) & (z > -.02)] = dark
    C[y > .226] = (.10, .11, .13); C[(y > .2235) & (y <= .2285) & (z > -.004)] = (.42, .30, .05); C[(np.abs(np.abs(x) - .029) < .005) & (np.abs(y - .208) < .0055) & (np.abs(z - .021) < .0055)] = (.004, .004, .004)
    bl_color(me, C); mat = bl_mat("HX_Feather", rough=.55, sheen=.25, translucent=.30); bodym = bl_mat("HX_Plumage", rough=.7, sheen=.35, grime=60.0); me.materials.append(bodym); bl_skin(ctx.obj("body", me), arm, names, W)
    ix = {n: i for i, n in enumerate(sk.n)}; Vs, Fs, Ws, Cs = [], [], [], []; off = 0

    def add(v, f, w, c):
        nonlocal off
        Vs.append(v); Fs.extend(tuple(i + off for i in q) for q in f); r = np.zeros((len(v), len(sk.n)))
        for n, k in w: r[:, ix[n]] += k
        Ws.append(r / r.sum(1, keepdims=True)); Cs.append(c); off += len(v)
    bars = lambda s, a, b, k: np.where((np.sin(s * k) > .15)[:, None], a, b)
    up = np.array([0, 0, 1.0])
    for S, m in (("R", 1), ("L", -1)):
        for i in range(10):                                                                 # primaries
            an = PRIM[i]; d = np.array([m * math.sin(an), -math.cos(an), 0]); b0 = np.array([m * (.245 + .105 * i / 9), .098 - .030 * i / 9, .024 - .0011 * i]); ln = np.interp(i, [0, 5, 8, 9], [.155, .200, .245, .235])
            v, f, s = blade(b0, d, np.array([d[1], -d[0], 0]) * -1.0 * m, up, ln, .030 - .0008 * i, curve=-.05, tip=.5); c = bars(s, np.array([.085, .093, .108]), np.array([.36, .32, .27]), 34); c[s > .82] = (.022, .023, .027); add(v, f, [(f"p{S}{i}", 1)], c)
        for i in range(12):                                                                 # secondaries
            q = i / 11; b0 = np.array([m * (.052 + .195 * q), .055 + .045 * q - .02 * math.sin(math.pi * q), .022 + .0006 * i]); d = unit(np.array([m * (.02 + .16 * q), -1, 0])); v, f, s = blade(b0, d, np.array([m, 0, 0.0]), up, .150 - .012 * q, .030, tip=.3)
            c = bars(s, np.array([.095, .106, .125]), np.array([.38, .34, .28]), 30); w = [("h" + S, max(0, 1 - q * 2.2)), ("r" + S, min(1, .15 + q * 2.0))]; add(v, f, w if i else [("h" + S, .6), ("body", .4)], c)
        for lay, (z0, L0, wd) in enumerate(((.029, .085, .021), (.032, .052, .018), (.0185, .080, .021))):                    # coverts, two above and one below
            for i in range(20):
                q = i / 19; X = .045 + .30 * q; yl = np.interp(X, [.045, .125, .245, .35], [.092, .068, .118, .083]); b = "h" if X < .125 else ("r" if X < .245 else "m"); an = .02 + .75 * max(0, q - .55) * 1.6; d = unit(np.array([m * math.sin(an), -math.cos(an), 0]))
                v, f, s = blade(np.array([m * X, yl, z0]), d, np.array([m * math.cos(an), math.sin(an) , 0.0]), up if lay < 2 else -up, L0 * (1 - .25 * q), wd, tip=.45); c = np.where((s > .8)[:, None], [.13, .14, .155], slate) if lay < 2 else bars(s, cream * .5, np.array([.12, .105, .09]), 26); add(v, f, [(b + S, 1)], c)
        pts = np.array([[m * .030, .085, .022], [m * .080, .078, .025], [m * .125, .066, .026], [m * .185, .096, .026], [m * .245, .116, .026], [m * .300, .102, .026], [m * .352, .080, .025]]); v, f = tube(pts, [.020, .017, .013, .0125, .0110, .008, .004], np.array([.020, .017, .013, .0125, .0110, .008, .004]) * .62, right=(0, 1, 0), seg=10)
        r = np.zeros((len(v), len(sk.n))); X = np.abs(v[:, 0]); r[:, ix["h" + S]] = 1 - sstep(X, .105, .145); r[:, ix["r" + S]] = sstep(X, .105, .145) * (1 - sstep(X, .225, .265)); r[:, ix["m" + S]] = sstep(X, .225, .265); Vs.append(v); Fs.extend(tuple(i + off for i in q) for q in f); Ws.append(r); Cs.append(np.where((v[:, 2:] < .020), cream * .8, slate)); off += len(v)
    for i in range(12):                                                                      # tail
        q = (i - 5.5) / 5.5; an = q * .20; d = np.array([math.sin(an), -math.cos(an), 0]); v, f, s = blade(np.array([.016 * q, -.135, .004 - .0022 * abs(q)]), d, np.array([math.cos(an), math.sin(an), 0]) * (1 if q > 0 else -1), up, .185, .021, tip=.18); c = bars(s, np.array([.055, .062, .075]), np.array([.24, .22, .19]), 38); c[s > .94] = (.5, .46, .40); add(v, f, [("tail", 1)], c)
    me = bl_mesh(f"{ctx.name}_feathers", np.vstack(Vs), Fs); bl_color(me, np.vstack(Cs)); me.materials.append(mat); bl_skin(ctx.obj("feathers", me), arm, sk.n, np.vstack(Ws)); bl_key_armature(arm, sk, plan["G"], plan["J"], ctx.frames)


register("falcon", plan_falcon, build_falcon, doc="peregrine with real feather blades: stoops, levels out beside the car, beats and climbs away")
