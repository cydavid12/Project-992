"""Vectorised plant geometry kernel (numpy only): branch growth, tubes, stamped leaves, blades, snow pads."""
import math
import numpy as np

Z = np.array([0.0, 0.0, 1.0])
TAU = 2 * math.pi
GOLDEN = math.radians(137.508)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def side_up(t):
    """Horizontal side vector and the 'up' normal to each tangent; stable fallback for vertical tangents."""
    s = np.cross(t, Z)
    n = np.linalg.norm(s, axis=-1, keepdims=True)
    s = np.where(n > 0.05, s / np.maximum(n, 1e-9), unit(np.cross(t, np.array([0.0, 1.0, 0.0]))))
    return s, np.cross(s, t)


class Mesh:
    """Append-only mesh. Faces are quads or triangles with corner UVs; wind = (sway metres, phase 0..1, flutter metres)."""

    def __init__(self):
        self.v, self.tone, self.wind, self.f, self.n, self.mats = [], [], [], [], 0, []

    def slot(self, name):
        if name not in self.mats:
            self.mats.append(name)
        return self.mats.index(name)

    def add(self, v, faces, uv, mat, tone=0.5, wind=None, smooth=True):
        v = np.asarray(v, np.float32).reshape(-1, 3)
        if not len(v) or not len(faces):
            return
        self.v.append(v)
        self.tone.append(np.broadcast_to(np.asarray(tone, np.float32), (len(v),)))
        self.wind.append(np.zeros((len(v), 3), np.float32) if wind is None else np.asarray(wind, np.float32).reshape(-1, 3))
        self.f.append((np.asarray(faces, np.int32) + self.n, np.asarray(uv, np.float32), self.slot(mat), smooth))
        self.n += len(v)

    def arrays(self):
        v = np.concatenate(self.v)
        loops, uvs, sizes, mats, smooth = [], [], [], [], []
        for f, uv, m, sm in self.f:
            loops.append(f.ravel())
            uvs.append(uv.reshape(-1, 2))
            sizes.append(np.full(len(f), f.shape[1], np.int32))
            mats.append(np.full(len(f), m, np.int32))
            smooth.append(np.full(len(f), sm, bool))
        return dict(v=v, tone=np.concatenate(self.tone), wind=np.concatenate(self.wind), loops=np.concatenate(loops),
                    uv=np.concatenate(uvs), sizes=np.concatenate(sizes), mat=np.concatenate(mats), smooth=np.concatenate(smooth), slots=list(self.mats))

    def tris(self):
        return sum(len(f) * (f.shape[1] - 2) for f, *_ in self.f)


class Branches:
    """B polylines of K points: pts (B,K,3), rad (B,K), sway (B,K), phase (B,), length (B,), parent (B,), t (attach fraction)."""

    def __init__(self, pts, rad, sway, phase, length, parent, t):
        self.pts, self.rad, self.sway, self.phase, self.length, self.parent, self.t = pts, rad, sway, phase, length, parent, t

    def __len__(self):
        return len(self.pts)

    def take(self, m):
        return Branches(*(getattr(self, k)[m] for k in ("pts", "rad", "sway", "phase", "length", "parent", "t")))

    def at(self, i, t):
        """Position, tangent, radius, sway at fraction t of branch i."""
        K = self.pts.shape[1]
        q = np.clip(t, 0, 1) * (K - 1)
        k = np.minimum(q.astype(int), K - 2)
        f = q - k
        a, b = self.pts[i, k], self.pts[i, k + 1]
        lerp = lambda A: A[i, k] * (1 - f) + A[i, k + 1] * f
        return a + (b - a) * f[:, None], unit(b - a), lerp(self.rad), lerp(self.sway)


