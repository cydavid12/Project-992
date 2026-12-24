"""Deterministic plant scatter with road clearance (numpy only, no bpy)."""
import json
import math
import numpy as np
from vegetation_data import SPECIES


class Placements:
    """Parallel arrays: species (str), variant, pos (N,3), yaw, scale, tilt (lean angle), tilt_dir."""
    FIELDS = ("species", "variant", "pos", "yaw", "scale", "tilt", "tilt_dir")

    def __init__(self, species=(), variant=(), pos=(), yaw=(), scale=(), tilt=(), tilt_dir=()):
        self.species = np.asarray(species, dtype=object)
        self.variant = np.asarray(variant, dtype=int)
        self.pos = np.asarray(pos, dtype=float).reshape(-1, 3)
        self.yaw, self.scale, self.tilt, self.tilt_dir = (np.asarray(a, dtype=float) for a in (yaw, scale, tilt, tilt_dir))
        if any(len(getattr(self, f)) != len(self.pos) for f in self.FIELDS):
            raise ValueError("Placements: field lengths differ")

    def __len__(self):
        return len(self.pos)

    def __add__(self, o):
        return Placements(*(np.concatenate([getattr(self, f), getattr(o, f)]) for f in self.FIELDS))

    def filter(self, mask):
        return Placements(*(getattr(self, f)[mask] for f in self.FIELDS))

    def spec(self, field):
        return np.array([SPECIES[s][field] for s in self.species], dtype=float)

    def save(self, path):
        d = {f: getattr(self, f).tolist() if f == "species" else np.round(getattr(self, f), 4).tolist() for f in self.FIELDS}
        with open(path, "w") as fh:
            json.dump(d, fh)

    @classmethod
    def load(cls, path):
        with open(path) as fh:
            return cls(**json.load(fh))


def resample_centreline(points, step=2.0):
    """Centripetal Catmull-Rom through the control points, then even spacing of about `step` metres."""
    p = np.asarray(points, float)
    if len(p) < 2:
        raise ValueError("centreline needs at least two points")
    p = p[np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > 1e-6]]
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for a, b, c, d in zip(q[:-3], q[1:-2], q[2:-1], q[3:]):
        t0 = 0.0
        t1 = t0 + math.sqrt(np.linalg.norm(b - a))
        t2 = t1 + math.sqrt(np.linalg.norm(c - b))
        t3 = t2 + math.sqrt(np.linalg.norm(d - c))
        n = max(2, int(np.linalg.norm(c - b) / min(step, 1.0)) + 1)
        t = np.linspace(t1, t2, n, endpoint=False)[:, None]
        A1 = (t1 - t) / (t1 - t0) * a + (t - t0) / (t1 - t0) * b
        A2 = (t2 - t) / (t2 - t1) * b + (t - t1) / (t2 - t1) * c
        A3 = (t3 - t) / (t3 - t2) * c + (t - t2) / (t3 - t2) * d
        B1 = (t2 - t) / (t2 - t0) * A1 + (t - t0) / (t2 - t0) * A2
        B2 = (t3 - t) / (t3 - t1) * A2 + (t - t1) / (t3 - t1) * A3
        out.append((t2 - t) / (t2 - t1) * B1 + (t - t1) / (t2 - t1) * B2)
    fine = np.vstack(out + [p[-1:]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))]
    at = np.linspace(0, s[-1], max(2, int(round(s[-1] / step)) + 1))
    return np.stack([np.interp(at, s, fine[:, k]) for k in range(3)], 1)


