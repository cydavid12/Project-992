"""Makes the picture between two rendered ones from their depth, object index and exact camera and object positions.

Every pixel of both neighbours is moved to where its surface is at the middle time, which gives the depth map of the missing frame; each of its
pixels then fetches its colour from both neighbours and drops the one where the point was hidden. Where the two then disagree, the light on
the ground may belong to a vehicle instead (contact shadow, lamp glow, reflection of the car in a wet road): that is tried second and used where it
fits better. Other reflections and falling drops follow neither and are only cross-faded. numpy only.
"""
import numpy as np

FAR, NEAR = 2.0e4, 0.02
_SCALE = 65535 / np.log(FAR / NEAR)
SPOKE = 2 * np.pi / 7  # the wheel looks the same again after this angle


def encode_depth(z):
    """Logarithmic 16 bit: 0.02 % steps from 2 cm to 20 km."""
    z = np.clip(np.nan_to_num(z, nan=FAR, posinf=FAR), NEAR, FAR)
    return np.round(np.log(z / NEAR) * _SCALE).astype(np.uint16)


def decode_depth(q):
    return (NEAR * np.exp(np.arange(65536, dtype=np.float64) / _SCALE)).astype(np.float32)[q]


class Frame:
    """`rgb` float32 0..1 display values; `shift` moves the frame's world, e.g. one lap on."""

    def __init__(self, rgb, data, shift=None):
        self.rgb, self.z, self.k = rgb, decode_depth(data["z"]), data["k"]
        S = np.eye(4) if shift is None else shift
        self.cam, self.proj = S @ data["cam"], data["proj"]
        self.mats = {str(n): S @ m for n, m in zip(data["names"], data["mats"]) if str(n)}
        self.ids = {int(i): str(n) for i, n in zip(data["ids"], data["names"]) if str(n)}


def _quat(R):
    """Rotation matrix to quaternion through the symmetric eigenproblem: stable for every angle."""
    a = R
    K = np.array([[a[0, 0] - a[1, 1] - a[2, 2], 0, 0, 0], [a[0, 1] + a[1, 0], a[1, 1] - a[0, 0] - a[2, 2], 0, 0],
                  [a[0, 2] + a[2, 0], a[1, 2] + a[2, 1], a[2, 2] - a[0, 0] - a[1, 1], 0],
                  [a[2, 1] - a[1, 2], a[0, 2] - a[2, 0], a[1, 0] - a[0, 1], a[0, 0] + a[1, 1] + a[2, 2]]]) / 3
    return np.linalg.eigh(K)[1][:, 3]


