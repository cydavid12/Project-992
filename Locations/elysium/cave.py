"""The pale passage and the root cavern: one rock gallery whose outer wall opens between pillars, plus the hanging roots."""
import math
import bpy
import numpy as np
import layout
from world import T, facet3, noise3, smooth, fbm


class Axis:
    """Road centre line as (m, u, z) -> world, for the lap or for the lead of a clip."""

    def __init__(self, surf=None, pts=None):
        if surf is not None:
            self.s = np.arange(-60., 330., .5); fr = [surf.frame(a) for a in self.s]
            self.p = np.array([f["pos"] for f in fr]); self.y = np.unwrap([float(f["yaw"]) for f in fr])
        else:
            self.s, self.p, self.y = pts

    def __call__(self, s, u, z):
        s, u, z = np.broadcast_arrays(np.asarray(s, float), u, z); x, y, h = (np.interp(s, self.s, self.p[:, i]) for i in range(3)); a = np.interp(s, self.s, self.y)
        return np.stack([x + u * np.cos(a), y + u * np.sin(a), h + z], -1)


WINDOWS = [(86.5, 95.5), (99., 109.), (112.5, 121.), (125., 135.5), (139., 146.5)]


def window(s):
    e = np.zeros_like(s)
    for a, b in WINDOWS:
        t = (s - (a + b) / 2) / ((b - a) / 2); e = np.maximum(e, 5.5 * np.clip(1 - np.abs(t) ** 3.2, 0, 1) ** .55)
    return e


