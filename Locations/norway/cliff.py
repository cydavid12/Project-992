"""The road cut: blasted granite with real joint planes, ledges that hold snow, drill marks, frozen seepage, and the rock face that the tunnel mouths are cut into."""
import math
import numpy as np
import bpy
import layout as P
from terrain_core import fbm, perlin, rand2, smooth

# station ranges with a cut wall on the land side, each with its own height curve; the wall steps back into the natural slope at both ends
CUTS = ((-150., P.M0 + 2.), (P.M1 - 2., 372.), (846., 962. + P.M0))
ICE = ((22., 2.6, 1.0), (55., 3.6, 1.1), (61., 1.5, .8), (97., 2.2, .8), (309., 3.4, 1.1), (341., 2., .8), (871., 4., 1.2), (905., 2., .9), (938., 3., 1.))       # station, half width, thickness


def blocks(a, b, w, h, seed):
    """Joint blocks: nearest of jittered cells under a skewed box distance. Returns (random, tilt a, tilt b, distance to the joint) per point."""
    x, y = a / w, b / h; ix, iy = np.floor(x), np.floor(y); best = np.full(x.shape, 9.); second = best.copy(); R = [np.zeros(x.shape) for _ in range(4)]
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            cx, cy = (ix + i).astype(np.int64), (iy + j).astype(np.int64); r1, r2, r3, r4 = (rand2(cx, cy, seed + 5 * q) for q in range(4)); dx, dy = x - (cx + .5 + .7 * (r1 - .5)), y - (cy + .5 + .7 * (r2 - .5)); d = np.maximum(np.abs(dx + .22 * dy), np.abs(dy - .16 * dx)) + .12 * (np.abs(dx) + np.abs(dy)) + .10 * r4
            m = d < best; second = np.where(m, best, np.minimum(second, d)); best = np.where(m, d, best)
            for k, v in enumerate((r3, dx, dy, r4)):
                R[k] = np.where(m, v, R[k])
    return R[0], R[1] * (R[3] - .5) * 2, R[2] * (R[0] - .5) * 2, second - best


def fracture(a, b, seed=0):
    """Metres out of the wall plane for a point a along and b up it."""
    a, b = a + .5 * perlin(a / 5, b / 5, seed + 3), b + .4 * perlin(a / 4, b / 6, seed + 4); u = a + .20 * b; v = b - .13 * a; z = 0.; joint = 9.
    for w, h, amp, tilt, s in ((13., 10., 2.0, 1.2, 10), (5.2, 4.2, 1.0, .85, 11), (2.1, 1.8, .36, .34, 12), (.80, .72, .08, .09, 13)):
        r, ta, tb, e = blocks(u, v, w, h, seed + s); z = z + amp * (r - .5) + tilt * (ta + .8 * tb) - .10 * amp * smooth(.10, 0, e); joint = np.minimum(joint, e * w)
    return z + .10 * fbm(a / 1.3, b / 1.1, 4, .6, seed=seed + 5), joint


def mesh(name, V, F, mats, col, attrs=None, smooth_=False, uv=None):
    me = bpy.data.meshes.new(name); V, F = np.asarray(V, np.float32), np.asarray(F, np.int32); used, F = np.unique(F, return_inverse=True); F = F.reshape(-1, 4); me.vertices.add(len(used)); me.vertices.foreach_set("co", V[used].ravel()); me.loops.add(F.size); me.polygons.add(len(F)); me.loops.foreach_set("vertex_index", F.ravel().astype(np.int32)); me.polygons.foreach_set("loop_start", np.arange(0, F.size, 4, dtype=np.int32)); me.polygons.foreach_set("use_smooth", np.full(len(F), smooth_))
    for k, v in (attrs or {}).items():
        me.attributes.new(k, "FLOAT", "POINT").data.foreach_set("value", np.asarray(v, np.float32)[used])
    if uv is not None:
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uv, np.float32)[used][F.ravel()].ravel())
    me.update(calc_edges=True); me.materials.append(mats); o = bpy.data.objects.new(name, me); col.objects.link(o); return o


def ledge(z, h, k=2):
    """How level the rock is over about a metre: 1 on a ledge, 0 on a wall. Snow follows this, not the single facet."""
    def box(a, ax):
        p = np.pad(a, [(k + 1, k) if i == ax else (0, 0) for i in (0, 1)], mode="edge"); c = np.cumsum(p, ax); n = a.shape[ax]; return (np.take(c, np.arange(2 * k + 1, 2 * k + 1 + n), ax) - np.take(c, np.arange(n), ax)) / (2 * k + 1)
    g = np.clip(np.gradient(box(box(z, 0), 1), axis=1) / np.maximum(np.gradient(h, axis=1), .02), 0, 20); return g / np.sqrt(1 + g * g)


