"""Plain-Python checks: writes MEASURED sizes into vegetation_data.py (`python3 World/vegetation_check.py --write`) and tests scatter, guard and loop."""
import os
import re
import sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vegetation_data as d
import vegetation_plants as p


def measure():
    M = {}
    for s, q in d.SPECIES.items():
        H = C = 0.0
        B = 99.0
        for v in range(q["variants"]):
            for st in sorted(set(q["seasons"].values())):
                a = p.make(s, v, 1, st).arrays()
                P = a["v"]
                if not np.isfinite(P).all():
                    raise ValueError(f"{s} variant {v} has non-finite vertices")
                H, C = max(H, P[:, 2].max()), max(C, np.percentile(np.hypot(P[:, 0], P[:, 1]), 99.8))
                green = np.array([not x.startswith(("bark", "scan.")) for x in a["slots"]])[a["mat"]]
                z = P[a["loops"][np.repeat(green, a["sizes"])], 2]
                if len(z):
                    B = min(B, max(0.0, np.percentile(z, 0.5)))
        scan = {"fir": .30, "pine": .30, "fir_young": .06, "laurel": .30}
        R = scan.get(s) or (p.TREES[s]["r"] * 1.3 if s in p.TREES and p.TREES[s].get("stems", 1) == 1 else .22 if q["kind"] == "palm" else .03)
        M[s] = tuple(round(float(x), 2) for x in (H, C, B, R))
    return M


if __name__ == "__main__":
    M = measure()
    if "--write" in sys.argv:
        path = os.path.join(HERE, "vegetation_data.py")
        t = open(path).read()
        rows = "\n".join(f'    "{k}": {v},' for k, v in M.items())
        open(path, "w").write(re.sub(r"MEASURED = \{.*?\}\n", "MEASURED = {\n" + rows + "\n}\n", t, count=1, flags=re.S))
    else:
        assert all(np.allclose(M[k], d.MEASURED[k], atol=.02) for k in M), "MEASURED is stale; run with --write"
        import vegetation_scatter as sc
        from vegetation_wind import Wind
        road = np.stack([40 * np.sin(np.linspace(0, 3, 200)), np.linspace(0, 400, 200), 0 * np.linspace(0, 1, 200)], 1)
        g = sc.RoadGuard([(road, 4.0)], clearance=1.5)
        P = sc.scatter_corridor(road, {"fir": 5, "pine": 2, "birch": 1}, per_ha=600, offset=(3, 60), guard=g, seed=7)
        Q = sc.scatter_corridor(road, {"fir": 5, "pine": 2, "birch": 1}, per_ha=600, offset=(3, 60), guard=g, seed=7)
        assert len(P) > 500 and not len(g.violations(P)) and (P.pos == Q.pos).all()
        w = Wind(5, 1.0, loop=60)
        assert np.allclose(w.gust_at(P.pos[:, 0], P.pos[:, 1], 0), w.gust_at(P.pos[:, 0], P.pos[:, 1], 60))
        print("OK", len(P), "plants")
