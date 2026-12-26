"""What people do at an event, as poses of the crowd's own skeleton: play, dance, clap, film, dig, set, spike, stretch, hold a camera, write a ticket, serve, hold hands, run.
act(variant, name) -> pose table [frames + 1, bones, 3, 4] that closes on itself. Lengths are shares of the body height; +Y forward, +X right, Z up; hands are given for the upright body and follow the chest."""
import numpy as np
import people_core as K, people_motion as M
TAU = 2 * np.pi
#       seconds, frames a second, once (plays a single time and ends where it began), metres a loop covers
ACTS = {"guitar": (4., 8), "sax": (4., 8), "drum": (2., 12), "dance": (8 / 3, 12), "clap": (2., 12), "film": (5., 6), "ready": (2., 8), "dig": (1.1, 14, 1), "set": (1.1, 14, 1), "spike": (1.3, 14, 1),
        "yoga": (12., 6), "camera": (5., 6), "boom": (5., 6), "write": (4., 6), "serve": (6., 8), "vows": (6., 6), "run": (.72, 24, 0, 2.05)}
HOLD = ("guitar", "sax", "drum", "camera", "boom", "write", "film", "serve")      # clips whose hands are written down for the thing in them
bump = lambda t, a, b, c, d: K.smoothstep(a, b, t) * (1 - K.smoothstep(c, d, t))          # 0, up from a to b, down from c to d


