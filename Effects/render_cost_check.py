"""Self-test of render_cost_temporal without Blender: a moving camera over a finely textured road, half size with sub-pixel shifts, against the exact picture.
python3 Effects/render_cost_check.py"""
import numpy as np
import render_cost as RC, render_cost_temporal as T
from pack_interp import _rays, encode_depth
import cv2

W, H = 640, 416


def picture(frame, w, h, jit, ss=4, noise=0.):
    cam = np.eye(4); a = np.radians(78); cam[:3, :3] = [[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]]
    cam[:3, 3] = 0, frame * .22, 1.5
    P = np.zeros((4, 4)); P[0, 0], P[1, 1], P[2, 2], P[3, 2] = 1.6, 1.6 * W / H, -1, -1
    P[0, 2], P[1, 2] = 2 * jit[0] / w, 2 * jit[1] / h
    def look(w, h):
        rx, ry = _rays(P, w, h); d = np.stack(np.broadcast_arrays(rx, ry, np.float32(-1)), -1) @ cam[:3, :3].T
        t = np.where(d[..., 2] < -.01, -1.5 / np.minimum(d[..., 2], -.01), 1e9)
        return d, t
    d, t = look(w * ss, h * ss)
    x, y = d[..., 0] * t, d[..., 1] * t + cam[1, 3]
    g = .45 + .2 * np.sin(x * 23) * np.sin(y * 9) + .25 * ((np.floor(x * 4) + np.floor(y * 1.5)) % 2)
    g = np.where(t > 60, .7 + .1 * d[..., 2], g)
    im = cv2.resize(g.astype("f4"), (w, h), interpolation=cv2.INTER_AREA)
    if noise: im = im + np.random.default_rng(int(frame * 7 + 1)).normal(0, noise, im.shape).astype("f4")
    _, t = look(w, h); z = np.where(t > 1e4, np.inf, t)
    return T.Frame(np.repeat(im[..., None], 3, 2), dict(z=encode_depth(z), k=np.zeros((h, w), np.uint8), cam=cam, proj=P, names=np.array([""]), ids=np.array([0]), mats=np.eye(4)[None]))


db = lambda a, b: -10 * np.log10(np.mean((a - b) ** 2))
truth = picture(10, W, H, (0, 0)).rgb
for noise in (0., .03):
    for s in (.5, 1.):
        w, h, n = int(W * s), int(H * s), range(6, 15, 2)
        J = [RC.offset(f) for f in n]; F = [picture(f, w, h, j, noise=noise) for f, j in zip(n, J)]
        plain = cv2.resize(picture(10, w, h, (0, 0), noise=noise).rgb, (W, H), interpolation=cv2.INTER_CUBIC)
        got, seen = T.resolve(F, 2, (W, H), J)
        print(f"noise {noise:.2f} scale {s}: single frame {db(plain, truth):.2f} dB, resolved {db(got, truth):.2f} dB, neighbours used {seen.mean():.2f}")
        if s == .5 and not noise: assert db(got, truth) > db(plain, truth) + .5
