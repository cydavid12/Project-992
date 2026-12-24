"""Numbers for people*.py without Blender: loop closure, planted feet, knee bend, reach. Run: python3 World/people_check.py"""
import os
import sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import people
import people_motion as M


def main():
    line = [(0, 0, 0), (0, 60, 0)]; bend = [(0, 0, 0), (2, 20, .5), (8, 40, 1.5)]
    sets = dict(walkers=people.loop_walkers(line, per_100m=14, seed=1, umbrella=.4), groups=people.loop_groups(line, 4, seed=2), chat=people.chat_groups([(0, 0, 0, 0, 2), (4, 0, 0, 1, 4)], seed=3), cross=people.loop_crosswalk((-6, 30, .1), (6, 30, .1), n=8, seed=2),
                bicycle=people.loop_riders(line, "bicycle", 3, seed=4), scooter=people.loop_riders(bend, "scooter", 3, seed=5), hikers=people.loop_hikers(bend, 3, seed=6), vendor=people.vendor(0, 0, 0, 1., seed=7), idle=people.plan_idle([(3, 3, 0, 1.)], seed=3))
    bad = 0
    for n, A in sets.items():
        gap = people.check(A); slide = reach = 0.; knee = []
        for a in A:
            for b in a.get("chain", (a,)):
                t = max(b["t_start"], 0.)+np.arange(0, 6, 1/60.) if b["speed"] else np.arange(0, 6, 1/60.); E = M.evaluate(b, t+(3. if b["speed"] else 0)); reach = max(reach, float(E["reach"].max()))
                for q in ("R", "L"):
                    J = E["J"]; u, w = J[f"thigh_{q}"]-J[f"shin_{q}"], J[f"foot_{q}"]-J[f"shin_{q}"]; knee.append(180-np.degrees(np.arccos(np.clip((u*w).sum(1)/np.linalg.norm(u, axis=1)/np.linalg.norm(w, axis=1), -1, 1))))
                    if E["contact"]:                                   # the foot must stand still on the ground while it is flat
                        c = E["contact"][q]; v = np.linalg.norm(np.diff(J[f"toe_{q}"][:, :2], axis=0), axis=1)*60; pit = np.abs(E["feet"][q][1])[1:]; m = c[1:] & c[:-1] & (pit < .001); slide = max(slide, float(v[m].max()) if m.any() else 0.)
        k = np.concatenate(knee); ok = slide < .05 and reach < .03; bad += not ok; print(f"{n:9s} {len(A):3d} actors  closure {gap:.1e} m  foot slide {slide:.3f} m/s  leg over-reach {reach*1000:.1f} mm  knee bend min/median/max {k.min():.0f}/{np.median(k):.0f}/{k.max():.0f} deg  {'ok' if ok else 'CHECK'}")
    sys.exit(bad > 0)


if __name__ == "__main__":
    main()