def shoot(rng, start, direction, length, r0, r1, K, wiggle=0.1, tropism=0.0, sway0=0.0, stiff=0.012, phase=None, parent=None, t=None,
          taper=1.0, flat=0.0, smooth_wiggle=0.5):
    """Grow B branches. tropism > 0 bends toward the sky over the branch length, < 0 droops. flat damps vertical motion."""
    B = len(start)
    b = lambda a: np.broadcast_to(np.asarray(a, float), (B,)).copy()
    length, r0, r1, trop, sway0 = b(length), b(r0), b(r1), b(tropism), b(sway0)
    pts = np.empty((B, K, 3))
    pts[:, 0] = start
    d, w = unit(np.asarray(direction, float)), rng.normal(0, 1, (B, 3))
    h = length / (K - 1)
    for k in range(1, K):
        # Correlated noise gives sweeping bends instead of zigzag.
        w = smooth_wiggle * w + math.sqrt(1 - smooth_wiggle ** 2) * rng.normal(0, 1, (B, 3))
        step = wiggle * w / math.sqrt(K / 6)
        step[:, 2] *= 1 - flat
        d = unit(d + step + trop[:, None] * Z / (K - 1))
        pts[:, k] = pts[:, k - 1] + d * h[:, None]
    s = np.linspace(0, 1, K)[None]
    rad = r1[:, None] + (r0 - r1)[:, None] * (1 - s) ** taper
    sway = sway0[:, None] + stiff * length[:, None] ** 1.35 * s ** 2
    return Branches(pts, rad, sway, rng.random(B) if phase is None else phase, length,
                    np.zeros(B, int) if parent is None else parent, np.zeros(B) if t is None else t)


def spawn(rng, par, counts, t0, t1, angle, length_fn, radius_ratio, K, mode="spiral", jitter=0.35, r_tip=0.0015, whorl=0,
          t_pow=1.0, r_len=0.012, inherit_phase=True, **grow):
    """Child branches. counts per parent; angle=(at t0, at t1) radians; length_fn(parent idx, normalised t) -> metres."""
    counts = np.asarray(counts, int)
    i = np.repeat(np.arange(len(par)), counts)
    if not len(i):
        return None
    first = np.repeat(np.cumsum(counts) - counts, counts)
    order = np.arange(len(i)) - first
    n = counts[i]
    if whorl:
        q = (np.floor(order / whorl) + 0.5 + rng.normal(0, 0.07, len(i))) / np.maximum(np.ceil(n / whorl), 1)
        az = TAU * order / whorl + np.floor(order / whorl) * GOLDEN + rng.normal(0, jitter, len(i))
    else:
        q = (order + rng.random(len(i))) / n
        az = GOLDEN * order + rng.random(len(par))[i] * TAU + rng.normal(0, jitter, len(i))
    q = np.clip(q, 0, 1) ** t_pow
    t = t0 + (t1 - t0) * q
    pos, tan, prad, psway = par.at(i, t)
    side, up = side_up(tan)
    if mode == "planar":
        az = np.pi * (order % 2) + rng.normal(0, jitter, len(i))
    ang = angle[0] + (angle[1] - angle[0]) * q + rng.normal(0, 0.10, len(i))
    perp = np.cos(az)[:, None] * side + np.sin(az)[:, None] * up
    d = np.cos(ang)[:, None] * tan + np.sin(ang)[:, None] * perp
    L = np.maximum(length_fn(i, q) * rng.uniform(0.78, 1.18, len(i)), 0.01)
    r0 = np.minimum(prad * radius_ratio, r_len * L ** 1.1 + r_tip)
    phase = par.phase[i] if inherit_phase else rng.random(len(i))
    return shoot(rng, pos, d, L, r0, np.minimum(r_tip, r0 * 0.6), K, sway0=psway, phase=phase, parent=i, t=q, **grow)


