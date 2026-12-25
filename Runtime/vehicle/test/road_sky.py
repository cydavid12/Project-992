"""Sky photograph whose lower half is the lit grey road of the test stage, so that image-based light sees what Cycles sees: road_sky.py IN.hdr OUT.hdr [ALBEDO]"""
import sys
import cv2
import numpy as np
im = cv2.imread(sys.argv[1], cv2.IMREAD_UNCHANGED).astype(np.float64); a = float(sys.argv[3]) if len(sys.argv) > 3 else .10; h, w = im.shape[:2]; th = (np.arange(h) + .5) / h * np.pi; up = th < np.pi / 2
E = (im[up] * (np.cos(th[up]) * np.sin(th[up]))[:, None, None]).sum((0, 1)) * (np.pi / h) * (2 * np.pi / w); im[~up] = a * E / np.pi; cv2.imwrite(sys.argv[2], im.astype(np.float32)); print("irradiance (b g r)", E.round(2))
