"""heroes_city: original human performers. acrobat (twin-line swing), glide_partner, ledge_watcher, wingsuit.
Designs are our own: graphite suit with bone-white wraps and saffron sash; teal flyer with a battened grey glide cape;
hooded grey-olive coat. No emblems, no copied costume."""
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


def cloth_bones(sk, prefix, roots, nb, dl):
    """Adds nc chains of nb bones hanging down from rest roots; returns rest sheet (V,F), bone names, weights."""
    roots = np.asarray(roots, float)
    nc = len(roots)
    for c in range(nc):
        for k in range(nb):
            sk.add(f"{prefix}{c}_{k}", None, roots[c] - [0, 0, k * dl], roots[c] - [0, 0, (k + 1) * dl])
    cols = np.linspace(0, nc - 1, (nc - 1) * 2 + 1) if nc > 1 else np.array([0.0])
    rows = np.linspace(0, nb, nb * 2 + 1)
    names = [f"{prefix}{c}_{k}" for c in range(nc) for k in range(nb)]
    P, W = [], []
    for u in cols:
        c0 = int(min(math.floor(u), nc - 1)); c1 = min(c0 + 1, nc - 1); fu = u - c0
        col = []
        for r in rows:
            col.append((roots[c0] * (1 - fu) + roots[c1] * fu) - [0, 0, r * dl])
            w = np.zeros(nc * nb)
            b = r - 0.5
            k0 = int(np.clip(math.floor(b), 0, nb - 1)); k1 = int(np.clip(k0 + 1, 0, nb - 1)); fb = float(np.clip(b - k0, 0, 1))
            for c, wc in ((c0, 1 - fu), (c1, fu)):
                w[c * nb + k0] += wc * (1 - fb); w[c * nb + k1] += wc * fb
            W.append(w)
        P.append(col)
    P = np.array(P)
    if nc == 1:                                        # ribbon: give it width
        P = np.stack([P[0] - [.035, 0, 0], P[0] + [.035, 0, 0]])
        W = W + W
    V, F = sheet(P)
    return (V, F), names, np.array(W)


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


def add_cloth(ctx, arm, name, cl, col, mat):
    (V, F), names, W = cl
    me = bl_mesh(f"{ctx.name}_{name}", V, F)
    bl_color(me, np.broadcast_to(np.asarray(col, float), (len(V), 3)) if np.ndim(col) == 1 else col)
    me.materials.append(mat)
    ob = ctx.obj(name, me)
    bl_skin(ob, arm, names, W)
    s = ob.modifiers.new("sub", "SUBSURF"); s.levels = s.render_levels = 1
    return ob


# ================================================================ acrobat
A_BACK = sym((.25, 0, 1), (.2, 0, 1), (.10, -.45, -.9), (.08, -.95, -.35), bend=-.28, hp=-.2, point=.7)
A_HANG = sym((.25, 0, 1), (.2, 0, 1), (.10, -.08, -1), (.08, -.3, -1), thL=(-.12, .18, -1), shL=(-.1, -.45, -.9), bend=-.1, point=.7)
A_KICK = sym((.25, 0, 1), (.2, 0, 1), (.12, .9, -.5), (.1, .8, -.6), thL=(-.12, .5, -.87), shL=(-.1, -.1, -1), bend=.32, hp=.2, point=.8)
A_LAY = sym((.85, -.1, .5), (.9, .05, .45), (.2, .45, -.9), (.15, -.75, -.65), thL=(-.25, -.5, -.85), shL=(-.2, -.95, -.3), bend=-.32, hp=-.3, point=.8)
A_TUCK = sym((.35, .6, -.7), (.1, .9, .1), (.14, .95, -.25), (.12, -.15, -1), bend=.75, hp=.5, point=.5)
A_REACH = sym((.45, .35, .85), (.45, .35, .85), (.12, .3, -.95), (.1, -.5, -.85), thL=(-.15, -.35, -.95), shL=(-.1, -.9, -.45), bend=-.15, hp=-.25, point=.7)


