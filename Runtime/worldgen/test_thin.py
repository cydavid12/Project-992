"""python3 Runtime/worldgen/test_thin.py    the spacing of plants (wg_nature.thin), on made rows and on the measured trees of Miami"""
import gzip, json, math, os, sys
import numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_nature as W
bad = 0
def check(name, ok):
    global bad; bad += not ok; print("ok   " if ok else "WRONG", name)
P = lambda k, x, y, s=1.: [k + "|0", x, y, 0., 0., s, .5, .1]
R = [P("palm_royal", i * 8., 0.) for i in range(20)]
check("a real street row keeps every palm", W.thin(R).all())
check("two crowns in one: one stays", W.thin([P("liveoak", 0, 0, 1.1), P("liveoak", 3, 0)]).tolist() == [True, False])
check("the pit goes with its tree, the other pit stays", W.thin([P("liveoak", 0, 0, 1.1), P("liveoak", 3, 0), P("tree_pit", 3, 0), P("tree_pit", 0, 0)]).tolist() == [True, False, False, True])
check("low plants of other kinds are not touched", W.thin([P("hedge", i * .5, 0) for i in range(9)]).all())
S = json.load(gzip.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "districts", "trees_miami.json.gz")))["tiles"]
R = [P("liveoak" if q[4] == "broad" else "palm_coconut", q[0], q[1], q[2] / 10) for t in S.values() for q in t["trees"] if q[2] >= 4.6]
k = W.thin(R); X = np.array([q[1:3] for q in R]); o = np.array([q[0][0] == "l" for q in R])
check("oaks 10 m apart everywhere", cKDTree(X[k & o]).query(X[k & o], 2)[0][:, 1].min() >= 10)
check("palms 5 m apart everywhere", cKDTree(X[k & ~o]).query(X[k & ~o], 2)[0][:, 1].min() >= 5)
check("no hole is made: every tree taken out has one left within 10 m", cKDTree(X[k]).query(X[~k])[0].max() < 10)
b = np.hypot(X[:, 0] + 2939.9, X[:, 1] + 1308.3) < 150
print("     Miami: %d of %d stay; within 150 m of the Brickell picture %d of %d" % (k.sum(), len(k), (k & b).sum(), b.sum()))
sys.exit(bad > 0)
