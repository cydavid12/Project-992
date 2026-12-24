"""Geometry kernel for the aero parts: airfoil lofts, thin curved panels with rolled edges, tubes, bolts."""
import math
import numpy as np
import bpy
from mathutils import Vector, Matrix
from mathutils.geometry import delaunay_2d_cdt


# ---------------------------------------------------------------- mesh / object
def mesh_obj(ctx, name, verts, faces, mats, sharp=40.0, face_mats=None, parent=None, bevel=0.0, weighted=True,
             uv=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(int(i) for i in f) for f in faces])
    me.validate()
    if isinstance(mats, str):
        mats = [mats]
    for m in mats:
        me.materials.append(ctx.mat(m))
    if face_mats is not None and len(face_mats) == len(me.polygons):
        me.polygons.foreach_set("material_index", np.asarray(face_mats, dtype=np.int32))
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(sharp))
    if uv is not None:
        lay = me.uv_layers.new(name="UVMap")
        idx = np.empty(len(me.loops), dtype=np.int32)
        me.loops.foreach_get("vertex_index", idx)
        lay.data.foreach_set("uv", np.asarray(uv, dtype=np.float32)[idx].ravel())
    me.update()
    ob = bpy.data.objects.new(name, me)
    ctx.collection.objects.link(ob)
    ob.parent = parent or ctx.root
    if bevel:
        b = ob.modifiers.new("Bevel", "BEVEL")
        b.width, b.segments, b.limit_method, b.angle_limit = bevel, 3, "ANGLE", math.radians(35)
        b.harden_normals = False
    if weighted:
        w = ob.modifiers.new("WN", "WEIGHTED_NORMAL")
        w.keep_sharp, w.weight = True, 60
    return ob


def join_parts(parts):
    """[(verts, faces, mat_index)] -> verts, faces, face_mats"""
    V, F, M, n = [], [], [], 0
    for v, f, m in parts:
        v = np.asarray(v, float)
        V.append(v)
        F += [tuple(i + n for i in q) for q in f]
        M += list(m) if hasattr(m, "__len__") else [m] * len(f)
        n += len(v)
    return np.vstack(V), F, M


def mirror(part):
    v, f, m = part
    v = np.array(v, float)
    v[:, 0] *= -1
    return v, [tuple(reversed(q)) for q in f], m


# ---------------------------------------------------------------- 2D helpers
def rounded(points, res=0.006, seg=7):
    """Closed polygon [(u, v[, r])] -> dense CCW loop with circular corner fillets."""
    P = [(np.array(p[:2], float), (p[2] if len(p) > 2 else 0.0)) for p in points]
    out, n = [], len(P)
    for i in range(n):
        p, r = P[i]
        a, b = P[i - 1][0], P[(i + 1) % n][0]
        d1, d2 = a - p, b - p
        l1, l2 = np.linalg.norm(d1), np.linalg.norm(d2)
        d1, d2 = d1 / l1, d2 / l2
        cosang = np.clip(d1 @ d2, -1, 1)
        ang = math.acos(cosang)
        if r <= 0 or ang > math.radians(178):
            out.append(p)
            continue
        t = min(r / math.tan(ang / 2), 0.49 * l1, 0.49 * l2)
        r = t * math.tan(ang / 2)
        bis = (d1 + d2) / np.linalg.norm(d1 + d2)
        c = p + bis * (r / math.sin(ang / 2))
        s, e = p + d1 * t - c, p + d2 * t - c
        a0, a1 = math.atan2(s[1], s[0]), math.atan2(e[1], e[0])
        da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        k = max(2, int(math.ceil(abs(da) / (math.pi / 2) * seg)))
        out += [c + r * np.array([math.cos(a0 + da * j / k), math.sin(a0 + da * j / k)]) for j in range(k + 1)]
    return densify(np.array(out), res)


def densify(P, res, closed=True):
    P = np.asarray(P, float)
    out, n = [], len(P)
    for i in range(n if closed else n - 1):
        a, b = P[i], P[(i + 1) % n]
        L = np.linalg.norm(b - a)
        if L < 1e-7:
            continue
        k = max(1, int(round(L / res)))
        out += [a + (b - a) * j / k for j in range(k)]
    if not closed:
        out.append(P[-1])
    out = np.array(out)
    if closed and area(out) < 0:
        out = out[::-1]
    return out


