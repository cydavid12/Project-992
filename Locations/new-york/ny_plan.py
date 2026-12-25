"""The 60 s New York lap in numbers (no Blender): python3 Locations/new-york/ny_plan.py OUT_DIR  -> spec and Motion track files.

Lap coordinate Y = car rear axle, world +Y = direction of travel, +X = kerb side. The world repeats every LAP metres.
  -75..60    theatre block, open cut from 14            60..204   tiled tunnel under the bridge anchorage, lowest at MID
  204..250   open cut climbing to the avenue            262       junction J0 (green)
  350        red light, stopped car; junction J1 at 366 376..498  theatre block with one lane change
  508        junction J2 (green)                        565-75    is -75 of the next lap
Frame 0 is at START, frame 720 (arrival join) about 80 m after the tunnel exit.
"""
import json, math, os, sys

LAP, MID, MOUTH, EXIT = 565., 132., 60., 204.
STOP, START, FRAMES, FPS = 350., -27., 1800, 30
J0, J1, J2 = 262., 366., 508.
HOLD = 5.
# cross-section, metres right of the ego home lane; two-way avenue, 30 mph signed for this fictional street
INNER, YELLOW, ON1, ON2 = -3.2, -4.8, -6.4, -9.6
KERB_R, KERB_L, FACE_R, FACE_L = 4.1, -13.7, 9.1, -18.7
CUT_L, CUT_R = -14.7, 2.8                  # clear width of the open cut, walkways included; two tubes behind it
AXIS = -4.8                                # middle of the anchorage and the bridge
SPREAD = -2.55                             # the oncoming lanes move this far left to enter their own tube
HALF = 5.                                  # half roadway of a cross street
LANE = ((388., 430., 0., INNER), (452., 494., INNER, 0.))   # round a cab stopped at the theatre kerb
INDICATE = (("l", 372., 428.), ("r", 446., 490.))


def smooth(a, b, x):
    t = min(max((x - a) / (b - a), 0.), 1.)
    return t * t * t * (10 - 15 * t + 6 * t * t)


def profile(y, flat=None):
    """Road height. flat 'after' / 'before': the long level tunnel used only by the departure / arrival clips."""
    if flat is None:
        y = (y - MID + LAP / 2) % LAP + MID - LAP / 2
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


def shift(y):
    """Sideways move of the oncoming lanes on the ramps, where the two directions part for their tubes."""
    y = (y + 75.) % LAP - 75.
    return SPREAD * smooth(15., 50., y) * (1. - smooth(214., 249., y))


def lane_x(y):
    y = (y + 75.) % LAP - 75.
    x = 0.
    for a, b, p, q in LANE:
        if y >= a:
            x = p + (q - p) * smooth(a, b, y)
    return x


def signal(j, t):
    """Avenue phase. J1 turns red as the car comes up to it; people get 13 s, the cross street clears before green."""
    t %= FRAMES / FPS
    if j == 1:
        return "amber" if RED - 3. <= t < RED else "red" if RED <= t < GO else "green"
    if j == 0:                                           # red only while the car is far away
        return "amber" if 41. <= t < 44. else "red" if 44. <= t < 56. else "green"
    return "amber" if 8. <= t < 11. else "red" if 11. <= t < 24. else "green"


RED, GO = 21.5, 38.1                                     # checked against the exported track by main()


def spec():
    n = int(LAP / 2.5)
    g = lambda y, f: (profile(y + .05, f) - profile(y - .05, f)) / .1
    pts = [[lane_x(START + LAP * i / n), START + LAP * i / n, profile(START + LAP * i / n)] for i in range(n + 1)]
    return dict(id="new_york_loop", points=pts, yaw_step=0., smooth=.8, duration=FRAMES / FPS, speed_limit=13.4, surface="wet", mood="flow", seed=1912,
                stops=[dict(s=STOP - START, hold=HOLD)], indicators=[dict(side=k, s0=a - START, s1=b - START) for k, a, b in INDICATE],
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
    Y, v = lp["y"][k], lp["v"][k]
    still = np.nonzero(v < 1e-6)[0]
    at = lambda y: round(float(np.interp(y, Y, np.arange(len(Y)))) / FPS, 1)
    print("lap %.2f; still %.1f..%.1f s; v0 %.1f v720 %.1f vmax %.1f; Y720 %.1f; mouth %.1f exit %.1f s; J0 %.1f J1 %.1f J2 %.1f s; lane change starts %.1f s" % (
        meta["loop_length"], still[0] / FPS, still[-1] / FPS, v[0], v[720], v.max(), Y[720], at(MOUTH), at(EXIT), at(J0), at(J1), at(J2), at(LANE[0][0])))
    print("signals ok:", signal(1, still[0] / FPS) == "red", abs(still[-1] / FPS - GO) < 1.2, signal(0, at(J0)) == "green", signal(2, at(J2)) == "green")
    print("max lateral accel %.2f, contact error %.4f m" % (np.abs(np.gradient(np.gradient(lp["x"][k], 1 / FPS), 1 / FPS))[5:-5].max(),
          max(abs(float(z) - profile(float(y))) for z, y in zip(lp["z"][k], Y))))
    for n in ("departure", "arrival"):
        q = clips[n]["y"][track.PRE:track.PRE + 1441:4]
        print(n, "Y %.1f..%.1f" % (q[0], q[-1]), "v", clips[n]["v"][track.PRE].round(1), clips[n]["v"][track.PRE + 1440].round(1), {a: b for a, b in meta["clips"][n].items() if a != "render"} if len(str(meta["clips"][n])) < 4000 else "")
    print({a: b for a, b in meta["camera"].items()}, meta.get("mouth_from_join"))
