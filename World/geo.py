"""Real places in local metres. Needs only numpy (works inside Blender). Data: python3 World/geo_fetch.py <place>. See GEO_API.md."""
import json
import math
import os

import numpy as np

CACHE = os.environ.get("P992_GEO", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cache", "geo"))


def _sample(g, xy):
    xy = np.asarray(xy, float)
    z = g["z"]
    c = np.clip((xy[..., 0] - g["x0"]) / g["step"], 0, z.shape[1] - 1.001)
    r = np.clip((xy[..., 1] - g["y0"]) / g["step"], 0, z.shape[0] - 1.001)
    i, j = r.astype(int), c.astype(int)
    u, v = r - i, c - j
    return z[i, j] * (1 - u) * (1 - v) + z[i + 1, j] * u * (1 - v) + z[i, j + 1] * (1 - u) * v + z[i + 1, j + 1] * u * v


class Place:
    """x east, y north, z above sea level; the origin is the start of the drive.

    terrain   list of grids, finest first: {x0, y0, step, z[row = north, col = east]}
    buildings dicts: rings [[outer], [hole]..], ground [min, max], height, height_from, kind, name, mesh (key for .mesh) ...
    roads     dicts: xy, kind, lanes, oneway (1 along xy, -1 against, 0 both), width, bridge, tunnel, name ...
    water     mapped water areas; lines, areas, points: all other mapped things with their OpenStreetMap tags
    """

    def __init__(self, slug, chapter=None):
        if chapter is None and ":" in slug:
            slug, chapter = slug.split(":")
        d = os.path.join(CACHE, slug, *([f"ch{int(chapter):02d}"] if chapter else []))
        if not os.path.exists(os.path.join(d, "place.json")):
            raise FileNotFoundError(f"no data for {slug}: run python3 World/geo_fetch.py {slug}{':' + str(chapter) if chapter else ''}")
        self.slug = slug
        self.__dict__.update({k: v for k, v in json.load(open(os.path.join(d, "place.json"))).items()})
        self._npz = np.load(os.path.join(d, "place.npz"))
        self.meshes = sorted({k[2:-2] for k in self._npz.files if k.startswith("m_")})
        self.terrain = []
        while f"t{len(self.terrain)}_z" in self._npz.files:
            i = len(self.terrain)
            x0, y0, st = self._npz[f"t{i}_m"].tolist()
            self.terrain.append({"x0": x0, "y0": y0, "step": st, "z": self._npz[f"t{i}_z"]})
        self.path = np.array(self.route["xyz"])
        self.s = np.r_[0, np.cumsum(np.hypot(*np.diff(self.path[:, :2], axis=0).T))]
        self.length = float(self.s[-1])

    def mesh(self, key):
        """(vertices, triangles, code per triangle). Building codes: 1 roof, 2 wall, 3 ground, 0 unknown."""
        return self._npz[f"m_{key}_v"], self._npz[f"m_{key}_f"], self._npz[f"m_{key}_c"]

    def height(self, xy):
        """Ground height from the finest grid that covers each point."""
        xy = np.asarray(xy, float)
        out = _sample(self.terrain[-1], xy)
        for g in self.terrain[-2::-1]:
            ny, nx = g["z"].shape
            k = (xy[..., 0] >= g["x0"]) & (xy[..., 0] <= g["x0"] + g["step"] * (nx - 1)) & (xy[..., 1] >= g["y0"]) & (xy[..., 1] <= g["y0"] + g["step"] * (ny - 1))
            out = np.where(k, _sample(g, xy), out)
        return out

    def at(self, s, u=0.0):
        """Position (x, y, z) and yaw (radians, 0 = north, + left) at s metres along the drive, u metres to the right."""
        p = np.array([np.interp(s, self.s, self.path[:, i]) for i in range(3)])
        a, b = (np.array([np.interp(np.clip(s + e, 0, self.length), self.s, self.path[:, i]) for i in range(2)]) for e in (-4, 4))
        t = (b - a) / max(np.hypot(*(b - a)), 1e-9)
        return np.array([p[0] + t[1] * u, p[1] - t[0] * u, p[2]]), math.atan2(-t[0], t[1])

    def to_drive(self, xyz):
        """Turn local east/north coordinates into pack coordinates: origin at the start on the road, +Y along the first metres of the drive."""
        o, yaw = self.at(0)
        c, s = math.cos(-yaw), math.sin(-yaw)
        p = np.asarray(xyz, float) - (o if np.shape(xyz)[-1] == 3 else o[:2])
        q = p.copy()
        q[..., 0], q[..., 1] = c * p[..., 0] - s * p[..., 1], s * p[..., 0] + c * p[..., 1]
        return q

    def distance(self, xy):
        """(distance to the drive line, s of the nearest route point)."""
        xy = np.asarray(xy, float)
        flat = xy.reshape(-1, 2)
        d, k = np.empty(len(flat)), np.empty(len(flat), int)
        for i in range(0, len(flat), 20000):
            q = np.hypot(flat[i:i + 20000, None, 0] - self.path[None, :, 0], flat[i:i + 20000, None, 1] - self.path[None, :, 1])
            k[i:i + 20000] = q.argmin(1)
            d[i:i + 20000] = q.min(1)
        return d.reshape(xy.shape[:-1]), self.s[k].reshape(xy.shape[:-1])

    def benched(self, half=5.0, blend=9.0, i=0):
        """Copy of terrain grid i cut and filled to the road: level within `half` metres of the drive, blended over `blend` metres."""
        g = dict(self.terrain[i])
        ny, nx = g["z"].shape
        xy = np.stack(np.meshgrid(g["x0"] + g["step"] * np.arange(nx), g["y0"] + g["step"] * np.arange(ny)), -1)
        d, s = self.distance(xy)
        br = np.interp(s, self.s, np.array(self.route.get("bridge") or [0] * len(self.s), float)) > 0.5
        road = np.interp(s, self.s, self.path[:, 2])
        g["z"] = np.where(br & (d < half + blend), np.minimum(g["z"], road - 0.5), g["z"])    # under bridges only keep the ground below the deck
        d = np.where(br, 1e9, d)
        w = np.clip((half + blend - d) / blend, 0, 1)
        g["z"] = g["z"] * (1 - w) + w * road
        return g

    def tops(self, b):
        """(bottom z, top z) of a block building: from below its lowest ground to `height` above the mean ground,
        and never less than one storey (3 m) above its uphill side, so houses on steep slopes are not buried."""
        lo, hi = b["ground"]
        base = lo - 1.0 if not b.get("min_height") else (lo + hi) / 2 + b["min_height"]
        return base, max((lo + hi) / 2 + b["height"], hi + min(3.0, b["height"]))
