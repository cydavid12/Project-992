"""creatures_fx: animals and their water/air effects. seabird_flock, pigeon_flock, falcon, bats, two_whales, dolphins, orca_pod.
Real species shapes, no characters. Water events need an opaque scene water surface at local z=0."""
import math
import numpy as np
from heroes_core import *  # noqa

# ================================================================ small flyers (shape-key wings)
KIND = dict(
    gull=dict(span=1.36, blen=.56, chord=.18, r=.07, p=2.0, wrist=.45, tail=.16, tw=.11, body=(.82, .82, .8), wing=(.42, .44, .47), tip=(.03, .03, .03), flap=3.1, amp=.75),
    pigeon=dict(span=.68, blen=.33, chord=.14, r=.055, p=3.0, wrist=.4, tail=.11, tw=.09, body=(.2, .22, .25), wing=(.3, .32, .36), tip=(.06, .06, .07), flap=7.5, amp=1.0),
    falcon=dict(span=1.05, blen=.44, chord=.17, r=.06, p=1.5, wrist=.42, tail=.17, tw=.08, body=(.42, .38, .32), wing=(.1, .11, .13), tip=(.04, .04, .05), flap=4.6, amp=.8),
    bat=dict(span=.36, blen=.1, chord=.11, r=.022, p=5.0, wrist=.5, tail=.03, tw=.05, body=(.03, .025, .02), wing=(.035, .028, .024), tip=(.03, .025, .02), flap=10.0, amp=1.0),
)


def flyer_mesh(kind):
    k = KIND[kind]
    r, L, half = k["r"], k["blen"], k["span"] / 2
    ys = np.linspace(-L / 2, L / 2, 7)
    body = tube(np.stack([0 * ys, ys, 0 * ys], 1), r * np.array([.25, .75, 1, 1, .8, .55, .12]), seg=6)
    x0 = r * .7
    ns, parts, S, M = 8, [body], [np.full(len(body[0]), -1.0)], [np.zeros(len(body[0]))]
    cols = [np.tile(k["body"], (len(body[0]), 1))]
    for m in (1, -1):
        P = np.zeros((ns, 3, 3))
        sv = np.linspace(0, 1, ns)
        for i, s in enumerate(sv):
            c = k["chord"] * (1 - .8 * s ** k["p"])
            le = k["chord"] * (.45 + .28 * math.sin(math.pi * min(s / k["wrist"], 1) / 2) - .75 * max(s - k["wrist"], 0) ** 1.6)
            x = m * (x0 + s * (half - x0))
            P[i] = [(x, le, .012 * k["span"]), (x, le - c * .5, .02 * k["span"] * (1 - s)), (x, le - c, 0)]
        V, F = sheet(P)
        parts.append((V, F)); S.append(np.repeat(sv, 3)); M.append(np.full(len(V), m))
        c = np.tile(k["wing"], (len(V), 1)); c[np.repeat(sv, 3) > .82] = k["tip"]; cols.append(c)
    tl = sheet(np.array([[(-k["tw"] * .4, -L / 2 + .02, 0), (-k["tw"], -L / 2 - k["tail"], 0)], [(0, -L / 2 + .02, .005), (0, -L / 2 - k["tail"] * 1.05, 0)],
                         [(k["tw"] * .4, -L / 2 + .02, 0), (k["tw"], -L / 2 - k["tail"], 0)]]))
    parts.append(tl); S.append(np.full(6, -1.0)); M.append(np.zeros(6)); cols.append(np.tile(k["wing"], (6, 1)))
    V, F = join(parts)
    S, M, C = np.concatenate(S), np.concatenate(M), np.vstack(cols)

    def pose(a_in, a_out, fold):
        P = V.copy()
        w = S >= 0
        Lw = half - x0
        xl = np.abs(V[w, 0]) - x0
        y, z = V[w, 1].copy(), V[w, 2].copy()
        xw = k["wrist"] * Lw
        xi, d = np.minimum(xl, xw), np.maximum(xl - xw, 0)
        fi, fo = -.3 * fold, 1.15 * fold                       # inner swings forward, hand sweeps back
        px = xi * math.cos(fi) + d * math.cos(fo - fi)
        py = y + xi * math.sin(-fi) * 1.0 - d * math.sin(fo - fi)
        # flap: inner by a_in about the shoulder, outer by a_out about the wrist
        qx = np.minimum(px, xw * math.cos(fi)); dd = px - qx
        X = qx * math.cos(a_in) + dd * math.cos(a_out)
        Z = z + qx * math.sin(a_in) + dd * math.sin(a_out)
        P[w, 0] = M[w] * (x0 + X); P[w, 1] = py; P[w, 2] = Z
        return P
    return dict(V=pose(.08, .06, .05), F=F, C=C, up=pose(.75, 1.0, .0), down=pose(-.5, -.75, .1), fold=pose(.12, -.1, 1.0), kind=k)


