"""heroes_city: the human rig (skeleton, pose blending) and the wingsuit flyer. The New York performers are in heroes_cast.py."""
import math
import numpy as np
from heroes_core import *  # noqa

BODY = ["pelvis", "spine", "chest", "neck", "head"] + [f"{b}_{s}" for s in "RL" for b in ("ua", "fa", "ha", "th", "sh", "ft")]
LIMBS = (("ua", "chest"), ("fa", "chest"), ("ha", "chest"), ("th", "pelvis"), ("sh", "pelvis"), ("ft", "pelvis"))


def human_skel():
    sk = Skel()
    sk.add("pelvis", None, (0, 0, .95), (0, 0, 1.08)).add("spine", "pelvis", (0, 0, 1.08), (0, 0, 1.30))
    sk.add("chest", "spine", (0, 0, 1.30), (0, 0, 1.50)).add("neck", "chest", (0, 0, 1.50), (0, 0, 1.60)).add("head", "neck", (0, 0, 1.60), (0, 0, 1.78))
    for s, m in (("R", 1), ("L", -1)):
        sk.add(f"ua_{s}", "chest", (.19 * m, 0, 1.46), (.47 * m, 0, 1.46)).add(f"fa_{s}", f"ua_{s}", (.47 * m, 0, 1.46), (.73 * m, 0, 1.46))
        sk.add(f"ha_{s}", f"fa_{s}", (.73 * m, 0, 1.46), (.90 * m, 0, 1.46))
        sk.add(f"th_{s}", "pelvis", (.10 * m, 0, .93), (.13 * m, 0, .50)).add(f"sh_{s}", f"th_{s}", (.13 * m, 0, .50), (.15 * m, 0, .09))
        sk.add(f"ft_{s}", f"sh_{s}", (.15 * m, 0, .09), (.15 * m, .2, .02))
    return sk


def human_parts(hood=0.0, wraps=0.0, helmet=0.0, pack=False):
    P = [tube([(0, 0, .88), (0, 0, .96), (0, 0, 1.10), (0, .005, 1.28), (0, 0, 1.42), (0, 0, 1.50)], [.13, .168, .135, .165, .18, .12], [.09, .108, .095, .115, .105, .07], seg=16),
         tube([(0, 0, 1.46), (0, .01, 1.63)], .052, seg=10),
         ellipsoid((0, .012, 1.685), (.078 + helmet, .095 + helmet, .112 + helmet))]
    if hood:
        P.append(ellipsoid((0, -.02, 1.67), (.10 + hood, .115 + hood, .13 + hood)))
        P.append(tube([(0, -.03, 1.44), (0, -.035, 1.60)], [.15, .10], [.10, .09], seg=12))
    if pack:
        P.append(ellipsoid((0, -.13, 1.30), (.13, .07, .2)))
    for m in (1, -1):
        P.append(ellipsoid((.185 * m, 0, 1.455), (.068, .06, .06)))
        P.append(tube([(.17 * m, 0, 1.46), (.33 * m, 0, 1.46), (.47 * m, 0, 1.46)], [.056, .052, .043], right=(0, 1, 0), seg=10))
        P.append(tube([(.45 * m, 0, 1.46), (.56 * m, 0, 1.46), (.74 * m, 0, 1.46)], [.042 + wraps, .046 + wraps, .033 + wraps], right=(0, 1, 0), seg=10))
        P.append(ellipsoid((.81 * m, 0, 1.46), (.085, .045, .022)))
        P.append(tube([(.095 * m, 0, .97), (.11 * m, 0, .80), (.13 * m, 0, .50)], [.088, .083, .056], seg=12))
        P.append(tube([(.13 * m, 0, .52), (.14 * m, -.012, .36), (.15 * m, 0, .08)], [.052 + wraps, .058 + wraps, .038 + wraps], seg=10))
        P.append(ellipsoid((.15 * m, .075, .045), (.048, .125, .045)))
    return P


def sym(ua, fa, th, sh, thL=None, shL=None, **kw):
    mx = lambda v: np.array([-v[0], v[1], v[2]], float)
    d = dict(ua_R=np.array(ua, float), fa_R=np.array(fa, float), ua_L=mx(ua), fa_L=mx(fa), th_R=np.array(th, float), sh_R=np.array(sh, float),
             th_L=np.array(thL, float) if thL else mx(th), sh_L=np.array(shL, float) if shL else mx(sh))
    d.update(kw)
    return d


