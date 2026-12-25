"""Depth maps for the Godot test: python3 bed_export.py iceland|miami|amalfi|fjord -> cache/ocean/bed_<name>.f32 (header: width, height, x0, z0, size_x, size_z as float32).
iceland is the scene's own coast; the others are plain test beaches, not the real places (those come from worldgen)."""
import math, os, sys
import numpy as np
import iceland_bake as I
from scipy import ndimage as ND


def save(name, z, x0, z0, sx, sz):
    h, w = z.shape; np.concatenate([np.array([w, h, x0, z0, sx, sz], "f4"), z.astype("f4").ravel()]).tofile(os.path.join(I.CACHE, "bed_%s.f32" % name)); print(name, z.shape, z.min(), z.max())


def test_bed(name, n=700, dx=2.0):
    x = (np.arange(n) + .5) * dx - n * dx / 2; X, Z = np.meshgrid(x, x); import terrain_core as T
    wob = 14 * np.sin(Z / 97) + 8 * np.sin(Z / 41 + 1) + 10 * T.fbm(X / 120, Z / 120, 3, seed=2); e = X + wob                              # sea on +x
    if name == "miami": return np.where(e > 0, -np.minimum(.018 * e + .10 * e ** .5, 9) + .35 * np.exp(-((e - 45) / 14) ** 2), np.minimum(-e * .05, 2.2)), dx
    if name == "amalfi": return np.where(e > 0, -np.minimum(.11 * e + .25 * e ** .5, 40), np.minimum(-e * .12, 5)) + 1.6 * np.clip(T.fbm(X / 22, Z / 22, 4, seed=5) - .15, 0, 1) * 3 * (np.abs(e) < 60), dx
    return np.where(e > 0, -np.minimum(.9 * e, 120), np.minimum(-e * .8, 60)), dx                                                         # fjord: rock wall


if __name__ == "__main__":
    for name in sys.argv[1:]:
        if name == "iceland":
            zb, dx, o, ang, step = I.bed(); x0, x1, y0, y1 = -500, 900, 0, 1800; X, Y = np.meshgrid(np.arange(x0, x1, 2.0) + 1, np.arange(y1, y0, -2.0) - 1); c, s = math.cos(ang), math.sin(ang); u, v = ((X - o[0]) * c + (Y - o[1]) * s) / dx - .5, (-(X - o[0]) * s + (Y - o[1]) * c) / dx - .5
            save(name, ND.map_coordinates(np.pad(zb, ((2, 2), (0, 0)), mode="wrap"), [v % zb.shape[0] + 2, np.clip(u, 0, zb.shape[1] - 1)], order=1), x0, -y1, x1 - x0, y1 - y0)
        else: z, dx = test_bed(name); save(name, z, -700, -700, 1400, 1400)
