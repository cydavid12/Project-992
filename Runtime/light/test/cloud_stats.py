"""Cloud brightness as a share of a white sheet in the same light. python3 cloud_stats.py HDR...  or PREFIX.panorama (engine, see dump_sky.gd)"""
import sys, numpy as np, photo_sky as P
for f in sys.argv[1:]:
    if f.endswith(".bin"):
        a = np.fromfile(f, np.float32).astype(float); H = a[7:].reshape(int(a[1]), int(a[0]), 3)[:, ::-1]
    else: H = P.load(f)
    h, w, _ = H.shape; el, az, Es, Ek = P.measure(H)
    if f.endswith('.bin'): el, az, Es = a[2], a[3], a[4:7]
    Y = H @ P.L; E = np.degrees(np.arcsin(np.clip(1 - (np.arange(h) + .5) / h * 2, -1, 1))) * 0 + 90 - (np.arange(h) + .5) / h * 180
    white = (Ek @ P.L + (Es @ P.L) * np.sin(np.radians(el))) / np.pi; A = np.arange(w) / w * 360; d = np.degrees(np.arccos(np.clip(np.sin(np.radians(E))[:, None] * np.sin(np.radians(el)) + np.cos(np.radians(E))[:, None] * np.cos(np.radians(el)) * np.cos(np.radians(A - az))[None], -1, 1)))
    sat = 1 - H.min(-1) / np.maximum(H.max(-1), 1e-9); B = H[..., 2] / np.maximum(H[..., 0], 1e-9); base = np.percentile(B, 90)
    for n, m in (("near sun 20-45", (d > 20) & (d < 45)), ("side 60-110", (d > 60) & (d < 110)), ("opposite 120+", d > 120)):
        m = m & (E[:, None] > 8) & (E[:, None] < 65); q = np.percentile(Y[m] / white, [5, 25, 50, 75, 90, 99]); print(f.split("/")[-1][:34], n, "share of white 5..99 %:", q.round(2), "B/R at 5,50,95 %:", np.percentile(B[m], [5, 50, 95]).round(2))
