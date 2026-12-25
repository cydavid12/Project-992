"""Proves route_audit.py and the ground rule of houses with planted faults, without a built city: python3 Runtime/worldgen/test_route.py"""
import copy, sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import route_audit as R, wg_buildings as B, wg_check as K
p, tiles, seen, roofs, D = R.load("miami"); L = np.array(p["line"], float); P = np.c_[L[:, 0], -L[:, 2]]
def check(name, ok): print("ok    " if ok else "FAILED", name); bad.append(name) if not ok else None
bad = []
check("clean data", R.faults(tiles, P) == ([], []))
q = (P[400] + P[401]) / 2; k = f"{int(q[0] // 256)}_{int(-q[1] // 256)}"; t = copy.deepcopy(tiles); t[k]["trees"].append([*q, 8, 4, "palm", 1]); check("trunk in the lane is found", len(R.faults(t, P)[0]) == 1)
t = copy.deepcopy(tiles); o = t[k]["trees"][0]; t[k]["trees"].append([o[0] + .5, *o[1:]]); check("tree standing twice is found", len(R.faults(t, P)[1]) >= 1)
check("every stretch has a row", len(list(R.rows("miami"))) == int(p["length_m"] // 250) + 1)
check("a house mapped 0.1 to 1.6 m up stands on the ground", [B.lifted({"min_height": z}) for z in (None, .1, 1.6)] == [0, 0, 0])
check("a passage or bridge between houses stays up", [B.lifted({"min_height": z}) for z in (2.5, 12.)] == [2.5, 12.])
check("wg_check finds a house in the air", K.in_the_air("a", .8, 2.8, 2.0) and not K.in_the_air("a#1", .8, 2.8, 2.0) and not K.in_the_air("a", 0, 2.8, 2.0) and not K.in_the_air("a", 5, 7, 2.0))
sys.exit(bool(bad))
