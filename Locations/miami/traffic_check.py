"""Tools/bl light Locations/miami/traffic_check.py -- track_dir [clip] : bumper distances of every pair of vehicles on our carriageway through the clip, our car and camera included."""
import os, sys
import bpy
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); os.environ["MIA_SKIP"] = "ground,wear,boulevard,plants,furniture,signals,signs,path,port,homes,skyline,sea,boats"
import scene; scene._paths(); import lap, place, common
a = sys.argv[sys.argv.index("--") + 1:]; clip = a[1] if len(a) > 1 else "loop"; common.clear_scene(); d = dict(np.load(a[0] + "/loop.npz")); w = np.isin(d["frame"], np.arange(1800)); c = dict(np.load(a[0] + "/%s.npz" % clip))
off = {"loop": 0., "departure": 0., "arrival": float(np.interp(720, d["frame"], d["s"])) - float(np.interp(360, c["frame"], c["s"]))}[clip]; ego = dict(s=d["s"][w], frame=c["frame"], here=c["s"] + off, x=c["x"], y=c["y"])
road = place.Place.roads; place.Place.roads = lambda self: None; P = place.Place(clip, ego, "draft", __import__("json").load(open(a[0] + "/track.json"))); n = {"loop": 1800}.get(clip, 360) + 1; k = slice(1, n + 1); me = np.interp(place.FR, c["frame"], ego["here"])
T = [("ego", me, lap.ego_u(me), 3.6, -1.1)] + [(kd, S, u, *((9.2, -2.6) if kd == "city_bus" else (6.6, -2.4) if kd == "box_truck" else (4.6, -1.3) if kd == "van" else (3.8, -1.1))) for kd, S, u, _ in P.tracks]; bad = 0
for i in range(len(T)):
    for j in range(i + 1, len(T)):
        A, B = T[i], T[j]; best = 1e9
        for q in (-1, 0, 1):
            x, y = A[1][k], B[1][k] + q * lap.LAP; gap = np.maximum(y + B[4] - (x + A[3]), x + A[4] - (y + B[3])); side = np.abs(A[2][k] - B[2][k]) < 2.35; m = np.where(side, gap, 1e9); f = int(m.argmin())
            if m[f] < best:
                best, at = float(m[f]), f
        if best < 6:
            print("CLOSE %s - %s %.1f m at frame %d" % (A[0], B[0], best, at)); bad += best < 1.5
cam = me - 6.6                                                    # the camera must never be inside a neighbour
for kd, S, u, f1, r1 in T[1:]:
    for q in (-1, 0, 1):
        y = S[k] + q * lap.LAP; hit = (np.abs(lap.ego_u(me)[k] - u[k]) < 1.9) & (cam[k] > y + r1 - 1) & (cam[k] < y + f1 + 1)
        if hit.any():
            print("CAMERA in", kd, "frames", np.flatnonzero(hit)[[0, -1]]); bad += 1
print("TRAFFIC", clip, "ok" if not bad else "%d faults" % bad, flush=True)
