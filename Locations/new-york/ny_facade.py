"""Facades on the true building masses of place.json: window grids with real depth, curtain walls, ribbons, roofs. numpy meshes, World/buildings materials."""
import math, random, zlib
import bpy
import numpy as np
import buildings_mat as BM
import buildings_light as BL

# style: kind, bay, floor, window w, h, sill, reveal, wall material, tint, use, share of windows ever lit
ST = dict(
    brick=dict(kind="punch", bay=2.55, floor=3.35, w=1.15, h=1.85, sill=.85, rev=.22, wall="brick_red", tint=(.20, .085, .055), use="home", lit=.9),
    buff=dict(kind="punch", bay=2.7, floor=3.5, w=1.35, h=1.95, sill=.85, rev=.24, wall="brick_buff", tint=(.40, .31, .21), use="office", lit=.8),
    lime=dict(kind="punch", bay=2.9, floor=3.7, w=1.5, h=2.15, sill=.85, rev=.30, wall="limestone", tint=(.44, .39, .31), use="office", lit=.8),
    precast=dict(kind="punch", bay=3.3, floor=3.05, w=2.1, h=1.75, sill=.75, rev=.18, wall="precast_white", tint=(.33, .32, .30), use="hotel", lit=1.2),
    greyhotel=dict(kind="punch", bay=3.6, floor=3.0, w=2.7, h=1.95, sill=.6, rev=.12, wall="precast_white", tint=(.10, .105, .115), use="hotel", lit=1.2),
    ribbon=dict(kind="ribbon", bay=1.5, floor=3.9, h=1.85, sill=1.0, rev=.22, wall="precast_white", tint=(.30, .29, .27), use="office", lit=.9),
    darkribbon=dict(kind="ribbon", bay=1.5, floor=3.9, h=2.1, sill=.9, rev=.08, wall="precast_white", tint=(.035, .037, .042), use="office", lit=1.),
    marriott=dict(kind="ribbon", bay=3.9, floor=2.9, h=1.7, sill=.7, rev=.45, wall="concrete", tint=(.34, .31, .27), use="hotel", lit=1.2),
    piers=dict(kind="curtain", bay=1.55, floor=3.8, sill=1.1, fin=(.42, .26), wall="granite_dark", tint=(.055, .055, .06), use="office", lit=1.),
    glass=dict(kind="curtain", bay=1.5, floor=4.0, sill=.95, fin=(.06, .14), wall="precast_white", tint=(.045, .055, .065), use="office", lit=1.),
    blueglass=dict(kind="curtain", bay=1.5, floor=4.0, sill=1.15, fin=(.07, .10), wall="precast_white", tint=(.035, .085, .10), use="office", lit=1.),
    whiteband=dict(kind="curtain", bay=1.5, floor=4.0, sill=1.6, fin=(.06, .1), wall="precast_white", tint=(.36, .38, .40), use="office", lit=1.),
    condo=dict(kind="curtain", bay=1.9, floor=3.0, sill=.35, fin=(.08, .08), wall="precast_white", tint=(.10, .10, .11), use="home", lit=1.),
    blank=dict(kind="blank", wall="precast_white", tint=(.05, .052, .058)),
    brickwall=dict(kind="blank", wall="brick_brown", tint=(.17, .10, .07)),
)
# known fronts, by building number
BY = {"1022581": "blank", "1086069": "glass", "1085682": "glass", "1024686": "blueglass", "1024656": "glass", "1022610": "darkribbon", "1024706": "buff", "1024714": "piers", "1076844": "blueglass", "1024727": "marriott",
      "1024742": "darkribbon", "1024757": "piers", "1090823": "greyhotel", "1090733": "greyhotel", "1091592": "greyhotel", "1091979": "greyhotel", "1022661": "buff", "1085493": "glass", "1087187": "condo", "1022699": "brick", "1022579": "brick", "1022569": "buff", "1083718": "glass",
      "1085016": "darkribbon", "1022624": "blank", "1022688": "ribbon", "1024649": "lime", "1022558": "lime", "1090579": "greyhotel", "1024663": "lime", "1026195": "precast", "1026193": "whiteband", "1024707": "lime"}


