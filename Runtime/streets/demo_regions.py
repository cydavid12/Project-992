"""One street bench per region: cross-sections read from openly licensed dashcam photographs. -> cache/streets/demo/<region>.glb and _place.json"""
import os, sys, numpy as np
from streetmesh import *; from placement import Placer
import furniture as F; from parts import Asset
from demo_miami import OUT, L as W
stripe = lambda n, L, c=(5, 3): [[i * 1., i * 1. + .99, c[i % 2]] for i in range(n)]
def clutter(l, K, rng, covers=.4, patches=1., sq=False, first=0):
    for _ in range(int(l.L / 22 * (1 + patches))):
        s, i = rng.uniform(4, l.L - 9), rng.integers(first, len(l.lanes) - first); u = rng.uniform(l.b[i] + .2, max(l.b[i + 1] - 1.6, l.b[i] + .3)); x = rng.random()
        if x < covers * .5: l.mark(K, "cover", s, s + .9, u, u + .9, rng.integers(0, 3), 0, rng.random())
        elif x < .85: l.mark(K, "patch", s, s + rng.uniform(1, 8), u, min(u + rng.uniform(.7, 2.2), l.b[i + 1] - .05), 0, rng.uniform(.4, 1), rng.random())
        else: l.mark(K, "stain", s, s + 1.4, u, u + .8, 0, rng.uniform(.4, .9), rng.random())
def ny():
    side = dict(gutter=0., kerb=.15, band=1.2, path=3.6); pk, dr = W(2.6, .25), W(3.2, .9); a = Leg([[0, 0, 0], [0, 230, .5]], [pk, dr, dr, dr, W(2.6, .2)], ["none", "solid", "dash", "dash", "solid", "none"], dict(left=side, right=side)); K = Mesh(); rng = np.random.default_rng(3); s0 = 30
    a.mark(K, "crosswalk", s0, s0 + 4., a.b[0], a.b[-1], 0, 1.2, .05); a.mark(K, "box", s0 - 2.0, s0 - 1.4, a.b[0] + 2.6, a.b[-1] - 2.6); [a.drops[x].append((s0 + 2, 1.5)) for x in a.drops]; clutter(a, K, rng, .5, 2.2); p = Placer("new-york", 2); p.street(a, kind="avenue"); p.run(a, "left", "scaffold_bay", 60, 96, 3.55); d = pave_pos(a, "right", 36.5, .85); p.put("signal_ny", d, 180, state=.5, blade=9); return a, K, p, []
def tokyo():
    side = dict(gutter=.5, kerb=.15, band=.6, path=2.9); a = Leg([[0, 0, 0], [0, 120, 0], [6, 230, 0]], [W(3.1, .6), W(3.1), W(3.1), W(3.1, .6)], ["solid", "dash", ["y_solid", "y_solid"], "dash", "solid"], dict(left=side, right=side)); K = Mesh(); s0 = 40
    a.mark(K, "crosswalk", s0, s0 + 4., a.b[0], a.b[-1], 0, .9, .05); a.mark(K, "box", s0 - 2.45, s0 - 2., a.b[0] + .1, a.b[2] - .1); [a.drops[x].append((s0 + 2, 1.7)) for x in a.drops]; clutter(a, K, np.random.default_rng(4), .8, .6); p = Placer("tokyo", 2); p.put("signal_mast_jp", pave_pos(a, "left", 45.5, .6), 180, state=.5); p.items["signal_mast_jp"][0][3] = 0; p.items["signal_mast_jp"][0][3] = 180.; p.street(a, kind="avenue"); [p.kerbside(a, "right", s, "pole_concrete", x=.4) for s in (18, 52, 84, 116)]; p.run(a, "left", "guard_pipe", 48, 100, .35); return a, K, p, []
def dubai():
    st = dict(gutter=0., kerb=.18, bed=0, band=1.0, path=3., paint=stripe(230, 230)); a = Leg([[0, 0, 0], [0, 100, 0], [-8, 230, 0]], [W(3.65)] * 4, ["y_solid", "dash", "dash", "dash", "solid"], dict(left={**st, "bed": 3., "band": 0, "path": .3}, right=st)); K = Mesh(); clutter(a, K, np.random.default_rng(4), .3, .1); p = Placer("dubai", 2); [p.put("lamp_double", pave_pos(a, "left", s, 1.6), 90) for s in (25, 65, 105, 145, 185)]; p.street(a, sides=("right",), kind="avenue"); return a, K, p, []
def curve(region, lanes, lines, rails, posts=None, pole=None, H=None):
    t = np.linspace(0, 1, 40); pts = np.c_[-26 * t ** 2, 230 * t, 7 * t ** 1.5]; side = dict(gutter=0., kerb=0.); a = Leg(pts, lanes, lines, dict(left=side, right=side), step=3.); K = Mesh(); clutter(a, K, np.random.default_rng(6), .0, .7); p = Placer(region, 3); [p.run(a, *r) for r in rails]
    if posts:
        for s in np.arange(8, 225, 50 if posts != "snow_pole" else 25): [p.put(posts, a.pos(np.array([s]), np.array([a.edge(sd) + sg * .9]))[0], 180, lean=2.) for sd, sg in (("left", -1), ("right", 1))]
    return a, K, p, []
B = {"new-york": ny, "tokyo": tokyo, "dubai": dubai,
 "swiss-alps": lambda: curve("swiss-alps", [W(3.2)] * 2, ["solid", "dash", "solid"], [("right", "wbeam", 20, 210, .8)], "snow_pole"), "norway": lambda: curve("norway", [W(3.1)] * 2, ["short", ["y_dash", "y_dash"], "short"], [("right", "wbeam", 0, 225, .7)], "edge_post"),
 "iceland": lambda: curve("iceland", [W(3.3)] * 2, ["solid", "dash", "solid"], [], "edge_post_yellow"), "amalfi": lambda: curve("amalfi", [W(2.8)] * 2, ["solid", ["double", "double"], "solid"], [("right", "parapet_stone", 0, 225, .45)])}
def build(n):
    a, K, p, _ = B[n](); R, P = Mesh(), Mesh(); a.road(R)
    for sd in ("left", "right"):   # soft shoulder where there is no kerb
        if a.sides[sd]["kerb"] <= 0: sg = -1 if sd == "left" else 1; s, u = np.meshgrid(a.S, [0, .5, 1.6, 9.], indexing="ij"); q = a.pos(s, a.edge(sd) + sg * u); q[..., 2] -= .02 + u * .05; P.put(q, np.stack([s, u], -1), np.stack([u + .3, u * 0], -1), (5 / 255, 0, 0, 0))
    a.pave(P); pr = dict(road=R.arrays(), pave=P.arrays()); K.v and pr.update(marks=K.arrays()); glb(os.path.join(OUT, n + ".glb"), pr); print(n, p.save(os.path.join(OUT, n + "_place.json")))
if __name__ == "__main__": [build(n) for n in sys.argv[1:] or B]