def gallery(col, ax, s0, s1, mats, windows=True, lip0=True, lip1=True, step=.16, name="ELY_Gallery", split=90.):
    s = np.arange(s0, s1 + step / 2, step); n = len(s)
    f = np.linspace(0, 1, 96); ang = np.pi * (1 - f); sq = lambda v, p: np.sign(v) * np.abs(v) ** p
    ui, zi = 5.5 * sq(np.cos(ang), .72), 6.9 * sq(np.sin(ang), .66) - .5
    q = np.linspace(0, 1, 90); uo = np.interp(q, [0, .25, .5, .72, 1], [10.2, 10.6, 9.4, 4.5, -9.]); zo = np.interp(q, [0, .25, .5, .72, 1], [-9., 1.5, 8., 13., 16.5])
    k = np.exp(-np.linspace(-2, 2, 17) ** 2); k /= k.sum(); pad = lambda v: np.convolve(np.pad(v, 8, mode="reflect", reflect_type="odd"), k, "valid"); uo, zo = pad(uo), pad(zo)
    u, z = np.r_[ui, uo], np.r_[zi, zo]; m = len(u); S = np.repeat(s[:, None], m, 1); U, Z = np.repeat(u[None], n, 0), np.repeat(z[None], n, 0)
    wide = 1 + .10 * fbm(s / 17, 0 * s + 3.3, 3, seed=4)[:, None]; U = np.where(np.arange(m) < 96, U * wide, U)
    if windows:                                         # lift the outer wall to the head of each opening
        e = window(s)[:, None] * np.ones((1, m)); right = U > 2.; low = right & (Z < e) & (e > .02)
        Uin, Uout = 5.45, 10.3; w = np.where(np.arange(m) < 96, 0., 1.)[None]
        frac = np.clip((e - Z) / (e + 1.), 0, 1)
        U = np.where(low, np.where(w < .5, Uin - .35 * (e / 5) + 2.3 * frac, Uout - .5 * (e / 5) - 2.3 * frac), U); Z = np.where(low, e + .25 * np.sin(frac * np.pi), Z)
    P = ax(S, U, Z).reshape(-1, 3); i = (np.arange(n - 1)[:, None] * m + np.arange(m - 1)[None]).ravel(); F = np.stack([i, i + 1, i + m + 1, i + m], 1)
    md = T.MeshData(P, F); N = md.normals(); inner = np.tile(np.arange(m) < 96, n)
    c = ax(s, 0 * s, 0 * s + 3.)[:, None].repeat(m, 1).reshape(-1, 3); flip = np.sum(N[inner] * (c - P)[inner], 1).mean() < 0
    if flip:
        F = F[:, ::-1]; N = -N
    amp = np.where(inner, 1., 2.2); g = amp * (.42 * facet3(P, N, 2.6, 3) + .22 * facet3(P, N, .95, 5) + .10 * facet3(P, N, .36, 6) + .35 * noise3(P, 5., 7))
    zz, uu, ss = Z.ravel(), U.ravel(), S.ravel(); g = np.where(inner, np.clip(g, -1.1, .55), g)
    for lip, end, sg in ((lip0, s0, 1), (lip1, s1, -1)):   # rounded, broken edge at each mouth
        if lip:
            d = (ss - end) * sg; fl = np.exp(-(d / .9) ** 2); g = np.where(inner, g - .9 * fl, g + .2 * fl)
    P = P + N * g[:, None]; X = []; Fs = [F]
    for lip, r in ((lip0, 0), (lip1, n - 1)):              # face of the mouth: joins the inner arch to the outside of the rock
        if lip:
            a = r * m + np.arange(96); q_ = np.linspace(0, 1, 14)[:, None]; oa = np.linspace(np.pi, 0, 96)
            sm = s[r]; back = (1 if r == 0 else -1); ring = []
            for t in q_[1:, 0]:
                R = 1 + 1.25 * t; Uu = ui * R + 0 * oa; Zz = np.where(zi > 0, zi * R, zi) + 1.0 * t; ring.append(ax(sm + back * (.5 * np.sin(t * 2) + 3.4 * t * t), Uu, Zz))
            ring = np.array(ring); base = len(P) + sum(len(x) for x in X); rn = ring.reshape(-1, 3); fwd = ax(sm - back * 1., 0, 0) - ax(sm, 0, 0); nn = np.repeat(fwd[None], len(rn), 0)
            grow = np.clip(np.repeat(np.linspace(0, 1, 13), 96) * 3, 0, 1); rn = rn + nn * (grow * (1.1 * facet3(rn, nn, 2.4, 13) + .5 * facet3(rn, nn, .9, 15) + .6 * noise3(rn, 4., 17)))[:, None]
            X.append(rn); idx = np.r_[a, base + np.arange(13 * 96)].reshape(14, 96); g_ = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4); Fs.append(g_ if r else g_[:, ::-1])
    P = np.concatenate([P] + X); Sx = np.r_[ss, [q for (lip, e, k) in ((lip0, s0, 0), (lip1, s1, 1)) if lip for q in [e] * (13 * 96)]]; F = np.concatenate(Fs)
    md = T.MeshData(P, F); N = md.normals(); up = smooth(.55, .85, N[:, 2]); wet = smooth(-.05, .3, noise3(P, 3.5, 21)) * smooth(split - 4, split + 14, Sx) * .85
    moss = np.clip(up * .9 + .55 * smooth(.05, .35, noise3(P, 2.2, 31)) * smooth(split + 30, split + 60, Sx), 0, 1) * smooth(split - 25, split + 5, Sx + 0)
    grass = up * .35 * (1 - moss); rock = np.clip(1 - moss - grass, 0, 1); zero = 0 * rock
    md.attrs = dict(rock=rock, moss=moss, grass=grass, scree=zero, sand=zero, snow=zero, wet=wet); ob = md.build(col, name, mats[0], sharp_deg=30); me = ob.data; me.materials.append(mats[1])
    cen = P[F].mean(1); sf = Sx[F].mean(1) + 2.2 * noise3(cen, 3., 41); me.polygons.foreach_set("material_index", (sf > split).astype(np.int32)); return ob