def flap_values(t, seed, kind, glide=0.0, fold=0.0):
    """Wing shape values for one bird. glide: 0..1 share of time spent gliding; fold may be a (T,) array."""
    k = KIND[kind]
    f = k["flap"] * hr(seed, 1, .9, 1.1)
    g = sstep(noise(t * .35, seed + 3, 1.0, 2), .35 - glide, .55 - glide) if glide > 0 else np.zeros_like(t)
    g = np.maximum(g, np.clip(np.asarray(fold) * 1.5, 0, 1))
    v = np.sin(2 * np.pi * f * t + 6.28 * h01(seed, 2))
    amp = k["amp"] * (1 - g)
    return dict(up=np.maximum(v, 0) * amp + .12 * g, down=np.maximum(-v, 0) * amp, fold=np.clip(.12 * g + np.asarray(fold), 0, 1))


def plan_flock(seed, fps, kind, n, center, spread, wander, wfreq, glide, t, spread_t=None, fold=0.0, lag=None):
    """center (T,3); each bird = centre (optionally delayed) + own offset * spread_t + smooth wander."""
    T = len(t)
    P = np.zeros((n, T, 3))
    for i in range(n):
        u = np.array([hr(seed, i * 7 + 1, -1, 1), hr(seed, i * 7 + 2, -1, 1), hr(seed, i * 7 + 3, -1, 1)])
        u *= h01(seed, i * 7 + 4) ** .33 / max(np.linalg.norm(u), 1e-3)
        off = u * spread
        c = delayed(center, lag[i] * fps) if lag is not None else center
        wd = np.stack([noise(t * wfreq, seed * 13 + i * 3 + j, 1.0, 3) for j in range(3)], 1) * wander
        P[i] = c + (off + wd) * (1.0 if spread_t is None else spread_t[:, None])
    vel = np.gradient(P, 1.0 / fps, axis=1)
    acc = smooth_t(np.gradient(vel, 1.0 / fps, axis=1).reshape(n * T, 3), 5).reshape(n, T, 3)
    right = unit(np.cross(vel, UP))
    bank = np.clip(np.arctan2((acc * right).sum(-1), G), -1.2, 1.2)
    R = np.stack([frame_fwd(vel[i], UP, bank[i]) for i in range(n)])
    fl = [flap_values(t, seed * 31 + i, kind, glide, fold) for i in range(n)]
    return dict(t=t, path=center, duration=float(t[-1]), radius=float(np.max(spread)) + 3, kind=kind, P=P, R=R, flap=fl)


def build_flock(plan, ctx):
    fm = flyer_mesh(plan["kind"])
    base = bl_mesh(f"{ctx.name}_{plan['kind']}", fm["V"], fm["F"])
    bl_color(base, fm["C"])
    base.materials.append(bl_mat("HX_Feather", rough=.7, sheen=.15, translucent=.12))
    for i in range(len(plan["P"])):
        me = base if i == 0 else base.copy()
        ob = ctx.obj(f"b{i}", me)
        for nm in ("up", "down", "fold"):
            bl_shape(ob, nm, fm[nm])
        bl_key_obj(ob, ctx.frames, loc=plan["P"][i], R=plan["R"][i])
        bl_key_shape(me, ctx.frames, **plan["flap"][i])


