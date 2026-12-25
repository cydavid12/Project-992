"""Camera finish applied to every picture alike (renders and photographs): a trace of lens softness and sensor grain, then JPEG.
python3 Benchmarks/gold/finish.py IN.png OUT.jpg [--soft 0.6] [--grain 2.2] [--max-mb 3.9]
Grain is luminance noise, stronger in the mid tones, fixed seed per file name so a picture is repeatable."""
import os, sys, zlib, numpy as np, cv2


def finish(im, seed, soft=0.6, grain=2.2):
    f = im.astype(np.float32)
    if soft > 0:
        f = cv2.GaussianBlur(f, (0, 0), soft)
    rng = np.random.default_rng(seed)
    n = rng.normal(0, 1, f.shape[:2]).astype(np.float32); n = 0.75 * n + 0.25 * cv2.GaussianBlur(n, (0, 0), 0.8) * 2.2
    lum = f.mean(2) / 255.0; w = 0.35 + 0.65 * np.clip(4 * lum * (1 - lum), 0, 1)
    f += (n * w * grain)[:, :, None] + rng.normal(0, grain * 0.25, f.shape).astype(np.float32)
    return np.clip(f + 0.5, 0, 255).astype(np.uint8)


if __name__ == "__main__":
    a = sys.argv[1:]; opt = lambda k, d: float(a[a.index(k) + 1]) if k in a else d
    im = cv2.imread(a[0]); out = finish(im, zlib.crc32(os.path.basename(a[0]).encode()), opt("--soft", 0.6), opt("--grain", 2.2))
    for q in (95, 93, 90, 87, 84, 80):
        cv2.imwrite(a[1], out, [cv2.IMWRITE_JPEG_QUALITY, q])
        if os.path.getsize(a[1]) < opt("--max-mb", 3.9) * 1e6:
            break
    print(a[1], q, round(os.path.getsize(a[1]) / 1e6, 2), "MB")
