"""The Nocturne 60 s lap in numbers (no Blender): python3 Locations/nocturne/plan.py OUT_DIR  -> spec.json and the Motion track.

Lap coordinate Y runs along the elevated freight line; the world repeats every LAP metres in Y. x_road(Y) is the centre of the
kerb lane R1, + is the driver's right. Everything is level.
  -15..84    embankment, road straight at the east portal, then easing left round the masonry block (frame 0 at Y = 0)
   84..201   along the block: river on the left, portals of the two freight tunnels in its end walls
  160..276   the road swings back under the line; the clock tower crosses the middle of the picture
  300..535   under the iron trestle, shops with awnings on both sides (frame 720 lies here)
  535..785   out to the river again beside the arched brick viaduct, round a double-parked van
"""
import json, os, sys

LAP, FRAMES, FPS = 800., 1800, 30
R1, EMB, BLK = 0., -16., -26.                   # road reference: under the line, on the embankment, beside the block
MOUTH_OUT, MOUTH_IN = 84., 201.                 # portal faces of the block (departure enters the first, arrival leaves the second)
BLOCK = (84., 201.)
TRESTLE = (300., 540.)                          # the line stands on iron columns here, on brick arches elsewhere
VAN = 678.                                      # double-parked delivery van
LANE = 3.4
STEPS = ((26., 90., EMB, BLK), (160., 276., BLK, R1), (532., 630., R1, EMB))
CHANGE = ((606., 660., 0., -LANE), (692., 746., -LANE, 0.))


def ease(a, b, y):
    t = min(1., max(0., (y - a) / (b - a)))
    return t ** 3 * (10 - 15 * t + 6 * t * t)


def x_road(y):
    y %= LAP
    x = EMB
    for a, b, p, q in STEPS:
        if y > a:
            x = p + (q - p) * ease(a, b, y)
    return x


def x_ego(y):
    x, y = x_road(y), y % LAP
    for a, b, p, q in CHANGE:
        x += (q - p) * ease(a, b, y)
    return x


def slope(y, f=x_road):
    return (f(y + .05) - f(y - .05)) / .1


def spec():
    n = int(LAP / 4)
    pts = [[x_ego(LAP * i / n), LAP * i / n, 0.] for i in range(n + 1)]
    return dict(id="nocturne_loop", points=pts, yaw_step=0., smooth=2., duration=FRAMES / FPS, surface="wet", mood="calm", seed=1902,
                speed_limit=[[0, 13.8], [60, 12.4], [180, 13.4], [230, 11.6], [310, 13.6], [420, 16.8], [500, 15.6], [560, 13.], [640, 13.6], [740, 16.], [800, 15.]],
                tunnel=dict(departure=dict(blend=20.), arrival=dict(blend=6.)), stops=[], indicators=[dict(side="l", s0=612., s1=640.)])


if __name__ == "__main__":
    out = os.path.abspath(sys.argv[1]); os.makedirs(out, exist_ok=True)
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Motion"))
    import track, numpy as np
    s = spec()
    clips, meta = track.build(s)
    json.dump(s, open(os.path.join(out, "spec.json"), "w")); track.export(clips, meta, out)
    lp = clips["loop"]; k = slice(track.PRE, track.PRE + 7201, 4)
    Y, X, v = lp["y"][k], lp["x"][k], lp["v"][k]
    print("length %.1f v %.1f..%.1f; frame 720 at Y %.1f x %.2f; mouths" % (meta["loop_length"], v.min(), v.max(), Y[720], X[720]), meta["mouth_from_join"], "off path %.3f" % max(abs(x - x_ego(y)) for x, y in zip(X, Y)))
    print("Y each 2 s", Y[::60].round().astype(int).tolist()); print("v", v[::60].round(1).tolist())
    for n in ("departure", "arrival"):
        q = clips[n]; j = slice(track.PRE, track.PRE + 1441, 180); print(n, list(zip(q["x"][j].round(2).tolist(), q["y"][j].round(1).tolist())))
    print("rendered", {n: c["rendered"] for n, c in meta["clips"].items()})
