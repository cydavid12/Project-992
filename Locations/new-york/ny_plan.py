"""The 60 s New York lap in numbers (no Blender): python3 Locations/new-york/ny_plan.py OUT_DIR  -> spec and Motion track files.

Real place: Seventh Avenue southbound, 48th to 43rd Street. Lap coordinates = place.json: Y metres south, X metres west (right) of the car's home lane.
  48th -241, 47th -163, 46th -83, 45th (Broadway crosses) -3, 44th 77, 43rd 157, 42nd 242.
The only invention is the underpass that closes the lap: a ramp beside the east kerb goes under 42nd Street (as the First Avenue underpass does under 42nd
at the river) and comes up south of 49th Street. The world repeats every LAP metres.
  171..231  ramp down beside One Times Square    231..327  tunnel, lowest at MID    327..387 = -306..-246 of the next lap: ramp up
  -103      red light at 46th Street, stopped car
Frame 0 is at START, frame 720 (arrival join) just after the ramp up.
"""
import json, math, os, sys

LAP, MOUTH, EXIT, RAMP = 633., 231., 327., 60.
MID = (MOUTH + EXIT) / 2
STOP, START, FRAMES, FPS = -103., 106., 1800, 30
TOP, DOWN = EXIT - LAP + RAMP, MOUTH - RAMP              # street level begins and ends (street coordinates)
CROSS = {48: -241., 47: -163., 46: -83., 45: -3., 44: 77., 43: 157., 42: 242., 41: 327.}
J1 = CROSS[46]
HOLD = 3.2
GRADE = .11
LEFT, RIGHT, RIGHT2 = -3.2, 3.2, 6.4                     # neighbouring lanes, all southbound
CUT_L, CUT_R = -4.85, 1.95                               # clear width of the ramps and the tunnel: two lanes
LANE = ((-46., -8., 0., RIGHT), (46., 86., RIGHT, 0.))  # round a steam repair in the home lane at 44th to 45th Street
INDICATE = (("r", -64., -10.), ("l", 30., 76.))


def smooth(a, b, x):
    t = min(max((x - a) / (b - a), 0.), 1.)
    return t * t * t * (10 - 15 * t + 6 * t * t)


def ramp(d):
    """Depth reached d metres after the top of a ramp: eased in over 14 m, then steady, flattening over the first 30 m of the tunnel."""
    e, l = 14., RAMP + 12.
    if d <= 0:
        return 0.
    if d < e:
        return GRADE * d * d / (2 * e)
    if d < l:
        return GRADE * (d - e / 2)
    q = min(d - l, 30.)
    return GRADE * (l - e / 2) + GRADE * (q - q * q / 60.)


def profile(y, flat=None):
    """Road height. flat 'after' / 'before': the long level tunnel used only by the departure / arrival clips."""
    if flat is None:
        y = (y - MID + LAP / 2) % LAP + MID - LAP / 2
    if y > MID:
        y = MID if flat == "after" else 2 * MID - y
    elif flat == "before":
        y = MID
    return -ramp(y - DOWN)


def lane_x(y):
    y = (y - MID) % LAP + MID - LAP
    x = 0.
    for a, b, p, q in LANE:
        if y >= a:
            x = p + (q - p) * smooth(a, b, y)
    return x


# signals of the avenue, seconds of the loop. 46th turns red as the car comes up to it; the others are green when it passes and red for the crowd in between
RED, GO = 30.6, 43.6                                     # 46th Street, checked against the exported track by main()
PHASE = {48: (3., 17.), 47: (44., 58.), 46: (RED, GO), 45: (22., 37.), 44: (20., 36.), 43: (24., 44.), 42: (26., 46.), 41: (0., 60.)}


def signal(j, t):
    t %= FRAMES / FPS; r, g = PHASE[j]
    return "red" if r <= t < g else "amber" if r - 3. <= t < r else "green"


def spec():
    n = int(LAP / 2.5)
    g = lambda y, f: (profile(y + .05, f) - profile(y - .05, f)) / .1
    pts = [[lane_x(START + LAP * i / n), START + LAP * i / n, profile(START + LAP * i / n)] for i in range(n + 1)]
    return dict(id="new_york_loop", points=pts, yaw_step=0., smooth=.8, duration=FRAMES / FPS, speed_limit=[[0., 14.7], [90., 14.7], [270., 14.7], [330., 15.3], [LAP, 15.]], surface="wet", mood="brisk", seed=1912,
                stops=[dict(s=(STOP - START) % LAP, hold=HOLD)], indicators=[dict(side=k, s0=(a - START) % LAP, s1=(b - START) % LAP) for k, a, b in INDICATE],
                tunnel=dict(departure=dict(grade=[[d, g(START + d, "after")] for d in range(0, 301, 2)])))


def write(out):
    """Motion's files for the three clips. Returns (clips, meta)."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Motion"))
    import track
    os.makedirs(out, exist_ok=True)
    s = spec()
    clips, _ = track.build(s)
    y = START + float(clips["loop"]["s"][track.PRE + 2880])       # where the car is at the arrival join
    s["tunnel"]["arrival"] = dict(grade=[[d, (profile(y - d + .05, "before") - profile(y - d - .05, "before")) / .1] for d in range(0, 301, 2)])
    clips, meta = track.build(s)
    json.dump(s, open(os.path.join(out, "spec.json"), "w"))
    track.export(clips, meta, out)
    return clips, meta


if __name__ == "__main__":
    import numpy as np
    clips, meta = write(os.path.abspath(sys.argv[1]))
    import track
    lp = clips["loop"]; k = slice(track.PRE, track.PRE + 7200, 4)
    Y, v = lp["y"][k], lp["v"][k]; F = np.arange(len(Y)) / FPS
    still = np.nonzero(v < 1e-6)[0]; at = lambda y: round(float(np.interp(y if y > START else y + LAP, Y, F)), 1)
    print("lap %.2f; still %.1f..%.1f s; v0 %.1f v720 %.1f vmax %.1f; Y720 %.1f; mouth %.1f exit %.1f s" % (meta["loop_length"], F[still[0]], F[still[-1]], v[0], v[720], v.max(), Y[720] - LAP, at(MOUTH), at(EXIT)))
    for j in (48, 47, 46, 45, 44, 43, 42):
        t = at(CROSS[j]); print(j, "passed at", t, "s", signal(j, t), PHASE[j])
    print("signal ok", signal(46, F[still[0]]) == "red", abs(F[still[-1]] - GO))
    print("max lateral accel %.2f, contact error %.4f m, vertical accel %.2f" % (np.abs(np.gradient(np.gradient(lp["x"][k], 1 / FPS), 1 / FPS))[5:-5].max(), max(abs(float(z) - profile(float(y))) for z, y in zip(lp["z"][k], Y)), np.abs(np.gradient(np.gradient(lp["z"][k], 1 / FPS), 1 / FPS))[5:-5].max()))
    for n in ("departure", "arrival"):
        q = clips[n]["y"][track.PRE:track.PRE + 1441:4]; print(n, "Y %.1f..%.1f" % (q[0], q[-1]), "v", clips[n]["v"][track.PRE].round(1), clips[n]["v"][track.PRE + 1440].round(1))
    print(meta.get("mouth_from_join"))
