"""Meshes for the road, markings, patches, drains, studs, posts and barriers. numpy only (no bpy)."""
import math
import numpy as np
from road import SIDE_ZONES, SKIRT, PATCH_H, LINK, smooth, keyed

CHUNK = 100.0
LODS = ((1.0, .001, .004), (2.5, .003, .012), (6.0, .015, .05))    # max step, vertical tol, plan tol
SURF_MAT = dict(asphalt_dark="AsphaltDark", asphalt_worn="AsphaltWorn", asphalt_coarse="AsphaltCoarse", concrete="RoadConcrete")
PAINT_H = 0.002


class Mesh:
    """Accumulates vertices, faces of any size, material names, metre UVs and float attributes."""

    def __init__(self):
        self.v, self.uv, self.f, self.attr, self.nrm = [], [], [], {}, []
        self.n = 0                                          # f holds (index array KxM, material name)

    def add(self, v, uv, faces, mat, attrs=None, normals=None):
        v = np.asarray(v, float).reshape(-1, 3)
        base, n = self.n, len(v)
        self.v.append(v)
        self.uv.append(np.asarray(uv, float).reshape(-1, 2))
        for k in set(self.attr) | set(attrs or {}):
            q = self.attr.setdefault(k, [np.zeros(base)] if base else [])
            q.append(np.asarray(attrs[k], float).ravel() if attrs and k in attrs else np.zeros(n))
        self.nrm.append(np.zeros((n, 3)) if normals is None else np.asarray(normals, float).reshape(-1, 3))
        self.n += n
        for q in faces if isinstance(faces, list) else [faces]:
            q = np.asarray(q, int)
            if q.size:
                self.f.append((q + base, mat))
        return base

    def grid(self, P, uv, mat, attrs=None, normals=None, mask=None, flip=False):
        """P[i, j]: i forward, j to the right gives +Z. mat may be a list of names, one per column band."""
        ni, nj = P.shape[:2]
        idx = np.arange(ni * nj).reshape(ni, nj)
        q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1)
        if flip:
            q = q[..., ::-1]
        w = np.maximum(np.linalg.norm(P[:-1, 1:] - P[:-1, :-1], axis=-1), np.linalg.norm(P[1:, 1:] - P[1:, :-1], axis=-1))
        keep = w > 1e-6                                     # a closing lane has many thin bands: dropping them early adds up to a visible slit
        if mask is not None:
            keep &= mask
        if isinstance(mat, str):
            self.add(P, uv, q[keep], mat, attrs, normals)
        else:
            names = np.array(mat)
            order = list(dict.fromkeys(names.ravel().tolist()))
            b = self.add(P, uv, [], "", attrs, normals)
            for m in order:
                sel = keep & (np.broadcast_to(names, keep.shape) == m)
                if sel.any():
                    self.f.append((q[sel] + b, m))

    def box(self, M, size, mat, bevel=0.0, attrs=None):
        """Box with chamfered edges. M = 4x4 placement of its centre."""
        h = np.asarray(size, float) / 2
        b = min(bevel, h.min() * .6)
        if b <= 0:
            c = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) * h
            F = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]
            v, uv = [], []
            for f in F:
                p = c[f]
                v.append(p)
                a, e = np.linalg.norm(p[1] - p[0]), np.linalg.norm(p[3] - p[0])
                uv.append([[0, 0], [a, 0], [a, e], [0, e]])
            v, uv, faces = np.concatenate(v), np.concatenate(uv), np.arange(24).reshape(6, 4)
            polys = [faces]
        else:
            # each corner -> 3 vertices (one per face); faces, edge chamfers and corner triangles
            sg = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)])
            v = np.array([[s[k] * (h[k] - (0 if k == a else b)) for k in range(3)] for s in sg for a in range(3)])
            quads, tris = [], []

            def orient(f):
                p = v[f]
                n = np.cross(p[1] - p[0], p[2] - p[0])
                return f if n @ p.mean(0) > 0 else f[::-1]
            cid = lambda s: int((s[0] > 0) * 4 + (s[1] > 0) * 2 + (s[2] > 0))
            for a in range(3):
                e, g = (a + 1) % 3, (a + 2) % 3
                for sa in (-1, 1):
                    ring = []
                    for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                        s = [0, 0, 0]
                        s[a], s[e], s[g] = sa, p, q
                        ring.append(cid(s) * 3 + a)
                    quads.append(orient(ring))
                for p in (-1, 1):
                    for q in (-1, 1):
                        s0, s1 = [0, 0, 0], [0, 0, 0]
                        s0[a], s1[a], s0[e], s1[e], s0[g], s1[g] = -1, 1, p, p, q, q
                        quads.append(orient([cid(s0) * 3 + e, cid(s1) * 3 + e, cid(s1) * 3 + g, cid(s0) * 3 + g]))
            for k in range(8):
                tris.append(orient([k * 3, k * 3 + 1, k * 3 + 2]))
            ax = np.tile([0, 1, 2], 8)
            uv = np.stack([np.where(ax == 0, v[:, 1], v[:, 0]), np.where(ax == 2, v[:, 1], v[:, 2])], -1)
            polys = [np.array(quads), np.array(tris)]
        M = np.asarray(M, float)
        self.add(v @ M[:3, :3].T + M[:3, 3], uv, polys, mat,
                 {k: np.full(len(v), x) for k, x in (attrs or {}).items()})

    def cylinder(self, a, b, r0, r1, mat, n=16, cap=True, attrs=None):
        a, b = np.asarray(a, float), np.asarray(b, float)
        w = (b - a) / np.linalg.norm(b - a)
        x = np.cross(w, [0, 0, 1.0] if abs(w[2]) < .9 else [1.0, 0, 0])
        x /= np.linalg.norm(x)
        y = np.cross(w, x)
        t = np.linspace(0, 2 * np.pi, n + 1)
        ring = np.cos(t)[:, None] * x + np.sin(t)[:, None] * y
        P = np.stack([a + ring * r0, b + ring * r1])
        H = np.linalg.norm(b - a)
        uv = np.stack([np.stack([t * r0, 0 * t], -1), np.stack([t * r0, 0 * t + H], -1)])
        at = lambda k: {q: np.full(k, z) for q, z in (attrs or {}).items()}
        idx = np.arange(n)
        self.add(P, uv, np.stack([idx, idx + 1, idx + n + 2, idx + n + 1], -1), mat, at(2 * n + 2))
        if cap:
            for c, r, rev in ((a, r0, True), (b, r1, False)):
                if r > 1e-4:
                    f = np.arange(n)[None]
                    self.add(c + ring[:-1] * r, ring[:-1, :2] * r, f[:, ::-1] if rev else f, mat, at(n))

    def merged(self):
        z = lambda q, k: np.concatenate(q) if q else np.zeros((0, k))
        return dict(verts=z(self.v, 3), uv=z(self.uv, 2), faces=self.f, normals=z(self.nrm, 3),
                    attrs={k: np.concatenate(q) for k, q in self.attr.items()})