def middle(A, B):
    """Halfway between two transforms: straight line and shortest turn; scale from A."""
    s = np.linalg.norm(A[:3, :3], axis=0)
    p, q = _quat(A[:3, :3] / s), _quat(B[:3, :3] / np.linalg.norm(B[:3, :3], axis=0))
    q = p + (q if p @ q >= 0 else -q)
    x, y, z, w = q / np.linalg.norm(q)
    M = np.eye(4)
    M[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                          [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                          [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * s
    M[:3, 3] = (A[:3, 3] + B[:3, 3]) / 2
    return M


def _settle_wheels(f, g):
    """A fast wheel is a smeared disc, fixed to its hub; a slow one turns by less than half a spoke gap."""
    for n in [n for n in f.mats if n.startswith("P992_Spin_")]:
        hub = n.replace("Spin", "Hub")
        if n not in g.mats or hub not in f.mats or hub not in g.mats:
            continue
        a, b = (np.linalg.inv(x.mats[hub]) @ x.mats[n] for x in (f, g))
        R = a[:3, :3].T @ b[:3, :3] / max(np.linalg.norm(a[:3, 0]), 1e-9) / max(np.linalg.norm(b[:3, 0]), 1e-9)
        if abs(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1))) > SPOKE / 2 - .02:
            f.mats[n], g.mats[n] = f.mats[hub], g.mats[hub]


def _rays(proj, w, h, step=1):
    x = ((np.arange(0, w, step, dtype=np.float32) + .5) / w * 2 - 1 + proj[0, 2]) / proj[0, 0]
    y = (1 - (np.arange(0, h, step, dtype=np.float32) + .5) / h * 2 + proj[1, 2]) / proj[1, 1]
    return x.astype(np.float32), y.astype(np.float32)[:, None]


def _move(rx, ry, z, k, table, proj, w, h):
    """Pixel position and depth after the 4x4 of each pixel's index. Returns pixel centres in continuous pixels."""
    X, Y = rx * z, ry * z
    table, one = table.astype(np.float32), k.size > 0 and k.min() == k.max()
    T = lambda i, j: table[k.flat[0], i, j] if one else table[:, i, j].take(k)
    x = T(0, 0) * X + T(0, 1) * Y - T(0, 2) * z + T(0, 3)
    y = T(1, 0) * X + T(1, 1) * Y - T(1, 2) * z + T(1, 3)
    d = -(T(2, 0) * X + T(2, 1) * Y - T(2, 2) * z + T(2, 3))
    d = np.where(d > NEAR, d, np.float32(1e-3))
    u = ((x * proj[0, 0] / d - proj[0, 2]) + 1) * w / 2
    v = (1 - (y * proj[1, 1] / d - proj[1, 2])) * h / 2
    return u, v, d


def _texels(im):
    """The picture as one 16-byte item per pixel, which numpy fetches much faster than three separate floats."""
    a = np.zeros(im.shape[:2] + (4,), np.float32)
    a[..., :3] = im
    return a.view(np.complex128)[..., 0]


def _cubic(im, u, v):
    """Catmull-Rom lookup in _texels(), clamped at the border: keeps in-between frames as sharp as rendered ones."""
    h, w = im.shape
    x, y = u - .5, v - .5
    i, j = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    fx, fy = x - i, y - j
    def weights(t):
        return (((-.5 * t + 1) * t - .5) * t, (1.5 * t - 2.5) * t * t + 1, ((-1.5 * t + 2) * t + .5) * t, (.5 * t - .5) * t * t)
    wx, wy = weights(fx), weights(fy)
    flat, out = im.reshape(-1), np.zeros(u.shape + (4,), np.float32)
    fetch = lambda q: flat.take(q).view(np.float32).reshape(q.shape + (4,))
    cols = [np.clip(i + a - 1, 0, w - 1) for a in range(4)]
    wx, wy = ([t.astype(np.float32)[..., None] for t in q] for q in (wx, wy))
    for b in range(4):
        row = np.clip(j + b - 1, 0, h - 1) * w
        line = fetch(row + cols[0])
        line *= wx[0]
        for a in range(1, 4):
            q = fetch(row + cols[a])
            q *= wx[a]
            line += q
        line *= wy[b]
        out += line
    return out[..., :3]


def _soft(m, r=2):
    """Small box blur."""
    for ax in (0, 1):
        n = m.shape[ax]
        c = np.cumsum(np.concatenate([np.repeat(np.take(m, [0], ax), r + 1, ax), m, np.repeat(np.take(m, [n - 1], ax), r, ax)], ax), axis=ax, dtype=np.float64)
        m = ((np.take(c, range(2 * r + 1, n + 2 * r + 1), ax) - np.take(c, range(0, n), ax)) / (2 * r + 1)).astype(np.float32)
    return m


def between(A, B, rows=32, full=None, depth=False):
    """Display-referred float32 picture halfway between A and B. `full` is the width of the whole picture when A and B are cut-outs of it.
    With `depth` also its depth in metres at half size."""
    h, w, _ = A.rgb.shape
    _settle_wheels(A, B)
    cam, proj = middle(A.cam, B.cam), (A.proj + B.proj) / 2
    view = np.linalg.inv(cam)
    shared = sorted(set(A.mats) & set(B.mats))
    number = {n: i + 1 for i, n in enumerate(shared)}     # common numbering; anything only in one frame counts as ground
    mid = {n: middle(A.mats[n], B.mats[n]) for n in shared}
    to_mid, to_src, idx = [], [], []
    for f in (A, B):
        lut = np.zeros(256, np.uint8)
        for i, n in f.ids.items():
            lut[i] = number.get(n, 0)
        idx.append(lut[f.k])
        fwd = np.stack([view @ f.cam] + [view @ mid[n] @ np.linalg.inv(f.mats[n]) @ f.cam for n in shared])
        to_mid.append(fwd[:, :3])
        to_src.append(np.linalg.inv(fwd)[:, :3])
    # 1. depth and index of the missing frame, at half size: far points first, near ones overwrite them
    hw, hh = (w + 1) // 2, (h + 1) // 2
    cell, dep, ind = [], [], []
    for f, k, T in zip((A, B), idx, to_mid):
        rx, ry = _rays(f.proj, w, h, 2)
        u, v, d = _move(rx, ry, f.z[::2, ::2], k[::2, ::2], T, proj, w, h)
        i, j = np.floor(u / 2).astype(np.int64), np.floor(v / 2).astype(np.int64)
        ok = (i >= 0) & (i < hw) & (j >= 0) & (j < hh) & (d > 2 * NEAR)
        cell.append((j * hw + i)[ok]); dep.append(d[ok]); ind.append(k[::2, ::2][ok])
    cell, dep, ind = map(np.concatenate, (cell, dep, ind))
    order = np.argsort(-dep, kind="stable")
    zm, km = np.zeros(hw * hh, np.float32), np.zeros(hw * hh, np.uint8)
    zm[cell[order]], km[cell[order]] = dep[order], ind[order]
    zm, km = zm.reshape(hh, hw), km.reshape(hh, hw)
    for _ in range(64):                                   # gaps take the farther neighbour: what was hidden lies behind
        if (zm > 0).all():
            break
        z, k = zm.copy(), km.copy()
        for ax, s in ((0, 1), (0, -1), (1, 1), (1, -1)):
            zz, kk = np.roll(zm, s, ax), np.roll(km, s, ax)
            edge = [slice(None)] * 2
            edge[ax] = 0 if s == 1 else -1
            zz[tuple(edge)] = 0
            take = (zm == 0) & (zz > z)
            z[take], k[take] = zz[take], kk[take]
        zm, km = z, k
    zm[zm == 0] = FAR
    # 2. colours from both sides
    rx, ry = _rays(proj, w, h)
    cols, seen = [np.empty_like(A.rgb), np.empty_like(A.rgb)], [np.empty((h, w), np.float32) for _ in "ab"]
    texels = [_texels(f.rgb) for f in (A, B)]
    outside, xs = [np.empty((h, w), bool) for _ in "ab"], np.arange(w) // 2
    for y0 in range(0, h, rows):
        y1 = min(h, y0 + rows)
        z, k = zm[np.arange(y0, y1) // 2][:, xs], km[np.arange(y0, y1) // 2][:, xs]
        for n, (f, fk, T) in enumerate(zip((A, B), idx, to_src)):
            u, v, d = _move(rx, ry[y0:y1], z, k, T, f.proj, w, h)
            inside = (u >= 0) & (u < w) & (v >= 0) & (v < h)
            u, v = np.clip(u, 0, w - .001), np.clip(v, 0, h - .001)
            i, j = u.astype(np.int32), v.astype(np.int32)
            there = f.z[j, i]
            seen[n][y0:y1] = inside & (fk[j, i] == k) & (np.abs(there - d) < .04 * d + .03)
            cols[n][y0:y1] = _cubic(texels[n], u, v)
            outside[n][y0:y1] = ~inside
    for n in (0, 1):                                      # beyond the picture's edge there is nothing to compare or mix
        only = outside[n] & ~outside[1 - n]
        cols[n][only] = cols[1 - n][only]
    a, b = (_soft(s) + 1e-3 for s in seen)
    a *= seen[0] + 1e-2
    b *= seen[1] + 1e-2
    t = (b / (a + b))[..., None]
    out = cols[0] * (1 - t) + cols[1] * t
    if "P992_Body" in number:
        _carried_light(out, cols, A, B, idx, to_src, number, zm, km, rx, ry, proj, full or w, texels)
    out = np.clip(out, 0, 1)
    return (out, zm) if depth else out


def _differ(a, b, r):
    """How much two pictures differ once fine texture is averaged away."""
    d = np.stack([_soft(a[..., c] - b[..., c], r) for c in range(3)], -1)
    return _soft(np.abs(d).max(-1), r)


def _carried_light(out, cols, A, B, idx, to_src, number, zm, km, rx, ry, proj, full, texels):
    """Second guess, in place: light that travels with the nearest vehicle rather than with the ground it falls on."""
    h, w, _ = out.shape
    r = max(1, full // 480)
    first = _differ(cols[0], cols[1], r)
    y, x = np.nonzero(first > .004)
    if not len(y):
        return
    near = km[::4, ::4].copy()                            # vehicle within about 6 % of the width, otherwise the own car
    car = number["P992_Body"]
    for n, i in number.items():
        if n.startswith("P992_"):
            near[near == i] = car
    for _ in range(max(1, full // 64)):
        for ax, s in ((0, 1), (0, -1), (1, 1), (1, -1)):
            m = np.roll(near, s, ax)
            near = np.where(near == 0, m, near)
    near[near == 0] = car
    z, k = zm[y // 2, x // 2], near[y // 8, x // 8]
    alt, ok = [out.copy(), out.copy()], np.ones(len(y), bool)
    for f, im, T, dst in zip((A, B), texels, to_src, alt):
        for i in range(0, len(y), 1 << 15):               # small blocks stay in the processor's cache
            q = slice(i, i + (1 << 15))
            u, v, _ = _move(rx[x[q]], ry[y[q], 0], z[q], k[q], T, f.proj, w, h)
            ok[q] &= (u >= 0) & (u < w) & (v >= 0) & (v < h)
            dst[y[q], x[q]] = _cubic(im, np.clip(u, 0, w - .001), np.clip(v, 0, h - .001))
    e1, e2 = first[y, x], _differ(alt[0], alt[1], r)[y, x]
    step = lambda q, lo, hi: (lambda t: t * t * (3 - 2 * t))(np.clip((q - lo) / (hi - lo), 0, 1))
    use = (step(e1 / (e1 + e2 + 1e-6), .55, .75) * step(e1, .004, .015) * ok)[:, None]
    out[y, x] = out[y, x] * (1 - use) + (alt[0][y, x] + alt[1][y, x]) / 2 * use