def nearest_on_polyline(xy, line, extra=None, chunk=2048):
    """Horizontal distance from points to a 3D polyline. Returns (distance, index of segment, fraction, z[, extra])."""
    line, xy = np.asarray(line, float), np.asarray(xy, float).reshape(-1, 2)
    a, d = line[:-1, :2], np.diff(line[:, :2], axis=0)
    L2 = np.maximum((d ** 2).sum(1), 1e-12)
    dist, idx, frac = np.empty(len(xy)), np.empty(len(xy), int), np.empty(len(xy))
    for i in range(0, len(xy), chunk):
        r = xy[i:i + chunk, None, :] - a[None]
        f = np.clip((r * d).sum(2) / L2, 0, 1)
        D = ((r - f[..., None] * d) ** 2).sum(2)
        j = D.argmin(1)
        k = np.arange(len(j))
        dist[i:i + chunk], idx[i:i + chunk], frac[i:i + chunk] = np.sqrt(D[k, j]), j, f[k, j]
    out = [dist, idx, frac, line[idx, 2] + frac * (line[idx + 1, 2] - line[idx, 2])]
    if extra is not None:
        e = np.broadcast_to(np.asarray(extra, float), (len(line),))
        out.append(np.maximum(e[idx], e[idx + 1]))
    return out


def in_polygon(xy, poly):
    x, y = np.asarray(xy, float).T
    inside = np.zeros(len(x), bool)
    p = np.asarray(poly, float)
    for (x0, y0), (x1, y1) in zip(p[:, :2], np.roll(p, -1, 0)[:, :2]):
        if y0 != y1:
            inside ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    return inside


def _edge_distance(xy, poly):
    p = np.asarray(poly, float)[:, :2]
    ring = np.c_[np.vstack([p, p[:1]]), np.zeros(len(p) + 1)]
    return nearest_on_polyline(xy, ring)[0]


class RoadGuard:
    def __init__(self, roads, clearance=1.0, headroom=4.8, keepouts=(), view_corridors=()):
        self.roads = []
        for line, half in roads:
            line = np.asarray(line, float)
            if line.ndim != 2 or line.shape[1] != 3 or len(line) < 2:
                raise ValueError("RoadGuard: each centreline must be (N>=2, 3)")
            half = np.asarray(half, float)
            if half.ndim and len(half) != len(line):
                raise ValueError("RoadGuard: half width must be a number or one value per point")
            self.roads.append((line, half))
        self.clearance, self.headroom = clearance, headroom
        self.keepouts, self.view_corridors = list(keepouts), list(view_corridors)

    def _bad(self, P):
        bad = np.zeros(len(P), bool)
        if not len(P):
            return bad
        xy, z, s = P.pos[:, :2], P.pos[:, 2], P.scale
        trunk, crown = P.spec("trunk_radius") * s, P.spec("crown_radius") * s
        base, top = P.spec("canopy_base") * s, z + P.spec("height") * s
        # Lean moves the crown sideways and lowers it slightly.
        crown = crown + np.sin(np.abs(P.tilt)) * P.spec("height") * s
        for line, half in self.roads:
            # Check every road segment in reach, not only the nearest, so stacked hairpins are covered.
            for lo in range(0, len(line) - 1, 24):
                hi = min(lo + 25, len(line))
                seg, h = line[lo:hi], half if half.ndim == 0 else half[lo:hi]
                hm = float(np.max(h)) + self.clearance
                m0, m1 = seg[:, :2].min(0) - hm, seg[:, :2].max(0) + hm
                reach = (crown + trunk)[:, None]
                near = np.flatnonzero(np.all((xy + reach >= m0) & (xy - reach <= m1), 1) & ~bad)
                if not len(near):
                    continue
                d, _, _, rz, w = nearest_on_polyline(xy[near], seg, extra=h)
                edge = d - w
                same = (top[near] > rz - 1.0) & (z[near] < rz + self.headroom + 2.0)
                hit = edge < self.clearance + trunk[near]
                low = (edge < crown[near]) & (z[near] + base[near] < rz + self.headroom)
                bad[near[same & (hit | low)]] = True
        for k in self.keepouts:
            if k[0] == "disc":
                bad |= np.hypot(xy[:, 0] - k[1], xy[:, 1] - k[2]) < k[3] + trunk
            elif k[0] == "poly":
                bad |= in_polygon(xy, k[1]) | (_edge_distance(xy, k[1]) < trunk)
            else:
                raise ValueError(f"unknown keepout {k[0]!r}")
        for eye, target, half in self.view_corridors:
            eye, target = np.asarray(eye, float), np.asarray(target, float)
            d, _, f, rz = nearest_on_polyline(xy, np.stack([eye, target]))
            # The corridor opens from a point at the eye to its full half width at the target.
            bad |= (d < half * np.maximum(f, 0.15) + crown) & (top > rz) & (f > 0) & (f < 1)
        return bad

    def violations(self, P):
        return np.flatnonzero(self._bad(P))

    def apply(self, P):
        return P.filter(~self._bad(P))


