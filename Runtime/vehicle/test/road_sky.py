"""Sky photograph whose lower half is the lit grey road of the test stage, so that image-based light sees what Cycles sees: road_sky.py IN.hdr OUT.hdr [ALBEDO]"""
import sys
import cv2
import numpy as np
im = cv2.imread(sys.argv[1], cv2.IMREAD_UNCHANGED).astype(np.float64); a = float(sys.argv[3]) if len(sys.argv) > 3 else .10; h, w = im.shape[:2]; th = (np.arange(h) + .5) / h * np.pi; up = th < np.pi / 2
# The sun leaves the picture and becomes a lamp (azimuth from -Z to +X, height, strength), because a real-time sky gives no shadows.
L = im.max(2); y, x = np.unravel_index(L.argmax(), L.shape); az = (x + .5) / w * 360; el = 90 - np.degrees(th[y]); r = max(6, int(w * .012)); Y, X = np.ogrid[:h, :w]; disc = (Y - y) ** 2 + ((X - x + w // 2) % w - w // 2) ** 2 <= r * r
ring = ((Y - y) ** 2 + ((X - x + w // 2) % w - w // 2) ** 2 <= (1.6 * r) ** 2) & ~disc; around = np.median(im[ring], 0); da = np.sin(th)[:, None] * (np.pi / h) * (2 * np.pi / w); S = ((im - around).clip(0) * da[..., None])[disc].sum(0); sunny = S.mean() > .3
if sunny:
    im[disc] = around
print("--sun=%.1f,%.1f,%.2f" % (az, el, S.mean() if sunny else 0), "colour (r g b)", (S[::-1] / max(S.max(), 1e-9)).round(2))
E = (im[up] * (np.cos(th[up]) * np.sin(th[up]))[:, None, None]).sum((0, 1)) * (np.pi / h) * (2 * np.pi / w); im[~up] = a * (E + (S * np.sin(np.radians(el)) if sunny else 0)) / np.pi; cv2.imwrite(sys.argv[2], im.astype(np.float32)); print("irradiance (b g r)", E.round(2))
