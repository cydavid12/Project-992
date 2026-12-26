"""python3 mirror_drive.py PREFIX : reads the pictures of mirror_drive.gd. For the car (and the shop glass): distance to the truth, and the largest jump from one picture to the next."""
import glob, sys, numpy as np
from PIL import Image
P = sys.argv[1]; L = np.array([.2126, .7152, .0722])
def load(f): return np.asarray(Image.open(f).convert("RGB"), np.float32) / 255
def names(m): return {int(f[-7:-4]): f for f in sorted(glob.glob(f"{P}_{m}_[0-9][0-9][0-9].png"))}
T = names("truth"); h, w = load(next(iter((T or names("spread")).values()))).shape[:2]
car = np.s_[int(h * .42):int(h * .80), int(w * .33):int(w * .66)]      # the car stands still in the picture
for m in ("direct", "chain", "spread"):
    F = names(m)
    if not F: continue
    e = [np.sqrt(((load(F[k])[car] - load(T[k])[car]) ** 2).mean()) for k in T if k in F]
    q = [load(F[k])[car] @ L for k in sorted(F)]; d = np.array([np.abs(q[i + 1] - q[i]).mean() for i in range(len(q) - 1)]); j = np.array([np.abs(2 * q[i] - q[i - 1] - q[i + 1]).mean() for i in range(1, len(q) - 1)])
    print(f"{m:7s} car against truth: {100 * np.mean(e) if e else -1:.2f} % of white (each {[round(100 * float(x), 1) for x in e]})   step from picture to picture: middle {100 * np.median(d):.2f} largest {100 * d.max():.2f}   jerk: middle {100 * np.median(j):.2f} largest {100 * j.max():.2f}")
if T:
    k = sorted(T)[len(T) // 2]; rows = [np.hstack([np.asarray(Image.open(names(m)[k]).convert("RGB")) for m in ("direct", "chain", "spread", "truth") if k in names(m)]) for k in sorted(T)[1:4]]
    Image.fromarray(np.vstack(rows)).save(P + "_sheet.jpg", quality=92)
