"""Do the real-time waves obey omega^2 = g k tanh(k d)? Takes the height textures stored by check.gd (modes=1) at known times and measures how far the phase of
every single wave moved between them. python3 check_motion.py PREFIX depth"""
import sys
import numpy as np
def load(q, i):
    b = open("%s_modes_%d_%d.f16" % (sys.argv[1], q, i), "rb").read(); return np.frombuffer(b[:4], "f4")[0], np.frombuffer(b[4:], "f2").reshape(256, 256, 4)[..., 1].astype("f8")
d = float(sys.argv[2])
for q, L in ((0, 1021.0), (1, 167.0)):
    (t0, a), (t1, b) = load(q, 2), load(q, 3); A, B = np.fft.fft2(a), np.fft.fft2(b); f = np.fft.fftfreq(256, L / 256) * 2 * np.pi; KY, KX = np.meshgrid(f, f, indexing="ij"); K = np.hypot(KX, KY); w = np.sqrt(9.81 * K * np.tanh(np.minimum(K * d, 50))); E = np.abs(A) ** 2; dt = t1 - t0
    print("patch %.0f m, %.3f s apart" % (L, dt)); ok = (K > 0) & (KX > 0)                      # wind along +x: these modes hold the waves running downwind
    for lo, hi in (((200, 120), (120, 60), (60, 35), (35, 27)) if q == 0 else ((25, 15), (15, 9))):
        m = ok & (K > 2 * np.pi / lo) & (K < 2 * np.pi / hi); m &= E > np.median(E[m]); ph = -np.angle(B[m] / A[m]); r = np.angle(np.exp(1j * (ph - w[m] * dt))); s = 1 + r / (w[m] * dt); print("  %3d-%3d m: speed / theory: median %.3f, middle half %.3f..%.3f, %d waves" % (hi, lo, np.median(s), *np.percentile(s, [25, 75]), m.sum()))
