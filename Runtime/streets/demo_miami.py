"""Bench scene: a real kind of place, Alton Road at 12th Street, Miami Beach (dimensions read from the photographs, invented names)."""
import json, os, sys, numpy as np
from streetmesh import *
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); OUT = os.path.join(ROOT, "cache", "streets", "demo"); os.makedirs(OUT, exist_ok=True)
L = lambda w, use=.7, **k: dict(w=w, use=use, **k)
def build():
    side = dict(gutter=.45, kerb=.15, band=1.1, path=2.6)
    pk = L(2.4, .15); main = [pk, L(3.2), L(3.2), L(3.2, .5), L(3.2), L(3.2), pk]                      # centre turn lane
    ln = ["solid", ["solid", "solid"], "dash", ["y_dash_solid", "y_dash_solid"], ["y_dash_solid", "y_dash_solid"], "dash", "solid", "none"]; ln[0] = "none"
    near = [pk, L(3.2), L(3.2), L(3.2, .5), L(3.2), L(3.2), pk]; nl = ["none", "solid", "solid", ["y_double", "y_double"], "solid", "solid", "solid", "none"]
    cross = [L(2.3, .15), L(3.2), L(3.2), L(2.3, .15)]; cl = ["none", "solid", ["y_double", "y_double"], "solid", "none"]
    hm, hc, r = 21.8 / 2 - .0 + .45, 11 / 2 + .45, 7.; tm, tc = hc + r, hm + r; A = {}
    A["s"] = Leg([[0, -150, 0], [0, -tm, 0]], near, nl, dict(left=side, right=side), seed=1); A["n"] = Leg([[0, tm, 0], [0, 260, .3]], main, ln, dict(left=side, right=side), seed=2)
    A["w"] = Leg([[-150, 0, 0], [-tc, 0, 0]], cross, cl, dict(left=side, right=side), seed=3); A["e"] = Leg([[tc, 0, 0], [150, 0, 0]], cross, cl, dict(left=side, right=side), seed=4)
    J = [(A["s"], "end"), (A["n"], "start"), (A["w"], "end"), (A["e"], "start")]; R, K, P = Mesh(), Mesh(), Mesh(); rng = np.random.default_rng(7)
    for (l, e) in J:
        s = l.L - 2.2 if e == "end" else 2.2
        for sd in l.drops: l.drops[sd].append((s, 1.4))
        q = -1 if e == "end" else 1; a, b = sorted((s - 1.5 * 1, s + 1.5)); l.mark(K, "crosswalk", a, b, l.b[0], l.b[-1], 0, 1.83 if l.W > 15 else 1.5, .3)
        stop = s + q * (1.5 + 1.2); x0, x1 = (l.b[0], 0) if e == "start" else (0, l.b[-1]); 
        l.mark(K, "box", *sorted((stop, stop + q * .6)), x0 + (2.4 if e == "start" else .1), x1 - (.1 if e == "start" else 2.4), 0)
    n = A["s"]; S = n.L
    for i, g in ((3, 1), (4, 0), (5, 4)):
        for d in (14, 38): m = (n.b[i] + n.b[i + 1]) / 2; n.mark(K, "glyph", S - d - 5, S - d, m - 2.5 + 1.0, m + 2.5 - 1.0, 0, g) if 0 else n.mark(K, "glyph", S - d - 5, S - d, m - 2.5, m + 2.5, 0, g)
    n.mark(K, "hatch", S - 11.5, S - 5.9, n.b[2] + .1, n.b[3] - .1, 0, 2.4)
    for l in A.values():
        for _ in range(int(l.L / 28)):
            s, i = rng.uniform(6, l.L - 9), rng.integers(1, len(l.lanes) - 1); u = rng.uniform(l.b[i] + .3, l.b[i + 1] - 1.2)
            if rng.random() < .45: w = .95; l.mark(K, "cover", s, s + w, u, u + w, rng.integers(0, 3), 0, rng.random())
            elif rng.random() < .5: a, b = rng.uniform(1.2, 6), rng.uniform(.7, 2.2); l.mark(K, "patch", s, min(s + a, l.L - 7), u, u + b, 0, rng.uniform(.35, 1), rng.random())
            else: l.mark(K, "stain", s, s + 1.6, u, u + .9, 0, rng.uniform(.4, .9), rng.random())
        if rng.random() < .8: i = rng.integers(1, len(l.lanes) - 1); m = (l.b[i] + l.b[i + 1]) / 2; s = l.L * .6; l.mark(K, "skid", s, s + 11, m - .9, m + .9, 0, .7, .4)
        l.road(R); l.pave(P)
    for k, q in (("s", "right"), ("n", "left")): A[k].sides[q]["corner_paint"] = 1
    junction(R, P, J, r, seed=20)
    from placement import Placer
    pl = Placer("miami", 5); pl.signals(J, 0)
    for k in "sn": pl.street(A[k], kind="avenue")
    for k in "snwe": pl.studs(A[k])
    for k in "we": pl.street(A[k], kind="side")
    print(pl.save(os.path.join(OUT, "miami_place.json")), len(pl.trees), "tree spots;", len(pl.log), "refused for room")
    glb(os.path.join(OUT, "miami.glb"), dict(road=R.arrays(), marks=K.arrays(), pave=P.arrays())); print({k: len(m.arrays()[1]) for k, m in dict(road=R, marks=K, pave=P).items()}); return A
if __name__ == "__main__": build()