def _mix(mix):
    if isinstance(mix, str):
        mix = {mix: 1.0}
    names = list(mix)
    for n in names:
        if n not in SPECIES:
            raise KeyError(f"unknown plant {n!r}; choose from {sorted(SPECIES)}")
    w = np.array([mix[n] for n in names], float)
    if (w < 0).any() or w.sum() <= 0:
        raise ValueError("mix weights must be positive")
    return names, w / w.sum()


def _density(per_ha, per_m2):
    if (per_ha is None) == (per_m2 is None):
        raise ValueError("give exactly one of per_ha or per_m2")
    return per_m2 if per_m2 is not None else per_ha / 1e4


def _finish(rng, names, xyz, scale, lean=None):
    n = len(xyz)
    names = np.asarray(names, dtype=object)
    var = np.array([rng.integers(SPECIES[s]["variants"]) for s in names], int)
    lean = np.array([SPECIES[s]["lean"] for s in names]) if lean is None else np.full(n, lean)
    lo, hi = (scale, scale) if np.isscalar(scale) else scale
    # Skewed toward the lower end: natural stands hold more small plants than large ones.
    s = lo + (hi - lo) * rng.beta(2.0, 2.6, n)
    return Placements(names, var, xyz, rng.uniform(0, 2 * np.pi, n), s, np.abs(rng.normal(0, 1, n)).clip(0, 2.5) * lean, rng.uniform(0, 2 * np.pi, n))


def _value_noise(xy, cell, seed):
    """Smooth 0..1 lattice noise for clumping."""
    q = np.asarray(xy) / cell
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)

    def h(ix, iy):
        v = (ix * 374761393 + iy * 668265263 + int(seed) * 982451653) & 0xFFFFFFFF
        v = ((v ^ (v >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((v ^ (v >> 16)) & 0xFFFF) / 65535.0
    a, b = h(i[:, 0], i[:, 1]), h(i[:, 0] + 1, i[:, 1])
    c, d = h(i[:, 0], i[:, 1] + 1), h(i[:, 0] + 1, i[:, 1] + 1)
    return (a + (b - a) * f[:, 0]) * (1 - f[:, 1]) + (c + (d - c) * f[:, 0]) * f[:, 1]


def _thin(rng, xy, radius):
    """Greedy dart throwing on a grid. `radius` per point; pairs keep the mean of their radii."""
    if not len(xy) or np.max(radius) <= 0:
        return np.arange(len(xy))
    cell = float(np.max(radius))
    grid, keep = {}, []
    for i in rng.permutation(len(xy)):
        cx, cy = int(math.floor(xy[i, 0] / cell)), int(math.floor(xy[i, 1] / cell))
        ok = True
        for gx in (cx - 1, cx, cx + 1):
            for gy in (cy - 1, cy, cy + 1):
                for j in grid.get((gx, gy), ()):
                    r = 0.5 * (radius[i] + radius[j])
                    if (xy[i, 0] - xy[j, 0]) ** 2 + (xy[i, 1] - xy[j, 1]) ** 2 < r * r:
                        ok = False
                        break
                if not ok:
                    break
            if not ok:
                break
        if ok:
            grid.setdefault((cx, cy), []).append(i)
            keep.append(i)
    return np.sort(np.array(keep, int))


def _populate(rng, xy, z_default, mix, scale, cluster, slope_max, min_spacing, height_fn, guard, seed):
    if cluster:
        n = 0.65 * _value_noise(xy, 23.0, seed) + 0.35 * _value_noise(xy, 7.0, seed + 1)
        ok = rng.random(len(xy)) < np.clip(1 - cluster + cluster * 2.2 * np.clip((n - 0.32) * 2.2, 0, 1), 0, 1)
        xy, z_default = xy[ok], z_default[ok]
    names, w = _mix(mix)
    pick = np.array(names, dtype=object)[rng.choice(len(names), len(xy), p=w)] if len(xy) else np.array([], dtype=object)
    z = z_default if height_fn is None else np.asarray(height_fn(xy[:, 0], xy[:, 1]), float)
    ok = np.isfinite(z)
    if slope_max is not None and height_fn is not None and len(xy):
        e = 0.5
        gx = np.asarray(height_fn(xy[:, 0] + e, xy[:, 1])) - np.asarray(height_fn(xy[:, 0] - e, xy[:, 1]))
        gy = np.asarray(height_fn(xy[:, 0], xy[:, 1] + e)) - np.asarray(height_fn(xy[:, 0], xy[:, 1] - e))
        ok &= np.arctan(np.hypot(gx, gy) / (2 * e)) <= slope_max
    P = _finish(rng, pick[ok], np.c_[xy[ok], z[ok]], scale)
    if guard is not None:
        P = guard.apply(P)
    r = np.full(len(P), float(min_spacing)) if min_spacing is not None else P.spec("spacing") * P.scale
    return P.filter(_thin(rng, P.pos[:, :2], r))


def _frame(line):
    line = np.asarray(line, float)
    if line.ndim != 2 or line.shape[1] != 3 or len(line) < 2:
        raise ValueError("centreline must be (N>=2, 3)")
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line[:, :2], axis=0), axis=1))]
    if np.any(np.diff(s) <= 0):
        raise ValueError("centreline has repeated points; run resample_centreline first")
    t = np.gradient(line[:, :2], s, axis=0)
    return line, s, t / np.linalg.norm(t, axis=1, keepdims=True)