def tubes(mesh, br, sides, mat, tone=0.5, collar=0.0, flare=None, rough=None, uv_scale=1.0):
    """Skin branches. collar swells the base into the parent; flare(angle, height) scales the trunk radius."""
    B, K = br.pts.shape[:2]
    p = br.pts
    tan = unit(np.gradient(p, axis=1))
    side, _ = side_up(tan[:, 0])
    fr = np.empty((B, K, 3))
    for k in range(K):      # transport the frame so tubes never twist
        side = unit(side - (side * tan[:, k]).sum(1, keepdims=True) * tan[:, k])
        fr[:, k] = side
    bi = np.cross(tan, fr)
    a = np.arange(sides) / sides * TAU
    r = br.rad.copy()
    if collar:
        s = np.linspace(0, 1, K)[None] * br.length[:, None]
        r = r * (1 + collar * np.exp(-s / np.maximum(3.0 * br.rad[:, :1], 1e-6)))
    R = np.repeat(r[:, :, None], sides, 2)
    if flare is not None:
        R = R * flare(a[None, None, :], p[:, :, 2][:, :, None])
    if rough is not None:
        R = R * rough(a[None, None, :], p[:, :, 2][:, :, None])
    v = p[:, :, None] + R[..., None] * (np.cos(a)[:, None] * fr[:, :, None] + np.sin(a)[:, None] * bi[:, :, None])
    b, k, j = np.meshgrid(np.arange(B), np.arange(K - 1), np.arange(sides), indexing="ij")
    j2 = (j + 1) % sides
    idx = lambda kk, jj: b * K * sides + kk * sides + jj
    f = np.stack([idx(k, j), idx(k, j2), idx(k + 1, j2), idx(k + 1, j)], -1).reshape(-1, 4)
    circ = (TAU * br.rad.mean(1))[:, None, None]
    seg = np.concatenate([np.zeros((B, 1)), np.cumsum(np.linalg.norm(np.diff(p, axis=1), axis=2), 1)], 1)
    off = (np.arange(B) * 0.6180339 % 1.0)[:, None, None]       # break up bark repeats between branches
    u0, u1 = circ * j / sides + off, circ * (j + 1) / sides + off
    vv0, vv1 = seg[b, k] + off, seg[b, k + 1] + off
    uv = np.stack([np.stack([u0, vv0], -1), np.stack([u1, vv0], -1), np.stack([u1, vv1], -1), np.stack([u0, vv1], -1)], -2).reshape(-1, 4, 2) * uv_scale
    wind = np.zeros((B, K, sides, 3))
    wind[..., 0] = br.sway[:, :, None]
    wind[..., 1] = br.phase[:, None, None]
    tn = np.broadcast_to(np.asarray(tone, float), (B,))
    mesh.add(v.reshape(-1, 3), f, uv, mat, np.repeat(tn, K * sides), wind.reshape(-1, 3))
    # Close every tip so cut ends never show a hole.
    tip = np.arange(B)[:, None] * K * sides + (K - 1) * sides + np.arange(sides)[None]
    cap = np.stack([np.repeat(tip[:, :1], sides - 2, 1), tip[:, 1:-1], tip[:, 2:]], -1).reshape(-1, 3)
    if len(cap):
        base = mesh.n - B * K * sides
        # Cap faces reuse the tube's vertices.
        mesh.f.append((cap.astype(np.int32) + base, np.zeros((len(cap), 3, 2), np.float32), mesh.slot(mat), True))


# ---------------------------------------------------------------- leaf templates: x across, y along, z = upper face

class Leaf:
    def __init__(self, v, f, uv=None):
        self.v = np.asarray(v, float)
        self.f = np.asarray(f, int)
        uv = self.v[:, :2] if uv is None else np.asarray(uv, float)
        self.uv = uv[self.f]