def placement(pos, yaw, pitch=0.0, roll=0.0):
    """4x4 with local +Y forward, +X right. Same signs as Surface.ego_pose."""
    cy, sy, cp, sp, cr, sr = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch), math.cos(roll), math.sin(roll)
    R = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]]) \
        @ np.array([[cr, 0, sr], [0, 1, 0], [-sr, 0, cr]])
    M = np.eye(4)
    M[:3, :3], M[:3, 3] = R, pos
    return M


def at_road(surf, s, u, dz=0.0, turn=0.0, tilt=True):
    p = surf.ego_pose(s)
    M = placement(surf.point(s, u) + [0, 0, dz], float(surf.c.lerp(surf.c.yaw, s)) + turn)
    if tilt:
        n = surf.normal_su(s, u)
        f = np.cross(n, M[:3, 0])
        f /= np.linalg.norm(f)
        M[:3, 0], M[:3, 1], M[:3, 2] = np.cross(f, n), f, n
        M[:3, 3] = surf.point(s, u) + n * dz
    return M


# ------------------------------------------------------------------ stations and road grid
def stations(surf, a, b, lod=0, breaks=()):
    c = surf.c
    hmax, tz, tp = LODS[lod]
    m = (c.s >= a - 1) & (c.s <= b + 1)
    S, k = c.s[m], np.abs(c.kappa[m])
    w = np.maximum(surf.side_t["left"]["cum"][5][m], surf.side_t["right"]["cum"][5][m])
    vc = np.abs(c.vcurv[m]) + np.abs(np.gradient(np.gradient(surf.bank_t[m], c.ds), c.ds)) * w
    if lod < 2 and surf.seg.roughness > 0:
        vc = vc + .004 * surf.seg.roughness * surf.und_fade[m]
    step = np.minimum(hmax, np.minimum(np.sqrt(8 * tz / (vc + 1e-9)), np.sqrt(8 * tp / (k * (1 + k * w) + 1e-9))))
    step = np.maximum(step, .2)
    cum = np.r_[0, np.cumsum(.5 * (1 / step[1:] + 1 / step[:-1]) * np.diff(S))]
    pts = sorted({a, b, *[x for x in breaks if a < x < b]})
    out = [a]
    for p, q in zip(pts, pts[1:]):
        c0, c1 = np.interp([p, q], S, cum)
        n = max(1, int(math.ceil(c1 - c0)))
        out.extend(np.interp(np.linspace(c0, c1, n + 1)[1:-1], cum, S))
        out.append(q)
    return np.array(out)


def columns(surf, S):
    """u[i, j], list of band labels (zone, side or strip index) for the bands between columns."""
    lat, U, bands = surf.c.lerp, [], []
    L = [lat(q, S) for q in surf.side_t["left"]["cum"]]
    R = [lat(q, S) for q in surf.side_t["right"]["cum"]]
    frac = dict(shoulder=[0, .33, .67, 1], gutter=[0, .5, 1], path=[0, .02, .33, .67, 1], verge=[0, .1, .4, .7, 1])

    def fr(i, z, side):
        if z == "kerb":
            from road import KERB_X, MOUNT_X
            return (MOUNT_X if surf.side_t[side]["kind"] == "mountable" else KERB_X) / .15
        return frac[z]
    cols = []
    for i in range(4, -1, -1):                              # left side, outside in
        z = SIDE_ZONES[i]
        f = fr(i, z, "left")
        for x in f[::-1][:-1]:
            cols.append((-(L[i] + (L[i + 1] - L[i]) * x), (z, "left")))
    for k, q in enumerate(surf.strips):
        wmax = float((q["R"] - q["L"]).max())
        n = max(3, int(math.ceil(wmax / (.25 if q["kind"] == "lane" else .8))))
        l, r = lat(q["L"], S), lat(q["R"], S)
        for j in range(n):
            cols.append((l + (r - l) * j / n, (q["kind"], k)))
    for i in range(5):
        z = SIDE_ZONES[i]
        f = fr(i, z, "right")
        for x in f[:-1]:
            cols.append((R[i] + (R[i + 1] - R[i]) * x, (z, "right")))
    cols.append((R[5], None))
    return np.stack([c[0] for c in cols], 1), [c[1] for c in cols[:-1]]


class Grid:
    """Tessellated road between two stations. Paint and patches are cut from this, so they never float."""

    def __init__(self, surf, a, b, lod=0, breaks=()):
        self.surf, self.S = surf, stations(surf, a, b, lod, breaks)
        self.U, self.bands = columns(surf, self.S)
        self.P = surf.point(self.S[:, None], self.U, 0, patches=False)
        self.a, self.b = a, b

    def z(self, s, u):
        """Linear interpolation of the mesh for one station s and an array u."""
        i = int(np.clip(np.searchsorted(self.S, s, side="right") - 1, 0, len(self.S) - 2))
        t = (s - self.S[i]) / (self.S[i + 1] - self.S[i])
        U = self.U[i] * (1 - t) + self.U[i + 1] * t
        Z = self.P[i, :, 2] * (1 - t) + self.P[i + 1, :, 2] * t
        return np.interp(u, U, Z)

    def pts(self, s, u, dz=0.0):
        """World points on the mesh for station s, offsets u."""
        i = int(np.clip(np.searchsorted(self.S, s, side="right") - 1, 0, len(self.S) - 2))
        t = (s - self.S[i]) / (self.S[i + 1] - self.S[i])
        U = self.U[i] * (1 - t) + self.U[i + 1] * t
        P = self.P[i] * (1 - t) + self.P[i + 1] * t
        return np.stack([np.interp(u, U, P[:, k]) for k in range(3)], -1) + [0, 0, dz]

    def cuts(self, a, b):
        q = self.S[(self.S > a + .004) & (self.S < b - .004)]
        return np.r_[a, q, b]