def quads(n, m, flip=False):
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing="ij"); k = (i * m + j).ravel(); q = np.c_[k, k + m, k + m + 1, k + 1]; return q[:, ::-1] if flip else q


def rock(name="NOR_Granite"):
    m = bpy.data.materials.get(name)
    if m:
        return m
    import os
    from terrain_mat import NT
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = NT(t); uv = n("ShaderNodeUVMap", 0); root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "cache", "polyhaven", "textures")

    def tex(f, size, data=False, turn=0.):
        im = bpy.data.images.load(os.path.join(root, f), check_existing=True)
        if data:
            im.colorspace_settings.name = "Non-Color"
        k = P.LAP / round(P.LAP / size); mp = n("ShaderNodeMapping", 0, None, _0=uv); mp.node.inputs["Scale"].default_value = (1 / k, 1 / k, 1); mp.node.inputs["Rotation"].default_value = (0, 0, turn); return n("ShaderNodeTexImage", 0, dict(image=im), _0=mp)
    obj = n("ShaderNodeCombineXYZ", 0, None, _0=n("ShaderNodeSeparateXYZ", 0, None, _0=uv), _1=n("ShaderNodeSeparateXYZ", 1, None, _0=uv), _2=n.attr("out"))
    noise = lambda s, d, sq=1., r=.6: n("ShaderNodeTexNoise", 0, None, Vector=n("ShaderNodeVectorMath", 0, dict(operation="MULTIPLY"), _0=obj, _1=(s, s * sq, s)), Scale=1., Detail=d, Roughness=r)
    big, mid, grain, streak = noise(.13, 3), noise(1.1, 6), noise(38., 3, 1., .7), noise(1.5, 6, .06)
    d1, d2 = tex("rock_face_03_d.jpg", 4.8), tex("rock_face_04_d.jpg", 7.4); c = n.col(n.ramp(mid, .42, .58), d1, d2); bw = n("ShaderNodeRGBToBW", 0, None, _0=c); c = n.col(.62, c, n("ShaderNodeCombineXYZ", 0, None, _0=bw, _1=bw, _2=bw)); c = n.scale(n.v("MULTIPLY", c, (1.62, 1.58, 1.56)), n.mul(n.ramp(big, .3, .7, .55, 1.05), n.ramp(grain, .3, .7, .72, 1.28)))
    c = n.scale(c, n.ramp(n.attr("joint"), 0., .07, .62, 1.)); wet = n.mul(n.ramp(streak, .54, .68), n.ramp(big, .40, .60)); c = n.scale(c, n.lerp(wet, 1., .34))
    nz = n("ShaderNodeSeparateXYZ", 2, None, _0=n("ShaderNodeNewGeometry", "Normal")); snow = n.ramp(n.add(n.add(n.mul(n.attr("ledge"), .8), n.mul(nz, .2)), n.add(n.mul(n.sub(mid, .5), .62), n.mul(n.sub(noise(6., 5), .5), .40))), .56, .70); rime = n.mul(n.ramp(n.add(noise(5., 5), n.mul(nz, .35)), .56, .74), .42); f = n.m("MAXIMUM", snow, n.mul(rime, n.sub(1., wet)))
    c = n.col(f, c, (.80, .84, .90)); drill = n.m("POWER", n.m("ABSOLUTE", n.m("COSINE", n.mul(n("ShaderNodeSeparateXYZ", 0, None, _0=uv), math.pi / .8))), 60.); drill = n.mul(drill, n.ramp(n.attr("face"), .55, .62))
    nrm = tex("rock_face_03_n.jpg", 4.8, True); nm = n("ShaderNodeNormalMap", 0, None, Strength=n.lerp(snow, .9, .0), Color=nrm); h = n.add(n.mul(grain, n.lerp(snow, .010, .004)), n.sub(n.mul(mid, n.lerp(snow, .10, .05)), n.mul(drill, n.lerp(snow, .05, 0.))))
    b = n("ShaderNodeBump", 0, None, Strength=.9, Distance=1., Height=h, Normal=nm); bs = n("ShaderNodeBsdfPrincipled", None, None, Base_Color=c, Roughness=n.lerp(f, n.lerp(wet, .78, .20), .7), Normal=b); bs.inputs["Specular IOR Level"].default_value = .4; n("ShaderNodeOutputMaterial", None, None, Surface=bs.outputs[0]); return m