def tint(mat, name, rgb):
    """A copy of a terrain material with its colour multiplied."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = mat.copy(); m.name = name; t = m.node_tree; b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED"); s = b.inputs["Base Color"]; src = s.links[0].from_socket
    x = t.nodes.new("ShaderNodeVectorMath"); x.operation = "MULTIPLY"; x.inputs[1].default_value = rgb; t.links.new(src, x.inputs[0]); t.links.new(x.outputs[0], s); return m


def bark(name="ELY_Root", wet=.5):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; N, ln = t.nodes, t.links.new; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeUVMap") if False else N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (9, 9, 1.6); ln(tc.outputs["Object"], mp.inputs[0])
    q = N.new("ShaderNodeTexNoise"); q.inputs["Scale"].default_value = 2.2; q.inputs["Detail"].default_value = 7; q.inputs["Roughness"].default_value = .68; ln(mp.outputs[0], q.inputs["Vector"])
    r = N.new("ShaderNodeValToRGB"); e = r.color_ramp.elements; e[0].position, e[1].position = .34, .68; e[0].color = (.016, .010, .007, 1); e[1].color = (.135, .088, .055, 1); ln(q.outputs[0], r.inputs[0])
    ln(r.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .62 - .34 * wet; k = N.new("ShaderNodeBump"); k.inputs["Distance"].default_value = .03; k.inputs["Strength"].default_value = 1; ln(q.outputs[0], k.inputs["Height"]); ln(k.outputs[0], b.inputs["Normal"])
    return m


def roots(col, ax, s0, s1, seed=3, count=170, face=None):
    """Roots that come through the roof, follow the wall or hang free, and fork."""
    g = np.random.default_rng(seed); cu = bpy.data.curves.new("ELY_Roots", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 1.; cu.bevel_resolution = 2; cu.use_fill_caps = True

    def strand(pts, r0, r1):
        sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1); t = np.linspace(0, 1, len(pts)); rad = (r0 * (1 - t) ** .8 + r1) * (1 + .16 * np.interp(t, np.linspace(0, 1, 9), g.uniform(-1, 1, 9)))
        sp.points.foreach_set("co", np.c_[pts, np.ones(len(pts))].astype("f4").ravel()); sp.points.foreach_set("radius", rad.astype("f4")); sp.use_smooth = True
    for i in range(count):
        s = g.uniform(s0, s1); hang = g.random() < .42; big = g.random() ** 3; r = .018 + .12 * big; side = g.choice((-1, 1)); n = 40; t = np.linspace(0, 1, n)
        wob = lambda a, w: a * np.interp(t, np.linspace(0, 1, w), np.cumsum(g.normal(0, 1, w)) - 0.)
        if hang:
            u0 = g.uniform(-4.6, 4.6); top = 6.2 * (1 - abs(u0 / 5.8) ** 3) + .3; ln_ = min(g.uniform(.5, 2.3) * (.5 + big), top - 5.0 + 1.2 * (abs(u0) > 3.4))
            if ln_ < .25:
                continue
            u, z, ss = u0 + wob(.04, 7), top - ln_ * t, s + wob(.05, 7); r = min(r, .05)
        else:
            a = np.linspace(g.uniform(.25, 1.25), 0, n); a = np.clip(a + wob(.03, 9), 0, 1.4); sq = lambda v, p: np.abs(v) ** p
            u = side * (5.32 - .5 * r) * sq(np.cos(a), .72); z = 6.7 * sq(np.sin(a), .66) - .55; ss = s + wob(.28, 9)
        P = ax(ss, u, z); strand(P, r, .006)
        for _ in range(g.integers(1, 4)):
            j = g.integers(4, n - 12); L = g.integers(8, n - j); d = np.cumsum(g.normal(0, .035, (L, 3)), 0); d[:, 2] = -np.abs(d[:, 2]) * .4; strand(P[j:j + L] + d * np.linspace(0, 1, L)[:, None] * 2, r * .5, .004)
    ob = bpy.data.objects.new("ELY_Roots", cu); col.objects.link(ob); cu.materials.append(bark()); return ob


def parapets(col, S, s0, s1, sides=(-1, 1), name="ELY_Parapet", pitch=3.2, gap=.27, high=.25):
    """Low barrier of the dark span: squat dressed posts with one thick stone beam, so the drop stays in view."""
    g = np.random.default_rng(8); V, F = [], []

    def block(c, yaw, sx, sy, sz, ch=.025):
        n = sum(len(v) for v in V); p = []
        for z, k in ((0, 0), (sz - ch, 0), (sz, ch)):
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p.append((a * (sx / 2 - k), b * (sy / 2 - k), z))
        p = np.array(p) + g.normal(0, .006, (12, 3)); c_, s_ = math.cos(yaw), math.sin(yaw); V.append(np.c_[p[:, 0] * c_ - p[:, 1] * s_, p[:, 0] * s_ + p[:, 1] * c_, p[:, 2]] + c)
        f = [(0, 3, 2, 1), (8, 9, 10, 11)]; f += [(r * 4 + i, r * 4 + (i + 1) % 4, r * 4 + 4 + (i + 1) % 4, r * 4 + 4 + i) for r in (0, 1) for i in range(4)]; F.append(np.array(f) + n)
    for side in sides:
        n = round((s1 - s0) / pitch); q = np.linspace(s0, s1, n + 1)
        for i, s in enumerate(q):
            e = S.side("left" if side < 0 else "right", float(s)); u = side * (float(e["shoulder"]) + .42); fr = S.frame(float(s)); p = np.array(S.point(float(s), u)); block(p - [0, 0, .5], float(fr["yaw"]), .34, .42, 1.12 + g.normal(0, .008))
            if i < n:
                m = (s + q[i + 1]) / 2; p = np.array(S.point(float(m), u)); y = float(S.frame(float(m))["yaw"]); block(p + [0, 0, gap + g.normal(0, .006)], y, .24, q[i + 1] - s - .30, high)
    md = T.MeshData(np.concatenate(V), np.concatenate(F)); o = np.ones(len(md.verts)); md.attrs = dict(rock=o, moss=0 * o, grass=0 * o, scree=0 * o, sand=0 * o, snow=0 * o, wet=.2 * o)
    return md.build(col, name, tint(T.material("floating"), "ELY_Basalt", (.52, .53, .55)), smooth_shade=False)


def markers(col, S, runs):
    """Rough granite edge stones on the drop side, 0.4 to 0.6 m high, as on old mountain roads."""
    g = np.random.default_rng(12); src = [T.boulder(1., seed=70 + i, detail=4, angular=.95) for i in range(5)]; out = []; mat = tint(T.material("floating"), "ELY_Rock_b", (.85, .82, .78))
    me = []
    for i, m in enumerate(src):
        v = m.verts / np.abs(m.verts).max(0); v = np.sign(v) * np.abs(v) ** .62 * [.17, .24, .5]; v[:, 2] = np.where(v[:, 2] > 0, v[:, 2] * 1.05, v[:, 2]); md = T.MeshData(v, m.faces); n = md.normals(); o = np.ones(len(v)); t = np.clip(n[:, 2], 0, 1) ** 4 * .7
        md.attrs = dict(rock=o - t, moss=t, grass=0 * o, scree=0 * o, sand=0 * o, snow=0 * o, wet=0 * o); ob = md.build(col, f"ELY_Marker_src{i}", mat, sharp_deg=50); me.append(ob.data); bpy.data.objects.remove(ob)
    for a, b in runs:
        for i, s in enumerate(np.arange(a, b, 2.9)):
            if g.random() < .06:
                continue
            e = S.side("right", float(s)); p = np.array(S.point(float(s), float(e["shoulder"]) + .55 + g.normal(0, .05))); ob = bpy.data.objects.new(f"ELY_Marker_{int(a)}_{i:03d}", me[g.integers(5)])
            ob.location = p + [0, 0, .02 + g.normal(0, .04)]; ob.rotation_euler = (g.normal(0, .05), g.normal(0, .06), float(S.frame(float(s))["yaw"]) + g.normal(0, .15) + math.pi * g.integers(0, 2)); ob.scale = (g.uniform(.85, 1.2), g.uniform(.85, 1.2), g.uniform(.85, 1.1)); col.objects.link(ob)


# ------------------------------------------------------------------------------------------------ leads of the departure and arrival clips
INSIDE = 9.                                             # metres of our own rock between the open mouth and the built lining


class Lead:
    """The straight way on: road and shared tunnel under Motion's branch, joined to the lap at the same rock mouth."""

    def __init__(self, S, track_dir, clip):
        import json, os
        import road
        b = np.array(json.load(open(os.path.join(track_dir, "track.json")))["branches"][clip]); self.clip = clip; out = clip == "departure"
        P, yaw = b[:, :3], np.unwrap(b[:, 3]); k = np.r_[True, np.hypot(*np.diff(P[:, :2], axis=0).T) > .05]; P, yaw = P[k], yaw[k]; m = np.r_[0, np.cumsum(np.hypot(*np.diff(P[:, :2], axis=0).T))]
        q = [S.sample(float(p[0]), float(p[1]), z=float(p[2])) for p in P]; st = np.array([float(a["s"]) for a in q]); u = np.array([float(a["u"]) for a in q]); st = np.where(st > S.length / 2 + 60, st - S.length, st)
        near = np.abs(u) < 3.; g = m[near]; o = np.argsort(st[near]); at = lambda s: float(np.interp(s, st[near][o], g[o])); self.switch = layout.T_IN - 3. if out else layout.T_OUT + 3.
        m0 = at(self.switch); u0 = float(np.interp(m0, m, u)); mouth = at(layout.T_IN if out else layout.T_OUT)
        self.m, self.P, self.yaw = m, P, yaw; end = m[-1] if out else m[0]; W = layout.LANE
        a, z = (m0, end) if out else (end, m0); L = z - a; tun = mouth + INSIDE if out else mouth - INSIDE
        loc = lambda t: t - a                            # station of the lead's own segment
        t0 = loc(tun); keys = [[0., W], [t0 + 4, W], [t0 + 44, 0.], [L, 0.]] if out else [[0., 0.], [t0 - 44, 0.], [t0 - 4, W], [L, W]]
        lanes = [{"id": "L1", "width": keys, "dir": -1, "use": .4}, {"id": "R1", "width": W, "dir": 1, "use": .6}]
        n = max(8, round(L / 9.)); t = np.linspace(a, z, n + 1); E = np.stack([np.interp(t, m, P[:, i]) for i in range(3)], 1); Y = np.interp(t, m, yaw); off = np.full(n + 1, W / 2); road_u = np.interp(np.abs(t - m0), [0, 25], [u0, W / 2])
        role = "link_out" if out else "link_in"; T_ = {"id": "elysium-" + role, "role": role, "handrail": True, "cables": True, **({"to": "miami"} if out else {"from": "amalfi"})}; T_["s0" if out else "s1"] = t0
        if not out:
            T_["s0"] = 0.
        for _ in range(4):
            C = E - np.stack([np.cos(Y), np.sin(Y), 0 * Y], 1) * off[:, None]
            seg = road.Segment({"id": "elysium-" + clip, "location": "elysium", "control_points": C.tolist(), "traffic_side": "right", "lanes": lanes, "ego_lane": "R1", "shoulder": layout.SHOULDER, "bank": 0., "speed_limit": 22.2, "surface": "asphalt_worn", "marking_style": "eu",
                                "drain_spacing": 0, "studs": False, "seed": 18, "edges": {"left": {"kerb": "none", "verge": 1.}, "right": {"kerb": "none", "verge": 1.}}, "tunnels": [T_]})
            self.surf = X = road.Surface(seg); ts = np.clip(t - a, 0, X.length); want = np.array([float(X.lane_center("R1", float(s))) for s in ts]); off = want + (road_u - W / 2) * (np.abs(want - W / 2) < .02)
        err = [float(np.hypot(*(np.array(X.point(float(s), float(X.lane_center("R1", float(s)))))[:2] - e[:2]))) for s, e in zip(ts, E)]; self.error = max(err); self.tun = tun; self.out = out
        print("LEAD", clip, "length %.1f, tunnel from %.1f, ego line off by at most %.3f m" % (L, t0, self.error), road.validate(X))

    def cut(self, ob, half=5.4, top=7.4, start=0.):
        """Take away what stands in the way of the bore."""
        import bmesh
        me = ob.data; v = np.empty(len(me.vertices) * 3, "f4"); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3) + np.array(ob.location)
        keep = (self.m >= self.tun + start) if self.out else (self.m <= self.tun - start); p = self.P[keep]; c = p[:, :2] - np.stack([np.cos(self.yaw[keep]), np.sin(self.yaw[keep])], 1) * .9
        d = np.full(len(v), 1e9); z = np.zeros(len(v)); dense = np.linspace(0, len(c) - 1, 4 * len(c)); cx, cy, cz = (np.interp(dense, np.arange(len(c)), q) for q in (c[:, 0], c[:, 1], p[:, 2])); box = np.flatnonzero((v[:, 0] > cx.min() - 9) & (v[:, 0] < cx.max() + 9) & (v[:, 1] > cy.min() - 9) & (v[:, 1] < cy.max() + 9))
        for k in range(0, len(box), 20000):
            i = box[k:k + 20000]; D = np.hypot(v[i, 0, None] - cx, v[i, 1, None] - cy); j = D.argmin(1); d[i] = D[np.arange(len(i)), j]; z[i] = v[i, 2] - cz[j]
        hit = np.flatnonzero((d < half) & (z > -1.2) & (z < top)); bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.verts[i] for i in hit], context="VERTS"); bm.to_mesh(me); bm.free(); return len(hit)

    def trim(self, S, obs, land):
        """The lap's own road and sill end where the lead begins."""
        import bmesh
        from world import polyline_query
        lo, hi = (layout.T_IN - 2.7, layout.T_OUT + 60.) if self.out else (layout.T_IN - 60., layout.T_OUT + 2.7)
        for ob in obs:
            if ob.type != "MESH" or not len(ob.data.vertices):
                continue
            me = ob.data; v = np.empty(len(me.vertices) * 3, "f4"); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3); M = np.array(ob.matrix_world); w = v @ M[:3, :3].T + M[:3, 3]
            d, st, _, _, _ = polyline_query(w[:, 0], w[:, 1], land.closed); st = st % S.length; hit = np.flatnonzero((st > lo) & (st < hi) & (d < 14))
            if len(hit) and len(hit) == len(v):
                ob.hide_render = True
            elif len(hit):
                if me.users > 1:
                    me = ob.data = me.copy()
                bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.verts[i] for i in hit], context="VERTS"); bm.to_mesh(me); bm.free()