def drain_list(surf):
    """[(side, s_centre)] for gully grates: regular spacing, sags, and phase-locked to a link join."""
    L, out = surf.length, []
    sp = surf.seg.drain_spacing
    if sp <= 0:
        return out
    sp = surf.period(sp)
    pos = list(np.arange(sp * .5, L - 1, sp)) + [s for s in surf.sags if 2 < s < L - 2]
    for t in surf.seg.tunnels:
        if t["role"] != "internal":
            reach = LINK["dark"] + LINK["taper"]
            d = lambda s: L - s if t["role"] == "link_out" else s
            pos = [s for s in pos if d(s) > reach + 5]
            pos += [L - q if t["role"] == "link_out" else q for q in np.arange(15, reach, 30.0) if q < L - 1]
    for side in ("left", "right"):
        cum, last = surf.side_t[side]["cum"], -9
        for s in sorted(pos):
            if s - last > 4 and np.diff(surf.c.lerp(cum[1:3].T, s))[0] > .24 and not surf.bridge_mask(s):
                out.append((side, float(s)))
                last = s
    return out


def joint_list(surf):
    out = []
    for b in surf.seg.bridges:
        n = max(1, round((b["s1"] - b["s0"]) / 80.0))
        out += list(np.linspace(b["s0"], b["s1"], n + 1))
    return [float(s) for s in out if .5 < s < surf.length - .5]


GRATE, JOINT = .50, .06


def surface_attrs(surf, s, u):
    """Vertex attributes read by the road materials. seam = distance to the nearest paving joint (lane edge)."""
    s, u = np.broadcast_arrays(np.asarray(s, float), np.asarray(u, float))
    at = surf.attributes(s, u)
    at["cover"], at["link"] = surf.c.lerp(surf.tunnel_w, s), surf.c.lerp(surf.link, s)
    seam = np.full(s.shape, 9.0)
    for p, q in zip(surf.strips, surf.strips[1:]):
        shut = 1 - smooth((surf.c.lerp(p["R"] - p["L"], s) - .3) / .5)   # no joint beside a lane that has closed
        l, r = surf.c.lerp(q["L"], s), surf.c.lerp(q["R"], s)   # sits on the first mesh column inside the lane
        n = max(3, math.ceil(float((q["R"] - q["L"]).max()) / (.25 if q["kind"] == "lane" else .8)))
        seam = np.minimum(seam, np.abs(u - l - (r - l) / n) + .1 * shut)
    at["seam"] = seam
    return at


def road_chunk(surf, a, b, lod=0):
    """dict(road=Mesh, grid=Grid) for stations a..b."""
    drains = [(d, s) for d, s in drain_list(surf) if a + .3 < s < b - .3] if lod < 2 else []
    joints = [s for s in joint_list(surf) if a + .1 < s < b - .1] if lod < 2 else []
    br = [x for _, s in drains for x in (s - GRATE / 2, s + GRATE / 2)] + \
         [x for s in joints for x in (s - JOINT / 2, s + JOINT / 2)] + \
         [x for t in surf.seg.tunnels for x in (t["s0"], t["s1"])] + [x for q in surf.seg.bridges for x in (q["s0"], q["s1"])]
    br = sorted(br)
    br = [x for i, x in enumerate(br) if i == 0 or x - br[i - 1] > .01]
    g = Grid(surf, a, b, lod, br)
    S, U = g.S, g.U
    mid = (S[1:] + S[:-1]) / 2
    mask = np.ones((len(S) - 1, U.shape[1] - 1), bool)
    zone = [q[0] for q in g.bands]
    for side, s in drains:
        cols = [j for j, q in enumerate(g.bands) if q == ("gutter", side)]
        mask[np.ix_(np.abs(mid - s) < GRATE / 2, cols)] = False
    drive = [j for j, z in enumerate(zone) if z in ("lane", "cycle", "median", "shoulder", "gutter")]
    for s in joints:
        mask[np.ix_(np.abs(mid - s) < JOINT / 2, drive)] = False
    base = SURF_MAT.get(surf.seg.surface, "AsphaltWorn")
    mats = [{"gutter": "Gutter", "kerb": "Kerb", "path": "Path", "verge": "Verge", "median": base,
             "cycle": "AsphaltDark"}.get(z, base) for z in zone]
    hard = surf.bridge_mask(mid) | surf.tunnel_mask(mid)    # no soil on decks or in bores
    mats = np.array([mats] * len(mid), object)
    mats[np.ix_(hard, [j for j, z in enumerate(zone) if z == "verge"])] = "Path"
    if base == "RoadConcrete":                                  # the shared tunnel section is always asphalt
        mats[(surf.c.lerp(surf.link, mid) > .02)[:, None] & (mats == "RoadConcrete")] = "AsphaltDark"
    m = Mesh()
    N = surf.normal_su(S[:, None], U, patches=False)
    D = surf.dist(S)
    m.grid(g.P, np.stack([U, np.broadcast_to(D[:, None], U.shape)], -1), mats, surface_attrs(surf, S[:, None], U), N, mask)
    for j, sg in ((0, -1), (-1, 1)):                        # hidden skirt into the terrain
        e = g.P[:, j]
        o = surf.point(S, U[:, j] + sg * SKIRT[0], patches=False)
        o[:, 2] = e[:, 2] - SKIRT[1]
        q = np.stack([o, e], 1) if sg < 0 else np.stack([e, o], 1)
        uu = np.stack([U[:, j] + sg * .57, U[:, j]] if sg < 0 else [U[:, j], U[:, j] + .57], 1)
        m.grid(q, np.stack([uu, np.stack([D, D], 1)], -1), mats[:, j][:, None])
    out = dict(road=m, grid=g, drains=Mesh(), joints=Mesh())
    for side, s in drains:
        _grate(surf, g, side, s, out["drains"])
    for s in joints:
        _joint(surf, g, s, out["joints"])
    return out


