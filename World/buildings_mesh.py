"""Pure numpy mesh accumulator for the building kit (owner w25). No Blender import.

Part frame: origin on the wall plane, outward = -Y, X right as seen from outside, Z up.
Faces are counter-clockwise seen from outside. Coordinates in metres.
"""
import math
import numpy as np

ATTR_WIDTH = {"room_p": 3, "room_b": 3, "win_a": 3, "win_b": 3, "far_uv": 3, "far_a": 3, "far_b": 3, "tuv": 3}


def _orient_convex(v, faces):
    """Flip faces of a convex solid so they all point away from its centre."""
    c, out = v.mean(0), []
    for f in faces:
        p = v[list(f)]
        n = np.zeros(3)
        for i in range(len(p)):
            n += np.cross(p[i], p[(i + 1) % len(p)])
        out.append(tuple(f) if np.dot(n, p.mean(0) - c) > 0 else tuple(reversed(f)))
    return out


def _box_templates():
    corner = np.array([[i & 1, i >> 1 & 1, i >> 2 & 1] for i in range(8)], float)

    def ring(axis, s):
        a, b = [k for k in range(3) if k != axis]
        out = []
        for x, y in ((0, 0), (1, 0), (1, 1), (0, 1)):
            c = [0, 0, 0]
            c[axis], c[a], c[b] = s, x, y
            out.append(c[0] | c[1] << 1 | c[2] << 2)
        return out
    mains = [ring(a, s) for a in range(3) for s in (0, 1)]
    plain = _orient_convex(corner, mains)
    v = np.zeros((24, 3))
    for c in range(8):
        for a in range(3):
            v[c * 3 + a] = [corner[c][k] if k == a else (0.2 + 0.6 * corner[c][k]) for k in range(3)]
    faces = [[c * 3 + a // 2 for c in f] for a, f in enumerate(mains)]
    for ax in range(3):
        a, b = [k for k in range(3) if k != ax]
        for c in range(8):
            if not c >> ax & 1:
                e = c | 1 << ax
                faces.append([c * 3 + a, e * 3 + a, e * 3 + b, c * 3 + b])
    faces += [[c * 3, c * 3 + 1, c * 3 + 2] for c in range(8)]
    return corner, plain, _orient_convex(v, faces)


_CORNER, _BOX, _BEVBOX = _box_templates()
_HEXA = np.array([(0, 1, 2, 3), (4, 5, 6, 7)] + [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)])
_SIDE = {"-x": 0, "+x": 1, "-y": 2, "+y": 3, "-z": 4, "+z": 5}


class Mesh:
    def __init__(self):
        self.v, self.f, self.attr, self.n = [], [], {}, 0

    # -- core ---------------------------------------------------------------
    def add(self, verts, faces, mat, **attrs):
        v = np.asarray(verts, float).reshape(-1, 3)
        base, self.n = self.n, self.n + len(v)
        self.v.append(v)
        if isinstance(faces, np.ndarray):
            self.f.append((mat, (faces + base).ravel(), np.full(len(faces), faces.shape[1])))
        else:
            self.f.append((mat, np.array([i + base for f in faces for i in f], int),
                           np.array([len(f) for f in faces], int)))
        for k, a in attrs.items():
            a = np.broadcast_to(np.asarray(a, float), (len(v), ATTR_WIDTH[k]))
            self.attr.setdefault(k, []).append((base, a))
        return base

    def merge(self, other, pos=(0, 0, 0), yaw=0.0):
        c, s = math.cos(yaw), math.sin(yaw)
        r = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
        base, self.n = self.n, self.n + other.n
        self.v += [v @ r + np.asarray(pos, float) for v in other.v]
        self.f += [(m, l + base, z) for m, l, z in other.f]
        for k, chunks in other.attr.items():
            self.attr.setdefault(k, []).extend((o + base, a) for o, a in chunks)

    def arrays(self):
        """-> verts, loops, sizes, face material index, material names, {attr: per-vertex array}"""
        names = sorted({m for m, _, _ in self.f})
        idx = {m: i for i, m in enumerate(names)}
        v = np.concatenate(self.v) if self.v else np.zeros((0, 3))
        loops = np.concatenate([l for _, l, _ in self.f]) if self.f else np.zeros(0, int)
        sizes = np.concatenate([s for _, _, s in self.f]) if self.f else np.zeros(0, int)
        mats = np.concatenate([np.full(len(s), idx[m]) for m, _, s in self.f]) if self.f else np.zeros(0, int)
        attrs = {}
        for k, chunks in self.attr.items():
            a = np.zeros((len(v), ATTR_WIDTH[k]))
            for o, c in chunks:
                a[o:o + len(c)] = c
            attrs[k] = a
        return v, loops, sizes, mats, names, attrs

    def tris(self):
        return int(sum((s - 2).sum() for _, _, s in self.f))

    def bounds(self):
        v = np.concatenate(self.v)
        return v.min(0), v.max(0)

    # -- solids -------------------------------------------------------------
    def box(self, x0, x1, y0, y1, z0, z1, mat, bevel=0.0, skip=()):
        lo = np.array([min(x0, x1), min(y0, y1), min(z0, z1)], float)
        hi = np.array([max(x0, x1), max(y0, y1), max(z0, z1)], float)
        drop = {_SIDE[s] for s in skip}
        b = min(bevel, 0.45 * float((hi - lo).min()))
        if b < 5e-4:
            return self.add(lo + _CORNER * (hi - lo), [f for i, f in enumerate(_BOX) if i not in drop], mat)
        v = np.zeros((24, 3))
        for a in range(3):
            inset = np.full(3, b)
            inset[a] = 0
            v[a::3] = lo + inset + _CORNER * (hi - lo - 2 * inset)
        return self.add(v, [f for i, f in enumerate(_BEVBOX) if i not in drop], mat)

    def hexa(self, p, mat):
        """Convex solid from 4 bottom + 4 top points in matching ring order."""
        p = np.asarray(p, float)
        c = p[_HEXA]                                       # 6 x 4 corners; normal of a quad = cross of its diagonals
        a, b = c[:, 2] - c[:, 0], c[:, 3] - c[:, 1]
        o = c.mean(1) - p.mean(0)
        d = (a[:, 1] * b[:, 2] - a[:, 2] * b[:, 1]) * o[:, 0] + (a[:, 2] * b[:, 0] - a[:, 0] * b[:, 2]) * o[:, 1] + (a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) * o[:, 2]
        self.add(p, np.where(d[:, None] > 0, _HEXA, _HEXA[:, ::-1]), mat)

    def beam(self, p, q, w, h, mat, up=(0, 0, 1)):
        """Rectangular bar from p to q; w across, h along `up`."""
        p, q = np.asarray(p, float), np.asarray(q, float)
        d = q - p
        if np.linalg.norm(d) < 1e-6:      # a bar of no length: nothing to build (it used to leave invalid vertices)
            return
        d /= np.linalg.norm(d)
        s = np.cross(d, up)
        if np.linalg.norm(s) < 1e-4:
            s = np.cross(d, (0, 1, 0))
        s /= np.linalg.norm(s)
        u = np.cross(s, d)
        ring = [-s * w / 2 - u * h / 2, s * w / 2 - u * h / 2, s * w / 2 + u * h / 2, -s * w / 2 + u * h / 2]
        self.hexa([p + r for r in ring] + [q + r for r in ring], mat)

    def tube(self, pts, r, mat, n=8, caps=True):
        """Round bar through points; r may be a list for tapering."""
        pts = np.asarray(pts, float)
        rs = np.broadcast_to(np.asarray(r, float), (len(pts),))
        t = np.gradient(pts, axis=0) if len(pts) > 2 else np.repeat([pts[1] - pts[0]], 2, 0)
        a = np.arange(n) * 2 * math.pi / n
        v, prev = [], None
        for p, d, rr in zip(pts, t, rs):
            d = d / np.linalg.norm(d)
            ref = prev if prev is not None else ((0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0))
            s = np.asarray(ref, float) - d * np.dot(ref, d)
            s /= np.linalg.norm(s)
            prev = s
            v.append(p + rr * (np.outer(np.cos(a), s) + np.outer(np.sin(a), np.cross(d, s))))
        f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j)
             for i in range(len(pts) - 1) for j in range(n)]
        if caps:
            f += [tuple(range(n - 1, -1, -1)), tuple((len(pts) - 1) * n + j for j in range(n))]
        self.add(np.concatenate(v), f, mat)

    def lathe(self, prof, mat, n=24, at=(0, 0, 0)):
        """Revolve [(radius, z)] listed bottom to top around Z. Zero radii become poles."""
        a = np.arange(n) * 2 * math.pi / n
        v, rows = [], []
        for r, z in prof:
            if r < 1e-6:
                rows.append([len(v)] * n)
                v.append((0, 0, z))
            else:
                rows.append(list(range(len(v), len(v) + n)))
                v += [(r * math.cos(t), r * math.sin(t), z) for t in a]
        f = []
        for p, q in zip(rows, rows[1:]):
            for j in range(n):
                k = (j + 1) % n
                g = list(dict.fromkeys((p[j], p[k], q[k], q[j])))
                if len(g) > 2:
                    f.append(tuple(g))
        self.add(np.array(v) + np.asarray(at, float), f, mat)

    def cyl(self, x, y, z0, z1, r, mat, n=16, r1=None, caps=True):
        r1 = r if r1 is None else r1
        self.lathe(([(0, z0)] if caps else []) + [(r, z0), (r1, z1)] + ([(0, z1)] if caps else []), mat, n, (x, y, 0))

    # -- profile work -------------------------------------------------------
    def sweep(self, path, prof, mat, closed=True, caps=True):
        """Sweep profile [(out, z)] (listed bottom to top on the outside) along an XY path with mitred corners.
        The path runs left to right as seen from outside (counter-clockwise when closed)."""
        rings = [offset_path(path, o, closed) for o, _ in prof]
        n, k = len(path), len(prof)
        v = np.array([(x, y, z) for r, (_, z) in zip(rings, prof) for x, y in r])
        f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j)
             for i in range(k - 1) for j in range(n if closed else n - 1)]
        if not closed and caps and k > 2:
            f += [tuple(i * n for i in range(k)), tuple(i * n + n - 1 for i in range(k - 1, -1, -1))]
        self.add(v, f, mat)

    def cap(self, poly, z, mat, up=True):
        p = list(poly) if up else list(reversed(poly))
        self.add([(x, y, z) for x, y in p], [tuple(range(len(p)))], mat)

    def wall_poly(self, pts, y, mat, **attrs):
        """Flat outward-facing polygon in the XZ plane, pts [(x, z)] counter-clockwise from outside."""
        self.add([(x, y, z) for x, z in pts], [tuple(range(len(pts)))], mat, **attrs)

    def pane(self, pts, y, room, origin, mat="pane", cell=0.0):
        """Glass with a parallax room behind it. room = (W, H, D); origin = (left, floor) of the room."""
        rp = [(x - origin[0], z - origin[1], cell) for x, z in pts]
        self.wall_poly(pts, y, mat, room_p=rp, room_b=[room] * len(pts))

    def reveal(self, pts, y0, y1, mat):
        """Inward-facing liner of an opening, from y0 (front) to y1 (back)."""
        n = len(pts)
        v = [(x, y0, z) for x, z in pts] + [(x, y1, z) for x, z in pts]
        self.add(v, [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)], mat)

    def ring(self, outer, t, y0, y1, mat):
        """Frame of width t inside `outer`: front face at y0 and inner edge back to y1."""
        inner = offset_poly(outer, -t)
        n = len(outer)
        v = [(x, y0, z) for x, z in outer] + [(x, y0, z) for x, z in inner]
        self.add(v, [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)], mat)
        self.reveal(inner, y0, y1, mat)
        return inner