def plan_seabirds(seed=1, fps=30, n=14, length=150.0, speed=14.0, height=6.0, wind=(0.0, 0.0)):
    """Origin: centre of the flight path, flock crosses along +Y. Path ends should be off frame or behind terrain."""
    dur = float(np.clip(length / speed, 5, 20))
    t = np.arange(0, dur + 1e-6, 1.0 / fps)
    s = t / dur
    c = np.stack([8 * np.sin(2.2 * s + 6.28 * h01(seed, 1)) + wind[0] * (t - dur / 2), -length / 2 + length * s + wind[1] * (t - dur / 2),
                  height * (.3 * np.sin(3.1 * s + 6.28 * h01(seed, 2)))], 1)
    return plan_flock(seed, fps, "gull", n, c, np.array([16, 24, 5.0]), np.array([2.5, 3.0, 1.4]), .13, .28, t)


def plan_pigeons(seed=1, fps=30, n=30, radius=24.0, height=11.0, duration=12.0):
    """Origin: roost point on a roof, behind a parapet. The flock bursts up, wheels once around (centre at +Y*radius) and drops back."""
    t = np.arange(0, duration + 1e-6, 1.0 / fps)
    s = t / duration
    th = 2 * math.pi * (.5 * (s + sstep(s)))
    z = height * (sstep(s, 0, .2) * (1 - sstep(s, .78, 1.0))) + 1.5 * np.sin(2 * th) * bump(s, .1, .3, .7, .9)
    c = np.stack([radius * np.sin(th), radius * (1 - np.cos(th)), z + .15], 1)
    sp = .12 + .88 * bump(s, .02, .22, .8, .99)
    p = plan_flock(seed, fps, "pigeon", n, c, np.array([5.5, 7.5, 2.2]), np.array([.9, 1.1, .6]), .45, .05, t, spread_t=sp,
                   lag=[hr(seed, 900 + i, 0, .5) for i in range(n)])
    p["P"][:, :, 2] = np.maximum(p["P"][:, :, 2], .12)
    p["cues"] = [dict(t=.2, id="burst", pos=(0, 0, 1))]
    return p


def plan_falcon(seed=1, fps=30, length=150.0, duration=6.5, drop=24.0):
    """Origin: lowest point of the stoop. Cruises in high along +Y, folds, stoops through the origin and pulls up."""
    t = np.arange(0, duration + 1e-6, 1.0 / fps)
    s = t / duration
    u = s + .07 * np.sin(2 * np.pi * (s - .15))                     # faster through the stoop
    z = drop * (1 - sstep(s, .18, .52)) ** 1.3 + 11 * sstep(s, .55, 1.0) + .3 * noise(t, seed, .4)
    c = np.stack([3 * np.sin(2.4 * s + h01(seed, 1) * 6), -length / 2 + length * u, z], 1)
    fold = .95 * bump(s, .16, .27, .47, .6)
    p = plan_flock(seed, fps, "falcon", 1, c, np.zeros(3), np.array([.25, .3, .2]), .3, .22, t, fold=fold)
    p["radius"] = 1.2
    p["cues"] = [dict(t=float(duration * .5), id="stoop_bottom", pos=(0, 0, 0))]
    return p


def plan_bats(seed=1, fps=30, n=90, length=110.0, speed=9.5, stream=55.0):
    """Origin: centre of the path; a winding stream of bats flows along +Y. Ends must be in darkness or off frame."""
    dur = float(np.clip((length + stream) / speed, 5, 20))
    t = np.arange(0, dur + 1e-6, 1.0 / fps)
    y = -length / 2 - stream / 2 + speed * t
    T = len(t)
    P = np.zeros((n, T, 3))
    for i in range(n):
        back = stream * (h01(seed, i * 5 + 1) - .5)
        yi = y + back
        snake = np.stack([6 * np.sin(yi * .045 + 1.3 * np.sin(t * .3)) , yi, 3.5 * np.sin(yi * .032 + 1.0)], 1)
        jit = np.stack([noise(t * 1.3, seed * 17 + i * 3 + j, 1.0, 3) for j in range(3)], 1) * [1.6, 1.4, 1.2]
        P[i] = snake + jit + [hr(seed, i * 5 + 2, -2.5, 2.5), 0, hr(seed, i * 5 + 3, -2, 2)]
    vel = np.gradient(P, 1.0 / fps, axis=1)
    R = np.stack([frame_fwd(vel[i], UP, .5 * noise(t * 1.1, seed + i, 1.0, 2)) for i in range(n)])
    fl = [flap_values(t, seed * 31 + i, "bat") for i in range(n)]
    c = np.stack([0 * y, y, 0 * y], 1)
    return dict(t=t, path=c, duration=dur, radius=stream / 2, kind="bat", P=P, R=R, flap=fl)