def _at(line, s, t, q):
    p = np.stack([np.interp(q, s, line[:, k]) for k in range(3)], 1)
    d = np.stack([np.interp(q, s, t[:, k]) for k in range(2)], 1)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    return p, np.stack([-d[:, 1], d[:, 0]], 1)        # left normal


def _sides(side):
    if side not in ("both", "left", "right"):
        raise ValueError("side must be both, left or right")
    return {"both": (1, -1), "left": (1,), "right": (-1,)}[side]


def scatter_corridor(centreline, mix, per_ha=None, per_m2=None, offset=(3.0, 40.0), side="both", cluster=0.0, slope_max=None,
                     min_spacing=None, scale=(0.8, 1.2), height_fn=None, guard=None, seed=0):
    rng, dens = np.random.default_rng(seed), _density(per_ha, per_m2)
    line, s, t = _frame(centreline)
    lo, hi = offset
    if not 0 <= lo < hi:
        raise ValueError("offset must be 0 <= min < max")
    parts, zs = [], []
    for sg in _sides(side):
        n = rng.poisson(dens * s[-1] * (hi - lo))
        p, nrm = _at(line, s, t, rng.uniform(0, s[-1], n))
        o = rng.uniform(lo, hi, n)
        xy = p[:, :2] + nrm * (sg * o)[:, None]
        # On the inside of bends, far offsets fold back toward another part of the road: drop those.
        ok = nearest_on_polyline(xy, line)[0] >= lo - 0.05
        parts.append(xy[ok])
        zs.append(p[ok, 2])
    return _populate(rng, np.vstack(parts), np.concatenate(zs), mix, scale, cluster, slope_max, min_spacing, height_fn, guard, seed)


def scatter_polygon(poly, mix, per_ha=None, per_m2=None, cluster=0.0, slope_max=None, min_spacing=None, scale=(0.8, 1.2),
                    height_fn=None, guard=None, seed=0, z=0.0):
    rng, dens = np.random.default_rng(seed), _density(per_ha, per_m2)
    p = np.asarray(poly, float)
    lo, hi = p[:, :2].min(0), p[:, :2].max(0)
    xy = rng.uniform(lo, hi, (rng.poisson(dens * np.prod(hi - lo)), 2))
    xy = xy[in_polygon(xy, p)]
    return _populate(rng, xy, np.full(len(xy), float(z)), mix, scale, cluster, slope_max, min_spacing, height_fn, guard, seed)