def area(P):
    x, y = P[:, 0], P[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def spline(P, n=60, closed=False):
    """Centripetal Catmull-Rom through points, returns n points (any dimension)."""
    P = np.asarray(P, float)
    Q = np.vstack([P[-1], P, P[0], P[1]]) if closed else np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1) ** 0.5)])
    s = np.linspace(t[1], t[-2], n)
    out = []
    for x in s:
        i = min(max(int(np.searchsorted(t, x, side="right")) - 1, 1), len(Q) - 3)
        p0, p1, p2, p3 = Q[i - 1:i + 3]
        t0, t1, t2, t3 = t[i - 1:i + 3]
        a1 = (t1 - x) / (t1 - t0) * p0 + (x - t0) / (t1 - t0) * p1
        a2 = (t2 - x) / (t2 - t1) * p1 + (x - t1) / (t2 - t1) * p2
        a3 = (t3 - x) / (t3 - t2) * p2 + (x - t2) / (t3 - t2) * p3
        b1 = (t2 - x) / (t2 - t0) * a1 + (x - t0) / (t2 - t0) * a2
        b2 = (t3 - x) / (t3 - t1) * a2 + (x - t1) / (t3 - t1) * a3
        out.append((t2 - x) / (t2 - t1) * b1 + (x - t1) / (t2 - t1) * b2)
    return np.array(out)


def interp(xs, ys):
    """Monotone cubic (PCHIP) scalar interpolant, vectorised, flat extrapolation."""
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    h, d = np.diff(xs), np.diff(ys) / np.diff(xs)
    m = np.zeros(len(xs))
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(xs) - 1):
        if d[i - 1] * d[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])

    def f(x):
        x = np.clip(x, xs[0], xs[-1])
        i = np.clip(np.searchsorted(xs, x, side="right") - 1, 0, len(xs) - 2)
        t = (x - xs[i]) / h[i]
        return ((2 * t**3 - 3 * t**2 + 1) * ys[i] + (t**3 - 2 * t**2 + t) * h[i] * m[i]
                + (-2 * t**3 + 3 * t**2) * ys[i + 1] + (t**3 - t**2) * h[i] * m[i + 1])
    return f


def soften(f, lo, hi, sigma):
    """f low-passed with a Gaussian: takes the small slope steps of an interpolated profile out of the highlights."""
    x = np.linspace(lo, hi, int((hi - lo) / 2e-4) + 1)
    k = np.arange(-int(4 * sigma / 2e-4), int(4 * sigma / 2e-4) + 1) * 2e-4
    g = np.exp(-.5 * (k / sigma)**2)
    n = len(k) // 2
    y = np.convolve(np.pad(np.asarray(f(x), float), n, mode="reflect", reflect_type="odd"), g / g.sum(), "valid")
    return lambda q: np.interp(q, x, y)


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def inset(P, d, sgn=1.0):
    """Miter-offset a closed CCW loop toward its interior by d (sgn=-1 for holes)."""
    e = np.roll(P, -1, 0) - P
    e /= np.maximum(np.linalg.norm(e, axis=1), 1e-12)[:, None]
    n = np.stack([-e[:, 1], e[:, 0]], 1)
    m = n + np.roll(n, 1, 0)
    m /= np.maximum(np.linalg.norm(m, axis=1), 1e-9)[:, None]
    c = np.clip(np.sum(m * n, 1), 0.45, 1)
    Q = P + sgn * d * m / c[:, None]
    if d > 1e-3:
        # where the offset runs into itself (thin tips), slide points onto the line between their valid neighbours
        ok = (seg_dist(P, Q) > 0.90 * d) & (inside(P, Q) == (sgn > 0))
        if ok.sum() > 8 and not ok.all():
            i = np.arange(len(P))
            g = i[ok]
            for k in (0, 1):
                Q[~ok, k] = np.interp(i[~ok], np.concatenate([[g[-1] - len(P)], g, [g[0] + len(P)]]),
                                      np.concatenate([[Q[g[-1], k]], Q[g, k], [Q[g[0], k]]]))
    return Q


def inside(P, Q):
    x, y = Q[:, 0], Q[:, 1]
    r = np.zeros(len(Q), bool)
    a, b = P, np.roll(P, -1, 0)
    for (x0, y0), (x1, y1) in zip(a, b):
        c = (y0 > y) != (y1 > y)
        if c.any():
            r[c] ^= x[c] < (x1 - x0) * (y[c] - y0) / (y1 - y0) + x0
    return r