def _swing_sim(seed, W, length, line):
    dt = 1 / 240.0
    g = np.array([0, 0, -G])
    p = np.array([hr(seed, 1, -.1, .1) * W, -length / 2, 0.0])
    el, yaw, sp = -math.radians(hr(seed, 3, 30, 38)), hr(seed, 4, -.05, .05), hr(seed, 2, 11, 13)
    v = sp * np.array([math.sin(yaw) * math.cos(el), math.cos(yaw) * math.cos(el), math.sin(el)])
    elev = lambda v: math.atan2(v[2], math.hypot(v[0], v[1]))

    def swing(p, v, C, a, rho, i):
        gp = g - a * (g @ a)
        rel, reel, out, up = math.radians(hr(seed, 40 + i, 36, 46)), hr(seed, 60 + i, .5, 1.5), [], False
        for n in range(int(8 / dt)):
            rh = unit(p - C)
            v = v + (gp - rh * (gp @ rh) - rh * (v @ v) / rho) * dt
            p = p + v * dt
            if v[2] > 0 and rho > 10:
                rn = rho - reel * dt; v = v * (rho / rn); rho = rn
            r = p - C; r = r - a * (r @ a); rh = unit(r)
            p = C + rh * rho; v = v - rh * (v @ rh); v = v - a * (v @ a)
            out.append((p, v))
            if v[2] > 0:
                up = True
                if elev(v) >= rel or v @ v < 30:
                    break
            elif up:
                break
        return out

    def attach(p, v, i):
        vh = unit(v)
        a0 = unit(np.array([1.0, 0, 0]) - vh[0] * vh)
        e1 = np.cross(vh, a0)
        if e1[2] < 0:
            e1 = -e1
        best = None
        rho = line * hr(seed, 20 + i, .85, 1.15)
        for beta in (-.32, -.16, 0.0, .16, .32):
            a = math.cos(beta) * a0 + math.sin(beta) * e1
            e = math.cos(beta) * e1 - math.sin(beta) * a0
            C = p + rho * e
            out = swing(p, v, C, a, rho, i)
            pr, vr = out[-1]
            sc = abs(pr[0] + vr[0] * 1.2) + 6 * abs(beta + .1 * (h01(seed, 30 + i) - .5))
            if best is None or sc < best[0]:
                best = (sc, C, a, out)
        return best[1:]

    P, V, segs, i = [], [], [], 0
    while True:
        C, a, out = attach(p, v, i)
        n0 = len(P)
        P += [o[0] for o in out]; V += [o[1] for o in out]
        p, v = out[-1]
        segs.append(dict(kind="swing", n0=n0, n1=len(P), C=C, AR=C + a * ((W / 2 - C[0]) / a[0]), AL=C + a * ((-W / 2 - C[0]) / a[0])))
        if p[1] > length / 2 + 3 or len(P) * dt > 21:
            break
        att, n0, tf = math.radians(hr(seed, 80 + i, 32, 44)), len(P), 0.0
        while True:
            v = v + (g - .003 * np.linalg.norm(v) * v) * dt; p = p + v * dt; tf += dt
            P.append(p); V.append(v)
            if (tf >= .55 and v[2] < 0 and elev(v) <= -att) or tf > 2.4:
                break
        segs.append(dict(kind="fly", n0=n0, n1=len(P), flip=(tf > 1.0 and h01(seed, 90 + i) < .6)))
        i += 1
    P, V = np.array(P), np.array(V)
    over = np.nonzero(P[:, 1] > length / 2)[0]
    N = min(len(P), int(20 / dt), over[0] if len(over) else len(P))
    return P, V, segs, N, dt