def _grate(surf, g, side, s, m):
    sg = 1 if side == "right" else -1
    q = surf.side(side, s)
    u0, u1 = sorted((sg * q["shoulder"], sg * q["gutter"]))
    a, b = s - GRATE / 2, s + GRATE / 2
    ring = np.stack([g.pts(a, [u0, u1]), g.pts(b, [u0, u1])])
    lo = ring - [0, 0, .55]
    c = [ring[0, 0], ring[0, 1], ring[1, 1], ring[1, 0]]
    d = [lo[0, 0], lo[0, 1], lo[1, 1], lo[1, 0]]
    for i in range(4):                                      # pit walls face inward
        k = (i + 1) % 4
        m.add([c[i], c[k], d[k], d[i]], [[0, 0], [.5, 0], [.5, .55], [0, .55]], np.array([[3, 2, 1, 0]]), "Pit")
    m.add(d, [[0, 0], [1, 0], [1, 1], [0, 1]], np.array([[0, 1, 2, 3]]), "Pit")
    ctr = ring.mean((0, 1))
    X = ring[:, 1].mean(0) - ring[:, 0].mean(0)
    w = np.linalg.norm(X)
    X /= w
    Y = ring[1].mean(0) - ring[0].mean(0)
    Y -= X * (X @ Y)
    Y /= np.linalg.norm(Y)
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2] = X, Y, np.cross(X, Y)

    def bar(x, y, sx, sy):
        T = M.copy()
        T[:3, 3] = ctr + X * x + Y * y - M[:3, 2] * .022      # top sits 4 mm below the asphalt
        m.box(T, (sx, sy, .036), "CastIron", .003)
    for e in (-1, 1):
        bar(e * (w / 2 - .0125), 0, .025, GRATE)
        bar(0, e * (GRATE / 2 - .0125), w - .05, .025)
    bar(0, 0, .02, GRATE - .05)
    for y in np.linspace(-GRATE / 2 + .05, GRATE / 2 - .05, 9):
        bar(0, y, w - .05, .02)                             # cross bars: safe for bicycle wheels


def _joint(surf, g, s, m):
    j = [i for i, q in enumerate(g.bands) if q[0] in ("lane", "cycle", "median", "shoulder", "gutter")]
    j = j + [j[-1] + 1]
    h, lip = JOINT / 2, .012
    ia, ib = np.argmin(np.abs(g.S - (s - h))), np.argmin(np.abs(g.S - (s + h)))
    A, B = g.P[ia, j], g.P[ib, j]
    e = (B - A) / JOINT
    dn = np.array([0, 0, 1.0])
    prof = [(0, 0), (lip, 0), (lip, .022), (JOINT / 2, .034), (JOINT - lip, .022), (JOINT - lip, 0), (JOINT, 0)]
    P = np.stack([A + e * x - dn * z for x, z in prof])
    uv = np.stack([np.broadcast_to(g.U[ia, j], (7, len(j))), np.broadcast_to(np.arange(7)[:, None] * .02, (7, len(j)))], -1)
    m.grid(P[:3], uv[:3], "Steel")
    m.grid(P[2:5], uv[2:5], "Rubber")
    m.grid(P[4:], uv[4:], "Steel")


# ------------------------------------------------------------------ patches
def patches(surf, g, m):
    for p in surf.patches:
        a, b = max(p["s0"], g.a), min(p["s1"], g.b)
        if b - a < .05:
            continue
        S = g.cuts(a, b)
        seal = .035
        if a == p["s0"]:
            S = np.unique(np.r_[S, a + seal])
        if b == p["s1"]:
            S = np.unique(np.r_[S, b - seal])
        n = max(2, int((p["u1"] - p["u0"]) / .2))
        U = np.r_[p["u0"], np.linspace(p["u0"] + seal, p["u1"] - seal, n), p["u1"]]
        # every road column inside the patch must be a cut, or the overlay would dip through it
        i = np.argmin(np.abs(g.S - (a + b) / 2))
        U = np.unique(np.r_[U, g.U[i][(g.U[i] > p["u0"] + seal + .01) & (g.U[i] < p["u1"] - seal - .01)]])
        P = np.stack([g.pts(s, U, PATCH_H) for s in S])
        ms = (S[1:] + S[:-1]) / 2
        mu = (U[1:] + U[:-1]) / 2
        edge = (ms[:, None] - p["s0"] < seal) | (p["s1"] - ms[:, None] < seal) | (mu - p["u0"] < seal) | (p["u1"] - mu < seal)
        D = surf.dist(S)
        uv = np.stack(np.broadcast_arrays(U[None], D[:, None]), -1)
        at = surface_attrs(surf, S[:, None], U[None])
        names = np.where(edge, "Bitumen", "PatchAsphalt")
        m.grid(P, uv, names, at)
        _skirts(m, P, uv, "Bitumen", PATCH_H + .004, a == p["s0"], b == p["s1"])


def _skirts(m, P, uv, mat, h, start=True, end=True, attrs=None):
    dn = np.array([0, 0, h])
    for e, uve, on, flip in ((P[:, 0], uv[:, 0], True, True), (P[:, -1], uv[:, -1], True, False)):
        m.grid(np.stack([e, e - dn], 1), np.stack([uve, uve + [h, 0]], 1), mat, flip=flip)
    for k, on, flip in ((0, start, False), (-1, end, True)):
        if on:
            e, u = P[k], uv[k]
            q = np.stack([e - dn, e], 0)
            m.grid(q, np.stack([u - [0, h], u], 0), mat, flip=flip)