def seg_dist(P, Q):
    a, b = P, np.roll(P, -1, 0)
    d = np.full(len(Q), 1e9)
    for p, q in zip(a, b):
        e = q - p
        t = np.clip(((Q - p) @ e) / max(e @ e, 1e-14), 0, 1)
        d = np.minimum(d, np.linalg.norm(Q - p - t[:, None] * e, axis=1))
    return d


# ---------------------------------------------------------------- panels
def round_rim(r, t, seg=4):
    """(inset, height) rim samples from front face over the edge to the back face; full or partial round."""
    r = min(r, t / 2)
    f = [(r * (1 - math.sin(a)), t / 2 - r + r * math.cos(a)) for a in np.linspace(0, math.pi / 2, seg + 1)]
    b = [(i, -h) for i, h in reversed(f)]
    if abs(f[-1][1] - b[0][1]) < 1e-6:
        b = b[1:]
    return f + b


def panel(outline, fmap, t=0.004, r=None, holes=(), grid=0.02, rim=None, side=0.0, mats=(0, 0, 0), hole_rim=None, nfun=None):
    """Thin shell over a 2-D region mapped to 3-D by fmap(U)->(n,3).

    outline/holes: dense closed loops. rim: [(inset, offset along normal)] front to back.
    side: 0 centred, -1 front face lies on the surface, +1 back face lies on it.
    mats: material index of (front, rim, back). nfun(U, N): optional edit of the offset directions. Returns (verts, faces, face_mats)."""
    r = t / 2 if r is None else r
    rim = rim or round_rim(r, t)
    hrim = hole_rim or rim
    loops = [(np.asarray(outline, float), 1.0, rim)] + [(np.asarray(h, float), -1.0, hrim) for h in holes]
    U, H, bands, fc, bc = [], [], [], [], []
    n = 0
    sup = 0.0016
    for P, s, rm in loops:
        rows = [(rm[0][0] + sup, rm[0][1])] + list(rm) + [(rm[-1][0] + sup, rm[-1][1])]
        ids = []
        for ins, h in rows:
            U.append(inset(P, ins, s))
            H.append(np.full(len(P), h))
            ids.append(np.arange(n, n + len(P)))
            n += len(P)
        bands.append((ids, s))
        fc.append((U[-len(rows)], ids[0]))
        bc.append((U[-1], ids[-1]))
    faces, fm = [], []
    for ids, s in bands:
        for k in range(len(ids) - 1):
            a, b = ids[k], ids[k + 1]
            a2, b2 = np.roll(a, -1), np.roll(b, -1)
            for q in zip(a, b, b2, a2):
                faces.append(q if s > 0 else q[::-1])
                fm.append(mats[0] if k == 0 else mats[2] if k == len(ids) - 2 else mats[1])
    lo, hi = np.min(outline, 0), np.max(outline, 0)
    gu, gv = (grid, grid) if np.isscalar(grid) else grid
    nu, nv = max(2, int((hi[0] - lo[0]) / gu)), max(2, int((hi[1] - lo[1]) / gv))
    xs, ys = np.linspace(lo[0], hi[0], nu + 1), np.linspace(lo[1], hi[1], nv + 1)
    G = np.stack(np.meshgrid(xs, ys), -1).reshape(-1, 2)
    for caps, hh, front in ((fc, rim[0][1], True), (bc, rim[-1][1], False)):
        g = G[inside(caps[0][0], G)]
        for P, _ in caps[1:]:
            g = g[~inside(P, g)]
        for P, _ in caps:
            g = g[seg_dist(P, g) > 0.45 * min(gu, gv)]
        pts, idx, edges, polys = [], [], [], []
        for k, (P, ids) in enumerate(caps):
            o = len(pts)
            pts += list(P)
            idx += list(ids)
            m = len(P)
            edges += [(o + i, o + (i + 1) % m) for i in range(m)]
        base = n
        idx += list(range(n, n + len(g)))
        n += len(g)
        pts += list(g)
        U.append(g.reshape(-1, 2))
        H.append(np.full(len(g), hh))
        vo, _, fo, ov, _, _ = delaunay_2d_cdt([Vector(p) for p in pts], edges, [], 0, 1e-7)
        vo = np.array([tuple(v) for v in vo])
        T = np.array([f for f in fo if len(f) == 3])
        c = vo[T].mean(1)
        keep = inside(caps[0][0], c)
        for P, _ in caps[1:]:
            keep &= ~inside(P, c)
        for tri in T[keep]:
            try:
                q = [idx[ov[i][0]] for i in tri]
            except IndexError:
                continue
            a = vo[tri]
            ccw = (a[1, 0] - a[0, 0]) * (a[2, 1] - a[0, 1]) - (a[2, 0] - a[0, 0]) * (a[1, 1] - a[0, 1]) > 0
            if ccw != front:
                q = q[::-1]
            faces.append(tuple(q))
            fm.append(mats[0] if front else mats[2])
    U, H = np.vstack(U), np.concatenate(H) + side * t / 2
    e = 4e-4
    X = fmap(U)
    du = fmap(U + [e, 0]) - fmap(U - [e, 0])
    dv = fmap(U + [0, e]) - fmap(U - [0, e])
    N = np.cross(du, dv)
    N /= np.maximum(np.linalg.norm(N, axis=1), 1e-15)[:, None]
    if nfun is not None:
        N = nfun(U, N)
    return X + N * H[:, None], faces, fm