def light_lock(col, track_dir, layout):
    """Daylight does not follow a car far into rough dark rock. A sheet across the start of the bore, never seen by the camera,
    lets less and less of it through once the car is well past, so that the departure ends in the dark it shares with the next place."""
    import os
    d = np.load(os.path.join(track_dir, "departure.npz")); s, f = d["s"], d["frame"]; at = (layout.T_IN - layout.START) + INSIDE + 3.; i = int(np.searchsorted(s, at)); j = min(i + 3, len(s) - 1)
    p = np.array([d["x"][i], d["y"][i], d["z"][i]]); e = np.array([d["x"][j] - d["x"][i], d["y"][j] - d["y"][i]]); yaw = math.atan2(e[1], e[0])
    me = bpy.data.meshes.new("ELY_LightLock"); me.from_pydata([(0, -9, -3), (0, 9, -3), (0, 9, 10), (0, -9, 10)], [], [(0, 1, 2, 3)]); ob = bpy.data.objects.new("ELY_LightLock", me); ob.location = p; ob.rotation_euler.z = yaw; col.objects.link(ob); ob.visible_camera = False
    m = bpy.data.materials.new("ELY_LightLock"); m.use_nodes = True; m["no_haze"] = 1; t = m.node_tree; t.nodes.clear(); tr = t.nodes.new("ShaderNodeBsdfTransparent"); o = t.nodes.new("ShaderNodeOutputMaterial"); t.links.new(tr.outputs[0], o.inputs[0]); me.materials.append(m)
    depth = s - (layout.T_IN - layout.START)

    def set_(fr):
        x = float(np.clip((np.interp(fr, f, depth) - INSIDE - 16.) / 44., 0, 1)); k = 1 - x * x * (3 - 2 * x); tr.inputs[0].default_value = (k, k, k, 1)
    set_(0)
    return set_


