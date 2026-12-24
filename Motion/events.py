"""Branch events: a clip that leaves the loop at one frame and is back on it, in place, speed, wheels and camera, when it ends.

    python3 Motion/events.py spec.json event.json out_dir     adds <id>.npz and its entry in track.json (makes the loop's files if missing)
    make(spec, base, event, out_dir) -> report                the same from Python; raises ValueError when a limit cannot be met

The car covers the same road in the same time as the loop, so the clip rejoins at (exit + frames) mod loop frames. What is gained in one
part is given back in another: a spirited clip eases off before it accelerates, a braking clip arrives a little faster than the loop.
Acceleration changes are sums of sin^2 pulses, so jerk is continuous and limited. The event's format is described in Motion/API.md.
"""
import json, math, os, sys
import numpy as np
import track
from constants import C, DT, GBX, ROLL_R, WHEELS
from path import LoopPath, load_points

PRE, GUARD, PER = track.PRE, track.GUARD, int(round(1 / C["render"]["fps"] / DT))
HEAD, TAIL = 0.2, 3.5            # seconds that stay as in the loop at both ends; the tail lets springs and camera settle
SECONDS = (6, 30)                # the app allows 4 to 30; less than 6 leaves no time for anything between head and tail
# Stronger than the loop's own driving, still far inside what the car and the surface allow.
LIMITS = {"dry": dict(accel=5.5, brake=7.0, lateral=4.0, jerk=9.0), "wet": dict(accel=3.5, brake=5.0, lateral=2.6, jerk=6.0),
          "snow": dict(accel=1.5, brake=2.0, lateral=1.2, jerk=3.0)}
WORLD = ("x", "y", "z", "yaw", "s", "cam_x", "cam_y", "cam_z", "cam_yaw")
TOLERANCE = dict(x=1e-3, y=1e-3, z=1e-3, yaw=1e-4, v=1e-3, a=1e-2, steer=1e-4, steer_FL=1e-4, steer_FR=1e-4, road_pitch=1e-4, road_roll=1e-4, heave=1e-4, pitch=1e-4, roll=1e-4,
                 cam_x=1e-3, cam_y=1e-3, cam_z=1e-3, cam_yaw=1e-4, cam_pitch=1e-4, brake=0, indicator_l=0, indicator_r=0, gear=0,
                 **{k + w: v for w in WHEELS for k, v in (("spin_", 1e-3), ("road_", 1e-4))})


def _pulse(t, start, width):
    """sin^2 pulse of height 1 and its first and second integral and derivative, all exact."""
    x, w = np.clip(t - start, 0, width), 2 * np.pi / width
    late = np.maximum(t - start - width, 0)
    inside = (t > start) & (t < start + width)
    return ((1 - np.cos(w * x)) / 2, x / 2 - np.sin(w * x) / (2 * w), x * x / 4 + (np.cos(w * x) - 1) / (2 * w * w) + late * width / 2,
            np.where(inside, w / 2 * np.sin(w * x), 0))


def _speed_change(t, end, at, width, height):
    """(da, dv, ds, dj): a main pulse and one weaker counter-pulse on each side, so that speed and distance return to the loop's."""
    a, b, last = at - width / 2, at + width / 2, end - TAIL
    if a - HEAD < 1 or last - b < 1:
        raise ValueError("the main moment (at %.1f s, %.1f s long) needs 1 s after %.1f s and before %.1f s" % (at, width, HEAD, last))
    c1, c3 = (HEAD + a) / 2, (b + last) / 2
    main = height * width / 2
    first, third = -main * (c3 - at) / (c3 - c1), -main * (at - c1) / (c3 - c1)
    out = [np.zeros(len(t)) for _ in range(4)]
    for s0, w, h in ((HEAD, a - HEAD, first * 2 / (a - HEAD)), (a, width, height), (b, last - b, third * 2 / (last - b))):
        for o, p in zip(out, _pulse(t, s0, w)):
            o += h * p
    done = t >= last                                       # exactly zero, not 1e-15, once the change is over
    out[1][done] = out[2][done] = 0
    return out


