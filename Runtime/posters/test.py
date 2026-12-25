"""python3 Runtime/posters/test.py: rules of the printed things, on the test street (no geodata, no engine, about 10 s)."""
import json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "bench")]
import street, place
B = place.B; fails = 0
def ok(c, t):
    global fails; fails += not c; print("ok  " if c else "FAIL", t)
def pieces(m): return [(mat, v.reshape(-1, 4, 3), uv.reshape(-1, 4, 2), c0.reshape(-1, 4, 4)) for mat in ("bills", "ink") for v, f, n, uv, uv2, col, c0 in m.parts.get(mat, [])]
sheets = {}
for n, b in B.items(): sheets.setdefault(b["sheet"], []).append((n, b["uv"]))
ok(all(0 <= u[0] < u[2] <= 1 and 0 <= u[1] < u[3] <= 1 for l in sheets.values() for _, u in l), "%d pieces, all inside their sheet" % len(B))
ok(not [(a, b) for l in sheets.values() for i, (a, p) in enumerate(l) for b, q in l[:i] if p[0] < q[2] and q[0] < p[2] and p[1] < q[3] and q[1] < p[3]], "no two pieces share a place in the sheet")
used = {}
for km in (18.2, 15.5, 11.5, 27.0):
    m, walls, items = street.build(km); m2, _, _ = street.build(km); P = pieces(m); same = all(np.array_equal(a[1], b[1]) and np.array_equal(a[2], b[2]) for a, b in zip(P, pieces(m2))) and len(P) == len(pieces(m2))
    Q = np.concatenate([p[1] for p in P]); U = np.concatenate([p[2] for p in P]); K = np.concatenate([np.full(len(p[1]), p[0] == "ink") for p in P]); K2 = np.floor(np.concatenate([p[3][:, 0, 0] for p in P])); used[km] = len(Q); over = out = flip = 0
    for h, w in walls:
        r = Q - np.r_[w.a, w.z0]; u, d, v = r[..., :2] @ w.t, r[..., :2] @ w.n, r[..., 2]; on = (np.abs(d - .035).max(1) < .04) & (u.max(1) > .02) & (u.min(1) < w.L - .02) & (v.max(1) > 0); top = h.roof_z - h.base + h.par
        out += int(((u.min(1) < -.08) | (u.max(1) > w.L + .08) | (v.min(1) < h.foot - h.base) | (v.max(1) > top))[on].sum())
        nrm = np.cross(Q[:, 1] - Q[:, 0], Q[:, 3] - Q[:, 0])[..., :2] @ w.n; flip += int((nrm[on] <= 0).sum())
        for f, a, b, n, cw, hw, kind, v0, fh in w.city.grid(h, w) if hasattr(w, "city") else street.W.City.grid(None, h, w):
            for i in range(n): c = w.off + cw * (i + .5); over += int(((u.max(1) > c - hw + .03) & (u.min(1) < c + hw - .03) & (v.max(1) > a + .03) & (v.min(1) < b - .03) & on).sum())
    ok(same, "km %.1f: %d pieces, two builds identical" % (km, len(Q))); ok(over == 0, "km %.1f: nothing pasted across a window (%d)" % (km, over)); ok(out == 0, "km %.1f: nothing beyond the end or the top of its wall (%d)" % (km, out)); ok(flip == 0, "km %.1f: every sheet faces outwards (%d)" % (km, flip))
    side = np.linalg.norm(Q[:, 1] - Q[:, 0], axis=1); ok(side.min() > .02 and len({m_ for m_ in m.parts if m_ in ("bills", "ink", "bills_spill")}) <= 3, "km %.1f: at most three materials more" % km)
ok(used[18.2] > used[27.0], "Wynwood carries more than Collins Avenue (%d, %d)" % (used[18.2], used[27.0]))
place.ON = False; m, _, _ = street.build(18.2); ok(not pieces(m) and "bills_spill" not in m.parts, "switched off: nothing is left"); place.ON = True
class G: D = {"slug": "miami", "seed": 992}
class Ground(G):
    """open land: every pole fits, so the distances and the limit are what is tested"""
class PR0:
    def __init__(s): s.items, s.by, s.G = [], {}, G
    def ok(s, *a): return True
    def house(s, p): return 30.
    def put(s, a, p, d, g, r, lean=0): s.items.append((a, (p[0], p[1], 0.), math.atan2(-d[0], d[1]), [.75, .5, 0, .5, 0., 0.]))
sys.modules["wg_props"] = type("M", (), {"INFO": {"billboard": 1}, "SCANS": {}}); pr = PR0(); place.props(None, None, pr); z = [place.zone(i[1]) for i in pr.items]
ok(1 <= len(pr.items) <= 8 and all(q[0]["name"] in ("downtown", "midtown", "wynwood") for q in z), "%d billboards, all on the mainland" % len(pr.items)); ok(min(q[1] for q in z) > 8, "no pole nearer than 8 m to the drive line (%.1f)" % min(q[1] for q in z)); ok(min(np.diff(sorted(q[2] for q in z))) > .4, "billboards at least 400 m apart")
print("failed:", fails); sys.exit(fails > 0)
