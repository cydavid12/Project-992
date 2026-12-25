"""Measure a panorama before building on it: light on the ground, sun position, a top-down map of the photographed ground, road albedo.

python3 Benchmarks/gold/measure.py ID RES HEIGHT_M YAW_DEG OUT_DIR
  E          irradiance on a level plane, linear Rec.709: sum over the upper hemisphere of radiance * cos(zenith) * solid angle.
             The albedo of any level photographed surface is pi * radiance / E. Use it to turn the photograph into a material.
  sun        brightest pixel; the panorama must be unclipped there (Poly Haven: peak 1e5 or more), else shadows come out soft and grey.
  top.jpg    the lower hemisphere projected on the ground, 4 cm per pixel, x to the right and y along the view direction: read kerb lines,
             lane widths and the feet of posts from it. Everything that stands up is smeared outwards; only ground-level detail is true.
  albedo     median over three rectangles of carriageway (near, mid, far). It rises with distance: that is the sky's reflection at
             grazing angles plus haze, and a 3D road must reproduce the same rise (check with compare.py).
HEIGHT_M is the lens height. Estimate it from an object of known height standing on the ground: with the horizon at row h0, its foot at
row hf and its top at row ht in a level view, lens height = object height * (hf - h0) / (hf - ht).
"""
import math, os, sys
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pano

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def irradiance(P):
    """P: RGB float panorama. Returns E (3,), sun yaw and elevation in degrees, peak radiance."""
    H, W = P.shape[:2]
    lat = (0.5 - (np.arange(H) + 0.5) / H) * np.pi
    dw = (np.pi / H) * (2 * np.pi / W) * np.cos(lat)
    E = (P * (dw * np.clip(np.sin(lat), 0, None))[:, None, None]).sum((0, 1))
    lum = P.sum(2); iy, ix = np.unravel_index(lum.argmax(), lum.shape)
    return E, (ix + 0.5) / W * 360 - 180, math.degrees(lat[iy]), float(P.max())


def top_down(P_bgr, height, yaw, x0=-26, x1=26, y0=-12, y1=100, s=0.04):
    H, W = P_bgr.shape[:2]
    xs = np.arange(x0, x1, s) + s / 2; ys = np.arange(y1, y0, -s) - s / 2; X, Y = np.meshgrid(xs, ys)
    lon = math.radians(yaw) + np.arctan2(X, Y); la = np.arctan2(-height, np.hypot(X, Y))
    u = (((lon / (2 * np.pi) + 0.5) % 1) * W - 0.5).astype(np.float32); v = ((0.5 - la / np.pi) * H - 0.5).astype(np.float32)
    return cv2.remap(P_bgr, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


if __name__ == "__main__":
    aid, res, height, yaw, out = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
    os.makedirs(out, exist_ok=True)
    small = pano.load(os.path.join(ROOT, "cache", "gold", "hdris", f"{aid}_4k.hdr"))[:, :, ::-1]
    E, sy, se, peak = irradiance(small)
    print("E", E.round(3), "sun yaw", round(sy, 2), "elev", round(se, 2), "peak", peak)
    T = top_down(pano.load(os.path.join(ROOT, "cache", "gold", "hdris", f"{aid}_{res}.hdr")), height, yaw)
    s, x0, y1 = 0.04, -26, 100
    for name, (xa, xb, ya, yb) in {"near": (-6, 4, 1, 12), "mid": (-6, 3, 12, 30), "far": (-6, 2, 30, 60)}.items():
        r = T[int((y1 - yb) / s):int((y1 - ya) / s), int((xa - x0) / s):int((xb - x0) / s), ::-1].reshape(-1, 3)
        print(name, "albedo", (np.median(r, 0) * np.pi / E).round(4))
    t = pano.tonemap(T, 0.18 / np.median(T) * 1.3)
    for k in range(-25, 26, 5):
        x = int((k - x0) / s); cv2.line(t, (x, 0), (x, t.shape[0]), (0, 255, 255), 1); cv2.putText(t, str(k), (x + 3, 40), 0, 1.2, (0, 255, 255), 3)
    for k in range(-10, 100, 10):
        y = int((y1 - k) / s); cv2.line(t, (0, y), (t.shape[1], y), (0, 255, 0), 1); cv2.putText(t, str(k), (5, y - 5), 0, 1.2, (0, 255, 0), 3)
    cv2.imwrite(os.path.join(out, "top.jpg"), t, [cv2.IMWRITE_JPEG_QUALITY, 88])
