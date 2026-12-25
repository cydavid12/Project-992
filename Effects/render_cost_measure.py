"""Picture and flicker measures for render_cost, numpy and OpenCV only. Inputs are display-referred float pictures 0..1."""
import cv2, numpy as np
import render_cost_temporal as T  # noqa: F401  (puts Tools on the path)
from pack_interp import _move, _rays


def psnr(a, b): return float(-10 * np.log10(np.mean((a - b) ** 2) + 1e-12))


def ssim(a, b):
    a, b = (cv2.cvtColor(x.astype("f4"), cv2.COLOR_RGB2GRAY) for x in (a, b)); g = lambda x: cv2.GaussianBlur(x, (0, 0), 1.5)
    ma, mb = g(a), g(b); va, vb, co = g(a * a) - ma * ma, g(b * b) - mb * mb, g(a * b) - ma * mb
    return float(np.mean((2 * ma * mb + 1e-4) * (2 * co + 9e-4) / ((ma ** 2 + mb ** 2 + 1e-4) * (va + vb + 9e-4))))


def detail(a, b):
    """Fine contrast of a as a share of the reference's: below 1 is softer, above 1 is noisier or over-sharp."""
    f = lambda x: float(np.std(x - cv2.GaussianBlur(x, (0, 0), 2)))
    return f(a) / f(b)


def flicker(pics, frames):
    """Mean change, in 1/255, of what stays the same surface from each frame to the next: follows every pixel by depth and exact motion.
    Includes true changes (moving light, rain), so only the excess over the reference counts. Two numbers: fine, and boiling (4 px blur)."""
    fine, slow = [], []
    for A, B, a, b in zip(frames, frames[1:], pics, pics[1:]):
        h, w, _ = a.shape; n = sorted(set(A.mats) & set(B.mats)); num = {q: i + 1 for i, q in enumerate(n)}
        M = np.stack([np.linalg.inv(B.cam) @ A.cam] + [np.linalg.inv(B.cam) @ B.mats[q] @ np.linalg.inv(A.mats[q]) @ A.cam for q in n])[:, :3]
        lut = lambda g: np.array([num.get(g.ids.get(i, ""), 0) for i in range(256)], np.uint8)
        k = lut(A)[A.k]; rx, ry = _rays(A.proj, w, h); u, v, d = _move(rx, ry, A.z, k, M, B.proj, w, h)
        ok = (u > 2) & (u < w - 2) & (v > 2) & (v < h - 2); u, v = np.clip(u, 0, w - .01), np.clip(v, 0, h - .01); i, j = u.astype(int), v.astype(int)
        ok &= (lut(B)[B.k][j, i] == k) & (np.abs(B.z[j, i] - d) < .03 * d + .03)
        e = cv2.remap(b.astype("f4"), (u - .5).astype("f4"), (v - .5).astype("f4"), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE) - a; e[~ok] = 0
        fine.append(np.abs(e).mean(-1)[ok].mean()); m = cv2.GaussianBlur(ok.astype("f4"), (0, 0), 4) + 1e-6
        slow.append(np.abs(cv2.GaussianBlur(e, (0, 0), 4) / m[..., None]).mean(-1)[ok].mean())
    return float(np.mean(fine)) * 255, float(np.mean(slow)) * 255
