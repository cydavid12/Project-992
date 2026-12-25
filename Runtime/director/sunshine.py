"""The archive counts thin high cloud as overcast, which would leave Miami grey half of the time. Part of the overcast hours becomes broken or clear sky, so that the sun shines as often as measured
(percent of possible sunshine, NOAA normals 1961-1990 as listed for Miami: 66 in December, 71 over the year). Run once after climate_fetch.py; a place is changed only once."""
import json, os
import numpy as np
F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "director", "climate.json")
WANT = {"miami": [.66, .70, .74, .77, .72, .68, .71, .71, .70, .70, .67, .66]}; SUN = np.array([1, .65, .1, .3, .1, 0, .05, 0, .5])
D = json.load(open(F))
for p, want in WANT.items():
    P = D["places"][p]
    if P.get("sunshine_matched"): print(p, "already done"); continue
    for m, w in zip(P["months"], want):
        n = [r or [0] * 9 for r in m["next"]]; N = np.array(n, float)
        def moved(q): A = N.copy(); x = A[:, 2] * q; A[:, 2] -= x; A[:, 0] += x * .5; A[:, 1] += x * .5; return A
        def share(A):                                        # long-run share of each state
            s = np.array(m["share"], float); s /= s.sum(); live = A.sum(1) > 0
            for _ in range(3000): s = s @ A + s * ~live; s /= s.sum()
            return s
        q = next((q for q in np.arange(0, .81, .02) if share(moved(q)) @ SUN >= w), .8); a = share(N) @ SUN; A = moved(q); s = share(A)
        m["next"] = [[round(float(v), 4) for v in r] if o else None for r, o in zip(A, m["next"])]; m["share"] = [round(float(v), 4) for v in s]; print(p, "sun %.2f -> %.2f (measured %.2f), overcast %.2f" % (a, s @ SUN, w, s[2]))
    P["sunshine_matched"] = True
json.dump(D, open(F, "w"), separators=(",", ":"))
