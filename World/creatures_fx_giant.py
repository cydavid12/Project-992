"""creatures_fx_giant: the fantastic, meant to be far off and partly lost in haze (the scene supplies haze, cloud and occluders).
giant_glider, dragon, skyline_colossus, holo_fish, rock_giant. All shapes are our own."""
import math
import numpy as np
from heroes_core import *  # noqa


def thread_n(L, nb, track, s_head, t, lat=0.0, vert=0.0, freq=1.0, k=5.0, pw=1.5):
    """Spine nodes (nb+1,T,3) threaded along track with a travelling lateral/vertical body wave."""
    nodes = []
    for j in range(nb + 1):
        xi = j / nb
        s = s_head - xi * L
        p = track(s)
        tg = unit(track(s + .5) - track(s - .5))
        w = xi ** pw * np.sin(2 * np.pi * freq * t - k * xi)
        nodes.append(p + unit(np.cross(tg, UP)) * (lat * L * w)[:, None] + UP * (vert * L * w)[:, None])
    return np.stack(nodes)


def spine(sk, L, nb, y0=None):
    ys = np.linspace(L / 2 if y0 is None else y0, (L / 2 if y0 is None else y0) - L, nb + 1)
    for j in range(nb):
        sk.add(f"sp{j}", None, (0, ys[j], 0), (0, ys[j + 1], 0))
    return ys


def spine_pose(nodes, Gd, roots, bank=None):
    for j in range(len(nodes) - 1):
        Gd[f"sp{j}"] = frame_fwd(nodes[j] - nodes[j + 1], UP, 0.0 if bank is None else bank)
        roots[f"sp{j}"] = nodes[j]


def wing(sk, S, parent, root, half, c0, c1, sweep, nrib, rib_r, scallop=.2, nseg=3):
    """Ribbed wing on side S ('R'/'L'): adds nseg span bones under `parent`; returns rib parts, membrane (V,F), and a weight fn."""
    m = 1 if S == "R" else -1
    x0, y0, z0 = root
    for k in range(nseg):
        sk.add(f"w{S}{k}", parent if k == 0 else f"w{S}{k-1}", (m * (x0 + k * half / nseg), y0, z0), (m * (x0 + (k + 1) * half / nseg), y0, z0))
    le = lambda s: np.array([m * (x0 + s * half), y0 - sweep * half * s ** 1.3, z0])
    ch = lambda s: c0 + (c1 - c0) * s ** .8
    ribs = []
    for i in range(nrib + 1):
        s = i / nrib
        a = le(s); b = a - [0, ch(s), 0]
        ribs.append(tube([a, (a + b) / 2 + [0, 0, .012 * ch(s)], b], [rib_r, rib_r * .8, rib_r * .35], right=(1, 0, 0), seg=6))
    ribs.append(tube([le(s) for s in np.linspace(0, 1, 9)], np.linspace(rib_r * 1.6, rib_r * .5, 9), right=(0, 1, 0), seg=6))
    ns, nc = nrib * 4 + 1, 6
    P = np.zeros((ns, nc, 3))
    for i in range(ns):
        s = i / (ns - 1)
        sc = 1 - scallop * math.sin(math.pi * ((s * nrib) % 1.0)) ** 1.0
        for j in range(nc):
            v = j / (nc - 1)
            P[i, j] = le(s) - [0, ch(s) * v * (1 - (1 - sc) * v), -.02 * ch(s) * math.sin(math.pi * v) * math.sin(math.pi * ((s * nrib) % 1.0))]
    mem = sheet(P)

    def wfn(V):
        s = np.clip((np.abs(V[:, 0]) - x0) / half, 0, 1) * nseg
        W = np.zeros((len(V), len(sk.n)))
        for k in range(nseg):
            W[:, sk.i(f"w{S}{k}")] = np.clip(1 - np.abs(s - (k + .5)), 0, 1) + (s <= .5) * (k == 0) + (s >= nseg - .5) * (k == nseg - 1)
        return W / W.sum(1, keepdims=True)
    return ribs, mem, wfn


