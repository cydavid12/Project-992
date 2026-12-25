"""python3 pano_pair.py photo.hdr engine.bin out.png : photograph above, engine below, same exposure rule, sun turned to the middle"""
import sys, numpy as np, photo_sky as P
from PIL import Image
H = P.load(sys.argv[1]); H = H[:, :].reshape(H.shape[0] // 2, 2, H.shape[1] // 2, 2, 3).mean((1, 3)); a = np.fromfile(sys.argv[2], np.float32); E = a[7:].reshape(512, 1024, 3)[:, ::-1]   # the engine bakes it mirrored
_, az, _, _ = P.measure(H); H = np.roll(H, 512 - int(az / 360 * 1024), 1)[:256]; E = np.roll(E, 512 - int(a[3] / 360 * 1024), 1)[:256]
f = lambda x: (np.clip(x / np.percentile(x @ P.L, 85) * .6, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)
Image.fromarray(np.vstack([f(H), f(E)])).resize((1536, 768)).save(sys.argv[3])
