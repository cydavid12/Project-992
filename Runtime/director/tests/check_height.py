"""Does the drive lie on the built road?  python3 check_height.py miami   (needs cache/worldgen/<place>/network.json). Compares height and lane every 5 m."""
import json, os, sys
import numpy as np
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); sys.path.insert(0, H)
from worldgen_lanes import Built
for p in sys.argv[1:]:
    B = Built(p); D = json.load(open(f"{H}/paths/{p}.json")); A = np.array(D["line"]); q = np.c_[A[:, 0], -A[:, 2]]; h = np.gradient(q, axis=0); h /= np.hypot(*h.T)[:, None]; dz = np.full(len(A), np.nan); side = dz.copy()
    for i, c in enumerate(B.T.query_ball_point(q, 14.0)):
        c = np.array(c, int)
        if len(c): c = c[(np.abs((B.H[c] * h[i]).sum(1)) > .93)]
        if len(c): c = c[np.abs(((q[i] - B.P[c]) * B.H[c]).sum(1)) < 1.1]
        if not len(c): continue
        z = A[i, 1] - B.Z[c]; dz[i] = z[np.argmin(np.abs(z))]; side[i] = min(np.abs(np.array(B.sec[x]) - (q[i] - B.P[x]) @ np.array([B.H[x][1], -B.H[x][0]])).min() for x in c)
    g = np.isfinite(dz); a = np.abs(dz[g]); print(f"{p}: {len(A)} points, {g.sum()} on a built street (the rest: junctions or not built). Height off: median {np.median(a):.3f} m, 95 % under {np.quantile(a, .95):.3f}, most {a.max():.2f}; over 5 cm {100 * (a > .05).mean():.1f} %. Lane off: median {np.median(side[g]):.2f} m, over 1 m {100 * (side[g] > 1).mean():.1f} %")
    bad = [i for i in np.flatnonzero(g) if abs(dz[i]) > .05]; run = []
    for i in bad:
        if run and i - run[-1][1] < 12: run[-1][1] = i; run[-1][2] = max(run[-1][2], abs(dz[i]), key=abs)
        else: run.append([i, i, abs(dz[i])])
    print("  ", [(int(a * 5), int(b * 5), round(float(z), 2)) for a, b, z in run])
    gap = []; 
    for i in np.flatnonzero(~g):
        if gap and i - gap[-1][1] < 3: gap[-1][1] = i
        else: gap.append([i, i])
    print("   no built street under it, over 100 m:", [(int(a * 5), int(b * 5)) for a, b in gap if (b - a) * 5 > 100])
