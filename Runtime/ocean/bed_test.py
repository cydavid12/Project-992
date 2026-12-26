#!/usr/bin/env python3
"""A small made-up piece of Biscayne Bay for pictures and tests on a machine without the built city: python3 bed_test.py out.f32
Not a map of Miami. It has one of everything the real depth map has beside the causeways: causeway with rock slopes (road along x at z = 0), dredged ship channel south of it with the port's sheet wall,
to the north flats of 1 to 2.5 m with banks, a boat channel, islands behind sea walls, a bridge on thin piers, and far in the west the mainland. Metres, x east, z south, 2 m cells, height and exposure 0."""
import sys
import numpy as np
C = 2.0; X0, Z0, W, H = -3000.0, -1500.0, 5000.0, 3000.0
nx, nz = int(W / C), int(H / C); x = X0 + (np.arange(nx) + .5) * C; z = Z0 + (np.arange(nz) + .5) * C; X, Z = np.meshgrid(x, z); rng = np.random.default_rng(992)
def noise(cell):
    g = rng.random((int(H / cell) + 3, int(W / cell) + 3)); u = (X - X0) / cell; v = (Z - Z0) / cell; i = u.astype(int); j = v.astype(int); f = u - i; h = v - j; f = f * f * (3 - 2 * f); h = h * h * (3 - 2 * h)
    return (g[j, i] * (1 - f) + g[j, i + 1] * f) * (1 - h) + (g[j + 1, i] * (1 - f) + g[j + 1, i + 1] * f) * h
def cut(b, d, floor, slope=1 / 6): return np.minimum(b, np.minimum(floor + np.maximum(d, 0) * slope, 9))        # d: distance outside the channel's edge
def box(cx, cz, hx, hz): return np.hypot(np.maximum(np.abs(X - cx) - hx, 0), np.maximum(np.abs(Z - cz) - hz, 0)) + np.minimum(np.maximum(np.abs(X - cx) - hx, np.abs(Z - cz) - hz), 0)
bank = noise(260.0) * .6 + noise(90.0) * .3 + noise(30.0) * .1
b = -2.6 + 2.1 * np.clip((bank - .35) / .4, 0, 1); b = np.where(Z > 0, -3.2 + .8 * bank, b)
b = cut(b, np.abs(Z - 150) - 75, -13.0); b = cut(b, np.abs(Z + 150 + 25 * np.sin(X / 400)) - 22, -4.5); b = cut(b, np.abs(X + 420) - 30, -4.8)
d = np.abs(Z) - 17.0; b = np.where(d < 9, np.maximum(b, 2.2 - np.maximum(d, 0) * .55), b)                       # rock slope, 1 in 1.8
for q in [box(-250, 420, 1500, 170), box(-100, -330, 260, 70), box(560, -330, 270, 70), box(-900, -360, 280, 70), box(1200, -300, 220, 90)]: b = np.where(q < 0, 1.6, b)                        # sea walls
b = np.where((X > -470) & (X < -370) & (np.abs(Z) < 40), np.minimum(b, -4.8), b)                            # the bridge's opening
for px in (-455, -435, -405, -385):
    for pz in (-12, 0, 12): b = np.where((np.abs(X - px) < 2.1) & (np.abs(Z - pz) < 3.1), 2.0, b)
b = np.where(X < -2450 + 60 * np.sin(Z / 300), 2.0, b)
out = np.stack([b, np.zeros_like(b)], -1).astype('<f4')
with open(sys.argv[1], 'wb') as f: f.write(np.array([nx, nz, X0, Z0, W, H], '<f4').tobytes()); f.write(out.tobytes())
print(nx, nz, 'cells, depth', b.min(), 'to', b.max())
