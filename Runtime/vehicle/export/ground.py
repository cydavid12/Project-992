"""Soft dark patch a car leaves on the road under it (sky light only): python3 ground.py DIR OUT.png
The open sky above each point of the road is measured against the finished car with rays. Used as a decal, so the car never floats."""
import json, os, sys
import numpy as np
from cull import G, init
X, Y = 1.7, 3.2                          # half size of the patch, metres, about the middle of the wheelbase


def main(d, out, nx=136, rays=160):
    import cv2
    Z = np.load(os.path.join(d, "L1.npz")); J = json.load(open(os.path.join(d, "raw.json"))); A = []
    for k in {k.rsplit("|", 1)[0] for k in Z.files}:
        n, c = k.split("|")
        if c != "glass" and len(Z[k + "|I"]):
            W = np.array(J["rig"][n]["world"]); A.append((Z[k + "|P"] @ W[:3, :3].T + W[:3, 3])[Z[k + "|I"]])
    init(np.concatenate(A).astype(np.float32)); ny = int(nx * Y / X); x, y = np.meshgrid(np.linspace(-X, X, nx), np.linspace(1.2285 + Y, 1.2285 - Y, ny)); r = np.random.default_rng(0); sky = np.zeros(nx * ny)
    for _ in range(rays):                # cosine-weighted, as light falls on a flat road
        u, v = r.random((2, nx * ny)); s = np.sqrt(u); D = np.stack([s * np.cos(v * 6.28318), s * np.sin(v * 6.28318), np.sqrt(1 - u) + 1e-3], 1)
        sky += G["s"].run(np.stack([x.ravel(), y.ravel(), np.full(nx * ny, 1e-3)], 1).astype(np.float32), D.astype(np.float32), query="OCCLUDED") < 0
    a = 1 - sky.reshape(ny, nx) / rays; edge = np.minimum(np.minimum(np.arange(nx)[None], np.arange(nx)[::-1][None]) / 14, np.minimum(np.arange(ny)[:, None], np.arange(ny)[::-1][:, None]) / 14).clip(0, 1)
    a = cv2.GaussianBlur((a * edge).astype(np.float32), (3, 3), .8); im = np.zeros((ny, nx, 4), np.uint8); im[..., 3] = np.clip(a * 255, 0, 255); cv2.imwrite(out, im); print("GROUND darkest", a.max().round(2), "mean", a.mean().round(2))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