def solid(outline, fmap, rim, holes=(), hole_rim=None, grid=0.02, mats=(0, 0, 0)):
    return panel(outline, fmap, t=1.0, rim=rim, holes=holes, hole_rim=hole_rim, grid=grid, mats=mats)


# ---------------------------------------------------------------- lofts, tubes, fasteners
def loft(sections, closed_u=True, cap=True, flip=False):
    S = np.asarray(sections, float)
    m, k = S.shape[:2]
    F = []
    for i in range(m - 1):
        for j in range(k if closed_u else k - 1):
            j2 = (j + 1) % k
            q = (i * k + j, i * k + j2, (i + 1) * k + j2, (i + 1) * k + j)
            F.append(q[::-1] if flip else q)
    if cap and closed_u:
        a, b = tuple(range(k)), tuple(range((m - 1) * k, m * k))
        F += [a if flip else a[::-1], b[::-1] if flip else b]
    return S.reshape(-1, 3), F


def airfoil(chord, thick, camber, n=40, te=0.0016, nose=1.0, p=0.42):
    """Closed section, LE at 0, +s aft, camber>0 means belly down (downforce). (s, h)."""
    b = (1 - np.cos(np.linspace(0, math.pi, n))) / 2
    yt = 5 * thick * (0.2969 * nose * np.sqrt(b) - 0.1260 * b - 0.3516 * b**2 + 0.2843 * b**3 - 0.1036 * b**4)
    yt = np.maximum(yt, 0) + te / 2 / chord * b
    yc = np.where(b < p, camber / p**2 * (2 * p * b - b**2), camber / (1 - p)**2 * (1 - 2 * p + 2 * p * b - b**2))
    s = b * chord
    yt, yc = yt * chord, yc * chord
    top = np.stack([s, -yc + yt], 1)
    bot = np.stack([s, -yc - yt], 1)
    # round the trailing edge with one extra point
    end = np.array([[chord + te * 0.35, float(-yc[-1])]])
    return np.vstack([top[::-1], bot[1:], end])


def ring(c, axis, r, n=32, up=None):
    a = Vector(axis).normalized()
    u = a.cross(Vector(up or ((0, 0, 1) if abs(a.z) < 0.9 else (1, 0, 0)))).normalized()
    w = a.cross(u)
    return np.array([Vector(c) + r * (math.cos(t) * u + math.sin(t) * w)
                     for t in np.linspace(0, 2 * math.pi, n, endpoint=False)])


def lathe(c, axis, prof, n=32):
    """prof [(distance along axis, radius)]; capped."""
    a = Vector(axis).normalized()
    return loft([ring(Vector(c) + a * d, a, max(r, 1e-5), n) for d, r in prof], flip=False)


def tube(path, r, n=16):
    P = [Vector(p) for p in path]
    R = r if hasattr(r, "__len__") else [r] * len(P)
    S, up = [], None
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        if up is None:
            up = d.orthogonal().normalized()
        up = (up - d * up.dot(d)).normalized()
        w = d.cross(up)
        S.append([p + R[i] * (math.cos(t) * up + math.sin(t) * w)
                  for t in np.linspace(0, 2 * math.pi, n, endpoint=False)])
    return loft(np.array([[tuple(q) for q in s] for s in S]))