def leaf_blade(aspect=0.55, rows=2, fold=0.35, curl=0.25, widest=0.42, tip=1.0):
    """Ovate leaf of unit length folded along the midrib."""
    ys = np.linspace(0, 1, rows + 2)[1:-1]
    w = 0.5 * aspect * np.where(ys < widest, np.sin(ys / widest * np.pi / 2) ** 0.7, np.cos((ys - widest) / (1 - widest) * np.pi / 2) ** tip)
    v = [[0, 0, 0]]
    for y, ww in zip(ys, w):
        z = -curl * y * y
        v += [[-ww, y, z + fold * ww], [0, y, z], [ww, y, z + fold * ww]]
    v.append([0, 1, -curl])
    f = [[0, 2, 1], [0, 3, 2]]
    for k in range(rows - 1):
        a, b = 1 + 3 * k, 4 + 3 * k
        f += [[a, a + 1, b + 1], [a, b + 1, b], [a + 1, a + 2, b + 2], [a + 1, b + 2, b + 1]]
    a, n = 1 + 3 * (rows - 1), len(v) - 1
    f += [[a, a + 1, n], [a + 1, a + 2, n]]
    return Leaf(v, f)


def leaf_card(aspect=0.62, fold=0.3, curl=0.15):
    """Two-triangle leaf for distant levels."""
    w = aspect / 2
    return Leaf([[0, 0, 0], [-w, 0.45, fold * w], [w, 0.45, fold * w], [0, 1, -curl]], [[0, 3, 1], [0, 2, 3]])


def leaf_star(lobes, notch=0.45, stem=0.18, spread=math.radians(250), curl=0.12, sharp=0.8):
    """Palmate leaf (maple, plane): fan from the petiole joint with one point per lobe."""
    a = np.linspace(-spread / 2, spread / 2, lobes)
    L = (1 - stem) * (0.55 + 0.45 * np.cos(a * 0.62)) ** sharp
    v = [[0, stem, 0]]
    for k in range(lobes):
        v.append([math.sin(a[k]) * L[k], stem + math.cos(a[k]) * L[k], -curl * L[k] ** 2])
        if k < lobes - 1:
            m, r = (a[k] + a[k + 1]) / 2, notch * (L[k] + L[k + 1]) / 2
            v.append([math.sin(m) * r, stem + math.cos(m) * r, 0.03])
    n = len(v)
    f = [[0, k + 1, k] for k in range(1, n - 1)]
    v += [[-0.012, 0, 0], [0.012, 0, 0]]
    f.append([n, n + 1, 0])
    return Leaf(v, f)


