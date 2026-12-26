"""Places near the set drive where two vehicles that the traffic lets drive side by side have less room than a bus and a lorry need.
python3 tight.py miami [least=2.6] [near=130] [graph=<file.p9g>]      exit code 1 when there is one.
Lanes AND turns are looked at (close_lanes.py knows lanes only). Not counted: what follows on itself, two turns that shut each other out (conflicts, wide), turns out of one lane, turns into one lane."""
import collections, json, os, struct, sys
import numpy as np
from scipy.spatial import cKDTree
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "..", "..", "..", "cache", "director")


class G:
    def __init__(s, f):
        d = open(f, "rb").read(); n = struct.unpack("<I", d[8:12])[0]; s.m = json.loads(d[12:12 + n])
        for k, t, c, o in s.m["layout"]: setattr(s, k, np.frombuffer(d, {"f": "<f4", "i": "<i4"}.get(t, "u1"), int(c), 12 + n + int(o)))
        s.nl = s.m["lanes"]

    def line(s, l, step=1.0):
        a, c = s.lane_p0[l], s.lane_pn[l]; t = np.linspace(0, c - 1, max(int(s.lane_len[l] / step), 1) + 1); i = np.arange(c)
        return np.stack([np.interp(t, i, x[a:a + c]) for x in (s.px, s.py, s.pz)], -1)


def tight(g, path, least=2.6, near=130.0):
    """[distance, element, element, metres it lasts, x, z, metres from the drive]; an element >= lanes is a turn."""
    nl = g.nl; N = nl + len(g.conn_to); P, H, L = [], [], []
    for l in range(N):
        if l >= nl and g.conn_jump[l - nl]: continue
        if g.lane_len[l] < 1.5: continue
        q = g.line(l); h = np.gradient(q, axis=0); h /= np.maximum(np.linalg.norm(h, axis=1), 1e-9)[:, None]; P.append(q); H.append(h); L.append(np.full(len(q), l))
    P, H, L = map(np.concatenate, (P, H, L)); E = np.where(L < nl, g.lane_edge[np.minimum(L, len(g.lane_edge) - 1)], -1)
    way = np.concatenate([g.line(g.edge_lane0[e])[::4] for e in path]); d = cKDTree(way[:, [0, 2]]).query(P[:, [0, 2]])[0]; k = d < near; P, H, L, E, d = P[k], H[k], L[k], E[k], d[k]
    pr = cKDTree(P[:, [0, 2]]).query_pairs(least + 0.3, output_type="ndarray"); a, b = pr.T; k = (L[a] != L[b]) & ((H[a] * H[b]).sum(1) > 0.8) & (np.abs(P[a, 1] - P[b, 1]) < 2.5); a, b = a[k], b[k]
    v = P[b] - P[a]; lat = np.abs(v[:, 0] * -H[a, 2] + v[:, 2] * H[a, 0]); lon = np.abs(v[:, 0] * H[a, 0] + v[:, 2] * H[a, 2]); k = (lat < least) & (lon < 0.8); a, b, lat = a[k], b[k], lat[k]
    fr, to = g.conn_from, g.conn_to; by = collections.defaultdict(list)
    foes = lambda c: set(g.foe[g.conn_foe0[c]:g.conn_foe0[c + 1]].tolist()) | set(g.wide[g.wide0[c]:g.wide0[c + 1]].tolist())
    nxt = lambda l: set((nl + np.arange(g.lane_conn0[l], g.lane_conn0[l + 1])).tolist()) if l < nl else {int(to[l - nl])}
    for i, j, x in zip(a, b, lat):
        l, m = sorted((int(L[i]), int(L[j]))); by[l, m].append((float(x), i))
    out = []
    for (l, m), q in by.items():
        if m in nxt(l) or l in nxt(m): continue
        if l >= nl:                                           # two turns
            c, o = l - nl, m - nl
            if to[c] == fr[o] or to[o] == fr[c] or fr[c] == fr[o] or to[c] == to[o] or m in foes(c) or l in foes(o) or nl + o in foes(c): continue
        elif m >= nl:                                         # a lane and a turn: into or out of its neighbour is fine only with room
            pass
        x, i = min(q); out.append([round(x, 2), l, m, len(q), round(float(P[i, 0]), 1), round(float(P[i, 2]), 1), round(float(d[i]))])
    return sorted(out)


if __name__ == "__main__":
    A = dict(a.split("=") for a in sys.argv[2:]); g = G(A.get("graph", f"{OUT}/{sys.argv[1]}.p9g")); J = json.load(open(A.get("path", f"{HERE}/../paths/{sys.argv[1]}.json")))
    T = tight(g, J["edges"], float(A.get("least", 2.6)), float(A.get("near", 130))); n = {int(e): i for i, e in enumerate(J["edges"])}; km = lambda x, z: min((((np.array(J["line"], float).reshape(-1, 3)[:, [0, 2]] - (x, z)) ** 2).sum(1).argmin()), 1 << 30) * J["step_m"] / 1000
    say = lambda l: f"lane {l} (road {g.lane_edge[l]}.{g.lane_idx[l]}{' DRIVE' if int(g.lane_edge[l]) in n else ''})" if l < g.nl else f"turn {l} ({g.lane_edge[g.conn_from[l - g.nl]]}.{g.lane_idx[g.conn_from[l - g.nl]]}>{g.lane_edge[g.conn_to[l - g.nl]]}.{g.lane_idx[g.conn_to[l - g.nl]]})"
    for x, l, m, c, X, Z, d in T: print(f"{x:.2f} m for {c:3d} m, km {km(X, Z):5.2f} {d:3d} m off, {say(l)} | {say(m)}  x {X} z {Z}")
    print(len(T), "pairs"); sys.exit(bool(T))