def mirror(p):
    q = dict(p)
    for b in ("ua", "fa", "th", "sh"):
        for a, c in (("R", "L"), ("L", "R")):
            v = np.asarray(p[f"{b}_{c}"], float)
            q[f"{b}_{a}"] = v * np.array([-1, 1, 1])
    for k in ("side", "twist", "hy"):
        if k in p:
            q[k] = -p[k]
    return q


SCAL = ("bend", "side", "twist", "hp", "hy", "pp", "point")


def blend(poses, weights):
    """poses: list of dicts, weights: list of (T,) arrays -> dict of (T,3)/(T,) arrays."""
    W = np.stack(weights)
    W = W / np.maximum(W.sum(0), 1e-9)
    out = {}
    for k in ("ua_R", "fa_R", "ua_L", "fa_L", "th_R", "sh_R", "th_L", "sh_L"):
        out[k] = unit(sum(W[i][:, None] * unit(poses[i][k])[None] for i in range(len(poses))))
    for k in SCAL:
        out[k] = sum(W[i] * poses[i].get(k, 0.0) for i in range(len(poses)))
    return out


def pose_body(sk, root, Rb, ps, aim=None):
    T = len(root)
    g = lambda k: np.broadcast_to(np.asarray(ps.get(k, 0.0), float), (T,))
    Gd = {"pelvis": Rb @ rx(-g("pp"))}
    half = rz(g("twist") / 2) @ ry(g("side") / 2) @ rx(-g("bend") / 2)
    Gd["spine"] = Gd["pelvis"] @ half
    Gd["chest"] = Gd["spine"] @ half
    hh = rz(g("hy") / 2) @ rx(-g("hp") / 2)
    Gd["neck"] = Gd["chest"] @ hh
    Gd["head"] = Gd["neck"] @ hh
    pt = g("point")[:, None]
    for s in "RL":
        for b, ref in LIMBS:
            n = f"{b}_{s}"
            if b == "ha":
                d = ps[f"fa_{s}"]
            elif b == "ft":
                dsh = unit(np.broadcast_to(ps[f"sh_{s}"], (T, 3)))
                d = unit(np.cross([1.0, 0, 0], dsh) * (1 - pt) + dsh * pt)
            else:
                d = ps[n]
            Gd[n] = Gd[ref] @ align(sk.dir(n), np.broadcast_to(d, (T, 3)))
    J = sk.solve({"pelvis": root}, Gd)
    if aim:
        for s, (target, w) in aim.items():
            d = unit(np.einsum("tji,tj->ti", Gd["chest"], target - J[f"ua_{s}"]))
            for b in ("ua", "fa", "ha"):
                n = f"{b}_{s}"
                base = unit(np.broadcast_to(ps[f"{'fa' if b == 'ha' else b}_{s}"], (T, 3)))
                Gd[n] = Gd["chest"] @ align(sk.dir(n), unit(base * (1 - w)[:, None] + d * w[:, None]))
        J = sk.solve({"pelvis": root}, Gd)
    return Gd, J


def build_human(ctx, plan, name, parts, colfn, mat, voxel=0.017):
    sk = plan["sk"]
    arm = bl_armature(ctx, name + "_rig", sk)
    me = bl_fuse(f"{ctx.name}_{name}", parts, voxel)
    V = bl_verts(me)
    names, W = bone_weights(V, sk, BODY, sigma=0.035)
    bl_color(me, colfn(V, [names[i] for i in W.argmax(1)]))
    me.materials.append(mat)
    ob = ctx.obj(name, me)
    bl_skin(ob, arm, names, W)
    bl_key_armature(arm, sk, plan["G"], plan["J"], ctx.frames)
    return arm, ob


# ================================================================ glide path / wingsuit
GLIDE = sym((.9, -.12, -.35), (.95, -.05, -.25), (.28, -.03, -1), (.3, -.02, -1), bend=-.18, hp=-.55, point=1.0)
FLARE = sym((.95, -.3, .1), (.9, -.2, .3), (.3, .25, -.95), (.28, -.2, -1), bend=-.3, hp=-.3, point=.8)


