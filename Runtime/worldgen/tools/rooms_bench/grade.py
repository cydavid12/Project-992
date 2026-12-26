"""Bench pictures (linear .exr, uncompressed or zip, written by bench.gd) -> .jpg: night balance 3900 K, a little glare, soft shoulder. --noise <file>: writes the city's noise texture."""
import glob
import os
import sys

import numpy as np
from PIL import Image

if sys.argv[1] == "--noise":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    import wg_textures as T
    T.OUT = os.path.dirname(os.path.abspath(sys.argv[2]))
    T.noise()
    sys.exit()
import cv2                                                                 # noqa: E402
import OpenEXR                                                             # noqa: E402  (pip install OpenEXR: cv2 is built without it)

for f in sorted(glob.glob(os.path.join(sys.argv[1], "*.exr"))):
    a = np.maximum(next(c.pixels for n, c in OpenEXR.File(f).channels().items() if n.startswith("RGB"))[..., :3].astype(np.float32), 0)
    if not np.isfinite(a).all():
        print("NOT FINITE", f)
    if "day" not in f:
        k = 3900.0
        x = -0.2661239e9 / k**3 - 0.2343589e6 / k**2 + 877.6956 / k + 0.179910
        y = -0.9549476 * x**3 - 1.37418593 * x**2 + 2.09137015 * x - 0.16748867
        v = np.array([x / y, 1, (1 - x - y) / y])
        g = 1 / (np.array([[3.2406, -1.5372, -.4986], [-.9689, 1.8758, .0415], [.0557, -.2040, 1.0570]]) @ v)
        a = a * (g / (g @ [.2126, .7152, .0722])).astype(np.float32)
    a = a * .94 + .04 * cv2.GaussianBlur(a, (0, 0), 6) + .02 * cv2.GaussianBlur(a, (0, 0), 30)
    a = np.where(a < .6, a, .6 + .4 * (1 - np.exp(-(a - .6) / .4)))
    a = np.where(a < .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055)
    Image.fromarray((a * 255 + .5).clip(0, 255).astype(np.uint8)).save(f[:-4] + ".jpg", quality=92)
