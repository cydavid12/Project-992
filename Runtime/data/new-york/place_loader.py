"""Loader of place.json, times_square.json and route_real.json for any engine. numpy only, no Blender.

    from place_loader import Street
    s = Street(); s.to_lonlat([(0, 0)]); s.to_en([(0, 0)]); s.to_godot([(x, y, z)], origin=(lon, lat)); s.buildings; s.layout["screens"]

Street frame of both files: X metres west (right of travel), Y metres south along Seventh Avenue, Z up from the street (flat). X = 0 is the second lane from the east kerb."""
import json, math, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))


class Street:
    def __init__(self):
        rd = lambda n: json.load(open(f"{HERE}/{n}.json")); self.place = rd("place"); self.route = rd("route_real"); self.buildings = self.place["buildings"]
        p = HERE + "/times_square.json"; self.layout = rd("times_square") if os.path.exists(p) else {}
        g = self.place["georef"]; self.o, self.k, self.c, self.d, self.r, self.off = (np.array(g[q]) for q in ("lonlat0", "metres_per_degree", "centre_en", "south_axis_en", "west_axis_en", "x_offset"))

    def to_en(self, xy):
        """Street frame -> metres east and north of georef.lonlat0."""
        q = np.asarray(xy, float); return self.c + (q[..., :1] + self.off) * self.r + q[..., 1:2] * self.d

    def to_lonlat(self, xy):
        return self.to_en(xy) / self.k + self.o

    def from_lonlat(self, ll):
        q = (np.asarray(ll, float) - self.o) * self.k - self.c; return np.stack([q @ self.r - self.off, q @ self.d], -1)

    def to_godot(self, xyz, origin):
        """Street frame -> Godot axes (x east, y up, z south) in metres from origin (lon, lat)."""
        q = np.asarray(xyz, float); en = self.to_en(q[..., :2]) - (np.asarray(origin, float) - self.o) * self.k; return np.stack([en[..., 0], q[..., 2], -en[..., 1]], -1)
