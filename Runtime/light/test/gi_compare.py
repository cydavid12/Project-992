"""python3 gi_compare.py PREFIX modes... : error against the path-traced picture in stops, split into sunlit and shaded surfaces, and a sheet"""
import sys, numpy as np
from PIL import Image
P = sys.argv[1]; L = np.array([.2126, .7152, .0722]); T = np.fromfile(P + "_truth.bin", np.float32).reshape(216, 384, 3)
def load(m):
    a = np.fromfile(f"{P}_{m}.bin", np.float32); w = int(round((a.size / 3 * 16 / 9) ** .5)); a = a.reshape(-1, w, 3)
    return a if w == 384 else np.stack([np.asarray(Image.fromarray(a[..., c]).resize((384, 216), Image.BOX)) for c in range(3)], -1)
Y = T @ L; sky = np.zeros((216, 384), bool); g = np.abs(np.gradient(np.log2(np.maximum(Y, 1e-6)))).max(0) < .15
S = load(sys.argv[2]); sky = np.abs(np.log2(np.maximum(S @ L, 1e-6) / np.maximum(Y, 1e-6))) < .12; sky[110:] = False; sky &= (T[..., 2] > T[..., 0] * 1.15)
lit = (Y > np.percentile(Y[~sky], 72)) & ~sky; f = lambda x: (np.clip(x / np.percentile(Y, 97) * .9, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8); rows = [f(T)]
for m in sys.argv[2:]:
    E = load(m); d = np.log2(np.maximum(E @ L, 1e-4) / np.maximum(Y, 1e-4)); c = np.log2(np.maximum(E[..., 0], 1e-4) / np.maximum(E[..., 2], 1e-4)) - np.log2(np.maximum(T[..., 0], 1e-4) / np.maximum(T[..., 2], 1e-4)); sh = ~lit & ~sky & g
    print(f"{m:14s} shade: bias {d[sh].mean():+.2f} rms {np.sqrt((d[sh] ** 2).mean()):.2f} warm/cool rms {np.sqrt((c[sh] ** 2).mean()):.2f} | sunlit: bias {d[lit & g].mean():+.2f} rms {np.sqrt((d[lit & g] ** 2).mean()):.2f} stops"); rows.append(f(E))
while len(rows) % 3: rows.append(rows[0] * 0)
Image.fromarray(np.vstack([np.hstack(rows[i:i + 3]) for i in range(0, len(rows), 3)])).resize((1536, 288 * (len(rows) // 3))).save(P + "_sheet.png")