def _web(sk, side):
    m = 1 if side == "R" else -1
    S, Wr, Hp, Ak = np.array([.19 * m, -.05, 1.44]), np.array([.80 * m, -.05, 1.46]), np.array([.12 * m, -.05, .95]), np.array([.15 * m, -.05, .10])
    nu, nv = 11, 8
    P = np.zeros((nu, nv, 3)); W = np.zeros((nu * nv, len(BODY))); bi = BODY.index
    for i in range(nu):
        u = i / (nu - 1)
        for j in range(nv):
            v = j / (nv - 1)
            P[i, j] = (S + (Wr - S) * u) * (1 - v) + (Hp + (Ak - Hp) * u) * v
            a = float(sstep(u, .36, .56)); tors = float(1 - sstep(u, 0, .18))
            w = W[i * nv + j]
            w[bi(f"ua_{side}")] += (1 - v) * (1 - a) * (1 - tors); w[bi(f"fa_{side}")] += (1 - v) * a
            w[bi(f"th_{side}")] += v * (1 - a) * (1 - tors); w[bi(f"sh_{side}")] += v * a
            w[bi("chest")] += tors * (1 - v); w[bi("pelvis")] += tors * v
    V, F = sheet(P)
    uu = np.repeat(np.linspace(0, 1, nu), nv); vv = np.tile(np.linspace(0, 1, nv), nu)
    return V, F, W, uu, vv