# ------------------------------------------------------------------ markings
W, Y = "PaintWhite", "PaintYellow"
STYLES = dict(                                              # widths and dash lengths in metres, approximate
    eu=dict(edge=(.15, W), div=(.12, W, 3, 6), centre=[(0, .12, W, 3, 6)]),
    ch=dict(edge=(.15, W), div=(.15, W, 3, 6), centre=[(0, .15, W, 3, 6)]),
    it=dict(edge=(.12, W), div=(.12, W, 3, 4.5), centre=[(0, .12, W, 3, 4.5)]),
    no=dict(edge=(.10, W), div=(.10, W, 3, 9), centre=[(0, .10, Y, 3, 9)]),
    jp=dict(edge=(.15, W), div=(.15, W, 6, 9), centre=[(0, .15, Y, 0, 0)]),
    us=dict(edge=(.10, W), div=(.10, W, 3.05, 9.14), centre=[(-.10, .10, Y, 0, 0), (.10, .10, Y, 0, 0)], median=Y),
    uae=dict(edge=(.15, W), div=(.15, W, 3, 9), centre=[(-.12, .12, Y, 0, 0), (.12, .12, Y, 0, 0)], median=Y),
    shared=dict(edge=(.15, W), div=None, centre=[]))
STYLES["is"] = STYLES["eu"]


def _wear_paint(surf, s, u):
    return np.clip(.25 + .75 * surf.lane_wear(s, u), 0, 1)


def _runs(ok, S):
    """Contiguous true ranges of a sampled condition as (s0, s1)."""
    d = np.diff(np.r_[0, ok.astype(int), 0])
    return [(S[a], S[b - 1]) for a, b in zip(np.where(d == 1)[0], np.where(d == -1)[0]) if b - 1 > a]


def _minus(run, holes):
    out = [run]
    for a, b in holes:
        out = [q for r in out for q in ((r[0], min(r[1], a)), (max(r[0], b), r[1])) if q[1] - q[0] > .02]
    return out


def stripe(surf, g, m, u_of, width, mat, runs, dash=0, gap=0, origin=0.0, holes=()):
    """Raised thermoplastic line whose underside follows the road mesh exactly."""
    for r in runs:
        r = (max(r[0], g.a), min(r[1], g.b))
        if r[1] - r[0] < .02:
            continue
        if dash:
            k0 = math.floor((r[0] - origin) / (dash + gap))
            k1 = math.ceil((r[1] - origin) / (dash + gap))
            parts = [(max(r[0], origin + k * (dash + gap)), min(r[1], origin + k * (dash + gap) + dash)) for k in range(k0, k1 + 1)]
        else:
            parts = [r]
        for q in parts:
            if q[1] - q[0] < .02:
                continue
            for a, b in _minus(q, holes):
                uc = float(u_of((a + b) / 2))
                cut = {a, b}
                pats = [p for p in surf.patches if p["s0"] < b and p["s1"] > a]
                for p in pats:
                    cut |= {x for x in (p["s0"], p["s1"]) if a < x < b}
                cut = sorted(cut)
                for c, d in zip(cut, cut[1:]):
                    if d - c < .01:
                        continue
                    sm = (c + d) / 2
                    on = [p for p in pats if p["s0"] <= sm <= p["s1"] and p["u0"] - width / 2 < float(u_of(sm)) < p["u1"] + width / 2]
                    if on and on[0].get("unpainted"):
                        continue
                    S = g.cuts(c, d)
                    x = np.linspace(-width / 2, width / 2, 3)
                    # the stripe centre is a lane edge, so its middle vertex lies on a road column
                    UU = u_of(S)[:, None] + x
                    P = np.stack([g.pts(s, u, PAINT_H + (PATCH_H if on else 0)) for s, u in zip(S, UU)])
                    uv = np.stack([UU, np.broadcast_to(surf.dist(S)[:, None], UU.shape)], -1)
                    m.grid(P, uv, mat, dict(surface_attrs(surf, S[:, None], UU), paint_wear=_wear_paint(surf, S[:, None], UU)))
                    _skirts(m, P, uv, mat, PAINT_H + (PATCH_H if on else 0) + .001)


def _clip(poly, axis, lim, keep_less):
    out, n = [], len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        a, b = (lim - p[axis], lim - q[axis]) if keep_less else (p[axis] - lim, q[axis] - lim)
        if a >= 0:
            out.append(p)
        if (a > 0 > b) or (a < 0 < b):
            t = a / (a - b)
            r = p + (q - p) * t
            r[axis] = lim
            out.append(r)
    return out


def polygon(surf, g, m, pts, mat, holes=()):
    """Convex polygon in (s, u), clipped to every road cell so it conforms to the mesh."""
    P0 = np.asarray(pts, float)
    area = sum(P0[i, 0] * P0[(i + 1) % len(P0), 1] - P0[(i + 1) % len(P0), 0] * P0[i, 1] for i in range(len(P0)))
    if area > 0:                                            # (s forward, u right): negative area faces up
        P0 = P0[::-1]
    a, b = max(P0[:, 0].min(), g.a), min(P0[:, 0].max(), g.b)
    if b <= a:
        return
    S = g.cuts(a, b)
    dz = PAINT_H + (PATCH_H if len(surf.patches) and surf.patch_step(P0[:, 0].mean(), P0[:, 1].mean()) > 0 else 0)
    for s0, s1 in zip(S, S[1:]):
        if any(h0 < (s0 + s1) / 2 < h1 for h0, h1 in holes):
            continue
        band = _clip(_clip([p.copy() for p in P0], 0, s0, False), 0, s1, True)
        if len(band) < 3:
            continue
        i = int(np.clip(np.searchsorted(g.S, (s0 + s1) / 2) - 1, 0, len(g.S) - 2))
        cols = (g.U[i] + g.U[i + 1]) / 2
        u = np.array(band)[:, 1]
        lim = np.r_[u.min(), cols[(cols > u.min() + .003) & (cols < u.max() - .003)], u.max()]
        for u0, u1 in zip(lim, lim[1:]):
            q = _clip(_clip(band, 1, u0, False), 1, u1, True)
            if len(q) < 3:
                continue
            q = np.array(q)
            V = np.stack([g.pts(p[0], [p[1]], dz)[0] for p in q])
            m.add(V, np.stack([q[:, 1], surf.dist(q[:, 0])], -1), np.arange(len(q))[None], mat,
                  dict(surface_attrs(surf, q[:, 0], q[:, 1]), paint_wear=_wear_paint(surf, q[:, 0], q[:, 1])))
    n = len(P0)                                             # edge thickness
    for i in range(n):
        p, q = P0[i], P0[(i + 1) % n]
        k = max(2, int(np.hypot(*(q - p)) / .25) + 1)
        line = p + (q - p) * np.linspace(0, 1, k)[:, None]
        line = line[(line[:, 0] >= g.a) & (line[:, 0] <= g.b)]
        if len(line) < 2:
            continue
        T = np.stack([g.pts(x[0], [x[1]], dz)[0] for x in line])
        m.grid(np.stack([T, T - [0, 0, dz + .001]], 1), np.stack([line[:, ::-1], line[:, ::-1] + .003], 1), mat, flip=True)


