"""heroes_cast: the New York performers, second version. acrobat (flying-trapeze bar on two thrown lines), glide_partner, ledge_watcher.
Bodies are sculpted, limbs reach real targets, cloth is solved once and stored per frame. Designs are our own, no emblems."""
import math
import numpy as np
from heroes_core import *  # noqa
from heroes_sculpt import *  # noqa
from heroes_sculpt import ik, kf, slerp, Cloth, bl_baked, body_mesh, fabric
from heroes_city import human_skel, sym, blend, mirror, pose_body, BODY, plan_glide, build_glide

CAPS = (("spine", .125, .135), ("chest", .15, .12), ("pelvis", .14, .13), ("head", .09, .1), ("th_R", .09, .06), ("th_L", .09, .06), ("sh_R", .06, .05), ("sh_L", .06, .05),
        ("ua_R", .06, .05), ("ua_L", .06, .05), ("fa_R", .05, .04), ("fa_L", .05, .04))


def capsules(sk, Gd, J, skip=()):
    return [(J[n], sk.tip(n, Gd, J), a, b) for n, a, b in CAPS if n not in skip]


def build_body(ctx, plan, name, style, colfn, mat):
    sk = plan["sk"]
    arm = bl_armature(ctx, name + "_rig", sk)
    V, Q = body_mesh(style)
    me = bl_mesh(f"{ctx.name}_{name}", V, Q)
    names, W = bone_weights(V, sk, BODY, sigma=.04, bias={"spine": .06, "chest": .05, "pelvis": .05, "head": .05})
    bl_color(me, colfn(V, np.array([names[i] for i in W.argmax(1)])))
    me.materials.append(mat)
    ob = ctx.obj(name, me)
    bl_skin(ob, arm, names, W)
    ob.modifiers["arm"].use_deform_preserve_volume = True
    bl_key_armature(arm, sk, plan["G"], plan["J"], ctx.frames)
    return ob


def rim_lights(ctx, plan, path, power=1.0, back=(0, 1, 0)):
    """Two soft lights that ride with the performer and touch nothing else (light linking): warm street glow from below and behind, cool sky from the side."""
    import bpy
    if not power:
        return
    rc = bpy.data.collections.new(f"{ctx.name}_lit")
    for o in ctx.objs:
        if o.type == "MESH":
            rc.objects.link(o)
    b = unit(np.asarray(back, float)); sd = np.cross(b, UP)
    for nm, off, col, w, r in (("warm", b * 3.0 - UP * 2.6 + sd * 1.2, (1, .62, .32), 420, .5), ("cool", b * 2.2 + UP * 2.8 - sd * 2.2, (.62, .78, 1), 260, .7)):
        d = bpy.data.lights.new(f"{ctx.name}_{nm}", "POINT"); d.energy = w * power; d.color = col; d.shadow_soft_size = r
        o = ctx.obj(nm, d); o.light_linking.receiver_collection = rc; o.visible_camera = o.visible_glossy = False
        Anim(o).vec("location", ctx.frames, path + off)


def ribbon(root, right, n, dl, width, **kw):
    rest = np.array([[root + np.array([right * (i - 1) * width / 2, 0, -j * dl]) for j in range(n)] for i in range(3)])
    return Cloth(rest, [(0, 0), (1, 0), (2, 0)], **kw), rest