def plan_glide(seed=1, fps=30, length=150.0, speed=17.0, glide=3.4, style="cape", flare=True, smoke=False, sway=5.0):
    """Origin: start height on the path centre line; glides along +Y from -length/2, losing length/glide of height."""
    dur = float(np.clip(length / speed, 5, 20))
    t = np.arange(0, dur + 1e-6, 1.0 / fps)
    s = t / dur
    T = len(t)
    fl = sstep(s, .8, 1.0) if flare else np.zeros(T)
    y = -length / 2 + length * (s - .06 * fl * (s - .8))
    x = hr(seed, 1, -3, 3) + sway * np.sin(2 * math.pi * (.55 * s + h01(seed, 2))) + .4 * noise(t, seed, .3)
    z = -(length / glide) * (s - .5 * fl * (s - .8)) + .5 * noise(t, seed + 1, .25)
    path = np.stack([x, y, z], 1)
    vel = deriv(path, 1 / fps)
    acc = deriv(vel, 1 / fps)
    vh = unit(vel)
    xr = unit(np.cross(vh, UP))
    bank = smooth_t(np.arctan2((acc * xr).sum(1), G), int(fps * .4)) * 1.3 + .05 * noise(t, seed + 2, .7)
    zp = np.cross(xr, vh)
    xb = xr * np.cos(bank)[:, None] - zp * np.sin(bank)[:, None]
    aoa = .12 + .5 * fl
    Rb = frame(unit(vh + aoa[:, None] * np.cross(xb, vh)), xb)
    ps = blend([GLIDE, FLARE], [1 - fl + 1e-4, fl])
    ps["side"] = .06 * noise(t, seed + 3, .6); ps["twist"] = -bank * .3
    sk = human_skel()
    Gd, J = pose_body(sk, path, Rb, ps)
    ankle = sk.tip("sh_L", Gd, J)
    cues = [dict(t=float(dur * .5), id="pass", pos=tuple(path[T // 2]))]
    return dict(t=t, path=path, duration=dur, radius=1.6, cues=cues, sk=sk, G=Gd, J=J, style=style, smoke=smoke, ankle=ankle, vel=vel)


def _glide_col(style):
    def f(V, bones):
        bone = np.array(bones)
        if style == "cape":
            C = np.tile([.02, .15, .16], (len(V), 1)); C[bone == "head"] = (.7, .7, .66)
            C[np.isin(bone, ["ha_R", "ha_L", "ft_R", "ft_L"])] = (.03, .03, .03)
        else:
            C = np.tile([.72, .1, .025], (len(V), 1)); C[bone == "head"] = (.8, .8, .8)
            C[np.isin(bone, ["sh_R", "sh_L", "ft_R", "ft_L", "ha_R", "ha_L"])] = (.03, .03, .03)
        return C
    return f


def build_glide(plan, ctx):
    style = plan["style"]
    arm, body = build_human(ctx, plan, "flyer", human_parts(helmet=.02, pack=True), _glide_col(style), bl_mat("HX_Suit", rough=.62, sheen=.08))
    wm = bl_mat("HX_Web_" + style, rough=.55, sheen=.2, translucent=.3)
    t = plan["t"]
    for side in "RL":
        V, F, W, uu, vv = _web(plan["sk"], side)
        me = bl_mesh(f"{ctx.name}_web{side}", V, F)
        if style == "cape":
            C = np.tile([.5, .51, .5], (len(V), 1)); C[(np.round(uu * 10) % 2 == 0)] = (.33, .34, .34); C[vv > .93] = (.08, .08, .08)
        else:
            C = np.tile([.72, .1, .025], (len(V), 1)); C[(uu > .86) | (vv > .9)] = (.03, .03, .03)
        bl_color(me, C)
        me.materials.append(wm)
        ob = ctx.obj(f"web{side}", me)
        bl_shape(ob, "billow", V + np.outer(np.sin(np.pi * uu) * np.sin(np.pi * vv), [0, -.11, 0]))
        bl_key_shape(me, ctx.frames, billow=.55 + .35 * noise(t, ctx.seed + (side == "R"), 3.5))
        bl_skin(ob, arm, BODY, W)
        s = ob.modifiers.new("sub", "SUBSURF"); s.levels = s.render_levels = 1
    # leg web
    sk = plan["sk"]; bi = BODY.index
    nu, nv = 6, 5
    P = np.zeros((nu, nv, 3)); W = np.zeros((nu * nv, len(BODY)))
    for i in range(nu):
        u = i / (nu - 1)
        a = np.array([.11, -.05, .9]) + (np.array([.15, -.05, .12]) - np.array([.11, -.05, .9])) * u
        for j in range(nv):
            v = j / (nv - 1)
            P[i, j] = a * [1 - 2 * v, 1, 1]
            k = float(sstep(u, .4, .6))
            W[i * nv + j, bi("th_R")] = (1 - v) * (1 - k); W[i * nv + j, bi("sh_R")] = (1 - v) * k
            W[i * nv + j, bi("th_L")] = v * (1 - k); W[i * nv + j, bi("sh_L")] = v * k
    V, F = sheet(P)
    me = bl_mesh(f"{ctx.name}_webC", V, F)
    bl_color(me, np.tile([.33, .34, .34] if style == "cape" else [.03, .03, .03], (len(V), 1)))
    me.materials.append(wm)
    ob = ctx.obj("webC", me)
    bl_skin(ob, arm, BODY, W)
    if plan["smoke"]:
        import bpy
        A = plan["ankle"]
        A = A + np.stack([noise(t * .9, ctx.seed + 40 + j, 1.0, 3) for j in range(3)], 1) * .7
        V, F = tube(A, 1.3 * (.75 + .45 * noise(t * 1.7, ctx.seed + 50, 1.0, 3)), right=(0, 0, 1), seg=10, cap=False)
        me = bl_mesh(f"{ctx.name}_smoke", V, F)
        at = me.attributes.new("birth", "FLOAT", "POINT")
        at.data.foreach_set("value", np.repeat(t, 10))
        sm = bl_mat_soft(f"{ctx.name}_Smoke", color=(.9, .9, .9), noise_scale=.5).copy()
        sm.node_tree.nodes["Life"].outputs[0].default_value = 5.0
        Anim(sm.node_tree).key('nodes["Now"].outputs[0].default_value', 0, ctx.frames, t)
        me.materials.append(sm)
        ob = ctx.obj("smoke", me)
        ob.color = (1, 1, 1, .6)
        ob.visible_shadow = False


register("wingsuit", lambda **k: plan_glide(**{"style": "wingsuit", "speed": 48.0, "glide": 2.6, "length": 700.0, "flare": False, "smoke": True, "sway": 12.0, **k}),
         build_glide, doc="wingsuit flyer with a smoke trail along a ridge; 700 m in about 15 s",
         test=dict(pos=(-60, 330, 330), heading=math.radians(-78), backdrop="ridge", sun=(40, 200), haze=.0004, crop=(900, 420), n=6, track=.5))