def _ramp(u):
    """Seventh-order smooth step with its first two derivatives."""
    u = np.clip(u, 0, 1)
    return u ** 4 * (35 + u * (-84 + u * (70 - 20 * u))), 140 * u ** 3 * (1 - u) ** 3, 420 * u ** 2 * (1 - u) ** 2 * (1 - 2 * u)


class OffsetPath:
    """The loop's line moved sideways (positive = left) between two distances. `s` stays the loop's distance."""

    def __init__(self, loop, moves):
        self.loop, self.moves = loop, moves                # [(left metres, s0, s1, s2, s3)]: out s0..s1, held, back s2..s3

    def offset(self, s):
        e = [0 * s for _ in range(3)]
        for m, s0, s1, s2, s3 in self.moves:
            for start, end, sign in ((s0, s1, m), (s2, s3, -m)):
                for k, r in enumerate(_ramp((s - start) / (end - start))):
                    e[k] = e[k] + sign * r / (end - start) ** k
        return e

    def stretch(self, s):
        """Metres really driven for each metre of the loop."""
        e, e1, _ = self.offset(s)
        return np.hypot(1 - self.loop.at(s)["kappa"] * e, e1)

    def at(self, s):
        s = np.asarray(s, float)
        p, (e, e1, e2) = self.loop.at(s), self.offset(s)
        if not (e.any() or e1.any()):
            return p
        near, far = self.loop.at(s - .25), self.loop.at(s + .25)
        k, k1, bank1 = p["kappa"], (far["kappa"] - near["kappa"]) / .5, (far["bank"] - near["bank"]) / .5
        b, b1 = 1 - k * e, -(k1 * e + k * e1)
        q = np.hypot(b, e1)
        tan = np.tan(p["bank"])
        o = dict(p, x=p["x"] - e * np.cos(p["yaw"]), y=p["y"] - e * np.sin(p["yaw"]), z=p["z"] + e * tan, yaw=p["yaw"] + np.arctan2(e1, b))
        o["kappa"] = (k + (e2 * b - e1 * b1) / q ** 2) / q
        o["grade"] = (p["grade"] + e1 * tan + e * bank1 * (1 + tan * tan)) / q
        return o


def _unwrap(loop, path, turns, k):
    """Every channel of the loop at samples k (any lap), in one continuous world."""
    N = int(round((len(loop["s"]) - 2 * PRE)))
    lap, i = k // N, PRE + k % N
    o = {n: c[i].copy() for n, c in loop.items()}
    for x, y in (("x", "y"), ("cam_x", "cam_y")):
        c = o[x] + 1j * o[y]
        for n in np.unique(lap):
            if n:
                c = np.where(lap == n, path._shift(c, int(n)), c)
        o[x], o[y] = c.real, c.imag
    for n in ("yaw", "cam_yaw"):
        o[n] += lap * path.yaw_step
    for n in ("z", "cam_z"):
        o[n] += lap * path.rise
    o["s"] += lap * path.length
    for w, n in zip(WHEELS, turns):
        o["spin_" + w] += lap * n * 2 * np.pi
    return o


def _gears(o, ref, t, end, mood, hot):
    """Gear and engine speed: the loop's thresholds, sporty ones with a downshift while `hot`, and the loop's own gear in the tail."""
    gear, wheel = ref["gear"].copy(), o["v"] / ROLL_R[2] * 60 / (2 * np.pi) * GBX["final_drive"]
    g, held, was = int(gear[PRE]) - 1, -10 ** 9, False
    for i in range(PRE, len(t)):
        if t[i] >= end - TAIL:
            break
        on = hot is not None and hot[0] <= t[i] < hot[1]
        limit = "sporty" if on else mood
        if on and not was:                                 # kick down as far as the revs allow, once
            while g and wheel[i] * GBX["ratios"][g - 1] < .8 * GBX["upshift_rpm"]["sporty"]:
                g, held = g - 1, i
        was = on
        r = wheel[i] * GBX["ratios"][g]
        if i - held > GBX["min_hold"] / DT:
            if r > GBX["upshift_rpm"][limit] and g < 6:
                g, held = g + 1, i
            elif r < GBX["downshift_rpm"][limit] and g:
                g, held = g - 1, i
        gear[i] = g + 1
    o["gear"], o["rpm"] = gear, track.engine(o["v"], gear)