def style(b):
    if b["bin"] in BY:
        return BY[b["bin"]]
    y = int(b["year"] or 1925); r = zlib.crc32(b["bin"].encode()) % 100; h = b["h"]
    if y < 1945:
        return ("brick" if r < 45 else "buff" if r < 75 else "lime") if h < 40 else ("buff" if r < 50 else "lime" if r < 85 else "brick")
    if y < 1983:
        return "ribbon" if r < 60 else "precast"
    return "glass" if h > 60 and r < 55 else "greyhotel" if r < 80 else "precast"


class Mesh:
    """Quads by material with the attributes of the window shader."""
    def __init__(self):
        self.q, self.m, self.a, self.poly, self.mats = [], [], [], [], []

    def mat(self, n):
        if n not in self.mats:
            self.mats.append(n)
        return self.mats.index(n)

    def quads(self, q, mat, att=None):
        q = np.asarray(q, "f").reshape(-1, 4, 3)
        if len(q):
            self.q.append(q); self.m.append(np.full(len(q), self.mat(mat), "i")); self.a.append(att)

    def fan(self, verts, faces, mat):
        self.poly.append((verts, faces, self.mat(mat)))

    def build(self, name, col, props=None):
        nq = sum(len(q) for q in self.q); V = [np.concatenate(self.q).reshape(-1, 3)] if nq else []; n = nq * 4; loops, start, mi = [np.arange(n, dtype="i")], [np.arange(nq, dtype="i") * 4], list(self.m); L = n
        for v, f, m in self.poly:
            V.append(np.asarray(v, "f"))
            for q in f:
                loops.append(np.asarray(q, "i") + n); start.append(np.array([L], "i")); L += len(q); mi.append(np.array([m], "i"))
            n += len(v)
        if not n:
            return None
        me = bpy.data.meshes.new(name); me.vertices.add(n); me.vertices.foreach_set("co", np.concatenate(V).ravel()); me.loops.add(L); me.loops.foreach_set("vertex_index", np.concatenate(loops)); s = np.concatenate(start)
        me.polygons.add(len(s)); me.polygons.foreach_set("loop_start", s); me.polygons.foreach_set("material_index", np.concatenate(mi)); me.update(calc_edges=True)
        if any(a is not None for a in self.a):
            for k in ("room_p", "room_b", "win_a", "win_b"):
                d = np.zeros((n, 3), "f"); i = 0
                for q, a in zip(self.q, self.a):
                    if a is not None:
                        d[i:i + len(q) * 4] = a[k].reshape(-1, 3)
                    i += len(q) * 4
                me.attributes.new(k, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", d.ravel())
        for m in self.mats:
            me.materials.append(material(m))
        o = bpy.data.objects.new(name, me); col.objects.link(o)
        for k, v in (props or {}).items():
            o[k] = [float(x) for x in v]
        return o


def material(n):
    if n == "pane":
        m = bpy.data.materials.get("NYF_Pane")
        if m is None:
            m = BM.get("pane").copy(); m.name = "NYF_Pane"
            for k in m.node_tree.nodes:
                if k.type == "ATTRIBUTE" and k.attribute_name in ("win_a", "win_b"):
                    k.attribute_type = "GEOMETRY"
            m.cycles.emission_sampling = "NONE"
        return m
    if n.startswith(("NY_", "TK_")):
        import ny_kit
        return ny_kit.M(n)
    return BM.get(n)


_POOL = {}


def pool(use):
    if use not in _POOL:
        r = random.Random(f"ny{use}"); w = [BL.window(use, r, 1.) for _ in range(1500)]
        _POOL[use] = np.array([a for a, _ in w], "f"), np.array([b for _, b in w], "f")
    return _POOL[use]


def wall(M, p0, p1, z0, z1, st, rng, lod, bay=None):
    """One straight wall from p0 to p1 (outside on the right of the direction)."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float); L = float(np.hypot(*(p1 - p0))); t = (p1 - p0) / max(L, 1e-6); n = np.array([t[1], -t[0]])
    def P(u, z, d=0.):                                   # u along, d outwards
        u, z, d = np.broadcast_arrays(np.asarray(u, float), np.asarray(z, float), np.asarray(d, float)); return np.stack([p0[0] + t[0] * u + n[0] * d, p0[1] + t[1] * u + n[1] * d, z], -1)
    def rect(u0, u1, a, b, d=0.):
        return np.stack([P(u0, a, d), P(u1, a, d), P(u1, b, d), P(u0, b, d)], -2)
    W = st["wall"]; H = z1 - z0
    if st["kind"] == "blank" or L < 1.6 or H < 3.:
        M.quads(rect(0, L, z0, z1), W); return
    f = st["floor"]; nf = max(1, int(H / f + .35)); f = H / nf if nf > 3 else min(f, H / nf); zf = z0 + np.arange(nf) * f; top = z0 + nf * f; r = st.get("rev", 0.)
    edge = .5 if st["kind"] != "curtain" else .15; nb = max(1, round((L - 2 * edge) / st["bay"])); bw = (L - 2 * edge) / nb; ub = edge + np.arange(nb) * bw
    if st["kind"] == "punch":
        ww = min(st["w"], bw - .3); a, b = ub + (bw - ww) / 2, ub + (bw + ww) / 2; s, h = st["sill"], min(st["h"], f - st["sill"] - .3); room = 1
    elif st["kind"] == "ribbon":
        a, b = ub, ub + bw; s, h = st["sill"], min(st["h"], f - st["sill"] - .2); room = 1 if st["bay"] > 3 else 3
    else:
        a, b = ub, ub + bw; s, h = st["sill"], f - st["sill"]; room = 2 if st["use"] == "home" else 3
    A, Z = np.meshgrid(a, zf); B_ = np.meshgrid(b, zf)[0]; A, B_, Z = A.ravel(), B_.ravel(), Z.ravel(); lo, hi = Z + s, Z + s + h
    # solid wall
    ze = np.r_[zf + s, top]; zs = np.r_[z0, zf + s + h]
    M.quads(rect(0, L, zs, ze), W)
    if z1 - top > .02:
        M.quads(rect(0, L, top, z1), W)
    if st["kind"] == "punch":
        x0, x1 = np.r_[0., b], np.r_[a, L]; X0, Zq = np.meshgrid(x0, zf); X1 = np.meshgrid(x1, zf)[0]; M.quads(rect(X0.ravel(), X1.ravel(), Zq.ravel() + s, Zq.ravel() + s + h), W)
    else:
        for q0, q1 in ((0., a[0]), (b[-1], L)):
            M.quads(rect(np.full(nf, q0), np.full(nf, q1), zf + s, zf + s + h), W)
    if st["kind"] == "ribbon" and lod < 2:                # soffit and sill of the long slot
        M.quads(np.stack([P(np.full(nf, a[0]), zf + s, 0), P(np.full(nf, b[-1]), zf + s, 0), P(np.full(nf, b[-1]), zf + s, -r), P(np.full(nf, a[0]), zf + s, -r)], -2), W)
        M.quads(np.stack([P(np.full(nf, a[0]), zf + s + h, -r), P(np.full(nf, b[-1]), zf + s + h, -r), P(np.full(nf, b[-1]), zf + s + h, 0), P(np.full(nf, a[0]), zf + s + h, 0)], -2), W)
    if st["kind"] == "punch" and lod < 2:                 # reveals
        for u0, u1, za, zb in ((A, A, lo, hi), (B_, B_, hi, lo)):
            M.quads(np.stack([P(u0, za, 0), P(u0, za, -r), P(u0, zb, -r), P(u0, zb, 0)], -2), W)
        M.quads(np.stack([P(A, lo, 0), P(B_, lo, 0), P(B_, lo, -r), P(A, lo, -r)], -2), W); M.quads(np.stack([P(A, hi, -r), P(B_, hi, -r), P(B_, hi, 0), P(A, hi, 0)], -2), W)
        if lod == 0:                                      # projecting stone sill and a sash frame
            e = .08; M.quads(rect(A - e, B_ + e, lo - .14, lo, .07), "trim_stone"); M.quads(np.stack([P(A - e, lo, .07), P(B_ + e, lo, .07), P(B_ + e, lo, -.02), P(A - e, lo, -.02)], -2), "trim_stone")
        k = .055; mid = lo + h * .52
        for u0, u1, za, zb in ((A, A + k, lo, hi), (B_ - k, B_, lo, hi), (A, B_, lo, lo + k), (A, B_, hi - k, hi)) + (((A, B_, mid - .03, mid + .03),) if lod == 0 else ()):
            M.quads(rect(u0, u1, za, zb, -r + .035), "NY_Frame")
    if st["kind"] != "punch" and lod < 3:                 # mullions
        w, d = st.get("fin", (.06, .07)); g = -r if st["kind"] == "ribbon" else 0.; uu = np.r_[a, b[-1]]
        mat = W if w > .2 else "NY_Frame"
        if st["kind"] == "ribbon":
            U, Zq = np.meshgrid(uu, zf + s); U, Zq = U.ravel(), Zq.ravel(); Zt = Zq + h
        else:
            U, Zq, Zt = uu, np.full(len(uu), z0), np.full(len(uu), z1)
        M.quads(rect(U - w / 2, U + w / 2, Zq, Zt, g + d), mat)
        for q in (-1, 1):
            e = [P(U + q * w / 2, Zq, g), P(U + q * w / 2, Zq, g + d), P(U + q * w / 2, Zt, g + d), P(U + q * w / 2, Zt, g)]; M.quads(np.stack(e if q < 0 else e[::-1], -2), mat)
        if st["kind"] == "curtain" and lod < 2:
            M.quads(rect(np.full(nf, 0.), np.full(nf, L), zf + s - .05, zf + s + .02, .05), "NY_Frame")
    # panes and the rooms behind them
    N = len(A); I = np.tile(np.arange(nb), nf); J = np.repeat(np.arange(nf), nb); cell = I // room; ncell = nb // room + 1
    ids = rng.integers(0, 1500, (nf, ncell)); wa, wb = pool(st["use"]); lit = np.ones((nf, ncell), bool)
    lit &= rng.random((nf, ncell)) < st["lit"] * (rng.uniform(.25, 1.35, (nf, 1)) if st["use"] == "office" else 1.)
    if st["use"] == "office":                             # tenants light whole runs of rooms with one lamp colour
        ids = np.where(rng.random((nf, ncell)) < .6, ids[:, :1], ids)
    wa, wb = wa[ids[J, cell]].copy(), wb[ids[J, cell]].copy(); off = ~lit[J, cell]; wa[off, 0] = wa[off, 1] = wb[off, 0] = wb[off, 1] = 99.
    seed = rng.random((nf, ncell)); wa[:, 2] = seed[J, cell]
    px0 = (I % room) * bw + (a[0] - ub[0]); px1 = px0 + (B_ - A); c = np.stack([np.stack([px0, np.full(N, s), J * 1.], -1), np.stack([px1, np.full(N, s), J * 1.], -1), np.stack([px1, np.full(N, s + h), J * 1.], -1), np.stack([px0, np.full(N, s + h), J * 1.], -1)], 1)
    box = np.broadcast_to(np.array([bw * room, f - .25, 5.5 if st["use"] != "office" else 8.]), (N, 4, 3)); rep = lambda v: np.repeat(v[:, None, :], 4, 1)
    M.quads(rect(A, B_, lo, hi, -r if st["kind"] != "curtain" else -.02), "pane", dict(room_p=c.astype("f"), room_b=box.astype("f"), win_a=rep(wa), win_b=rep(wb)))


def cornice(M, p0, p1, z, mat, out=.55, h=.9):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float); L = np.hypot(*(p1 - p0)); t = (p1 - p0) / L; n = np.array([t[1], -t[0]])
    prof = ((0., -h), (out * .25, -h * .8), (out * .35, -h * .4), (out * .9, -h * .3), (out, 0.), (0., .06)); q = lambda p, d, zz: (p[0] + n[0] * d, p[1] + n[1] * d, z + zz)
    a, b = p0 - t * out * .8, p1 + t * out * .8
    M.quads([[q(a, *u), q(b, *u), q(b, *v), q(a, *v)] for u, v in zip(prof, prof[1:])], mat)
    k = int(L / .75)                                      # brackets
    if out > .4:
        u = p0 + np.outer((np.arange(k) + .5) / k * L, t)
        for c in u:
            x, y = c - t * .1, c + t * .1; M.quads([[q(x, out * .75, -h * .75), q(y, out * .75, -h * .75), q(y, out * .75, -h * .3), q(x, out * .75, -h * .3)], [q(x, 0, -h * .75), q(x, out * .75, -h * .75), q(x, out * .75, -h * .3), q(x, 0, -h * .3)], [q(y, out * .75, -h * .75), q(y, 0, -h * .75), q(y, 0, -h * .3), q(y, out * .75, -h * .3)]], mat)
