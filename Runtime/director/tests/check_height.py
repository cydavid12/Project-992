"""Does the drive lie on the built road?  python3 tests/check_height.py miami [--strict]   (needs cache/worldgen/<place>/network.json)
Compares height and lane every 5 m with the street the drive is really on: the built street that carries the same OpenStreetMap way, nearest in plan.
Where no such street is within reach the nearest other one going the same way is taken and the point is counted and named, as are points
with no street at all. The height never helps to choose, so a deck above or below cannot pass. --strict: exit 1 unless 99 % are within 5 cm, none is over 1 m off and none is without a street."""
import collections, json, os, sys
import numpy as np
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); sys.path.insert(0, H)
from osm_prep import OUT
from worldgen_lanes import Built


def runs(idx, dz=None):
    r = []
    for i in idx:
        if r and i - r[-1][1] < 12: r[-1][1] = i
        else: r.append([i, i])
        if dz is not None: r[-1][2:] = [max(r[-1][2] if len(r[-1]) > 2 else 0.0, float(dz[i]), key=abs)]
    return r


def check(p, D, B):
    A = np.array(D["line"]); q = np.c_[A[:, 0], -A[:, 2]]; h = np.gradient(q, axis=0); h /= np.hypot(*h.T)[:, None]; n = len(A); dz = np.full(n, np.nan); side = dz.copy(); own = np.zeros(n, bool); two = np.zeros(n, bool); corner = np.zeros(n, bool)
    ring = D["edges"]; k = np.clip(np.searchsorted(D["edge_from_m"], np.arange(n) * D["step_m"], "right") - 1, 0, len(ring) - 1); W = [{w} for w in D["osm_ways"]]
    f = os.path.join(OUT, p, "edge_ways.json")                    # all OpenStreetMap ways of a road, not only its first (written by build_graph.py)
    if os.path.exists(f):
        E = json.load(open(f)); assert E["edges"] == D["graph"]["edges"] and E["lanes"] == D["graph"]["lanes"], "edge_ways.json is from another graph"; W = [set(E["ways"][e]) for e in ring]
    name = lambda i: next((s["street"] for s in reversed(D["streets"]) if s["from_m"] <= i * D["step_m"] and s["street"] not in ("", "-")), "?")
    for i, c in enumerate(B.T.query_ball_point(q, 14.0)):
        c = np.array(c, int); near = c
        if len(c): c = c[np.abs((B.H[c] * h[i]).sum(1)) > .9]
        if len(c): c = c[np.abs(((q[i] - B.P[c]) * B.H[c]).sum(1)) < 1.6]
        if not len(c):                                            # turning in a junction, across every street: against the nearest of its own streets
            mine = set().union(*(W[(k[i] + d) % len(W)] for d in (-1, 0, 1))); near = near[[bool(mine & B.ways[B.N[x]]) for x in near]] if len(near) else near
            if len(near): dz[i] = A[i, 1] - B.at(near[np.argmin(np.hypot(*(B.P[near] - q[i]).T))], q[i]); corner[i] = True
            continue
        off = np.array([np.abs(np.array(B.sec[x]) - (q[i] - B.P[x]) @ np.array([B.H[x][1], -B.H[x][0]])).min() for x in c]); mine = set().union(*(W[(k[i] + d) % len(W)] for d in (-1, 0, 1)))
        same = np.array([bool(mine & B.ways[B.N[x]]) for x in c]); own[i] = same.any()
        if own[i]: c, off = c[same], off[same]
        else: two[i] = np.ptp(B.Z[c]) > 1.0                       # another street, and there is more than one level to choose from
        x = int(np.argmin(off)); dz[i] = A[i, 1] - B.at(c[x], q[i]); side[i] = off[x]
    g = np.isfinite(dz); a = np.abs(dz[g]); say = lambda r: "; ".join(f"km {x[0] * 5 / 1000:.2f}-{x[1] * 5 / 1000:.2f} {name(x[0])}" + (f" {x[2]:+.2f} m" if len(x) > 2 else "") for x in r) or "none"
    res = dict(points=n, on_own_street=int(own.sum()), turning_in_a_junction=int(corner.sum()), on_another_street=int((g & ~own & ~corner).sum()), another_street_with_several_levels=int(two.sum()), no_street=int((~g).sum()), median_m=round(float(np.median(a)), 3), p95_m=round(float(np.quantile(a, .95)), 3), worst_m=round(float(a.max()), 2), within_5cm_percent=round(float(100 * (np.abs(dz) <= .05).sum() / n), 2), over_1m=int((a > 1).sum()), lane_median_m=round(float(np.nanmedian(side)), 2), lane_over_1m_percent=round(float(100 * (side[np.isfinite(side)] > 1).mean()), 1))
    print(p, json.dumps(res)); print("  over 5 cm:", say(sorted(runs(np.flatnonzero(g & (np.abs(dz) > .05)), dz), key=lambda r: -abs(r[2])))); print("  on another street:", say(runs(np.flatnonzero(g & ~own & ~corner)))); print("  no street:", say(runs(np.flatnonzero(~g))))
    return res


if __name__ == "__main__":
    bad = False
    for p in [a for a in sys.argv[1:] if a[0] != "-"]:
        r = check(p, json.load(open(f"{H}/paths/{p}.json")), Built(p)); bad |= r["within_5cm_percent"] < 99 or r["over_1m"] > 0 or r["no_street"] > 0 or r["another_street_with_several_levels"] > 0
    sys.exit(1 if bad and "--strict" in sys.argv else 0)