def plan_acrobat(seed=1, fps=30, width=30.0, length=150.0, line=18.0):
    """Origin: street centre at the level 2 m above the highest line anchor (keep it at or below the roof edges).
    Towers must stand at x = +-width/2 along the whole path; plan['anchors'] lists the wall points used."""
    P, V, segs, N, dt = _swing_sim(seed, width, length, line)
    zs = max(max(s["AR"][2], s["AL"][2]) for s in segs if s["kind"] == "swing") + 2.0
    P = P - [0, 0, zs]
    for s in segs:
        for k in ("C", "AR", "AL"):
            if k in s:
                s[k] = s[k] - [0, 0, zs]
    # up vector on the fine grid
    U = np.zeros_like(P)
    for j, s in enumerate(segs):
        sl = slice(s["n0"], s["n1"])
        if s["kind"] == "swing":
            U[sl] = unit(s["C"] - P[sl])
    for j, s in enumerate(segs):
        if s["kind"] != "fly":
            continue
        u0 = unit(segs[j - 1]["C"] - P[s["n0"] - 1]); u1 = unit(segs[j + 1]["C"] - P[s["n1"]])
        ax = np.cross(u0, u1); d = math.atan2(np.linalg.norm(ax), u0 @ u1)
        x = np.linspace(0, 1, s["n1"] - s["n0"])
        e = 0.5 * (x + sstep(x))
        ang = (-(2 * math.pi - d) if s["flip"] else d) * e
        U[s["n0"]:s["n1"]] = np.einsum("tij,j->ti", rot(ax, ang), u0)
    t = np.arange(0, N * dt, 1.0 / fps)
    idx = np.minimum(np.round(t / dt).astype(int), N - 1)
    T = len(t)
    path, vel = P[idx], V[idx]
    up = unit(smooth_t(U[idx], 3))
    hd = unit(smooth_t(vel * [1, 1, 0], int(fps * .5)))
    Rb = frame(up, np.cross(hd, UP))
    # per-frame phase
    kind = np.zeros(T, int); ph = np.zeros(T); sj = np.zeros(T, int); flip = np.zeros(T, bool)
    for j, s in enumerate(segs):
        m = (idx >= s["n0"]) & (idx < s["n1"])
        kind[m] = 0 if s["kind"] == "swing" else 1
        ph[m] = (idx[m] - s["n0"]) / max(s["n1"] - s["n0"] - 1, 1)
        sj[m] = j
        flip[m] = s.get("flip", False)
    sw, fl = kind == 0, kind == 1
    wT = fl * flip * bump(ph, .08, .32, .58, .82)
    w = [sw * (1 - sstep(ph, 0, .38)) + 1e-4, sw * bump(ph, .1, .4, .55, .9), sw * sstep(ph, .55, .95) + fl * (1 - sstep(ph, 0, .3)) * (1 - wT),
         fl * bump(ph, .1, .35, .6, .85) * (1 - wT) * (~flip), wT, fl * sstep(ph, .62, .95) * (1 - wT)]
    odd = (sj // 2) % 2 == 1
    psA = blend([A_BACK, A_HANG, A_KICK, A_LAY, A_TUCK, A_REACH], w)
    psB = blend([mirror(q) for q in (A_BACK, A_HANG, A_KICK, A_LAY, A_TUCK, A_REACH)], w)
    ps = {k: np.where(odd[:, None] if psA[k].ndim == 2 else odd, psB[k], psA[k]) for k in psA}
    ps["twist"] = ps["twist"] + .12 * noise(t, seed + 5, .5)
    # aim targets and line state
    aim, tips = {}, {}
    swings = [s for s in segs if s["kind"] == "swing"]
    for side, key in (("R", "AR"), ("L", "AL")):
        tgt = np.zeros((T, 3)); wa = np.zeros(T); ext = np.zeros(T)      # ext: 0 hidden .. 1 fully out
        for f in range(T):
            s = segs[sj[f]]
            if s["kind"] == "swing":
                tgt[f], wa[f], ext[f] = s[key], 1, 1
            else:
                dur = (s["n1"] - s["n0"]) * dt
                sr, ss = min(.3 / dur, .4), min(.28 / dur, .4)
                if ph[f] < .5:
                    tgt[f] = segs[sj[f] - 1][key]; wa[f] = 1 - sstep(ph[f], 0, .22); ext[f] = 1 - sstep(ph[f], 0, sr)
                else:
                    tgt[f] = segs[sj[f] + 1][key]; wa[f] = sstep(ph[f], .6, .9); ext[f] = sstep(ph[f], 1 - ss, 1) ** 1.5
        aim[side] = (tgt, wa)
        tips[side] = (tgt, ext)
    sk = human_skel()
    Gd, J = pose_body(sk, path, Rb, ps, aim)
    roots = {}
    for c, x in enumerate((.085, -.085)):
        cl = cloth_bones(sk, f"sash{c}_", [(x, -.105, 1.0)], 6, .21)
        r0 = sk.pt("pelvis", Gd, J, (x, -.105, 1.0))
        nodes, _ = trail_chain(r0, deriv(r0, 1 / fps), t, 6, .21, seed + c, tau=.045, drag=.035, weight=1.0, flutter=.35, fl_freq=3.0)
        sk.chain(f"sash{c}_0_", nodes, Rb[:, :, 0], Gd, roots)
        plan_cl = cl if c == 0 else plan_cl + cl
    J.update(roots)
    lines = {}
    for side in "RL":
        hand = sk.tip(f"ha_{side}", Gd, J)
        tgt, ext = tips[side]
        K = 8
        tip = hand + (tgt - hand) * ext[:, None]
        slack = ((ext > 0) & (ext < 1))
        ln = np.linalg.norm(tip - hand, axis=1)
        nd = []
        for k in range(K + 1):
            f = k / K
            wob = slack * math.sin(math.pi * f) * (0.025 * ln * np.sin(9 * t + 5 * f) + 0)
            nd.append(hand + (tip - hand) * f + np.stack([wob * .6, wob * 0, -np.abs(wob) - slack * .02 * ln * math.sin(math.pi * f)], 1))
        lines[side] = (np.stack(nd), ext > 1e-3)
    cues = [dict(t=float(s["n0"] * dt), id="line_taut", pos=tuple(s["C"])) for s in swings if s["n0"] < N] + \
           [dict(t=float(s["n1"] * dt), id="release", pos=tuple(P[min(s["n1"], N - 1)])) for s in swings if s["n1"] < N]
    return dict(t=t, path=path, duration=float(t[-1]), radius=1.3, cues=cues, sk=sk, G=Gd, J=J, lines=lines, cloth=plan_cl,
                anchors=[tuple(s[k]) for s in swings for k in ("AR", "AL")], wall_clearance=float(width / 2 - np.abs(path[:, 0]).max()),
                z_range=(float(path[:, 2].min()), float(path[:, 2].max())), speed=np.linalg.norm(vel, axis=1),
                bounds=(np.array([-width / 2, path[:, 1].min() - 2, path[:, 2].min() - 2]), np.array([width / 2, path[:, 1].max() + 2, 0.0])))


def _acro_col(V, bones):
    C = np.tile([.035, .04, .05], (len(V), 1))
    bone = np.array(bones)
    pale = np.isin(bone, ["fa_R", "fa_L", "sh_R", "sh_L", "head"])
    C[pale] = (.34, .33, .29)
    C[(bone == "head") & (np.abs(V[:, 2] - 1.70 - .55 * V[:, 0]) < .022) & (V[:, 1] > -.02)] = (.03, .03, .035)
    C[np.isin(bone, ["chest", "spine"]) & (np.abs(V[:, 2] - 1.27 - .9 * V[:, 0]) < .04)] = (.75, .42, .05)
    return C


def build_acrobat(plan, ctx):
    arm, body = build_human(ctx, plan, "acrobat", human_parts(hood=.012, wraps=.008), _acro_col, bl_mat("HX_Suit", rough=.62, sheen=.08))
    (V0, F0), n0, W0, (V1, F1), n1, W1 = plan["cloth"]
    cm = bl_mat("HX_Sash", rough=.75, sheen=.4, translucent=.25)
    add_cloth(ctx, arm, "sash0", ((V0, F0), n0, W0), (.78, .44, .05), cm)
    add_cloth(ctx, arm, "sash1", ((V1, F1), n1, W1), (.78, .44, .05), cm)
    lm = bl_mat("HX_Line", rough=.5, color=(.06, .06, .065))
    for side in "RL":
        nodes, vis = plan["lines"][side]
        bl_segments(ctx, f"line{side}", nodes, .011, lm, ctx.frames, vis)


register("acrobat", plan_acrobat, build_acrobat, doc="masked acrobat on twin lines between towers; origin street centre at anchor-top level, travels +Y",
         test=dict(pos=(3, 95, 62), heading=math.pi, backdrop="city", sun=(35, 150), crop=(330, 300), n=10, params=dict(length=110)))


# ================================================================ glide partner / wingsuit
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


register("glide_partner", lambda **k: plan_glide(**{"style": "cape", **k}), build_glide, doc="partner on a battened glide cape, crosses +Y descending",
         test=dict(pos=(-3, 90, 48), heading=math.pi, backdrop="city", sun=(35, 150), crop=(320, 260), n=6, params=dict(length=120)))
register("wingsuit", lambda **k: plan_glide(**{"style": "wingsuit", "speed": 48.0, "glide": 2.6, "length": 700.0, "flare": False, "smoke": True, "sway": 12.0, **k}),
         build_glide, doc="wingsuit flyer with a smoke trail along a ridge; 700 m in about 15 s",
         test=dict(pos=(-60, 330, 330), heading=math.radians(-78), backdrop="ridge", sun=(40, 200), haze=.0004, crop=(900, 420), n=6, track=.5))


# ================================================================ ledge watcher
W_STAND = sym((.2, -.02, -1), (.16, .06, -1), (.09, 0, -1), (.04, -.03, -1), thL=(-.13, .06, -1), shL=(-.05, -.1, -1), bend=.04, point=0)
W_CROUCH = sym((.25, .35, -.9), (.0, .8, -.5), (.2, .85, -.5), (.1, -.55, -.83), bend=.75, hp=-.35, point=0, pp=.25)


W_STEP = sym((.3, .3, -.9), (.1, .7, -.6), (.1, .95, -.2), (.08, -.1, -1), thL=(-.1, -.15, -1), shL=(-.08, -.35, -.95), bend=.45, hp=-.2, point=0)


def plan_watcher(seed=1, fps=30, duration=16.0, wind=(5.0, -1.5), look=(-.7, .5), turn=2.6, drop=1.1):
    """Origin: top edge of the ledge or parapet, facing +Y (outward). Starts crouched on the roof `drop` m below and 1 m behind the
    edge (hidden from any lower viewpoint), steps up, stands and watches, turns away and steps back down.
    wind = world (x,y) m/s; look = head yaw (rad) at start and end of the watch."""
    t = np.arange(0, duration + 1e-6, 1.0 / fps)
    T = len(t)
    D = duration
    up_ = sstep(t, 1.9, 3.5) * (1 - sstep(t, D - 2.3, D - .9))
    climb = sstep(t, 1.2, 2.5) * (1 - sstep(t, D - 2.2, D - 1.0))
    adv = sstep(t, 1.5, 2.9) * (1 - sstep(t, D - 2.7, D - 1.3))
    stp = bump(t, 1.2, 1.8, 2.3, 3.0) + bump(t, D - 2.6, D - 2.1, D - 1.6, D - 1.0)
    ps = blend([W_STAND, W_CROUCH, W_STEP], [up_ * (1 - stp) + 1e-4, (1 - up_) * (1 - stp), stp])
    ps["hy"] = up_ * (look[0] + (look[1] - look[0]) * sstep(t, 4.5, D - 5)) * (1 - sstep(t, D - 4.6, D - 3.6)) + .05 * noise(t, seed, .3)
    ps["hp"] = ps["hp"] + up_ * (.22 + .04 * noise(t, seed + 1, .25))
    ps["side"] = up_ * .05 * noise(t, seed + 2, .15); ps["twist"] = up_ * .08 * noise(t, seed + 3, .12)
    Rb = rz(turn * sstep(t, D - 4.4, D - 2.6))
    sk = human_skel()
    Gd, J = pose_body(sk, np.zeros((T, 3)), Rb, ps)
    low = np.minimum.reduce([sk.tip(f"ft_{s}", Gd, J)[:, 2] - .02 for s in "RL"] + [J[f"ft_{s}"][:, 2] - .07 for s in "RL"])
    root = np.stack([.03 * noise(t, seed + 4, .1) * up_, -1.0 * (1 - adv) - .12, -low - drop * (1 - climb)], 1)
    Gd, J = pose_body(sk, root, Rb, ps)
    nc, nb, dl = 7, 6, .245
    rr = [(x, -.135 + .1 * (abs(x) / .27) ** 2, 1.5 - .05 * abs(x) / .27) for x in np.linspace(-.27, .27, nc)]
    cl = cloth_bones(sk, "cp", rr, nb, dl)
    gust = 1 + .45 * noise(t, seed + 6, .35)
    roots = {}
    for c in range(nc):
        r0 = sk.pt("chest", Gd, J, rr[c])
        w3 = np.stack([wind[0] * gust, wind[1] * gust, .6 * noise(t, seed + 7, .5)], 1)
        nodes, _ = trail_chain(r0, deriv(r0, 1 / fps) - w3, t, nb, dl, seed + c, tau=.07, drag=.022, weight=1.0, flutter=.22, fl_freq=1.6,
                               bias=Gd["chest"][:, :, 0] * (c - 3) * .07 - Gd["chest"][:, :, 1] * .12)
        sk.chain(f"cp{c}_", nodes, Gd["chest"][:, :, 0], Gd, roots)
    J.update(roots)
    return dict(t=t, path=J["chest"], duration=float(duration), radius=1.6, sk=sk, G=Gd, J=J, cloth=cl,
                cues=[dict(t=3.5, id="stands", pos=(0, 0, 1.7)), dict(t=D - 4.4, id="turns_away", pos=(0, 0, 1.7))],
                bounds=(np.array([-2.5, -2.5, -drop]), np.array([2.5, 1.5, 2.1])))


def _watch_col(V, bones):
    C = np.tile([.018, .018, .02], (len(V), 1))
    bone = np.array(bones)
    C[np.isin(bone, ["head", "neck"]) | (np.isin(bone, ["chest"]) & (V[:, 2] > 1.4))] = (.04, .04, .035)
    C[(bone == "head") & (V[:, 1] > .06) & (V[:, 2] < 1.74)] = (.012, .012, .012)
    return C


def build_watcher(plan, ctx):
    arm, body = build_human(ctx, plan, "watcher", human_parts(hood=.016, wraps=.006), _watch_col, bl_mat("HX_Suit", rough=.62, sheen=.08))
    add_cloth(ctx, arm, "cape", plan["cloth"], (.04, .04, .035), bl_mat("HX_Coat", rough=.8, sheen=.5, translucent=.06))


register("ledge_watcher", plan_watcher, build_watcher, doc="hooded caped figure on a ledge: rises, watches, turns away, ducks",
         test=dict(pos=(-14, 58, 30), heading=math.pi * .93, backdrop="ledge", sun=(30, 140), crop=(300, 280), times=(.6, 2.0, 2.6, 4.0, 7.0, 10.0, 12.2, 13.8, 14.6, 15.6)))