def damp(col, S, runs, seed=4):
    """Damp patches where drip and drifting spray reach the road: darker, smoother asphalt in torn shapes, a few millimetres above the surface."""
    g = np.random.default_rng(seed); m = bpy.data.materials.new("ELY_Damp"); m.use_nodes = True; t = m.node_tree; b = t.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.010, .010, .012, 1); b.inputs["Roughness"].default_value = .10
    geo = t.nodes.new("ShaderNodeNewGeometry"); at = t.nodes.new("ShaderNodeAttribute"); at.attribute_name = "k"; out = []
    n1 = t.nodes.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = .42; n1.inputs["Detail"].default_value = 5.; n1.inputs["Roughness"].default_value = .62; n1.inputs["Distortion"].default_value = .8; t.links.new(geo.outputs["Position"], n1.inputs["Vector"])
    r = t.nodes.new("ShaderNodeMapRange"); r.interpolation_type = "SMOOTHSTEP"; r.inputs["From Min"].default_value = .47; r.inputs["From Max"].default_value = .60; r.inputs["To Max"].default_value = .72; t.links.new(n1.outputs[0], r.inputs["Value"])
    mu = t.nodes.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; t.links.new(r.outputs[0], mu.inputs[0]); t.links.new(at.outputs["Fac"], mu.inputs[1]); t.links.new(mu.outputs[0], b.inputs["Alpha"])
    for j, (a, e) in enumerate(runs):
        ss = np.arange(a, e + .01, .8); uu = np.linspace(-3.85, 3.85, 9); V = np.array([S.point(float(q), float(u)) for q in ss for u in uu]) + [0, 0, .006]; nu = len(uu)
        k = np.outer(np.clip(np.minimum(ss - a, e - ss) / 4., 0, 1), np.clip(1.15 - np.abs(uu + g.normal(0, 1.)) / 4.2, 0, 1)).ravel()
        i = (np.arange(len(ss) - 1)[:, None] * nu + np.arange(nu - 1)[None]).ravel(); me = bpy.data.meshes.new(f"ELY_Damp_{j}"); me.from_pydata(V.tolist(), [], np.stack([i, i + 1, i + nu + 1, i + nu], 1).tolist())
        me.attributes.new("k", "FLOAT", "POINT").data.foreach_set("value", k.astype("f4")); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.materials.append(m)
        ob = bpy.data.objects.new(me.name, me); col.objects.link(ob); ob.visible_shadow = False; out.append(ob)
    return out


def dark_end(col, surf, s):
    """The far end of a lead is the dark middle it shares with the next place: closed with black, so that no sky shows down the bore."""
    p = np.array(surf.point(float(s), 0.)); w = float(surf.frame(float(s))["yaw"]); e = np.array([math.cos(w), math.sin(w), 0.]) * 11.
    me = bpy.data.meshes.new("ELY_DarkEnd"); me.from_pydata([tuple(p - e + [0, 0, -4]), tuple(p + e + [0, 0, -4]), tuple(p + e + [0, 0, 12]), tuple(p - e + [0, 0, 12])], [], [(0, 1, 2, 3)]); ob = bpy.data.objects.new("ELY_DarkEnd", me); col.objects.link(ob)
    m = bpy.data.materials.new("ELY_DarkEnd"); m.use_nodes = True; m["no_haze"] = 1; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Specular IOR Level"].default_value = 0; b.inputs["Roughness"].default_value = 1; me.materials.append(m)
    return ob
