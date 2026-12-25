"""Flicker in consecutive frames. python3 motion.py PREFIX out.png   Record with --step=0.0005 (time nearly frozen): then every pixel that jumps and comes back is a fault.
At normal speed fine detail passing by does the same, so numbers from a moving view say nothing.
Prints how much of the picture flickers per region and writes first frame, flicker map and the worst crop over time."""
import sys, glob, numpy as np
from PIL import Image
F = sorted(glob.glob(sys.argv[1] + "_[0-9][0-9][0-9].png")); A = np.stack([np.asarray(Image.open(f).convert("L"), np.float32) for f in F]); n, h, w = A.shape
d = np.diff(A, axis=0); back = np.where(d[1:] * d[:-1] < 0, np.minimum(abs(d[1:]), abs(d[:-1])), 0)      # there and back again
rate = (back > 6).mean(0); M = Image.fromarray(np.clip(rate * 1500, 0, 255).astype(np.uint8)); R = dict(sky=(0, 0, w, h // 4), far=(w // 3, h // 4, 2 * w // 3, h // 2), left=(0, h // 4, w // 3, 3 * h // 4), right=(2 * w // 3, h // 4, w, 3 * h // 4), car=(w * 3 // 10, h * 45 // 100, w * 7 // 10, h * 95 // 100), road=(0, 3 * h // 4, w, h))
print(n, "frames;", "; ".join(f"{k} {100 * (back[:, y0:y1, x0:x1] > 6).mean():.2f} %" for k, (x0, y0, x1, y1) in R.items()), "of pixels jump and return by more than 6 levels per frame")
m = A.mean((1, 2)); print("whole picture brightness: largest step %.2f levels, drift %.2f" % (abs(np.diff(m)).max(), m[-1] - m[0]))
b = 48; s = rate[: h // b * b, : w // b * b].reshape(h // b, b, -1, b).mean((1, 3)); y, x = np.unravel_index(s.argmax(), s.shape); k = min(8, n)
S = np.hstack([A[i, y * b:y * b + b, x * b:x * b + b] for i in range(n // 2, min(n // 2 + k, n))]); W = Image.new("L", (w * 2, h + 200)); W.paste(Image.open(F[0]).convert("L"), (0, 0)); W.paste(M, (w, 0)); W.paste(Image.fromarray(S.astype(np.uint8)).resize((min(200 * k, w * 2), 200), 0), (0, h)); W.save(sys.argv[2]); print("worst place", x * b, y * b)