def bolt(c, axis, r=0.006, h=0.003, socket=0.55, n=28):
    """Button-head screw with a hex/torx-like recessed socket, facing +axis."""
    k = r * socket
    prof = [(-0.001, r * 1.0), (h * 0.35, r * 1.0), (h * 0.7, r * 0.93), (h * 0.95, r * 0.78), (h, r * 0.66),
            (h, k), (h * 0.1, k * 0.96)]
    V, F = lathe(c, axis, prof, n)
    a = Vector(axis).normalized()
    # squash socket ring to a hexagon
    q = math.cos(math.pi / 6)
    for row in (5, 6):
        for j in range(n):
            ang = (2 * math.pi * j / n) % (math.pi / 3) - math.pi / 6
            i = row * n + j
            ctr = Vector(c) + a * (Vector(V[i]) - Vector(c)).dot(a)
            V[i] = ctr + (Vector(V[i]) - ctr) * (q / math.cos(ang)) * 1.05
    return V, F


def empty(ctx, name, loc, parent=None, size=0.05):
    o = bpy.data.objects.new(name, None)
    o.empty_display_size = size
    o.location = loc
    ctx.collection.objects.link(o)
    o.parent = parent or ctx.root
    return o


def reparent(ob, parent_empty):
    """Vertices are authored in car space; move the mesh into the empty's local space (empty is unrotated)."""
    ob.data.transform(Matrix.Translation(-Vector(parent_empty.location)))
    ob.parent = parent_empty
    return ob


# ---------------------------------------------------------------- body contact
class Skin:
    """Ray access to the body shell when it exists, so parts sit on the real surface instead of the default reading."""

    def __init__(self, ctx, prefix="P992_Body"):
        from mathutils.bvhtree import BVHTree
        V, F, n = [], [], 0
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        for o in list(ctx.collection.objects):
            if o.type != "MESH" or not o.name.startswith(prefix):
                continue
            e = o.evaluated_get(dg)
            me = e.to_mesh()
            mw = o.matrix_world
            V += [mw @ v.co for v in me.vertices]
            F += [tuple(i + n for i in p.vertices) for p in me.polygons]
            n = len(V)
            e.to_mesh_clear()
        self.tree = BVHTree.FromPolygons(V, F) if F else None

    def hit(self, origin, direction, default, tol=0.03, axis=None):
        """Point hit along the ray; the default is kept when nothing plausible is found."""
        if self.tree is None:
            return default
        p, _, _, _ = self.tree.ray_cast(Vector(origin), Vector(direction).normalized(), 2.0)
        if p is None or (Vector(default) - p).length > tol:
            return default
        return tuple(p)


def grid_patch(fn, us, vs):
    """Open quad grid from fn(u, v) -> xyz."""
    P = np.array([[fn(u, v) for v in vs] for u in us], float)
    return loft(P, closed_u=False, cap=False)


def ring_wall(rows, flip=False):
    """Closed-loop wall through successive 3-D rings, uncapped."""
    return loft(np.asarray(rows), closed_u=True, cap=False, flip=flip)


def honeycomb(fmap, bounds, clip, pitch, wire, depth):
    """Hexagonal mesh over bounds (u0, v0, u1, v1) with cells whose centres satisfy clip(P)."""
    R = pitch / math.sqrt(3)
    u0, v0, u1, v1 = bounds
    C = []
    for j in range(int((v1 - v0) / (1.5 * R)) + 1):
        for i in range(int((u1 - u0) / pitch) + 1):
            C.append((u0 + (i + 0.5 * (j % 2)) * pitch, v0 + j * 1.5 * R))
    C = np.array(C)
    C = C[clip(C)]
    ang = np.radians(30 + 60 * np.arange(6))
    H = np.stack([np.cos(ang), np.sin(ang)], 1)
    k = 1 - wire / pitch
    U = np.vstack([np.concatenate([c + H * R, c + H * R * k, c + H * R * k]) for c in C])
    X = fmap(U)
    n = len(C)
    off = np.tile(np.repeat([0, 0, 1], 6), n)
    X = X + off[:, None] * np.asarray(depth)
    F = []
    for c in range(n):
        b = c * 18
        for a in range(6):
            a2 = (a + 1) % 6
            F.append((b + a, b + a2, b + 6 + a2, b + 6 + a))
            F.append((b + 6 + a, b + 6 + a2, b + 12 + a2, b + 12 + a))
    return X, F