def arrow_parts(kind):
    """Convex pieces (forward, right) of a lane arrow about its centre, 5 m long."""
    if kind == "straight":
        return [[(-2.5, -.08), (-2.5, .08), (.6, .08), (.6, -.08)], [(.6, -.38), (2.5, 0), (.6, .38)]]
    sg = 1 if kind == "right" else -1
    parts = [[(-2.5, -.08), (-2.5, .08), (.5, .08), (.5, -.08)], [(.5, -.08), (.5, .08), (1.15, .35), (1.4, .35)],
             [(.55, .35), (2.0, .35), (1.275, .95)]]
    return [[(a, b * sg) for a, b in p] for p in parts]


def markings(surf, g, m, holes=()):
    st = STYLES.get(surf.seg.style)
    lat, S = surf.c.lerp, surf.c.s
    if surf.seg.style == "none":
        st = None
    sm = (S >= g.a) & (S <= g.b)
    sm |= np.r_[sm[1:], False] | np.r_[False, sm[:-1]]
    Sg, link = S[sm], surf.link[sm]
    strips = surf.strips
    org = 0.0

    def fit(d, gp):                                         # whole dashes per lap on a loop
        k = surf.period(d + gp) / (d + gp) if d else 1.0
        return d * k, gp * k
    if st:
        wd = {i: (q["R"] - q["L"])[sm] for i, q in enumerate(strips)}
        paved = [i for i, q in enumerate(strips)]
        for i in range(len(strips) + 1):
            lf, rt = strips[i - 1] if i else None, strips[i] if i < len(strips) else None
            tab = lf["R"] if lf else rt["L"]
            u_of = lambda s, t=tab: lat(t, np.asarray(s, float))
            side = 1 if lf else -1
            if lf is None or rt is None or "median" in (lf["kind"], rt["kind"]) or "cycle" in (lf["kind"], rt["kind"]):
                k = i - 1 if lf and (rt is None or rt["kind"] != "lane") else i
                on = wd[k] > .3
                if strips[k]["kind"] == "median":
                    continue
                in_side = -1 if k == i - 1 else 1            # paint sits just inside the lane
                w, mat = st["edge"]
                if "median" in st and lf and rt and "median" in (lf["kind"], rt["kind"]):
                    mat = st["median"]
                if lf is None and "median" in st and strips[0]["dir"] > 0:
                    mat = st["median"]
                if "cycle" in (lf and lf["kind"], rt and rt["kind"]) and lf and rt:
                    in_side = 0
                inset = in_side * (w / 2 + .04)
                f = lambda s, u=u_of, o=inset: u(s) + o
                stripe(surf, g, m, f, w, mat, _runs(on & (link < .02), Sg), holes=holes)
                sw, smat = STYLES["shared"]["edge"]
                if strips[k]["id"] == surf.seg.ego:
                    stripe(surf, g, m, lambda s, u=u_of, o=in_side * (sw / 2 + .04): u(s) + o, sw, smat,
                           _runs(link >= .02, Sg), holes=holes)
                continue
            both = (wd[i - 1] > 2.0) & (wd[i] > 2.0) & (link < .35)
            runs = _runs(both, Sg)
            if lf["dir"] * rt["dir"] < 0:
                for o, w, mat, d, gp in st["centre"]:
                    stripe(surf, g, m, lambda s, u=u_of, o=o: u(s) + o, w, mat, runs, *fit(d, gp), org, holes)
            elif st["div"]:
                w, mat, d, gp = st["div"]
                stripe(surf, g, m, u_of, w, mat, runs, *fit(d, gp), org, holes)
        # ego lane keeps edge lines in the taper even when its neighbours have closed on it
        e = strips[surf.ego_i]
        sw, smat = STYLES["shared"]["edge"]
        for tab, o, inner in ((e["L"], 1, surf.ego_i > 0), (e["R"], -1, surf.ego_i < len(strips) - 1)):
            if inner and surf.link[sm].max() > 0:
                stripe(surf, g, m, lambda s, t=tab, o=o: lat(t, np.asarray(s, float)) + o * (sw / 2 + .04), sw, smat,
                       _runs(link >= .35, Sg), holes=holes)
    for k in surf.seg.marks:
        mat = Y if k.get("color") == "yellow" else W
        s = k.get("s", 0)
        if k["type"] == "polygon":
            polygon(surf, g, m, k["points"], mat, holes)
        elif not g.a - 8 < s < g.b + 8:
            continue
        elif k["type"] == "stop_line":
            for q in strips:
                if q["kind"] == "lane" and q["dir"] == k.get("dir", 1):
                    l, r = lat(q["L"], s) + .06, lat(q["R"], s) - .06
                    w = k.get("width", .4)
                    polygon(surf, g, m, [(s - w / 2, l), (s - w / 2, r), (s + w / 2, r), (s + w / 2, l)], mat, holes)
        elif k["type"] == "crosswalk":
            l, r = lat(strips[0]["L"], s) + .15, lat(strips[-1]["R"], s) - .15
            bar, h = k.get("bar", .45), k.get("length", 3.0) / 2
            n = max(1, int((r - l + bar) / (2 * bar)))
            x0 = (l + r) / 2 - (2 * n - 1) * bar / 2
            for i in range(n):
                u = x0 + 2 * bar * i
                polygon(surf, g, m, [(s - h, u), (s - h, u + bar), (s + h, u + bar), (s + h, u)], mat, holes)
        elif k["type"] == "arrow":
            u = float(surf.lane_center(k.get("lane", surf.seg.ego), s))
            sg = surf.strip(k.get("lane", surf.seg.ego))["dir"]
            for part in arrow_parts(k.get("kind", "straight")):
                polygon(surf, g, m, [(s + a * sg, u + b * sg) for a, b in part], mat, holes)
    return m