def wing_pose(sk, S, Gd, parent, angles):
    m = 1 if S == "R" else -1
    for k, a in enumerate(angles):
        Gd[f"w{S}{k}"] = Gd[parent if k == 0 else f"w{S}{k-1}"] @ ry(-m * a)


def build_winged(plan, ctx):
    sk = plan["sk"]
    arm = bl_armature(ctx, "rig", sk)
    me = bl_fuse(f"{ctx.name}_body", plan["body"], plan["voxel"], smooth=3)
    V = bl_verts(me)
    names, W = bone_weights(V, sk, plan["body_bones"], sigma=plan["voxel"] * 4)
    bl_color(me, plan["body_col"](V))
    me.materials.append(bl_mat("HX_Hide", rough=.55, sheen=.1, grime=.35))
    ob = ctx.obj("body", me)
    bl_skin(ob, arm, names, W)
    for nm, key, col, mat in (("ribs", "ribs", plan["rib_col"], bl_mat("HX_Hide", rough=.55)), ("membrane", "mems", plan["mem_col"], bl_mat("HX_Membrane", rough=.5, sheen=.2, translucent=.55))):
        Vs, Fs, Ws = [], [], []
        for parts, wfn in plan[key]:
            v, f = join(parts)
            Ws.append(wfn(v)); Vs.append((v, f))
        v, f = join(Vs)
        m2 = bl_mesh(f"{ctx.name}_{nm}", v, f)
        bl_color(m2, np.tile(col, (len(v), 1)))
        m2.materials.append(mat)
        o2 = ctx.obj(nm, m2)
        bl_skin(o2, arm, sk.n, np.vstack(Ws))
    bl_key_armature(arm, sk, plan["G"], plan["J"], ctx.frames)


def _flight(seed, fps, length, speed, swx, swz, fx=.5, fz=.8):
    dur = float(np.clip(length / speed, 5, 20))
    t = np.arange(0, dur + 1e-6, 1.0 / fps)
    s = t / dur
    path = np.stack([swx * np.sin(2 * np.pi * (fx * s + h01(seed, 1))), -length / 2 + length * s, swz * np.sin(2 * np.pi * (fz * s + h01(seed, 2)))], 1)
    vel = deriv(path, 1 / fps)
    acc = smooth_t(deriv(vel, 1 / fps), int(fps * .5))
    bank = np.clip(np.arctan2((acc * unit(np.cross(vel, UP))).sum(1), G) * 1.5, -.6, .6)
    return t, path, vel, bank


