"""Depth map of a real place for the ocean, from the same land outline worldgen builds its tiles from.
    python3 Runtime/worldgen/wg_import.py miami && python3 Runtime/ocean/bed_from_world.py miami [folder of world.json]
Writes ocean_bed.f32 (format: API.md). The land heights are worldgen's; the depths are NOT surveyed: beaches get an equilibrium profile with one sand bar,
walled bays a flat bottom. Second channel: exposure to the ocean swell, 0 in the bay, 1 on the open coast."""
import math, os, sys
import numpy as np
from scipy import ndimage as ND
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [os.path.join(ROOT, "Runtime", "worldgen"), os.path.join(ROOT, "World")]


def dean(d, A, bar, at, w, deep, cut=.02):
    return -np.minimum(A * d ** (2 / 3) * (1 - np.exp(-d / 4)) + cut * np.minimum(d, 12), deep) + bar * np.exp(-((d - at) / w) ** 2)


def miami():
    import wg_ground as G
    from rasterio.features import rasterize
    from rasterio.transform import from_origin
    g = G.Ground("miami"); st = 2.0; x0, y0, x1, y1 = g.box[0] - 300, g.box[1] - 300, g.box[2] + 1100, g.box[3] + 300; X, Y = np.meshgrid(np.arange(x0 + st / 2, x1, st), np.arange(y1 - st / 2, y0, -st)); tr = from_origin(x0, y1, st, st)
    ras = lambda p: rasterize([(p, 1)], X.shape, transform=tr, fill=0).astype(bool)
    land, beach = ras(g.land), ras(g.beach.buffer(6)); d, ix = ND.distance_transform_edt(~land, sampling=st, return_indices=True); from_beach = beach[ix[0], ix[1]]
    z = g.H(np.stack([np.clip(X, g.box[0] - 250, g.box[2] + 250), np.clip(Y, g.box[1] - 250, g.box[3] + 250)], -1)) if not hasattr(g.H, "at") else g.H.at(X, Y); mix = ND.gaussian_filter((from_beach & (X > 3000)).astype(float), 12); s = np.arange(X.shape[0])[:, None] * st; bar = .7 * (1 + .5 * np.sin(s / 57) * np.sin(s / 131 + 1))
    sea = .30 + dean(np.maximum(d - 5, 0), .105, bar, 75 + 14 * np.sin(s / 88), 20, 7.5, .03); bay = -np.minimum(1.6 + .06 * d, 3.6); w = np.where(land, z, sea * mix + bay * (1 - mix)); return w, mix, x0, -y1, st


if __name__ == "__main__":
    slug = sys.argv[1]; z, ex, x0, z0, st = dict(miami=miami)[slug](); out = os.path.join(sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "cache", "ocean", slug), "ocean_bed.f32"); os.makedirs(os.path.dirname(out), exist_ok=True); h, w = z.shape
    np.concatenate([np.array([w, h, x0, z0, w * st, h * st], "f4"), np.stack([z, ex], -1).astype("f4").ravel()]).tofile(out); print(out, z.shape, "%.1f..%.1f m, %.0f MB" % (z.min(), z.max(), os.path.getsize(out) / 1e6))