# ------------------------------------------------------------------ instanced road furniture
def prototypes():
    out = {}
    I = np.eye(4)

    def T(x, y, z):
        M = I.copy()
        M[:3, 3] = x, y, z
        return M
    m = Mesh()                                              # raised road stud, 0.1 m square, 16 mm high
    m.box(T(0, 0, .006), (.10, .10, .020), "Kerb", .006)
    for sg in (-1, 1):
        m.box(T(0, sg * .049, .008), (.075, .006, .010), "Reflector", .0015)
    out["Stud"] = m
    m = Mesh()                                              # delineator post
    m.box(T(0, 0, .40), (.11, .045, 1.20), "PaintWhite", .012)
    m.box(T(0, 0, .88), (.114, .049, .16), "Rubber", .010)
    for sg, q in ((-1, "Reflector"), (1, "ReflectorAmber")):
        m.box(T(0, sg * .026, .88), (.05, .006, .11), q, .002)
    out["Post_eu"] = m
    m = Mesh()
    m.cylinder((0, 0, -.3), (0, 0, 2.6), .022, .016, "ReflectorAmber", 10)
    for z in (1.0, 1.7, 2.35):
        m.cylinder((0, 0, z), (0, 0, z + .12), .025, .025, "Reflector", 10)
    out["Post_snow_pole"] = m
    m = Mesh()
    m.cylinder((0, 0, -.2), (0, 0, .95), .03, .03, "PaintWhite", 14)
    for sg in (-1, 1):
        m.cylinder((0, sg * .012, .84), (0, sg * .045, .84), .042, .042, "Reflector", 18)
    out["Post_jp"] = m
    m = Mesh()                                              # W-beam post: C section with spacer block
    m.box(T(.10, 0, .085), (.008, .10, 1.36), "Steel", .002)
    m.box(T(.13, -.046, .085), (.06, .008, 1.36), "Steel", .002)
    m.box(T(.13, .046, .085), (.06, .008, 1.36), "Steel", .002)
    m.box(T(.055, 0, .60), (.09, .11, .30), "Steel", .006)
    m.cylinder((-.03, 0, .60), (-.012, 0, .60), .016, .013, "Steel", 6)
    out["PostWbeam"] = m
    m = Mesh()
    m.box(T(0, 0, .5), (.07, .07, 1.10), "Steel", .008)
    m.box(T(0, 0, .006), (.18, .18, .012), "Steel", .003)
    for x in (-.065, .065):
        for y in (-.065, .065):
            m.cylinder((x, y, .010), (x, y, .030), .011, .011, "Steel", 6)
    out["PostRail"] = m
    m = Mesh()
    m.box(T(.09, 0, .15), (.16, .20, 1.30), "Timber", .018)
    out["PostTimber"] = m
    m = Mesh()
    m.box(T(.02, 0, 1.3), (.16, .14, 3.2), "Steel", .008)
    out["PostNoise"] = m
    return out


BARRIERS = dict(                                            # closed (out, z) outline; out < 0 faces the road
    wbeam=dict(post="PostWbeam", pitch=2.0, mat="Steel", prof=None),
    jersey=dict(post=None, mat="Concrete", prof=[(0, 0), (.0, .075), (.18, .33), (.235, .80), (.25, .815), (.385, .815),
                                                 (.40, .80), (.455, .33), (.635, .075), (.635, 0)]),
    stone=dict(post=None, mat="Stone", prof=[(.03, 0), (.03, .78), (0, .785), (0, .86), (.02, .90), (.43, .90), (.45, .86),
                                            (.45, .785), (.42, .78), (.42, 0)]),
    rail=dict(post="PostRail", pitch=2.0, mat="Steel", tubes=[(0, 1.04, .038), (0, .72, .024), (0, .46, .024), (0, .22, .024)]),
    timber=dict(post="PostTimber", pitch=2.5, mat="Timber", prof=[(-.10, .46), (-.115, .48), (-.115, .72), (-.10, .74),
                                                                 (-.01, .74), (0, .72), (0, .48), (-.01, .46)]),
    noise=dict(post="PostNoise", pitch=4.0, mat="Concrete", prof=[(-.05, -.1), (-.05, 2.75), (-.03, 2.78), (.03, 2.78), (.05, 2.75), (.05, -.1)]))


def _wbeam():
    """Folded sheet, 3.5 mm thick (drawn 4 mm), 310 mm tall."""
    z = np.linspace(0, .31, 25)
    x = -.0415 * (1 - np.cos(2 * np.pi * z / .155)) + .0
    c = np.stack([x, z + .445], -1)
    t = np.gradient(c, axis=0)
    n = np.stack([t[:, 1], -t[:, 0]], -1) / np.linalg.norm(t, axis=1)[:, None]
    return np.concatenate([c - n * .002, (c + n * .002)[::-1]])


BARRIERS["wbeam"]["prof"] = _wbeam()


def sweep(surf, S, u_of, sg, prof, mat, m, drop=None, caps=True, base=None):
    """Sweep a closed (out, z) outline along the road. out is measured away from the road, sg = side sign."""
    pr = np.asarray(prof, float)
    u0 = u_of(S)
    zb = (surf.point(S, u0)[:, 2] if base is None else base)
    if drop is not None:
        zb = zb - drop
    q = np.r_[pr, pr[:1]] if sg > 0 else np.r_[pr[:1], pr[::-1]]     # clockwise seen looking forward
    per = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
    U = u0[:, None] + sg * q[:, 0]
    x, y, _ = surf.plan(S[:, None], U)
    P = np.stack([x, y, zb[:, None] + q[:, 1]], -1)
    uv = np.stack(np.broadcast_arrays(per[None], surf.dist(S)[:, None]), -1)
    m.grid(P, uv, mat)
    if caps:
        n = len(q) - 1
        for k, rev in ((0, False), (-1, True)):
            f = np.arange(n)[None]
            m.add(P[k, :-1], q[:-1], f if rev is False else f[:, ::-1], mat)