# ================================================================ acrobat: route solver
def _route(seed, W, length, line, launch, land, pace, zlow, zhigh, n):
    """Fly, catch, swing, let go ... land: every free number is found by a seeded search over real pendulum and ballistic motion."""
    dt = 1 / 80.0; hw = W / 2; rng = np.random.RandomState(1000 + seed); g_ = G
    side0 = (1 if launch[0] < 0 else -1) if launch is not None else (1 if h01(seed, 3) < .5 else -1)
    p0 = np.array(launch, float) + [0, 0, .95] if launch is not None else np.array([-side0 * .2 * W, -length / 2, zhigh - 1.0])
    # genes: launch velocity, then per swing (flight time, right anchor dy, z, left anchor dy, z, swing time), last flight time
    ng = 3 + 6 * n + 1; zt = -.45 * line
    lo = np.array([1.5, 5.5, 1.2] + [.75, 1, zt, 1, zt, 1.3] * n + [.8]); hi = np.array([5.5, 8.5, 3.6] + [1.6, 19, 0, 19, 0, 3.4] * n + [2.2])
    if launch is None:
        lo[:3], hi[:3] = (-2, 9, -7), (4, 13, -3); lo[3], hi[3] = .3, .8
    end = np.array(land, float) + [0, 0, .62] if land is not None else None

    def sim(G, rec=False):
        M = len(G); p = np.tile(p0, (M, 1)); v = G[:, :3] * [side0, 1, 1]; cost = np.zeros(M); P, Vv, segs = [], [], []
        seg = np.zeros(M, int); clock = np.zeros(M); A = np.zeros((2, M, 3)); rho = np.ones((2, M)); T = np.zeros(M); done = np.zeros(M, bool)
        dur = np.concatenate([G[:, 3:3 + 6 * n].reshape(M, n, 6)[:, :, [0, 5]].reshape(M, -1), G[:, -1:]], 1); av = np.arange(M)
        endp, endv = np.zeros((M, 3)), np.zeros((M, 3)); now = dur[:, 0].copy()
        for q in range(int(26 / dt)):
            sw = seg % 2 == 1; live = ~done; lv = live[:, None]
            v = v - (np.array([0, 0, g_]) + .0035 * np.linalg.norm(v, axis=1, keepdims=True) * v) * (dt * lv)
            p = p + v * (dt * lv)
            rise = sw & live & (v[:, 2] > 0)
            rho = rho - .9 * dt * rise; v = v * (1 + .9 * dt * rise / 11.0)[:, None]                 # he works the bar: draws himself in on the way up
            for it in range(3):                                                                # two lines that cannot stretch: he moves on the circle between them
                for e in (0, 1):
                    d = p - A[e]; r = np.linalg.norm(d, axis=1); u = d / np.maximum(r, 1e-6)[:, None]; taut = (sw & live & (r > rho[e]))[:, None]
                    v = v - np.maximum((v * u).sum(1), 0)[:, None] * u * taut; p = p + (rho[e] - r)[:, None] * u * taut
            cost += live * dt * (30 * np.maximum(np.abs(p[:, 0]) - (hw - 3.0), 0) ** 2 * ((seg > 0) & (seg < 2 * n)) + 20 * np.maximum(zlow - p[:, 2], 0) ** 2 + 6 * np.maximum(p[:, 2] - zhigh, 0) ** 2 + .8 * np.maximum(4 - v[:, 1], 0) ** 2)
            clock += dt; T += dt * live
            if rec:
                P.append(p[0].copy()); Vv.append(v[0].copy())
            ch = live & (clock >= now)
            if ch.any():
                i = np.flatnonzero(ch); s = seg[i]
                fin = i[s == 2 * n]; endp[fin], endv[fin] = p[fin], v[fin]; done[fin] = True
                at = i[(s % 2 == 0) & (s < 2 * n)]                                       # catch
                if len(at):
                    k = 3 + 6 * (seg[at] // 2)
                    A[0, at] = np.stack([np.full(len(at), hw), p[at, 1] + G[at, k + 1], G[at, k + 2]], 1); A[1, at] = np.stack([np.full(len(at), -hw), p[at, 1] + G[at, k + 3], G[at, k + 4]], 1)
                    ax = unit(A[0, at] - A[1, at]); r = p[at] - A[1, at]; perp = r - (r * ax).sum(1, keepdims=True) * ax; h = np.linalg.norm(perp, axis=1)
                    loss = np.abs((v[at] * ax).sum(1)) + np.maximum((v[at] * perp).sum(1) / np.maximum(h, 1e-6) - 1.5, 0)
                    cost[at] += .5 * loss ** 2 + 1.5 * np.maximum(h - line, 0) ** 2 + 4 * np.maximum(8 - h, 0) ** 2 + 6 * np.maximum(perp[:, 2] + 5, 0) ** 2
                    rho[:, at] = np.linalg.norm(p[at] - A[:, at], axis=2)
                re = i[s % 2 == 1]                                                       # let go
                if len(re):
                    cost[re] += 1.5 * np.maximum(5.0 - v[re, 2], 0) ** 2 + .4 * np.maximum(v[re, 2] - 9, 0) ** 2
                    k = seg[re] // 2; away = side0 * np.where(k % 2 == 0, 1, -1)
                    cost[re] += .5 * np.maximum(2.0 - v[re, 0] * away, 0) ** 2 * (end is None or k < n - 1)          # weave from side to side
                if rec:
                    if s[0] % 2 == 0:
                        segs.append(dict(kind="fly", n1=q + 1))
                    else:
                        ax = unit(A[0, 0] - A[1, 0]); segs.append(dict(kind="swing", n1=q + 1, C=A[1, 0] + ax * ((p[0] - A[1, 0]) @ ax), ax=ax, AR=A[0, 0].copy(), AL=A[1, 0].copy()))
                seg[i] += 1; clock[i] = 0; now[i] = dur[i, np.minimum(seg[i], 2 * n)]
            if done.all():
                break
        if end is not None:
            e = endp - end; cost += 6 * np.minimum((e ** 2).sum(1), 9) + 3 * np.linalg.norm(e, axis=1) + .25 * np.maximum(-endv[:, 2] - 6, 0) ** 2 + 1.0 * np.maximum(1.0 - endv[:, 0] * np.sign(end[0]), 0) ** 2 + 3 * np.maximum(endv[:, 2] + .5, 0) ** 2
        else:
            cost += .1 * np.maximum(length / 2 - endp[:, 1], 0) ** 2 + .6 * ((endp[:, 1] - p0[1]) / T - pace) ** 2
        return cost, (np.array(P), np.array(Vv), segs) if rec else None
    mu, sd = (lo + hi) / 2, (hi - lo) / 2.2; best = (1e18, None)
    for it in range(44):
        X = np.clip(mu + sd * rng.randn(220, ng), lo, hi)
        if best[1] is not None:
            X[0] = best[1]
        c, _ = sim(X); o = np.argsort(c)[:26]
        if c[o[0]] < best[0]:
            best = (float(c[o[0]]), X[o[0]].copy())
        mu = .4 * mu + .6 * X[o].mean(0); sd = .4 * sd + .6 * X[o].std(0) + (hi - lo) * .02 * (1 - it / 44) ** 2
    _, (P, V, segs) = sim(best[1][None], rec=True)
    miss = 0.0
    if end is not None:                                                                  # close the last few centimetres over the final flight
        a, b = segs[-2]["n1"], segs[-1]["n1"]; e = end - P[b - 1]; miss = float(np.linalg.norm(e))
        x = np.linspace(0, 1, b - a); P[a:b] += np.outer(x * x * (3 - 2 * x), e)
        V[a:b] = np.gradient(P[a:b], dt, axis=0)
    s0 = 0
    for s in segs:
        s["n0"] = s0; s0 = s["n1"]
    return P[:s0], V[:s0], segs, dt, best[0], miss


# poses: right-side vectors in chest or pelvis axes (x right, y front, z up)
P_CROUCH = sym((.35, .45, -.8), (.0, .9, -.35), (.35, .9, -.25), (-.05, -.45, -.9), bend=.7, hp=-.45, point=0)
P_LEAP = sym((.5, .75, .5), (.3, .8, .5), (.12, .85, -.5), (.08, -.6, -.8), thL=(-.10, -.55, -.85), shL=(-.05, -.75, -.65), bend=-.05, hp=-.1, point=.6)
P_SWAN = sym((.95, -.30, .16), (.97, -.12, .2), (.07, -.16, -1), (.04, -.26, -1), bend=-.42, hp=-.45, point=1)
P_REACH = sym((.25, .30, .9), (.2, .35, .9), (.10, .5, -.85), (.08, -.35, -.93), thL=(-.10, -.1, -1), shL=(-.08, -.7, -.7), bend=-.1, hp=-.3, point=.7)
P_ARCH = sym((.3, -.1, 1), (.2, .0, 1), (.10, -.62, -.8), (.08, -.95, -.35), bend=-.40, hp=-.3, point=.9)
P_HOLLOW = sym((.3, .2, 1), (.2, .2, 1), (.13, .30, -.95), (.10, .12, -1), thL=(-.13, .55, -.83), shL=(-.1, .1, -1), bend=.18, hp=.15, point=.9)
P_PIKE = sym((.3, .3, .95), (.2, .3, .95), (.30, .92, .18), (.30, .93, .22), bend=.45, hp=.25, point=1)
P_SPLIT = sym((.3, .0, 1), (.2, .0, 1), (.25, .90, -.25), (.2, .70, -.65), thL=(-.2, -.80, -.55), shL=(-.12, -.95, -.15), bend=-.22, hp=-.25, point=.9)
P_TUCK = sym((.42, .72, -.55), (-.28, .75, -.55), (.22, .96, .22), (.06, -.50, -.86), bend=.85, hp=.65, point=.6)
P_LAY = sym((.55, .1, .8), (.35, .1, .9), (.05, -.10, -1), (.03, -.2, -1), bend=-.30, hp=-.2, point=1)
P_SPREAD = sym((.9, .30, .30), (.9, .35, .3), (.35, .62, -.7), (.18, -.1, -1), bend=.12, hp=-.35, point=.2)
P_STAND = sym((.22, .05, -1), (.10, .35, -.9), (.10, .02, -1), (.03, -.04, -1), bend=.05, hp=0, point=0)


def plan_acrobat(seed=1, fps=30, width=30.0, length=150.0, line=18.0, launch=None, land=None, pace=13.0, low=None, high=None, swings=None, hold=1.5, wind=(1.5, -2.0), rim=1.0):
    """Origin: street centre at the level 2 m above the highest line anchor. Walls must stand at x = +-width/2 where plan['anchors'] says.
    launch / land = (x, y, z) local: the street-side top edge of a real ledge, low roof or setback. Without them he enters and leaves in the air."""
    low = -(line * 1.05 + 4) if low is None else low
    high = -4.0 if high is None else high
    n = swings or max(1, int(round(length / 38.0)))
    P, V, segs, dt, cost, miss = _route(seed, width, length, line, launch, land, pace, low, high, n)
    pre = 1.15 if launch is not None else 0.0; post = hold + 2.0 if land is not None else 0.0
    tm = len(P) * dt; dur = pre + tm + post
    t = np.arange(0, dur + 1e-6, 1.0 / fps); T = len(t); tf = (t - pre) / dt
    fi = np.clip(tf, 0, len(P) - 1.001); i0 = fi.astype(int); fr = (fi - i0)[:, None]
    path = P[i0] * (1 - fr) + P[np.minimum(i0 + 1, len(P) - 1)] * fr; vel = V[i0]
    sj = np.array([next((j for j, s in enumerate(segs) if q < s["n1"]), len(segs) - 1) for q in i0])
    on = (t >= pre) & (t < pre + tm)
    # ---- orientation: one matrix per segment boundary, somersaults and twists in between
    hd = lambda v: math.atan2(-v[0], v[1])
    R = np.zeros((T, 3, 3)); w = np.zeros((T, 13)); names = dict(crouch=0, leap=1, swan=2, reach=3, arch=4, hollow=5, pike=6, split=7, tuck=8, lay=9, spread=10, stand=11)
    poses = [P_CROUCH, P_LEAP, P_SWAN, P_REACH, P_ARCH, P_HOLLOW, P_PIKE, P_SPLIT, P_TUCK, P_LAY, P_SPREAD, P_STAND]
    grip = np.zeros(T); up = np.zeros((T, 3)); bar = np.zeros((T, 3)); tip = np.zeros((T, 3)); ext = np.zeros(T); tl = np.zeros((2, T, 3))

    def Rsw(k, S):                                                                       # hanging frame for frames k between the lines of swing S
        r = path[k] - S['C']; u = -unit(r - (r @ S['ax'])[:, None] * S['ax']); h = vel[k] * [1, 1, 0]
        return frame(u, np.cross(unit(h), UP))
    nfly = 0; yaw0 = hd(vel[np.argmax(on)]); flips = []
    for j, s in enumerate(segs):
        k = np.flatnonzero(on & (sj == j))
        if not len(k):
            continue
        x = (tf[k] - s["n0"]) / (s["n1"] - s["n0"]); D = (s["n1"] - s["n0"]) * dt
        if s["kind"] == "swing":
            R[k] = Rsw(k, s)
            lag = -.42 * bump(x, .02, .28, .38, .62) + .50 * bump(x, .40, .72, .80, .99)       # the body trails, then whips through
            R[k] = R[k] @ rx(lag)
            big = (j // 2) % 2
            w[k, 4] = 1.2 * (1 - sstep(x, .22, .46)); w[k, 5] = bump(x, .2, .42, .5, .66)
            w[k, 6 if not big else 7] = bump(x, .46, .66, .78, .93); w[k, 9] = sstep(x, .80, .98)
            grip[k] = 1; tip[k] = s["C"]; ext[k] = 1; tl[0][k], tl[1][k] = s["AR"], s["AL"]
        else:
            first, last = j == 0, j == len(segs) - 1
            a = segs[j - 1] if j else None; b = segs[j + 1] if not last else None
            k0, k1 = k[0], k[-1]
            Ra = Rsw(np.array([max(k0 - 1, 0)]), a)[0] @ rx(.0) if a else rz(yaw0)
            if b is not None:
                kk = min(k1 + 1, T - 1); Rb = Rsw(np.array([kk]), b)[0]
            else:
                e = vel[k1]; Rb = rz(hd(e * [1, .55, 0]))
            e = sstep(x) * .55 + .45 * x
            R[k] = np.einsum("tij->tij", slerp(Ra, Rb, e))
            if first and a is None:                                                       # swan dive off the edge, then the feet drop through
                R[k] = R[k] @ rx(-1.72 * bump(x, .08, .50, .60, 1.0))
                w[k, 1] = 1 - sstep(x, .10, .32); w[k, 2] = bump(x, .10, .34, .62, .88); w[k, 3] = sstep(x, .64, .92)
            elif last and land is not None:
                R[k] = R[k] @ rx(2 * math.pi * sstep(x, .04, .80)) if D > 1.0 else R[k]     # tucked back somersault to the ledge
                w[k, 9] = 1 - sstep(x, .02, .18); w[k, 8] = bump(x, .06, .24, .60, .80); w[k, 10] = sstep(x, .64, .86)
            else:
                nfly += 1; tw = 1 if h01(seed, 90 + j) < .5 else -1
                R[k] = R[k] @ rx(-2 * math.pi * sstep(x, .02, .88)) @ rz(tw * math.pi * 0) if nfly % 2 == 1 and D > .95 else R[k] @ rx(-1.35 * bump(x, .05, .5, .55, .98)) @ rz(tw * 2 * math.pi * sstep(x, .12, .80))
                if nfly % 2 == 1 and D > .95:
                    w[k, 9] = 1 - sstep(x, .02, .16); w[k, 8] = bump(x, .05, .22, .58, .80)
                else:
                    w[k, 9] = 1 - sstep(x, .55, .8)
                w[k, 3] = sstep(x, .62, .9)
                flips.append(j)
            if a is not None:
                ext[k] = 1 - sstep(x * D, 0, .30); tip[k] = a["C"]; tl[0][k], tl[1][k] = a["AR"], a["AL"]; grip[k] = 1 - sstep(x * D, .0, .16)
            if b is not None:
                m = (1 - x) * D < .34
                ext[k[m]] = 1 - sstep((1 - x[m]) * D, 0, .34); tip[k[m]] = b["C"]; tl[0][k[m]], tl[1][k[m]] = b["AR"], b["AL"]
                grip[k] = np.maximum(grip[k], sstep(x * D, D - .22, D))
    # ---- before the leap and after the landing: feet on stone
    q0, q1 = t < pre, t >= pre + tm; footw = np.zeros(T); foot = {"R": np.zeros((T, 3)), "L": np.zeros((T, 3))}
    if launch is not None:
        L0 = np.array(launch, float); back = np.array([math.copysign(1, L0[0]), -.35, 0]); back = unit(back); u = t[q0] / pre
        run = kf(u, [(0, 2.9), (.55, .75), (.8, .12), (1, 0)])
        path[q0] = L0 + np.outer(run, back) + np.outer(kf(u, [(0, -.45), (.45, -.35), (.66, .45), (.86, .55), (1, .95)]), UP)
        Ry = rz(np.interp(u, [0, 1], [math.atan2(back[0], -back[1]), yaw0])); R[q0] = Ry @ rx(-.35 * bump(u, .1, .3, .85, 1))
        w[q0, 0] = bump(u, .45, .7, .82, .97); w[q0, 11] = 1 - sstep(u, .4, .62); w[q0, 1] = sstep(u, .82, 1)
    if land is not None:
        L1 = np.array(land, float); tq = t[q1] - pre - tm; sgn = math.copysign(1, L1[0]); Rl = slerp(R[np.flatnonzero(on)[-1]], rz(hd([sgn, .45, 0])), sstep(tq, 0, .3))
        off = kf(tq, [(0, (0, 0, .62)), (.16, (.22 * sgn, .1, .36)), (.42, (.26 * sgn, .12, .44)), (hold, (.26 * sgn, .12, .45)), (hold + .5, (.45 * sgn, .2, .93)), (hold + 1.1, (1.5 * sgn, .7, .9)), (hold + 1.6, (3.0 * sgn, 1.3, -.6)), (hold + 2.0, (4.0 * sgn, 1.7, -1.6))])
        path[q1] = L1 + off; R[q1] = Rl @ rx(-.25 * sstep(tq, 0, .2) * (1 - sstep(tq, hold, hold + .4)))
        w[q1] = 0; w[q1, 0] = 1 - sstep(tq, hold, hold + .5); w[q1, 11] = sstep(tq, hold, hold + .5)
        w[q1, 10] = 1 - sstep(tq, 0, .16)
        fwd = np.array([sgn, .45, 0]) / math.hypot(1, .45); rgt = np.array([fwd[1], -fwd[0], 0])
        for s, m in (("R", 1), ("L", -1)):
            foot[s][:] = L1 + fwd * (.18 + .10 * m) + rgt * .17 * m + UP * .09
        footw[q1] = 1 - sstep(tq, hold + .25, hold + .6); k = np.flatnonzero(on)[-8:]; footw[k] = np.linspace(0, 1, len(k)) ** 2
    # ---- soften every seam a little and pose
    qn = quat(R); qn = unit(smooth_t(qn, 3)); R = _q2m(qn)
    w = np.maximum(smooth_t(w, max(2, int(fps * .1))), 0) + 1e-5
    odd = np.array([(min(j, len(segs) - 1) // 2) % 2 == 1 for j in sj]); so = smooth_t(odd.astype(float), int(fps * .2))
    A, B = blend(poses, list(w.T[:12])), blend([mirror(p) for p in poses], list(w.T[:12]))
    ps = {k: (A[k] * (1 - (so[:, None] if A[k].ndim == 2 else so)) + B[k] * (so[:, None] if A[k].ndim == 2 else so)) for k in A}
    for k in ps:
        if ps[k].ndim == 2:
            ps[k] = unit(ps[k])
    ps["twist"] = ps["twist"] + .16 * np.sin(2 * np.pi * .55 * t + seed) * (1 - footw) + kf(t, [(0, 0), (dur, 0)])
    if land is not None:
        ps["hy"] = ps["hy"] + math.copysign(1, land[0]) * .95 * q1 * bump(t - pre - tm, .35, .8, hold, hold + .4)
    if q0.any() or q1.any():                                                              # running legs
        run_ = q0 * (1 - sstep(t, .5 * pre, .7 * pre)) + (q1 * sstep(t, pre + tm + hold + .3, pre + tm + hold + .6))
        ph = 2 * np.pi * 2.1 * t
        for s, o in (("R", 0), ("L", np.pi)):
            sw = np.sin(ph + o); th = np.stack([0 * t + (.08 if s == "R" else -.08), .75 * sw + .2, -np.ones(T)], 1); sh = np.stack([0 * t, .75 * sw + .2 - .9 * (1 + np.cos(ph + o)) * .6, -np.ones(T)], 1)
            ps[f"th_{s}"] = unit(ps[f"th_{s}"] * (1 - run_)[:, None] + unit(th) * run_[:, None]); ps[f"sh_{s}"] = unit(ps[f"sh_{s}"] * (1 - run_)[:, None] + unit(sh) * run_[:, None])
    sk = human_skel(); Gd, J = pose_body(sk, path, R, ps)
    # ---- hands on the bar, feet on the ledge
    hands0 = .5 * (sk.tip("fa_R", Gd, J) + sk.tip("fa_L", Gd, J))
    uh = unit(np.where((ext > .5)[:, None], tip - path, R[:, :, 2])); reach = 1.02 - .22 * bump(np.where(grip > .5, ext, 0) * 0 + _phase(segs, tf, on), .30, .55, .72, .95)
    centre = path + uh * reach[:, None]
    xb = R[:, :, 0] - (R[:, :, 0] * uh).sum(1, keepdims=True) * uh; xb = unit(xb)
    for s, m in (("R", 1), ("L", -1)):
        ik(sk, Gd, J, (f"ua_{s}", f"fa_{s}", f"ha_{s}"), "chest", centre + xb * (.24 * m) - uh * .07, xb * m - R[:, :, 1] * .5, grip)
        if footw.any():
            ik(sk, Gd, J, (f"th_{s}", f"sh_{s}", f"ft_{s}"), "pelvis", foot[s], R[:, :, 1] + R[:, :, 0] * (.5 * m), footw)
            fd = unit(R[:, :, 1] * [1, 1, 0]); flat = frame_fwd(fd); Gd[f"ft_{s}"] = np.where((footw > .5)[:, None, None], flat, Gd[f"ft_{s}"])
    if land is not None:                                                                 # one hand on the stone while he settles
        tq = t - pre - tm; hw_ = bump(tq, .02, .18, hold - .1, hold + .25); s = "R" if land[0] < 0 else "L"
        ik(sk, Gd, J, (f"ua_{s}", f"fa_{s}", f"ha_{s}"), "chest", np.array(land, float) + fwd * .55 + (rgt if s == "R" else -rgt) * .20 + UP * .06, -R[:, :, 1] + R[:, :, 0] * (1 if s == "R" else -1), hw_)
    hold_r = sk.pt("ha_R", Gd, J, (.80, .0, 1.46)); hold_l = sk.pt("ha_L", Gd, J, (-.80, .0, 1.46))
    g2 = sstep(grip, .4, 1)[:, None]
    bx = unit(xb * g2 + Gd["ha_R"][:, :, 1] * (1 - g2)); bar = (.5 * (hold_r + hold_l)) * g2 + (hold_r - bx * .24) * (1 - g2)
    ends = np.stack([bar + bx * .36, bar - bx * .36])                                      # each end of the bar has its own line to its own wall
    tips = ends + (tl - ends) * ext[None, :, None]
    # ---- cloth: sash with two long tails, solved
    tails = []
    vis_caps = capsules(sk, Gd, J, skip=("ua_R", "ua_L", "fa_R", "fa_L", "head", "chest"))
    for c, (x0, ln) in enumerate(((.07, 17), (-.05, 14))):
        cl, rest = ribbon(np.array([x0, -.135, 1.02]), 1, ln, .085, .085, stretch=1.0, bend=.12, mass=.22, drag=2.6, lift=.9)
        tr = np.stack([sk.pt("pelvis", Gd, J, rest[i, 0]) for i in range(3)], 1)
        tails.append((cl.run(tr, fps, (*wind, 0), vis_caps, seed=seed + c, gust=.35, warm=.6), rest))
    sw = [s for s in segs if s["kind"] == "swing"]
    cues = [dict(t=float(pre + s["n0"] * dt), id="line_taut", pos=tuple(s["C"])) for s in sw] + [dict(t=float(pre + s["n1"] * dt), id="release", pos=tuple(P[s["n1"] - 1])) for s in sw]
    if launch is not None:
        cues.append(dict(t=float(pre), id="leap", pos=tuple(launch)))
    if land is not None:
        cues.append(dict(t=float(pre + tm), id="landing", pos=tuple(land)))
    span = path[on] if on.any() else path
    marks = dict(launch=pre, land=pre + tm, segs=[(s["kind"], round(pre + s["n0"] * dt, 2), round(pre + s["n1"] * dt, 2)) for s in segs])
    return dict(rim=rim, t=t, path=path, duration=float(t[-1]), radius=1.3, cues=sorted(cues, key=lambda c: c["t"]), sk=sk, G=Gd, J=J, bar=(ends, tips, ext), tails=tails, marks=marks, search_cost=cost, land_miss=miss,
                anchors=[tuple(s[k]) for s in sw for k in ("AR", "AL")], wall_clearance=float(width / 2 - np.abs(span[:, 0]).max()), z_range=(float(path[:, 2].min()), float(path[:, 2].max())),
                speed=np.linalg.norm(vel, axis=1), bounds=(np.array([-width / 2 - 1, path[:, 1].min() - 2, path[:, 2].min() - 2]), np.array([width / 2 + 1, path[:, 1].max() + 6, 0.0])))


def _q2m(q):
    a, b, c, d = q.T
    return np.stack([np.stack([1 - 2 * (c * c + d * d), 2 * (b * c - a * d), 2 * (b * d + a * c)], -1), np.stack([2 * (b * c + a * d), 1 - 2 * (b * b + d * d), 2 * (c * d - a * b)], -1),
                     np.stack([2 * (b * d - a * c), 2 * (c * d + a * b), 1 - 2 * (b * b + c * c)], -1)], -2)


def _phase(segs, tf, on):
    out = np.zeros(len(tf))
    for s in segs:
        if s["kind"] == "swing":
            m = on & (tf >= s["n0"]) & (tf < s["n1"]); out[m] = (tf[m] - s["n0"]) / (s["n1"] - s["n0"])
    return out


def _acro_col(V, bone):
    C = np.tile([.060, .068, .084], (len(V), 1)); x = np.abs(V[:, 0])
    C[np.isin(bone, ["fa_R", "fa_L"]) & (x > .52) & (x < .74)] = (.46, .44, .38)
    C[np.isin(bone, ["sh_R", "sh_L"]) & (V[:, 2] < .43) & (V[:, 2] > .11)] = (.46, .44, .38)
    C[(V[:, 2] > .985) & (V[:, 2] < 1.06) & (x < .3)] = (.80, .40, .035)
    h = (bone == "head") & (V[:, 2] > 1.59); C[h] = (.44, .42, .37)
    C[h & (np.abs(V[:, 2] - 1.700) < .019) & (V[:, 1] > .0)] = (.012, .012, .014)          # one dark band for the eyes
    C[h & (V[:, 1] < -.02)] = (.030, .034, .042)
    C[np.isin(bone, ["chest", "spine"]) & (np.abs(x - .150 - .25 * np.abs(V[:, 2] - 1.25)) < .010)] = (.30, .29, .26)      # pale side seams
    return C


def build_acrobat(plan, ctx):
    build_body(ctx, plan, "acrobat", "acrobat", _acro_col, fabric("HX_Suit2", rough=.42, sheen=.25, spec=.55))
    cm = fabric("HX_Sash2", rough=.55, sheen=.5, translucent=.35)
    F = grid_f(3, 0)
    for c, (Vt, rest) in enumerate(plan["tails"]):
        bl_baked(ctx, f"tail{c}", Vt, grid_f(3, rest.shape[1]), cm, (.80, .40, .035), sub=1)
    ends, tips, ext = plan["bar"]
    steel = bl_mat("HX_Bar", rough=.25, metallic=1.0, color=(.55, .55, .56)); lm = bl_mat("HX_Line2", rough=.35, spec=.8, color=(.42, .42, .40))
    bl_segments(ctx, "bar", ends, .016, steel, ctx.frames, np.ones(len(ext), bool))
    t = plan["t"]; since = np.zeros(len(t))
    for a, b, c in [m for m in plan["marks"]["segs"] if m[0] == "swing"]:
        m = (t >= b) & (t < c); since[m] = t[m] - b
    n = 12; f = np.linspace(0, 1, n + 1)[:, None, None]; taut = sstep(ext, .97, 1.0)
    for e in (0, 1):
        A, Bt = ends[e], tips[e]; ln = np.linalg.norm(Bt - A, axis=1)
        ring = np.exp(-since * 3.2) * np.sin(since * 2 * np.pi * 5.0 + e) * .010 * ln * taut                             # the line rings when it takes the load
        slack = (1 - taut) * .07 * ln; side = unit(np.cross(Bt - A, UP) + 1e-6)
        nd = A + (Bt - A) * f + (ring[:, None] * side)[None] * np.sin(np.pi * f) + slack[None, :, None] * (np.sin(np.pi * f) * np.array([0, 0, -1.0]) + .5 * np.sin(2 * np.pi * f + 9 * t[None, :, None] + 2 * e) * side[None])
        bl_segments(ctx, f"line{e}_", nd, .0115, lm, ctx.frames, ext > .02)
    rim_lights(ctx, plan, plan["path"], plan["rim"])


def grid_f(nu, nv):
    return [(i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1) for i in range(nu - 1) for j in range(nv - 1)]


register("acrobat", plan_acrobat, build_acrobat, doc="masked acrobat on a trapeze bar and two thrown lines between towers; optional launch and landing ledges; origin street centre at anchor-top level, travels +Y")


# ================================================================ glide partner: one battened cape on the real body
def plan_partner(seed=1, fps=30, length=150.0, speed=17.0, glide=3.4, style="cape", flare=True, smoke=False, sway=5.0, wind=(0, 0), rim=1.0):
    p = plan_glide(seed=seed, fps=fps, length=length, speed=speed, glide=glide, style="cape", flare=flare, smoke=smoke, sway=sway)
    p["rim"] = rim; sk, Gd, J = p["sk"], p["G"], p["J"]; T = len(p["t"])
    nu, nv = 27, 17
    # rest sheet lies in the plane behind the body: top row wrist-shoulder-neck-shoulder-wrist, scalloped tail past the ankles
    u = np.linspace(-1, 1, nu); rest = np.zeros((nu, nv, 3))
    for i, a in enumerate(u):
        x = a * .80; top = np.array([x, -.075, 1.47 + .03 * (1 - a * a)]); ln = 1.44 + .12 * math.cos(math.pi * a * 5) - .30 * abs(a) ** 3
        for j in range(nv):
            v = j / (nv - 1); rest[i, j] = top + [-.38 * x * v * 1.0, -.03 * math.sin(math.pi * v), -ln * v]
    rest_s = (rest - rest.mean((0, 1))) * [1.015, 1.0, 1.0] + rest.mean((0, 1))
    pins, tr = [], []
    for i, a in enumerate(u):
        x = a * .80; s = "R" if a > 0 else "L"; b = "chest" if abs(x) < .19 else (f"ua_{s}" if abs(x) < .47 else f"fa_{s}")
        pins.append((i, 0)); tr.append(sk.pt(b, Gd, J, rest[i, 0]))
    va = 15
    for i in (np.abs(u + .66).argmin(), np.abs(u - .66).argmin()):
        s = "R" if u[i] > 0 else "L"; pins.append((int(i), va)); tr.append(sk.pt(f"sh_{s}", Gd, J, (.15 if s == "R" else -.15, -.07, .12)))
    c = Cloth(rest_s, pins, bend=1.0, mass=.42, lift=.8, drag=1.2, damp=2.5)
    p["cape"] = c.run(np.stack(tr, 1), fps, (*wind, 0), capsules(sk, Gd, J, skip=("ua_R", "ua_L", "fa_R", "fa_L", "head")), seed=seed, gust=.07, sub=12, warm=.8)
    p["cape_n"] = (nu, nv)
    return p


def _part_col(V, bone):
    C = np.tile([.012, .085, .095], (len(V), 1)); x = np.abs(V[:, 0])
    C[(bone == "head")] = (.55, .55, .50); C[(bone == "head") & (V[:, 1] > .045) & (np.abs(V[:, 2] - 1.70) < .028)] = (.01, .01, .012)
    C[np.isin(bone, ["ha_R", "ha_L", "ft_R", "ft_L"]) | (np.isin(bone, ["sh_R", "sh_L"]) & (V[:, 2] < .30))] = (.02, .02, .022)
    C[np.isin(bone, ["chest", "spine"]) & (V[:, 1] > 0) & (np.abs(V[:, 2] - 1.30 - .5 * x) < .016)] = (.40, .40, .37)
    return C


def build_partner(plan, ctx):
    build_body(ctx, plan, "flyer", "partner", _part_col, fabric("HX_Suit2", rough=.42, sheen=.25, spec=.55))
    nu, nv = plan["cape_n"]; uu, vv = np.meshgrid(np.linspace(-1, 1, nu), np.linspace(0, 1, nv), indexing="ij")
    C = np.tile([.30, .32, .31], (nu * nv, 1)); C[(np.round((uu.ravel() + 1) * 13) % 5 == 0)] = (.05, .055, .06); C[(vv.ravel() > .95)] = (.55, .30, .05)
    ob = bl_baked(ctx, "cape", plan["cape"], grid_f(nu, nv), fabric("HX_Cape2", rough=.5, sheen=.3, translucent=.40, bump=.15), C, sub=1)
    sk, Gd, J = plan["sk"], plan["G"], plan["J"]
    bm = bl_mat("HX_Batten", rough=.35, color=(.03, .03, .032)); Vt = plan["cape"].reshape(len(plan["t"]), nu, nv, 3)
    for k, i in enumerate((3, 8, 18, 23)):
        bl_segments(ctx, f"batten{k}_", np.stack([Vt[:, i, j] for j in range(0, nv, 4)]), .010, bm, ctx.frames)
    rim_lights(ctx, plan, plan["path"], plan["rim"])


register("glide_partner", plan_partner, build_partner, doc="partner on a battened glide cape, crosses +Y descending, flares at the end")


# ================================================================ ledge watcher: sits on the edge like a person
def plan_watcher(seed=1, fps=30, duration=16.0, wind=(5.0, -1.5), look=(-.9, .75), turn=2.6, drop=1.1, rim=1.0):
    """Origin: top edge of the ledge or parapet, facing +Y (outward). Steps up from behind (drop m below, 1 m back), sits down on the edge with one
    foot up and one leg hanging, watches while the head turns slowly from look[0] to look[1] (rad), gets up and steps back down.
    wind = world (x, y) m/s. The parapet is taken as 0.4 m deep for the cloak."""
    t = np.arange(0, duration + 1e-6, 1.0 / fps); T, D = len(t), duration; a, b = 3.6, D - 3.4                    # seated between a and b
    kg = lambda *k: kf(t, k)
    sway = lambda i, f=.2: noise(t, seed + i, f)
    root = kg((0, (.05, -1.05, .95 - drop)), (.8, (.05, -.95, .90 - drop)), (1.7, (.02, -.42, .55)), (2.4, (0, -.24, .86)), (3.0, (0, -.24, .62)), (a, (0, -.17, .135)), (b, (0, -.17, .135)),
              (b + .8, (0, -.26, .60)), (b + 1.4, (.02, -.34, .86)), (b + 2.3, (.05, -.98, .80 - drop)), (D, (.05, -1.15, .80 - drop)))
    root = root + np.stack([.012 * sway(1), .008 * sway(2), .004 * np.sin(2 * np.pi * .23 * t)], 1)
    yaw = kg((0, 0.0), (a - .4, 0.0), (a, .22), (b, .22), (b + .7, .1), (b + 1.8, turn), (D, turn)); seat = bump(t, a - 1.0, a, b, b + .8)
    ps = blend([P_STAND], [np.ones(T)]); ps = {k: np.array(v) for k, v in ps.items()}
    lean = kg((0, .30), (.8, .5), (1.7, .75), (2.4, .25), (3.0, .55), (a, .46), (a + 1.5, .40), (b - 1, .40), (b, .5), (b + .8, .7), (b + 1.4, .3), (b + 2.0, .4), (D, .5))
    ps["bend"] = lean + .018 * np.sin(2 * np.pi * .23 * t); ps["pp"] = -.10 * seat; ps["twist"] = -.10 * seat + .03 * sway(3, .1); ps["side"] = .07 * seat + .03 * sway(4, .12)
    hy = kg((0, 0.0), (2.2, .1), (a + .2, look[0]), (a + 2.0, look[0]), (a + 5.4, look[1]), (b - .6, look[1]), (b + .5, .1), (D, 0.0))
    ps["hy"] = hy + .03 * sway(5, .25); ps["twist"] = ps["twist"] + .22 * hy * seat; ps["hp"] = -.30 * seat - .15 + .05 * sway(6, .2)
    sk = human_skel(); Rb = rz(yaw); Gd, J = pose_body(sk, root, Rb, ps)
    # feet: right one stays up on the edge, left one hangs outside
    fR = kg((0, (.12, -1.0, .09 - drop)), (.9, (.14, -.95, .09 - drop)), (1.45, (.15, -.24, .16)), (1.7, (.15, -.16, .09)), (a - .5, (.15, -.14, .09)), (a, (.17, -.10, .09)), (b, (.17, -.10, .09)), (b + 1.5, (.15, -.16, .09)), (b + 2.0, (.1, -.70, .25 - drop * .6)), (b + 2.3, (.1, -1.0, .09 - drop)), (D, (.1, -1.1, .09 - drop)))
    fL = kg((0, (-.12, -1.0, .09 - drop)), (1.4, (-.12, -.92, .09 - drop)), (2.0, (-.12, -.30, .22)), (2.4, (-.12, -.18, .09)), (3.0, (-.12, -.12, .09)), (3.35, (-.13, .16, .10)), (a + .1, (-.12, .20, -.38)), (b - .2, (-.12, .20, -.38)), (b + .25, (-.13, .14, .12)), (b + .6, (-.13, -.12, .09)), (b + 1.3, (-.13, -.16, .09)), (b + 1.8, (-.12, -.75, .2 - drop * .7)), (b + 2.2, (-.12, -.95, .09 - drop)), (D, (-.12, -1.1, .09 - drop)))
    fL = fL + np.stack([0 * t, .05 * np.sin(2 * np.pi * .31 * t) * seat, 0 * t], 1)
    kn = lambda m: Rb[:, :, 1] + Rb[:, :, 0] * (.22 * m)
    for s, m, F in (("R", 1, fR), ("L", -1, fL)):
        ik(sk, Gd, J, (f"th_{s}", f"sh_{s}", f"ft_{s}"), "pelvis", F, kn(m))
        pit = np.zeros(T) if s == "R" else -.55 * bump(t, 3.2, a, b - .2, b + .4)
        Gd[f"ft_{s}"] = Rb @ rx(pit)
    # hands: right forearm rests over the raised knee, left hand flat on the stone beside the hip
    knee = J["sh_R"]; hr_ = knee + Rb[:, :, 1] * .15 - Rb[:, :, 0] * .10 + UP * -.02
    ik(sk, Gd, J, ("ua_R", "fa_R", "ha_R"), "chest", hr_, Rb[:, :, 0] - UP * .7, seat)
    ik(sk, Gd, J, ("ua_L", "fa_L", "ha_L"), "chest", np.array([-.36, -.20, .07]) + 0 * root, -Rb[:, :, 1] - Rb[:, :, 0] * .5, bump(t, 3.0, a, b, b + .5))
    droop = Gd["fa_R"] @ ry(.75 * 1.0); Gd["ha_R"] = np.where((seat > .02)[:, None, None], Gd["fa_R"] @ ry(.75 * seat), Gd["ha_R"])
    # cloak: hangs from the shoulders, lies over the stone, lifts in the wind
    nu, nv = 21, 23; an = np.linspace(-1, 1, nu); rest = np.zeros((nu, nv, 3))
    for i, q in enumerate(an):
        th = q * 1.75; top = np.array([.155 * math.sin(th), -.012 - .125 * math.cos(th), 1.505 - .015 * abs(q)])
        for j in range(nv):
            v = j / (nv - 1); fl = 1 + 1.15 * v ** .8
            rest[i, j] = [top[0] * fl * 1.25 ** (v > 0), -.012 - .125 * math.cos(th) * (1 + .9 * v) - .02 * v, top[2] - 1.14 * v]
    pins = [(i, 0) for i in range(nu)]; tr = np.stack([sk.pt("chest", Gd, J, rest[i, 0]) for i in range(nu)], 1)
    c = Cloth(rest, pins, bend=.22, mass=1.5, lift=.8, drag=1.6); gu = 1 + .5 * noise(t, seed + 6, .22) + .25 * noise(t, seed + 9, .7)
    w3 = np.stack([wind[0] * gu, wind[1] * gu, .35 * np.abs(wind[0]) * np.clip(noise(t, seed + 7, .4), 0, 1)], 1)
    cap = c.run(tr, fps, w3, capsules(sk, Gd, J, skip=("head",)), box=((-30, -.40, -40), (30, 0.0, 0.0)), seed=seed, gust=.3, sub=8, warm=.8)
    sc, rs = ribbon(np.array([.06, -.115, 1.52]), 1, 15, .075, .12, bend=.1, mass=.5, drag=2.2)
    scf = sc.run(np.stack([sk.pt("chest", Gd, J, rs[i, 0]) for i in range(3)], 1), fps, w3 * 1.15, capsules(sk, Gd, J, skip=("head",)), box=((-30, -.40, -40), (30, 0, 0)), seed=seed + 3, gust=.45, sub=8, warm=.8)
    return dict(rim=rim, t=t, path=J["chest"], duration=float(D), radius=1.6, sk=sk, G=Gd, J=J, cloak=(cap, nu, nv), scarf=(scf, rs.shape[1]),
                cues=[dict(t=float(a), id="sits", pos=(0, 0, .6)), dict(t=float(a + 2), id="head_turn", pos=(0, 0, .8)), dict(t=float(b + 1.4), id="turns_away", pos=(0, 0, 1.7))],
                bounds=(np.array([-2.5, -2.5, -drop]), np.array([2.5, 1.5, 2.1])))


def _watch_col(V, bone):
    C = np.tile([.030, .032, .034], (len(V), 1))
    C[np.isin(bone, ["th_R", "th_L", "sh_R", "sh_L"])] = (.045, .042, .038); C[np.isin(bone, ["ft_R", "ft_L"])] = (.018, .016, .015)
    up = np.isin(bone, ["head", "neck", "chest"]) & (V[:, 2] > 1.47); C[up] = (.050, .055, .045)
    face = (np.abs(V[:, 0]) < .062) & (V[:, 1] > .02) & (V[:, 2] > 1.585) & (V[:, 2] < 1.765) & (V[:, 1] < .125); C[face] = (.40, .30, .23)
    C[face & (V[:, 2] < 1.655)] = (.10, .035, .025)                                        # scarf drawn over the mouth
    C[np.isin(bone, ["ha_R", "ha_L"]) & (np.abs(V[:, 0]) > .755)] = (.34, .25, .19)
    return C


def build_watcher(plan, ctx):
    build_body(ctx, plan, "watcher", "watcher", _watch_col, fabric("HX_Coat2", rough=.72, sheen=.45, spec=.3))
    cap, nu, nv = plan["cloak"]; uu, vv = np.meshgrid(np.linspace(-1, 1, nu), np.linspace(0, 1, nv), indexing="ij")
    C = np.tile([.050, .055, .045], (nu * nv, 1)) * (1 - .25 * vv.ravel() ** 2)[:, None]
    bl_baked(ctx, "cloak", cap, grid_f(nu, nv), fabric("HX_Cloak2", rough=.8, sheen=.5, spec=.2, translucent=.06), C, sub=1, solid=.006)
    scf, n = plan["scarf"]
    bl_baked(ctx, "scarf", scf, grid_f(3, n), fabric("HX_Scarf2", rough=.75, sheen=.6, translucent=.15), (.22, .035, .022), sub=1)
    rim_lights(ctx, plan, plan["path"] * [0, 0, 1], plan["rim"] * .4, back=(.3, 1, 0))


register("ledge_watcher", plan_watcher, build_watcher, doc="hooded figure in a cloak: steps up, sits on the edge, watches with a slow head turn, leaves")