def leaf_fan(rays=7, stem=0.38, spread=math.radians(135), cleft=0.4):
    """Ginkgo fan with a central cleft and a wavy rim."""
    a = np.linspace(-spread / 2, spread / 2, rays)
    v = [[0, stem, 0]]
    for k, t in enumerate(a):
        r = (1 - stem) * (1 - (cleft if k == rays // 2 else 0)) * (1 - 0.12 * abs(t))
        v.append([math.sin(t) * r, stem + math.cos(t) * r, 0.05 * (-1) ** k])
    f = [[0, k + 1, k] for k in range(1, rays)]
    v += [[-0.012, 0, 0], [0.012, 0, 0]]
    f.append([rays + 1, rays + 2, 0])
    return Leaf(v, f)


def leaf_pinnate(pairs=8, aspect=0.3, leaflet=0.2):
    """Compound leaf (honey locust): paired leaflets on a thin rachis."""
    v, f = [[-0.006, 0, 0], [0.006, 0, 0], [0, 1, -0.12]], [[0, 1, 2]]
    for k in range(pairs):
        y = 0.18 + 0.8 * k / (pairs - 1)
        L = leaflet * math.sin(math.pi * (0.25 + 0.6 * k / (pairs - 1)))
        for s in (-1, 1):
            n = len(v)
            tx, ty = s * L * 0.94, L * 0.34
            wx, wy = -ty * aspect * 0.55, tx * aspect * 0.55
            z = -0.12 * y * y
            mid = (tx * 0.5, y + ty * 0.5)
            v += [[0, y, z], [mid[0] + wx, mid[1] + wy, z + 0.01], [mid[0] - wx, mid[1] - wy, z + 0.01], [tx, y + ty, z - 0.03]]
            f += [[n, n + 2, n + 3], [n, n + 3, n + 1]] if s > 0 else [[n, n + 3, n + 2], [n, n + 1, n + 3]]
    return Leaf(v, f)


def flower(petals=5, cup=0.35, width=0.62, notch=0.0):
    """Open blossom centred on the origin facing +Z, radius 0.5."""
    v, f = [[0, 0, 0]], []
    for k in range(petals):
        a = TAU * k / petals
        c, s = math.cos(a), math.sin(a)
        w, n = width * 0.36, len(v)
        for x, y, z in ((-w, 0.30, cup * 0.16), (w, 0.30, cup * 0.16), (w * 0.62, 0.49, cup * 0.34), (-w * 0.62, 0.49, cup * 0.34)):
            v.append([c * x - s * y, s * x + c * y, z])
        f += [[0, n + 1, n], [n, n + 1, n + 2], [n, n + 2, n + 3]]
    return Leaf(v, f)


def bract():
    """Bougainvillea: three papery bracts around small tubes, unit size, facing +Y."""
    base = leaf_blade(0.82, 2, 0.5, -0.12, 0.45)
    v, f = [], []
    for k in range(3):
        a = TAU * k / 3
        p = base.v.copy()
        tilt = 0.62
        y, z = p[:, 1] * math.cos(tilt) - p[:, 2] * math.sin(tilt), p[:, 1] * math.sin(tilt) + p[:, 2] * math.cos(tilt)
        q = np.stack([p[:, 0], z, -y], 1)       # petals radiate about the +Y axis
        c, s = math.cos(a), math.sin(a)
        q = np.stack([c * q[:, 0] - s * q[:, 2], q[:, 1], s * q[:, 0] + c * q[:, 2]], 1)
        f += (base.f + len(v)).tolist()
        v += q.tolist()
    return Leaf(v, f)


def needles(rng, n, length=0.13, width=0.03, forward=1.0, spread=1.0, axis=True, tuft=False):
    """Shoot of unit length with n single-triangle needles; spread < 1 flattens it into a spray."""
    v, f = [], []
    if axis:
        w = 0.022
        v += [[-w, 0, 0], [w, 0, 0], [0, 1, 0], [0, 0, -w], [0, 0, w]]
        f += [[0, 1, 2], [3, 4, 2]]
    for k in range(n):
        y = rng.random() * 0.12 if tuft else (k + rng.random()) / n * 0.97
        a = GOLDEN * k + rng.normal(0, 0.3)
        ca, sa = math.cos(a), math.sin(a) * spread
        fw = forward * (rng.uniform(0.2, 2.2) if tuft else rng.uniform(0.75, 1.3) * (0.7 + 0.8 * y))
        d = np.array([ca, fw, sa])
        d /= np.linalg.norm(d)
        o = np.cross(d, rng.normal(0, 1, 3))
        o *= width / 2 / max(np.linalg.norm(o), 1e-6)
        L = length * rng.uniform(0.8, 1.15) * (1 if tuft else 1 - 0.35 * y)
        b = np.array([0, y, 0])
        m = len(v)
        v += [b - o, b + o, b + d * L]
        f.append([m, m + 1, m + 2])
    return Leaf(v, f)


def ellipsoid(rx=0.5, ry=0.5, rz=0.5, seg=8, rings=5, nipple=0.0):
    """Fruit hanging from the origin along -Z."""
    v = [[0, 0, 0]]
    for k in range(1, rings):
        a = math.pi * k / rings
        for j in range(seg):
            b = TAU * j / seg
            v.append([rx * math.sin(a) * math.cos(b), ry * math.sin(a) * math.sin(b), rz * (math.cos(a) - 1)])
    v.append([0, 0, -2 * rz - nipple])
    f = [[0, 1 + j, 1 + (j + 1) % seg] for j in range(seg)]
    for k in range(rings - 2):
        for j in range(seg):
            a, b = 1 + k * seg + j, 1 + k * seg + (j + 1) % seg
            f += [[a, a + seg, b + seg], [a, b + seg, b]]
    a = 1 + (rings - 2) * seg
    f += [[a + j, len(v) - 1, a + (j + 1) % seg] for j in range(seg)]
    return Leaf(v, f)


def frames(axis, normal_hint):
    """Rotation matrices with columns (x across, y along axis, z near the hint)."""
    y = unit(axis)
    x = unit(np.cross(y, normal_hint))
    return np.stack([x, y, np.cross(x, y)], -1)


def stamp(mesh, leaf, pos, R, size, mat, tone, sway=0.0, phase=0.0, flutter=0.12, smooth=False, chunk=60000):
    """Bake a template at N poses. tone also seeds the flutter phase in the wind modifier."""
    N = len(pos)
    if not N:
        return
    b = lambda a: np.broadcast_to(np.asarray(a, float), (N,))
    size, tone, sway, phase, flutter = b(size), b(tone), b(sway), b(phase), b(flutter)
    m = len(leaf.v)
    reach = np.clip(np.linalg.norm(leaf.v, axis=1), 0, 1.2)
    for a in range(0, N, chunk):
        s = slice(a, min(N, a + chunk))
        n = s.stop - a
        v = np.einsum("nij,mj->nmi", R[s], leaf.v) * size[s, None, None] + pos[s, None, :]
        f = (leaf.f[None] + (np.arange(n) * m)[:, None, None]).reshape(-1, 3)
        w = np.empty((n, m, 3))
        w[..., 0], w[..., 1] = sway[s, None], phase[s, None]
        w[..., 2] = flutter[s, None] * size[s, None] * reach[None]
        mesh.add(v.reshape(-1, 3), f, np.broadcast_to(leaf.uv[None], (n,) + leaf.uv.shape).reshape(-1, 3, 2), mat,
                 np.repeat(tone[s], m), w.reshape(-1, 3), smooth)


def blades(mesh, rng, base, direction, length, width, droop, K, mat, tone, flutter=0.10, phase=None, fold=0.25, widest=0.25):
    """Grass blades: V-folded ribbons that arc under their own weight. droop = total bend toward the ground (radians-like)."""
    B = len(base)
    b = lambda a: np.broadcast_to(np.asarray(a, float), (B,)).copy()
    length, width, droop, tone = b(length), b(width), b(droop), b(tone)
    d = unit(np.asarray(direction, float))
    out = unit(d * [1, 1, 0] + rng.normal(0, 1e-3, (B, 3)) * [1, 1, 0])
    side = np.cross(out, Z)
    p = np.asarray(base, float).copy()
    ang = np.arctan2(d[:, 2], np.linalg.norm(d[:, :2], axis=1))
    s = np.linspace(0, 1, K + 1)
    V = np.empty((B, K, 3, 3))
    for k in range(K):
        w = width * (np.interp(s[k], [0, widest, 1], [0.6, 1, 0.0]) ** 0.8) / 2
        c = np.cos(ang)[:, None] * out + np.sin(ang)[:, None] * Z
        nrm = np.cross(side, c)
        V[:, k, 0] = p - side * w[:, None] + nrm * (w * fold)[:, None]
        V[:, k, 1] = p
        V[:, k, 2] = p + side * w[:, None] + nrm * (w * fold)[:, None]
        p = p + c * (length / K)[:, None]
        ang = np.maximum(ang - droop * (s[k + 1] ** 1.3 - s[k] ** 1.3 + 0.3 / K), -1.45)
    m = 3 * K + 1
    v = np.concatenate([V.reshape(B, -1, 3), p[:, None]], 1)
    f = []
    for k in range(K - 1):
        a = 3 * k
        f += [[a, a + 1, a + 4], [a, a + 4, a + 3], [a + 1, a + 2, a + 5], [a + 1, a + 5, a + 4]]
    a = 3 * (K - 1)
    f += [[a, a + 1, m - 1], [a + 1, a + 2, m - 1]]
    f = np.array(f)
    vs = np.r_[np.repeat(s[:-1], 3), 1.0]
    us = np.r_[np.tile([0, 0.5, 1.0], K), 0.5]
    uv = np.stack([us, vs], 1)[f]
    w = np.zeros((B, m, 3))
    w[..., 1] = (rng.random(B) if phase is None else phase)[:, None]
    w[..., 0] = flutter * length[:, None] * vs[None] ** 2
    mesh.add(v.reshape(-1, 3), (f[None] + (np.arange(B) * m)[:, None, None]).reshape(-1, 3),
             np.broadcast_to(uv[None], (B,) + uv.shape).reshape(-1, 3, 2), mat, np.repeat(tone, m), w.reshape(-1, 3))
    return p        # tips


def snow_pads(mesh, rng, br, width, height, mat="Snow", t0=0.12, K=9):
    """Lumpy snow resting on the upper side of branches; steep parts shed it."""
    B = len(br)
    if not B:
        return
    width, height = (np.broadcast_to(np.asarray(a, float), (B,)) for a in (width, height))
    q = np.linspace(t0, 1.0, K)
    i = np.repeat(np.arange(B), K)
    p, tan, rad, sway = br.at(i, np.tile(q, B))
    side, _ = side_up(tan)
    hold = np.clip(1.25 - 1.5 * np.abs(tan[:, 2]), 0, 1).reshape(B, K)
    lump = np.clip(1 + 0.32 * rng.normal(0, 1, (B, K)), 0.35, 1.7)
    end = np.clip(np.sin(np.linspace(0.0, np.pi, K)), 0, 1) ** 0.45
    w = np.maximum(width[:, None] * lump * end * hold, 1e-4)
    h = np.maximum(height[:, None] * lump * end * hold, 1e-4)
    prof = np.array([[-1, -0.35], [-0.93, 0.2], [-0.55, 0.8], [0, 1.0], [0.55, 0.8], [0.93, 0.2], [1, -0.35], [0, -0.2]])
    M = len(prof)
    c = p + Z * (rad * 0.75)[:, None]
    v = c[:, None] + prof[None, :, :1] * w.ravel()[:, None, None] * side[:, None] + prof[None, :, 1:] * h.ravel()[:, None, None] * Z
    b, k, j = np.meshgrid(np.arange(B), np.arange(K - 1), np.arange(M), indexing="ij")
    j2 = (j + 1) % M
    idx = lambda kk, jj: b * K * M + kk * M + jj
    f = np.stack([idx(k, j2), idx(k, j), idx(k + 1, j), idx(k + 1, j2)], -1).reshape(-1, 4)
    live = (np.maximum(w[:, :-1], w[:, 1:]) > 2e-3)[..., None].repeat(M, 2).ravel()
    wind = np.zeros((B * K, M, 3))
    wind[..., 0], wind[..., 1] = sway[:, None], np.repeat(br.phase, K)[:, None]
    uv = np.stack([v[..., 0], v[..., 1]], -1).reshape(-1, 2)[f]
    mesh.add(v.reshape(-1, 3), f[live], uv[live], mat, 0.5, wind.reshape(-1, 3))


def noise2(x, y, seed=0, octaves=4):
    """Cheap smooth noise from rotated sines, roughly -1..1; deterministic."""
    rng = np.random.default_rng(seed)
    out, amp, f, tot = 0.0, 1.0, 1.0, 0.0
    for _ in range(octaves):
        for _ in range(3):
            a, p = rng.uniform(0, TAU, 2)
            out = out + amp * np.sin(f * (np.cos(a) * x + np.sin(a) * y) * TAU + p)
            tot += amp
        amp, f = amp * 0.55, f * 1.97
    return out / tot * 1.7