def barrier(surf, b, a0, a1, m, inst, lod=0):
    sp = BARRIERS[b.get("type", "wbeam")]
    s0, s1 = max(b.get("s0", 0), a0), min(b.get("s1", surf.length), a1)
    if s1 - s0 < .3:
        return
    side = b.get("side", "right")
    if side == "median":
        i = next((i for i, q in enumerate(surf.strips) if q["kind"] == "median"), None)
        if i is None:
            return
        q = surf.strips[i]
        sg, u_of = 1, lambda s: surf.c.lerp((q["L"] + q["R"]) / 2, s) + b.get("offset", 0.0)
    else:
        sg = 1 if side == "right" else -1
        cum = surf.side_t[side]["cum"][4 if b.get("at") == "path" else 3]
        u_of = lambda s: sg * (surf.c.lerp(cum, s) + b.get("offset", .35))
    S = stations(surf, s0, s1, min(lod + 1, 2))
    B0, B1 = b.get("s0", 0), b.get("s1", surf.length)
    drop = None
    if b.get("sink", b.get("type", "wbeam") == "wbeam"):
        f = lambda s: .8 * (smooth(1 - (s - B0) / 7) * (B0 > 1) + smooth(1 - (B1 - s) / 7) * (B1 < surf.length - 1))
        S = np.unique(np.r_[S, [x for x in np.r_[B0 + np.arange(0, 8), B1 - np.arange(0, 8)] if s0 < x < s1]])
        drop = f(S)
    lap = surf.seg.loop and B0 <= 1e-6 and B1 >= surf.length - 1e-6
    ends = (abs(s0 - B0) < 1e-6 and not lap, abs(s1 - B1) < 1e-6 and not lap)
    if "tubes" in sp:
        t = np.linspace(0, -2 * np.pi, 12, endpoint=False)
        for o, z, r in sp["tubes"]:
            sweep(surf, S, u_of, sg, np.stack([o + r * np.cos(t), z + r * np.sin(t)], -1), sp["mat"], m, drop, any(ends))
    else:
        sweep(surf, S, u_of, sg, sp["prof"], sp["mat"], m, drop, any(ends))
    if sp.get("post"):
        pitch = surf.period(sp["pitch"], B0, B1)
        for s in np.arange(math.ceil((s0 - B0) / pitch - 1e-9) * pitch + B0, s1 - 1e-6, pitch):
            d = 0.0 if drop is None else float(f(np.array(s)))
            if d < .7:
                M = at_road(surf, s, float(u_of(np.array(s))), turn=0 if sg > 0 else math.pi, tilt=False)
                M[2, 3] -= d
                inst.setdefault(sp["post"], []).append(M)


def furniture(surf, a, b, inst):
    seg = surf.seg
    studs = seg.studs
    if studs:
        for i in range(1, len(surf.strips)):
            l, r = surf.strips[i - 1], surf.strips[i]
            if l["kind"] != "lane" or r["kind"] != "lane":
                continue
            st = STYLES.get(seg.style) or STYLES["eu"]
            per = surf.period(sum(st["div"][2:]) if st["div"] else 12.0)
            for s in np.arange(math.ceil(a / per) * per - per * .25, b, per):
                if a <= s < b and surf.c.lerp(surf.link, s) < .3:
                    inst.setdefault("Stud", []).append(at_road(surf, s, float(surf.c.lerp(l["R"], s))))
    for t in seg.tunnels:                                   # studs run through the dark at a pitch locked to the join
        if t["role"] == "internal":
            continue
        reach = LINK["dark"] + LINK["taper"]
        for d in np.arange(LINK["reflector_pitch"] / 2, reach, LINK["reflector_pitch"]):
            s = surf.length - d if t["role"] == "link_out" else d
            if a <= s < b and t["s0"] <= s <= t["s1"] and surf.c.lerp(surf.link, s) > .35:
                e = surf.strips[surf.ego_i]
                for tab, o in ((e["L"], -.10), (e["R"], .10)):
                    inst.setdefault("Stud", []).append(at_road(surf, s, float(surf.c.lerp(tab, s)) + o))
    p = seg.posts
    if p:
        P0, P1 = p.get("s0", 0), p.get("s1", surf.length)
        gap = surf.period(p.get("spacing", 50), P0, P1)
        for s in np.arange(P0 + gap / 2, P1, gap):
            if a <= s < b and surf.c.lerp(surf.tunnel_w, s) < .01 and not surf.bridge_mask(s):
                for side, sg in (("left", -1), ("right", 1)):
                    q = surf.side(side, s)
                    if q["verge"] - q["path"] > .3:
                        M = at_road(surf, s, sg * (q["path"] + min(.5, (q["verge"] - q["path"]) * .6)), tilt=False)
                        inst.setdefault("Post_" + p.get("type", "eu"), []).append(M)


def chunks(surf, s_range=None, focus_s=None, size=CHUNK):
    """[(a, b, lod)]. Boundaries are fixed, so neighbouring chunks share the same edge vertices."""
    a, b = s_range or (0, surf.length)
    a, b = max(0.0, a), min(surf.length, b)
    n = max(1, round(surf.length / size))
    e = [x for x in np.linspace(0, surf.length, n + 1) if a < x < b]
    e = [a] + e + [b]
    if len(e) > 2 and e[1] - e[0] < 1:
        e.pop(1)
    if len(e) > 2 and e[-1] - e[-2] < 1:
        e.pop(-2)
    out = []
    for p, q in zip(e, e[1:]):
        d = 0 if focus_s is None else max(p - focus_s, focus_s - q, 0)
        out.append((float(p), float(q), 0 if d < 25 else 1 if d < 150 else 2))
    return out
