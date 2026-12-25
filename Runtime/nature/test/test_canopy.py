"""python3 Runtime/nature/test/test_canopy.py   street trees and their placing, without a built city (place.py runs on a drawn street)."""
import os, sys, types
import numpy as np, shapely
from shapely.geometry import LineString, Point, box
N = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [N, os.path.join(N, "..", "..", "World")]
import canopy, plants, place, json, tempfile
if not os.path.exists(f"{plants.ROOT}/cache/nature/twigs/twigs.json"):
    plants.ROOT = tempfile.mkdtemp(); os.makedirs(f"{plants.ROOT}/cache/nature/twigs"); json.dump({s["cards"][0]: dict(m=.6) for s in canopy.S.values()}, open(f"{plants.ROOT}/cache/nature/twigs/twigs.json", "w"))
VAR = {}
for k, s in canopy.S.items():
    for v in range(4):
        _, P, par, rad, sway, ph, tip, C = canopy.skeleton(k, v); q = np.arange(1, len(P)); assert (par[1:] < q).all(), "parents first"; assert (rad > 0).all() and (rad[q] <= np.maximum(rad[par[q]] * 1.3, .03))[par[q] > 0].all(), (k, v, "a branch thicker than its limb"); assert (sway[q] >= sway[par[q]] - 1e-9).all()
        T = [canopy.tree(k, v, l) for l in range(4)]; n = [t.tris() for t in T]; p = np.concatenate(T[0].v); assert n[0] > 2 * n[1] > 3 * n[2] * .9 and n[0] < 34000 and n[2] < 3200 and n[3] < 1800, (k, v, n); assert np.isfinite(p).all()
        def leaves(m): A = m.arrays(); t = np.array([x.startswith("twig") for x in A["slots"]])[A["mat"]]; l = A["loops"][:]; st = np.r_[0, np.cumsum(A["sizes"])[:-1]][t]; a = A["v"][l[st]]; b = A["v"][l[st + 1]]; c = A["v"][l[st + 2]]; return .5 * np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() * 2, a
        A = [leaves(t) for t in T]; assert all(.70 < a[0] / A[0][0] < 1.45 for a in A[1:3]), (k, v, "leaf area jumps between levels", [round(a[0]) for a in A])
        near = np.hypot(A[0][1][:, 0], A[0][1][:, 1]) < 1.6; low = A[0][1][near, 2].min() if near.any() else 9; assert low > (1.0 if k == "seagrape_tree" else 1.6) or v == 2, (k, v, "leaves in the way of people", low); VAR.setdefault(k, []).append([float(p[:, 2].max()), float(max(np.ptp(p[:, 0]), np.ptp(p[:, 1])))])
for v in range(4): q = np.concatenate(canopy.heave("root_heave", v, 0).v); assert q[:, 1].min() >= -.96 and q[:, 2].max() < .22, "paving over the gutter"
# a street of 230 m, 11 m wide, paved 5 m to both sides, houses behind
VAR.update(seagrape=[[3.6, 4]] * 4, **{k: [[9, 5.]] * 4 for k in ("palm_coconut", "palm_royal", "palm_sabal")}); road = LineString([(10, -120), (240, -120)])
link = types.SimpleNamespace(id=7, name="Euclid Avenue", kind="residential", length=230., s=np.array([0, 230.]), ul=np.array([-5.5, -5.5]), ur=np.array([5.5, 5.5]), poly=road.buffer(5.5, cap_style=2), bridge=False, urban=True, at=lambda s, u: np.array([10 + s, -120 - u, 0.]))
cls = dict(pave=road.buffer(10.5, cap_style=2).difference(link.poly), road=link.poly); place.VAR = VAR; place.OCEAN = place.ROYAL = place.DATE = shapely.Polygon(); H = lambda p: np.zeros(len(p))
place.G = types.SimpleNamespace(classes=lambda b: cls, links=[link], juncs=[], car=link.poly, H=H, kerb_h=H, main=shapely.Polygon(), urban=box(0, -256, 256, 0)); place.K = types.SimpleNamespace(houses=[types.SimpleNamespace(poly=box(10, -100, 240, -90))], tree=shapely.STRtree([box(10, -100, 240, -90)]))
t = place.Tile(0, 0); t.junc = []; t.rows(); n = {k: len(v) // 7 for k, v in t.P.items()}; print(n); assert any(k.split("|")[0] in canopy.S for k in n)
def fields(t, names): return np.array([v[i:i + 7] for k, v in t.P.items() if k.split("|")[0] in names for i in range(0, len(v), 7)])
place.SCAN = {"0_0": dict(trees=[[20 + 9 * i, -120 + 6.6 * (1 if i % 2 else -1), 9., 10., "broad", 0] for i in range(24)], cover=[0xffff] * 16)}; t = place.Tile(0, 0); t.junc = []; t.measured(); print({k: len(v) // 7 for k, v in t.P.items()}); a = fields(t, canopy.S); h = fields(t, ("root_heave",)); assert len(a) == 24 and len(h) > 5
for r in h: x, y, yaw = r[0], -r[2], r[3]; assert abs(y + 120 + np.cos(yaw) * 1.5) > abs(y + 120), "paving must open away from the road"
sides = [{k.split("|")[0] for k, v in t.P.items() if k.split("|")[0] in canopy.S for i in range(0, len(v), 7) if (v[i + 2] > 120) == s and v[i] < 90} for s in (0, 1)]; print("kinds on the two sides of the first 90 m:", sides); assert min(map(len, sides)) <= 2
print("canopy: ok")
