"""Our clear sky against measured panoramas at the same sun height: sun/sky ratio and sky brightness as a share of a white sheet. python3 sky_match.py HDR..."""
import sys, math, numpy as np, photo_sky as P, sky_atmosphere as A
A.RAY, A.OZ, C = np.array([7.326, 14.262, 33.1]) * 1e-6, np.array([2.567, 1.716, .085]) * 1e-6, np.array([1.1084, .9762, .9174]); _a = A.air
def air(st): k, A.RAY = A.RAY, np.array([5.802, 13.558, 33.1]) * 1e-6; a = _a(st); A.RAY = k; return a
A.air = air; L = P.L
def rows(img, el, az, white, r0, r1, sheet):   # sheet = colour of a white sheet: it is made neutral first
    h, w, _ = img.shape; e = r0 + (np.arange(h) + .5) / h * (r1 - r0); a = np.arange(w) / w * 360; o = []
    for q in (12, 25, 45, 70):
        for d in (90, 180): i = int(abs(e - q).argmin()); x = img[i, [int((az + s * d) / 360 * w) % w for s in (1, -1)]].mean(0) / (sheet / (sheet @ L)); o.append((x @ L / white, x[2] / x[0]))
    return np.array(o)
for f in sys.argv[1:]:
    H = P.load(f); el, az, Es, Ek = P.measure(H); S = math.radians(el); wh = ((Es @ L) * math.sin(S) + Ek @ L) / math.pi; m = rows(H, el, az, wh, 90, -90, Es * math.sin(S) + Ek)
    print(f"{f.split('/')[-1]}: sun {el:.1f} deg, sun square / sky level {Es @ L / (Ek @ L):.1f}, share of white (B/R) at 12 25 45 70 deg, side then opposite:", " ".join(f"{a:.2f}({b:.1f})" for a, b in m))
    for vis in (45, 70, 110):
        st = {"fog": {"visibility_m": vis * 1000}, "alt_m": 100, "weather": "clear"}; d = [0, math.cos(S), math.sin(S)]; D = C * A.sky_dome(st, d, 256, 96); T = C * A.transmittance_to_space(st, d[2]) * A.SUN_KLUX; I = A.irradiance(D); w2 = ((T @ L) * d[2] + I @ L) / math.pi
        n = rows(D, el, 180, w2, A.EL0, 90, T * d[2] + I); print(f"   ours, visibility {vis} km: ratio {T @ L / (I @ L):.1f};", " ".join(f"{a:.2f}({b:.1f})" for a, b in n), f"| brightness {np.median(np.log2(n[:, 0] / m[:, 0])):+.2f} stops, blue/red {np.median(np.log2(n[:, 1] / m[:, 1])):+.2f} stops (medians)")