def frame(v, name, t):
    """What the body does at the times t: numbers or arrays of len(t); hands and feet [x, y, z]."""
    T = ACTS[name][0]; u = t / T; s = lambda k, p=0.: np.sin(TAU * (k * u + p)); n = len(t); lazy = v["seed"] % 7 / 7.
    p = dict(dx=0., dy=0., drop=.012 + .002 * s(1), pitch=2., yaw=2 * s(1, lazy), roll=0., nod=4., look=5 * s(1, .3), feet=[[-.060, 0., 0.], [.055, .02, 0.]], out=10., hands=[[-.128, .045, .500], [.128, .045, .500]], seat=False, air=0.)
    if name == "guitar":                                                    # left hand along the neck, right hand over the strings
        beat = s(8); p.update(hands=[[-.185 + .03 * s(1), .155, .690 + .012 * s(1)], [.045, .165, .580 + .026 * beat]], pitch=4 + 1.5 * s(2), yaw=6 * s(1), roll=2 * s(1), dx=.010 * s(1), nod=14 + 5 * s(4), look=-14 + 10 * s(1), feet=[[-.075, .03, 0.], [.075, -.02, .012 * np.maximum(s(8), 0)]])
    elif name == "sax":
        p.update(hands=[[-.012, .165, .700 + .008 * s(2)], [.040, .175, .590 + .008 * s(2, .3)]], pitch=-2 + 7 * s(1), yaw=10 * s(1, .2), drop=.020 + .010 * s(2), nod=16 - 7 * s(1), look=0 * u, feet=[[-.07, .05, 0.], [.07, -.03, 0.]])
    elif name == "drum":                                                    # sits, sticks in turn
        l, r = np.abs(s(4)), np.abs(s(4, .125)); p.update(seat=True, hands=[[-.060, .225, .520 + .085 * l], [.075, .225, .520 + .085 * r]], pitch=12 + 2 * s(4), nod=8 + 6 * s(4), look=16 * s(1), yaw=5 * s(2))
    elif name == "dance":                                                   # the basic step on eight counts: forward and home, back and home, hips against the shoulders
        c = u * 8; f, b = bump(c, .0, .8, 1.6, 2.6), bump(c, 4., 4.8, 5.6, 6.6); lift = lambda a: .035 * np.sin(np.pi * np.clip(a, 0, 1)); mark = .018 * (np.abs(np.sin(np.pi * c)))
        p.update(feet=[[-.050, .115 * f, lift(c / .8) * (c < .8) + lift((c - 1.6)) * (c > 1.6) * (c < 2.6)], [.050, -.115 * b, lift((c - 4) / .8) * (c > 4) * (c < 4.8) + lift(c - 5.6) * (c > 5.6) * (c < 6.6)]], dy=.050 * f - .050 * b, dx=.020 * s(4), drop=.018 + mark * .5, roll=5 * s(4), yaw=9 * s(2), pitch=1., nod=2., look=6 * s(1), hands=[[-.130, .205, .715 + .012 * s(4)], [.130, .205, .700 + .012 * s(4)]])
    elif name == "clap":
        g = .5 + .5 * np.cos(TAU * 4 * u); p.update(hands=[[-.012 - .055 * g, .185, .690], [.012 + .055 * g, .185, .690]], pitch=2 + s(2), dx=.012 * s(1), roll=2 * s(1), nod=2 + 3 * s(4))
    elif name == "film":
        p.update(hands=[[-.030, .215, .835], [.030, .215, .835]], pitch=0., nod=-1., look=3 * s(1), yaw=3 * s(1), out=24.)
    elif name == "ready":
        p.update(feet=[[-.115, .03, 0.], [.115, -.03, 0.]], drop=.085 + .012 * s(2), pitch=24., nod=-14., hands=[[-.085, .205, .600], [.085, .205, .600]], dx=.012 * s(1))
    elif name == "dig":
        g = bump(t, 0, .35, .55, T); p.update(feet=[[-.115, .03, 0.], [.115, -.03, 0.]], drop=.085 + .055 * bump(t, .05, .3, .38, .6) - .045 * bump(t, .42, .6, .7, T), pitch=24 + 6 * g, nod=-14 - 6 * g, hands=[[-.085 * (1 - g) - .012 * g, .205 + .055 * g, .600 - .02 * g + .05 * bump(t, .42, .55, .7, 1.)], [.085 * (1 - g) + .012 * g, .205 + .055 * g, .600 - .02 * g + .05 * bump(t, .42, .55, .7, 1.)]])
    elif name == "set":
        g = bump(t, 0, .35, .65, T); e = bump(t, .4, .55, .65, .95); p.update(feet=[[-.115 + .03 * g, .03, 0.], [.115 - .03 * g, -.03, 0.]], drop=.085 - .065 * e, pitch=24 - 26 * g, nod=-14 - 14 * g, hands=[[-.085 + .045 * g, .205 - .09 * g, .600 + .36 * g + .09 * e], [.085 - .045 * g, .205 - .09 * g, .600 + .36 * g + .09 * e]], out=10 + 40 * g)
    elif name == "spike":                                                   # crouch, jump, hit at .62 s, land
        a = np.clip((t - .36) / .52, 0, 1); jump = 4 * a * (1 - a); w = bump(t, .15, .45, .52, .66); h = bump(t, .5, .62, .70, 1.05); up = bump(t, .1, .42, .60, .80)
        p.update(feet=[[-.10, .03 - .10 * jump, 0.], [.10, -.03 - .13 * jump, 0.]], air=.27 * jump, drop=.085 + .06 * bump(t, .05, .28, .30, .40) + .07 * bump(t, .84, .93, .95, T) - .075 * jump, pitch=24 - 38 * w + 6 * h, yaw=-22 * w + 16 * h, nod=-14 - 8 * up, hands=[[-.085, .205 - .03 * up, .600 + .36 * up], [.085 + .05 * w, .205 - .22 * w + .06 * h, .600 + .40 * w + .42 * h]], out=10 + 60 * np.maximum(w, h))
    elif name == "yoga":                                                    # arms up in one long breath, then the wide stand with the arms level, and back
        w = bump(u, .30, .45, .72, .88); o = bump(u, .02, .15, .22, .34); d = v["seed"] % 2 * 2 - 1.
        sway = .0; p.update(feet=[[-.055 - .20 * w, 0., .02 * bump(u, .30, .36, .38, .45)], [.055 + .20 * w, 0., .02 * bump(u, .72, .78, .80, .88)]], turnout=[-10 - (75 * w if d < 0 else 12 * w), 10 + (75 * w if d > 0 else 12 * w)], drop=.012 + .115 * w, dx=.085 * d * w, pitch=0., nod=0 - 12 * o, look=-70 * d * w, yaw=0. * u, hands=[[-.128 * (1 - o) - .19 * w - .03 * o, .045 * (1 - w) * (1 - o) + .01, .500 + .515 * o + .285 * w], [.128 * (1 - o) + .19 * w + .03 * o, .045 * (1 - w) * (1 - o) + .01, .500 + .515 * o + .285 * w]], out=10 + 60 * np.maximum(o, w))
    elif name == "camera":
        p.update(feet=[[-.085, .07, 0.], [.085, -.06, 0.]], drop=.035, pitch=13 + s(1), nod=4., hands=[[-.060, .235, .735], [.085, .215, .700 + .01 * s(1)]], yaw=4 * s(1), look=0 * u)
    elif name == "boom":
        p.update(hands=[[-.165, .060, .955 + .006 * s(2)], [.135, .050, .955 + .006 * s(2)]], pitch=-1., out=65., look=12 * s(1), nod=-4., feet=[[-.085, .03, 0.], [.085, -.03, 0.]], drop=.018)
    elif name == "write":                                                   # a pad in the left hand, the pen in the right
        up = bump(u, .55, .65, .85, .97); p.update(hands=[[-.040, .165, .675], [.022 + .010 * s(9) * (1 - up), .180, .688 + .004 * s(13) * (1 - up)]], nod=30 - 26 * up, look=10 * up, pitch=4.)
    elif name == "serve":                                                   # reaches across the counter and back to the work
        r = bump(u, .55, .68, .78, .92); w = 1 - r; p.update(hands=[[-.075, .165 + .015 * s(5) * w, .610], [.075, .165 + .16 * r + .015 * s(5, .4) * w, .610 + .045 * r]], pitch=8 + 6 * r, nod=20 - 16 * r, look=12 * s(1) * w, yaw=6 * r)
    elif name == "vows":
        p.update(hands=[[-.070, .200, .610], [.070, .200, .610]], nod=6 + 3 * s(1), look=0 * u, dx=.006 * s(1))
    elif name == "run":                                                     # one stride: each foot on the ground a third of the time, both in the air between
        def leg(q):
            q = q % 1.; st = .34; g = np.clip(q / st, 0, 1); a = np.clip((q - st) / (1 - st), 0, 1); e = a * a * (3 - 2 * a); y = np.where(q < st, .20 - .40 * g, -.20 + .40 * e + .05 * np.sin(np.pi * a)); return y, np.where(q < st, 0., .235 * np.sin(np.pi * a ** .72) ** 1.3 * (1 - .35 * a))
        (yl, zl), (yr, zr) = leg(u), leg(u + .5); a = np.cos(TAU * (u - .05)); p.update(feet=[[-.030, yl, zl], [.030, yr, zr]], drop=.050 + .014 * np.cos(TAU * 2 * (u - .16)), pitch=8., yaw=7 * a, roll=0. * u, nod=2., look=0 * u, hands=[[-.100 + .02 * a, .105 - .115 * a, .650 - .055 * np.abs(a) + .05 * a * -1], [.100 + .02 * a, .105 + .115 * a, .650 - .055 * np.abs(a) + .05 * a]], out=20.)
    return p


