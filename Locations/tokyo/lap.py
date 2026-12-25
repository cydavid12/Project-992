"""The 60 s Tokyo lap in numbers (no Blender): python3 Locations/tokyo/lap.py out_dir  -> spec.json and the track files.

Lap coordinate Y, origin at the approved still's rear axle. The world repeats every LAP metres; X is constant.
  -75..60    stretch A: junction A (green when the car arrives), rail bridge, ramp       60..204 tunnel, centre MID
  204..490   stretch B: ramp up, street, junction B (red light, 5 s stop at Y = B0), street; 490 is -75 of the next lap
Frame 0 is at Y = START, about 6 s before the tunnel mouth; frame 720 (arrival join) about 6 s after its exit.
"""
import json, math, os, sys

LAP, MID, MOUTH, EXIT = 565., 132., 60., 204.
B0, START, FRAMES, FPS = 350., -27., 1800, 30


def profile(y, lap=LAP, flat=None):
    """Road height: the street falls under the bridge into the tunnel and climbs back behind it as a mirror image.
    flat 'after' / 'before': the long level tunnel used only by the departure / arrival clips."""
    if lap:
        y = (y - MID + lap / 2) % lap + MID - lap / 2 if flat is None else y
    if y > MID:
        y = MID if flat == "after" else 2 * MID - y
    elif flat == "before":
        y = MID
    if y <= 14:
        return 0.
    if y <= 30:
        return -.075 * (y - 14) ** 2 / 32
    if y <= 107:
        return -.6 - .075 * (y - 30)
    return -6.375 - .075 * ((y - 107) - (y - 107) ** 2 / 50)


# Night roadworks close the kerb side behind junction B: the lane shifts right and back, with indicators.
WORKS, SHIFT = (398., 424., 446., 472.), .5


def offset(y):
    """x of the ego line."""
    a, b, c, d = WORKS
    ease = lambda t: .5 - .5 * math.cos(math.pi * min(max(t, 0.), 1.))
    return SHIFT * (ease((y - a) / (b - a)) - ease((y - c) / (d - c)))


def spec():
    n = int(LAP / 5)
    pts = [[offset(START + LAP * i / n), START + LAP * i / n, profile(START + LAP * i / n)] for i in range(n + 1)]
    g = lambda y, f: (profile(y + .05, LAP, f) - profile(y - .05, LAP, f)) / .1
    return dict(id="tokyo_loop", points=pts, yaw_step=0., smooth=.8, duration=FRAMES / FPS, speed_limit=13.2, surface="wet", mood="calm", seed=992,
                stops=[dict(s=B0 - START, hold=5.)], indicators=[dict(side="r", s0=WORKS[0] - 22. - START, s1=WORKS[1] - 8. - START), dict(side="l", s0=WORKS[2] - 12. - START, s1=WORKS[3] - 8. - START)],
                tunnel=dict(departure=dict(grade=[[d, g(START + d, "after")] for d in range(0, 301, 2)])))


def export(out):
    """Write spec.json, the three clips and track.json into out; returns (clips, meta)."""
    os.makedirs(out, exist_ok=True)
    m = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Motion")
    if m not in sys.path:
        sys.path.insert(0, m)
    import track
    s = spec()
    clips, meta = track.build(s)
    # the arrival leaves the level tunnel by the mirrored ramp, measured back from where the car is at the join
    y = START + float(clips["loop"]["s"][track.PRE + 2880])
    g = lambda q: (profile(q + .05, LAP, "before") - profile(q - .05, LAP, "before")) / .1
    s["tunnel"]["arrival"] = dict(grade=[[d, g(y - d)] for d in range(0, 301, 2)])
    clips, meta = track.build(s)
    json.dump(s, open(os.path.join(out, "spec.json"), "w"))
    track.export(clips, meta, out)
    return clips, meta


if __name__ == "__main__":
    clips, meta = export(os.path.abspath(sys.argv[1]))
    import track
    lp = clips["loop"]; Y = START + lp["s"][track.PRE:track.PRE + 7200:4]; v = lp["v"][track.PRE:track.PRE + 7200:4]
    still = [i for i in range(FRAMES) if v[i] < 1e-6]
    print("lap %.2f m; frame 720 at Y %.1f; still frames %d..%d; speed at 0/720 %.1f/%.1f; mouth frame %d exit frame %d" % (
        meta["loop_length"], Y[720], still[0], still[-1], v[0], v[720], next(i for i in range(FRAMES) if Y[i] > MOUTH), next(i for i in range(FRAMES) if Y[i] > EXIT)))
    for n, sgn in (("departure", 1), ("arrival", -1)):
        q = clips[n]; yy = START + q["s"][track.PRE:track.PRE + 1441:4]
        print(n, "crosses the mouth at clip frame", int((yy < (MOUTH if sgn > 0 else EXIT)).sum()), "ends", yy[0].round(1), yy[-1].round(1))
    print("largest sideways offset %.2f m" % float(abs(lp["x"]).max()))
    print("road contact error max %.4f m" % max(abs(float(z) - profile(START + float(a))) for z, a in zip(lp["z"][track.PRE:track.PRE + 7200:20], lp["s"][track.PRE:track.PRE + 7200:20])))