def offset_path(path, d, closed=True):
    """Offset an XY path outward (to the right of travel) by d with mitred joins."""
    p = np.asarray(path, float)
    if d == 0:
        return p
    n = len(p)
    e = np.roll(p, -1, 0) - p
    ln = np.linalg.norm(e, axis=1, keepdims=True)
    e = e / np.maximum(ln, 1e-9)
    nr = np.stack([e[:, 1], -e[:, 0]], 1)
    prev = np.roll(nr, 1, 0)
    if not closed:
        prev[0] = nr[0]
        nr[n - 1] = prev[n - 1]
    m = nr + prev
    return p + d * m / np.maximum(0.25, 0.5 * (m * m).sum(1, keepdims=True))


def offset_poly(pts, d):
    """Offset a counter-clockwise polygon; negative d shrinks it."""
    return [tuple(q) for q in offset_path(pts, d, True)]


def outline(kind, w, h, seg=12):
    """Opening outline [(x, z)] counter-clockwise from bottom-left; bottom at z=0, centred on x=0."""
    a = w / 2
    if kind == "arched":
        r = min(a, h * 0.6)
        zc = h - r
        top = [(a * math.cos(t), zc + r * math.sin(t)) for t in np.linspace(0, math.pi, seg + 1)]
    elif kind == "segmental":
        rise = 0.16 * w
        R = (a * a + rise * rise) / (2 * rise)
        t0 = math.asin(a / R)
        top = [(R * math.sin(t), h - R + R * math.cos(t)) for t in np.linspace(t0, -t0, seg // 2 * 2 + 1)]
    elif kind == "pointed":
        # equilateral pointed arch: each side is an arc of radius w centred on the opposite springing
        rise = min(w * math.sqrt(3) / 2, 0.6 * h)
        k, zc, half = rise / (w * math.sqrt(3) / 2), h - rise, max(3, seg // 2)
        right = [(-a + w * math.cos(t), zc + k * w * math.sin(t)) for t in np.linspace(0, math.pi / 3, half + 1)]
        top = right + [(-x, z) for x, z in reversed(right[:-1])]
    else:
        top = [(a, h), (-a, h)]
    return [(-a, 0.0), (a, 0.0)] + [q for q in top if q[1] > 1e-6]


def height_at(pts, x):
    """Top of a convex outline at abscissa x."""
    best = 0.0
    n = len(pts)
    for i in range(n):
        (x0, z0), (x1, z1) = pts[i], pts[(i + 1) % n]
        if min(x0, x1) - 1e-9 <= x <= max(x0, x1) + 1e-9:
            best = max(best, max(z0, z1) if abs(x1 - x0) < 1e-9 else z0 + (z1 - z0) * (x - x0) / (x1 - x0))
    return best


def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def rounded_rect(x0, x1, y0, y1, r, seg=10, corners=(1, 1, 1, 1)):
    """Counter-clockwise from the front-left corner; `corners` picks front-left, front-right, back-right, back-left."""
    out = []
    for on, cx, cy, a0, c in zip(corners, (x0 + r, x1 - r, x1 - r, x0 + r), (y0 + r, y0 + r, y1 - r, y1 - r),
                                 (180, 270, 0, 90), rect(x0, x1, y0, y1)):
        if on:
            out += [(cx + r * math.cos(math.radians(a0 + 90 * i / seg)), cy + r * math.sin(math.radians(a0 + 90 * i / seg)))
                    for i in range(seg + 1)]
        else:
            out.append(c)
    return out
