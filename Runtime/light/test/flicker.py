"""Flicker of a resting picture, recorded with the clock nearly frozen. python3 flicker.py PREFIX [map.png] [other=PREFIX2]
Reads PREFIX_000.png ... (8 bit). A pixel flickers when it jumps and comes back at the next frame; its size is the smaller of the two jumps, in 8-bit levels
of luma. Drift is the change between the means of the first and the last ten frames. Period: strongest line in the mean power spectrum of the pixels that
move, trend removed (2.0 = every other frame). Areas are the same share of the picture as in motion.py; `blocks` are means over 16 x 16 pixels: light
that pulses over a surface shows there, single restless pixels do not."""
import sys, glob, numpy as np
from PIL import Image
def load(p): return np.stack([np.asarray(Image.open(f).convert("RGB"), np.float32) @ np.float32([.2126, .7152, .0722]) for f in sorted(glob.glob(p + "_[0-9][0-9][0-9].png"))])
def back(A): d = np.diff(A, axis=0); return np.where(d[1:] * d[:-1] < 0, np.minimum(abs(d[1:]), abs(d[:-1])), 0)
def period(X):   # X: frames x pixels
    n = len(X); t = np.arange(n) - (n - 1) / 2; X = X - X.mean(0); X = X - np.outer(t, (t @ X) / (t @ t)); P = (abs(np.fft.rfft(X * np.hanning(n)[:, None], axis=0)) ** 2).mean(1)[2:]; f = np.fft.rfftfreq(n)[2:]
    o = np.argsort(P)[::-1][:3]; return ", ".join("%.1f (%.0f %%)" % (1 / f[i], 100 * P[max(i - 1, 0):i + 2].sum() / max(P.sum(), 1e-9)) for i in o[:2])
def report(p, out=None):
    A = load(p); n, h, w = A.shape; b = back(A); K = 16; H, W = h // K * K, w // K * K; B = A[:, :H, :W].reshape(n, H // K, K, W // K, K).mean((2, 4)); bb = back(B)
    R = dict(all=(0, 0, w, h), sky=(0, 0, w, h // 4), far=(w // 3, h // 4, 2 * w // 3, h // 2), left=(0, h // 4, w // 3, 3 * h // 4), right=(2 * w // 3, h // 4, w, 3 * h // 4), road=(0, 3 * h // 4, w, h))
    print("%s: %d frames %dx%d" % (p.split("/")[-1], n, w, h))
    for k, (x0, y0, x1, y1) in R.items():
        q, a = b[:, y0:y1, x0:x1], A[:, y0:y1, x0:x1]; peak = q.max(0); mv = peak > 1; s = q[q > 1]
        drift = abs(a[-10:].mean(0) - a[:10].mean(0)); m = a[:, mv] if mv.sum() else a.reshape(n, -1)[:, :1]
        g = bb[:, y0 // K:max(y1 // K, y0 // K + 1), x0 // K:max(x1 // K, 1)]
        print("  %-5s share of pixels per frame > 1: %6.3f %%  > 2: %6.3f %%  > 6: %6.3f %%  | size median %.1f, 99 %% %.1f, max %.0f | pixels that ever do: %5.2f %% | period %s | blocks max %.2f | drift 99 %% %.2f max %.1f" % (k, *(100 * (q > t).mean() for t in (1, 2, 6)),
            np.median(s) if len(s) else 0, np.percentile(s, 99) if len(s) else 0, q.max(), 100 * mv.mean(), period(m) if mv.sum() > 20 else "-", g.max(), np.percentile(drift, 99), drift.max()))
    m = A.mean((1, 2)); print("  whole picture: mean %.2f, largest step %.3f, drift %.3f" % (m.mean(), abs(np.diff(m)).max(), m[-1] - m[0]))
    if out: Image.fromarray(np.clip(b.mean(0) * 60, 0, 255).astype(np.uint8)).save(out)   # 1 level a frame = 60
    T = b.mean(0)[:h // 40 * 40, :w // 40 * 40].reshape(h // 40, 40, -1, 40).mean((1, 3)); o = np.argsort(T.ravel())[::-1][:5]
    print("  most restless 40 px squares (x, y, mean size): " + "; ".join("%d,%d %.2f" % (i % T.shape[1] * 40, i // T.shape[1] * 40, T.ravel()[i]) for i in o))
report(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
