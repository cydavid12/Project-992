"""Cut a perspective photograph out of an equirectangular panorama (numpy + OpenCV), at a given lens.

view(pano, yaw_deg, pitch_deg, w, h, focal_mm, sensor_mm=36) -> float32 image, linear.  yaw 0 = panorama centre, positive to the right.
tonemap(img, exposure) -> uint8 sRGB with a simple filmic shoulder (for looking only; final frames use Blender's AgX).
"""
import numpy as np, cv2


def load(path):
    return cv2.imread(path, cv2.IMREAD_UNCHANGED)[:, :, :3].astype(np.float32)


def view(pano, yaw, pitch, w, h, focal=35.0, sensor=36.0):
    H, W = pano.shape[:2]
    f = focal / sensor * w
    x, y = np.meshgrid(np.arange(w) - (w - 1) / 2, (h - 1) / 2 - np.arange(h))
    d = np.stack([x, np.full_like(x, f), y], -1).astype(np.float64)
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    p, a = np.radians(pitch), np.radians(yaw)
    Rx = np.array([[1, 0, 0], [0, np.cos(p), -np.sin(p)], [0, np.sin(p), np.cos(p)]])
    Rz = np.array([[np.cos(a), np.sin(a), 0], [-np.sin(a), np.cos(a), 0], [0, 0, 1]])
    d = d @ Rx.T @ Rz.T
    lon, lat = np.arctan2(d[..., 0], d[..., 1]), np.arcsin(d[..., 2])
    u = ((lon / (2 * np.pi) + 0.5) * W - 0.5).astype(np.float32)
    v = ((0.5 - lat / np.pi) * H - 0.5).astype(np.float32)
    return cv2.remap(pano, u, v, cv2.INTER_CUBIC, borderMode=cv2.BORDER_WRAP)


def tonemap(img, exposure=1.0):
    t = np.clip(img * exposure, 0, None)
    t = t * (1 + t / 16.0) / (1 + t)
    return (np.clip(t, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)