def build(spec, base, event, made=None):
    """(channels at 120 Hz, the loop unwrapped beside them, track.json entry). Sample PRE is the clip's frame 0."""
    clips, meta = made or track.build(spec, base)
    path = LoopPath(load_points(spec, base), spec.get("yaw_step"), spec.get("bank", 0.0), spec.get("smooth", 4.0))
    loop, size, turns, radius = clips["loop"], meta["clips"]["loop"]["frames"], meta["wheel_turns"], meta["rolling_radius"]
    leave, frames, fps = event["exitFrame"], event["frames"], C["render"]["fps"]
    if not (type(leave) is int and 0 <= leave < size and type(frames) is int and SECONDS[0] * fps <= frames <= SECONDS[1] * fps):
        raise ValueError("exitFrame must lie in the loop and frames be %d to %d" % tuple(x * fps for x in SECONDS))
    motion = event["motion"] if isinstance(event["motion"], list) else [event["motion"]]
    surface = spec.get("surface", "dry")
    lim, M, end = LIMITS[surface], frames * PER, frames / fps
    i = np.arange(-PRE, M + PRE)
    t, k = i * DT, i + leave * PER
    N = size * PER
    ref = _unwrap(loop, path, turns, k)
    if (ref["v"][PRE:PRE + M] < 1).any():
        raise ValueError("the loop stands or crawls between exit and rejoin; choose another exitFrame")
    # Speed. Later moments are added to the earlier ones; each is weakened on its own until every limit holds.
    da, dv, ds, dj = (np.zeros(len(t)) for _ in range(4))
    ceiling = event.get("max_speed", 1.5 * float(np.max(np.asarray(spec["speed_limit"], float)[..., -1] if np.ndim(spec["speed_limit"]) else spec["speed_limit"])))
    got, hot, sides, ind = [], None, [], list(spec.get("indicators", []))
    for m in motion:
        kind = m["type"]
        if kind == "steer":
            sides.append(m)
            continue
        if kind not in ("spirited", "brake"):
            raise ValueError("motion type is spirited, brake or steer, not %r" % kind)
        want = float(m.get("accel", 4.5) if kind == "spirited" else m.get("decel", 5.0))
        at, width = float(m.get("at", (HEAD + end - TAIL) / 2)), float(m.get("seconds", 2.4))
        shape = _speed_change(t, end, at, width, 1.0 if kind == "spirited" else -1.0)

        def fits(h):
            A, V, J = ref["a"] + da + h * shape[0], ref["v"] + dv + h * shape[1], ref["j"] + dj + h * shape[3]
            K = path.at(ref["s"] + ds + h * shape[2])["kappa"]
            return (A.max() <= lim["accel"] and -A.min() <= lim["brake"] and np.abs(J).max() <= lim["jerk"] and V[PRE:PRE + M].min() >= 2
                    and V.max() <= ceiling and (V * V * np.abs(K))[PRE:PRE + M].max() <= lim["lateral"])
        lo, hi = 0.0, want
        if fits(hi):
            lo = hi
        for _ in range(30):
            if lo == hi:
                break
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if fits(mid) else (lo, mid)
        if lo < .4 * want:
            raise ValueError("%s: only %.1f of %.1f m/s2 fit the limits of this stretch; move exitFrame or `at`, or make the clip longer" % (kind, lo, want))
        for total, part in zip((da, dv, ds, dj), shape):
            total += lo * part
        got.append(dict(type=kind, asked=want, reached=round(lo, 2), at=at))
        if kind == "spirited":
            hot = (at - width / 2 - .3, at + width / 2 + .4)
    s, v = ref["s"] + ds, ref["v"] + dv
    where = path
    if sides:
        moves = []
        for m in sides:
            t0, t1, ramp = float(m["from"]), float(m["to"]), float(m.get("ramp", 2.2))
            if not (HEAD <= t0 and t0 + 2 * ramp <= t1 <= end - TAIL):
                raise ValueError("steer: from %.1f s to %.1f s must hold two ramps of %.1f s and lie between %.1f and %.1f s" % (t0, t1, ramp, HEAD, end - TAIL))
            q = [float(np.interp(x, t, s)) for x in (t0, t0 + ramp, t1 - ramp, t1)]
            sign = {"l": 1, "r": -1}[m["side"]]
            moves.append((sign * float(m["metres"]), *q))
            if m.get("indicate"):
                a, b = (float(np.interp(x, t, s)) % path.length for x in (max(HEAD, t0 - 1), t0 + ramp))
                ind += [dict(side=m["side"], s0=a, s1=b)] if a < b else [dict(side=m["side"], s0=a, s1=path.length), dict(side=m["side"], s0=0, s1=b)]
            got.append(dict(type="steer", side=m["side"], metres=m["metres"]))
        where = OffsetPath(path, moves)
        v = v * where.stretch(s)
    a = ref["a"] + da if not sides else np.gradient(v, DT)
    jerk = ref["j"] + dj if not sides else np.gradient(a, DT)
    tex = track.Texture(path, spec.get("seed", 1), spec.get("joints", ()), spec.get("roughness", 1.0))
    sway = track.CAM["drift"] * np.sin(2 * np.pi * k / N + spec.get("seed", 1))
    mood = spec.get("mood", "flow")
    o = track.simulate(where, s, v, a, tex, mood, ind, path.length, sway, (int(ref["gear"][0]) - 1, bool(ref["brake"][0])))
    o["j"] = jerk
    e = PRE + M
    miss = track.settle(o, ref, e, e, -1, track.CAM_KEYS + track.SPRUNG)
    _gears(o, ref, t, end, mood, hot)
    calm = e - int(1.0 / DT)                               # lamps have been like the loop's for a second at the end
    if any((o[n][calm:e + 1] != ref[n][calm:e + 1]).any() for n in ("brake", "indicator_l", "indicator_r")):
        for n in ("brake", "indicator_l", "indicator_r"):
            o[n][calm:] = ref[n][calm:]
    track.spin(o, PRE, [ref["spin_" + w][PRE] for w in WHEELS], radius)
    slip, share = 0.0, _ramp(t / end)
    for n, w in enumerate(WHEELS):                         # the way round something is longer: close on a whole number of turns
        c = o["spin_" + w]
        rest = (ref["spin_" + w][e] - c[e] + np.pi) % (2 * np.pi) - np.pi
        c += rest * share[0]
        slip = max(slip, float((np.abs(rest * share[1] / end * radius[n]) / np.maximum(v, 1)).max()))
        c[e:] = ref["spin_" + w][e:] + (c[e] - ref["spin_" + w][e])
        c[:PRE] = ref["spin_" + w][:PRE]
    entry = dict(frames=frames, exitFrame=leave, rejoinFrame=(leave + frames) % size, after_last="loop frame %d" % ((leave + frames) % size), motion=got,
                 distance=float(o["s"][e] - o["s"][PRE]))
    keep = track.render_plan(o, frames, True)
    entry.update(render=keep, rendered=len(keep), report=verify(o, ref, M, lim, slip, dict(miss=miss)))
    return o, ref, entry