def ice_mat():
    m = bpy.data.materials.get("NOR_Ice")
    if m:
        return m
    from terrain_mat import NT
    m = bpy.data.materials.new("NOR_Ice"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = NT(t); p = n("ShaderNodeTexCoord", "Object"); q = n("ShaderNodeTexNoise", 0, None, Vector=n("ShaderNodeVectorMath", 0, dict(operation="MULTIPLY"), _0=p, _1=(5., 5., .55)), Scale=1., Detail=6., Roughness=.6); th = n.ramp(n.attr("thick"), .02, .55)
    c = n.col(n.ramp(n.add(n.mul(q, .7), n.mul(th, .4)), .3, .8), (.27, .35, .39), (.70, .76, .80)); b = n("ShaderNodeBump", 0, None, Strength=.7, Distance=.10, Height=q); s = n("ShaderNodeBsdfPrincipled", None, None, Base_Color=c, Roughness=n.ramp(q, .3, .7, .08, .34), IOR=1.31, Normal=b); s.inputs["Subsurface Weight"].default_value = .35; s.inputs["Subsurface Radius"].default_value = (.05, .12, .16); s.inputs["Subsurface Scale"].default_value = 1.; n("ShaderNodeOutputMaterial", None, None, Surface=s.outputs[0]); return m


def concrete():
    """Cast concrete after forty winters: board marks, rust runs, frost on the upper side."""
    m = bpy.data.materials.get("NOR_Cast")
    if m:
        return m
    from terrain_mat import NT
    m = bpy.data.materials.new("NOR_Cast"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = NT(t); p = n("ShaderNodeTexCoord", "Object"); nz = n("ShaderNodeSeparateXYZ", 2, None, _0=n("ShaderNodeNewGeometry", "Normal")); q = lambda a, d: n("ShaderNodeTexNoise", 0, None, Vector=n("ShaderNodeVectorMath", 0, dict(operation="MULTIPLY"), _0=p, _1=a), Scale=1., Detail=d, Roughness=.62)
    run, blot, grain = q((2.6, 2.6, .22), 6.), q((.8, .8, .8), 5.), q((60., 60., 60.), 2.); c = n.scale(n.col(n.ramp(blot, .35, .7), (.20, .195, .185), (.31, .305, .29)), n.mul(n.ramp(run, .42, .66, 1., .45), n.ramp(grain, .3, .7, .85, 1.12))); f = n.ramp(n.add(nz, n.mul(n.sub(blot, .5), .8)), .35, .6); c = n.col(f, c, (.78, .82, .88))
    b = n("ShaderNodeBsdfPrincipled", 0, None, Base_Color=c, Roughness=n.ramp(run, .5, .7, .8, .45), Normal=n("ShaderNodeBump", 0, None, Strength=.6, Distance=.02, Height=n.add(blot, n.mul(grain, .3)))); n("ShaderNodeOutputMaterial", None, None, Surface=b); return m


def top(s):
    s = np.mod(s, P.LAP); return 23. + 11. * fbm(np.cos(s / P.LAP * 2 * np.pi) * 9, np.sin(s / P.LAP * 2 * np.pi) * 9, 4, seed=61)


def walls(surf, col, quality="draft"):
    d = .20 if quality == "final" else .27; out = []
    for k, (a, b) in enumerate(CUTS):
        if k == 0:
            a = 0.                                                                       # the piece before the seam is the third cut, one lap back
        if k == 2:
            b = P.LAP
        s = np.linspace(a, b, int((b - a) / d) + 1); q = np.r_[np.arange(-1.2, 12, d), np.arange(12, 36, d * 1.6), 36 + np.arange(0, 12, .6)]; S, H = np.meshgrid(s, q, indexing="ij"); lap = np.where(S > P.LAP / 2, S - P.LAP, S); hi = top(S) * (1 if k == 1 else 1)
        end = np.ones(S.shape) if k != 1 else smooth(b, b - 34, S); end = end * (smooth(a, a + 40, S) if k == 2 else 1); hi = hi * (.12 + .88 * end)
        z, joint = fracture(lap, H, 5); bench = hi * .52 + 1.2 * perlin(lap / 14, 0 * lap, 9); over = np.clip(H - hi, 0, None); up = np.minimum(H, hi); base = 7.35 + .75 * fbm(lap / 16, 0 * lap, 3, seed=62) + 5.5 * (1 - end)
        u = base + .17 * np.maximum(up, 0) + 1.6 * smooth(-.35, .35, up - bench) + 2.2 * smooth(-.5, .5, up - bench * 1.55) - z * (1 - .75 * smooth(0, 1.5, over)) + over * 1.15; h = up + over * (.32 + .2 * perlin(lap / 6, H / 6, 8)); u = np.maximum(u, 6.35 + .1 * h)
        ro = np.asarray(surf.point(S.ravel(), np.zeros(S.size), patches=False)).reshape(-1, 3); fr = np.asarray(surf.frame(S.ravel())["right"]).reshape(-1, 3); V = ro + fr * [1, 1, 0] * u.reshape(-1, 1); V[:, 2] += h.ravel() - .25; r3 = blocks(lap + .2 * H, H - .13 * lap, 5.2, 3.6, 16)[0]
        out.append(mesh(f"NOR_Cut_{k}", V, quads(*S.shape, flip=True), rock(), col, dict(joint=joint.ravel(), out=z.ravel(), face=(r3 * (over <= 0)).ravel(), ledge=ledge(u, h).ravel()), smooth_=True, uv=np.c_[lap.ravel(), H.ravel()]))
        for c, w, th in ICE:                                                                                                   # frozen seepage hangs over the same face
            if not a <= c <= b:
                continue
            r = np.abs(s - c) < w + 1; qi = q < 12; Si, Hi = S[r][:, qi], H[r][:, qi]; x = (Si - c) / w; topi = np.minimum(hi[r][:, qi] * .93, 9.5 + 2 * perlin(Si / 2.1, 0 * Si, 24)); e = np.clip(1 - np.abs(x + .12 * perlin(Hi / 2.2, Si, 3)) ** 2.4, 0, 1); run = .5 + .5 * perlin(Si / .55, Hi / 9, 21); fing = .5 + .5 * perlin(Si / .22, Hi / 5, 22)
            T = th * e * (.16 + .95 * run ** 1.7 + .26 * fing) * smooth(topi, topi - 1.2, Hi) * (.55 + .9 * smooth(5, .0, Hi)); T = T - .16 * (1 - e) - .75 * smooth(.02, .35, perlin(Si / 1.5, Hi / 14, 23)) * smooth(.3, 3.5, Hi); ref = base[r][:, qi] + .17 * np.maximum(Hi, 0) + 1.5 * smooth(-.35, .35, up[r][:, qi] - bench[r][:, qi]); ui = np.minimum(ref - .45, u[r][:, qi] + .25) - T
            ui = np.where(T > .02, ui, u[r][:, qi] + .5); ui = np.maximum(ui, 6.1); ix = np.flatnonzero((np.abs(S - c) < w + 1)[:, 0]); keep = np.zeros(S.shape, bool); keep[np.ix_(ix, np.flatnonzero(qi))] = True; j = np.flatnonzero(keep.ravel()); Vi = ro[j] + fr[j] * [1, 1, 0] * ui.reshape(-1, 1); Vi[:, 2] += Hi.ravel() - .25; F = quads(*Si.shape, flip=True); F = F[(T.ravel()[F] > .0).any(1)]
            if len(F):
                out.append(mesh(f"NOR_Icefall_{int(c)}", Vi, F, ice_mat(), col, dict(thick=T.ravel()), smooth_=True))
    return out


def portal(surf, col, tunnel, quality="draft"):
    """Rock face round one mouth, cut back over a short cast collar, with ice on the crown and snow on every ledge."""
    import tunnel as tn, tunnel_theme as tt
    d = .15 if quality == "final" else .21; out = []; sp = tt.plan(surf, tunnel); bore = (tt.Bore if hasattr(tt, "Bore") else tn.Bore)(surf, sp)
    for s0, sg in ((tunnel["s0"], -1), (tunnel["s1"], 1)):
        if not 1. < s0 < surf.length - 1.:
            continue
        U, Z, _ = bore.outline(np.array([float(s0)])); U, Z = U[0], Z[0]; cu, top_ = (U.max() + U.min()) / 2, Z.max(); g = np.unique(np.r_[np.arange(-11, 11, d), np.arange(-34, -11, d * 1.6), np.arange(11, 34, d * 1.6)]); h = np.r_[np.arange(-1.5, 12, d), np.arange(12, 58, d * 1.7)]; X, H = np.meshgrid(g, h, indexing="ij"); z, joint = fracture(X * sg + 300 + s0, H, 8 if sg < 0 else 23)
        # signed distance to the opening: a superellipse a little larger than the collar
        W = (U.max() - U.min()) / 2 + .55; T = top_ + .55; wall = 2.6; e = (np.abs((X - cu) / W) ** 2.3 + (np.clip(H - wall, 0, None) / (T - wall)) ** 2.3) ** (1 / 2.3); open_ = e < 1.; near = smooth(1.35, 1.0, e)
        y = -.35 + .20 * np.maximum(H, 0) + 2.0 * smooth(9.4, 9.9, H + 1.2 * perlin(X / 7, H / 7, 5)) - z * (1 - .45 * near) + 1.8 * smooth(21., 21.8, H + 2.5 * perlin(X / 11, H / 9, 7)) + .020 * np.clip(np.abs(X) - 20, 0, None) ** 2; over = np.clip(H - 38 - 9 * fbm(X / 21, 0 * X, 3, seed=6), 0, None); y = y + 1.5 * over; y = np.where(near > .5, np.maximum(y, -1.0), y)      # y > 0 goes into the hill
        fr = surf.frame(float(s0)); p, r = np.ravel(fr["pos"]), np.ravel(fr["right"]); f = np.array([-r[1], r[0], 0]); f = f / np.linalg.norm(f); V = p + X.reshape(-1, 1) * r * [1, 1, 0] - f * sg * y.reshape(-1, 1); V[:, 2] = p[2] + H.ravel(); F = quads(*X.shape, flip=sg < 0); F = F[~open_.ravel()[F].any(1)]; r3 = blocks(X + .2 * H, H, 5.2, 3.6, 31)[0]
        out.append(mesh(f"NOR_Portal_{int(s0)}", V, F, rock(), col, dict(joint=joint.ravel(), out=z.ravel(), face=r3.ravel(), ledge=ledge(y, H).ravel()), smooth_=True, uv=np.c_[(X + s0).ravel(), H.ravel()]))
        a = np.concatenate([bore.outline(np.array([float(s0)]), out=o)[i][0] for o in (0., .34) for i in (0, 1)]).reshape(4, -1); m = a.shape[1]; R = []      # cast collar: inner edge, front, outer edge
        for (uu, zz), t_ in (((a[0], a[1]), -.4), ((a[0], a[1]), 1.38), ((a[0] * .995, a[1] + .02), 1.42), ((a[2], a[3]), 1.42), ((a[2], a[3]), 1.36), ((a[2], a[3]), -1.6)):
            R.append(p + r * [1, 1, 0] * uu[:, None] + f * sg * t_ + np.c_[0 * uu, 0 * uu, zz])
        out.append(mesh(f"NOR_Collar_{int(s0)}", np.concatenate(R), quads(6, m, flip=sg > 0), concrete(), col))
        # icicles along the crown, longest where water runs out of the joints
        rnd = np.random.default_rng(int(s0)); VV, FF = [], []; i0 = np.flatnonzero(Z > 3.4)
        for _ in range(64):
            i = rnd.choice(i0); a = rnd.uniform(-.5, .5); L = rnd.uniform(.12, .5) * (1 + 2.2 * (rnd.random() < .18)); w = .018 + .035 * L; c = p + r * [1, 1, 0] * (U[i] + a * .5) + f * sg * (rnd.uniform(1.2, 1.7)); c[2] = p[2] + Z[i] + .20; n = len(VV) * 0 + sum(len(q) for q in VV); q = np.linspace(0, 1, 7); an = np.arange(6) * np.pi / 3
            ring = np.stack([w * np.outer((1 - q) ** .8 + .03, np.cos(an)), w * np.outer((1 - q) ** .8 + .03, np.sin(an)), np.repeat(-L * q[:, None], 6, 1)], -1).reshape(-1, 3) + c; VV.append(ring); FF += [(n + 6 * k + j, n + 6 * k + (j + 1) % 6, n + 6 * k + 6 + (j + 1) % 6, n + 6 * k + 6 + j) for k in range(6) for j in range(6)]
        V = np.concatenate(VV); out.append(mesh(f"NOR_Icicles_{int(s0)}", V, FF, ice_mat(), col, dict(thick=np.full(len(V), .4)), smooth_=True))
    return out