def evaluate(v, name, t):
    S = v["_skel"] = M.skeleton(v); H = v["height"]; n = len(t); p = frame(v, name, t); q = lambda x: np.broadcast_to(np.asarray(x, float), (n,)); d = lambda x: np.radians(q(x)); xyz = lambda a: np.stack([q(k) * H for k in a], 1); I = np.tile(np.eye(3), (n, 1, 1)); J, R = {}, {}
    CR = M.rz(d(p["yaw"])) @ M.ry(d(p["roll"]) * .8) @ M.rx(-d(p["pitch"])); PR = M.rz(-d(p["yaw"]) * .5) @ M.ry(-d(p["roll"])) @ M.rx(-d(p["pitch"]) * .55); SR = M.rx(-d(p["pitch"]) * .8)
    z = S["pelvis"][2] - q(p["drop"]) * H if not p["seat"] else q(.46 + .055 * H); back = -.35 * np.sin(d(p["pitch"])) * H * (not p["seat"]) * .55; J["pelvis"] = np.stack([q(p["dx"]) * H, q(p["dy"]) * H + back, z + q(p["air"]) * H], 1); R["pelvis"] = PR
    J["spine"] = J["pelvis"] + M.app(PR, S["spine"] - S["pelvis"]); R["spine"] = SR; J["chest"] = J["spine"] + M.app(SR, S["chest"] - S["spine"]); R["chest"] = CR; J["neck"] = J["chest"] + M.app(CR, S["neck"] - S["chest"])
    R["head"] = M.rz(d(p["look"])) @ M.rx(-d(p["nod"])); R["neck"] = M.rz(d(p["look"]) * .5) @ M.rx(-(d(p["nod"]) + d(p["pitch"])) * .5); J["head"] = J["neck"] + M.app(R["neck"], S["head"] - S["neck"])
    l1, l2 = S["thigh_R"][2] - S["shin_R"][2], S["shin_R"][2] - S["foot_R"][2]; la, lf = .172 * H, .148 * H; turn = p.get("turnout", [-9, 9])
    for i, (k, s) in enumerate(M.SIDES if M.SIDES[0][1] < 0 else M.SIDES[::-1]):
        hip = J["pelvis"] + M.app(PR, S[f"thigh_{k}"] - S["pelvis"]); g = np.array(p["feet"][i], object) if not p["seat"] else np.array([s * .085, .24, 0.], object); A = xyz(g); A[:, 2] += .047 * H + q(p["air"]) * H; lift = np.clip(A[:, 2] / H - .047 - q(p["air"]), 0, .3)
        heel = d(0) - lift * 3.2 * (name == "run") * (np.asarray(q(g[1])) < .05) - q(p["air"]) * 2.; A[:, 2] += .078 * H * np.sin(-heel) * .0; FR = M.rz(-d(turn[i])) @ M.rx(heel); pole = M.app(M.rz(-d(turn[i])), np.array([0., 1., .15])); knee, end, _ = M.two_bone(hip, A, l1, l2, pole); hinge = np.cross(pole, np.array([0, 0, 1.]))
        J.update({f"thigh_{k}": hip, f"shin_{k}": knee, f"foot_{k}": end, f"toe_{k}": end + M.app(FR, S[f"toe_{k}"] - S[f"foot_{k}"])}); R.update({f"thigh_{k}": M.limb_R(knee - hip, hinge), f"shin_{k}": M.limb_R(end - knee, hinge), f"foot_{k}": FR, f"toe_{k}": FR})
        sh = J["chest"] + M.app(CR, S[f"uarm_{k}"] - S["chest"]); W = J["chest"] + M.app(CR, xyz(p["hands"][i]) - S["chest"]); o = d(p["out"]); pole = M.app(CR, np.stack([s * (.35 + 1.1 * np.sin(o)), -.6 + 0 * o, -.75 * np.cos(o)], 1)); el, wr, _ = M.two_bone(sh, W, la, lf, pole)
        hg = K.unit(np.cross(wr - el, el - sh)); hg = hg * np.sign((hg * CR[..., :, 0]).sum(-1, keepdims=True) + 1e-9); R0 = M.limb_R(S[f"farm_{k}"] - S[f"uarm_{k}"], np.array([1., 0, 0])); J.update({f"uarm_{k}": sh, f"farm_{k}": el, f"hand_{k}": wr}); R[f"uarm_{k}"] = M.limb_R(el - sh, hg) @ R0.T; R[f"farm_{k}"] = M.limb_R(wr - el, hg) @ R0.T
        R[f"hand_{k}"] = R[f"farm_{k}"] @ (R0 @ M.rx(np.full(n, np.radians(14))) @ R0.T)
    J["prop"], R["prop"] = J["hand_R"], R["hand_R"]
    if name == "film":                                                      # the phone lies across between both hands
        e = J["head"] + np.array([0, .05 * H, .065 * H]); o = (J["hand_L"] + J["hand_R"]) / 2 + M.app(CR, np.array([0, .055 * H, .05 * H])); f = K.unit(o - e); x = K.unit(np.cross(f, np.array([0, 0, 1.]))); J["phone"], R["phone"] = o, np.stack([np.cross(x, f), f, -x], -1)
    return dict(J=J, R=R)


def act(v, name, table):
    T, fps, *_ = ACTS[name]; n = round(T * fps); t = np.arange(n + 1) / n * T; E = evaluate(v, name, t); A = table(E, v["_skel"]); A[-1] = A[0]
    grip = [[round(float(q), 3) for h in ("hand_L", "hand_R") for q in (E["J"][h][k][0], E["J"][h][k][2], -E["J"][h][k][1])] for k in range(n)]      # both wrists frame by frame, Godot axes: what they hold hangs there
    return A, n / T, grip
