"""Lamps that show green to two streams at once although their ways cross or run together (not: turning across the oncoming traffic, which may be green with it).
Whoever has to give way there stands for minutes: km 10.77, two approaches side by side into one lane.   python3 both_green.py miami [graph=<file>] [near=0]      exit code 1 when one lies on the drive"""
import collections, json, os, sys
import numpy as np
from tight import G, HERE, OUT


def streams(g, short=13.0):
    """lamp turn -> the turns it leads through before there is room to wait again (itself, then over stubs without a lamp)"""
    nl = g.nl; out = {}
    for c in np.flatnonzero(g.conn_tls >= 0):
        L = [int(c)]; todo = [int(c)]
        while todo:
            t = int(g.conn_to[todo.pop()])
            if g.lane_len[t] >= short: continue
            for n in range(g.lane_conn0[t], g.lane_conn0[t + 1]):
                if g.conn_tls[n] < 0 and n not in L: L.append(n); todo.append(n)
        out[int(c)] = L
    return out


def heading(g, c):
    l = int(g.conn_from[c]); a = g.lane_p0[l] + g.lane_pn[l] - 1; l2 = l
    if g.lane_len[l] < 3.0: a = g.lane_p0[g.nl + c] + min(1, g.lane_pn[g.nl + c] - 1)
    h = np.array([g.px[a] - g.px[a - 1], g.pz[a] - g.pz[a - 1]]); return h / max(np.hypot(*h), 1e-9)


def both(g):
    S = streams(g); by = collections.defaultdict(list); out = []; nl = g.nl
    for c in S: by[int(g.conn_tls[c])].append(c)
    green = lambda k, c: {i for i in range(g.tls_phases[k]) if g.tls_states[g.tls_state0[k] + i * g.tls_links[k] + g.conn_link[c]] >= 2}
    for k, L in by.items():
        for x, c in enumerate(L):
            for o in L[x + 1:]:
                if g.lane_edge[g.conn_from[c]] == g.lane_edge[g.conn_from[o]]: continue
                t = green(k, c) & green(k, o)
                if not t: continue
                hit = [(a, b) for a in S[c] for b in S[o] if nl + b in g.foe[g.conn_foe0[a]:g.conn_foe0[a + 1]]]
                if not hit or a_shared(S[c], S[o], hit): continue
                cos = float(heading(g, c) @ heading(g, o))
                if cos < -0.5: continue
                out.append((k, c, o, hit[0], round(cos, 2), sum(float(g.phase_dur[g.tls_phase0[k] + i]) for i in t)))
    return out


def a_shared(A, B, hit): return all(a in B or b in A for a, b in hit)


if __name__ == "__main__":
    A = dict(a.split("=") for a in sys.argv[2:]); g = G(A.get("graph", f"{OUT}/{sys.argv[1]}.p9g")); on = {int(e) for e in json.load(open(A.get("path", f"{HERE}/../paths/{sys.argv[1]}.json")))["edges"]}
    e = lambda l: int(g.lane_edge[l]); mine = lambda c: e(g.conn_from[c]) in on and e(g.conn_to[c]) in on; B = both(g); n = 0
    for k, c, o, h, cos, s in B:
        d = mine(c) or mine(o); n += d
        if d or "all" in A: m = g.lane_p0[g.nl + c]; print(f"lamp {k}: {c + g.nl} ({e(g.conn_from[c])}>{e(g.conn_to[c])}) and {o + g.nl} ({e(g.conn_from[o])}>{e(g.conn_to[o])}) green together {s:.0f} s, meet at {h[0] + g.nl}/{h[1] + g.nl}, cos {cos}, {g.m['names'][g.edge_name[e(g.conn_from[c])]]} / {g.m['names'][g.edge_name[e(g.conn_from[o])]]} x {g.px[m]:.0f} z {g.pz[m]:.0f}{'  DRIVE' if d else ''}")
    print(len(B), "pairs in the whole city,", n, "on the drive"); sys.exit(bool(n))