register("seabird_flock", plan_seabirds, build_flock, doc="14 gulls crossing along +Y, flapping and gliding",
         test=dict(pos=(0, 110, 16), heading=math.radians(80), backdrop="sea", sun=(28, 200), crop=(620, 330), n=4))
register("pigeon_flock", plan_pigeons, build_flock, doc="30 pigeons burst from a roof, wheel once and return",
         test=dict(pos=(-12, 75, 26), heading=math.radians(170), backdrop="ledge", sun=(35, 150), crop=(620, 400), times=(.5, 1.6, 4.0, 7.0, 10.5)))
register("falcon", plan_falcon, build_flock, doc="one falcon: cruise, stoop through the origin, pull up",
         test=dict(pos=(0, 55, 12), heading=math.radians(75), backdrop="sky", sun=(35, 160), crop=(300, 260), n=6))
register("bats", plan_bats, build_flock, doc="stream of 90 bats winding along +Y (dusk; put them across the moon)",
         test=dict(pos=(0, 190, 62), heading=math.radians(85), backdrop="sky", sun=(-3, 250), ev=1.5, crop=(620, 360), n=3, moon=(20, 900, 300, 26), moon_e=6))


# ================================================================ cetaceans
CET = dict(
    humpback=dict(rm=.115, prof=[(0, .22), (.06, .6), (.2, .95), (.38, 1), (.6, .72), (.8, .33), (.94, .12), (1, .09)], dors=(.66, .035, .08), pect=(.27, .30, .05), fluke=.30),
    orca_m=dict(rm=.125, prof=[(0, .2), (.05, .55), (.18, .9), (.38, 1), (.6, .75), (.8, .36), (.94, .13), (1, .1)], dors=(.42, .2, .12), pect=(.26, .17, .075), fluke=.27),
    orca_f=dict(rm=.125, prof=[(0, .2), (.05, .55), (.18, .9), (.38, 1), (.6, .75), (.8, .36), (.94, .13), (1, .1)], dors=(.43, .1, .11), pect=(.26, .15, .07), fluke=.26),
    dolphin=dict(rm=.1, prof=[(0, .1), (.07, .17), (.1, .5), (.22, .9), (.4, 1), (.62, .72), (.82, .32), (.95, .11), (1, .09)], dors=(.47, .1, .1), pect=(.27, .14, .05), fluke=.23),
)
NB = 9


def cet_skel(L):
    sk = Skel()
    ys = np.linspace(.5 * L, -.5 * L, NB + 1)
    for k in range(NB):
        sk.add(f"sp{k}", None, (0, ys[k], 0), (0, ys[k + 1], 0))
    return sk