def verify(o, ref, M, lim, slip, extra):
    """Compares with the loop at both joins and measures the limits. Raises on the first figure that is out of bounds."""
    bad, worst = [], {}
    for name, e in (("exit", PRE), ("rejoin", PRE + M)):
        for c, tol in TOLERANCE.items():
            turn = 2 * np.pi if c.startswith("spin_") else None
            d = o[c][e - 4:e + 5] - ref[c][e - 4:e + 5]
            if turn:
                d = (d + np.pi) % turn - np.pi
            here = float(abs(d[4]))
            step = float(np.abs(np.diff(d[::4])).max())    # change per picture: a kink in motion would show here
            worst[name] = max(worst.get(name, 0), here / tol if tol else here)
            if here > tol or step > 2 * tol:
                bad.append("%s %s differs by %.2g (step %.2g, allowed %.2g)" % (name, c, here, step, tol))
    q = slice(PRE, PRE + M + 1)
    j = np.abs(np.gradient(o["a"], DT))[q].max()
    lat = np.abs(np.gradient(np.unwrap(o["yaw"]), DT) * o["v"])[q].max()
    r = dict(speed=[round(float(o["v"][q].min()), 2), round(float(o["v"][q].max()), 2)], loop_speed=[round(float(ref["v"][q].min()), 2), round(float(ref["v"][q].max()), 2)],
             accel=round(float(o["a"][q].max()), 2), brake=round(float(-o["a"][q].min()), 2), jerk=round(float(j), 2), lateral=round(float(lat), 2),
             ahead_of_loop=[round(float((o["s"] - ref["s"])[q].min()), 2), round(float((o["s"] - ref["s"])[q].max()), 2)],
             worst_join={k: round(v, 4) for k, v in worst.items()}, wheel_trim=round(slip, 5),
             before_blend={k: float("%.2g" % v) for k, v in extra["miss"].items()})
    for k, top in (("accel", lim["accel"]), ("brake", lim["brake"]), ("jerk", lim["jerk"]), ("lateral", lim["lateral"])):
        if r[k] > 1.05 * top:
            bad.append("%s %.2f is above %.2f" % (k, r[k], top))
    if slip > .025:                                        # spokes are smeared at these speeds; sliding of this size cannot be seen
        bad.append("a wheel would slip by %.1f %%" % (100 * slip))
    if extra["miss"]["cam_x"] > .05 or extra["miss"]["cam_y"] > .05:
        bad.append("the camera is still %.0f mm off the loop at the end" % (1000 * max(extra["miss"]["cam_x"], extra["miss"]["cam_y"])))
    if bad:
        raise ValueError("; ".join(bad))
    return r