def scatter_row(centreline, species, spacing, offset, side="both", jitter=0.3, gap=0.05, scale=(0.9, 1.1), align=False,
                height_fn=None, guard=None, seed=0):
    """Planted row. align=True turns local +X along the route (hedges, wall panels)."""
    rng = np.random.default_rng(seed)
    line, s, t = _frame(centreline)
    out = Placements()
    names, w = _mix(species)
    for sg in _sides(side):
        q = np.arange(spacing / 2, s[-1], spacing)
        q = q[rng.random(len(q)) >= gap]
        q = np.clip(q + rng.uniform(-jitter, jitter, len(q)), 0, s[-1])
        p, nrm = _at(line, s, t, q)
        xy = p[:, :2] + nrm * (sg * offset + rng.uniform(-0.3, 0.3, len(q)) * jitter)[:, None]
        z = p[:, 2] if height_fn is None else np.asarray(height_fn(xy[:, 0], xy[:, 1]), float)
        P = _finish(rng, np.array(names, dtype=object)[rng.choice(len(names), len(q), p=w)], np.c_[xy, z], scale)
        P.tilt *= 0.5       # planted and staked, straighter than wild stands
        if align:
            # Local -Y (the growing face of wall panels) points to the road on both sides.
            P.yaw = np.arctan2(nrm[:, 1] * sg, nrm[:, 0] * sg) - np.pi / 2
            P.tilt *= 0
        out = out + P
    return guard.apply(out) if guard is not None else out


def scatter_litter(trees, density=6.0, species="litter_broadleaf", spread=0.9, height_fn=None, guard=None, seed=0):
    """`density` = mean patches per tree at scale 1, thickest at the trunk base and thinning toward the crown edge."""
    rng = np.random.default_rng(seed)
    keep = trees.filter(np.array([SPECIES[s]["kind"] in ("broadleaf", "conifer") for s in trees.species], bool))
    n = rng.poisson(density * keep.scale ** 2)
    i = np.repeat(np.arange(len(keep)), n)
    r = keep.spec("trunk_radius")[i] * keep.scale[i] + (keep.spec("crown_radius") * keep.scale)[i] * spread * rng.random(len(i)) ** 0.9
    a = rng.uniform(0, 2 * np.pi, len(i))
    xy = keep.pos[i, :2] + np.c_[np.cos(a), np.sin(a)] * r[:, None]
    z = keep.pos[i, 2] if height_fn is None else np.asarray(height_fn(xy[:, 0], xy[:, 1]), float)
    P = _finish(rng, [species] * len(i), np.c_[xy, z], (0.6, 1.2))
    return guard.apply(P) if guard is not None else P


def place_one(species, xyz, yaw=0.0, scale=1.0, variant=0, guard=None):
    _mix(species)
    P = Placements([species], [variant % SPECIES[species]["variants"]], [xyz], [yaw], [scale], [0.0], [0.0])
    return guard.apply(P) if guard is not None else P


def assign_lod(P, camera_path, quality="final"):
    """LOD 0..3 by closest approach of the camera; -1 = beyond the species' useful range."""
    if camera_path is None:
        return np.ones(len(P), int)
    cam = np.atleast_2d(np.asarray(camera_path, float))
    if len(cam) == 1:
        cam = np.vstack([cam, cam + [1e-3, 0, 0]])
    d, _, _, cz = nearest_on_polyline(P.pos[:, :2], cam)
    top = P.pos[:, 2] + P.spec("height") * P.scale
    d = np.hypot(d, np.maximum(0, np.maximum(P.pos[:, 2] - cz, cz - top)))
    lod = np.zeros(len(P), int)
    k = 0.5 if quality == "draft" else 1.0
    for s in set(P.species):
        m = P.species == s
        for lim in SPECIES[s]["lod_distances"]:
            lod[m] += d[m] > lim * k * np.maximum(P.scale[m], 0.5)
        lod[m & (d > SPECIES[s]["max_distance"])] = -1
    return lod