# ---------------------------------------------------------------- giant glider
def plan_glider(seed=1, fps=30, span=46.0, length=420.0, speed=24.0, **_):
    """Origin: centre of the crossing at flight height, travels +Y with one slow bank. Keep it 400 m or more away, in haze or under cloud."""
    t, path, vel, bank = _flight(seed, fps, length, speed, 40.0, 6.0, fx=.45, fz=.5)
    k = span / 46.0
    sk = Skel()
    sk.add("body", None, (0, 9 * k, 0), (0, -6 * k, 0)).add("tail", "body", (0, -6 * k, 0), (0, -19 * k, 0))
    body = [tube([(0, 11 * k, 0), (0, 8 * k, .1 * k), (0, 2 * k, 0), (0, -6 * k, 0), (0, -14 * k, 0), (0, -19 * k, 0)], np.array([.25, .9, 1.25, .75, .3, .12]) * k, np.array([.2, .75, 1.0, .6, .25, .1]) * k, seg=14),
            tube([(0, -15.5 * k, 0), (2.6 * k, -18.5 * k, 0), (0, -21 * k, 0)], [.1 * k, 1.5 * k, .1 * k], [.06 * k] * 3, right=(0, 1, 0), seg=8),
            tube([(0, -15.5 * k, 0), (-2.6 * k, -18.5 * k, 0), (0, -21 * k, 0)], [.1 * k, 1.5 * k, .1 * k], [.06 * k] * 3, right=(0, 1, 0), seg=8)]
    ribs, mems = [], []
    Gd = {"body": frame_fwd(vel, UP, bank) @ rx(.05)}
    Gd["tail"] = Gd["body"] @ rz(.06 * noise(t, seed + 3, .15)) @ rx(.05 * noise(t, seed + 4, .12))
    for S in "RL":
        r, mem, wfn = wing(sk, S, "body", (.9 * k, 5.5 * k, .2 * k), span / 2 - .9 * k, 10.5 * k, 2.2 * k, .34, 7, .11 * k)
        ribs.append((r, wfn)); mems.append(([mem], wfn))
        ph = 0 if S == "R" else .4
        fl = lambda j: .07 + .05 * np.sin(2 * np.pi * .11 * t - .9 * j + ph) + .025 * noise(t, seed + 10 + j, .3)
        wing_pose(sk, S, Gd, "body", [fl(0) + (bank if S == "L" else -bank) * .08, fl(1), fl(2) * 1.4])
    J = sk.solve({"body": path}, Gd)
    return dict(t=t, path=path, duration=float(t[-1]), radius=span * .6, sk=sk, G=Gd, J=J, body=body, voxel=.16 * k, body_bones=["body", "tail"],
                body_col=lambda V: np.tile([.2, .19, .16], (len(V), 1)), ribs=ribs, mems=mems, rib_col=(.1, .09, .08), mem_col=(.34, .25, .15),
                cues=[dict(t=float(t[len(t) // 2]), id="glider_pass", pos=tuple(path[len(t) // 2]))])


# ---------------------------------------------------------------- dragon
def plan_dragon(seed=1, fps=30, size=38.0, length=380.0, speed=22.0, **_):
    """Origin: centre of a weaving pass along +Y at flight height. Body length `size`, span about 0.9*size. Keep it 600 m or more away in mist."""
    t, path, vel, bank = _flight(seed, fps, length, speed, 30.0, 12.0, fx=.8, fz=1.1)
    L, nb = size, 12
    sk = Skel()
    ys = spine(sk, L, nb)
    dur = t[-1]
    fq = .42
    sp = np.cumsum(np.linalg.norm(vel, axis=1)) / fps

    def track(s):
        return np.stack([np.interp(s, sp, path[:, i], left=np.nan, right=np.nan) for i in range(3)], 1)

    def ext(s):
        c = np.clip(s, sp[0], sp[-1])
        return track(c) + np.outer(s - c, unit(vel[0]))
    nodes = thread_n(L, nb, ext, sp, t, lat=.035, vert=.02, freq=.3, k=6.0)
    nodes[:, :, 2] += (-.02 * L * np.sin(2 * np.pi * fq * t))[None] * np.exp(-((np.arange(nb + 1) / nb - .28) / .25) ** 2)[:, None]
    Gd, roots = {}, {}
    spine_pose(nodes, Gd, roots)
    xi = np.array([0, .04, .1, .2, .3, .42, .55, .7, .85, 1.0])
    rr = np.array([.012, .03, .022, .03, .052, .05, .034, .02, .01, .003]) * L
    body = [tube(np.stack([0 * xi, L / 2 - xi * L, 0 * xi], 1), rr, rr * 1.05, seg=14),
            tube([(0, L / 2 + .01 * L, -.004 * L), (0, L / 2 - .03 * L, 0)], [.006 * L, .03 * L], [.008 * L, .022 * L], seg=10)]
    for m in (1, -1):
        body.append(tube([(m * .018 * L, L * .47, .02 * L), (m * .03 * L, L * .43, .05 * L), (m * .034 * L, L * .385, .062 * L)], [.007 * L, .005 * L, .0025 * L], seg=6))
        for yy in (.2, -.08):                                              # tucked limbs
            body.append(tube([(m * .03 * L, yy * L, -.03 * L), (m * .04 * L, (yy - .05) * L, -.06 * L), (m * .035 * L, (yy - .1) * L, -.045 * L)], [.016 * L, .011 * L, .006 * L], seg=8))
    body.append(tube([(0, -.4 * L, 0), (0, -.46 * L, .0), (0, -.5 * L, 0)], [.004 * L, .03 * L, .003 * L], [.004 * L] * 3, right=(1, 0, 0), seg=8))
    ribs, mems = [], []
    wy = float(ys[3]) - .01 * L
    for S in "RL":
        r, mem, wfn = wing(sk, S, "sp3", (.04 * L, wy, .03 * L), .46 * L, .30 * L, .05 * L, .3, 5, .0045 * L, scallop=.3)
        ribs.append((r, wfn)); mems.append(([mem], wfn))
        ph = 2 * np.pi * fq * t
        wing_pose(sk, S, Gd, "sp3", [.12 + .55 * np.sin(ph), .1 + .4 * np.sin(ph - .9), .05 + .45 * np.sin(ph - 1.7)])
    J = sk.solve(roots, Gd)
    col = lambda V: np.tile([.035, .05, .045], (len(V), 1)) + np.outer(sstep(-V[:, 2] / (.03 * L), .2, 1.0), [.09, .08, .05])
    return dict(t=t, path=nodes[3], duration=float(dur), radius=L * .7, sk=sk, G=Gd, J=J, body=body, voxel=L / 260, body_bones=[f"sp{j}" for j in range(nb)],
                body_col=col, ribs=ribs, mems=mems, rib_col=(.03, .04, .035), mem_col=(.16, .07, .04),
                cues=[dict(t=float(dur / 2), id="dragon_pass", pos=tuple(path[len(t) // 2]))])


register("giant_glider", plan_glider, build_winged, doc="46 m ribbed-wing glider, slow banked crossing along +Y",
         test=dict(pos=(0, 620, 170), heading=math.radians(72), backdrop="sky", sun=(38, 200), haze=.0011, crop=(560, 300), n=4))
register("dragon", plan_dragon, build_winged, doc="38 m dragon-like creature weaving along +Y, slow wingbeats",
         test=dict(pos=(0, 950, 280), heading=math.radians(75), backdrop="sky", sun=(30, 200), haze=.0010, crop=(520, 300), n=5))


# ---------------------------------------------------------------- skyline colossus
def plan_colossus(seed=1, fps=30, height=230.0, duration=18.0, walk=3.5, **_):
    """Origin: ground under the creature, facing +Y (towards the viewer). It rises from below the skyline, walks along +X, turns its head and sinks.
    Place it 1.5 km or more away behind towers at least 0.3*height tall; meant for dusk, haze or lightning."""
    t = np.arange(0, duration + 1e-6, 1.0 / fps)
    H, D = height, duration
    s = t / D
    sk = Skel()
    sk.add("hips", None, (0, 0, .42 * H), (0, .02 * H, .6 * H)).add("torso", "hips", (0, .02 * H, .6 * H), (0, .1 * H, .86 * H)).add("head", "torso", (0, .13 * H, .84 * H), (0, .2 * H, .9 * H))
    for S, m in (("R", 1), ("L", -1)):
        sk.add(f"ua{S}", "torso", (m * .19 * H, .08 * H, .82 * H), (m * .23 * H, .06 * H, .56 * H)).add(f"fa{S}", f"ua{S}", (m * .23 * H, .06 * H, .56 * H), (m * .22 * H, .12 * H, .28 * H))
        sk.add(f"leg{S}", "hips", (m * .09 * H, 0, .42 * H), (m * .1 * H, 0, 0))
    body = [tube([(0, 0, .38 * H), (0, .01 * H, .5 * H), (0, .04 * H, .66 * H), (0, .08 * H, .8 * H), (0, .1 * H, .87 * H)], np.array([.11, .1, .13, .2, .12]) * H, np.array([.075, .07, .09, .1, .07]) * H, seg=16),
            ellipsoid((0, .15 * H, .86 * H), (.05 * H, .07 * H, .045 * H)),
            tube([(-.11 * H, .13 * H, .905 * H), (0, .15 * H, .925 * H), (.11 * H, .13 * H, .905 * H)], [.02 * H, .035 * H, .02 * H], [.012 * H] * 3, right=(0, 1, 0), seg=8)]
    for m in (1, -1):
        body += [ellipsoid((m * .185 * H, .075 * H, .83 * H), (.06 * H, .06 * H, .055 * H)),
                 tube([(m * .19 * H, .08 * H, .82 * H), (m * .23 * H, .06 * H, .56 * H)], [.042 * H, .03 * H], seg=10),
                 tube([(m * .23 * H, .06 * H, .57 * H), (m * .22 * H, .12 * H, .28 * H), (m * .215 * H, .13 * H, .2 * H)], [.028 * H, .026 * H, .034 * H], seg=10),
                 tube([(m * .085 * H, 0, .44 * H), (m * .1 * H, .02 * H, .2 * H), (m * .1 * H, 0, 0)], [.055 * H, .04 * H, .05 * H], seg=10)]
    rise = sstep(s, .02, .34) * (1 - sstep(s, .7, .98))
    step = 2 * np.pi * t / 5.2
    root = np.stack([walk * (t - D / 2), 0 * t, .42 * H - .8 * H * (1 - rise) + .008 * H * np.sin(2 * step)], 1)
    Gd = {"hips": ry(.025 * np.sin(step)) @ rz(-.25 + .1 * np.sin(step))}
    Gd["torso"] = Gd["hips"] @ rx(-.1 + .03 * np.sin(2 * step)) @ rz(-.1 * np.sin(step))
    Gd["head"] = Gd["torso"] @ rz(.75 * sstep(s, .4, .58) * (1 - sstep(s, .66, .8))) @ rx(.12)
    for S, m in (("R", 1), ("L", -1)):
        sw = .14 * np.sin(step + (0 if S == "R" else np.pi))
        Gd[f"ua{S}"] = Gd["torso"] @ rx(sw); Gd[f"fa{S}"] = Gd[f"ua{S}"] @ rx(-.12 + .5 * sw)
        Gd[f"leg{S}"] = Gd["hips"] @ rx(-1.2 * sw)
    J = sk.solve({"hips": root}, Gd)
    return dict(t=t, path=J["head"], duration=float(D), radius=.35 * H, sk=sk, G=Gd, J=J, body=body, voxel=H / 170, H=H,
                cues=[dict(t=float(.34 * D), id="colossus_up", pos=(0, 0, .9 * H)), dict(t=float(.5 * D), id="head_turn", pos=(0, 0, .9 * H))],
                bounds=(np.array([-walk * D / 2 - .3 * H, -.2 * H, 0]), np.array([walk * D / 2 + .3 * H, .3 * H, H])))


def build_colossus(plan, ctx):
    sk = plan["sk"]
    arm = bl_armature(ctx, "rig", sk)
    me = bl_fuse(f"{ctx.name}_body", plan["body"], plan["voxel"], smooth=5)
    V = bl_verts(me)
    names, W = bone_weights(V, sk, sigma=plan["H"] * .03)
    bl_color(me, np.tile([.016, .018, .02], (len(V), 1)))
    me.materials.append(bl_mat("HX_Colossus", rough=.9, spec=.1, grime=.03))
    ob = ctx.obj("body", me)
    bl_skin(ob, arm, names, W)
    bl_key_armature(arm, sk, plan["G"], plan["J"], ctx.frames)


register("skyline_colossus", plan_colossus, build_colossus, doc="230 m hunched walker rising behind a skyline, turns its head, sinks",
         test=dict(pos=(-60, 1700, 0), heading=math.pi, backdrop="skyline", skyline_y=1000, sun=(5, 20), haze=.0009, crop=(760, 400), aim=(0, 1700, 150),
                   times=(1.5, 5.0, 8.0, 10.5, 13.5, 17.0), ev=-2.6))


# ---------------------------------------------------------------- hologram fish
def plan_holofish(seed=1, fps=30, size=14.0, length=85.0, speed=5.0, **_):
    """Origin: centre of the swim path between buildings, +Y. A projected fish: it flickers on, swims with a slow body wave, flickers off."""
    dur = float(np.clip(length / speed, 5, 20))
    t = np.arange(0, dur + 1e-6, 1.0 / fps)
    L, nb = size, 10
    sk = Skel()
    spine(sk, L, nb)

    def track(s):
        s = np.asarray(s, float)
        return np.stack([3.5 * np.sin(s * .06 + h01(seed, 1) * 6), s - length / 2 - 6, 2.0 * np.sin(s * .045 + 1)], 1)
    nodes = thread_n(L, nb, track, 6 + speed * t, t, lat=.06, freq=.55, k=5.0, pw=1.3)
    Gd, roots = {}, {}
    spine_pose(nodes, Gd, roots)
    J = dict(roots)
    xi = np.linspace(0, 1, 14)
    prof = np.interp(xi, [0, .08, .3, .55, .8, 1], [.02, .09, .135, .1, .04, .02]) * L
    body = [tube(np.stack([0 * xi, L / 2 - xi * L, 0 * xi], 1), prof * .42, prof, seg=14),
            tube([(0, -.4 * L, 0), (0, -.5 * L, .17 * L), (0, -.62 * L, .3 * L)], [.006 * L] * 3, [.05 * L, .075 * L, .02 * L], seg=8),
            tube([(0, -.4 * L, 0), (0, -.5 * L, -.15 * L), (0, -.6 * L, -.26 * L)], [.006 * L] * 3, [.05 * L, .07 * L, .02 * L], seg=8),
            tube([(0, .18 * L, .1 * L), (0, .0, .24 * L), (0, -.22 * L, .2 * L)], [.006 * L] * 3, [.05 * L, .1 * L, .03 * L], seg=8)]
    for m in (1, -1):
        body.append(tube([(m * .04 * L, .22 * L, -.06 * L), (m * .12 * L, .12 * L, -.14 * L), (m * .17 * L, .0, -.2 * L)], [.03 * L, .05 * L, .015 * L], [.006 * L] * 3, right=(0, 1, 0), seg=8))
    fl = np.clip(sstep(t, .2, 1.4) * (1 - sstep(t, dur - 1.3, dur - .2)) * (1 - .5 * (noise(t * 9, seed + 2, 1.0, 2) > .55) * (1 - bump(t, 1.6, 2.2, dur - 2.2, dur - 1.5))), 0, 1)
    return dict(t=t, path=nodes[3], duration=dur, radius=L * .7, sk=sk, G=Gd, J=J, body=body, voxel=L / 150, L=L, flick=fl,
                cues=[dict(t=.2, id="holo_on", pos=tuple(nodes[3][0])), dict(t=float(dur - 1.3), id="holo_off", pos=tuple(nodes[3][-1]))])


def build_holofish(plan, ctx):
    import bpy
    sk, L = plan["sk"], plan["L"]
    arm = bl_armature(ctx, "rig", sk)
    me = bl_fuse(f"{ctx.name}_fish", plan["body"], plan["voxel"], smooth=3)
    V = bl_verts(me)
    names, W = bone_weights(V, sk, sigma=L * .04)
    g = np.clip(.5 - V[:, 1] / L, 0, 1)[:, None]
    bl_color(me, np.array([.05, .85, 1.0]) * (1 - g) + np.array([1.0, .15, .75]) * g)
    m = bpy.data.materials.new(f"{ctx.name}_Holo"); m.use_nodes = True
    nt = m.node_tree; N, Lk = nt.nodes, nt.links
    N.remove(N["Principled BSDF"])
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "Col"
    geo = N.new("ShaderNodeNewGeometry"); sep = N.new("ShaderNodeSeparateXYZ"); Lk.new(geo.outputs["Position"], sep.inputs[0])

    def mth(op, a, b=None):
        n = N.new("ShaderNodeMath"); n.operation = op; n.use_clamp = op == "MINIMUM"
        for i, v in enumerate((a, b)):
            if v is not None:
                (n.inputs[i].__setattr__("default_value", v) if isinstance(v, (int, float)) else Lk.new(v, n.inputs[i]))
        return n.outputs[0]
    scan = mth("POWER", mth("ADD", mth("MULTIPLY", mth("SINE", mth("MULTIPLY", sep.outputs["Z"], 24.0)), .5), .5), 2.0)
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = .2
    oi = N.new("ShaderNodeObjectInfo")
    body = mth("ADD", mth("MULTIPLY", scan, .22), .05)
    dens = mth("MINIMUM", 1.0, mth("MULTIPLY", mth("ADD", body, mth("MULTIPLY", lw.outputs["Facing"], 1.1)), oi.outputs["Alpha"]))
    em = N.new("ShaderNodeEmission"); Lk.new(at.outputs["Color"], em.inputs[0]); em.inputs[1].default_value = plan.get("glow", .6)
    tr = N.new("ShaderNodeBsdfTransparent"); mix = N.new("ShaderNodeMixShader")
    Lk.new(dens, mix.inputs[0]); Lk.new(tr.outputs[0], mix.inputs[1]); Lk.new(em.outputs[0], mix.inputs[2]); Lk.new(mix.outputs[0], N["Material Output"].inputs[0])
    me.materials.append(m)
    ob = ctx.obj("fish", me)
    ob.visible_shadow = False
    bl_skin(ob, arm, names, W)
    bl_key_armature(arm, sk, plan["G"], plan["J"], ctx.frames)
    Anim(ob).key("color", 3, ctx.frames, plan["flick"])


register("holo_fish", plan_holofish, build_holofish, doc="14 m hologram fish swimming in the air along +Y; emissive, flickers on and off",
         test=dict(pos=(0, 120, 30), heading=math.radians(80), backdrop="city", sun=(-5, 300), ev=3.0, crop=(620, 340), n=5, params=dict(length=85)))


# ---------------------------------------------------------------- rock giant
def plan_rockgiant(seed=1, fps=30, height=32.0, duration=14.0, turn=0.85, **_):
    """Origin: ground at the foot of a seated, hunched rock figure facing +Y. At rest it is a crag; the head turns once, holds, and settles back
    so the last frame equals the first (a patch can be dropped into a loop). Dust falls from the neck while it moves."""
    t = np.arange(0, duration + 1e-6, 1.0 / fps)
    D = duration
    a = sstep(t, .2 * D, .42 * D) * (1 - sstep(t, .66 * D, .93 * D))
    moving = np.abs(np.gradient(a, t)) > .02
    ang = turn * a + .006 * noise(t * 5, seed, 1.0, 2) * moving
    k = height / 32.0
    neck = np.array([0, 1.0, 24.3]) * k
    births = [float(x) for x in t[moving][:: int(fps * .45)]]
    return dict(t=t, path=np.tile(neck + [0, 0, 3 * k], (len(t), 1)), duration=float(D), radius=7 * k, ang=ang, k=k, neck=neck, births=births,
                cues=[dict(t=float(.2 * D), id="rock_grind", pos=tuple(neck)), dict(t=float(.66 * D), id="rock_grind", pos=tuple(neck))],
                bounds=(np.array([-16, -12, 0]) * k, np.array([16, 14, 33]) * k))


def _rockify(me, seed, amp, scale):
    """Turn smooth blobs into fractured rock: flatten Voronoi patches of the surface onto tilted planes (two sizes), then add ridged noise."""
    from mathutils import noise as mn, Vector
    V = bl_verts(me)
    rng = np.random.RandomState(seed)

    def normals():
        n = np.empty(len(V) * 3); me.vertices.foreach_get("normal", n); return n.reshape(-1, 3)
    for K, keep, jit in ((70, .9, .35), (420, .8, .5)):
        n = normals()
        idx = rng.choice(len(V), K, replace=False)
        cell = np.argmin(((V[:, None, :] - V[idx][None]) ** 2).sum(-1), 1) if len(V) * K < 3e7 else None
        cnt = np.maximum(np.bincount(cell, minlength=K), 1)[:, None]
        c = np.stack([np.bincount(cell, V[:, i], K) for i in range(3)], 1) / cnt
        nc = unit(np.stack([np.bincount(cell, n[:, i], K) for i in range(3)], 1) / cnt + rng.normal(0, jit, (K, 3)))
        d = ((V - c[cell]) * nc[cell]).sum(1)
        V = V - nc[cell] * (d * keep)[:, None] + nc[cell] * (rng.normal(0, amp * .35, K)[cell])[:, None]
        bl_set_verts(me, V)
    n = normals()
    off = Vector((seed * 13.1, seed * 7.7, seed * 3.3))
    d = np.array([mn.ridged_multi_fractal(Vector(v) * scale * 3 + off, 1.0, 2.1, 4, 1.0, 2.0) - 1.1 for v in V])
    moss = np.array([mn.fractal(Vector(v) * scale * 2.3 + off, 1.0, 2.0, 4) for v in V])
    bl_set_verts(me, V + n * (amp * .18 * d)[:, None])
    n2 = normals()
    C = np.array([.05, .05, .055]) * (.75 + .35 * rng.rand(len(V)))[:, None] * (.8 + .25 * d)[:, None]
    mo = sstep(n2[:, 2], .6, .9) * sstep(moss, -.2, .4)
    C = C * (1 - mo[:, None]) + np.array([.055, .08, .03]) * mo[:, None]
    bl_color(me, np.clip(C, 0, 1))
    me.polygons.foreach_set("use_smooth", [False] * len(me.polygons))


def build_rockgiant(plan, ctx):
    k = plan["k"]
    E = lambda c, r: ellipsoid(np.array(c, float) * k, np.array(r, float) * k, nu=18, nv=12)
    body = [E((0, 0, 10), (9.5, 7.5, 11)), E((0, 1.5, 19.5), (10.5, 6, 5.5)), E((-9, 1, 18.5), (4.5, 4.5, 5)), E((9, 1, 18.5), (4.5, 4.5, 5)),
            E((-10.5, 3.5, 10), (3.2, 3.6, 8.5)), E((10.5, 3.5, 10), (3.2, 3.6, 8.5)), E((-5.5, 8, 5), (4.6, 5.5, 5.5)), E((5.5, 8, 5), (4.6, 5.5, 5.5)),
            E((0, -4, 14), (7, 5, 9)), E((0, 1, 23.5), (3.6, 3.4, 2.2)), E((-12, 6, 2.2), (4, 4, 2.6)), E((12, 6.5, 2), (3.6, 4, 2.4))]
    nk = plan["neck"] / k
    head = [ellipsoid(np.array(c, float) * k, np.array(r, float) * k, nu=18, nv=12) for c, r in
            (((0, .6, 3.4), (4.0, 4.4, 3.7)), ((0, 3.2, 4.6), (3.9, 1.6, .9)), ((0, 4.4, 2.6), (.9, 1.5, 1.7)), ((0, 2.6, .9), (2.6, 2.4, 1.2)), ((0, -1.5, 5.6), (3, 3, 1.8)))]
    mat = bl_mat("HX_Rock", rough=.88, spec=.3, grime=.25 / k)
    for nm, parts, seed in (("body", body, 1), ("head", head, 2)):
        me = bl_fuse(f"{ctx.name}_{nm}", parts, .4 * k, smooth=2)
        _rockify(me, ctx.seed * 3 + seed, 1.25 * k, .09 / k)
        me.materials.append(mat)
        ob = ctx.obj(nm, me)
        if nm == "head":
            T = len(plan["t"])
            ax = unit(np.array([.06, -.1, 1.0]))
            bl_key_obj(ob, ctx.frames, loc=np.tile(plan["neck"], (T, 1)), R=rot(ax, plan["ang"]))
    if plan["births"]:
        dust = bl_mat_soft("HX_Dust", color=(.32, .3, .27), noise_scale=.5 / k)
        n = len(plan["births"])
        pos = [plan["neck"] + np.array([3.4 * math.cos(2.4 * i), 3.4 * math.sin(2.4 * i) + .5, .2]) * k for i in range(n)]
        bl_puffs(ctx, "dust", plan["t"], plan["births"], pos, [(.6, .2, -2.2 * k)] * n, .5 * k, 2.6 * k, 3.2, .55, dust, ctx.seed, stretch=(1, 1, 1.6))


register("rock_giant", plan_rockgiant, build_rockgiant, doc="32 m troll-like crag whose head turns once and settles back; dust from the neck",
         test=dict(pos=(-30, 430, 0), heading=math.radians(165), backdrop="sky", ground=(.05, .055, .05), sun=(24, 110), haze=.0016, crop=(420, 380),
                   times=(1.0, 4.4, 6.2, 8.5, 11.5, 13.9)))