def make(spec, base, event, out):
    """Writes <id>.npz beside the loop's files and its entry into track.json. The loop on disk must come from the same spec."""
    made = track.build(spec, base)
    if not os.path.exists(os.path.join(out, "track.json")):
        track.export(*made, out)
    with open(os.path.join(out, "track.json")) as f:
        meta = json.load(f)
    lp = made[0]["loop"]
    with np.load(os.path.join(out, "loop.npz")) as d:
        n = made[1]["clips"]["loop"]["frames"] * PER
        now = {c: lp[c][np.arange(PRE - GUARD, PRE + n + GUARD + 1, track.KEY)] for c in ("x", "y", "cam_x", "v")}
        if any(d[c].shape != now[c].shape or np.abs(d[c] - now[c]).max() > 1e-6 for c in now):
            raise ValueError("the loop's track on disk was not made from this spec")
    o, _, entry = build(spec, base, event, made)
    idx = np.arange(PRE - GUARD, PRE + entry["frames"] * PER + GUARD + 1, track.KEY)
    np.savez_compressed(os.path.join(out, event["id"] + ".npz"), frame=(idx - PRE) / PER, **{c: o[c][idx] for c in track.EXPORT})
    meta["clips"][event["id"]] = entry
    with open(os.path.join(out, "track.json"), "w") as f:
        json.dump(meta, f)
    return entry["report"]


if __name__ == "__main__":
    with open(sys.argv[1]) as f, open(sys.argv[2]) as g:
        spec, event = json.load(f), json.load(g)
    try:
        print(event["id"], json.dumps(make(spec, os.path.dirname(os.path.abspath(sys.argv[1])), event, sys.argv[3])))
    except ValueError as x:
        sys.exit("%s: %s" % (event.get("id"), x))