def cet_mesh(kind, L):
    k = CET[kind]
    xi = np.linspace(0, 1, 26)
    px, pr = zip(*k["prof"])
    rf = lambda x: np.interp(x, px, pr) * k["rm"] * L
    r = rf(xi)
    parts = [tube(np.stack([0 * xi, .5 * L - xi * L, 0 * xi], 1), r, r * .95, seg=18)]
    xd, h, b = k["dors"]
    yd, rt, H, B = .5 * L - xd * L, rf(xd) * .95, k["dors"][1] * L, k["dors"][2] * L
    parts.append(tube([(0, yd, .6 * rt), (0, yd - .12 * H, .6 * rt + .6 * H), (0, yd - .3 * H, .6 * rt + 1.02 * H + .4 * rt)], [.016 * L, .011 * L, .006 * L], [B / 2, B / 3.2, B / 9], seg=10))
    xp, lp, c = k["pect"]
    yp, rp, lp, c = .5 * L - xp * L, rf(xp), lp * L, c * L
    w = k["fluke"] * L
    for m in (1, -1):
        parts.append(tube([(m * .7 * rp, yp, -.45 * rp), (m * (.7 * rp + .55 * lp), yp - .35 * lp, -.45 * rp - .28 * lp), (m * (.7 * rp + .8 * lp), yp - .78 * lp, -.45 * rp - .42 * lp)],
                          [c / 2, c / 2.1, c / 5], [.013 * L, .011 * L, .006 * L], right=(0, 1, 0), seg=10))
        parts.append(tube([(0, -.465 * L, 0), (m * w * .28, -.5 * L, 0), (m * w / 2, -.565 * L, 0)], [.05 * L, .042 * L, .012 * L], [.012 * L, .009 * L, .006 * L], right=(0, 1, 0), seg=10))
    me = bl_fuse(f"HX_{kind}", parts, L / 135, smooth=3)
    V = bl_verts(me)
    x = np.clip((.5 * L - V[:, 1]) / L, 0, 1)
    rl = rf(x)
    zn, xn = V[:, 2] / np.maximum(rl, 1e-3), np.abs(V[:, 0]) / np.maximum(rl, 1e-3)
    if kind == "humpback":
        C = np.tile([.03, .034, .042], (len(V), 1))
        belly = sstep(-zn, .45, .8) * (x < .6)
        C = C * (1 - belly[:, None]) + np.array([.42, .42, .4]) * belly[:, None]
        C[(xn > 1.5) & (V[:, 2] < -.5 * rl) & (x < .55)] = (.5, .5, .48)          # pale pectoral fins
    elif kind == "dolphin":
        C = np.tile([.12, .135, .155], (len(V), 1))
        b = sstep(-zn, -.1, .7)[:, None]
        C = C * (1 - b) + np.array([.5, .5, .5]) * b
    else:
        C = np.tile([.012, .012, .014], (len(V), 1))
        C[(zn < -.38) & (x > .04) & (x < .8) & (xn < 1.2)] = (.75, .75, .72)                        # belly
        C[(x > .12) & (x < .19) & (zn > .1) & (zn < .55) & (xn > .5)] = (.75, .75, .72)             # eye patch
        C[(x > .46) & (x < .6) & (zn > .45) & (xn < 1.0)] = (.16, .17, .18)                         # saddle
    bl_color(me, C)
    me.materials.append(bl_mat("HX_WetSkin", rough=.16, coat=.6, spec=.6))
    return me


def thread(L, track, s_head, t, beat=0.0, freq=1.0, lift=None):
    """Spine joints threaded along track(s) -> (T,3): body point at fraction xi sits at s_head - xi*L."""
    nodes = []
    for k in range(NB + 1):
        xi = k / NB
        s = s_head - xi * L
        p = track(s)
        p[:, 2] += beat * L * xi ** 2 * np.sin(2 * np.pi * freq * t - 5.5 * xi)
        if lift is not None:
            p[:, 2] += lift(s, xi)
        nodes.append(p)
    Gd, J = {}, {}
    for k in range(NB):
        Gd[f"sp{k}"] = frame_fwd(nodes[k] - nodes[k + 1])
        J[f"sp{k}"] = nodes[k]
    return Gd, J, np.stack(nodes)


def build_cet(ctx, name, kind, L, Gd, J, cache, scale=1.0):
    sk = cet_skel(L)
    if kind not in cache:
        me = cet_mesh(kind, L)
        cache[kind] = (me, bone_weights(bl_verts(me), sk, sigma=L * .04))
    me, (names, W) = cache[kind]
    arm = bl_armature(ctx, name + "_rig", sk)
    ob = ctx.obj(name, me)
    bl_skin(ob, arm, names, W)
    bl_key_armature(arm, sk, Gd, {k: v / scale for k, v in J.items()}, ctx.frames)
    arm.scale = ob.scale = (scale,) * 3
    return ob


def _ring_mesh():
    import bpy
    me = bpy.data.meshes.get("HX_Ring")
    if me:
        return me
    nr, na = 14, 56
    rr = np.linspace(.72, 1.0, nr)
    a = np.linspace(0, 2 * np.pi, na, endpoint=False)
    P = np.zeros((na + 1, nr, 3))
    for i in range(na + 1):
        aa = a[i % na]
        P[i] = np.stack([rr * math.cos(aa), rr * math.sin(aa), np.sin(np.pi * (rr - .72) / .28) ** 2 * np.sin(2 * np.pi * (rr - .72) / .28 * 1.0 + .6)], 1)
    V, F = sheet(P)
    me = bl_mesh("HX_Ring", V, F)
    m = bpy.data.materials.new("HX_WaterRing"); m.use_nodes = True
    nt = m.node_tree; bs = nt.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (.012, .028, .036, 1); bs.inputs["Roughness"].default_value = .05
    oi = nt.nodes.new("ShaderNodeObjectInfo"); nt.links.new(oi.outputs["Alpha"], bs.inputs["Alpha"])
    me.materials.append(m)
    return me


def water_fx(ctx, t, ev, wind=(0, 0), seed=1):
    """ev: list of dict(t, pos=(x,y), kind='blow'|'foam'|'splash'|'ring', size). Blow/splash puffs, foam patches, spreading rings."""
    mist = bl_mat_soft("HX_Mist", color=(.9, .93, .95), noise_scale=.9)
    foam = bl_mat_soft("HX_Foam", color=(.8, .85, .86), noise_scale=1.6)
    w3 = np.array([wind[0], wind[1], 0.0])
    for j, e in enumerate(ev):
        x, y = e["pos"][:2]
        sz = e.get("size", 1.0)
        if e["kind"] == "blow":
            n = 6
            bl_puffs(ctx, f"blow{j}_", t, [e["t"] + .07 * i for i in range(n)], [(x + hr(seed, j * 9 + i, -.15, .15) * sz, y, .3 * sz + .25 * i * sz) for i in range(n)],
                     [w3 * .6 + [0, 0, .5]] * n, .35 * sz, 1.5 * sz, 3.0, .5, mist, seed + j, stretch=(.8, .8, 1.5), rise=1.6 * sz)
        elif e["kind"] == "splash":
            n = 4
            bl_puffs(ctx, f"spl{j}_", t, [e["t"] + .04 * i for i in range(n)], [(x + hr(seed, j * 9 + i, -.3, .3) * sz, y + hr(seed, j * 9 + i + 4, -.3, .3) * sz, .1) for i in range(n)],
                     [w3 * .3 + [0, hr(seed, j, .5, 1.5), 0]] * n, .2 * sz, .8 * sz, .8, .75, mist, seed + j, stretch=(1, 1.2, .8), rise=.5 * sz)
        elif e["kind"] == "foam":
            bl_puffs(ctx, f"foam{j}_", t, [e["t"], e["t"] + .5], [(x, y, .02), (x + .4 * sz, y - .6 * sz, .02)], [(0, 0, 0)] * 2, .8 * sz, 2.6 * sz, e.get("life", 4.5), .6, foam,
                     seed + j, stretch=(1, 1.3, .03))
        if e["kind"] in ("ring", "foam", "splash"):
            me = _ring_mesh()
            for q in range(3 if e["kind"] != "splash" else 2):
                age = t - e["t"] - q * .7
                on = age > 0
                life = e.get("life", 5.0) + 2
                R = (sz * (.6 + q * .1) + 1.4 * np.maximum(age, 0)) * on
                amp = .07 * sz * np.exp(-np.maximum(age, 0) / 2.5) * on
                ob = ctx.obj(f"ring{j}_{q}", me)
                ob.visible_shadow = False
                bl_key_obj(ob, ctx.frames, loc=np.tile([x, y, .015], (len(t), 1)), scale=np.stack([R, R, amp], 1), alpha=np.clip(1.2 - age / life, 0, 1) * on * sstep(age, 0, .3))


def plan_whales(seed=1, fps=30, size=13.5, duration=16.0, speed=2.4, wind=(1.0, .5)):
    """Origin: mean water surface between the pair, travelling +Y. A blows and rolls, then lifts its flukes on a dive; B blows and rolls."""
    t = np.arange(0, duration + 1e-6, 1.0 / fps)
    L = size
    ws = []
    for i, (x0, y0, sc, humps, dive) in enumerate(((-5.5, 0.0, 1.0, [(10, -1.05, 9.0)], 27.0), (6.5, -8.0, .86, [(17 + hr(seed, 5, 0, 3), -1.0, 8.5)], None))):
        Li = L * sc

        def track(s, x0=x0, y0=y0, humps=humps, dive=dive, sc=sc):
            s = np.asarray(s, float)
            z = np.full_like(s, -4.2)
            for sc_, h, wd in humps:
                z += (h * sc + 4.2) * np.exp(-((s - sc_) / wd) ** 2)
            if dive:
                up = np.exp(-(np.minimum(s - dive, 0) / 7.5) ** 2)
                dn = sstep(s, dive, dive + 9.0)
                z = np.where(s < dive, z + (-.75 + 4.2) * up, -.75 - 9.5 * dn)
            return np.stack([x0 + .8 * np.sin(s * .05 + i), y0 + s - 14, z], 1)
        lift = (lambda s, xi, dive=dive: 3.4 * xi ** 3 * np.exp(-((s - dive - 1.5) / 4.0) ** 2)) if dive else None
        s_head = 6.0 + speed * t * (1.0 if i == 0 else .95)
        Gd, J, nodes = thread(Li, track, s_head, t, beat=.012, freq=.25, lift=lift)
        ev = []
        for sc_, h, wd in humps:
            tb = (sc_ + .17 * Li - 6.0) / (speed * (1.0 if i == 0 else .95))
            p = track(np.array([sc_]))[0]
            ev += [dict(t=tb, pos=p, kind="blow", size=1.25 * sc), dict(t=tb - .6, pos=p, kind="foam", size=2.2 * sc, life=6), dict(t=tb + 2.2, pos=p - [0, 4, 0], kind="foam", size=2.0 * sc, life=5)]
        if dive:
            p = track(np.array([dive - 2.0]))[0]
            tb0 = (dive + .17 * Li - 6.0 - 3) / speed
            td = (dive + Li - 6.0) / speed
            ev += [dict(t=tb0, pos=p, kind="blow", size=1.1), dict(t=tb0 - .5, pos=p, kind="foam", size=2.2, life=6), dict(t=td + .4, pos=track(np.array([dive + 2.0]))[0], kind="foam", size=2.6, life=6)]
        ws.append(dict(L=Li, G=Gd, J=J, ev=ev, scale=sc, nodes=nodes))
    ev = [e for w in ws for e in w["ev"] if e["t"] < duration]
    path = (ws[0]["nodes"][2] + ws[1]["nodes"][2]) / 2 * [1, 1, 0]
    cues = [dict(t=float(e["t"]), id={"blow": "whale_blow", "foam": "ring_start"}[e["kind"]], pos=(e["pos"][0], e["pos"][1], 0)) for e in ev]
    return dict(t=t, path=path, duration=float(duration), radius=11.0, whales=ws, ev=ev, wind=wind, cues=cues, L=L,
                bounds=(np.array([-22, -30, -1]), np.array([22, 40, 6])))


def build_pod(plan, ctx):
    cache = {}
    for i, w in enumerate(plan["whales"]):
        build_cet(ctx, f"w{i}", w.get("kind", plan.get("kind", "humpback")), w["L"] / w["scale"], w["G"], w["J"], cache, w["scale"])
    if plan.get("fx", True):
        water_fx(ctx, plan["t"], plan["ev"], plan["wind"], ctx.seed)


def plan_dolphins(seed=1, fps=30, n=5, duration=9.0, speed=6.5, wind=(1.0, 0.0)):
    """Origin: water surface at the middle of the run, pod travels +Y for about 60 m; each dolphin leaps two or three times."""
    t = np.arange(0, duration + 1e-6, 1.0 / fps)
    L = 2.5
    ws, ev = [], []
    for i in range(n):
        x0, lam, ph, sc = hr(seed, i * 4 + 1, -5, 5), hr(seed, i * 4 + 2, 13, 19), hr(seed, i * 4 + 3, 5, 18), hr(seed, i * 4 + 4, .85, 1.05)
        sp = speed * hr(seed, i * 4 + 5, .93, 1.07)
        cs = [ph + j * lam for j in range(6)]

        def track(s, x0=x0, cs=cs):
            s = np.asarray(s, float)
            z = np.full_like(s, -1.35)
            for c in cs:
                z += (.55 + 1.35) * np.exp(-((s - c) / 2.3) ** 2)
            return np.stack([x0 + .5 * np.sin(s * .07 + x0), s - speed * duration / 2 - 6, z], 1)
        s_head = sp * t
        Gd, J, nodes = thread(L * sc, track, s_head, t, beat=.03, freq=2.2)
        for c in cs:
            for off, kind in ((-2.2, "splash"), (2.4, "splash")):
                te = (c + off + (0 if off < 0 else L * .5)) / sp
                if .1 < te < duration - .3:
                    ev.append(dict(t=te, pos=track(np.array([c + off]))[0], kind=kind, size=.9))
        ws.append(dict(L=L * sc, G=Gd, J=J, scale=sc, nodes=nodes, kind="dolphin"))
    path = np.mean([w["nodes"][2] for w in ws], 0) * [1, 1, 0]
    return dict(t=t, path=path, duration=float(duration), radius=8.0, whales=ws, ev=ev, wind=wind, kind="dolphin",
                cues=[dict(t=float(e["t"]), id="splash", pos=(e["pos"][0], e["pos"][1], 0)) for e in ev])


def plan_orcas(seed=1, fps=30, n=5, duration=14.0, speed=3.2, wind=(1.0, 0.5)):
    """Origin: water surface at the middle of the pod's run along +Y. One tall-finned male, females and a calf; each surfaces twice."""
    t = np.arange(0, duration + 1e-6, 1.0 / fps)
    ws, ev = [], []
    for i in range(n):
        kind, L = ("orca_m", 7.6) if i == 0 else ("orca_f", 6.0)
        sc = 1.0 if i == 0 else (.56 if i == n - 1 else hr(seed, i * 6 + 1, .9, 1.02))
        x0, y0 = (0.0, 0.0) if i == 0 else (hr(seed, i * 6 + 2, -11, 11), hr(seed, i * 6 + 3, -12, 4))
        if i == n - 1:
            x0, y0 = ws[1]["x0"] + 1.8, ws[1]["y0"] - 1.5
        cs = [hr(seed, i * 6 + 4, 5, 11) + j * hr(seed, i * 6 + 5, 18, 23) for j in range(3)]
        Ls = L * sc
        r = CET[kind]["rm"] * Ls

        def track(s, x0=x0, y0=y0, cs=cs, r=r):
            s = np.asarray(s, float)
            z = np.full_like(s, -3.0 * r - .6)
            for c in cs:
                z += (-.55 * r + 3.0 * r + .6) * np.exp(-((s - c) / (Ls * .75)) ** 2)
            return np.stack([x0 + .6 * np.sin(s * .06 + x0), y0 + s - speed * duration / 2 - 4, z], 1)
        s_head = speed * t
        Gd, J, nodes = thread(Ls, track, s_head, t, beat=.012, freq=.5)
        for c in cs:
            tb = (c + .16 * Ls) / speed
            if .3 < tb < duration - 1:
                p = track(np.array([c]))[0]
                ev += [dict(t=tb, pos=p, kind="blow", size=.55 * sc + .1), dict(t=tb - .3, pos=p, kind="foam", size=1.1 * sc, life=4)]
        ws.append(dict(L=Ls, G=Gd, J=J, scale=sc, nodes=nodes, kind=kind, x0=x0, y0=y0))
    path = np.mean([w["nodes"][3] for w in ws], 0) * [1, 1, 0]
    return dict(t=t, path=path, duration=float(duration), radius=16.0, whales=ws, ev=ev, wind=wind,
                cues=[dict(t=float(e["t"]), id="orca_blow", pos=(e["pos"][0], e["pos"][1], 0)) for e in ev if e["kind"] == "blow"])


register("two_whales", plan_whales, build_pod, doc="two humpbacks: blows, rolling backs, one fluke-up dive, foam and rings",
         test=dict(pos=(-8, 150, 0), heading=math.radians(105), backdrop="sea", sun=(22, 215), cam=(0, 0, 9), crop=(760, 300), times=(2.9, 4.5, 7.0, 10.0, 12.6, 13.6, 15.2)))
register("dolphins", plan_dolphins, build_pod, doc="five dolphins porpoising along +Y with entry splashes",
         test=dict(pos=(-14, 48, 0), heading=math.radians(8), backdrop="sea", sun=(28, 215), cam=(0, 0, 5), crop=(560, 300), n=6))
register("orca_pod", plan_orcas, build_pod, doc="five orcas surfacing in loose order, tall male fin, small blows",
         test=dict(pos=(0, 130, 0), heading=math.radians(100), backdrop="sea", sun=(22, 215), cam=(0, 0, 9), crop=(760, 280), n=6))
