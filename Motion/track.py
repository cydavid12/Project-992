"""Vehicle and camera track: python3 Motion/track.py spec.json out_dir  -> loop, departure and arrival .npz + track.json

Everything is simulated at 120 Hz and exported at 60 Hz, so shutter-open and shutter-close times hold exact keys.
All causal filters start 12 s early on the real preceding motion, which makes the loop close by itself.
"""
import json, math, os, sys
import numpy as np
from constants import C, V, SUS, DRV, CAM, GBX, CH, DT, G, L, WHEELS, WHEEL_X, WHEEL_Y, ROLL_R, smoothstep
from path import LoopPath, Branch, load_points
from speed import loop_speed, join_speed

TUN, REN = C["tunnel"], C["render"]
PRE = int(12 / DT)       # filter history
GUARD = 8                # extra 120 Hz samples kept outside a clip (two frames)
KEY = 2                  # exported every second simulation step
CAM_KEYS = ("cam_x", "cam_y", "cam_z", "cam_yaw", "cam_pitch")
SPRUNG = ("heave", "pitch", "roll")


def lag(u, tau, order=3):
    """Causal low-pass, `order` equal poles, total delay tau, exact for ramps between samples."""
    T = tau / order
    e = math.exp(-DT / T)
    y = np.asarray(u, float)
    for _ in range(order):
        o = np.empty_like(y)
        slope0 = (y[1] - y[0]) / DT
        x = y[0] - slope0 * T
        o[0] = x
        for i in range(1, len(y)):
            m = (y[i] - y[i - 1]) / DT
            x = y[i] - m * T + (x - y[i - 1] + m * T) * e
            o[i] = x
        y = o
    return y


def spring(u, hz):
    """Damped sprung-mass response to the static target u."""
    w, z = 2 * math.pi * hz, SUS["damping"]
    wd, d = w * math.sqrt(1 - z * z), math.exp(-z * w * DT)
    c, s = math.cos(wd * DT), math.sin(wd * DT)
    a11, a12, a21, a22 = d * (c + z * w / wd * s), d * s / wd, -d * w * w / wd * s, d * (c - z * w / wd * s)
    o, x, v = np.empty_like(u), u[0], 0.0
    o[0] = x
    for i in range(1, len(u)):
        m = (u[i] + u[i - 1]) / 2
        e = x - m
        x, v = m + a11 * e + a12 * v, a21 * e + a22 * v
        o[i] = x
    return o


class Texture:
    """Smooth road undulation under each wheel path, periodic over the loop, plus optional expansion joints."""

    def __init__(self, path, seed, joints=(), scale=1.0):
        rng = np.random.default_rng(seed)
        k0, k1 = math.ceil(path.length / 25), int(path.length / 2.0)
        self.k = np.unique(np.round(np.geomspace(k0, k1, 60)).astype(int))
        amp = 1.0 / self.k ** 0.8
        ph = rng.uniform(0, 2 * np.pi, (2, len(self.k)))
        self.coef = np.stack([np.exp(1j * ph[0]), 0.8 * np.exp(1j * ph[0]) + 0.6 * np.exp(1j * ph[1])])
        self.amp = amp * scale * SUS["roughness_rms"] * math.sqrt(2) / np.linalg.norm(amp)
        self.path, self.joints = path, joints

    def __call__(self, s, right):
        w = np.exp(2j * np.pi * np.outer(np.asarray(s) / self.path.length, self.k))
        z = (w @ (self.coef[int(right)] * self.amp)).real
        for j in self.joints:
            d = (s - j + self.path.length / 2) % self.path.length - self.path.length / 2
            z = z + 0.003 * np.where(np.abs(d) < 0.3, (1 + np.cos(np.pi * d / 0.3)) / 2, 0)
        return z


def engine(v, gear):
    ratio = np.asarray(GBX["ratios"])[gear.astype(int) - 1] * GBX["final_drive"]
    return lag(np.maximum(GBX["idle_rpm"], v / ROLL_R[2] * 60 / (2 * np.pi) * ratio), GBX["shift_time"], 2)


def brake_lamp(v, pedal, on=False):
    b, since = np.zeros(len(v)), -1e9
    for i in range(len(v)):
        want = v[i] < 0.05 or pedal[i] > (CH["brake_off"] if on else CH["brake_on"])
        if want != on and (want or (i - since) * DT > CH["brake_min_on"]):
            on, since = want, i
        b[i] = on
    return b


def gearbox(v, mood, g=0):
    held, gear = -10 ** 9, np.zeros(len(v))
    wheel = v / ROLL_R[2] * 60 / (2 * np.pi) * GBX["final_drive"]
    for i in range(len(v)):
        r = wheel[i] * GBX["ratios"][g]
        if i - held > GBX["min_hold"] / DT:
            if r > GBX["upshift_rpm"][mood] and g < 6:
                g, held = g + 1, i
            elif r < GBX["downshift_rpm"][mood] and g:
                g, held = g - 1, i
        gear[i] = g + 1
    return gear


def simulate(where, s, v, a, tex, mood, indicators, length, drift, state=(0, False)):
    """Every channel for the given unwrapped motion. `where` is a LoopPath or Branch.

    `state` is (gear index, brake on) at the first sample."""
    p, f = where.at(s), where.at(s + L)
    o = dict(s=s, v=v, a=a, x=p["x"], y=p["y"], z=p["z"], yaw=p["yaw"])
    o["road_pitch"] = np.arctan((f["z"] - p["z"]) / L)
    bank_mid = (p["bank"] + f["bank"]) / 2
    o["road_roll"] = bank_mid
    k = p["kappa"]
    yaw_rate = k * v
    o["steer"] = np.arctan(L * k)
    for i in (0, 1):
        o["steer_" + WHEELS[i]] = np.arctan(L * k / (1 + k * WHEEL_X[i]))
    slope = np.sqrt(1 + p["grade"] ** 2)
    h = []
    for i, w in enumerate(WHEELS):
        dy = v * slope + yaw_rate * WHEEL_X[i]
        o["roll_speed_" + w] = np.hypot(dy, yaw_rate * WHEEL_Y[i])
        bank = f["bank"] if WHEEL_Y[i] else p["bank"]
        t = tex(s + WHEEL_Y[i], WHEEL_X[i] > 0)
        h.append(t)
        o["road_" + w] = t - WHEEL_X[i] * (np.tan(bank) - np.tan(bank_mid))
    force = a + G * p["grade"]
    lat = v * v * k + G * np.sin(p["bank"])  # + pushes the body to the right
    o["heave"] = spring(sum(h) / 4, SUS["heave_hz"])
    o["pitch"] = spring((h[0] + h[1] - h[2] - h[3]) / 2 / L + SUS["pitch_gain"] * force, SUS["pitch_hz"])
    tw = (V["track_front"] + V["track_rear"]) / 2
    o["roll"] = spring((h[0] + h[2] - h[1] - h[3]) / 2 / tw + SUS["roll_gain"] * lat, SUS["roll_hz"])
    # Lamps: brake with hysteresis on the deceleration the pedal must supply.
    pedal = -(force + V["rolling_resistance"] * G * (v > 0.05) + 0.6 * V["drag_area"] * v * v / V["mass"])
    o["brake"] = brake_lamp(v, pedal, state[1])
    for side in "lr":
        m = np.zeros(len(s), bool)
        for d in indicators:
            if d["side"] == side:
                m |= (s % length >= d["s0"]) & (s % length < d["s1"])
        if isinstance(where, Branch):  # the tunnel lead has no turn of its own
            m &= (s - where.s0) * where.side <= 0
        start = np.maximum.accumulate(np.where(m & ~np.append(False, m[:-1]), np.arange(len(s)), 0))
        o["indicator_" + side] = (m & (((np.arange(len(s)) - start) * DT * CH["indicator_hz"]) % 1 < 0.5)).astype(float)
    # Gear and engine speed for the audio track (stand-in ratios).
    gear = gearbox(v, mood, state[0])
    o["gear"], o["rpm"] = gear, engine(v, gear)
    # Camera: towed behind the car on a lagging heading. It never sees road texture or body motion.
    D = CAM["distance"] * (1 + drift) + CAM["accel_stretch"] * lag(a, CAM["slow_lag"])
    tow = lag(p["yaw"], CAM["heading_lag"])
    ahead = lag(where.at(s + CAM["look_ahead"])["yaw"], CAM["slow_lag"])
    lim = math.radians(CAM["look_max_deg"])
    look = lim * np.tanh(CAM["look_gain"] * (ahead - tow) / lim)
    side = CAM["float_max"] * np.tanh(CAM["float_gain"] * lag(v * v * k, CAM["slow_lag"]) / CAM["float_max"])
    o["cam_x"] = p["x"] + D * np.sin(tow) + side * np.cos(tow)
    o["cam_y"] = p["y"] - D * np.cos(tow) + side * np.sin(tow)
    o["cam_yaw"] = tow + look
    back = where.at(s - D)["z"]
    road = lag(back + CAM["heading_lag"] * np.gradient(back, DT), CAM["heading_lag"])
    o["cam_z"] = road + CAM["height"]
    tilt = np.arctan((p["z"] - back) / D)
    o["cam_pitch"] = lag(tilt + CAM["heading_lag"] * np.gradient(tilt, DT), CAM["heading_lag"])
    return o


def settle(o, ref, i0, ref0, side, keys):
    """Blend channel(s) of o so value, slope and curvature equal ref at sample i0; the change fades out over a few seconds."""
    n = int(TUN["settle"] / DT)
    worst = {}
    u = np.arange(n + 1) / n
    q = (1 - u) ** 3
    B = q * (1 + 3 * u + 6 * u * u), q * (u + 3 * u * u), q * u * u / 2
    T = n * DT * side
    for k in keys:
        e = ref[k][ref0 - 1:ref0 + 2] - o[k][i0 - 1:i0 + 2]
        c = e[1], (e[2] - e[0]) / (2 * DT) * T, (e[2] - 2 * e[1] + e[0]) / DT ** 2 * T * T
        worst[k] = float(abs(e[1]))
        o[k][i0 + side * np.arange(n + 1)] += sum(x * y for x, y in zip(c, B))
        g = np.arange(1, GUARD + 1)
        o[k][i0 - side * g] = ref[k][ref0 - side * g]
    return worst


def spin(o, i0, start, radius):
    """Wheel angle by distance over rolling radius (positive = forward), equal to `start` at sample i0."""
    for i, w in enumerate(WHEELS):
        r = o["roll_speed_" + w] / radius[i]
        q = np.concatenate([[0], np.cumsum((r[1:] + r[:-1]) / 2 * DT)])
        o["spin_" + w] = q - q[i0] + start[i]


def render_plan(clip, frames, wraps):
    """Frames to render and frames to interpolate.

    Even frames are always rendered. An odd frame is interpolated only if spokes are unambiguous between its rendered
    neighbours (they turn less than half a spoke pitch) or the shutter smears a whole pitch into an even disc.
    """
    per, pitch = int(1 / REN["fps"] / DT), 2 * np.pi / REN["spoke_symmetry"]
    rate = clip["roll_speed_FL"][PRE:PRE + frames * per + 1:per] / ROLL_R[0] / REN["fps"]  # radians per frame
    keep = []
    for f in range(frames):
        w = rate[f]
        clear = 2 * w < pitch / 2 or w * REN["shutter"] >= pitch
        last = f == frames - 1 and not wraps
        if f % REN["stride"] == 0 or last or not clear:
            keep.append(f)
    return keep


def lead_out(path, motion, ref, at, start, cfg, tex, mood, ind, length, sway, state, radius):
    """The departure clip: leaves the road at sample `at` of the clip `ref`. motion(i), sway(i): the road's own drive, i samples from there."""
    end, vt, j0 = TUN["clip_seconds"], cfg.get("speed", TUN["speed"]), np.arange(-PRE, PRE + int(TUN["clip_seconds"] / DT))
    tt = j0 * DT
    S, Vv, A, _ = join_speed(*start[1:], vt, end, cfg.get("departure_distance"))
    ls, lv, la = motion(j0)
    tc = np.clip(tt, 0, end)
    s = np.where(tt < 0, ls, start[0] + S(tc) + np.maximum(tt - end, 0) * vt)
    v, a = np.where(tt < 0, lv, Vv(tc)), np.where(tt < 0, la, A(tc) * (tt <= end))
    br = Branch(path, float(start[0]), float(S(end)), 1, **cfg.get("departure", {}))
    d = simulate(br, s, v, a, tex, mood, ind, length, sway(j0) * (1 - smoothstep(0, end, tt)), state)
    miss = settle(d, ref, PRE, at, 1, CAM_KEYS + SPRUNG)
    spin(d, PRE, [ref["spin_" + w][at] for w in WHEELS], radius)
    return d, br, miss


def lead_in(path, motion, ref, at, start, cfg, tex, mood, ind, length, sway, radius):
    """The arrival clip: the picture after its last frame is sample `at` of the clip `ref`. Built in reverse from the state there."""
    end, vt, M = TUN["clip_seconds"], cfg.get("speed", TUN["speed"]), int(TUN["clip_seconds"] / DT)
    j0 = np.arange(-PRE, PRE + M)
    tt = j0 * DT
    S, Vv, A, _ = join_speed(start[1], -start[2], start[3], vt, end, cfg.get("arrival_distance"))
    back = end - tt
    tc = np.clip(back, 0, end)
    ls, lv, la = motion(j0 - M)
    s = np.where(back < 0, ls, start[0] - S(tc) - np.maximum(back - end, 0) * vt)
    v, a = np.where(back < 0, lv, Vv(tc)), np.where(back < 0, la, -A(tc) * (back <= end))
    br = Branch(path, float(start[0]), float(S(end)), -1, **cfg.get("arrival", {}))
    r = simulate(br, s, v, a, tex, mood, ind, length, sway(j0 - M) * smoothstep(0, end, tt), (5, False))
    miss = settle(r, ref, PRE + M, at, -1, CAM_KEYS + SPRUNG)
    spin(r, PRE + M, [ref["spin_" + w][at] for w in WHEELS], radius)
    k, g = PRE + M - int(GBX["min_hold"] / DT), ref["gear"][at]
    if r["gear"][PRE + M] != g:  # hysteresis can leave a neighbouring gear engaged: shift in good time
        r["gear"][k:] = np.concatenate([np.full(PRE + M - k, g), ref["gear"][at:at + len(j0) - PRE - M]])
        r["rpm"] = engine(v, r["gear"])
    return r, br, miss


def build(spec, base="."):
    """Returns (clips, meta). clips[name][channel] holds 120 Hz samples; sample PRE is frame 0."""
    path = LoopPath(load_points(spec, base), spec.get("yaw_step"), spec.get("bank", 0.0), spec.get("smooth", 4.0))
    if abs(path.seam_yaw_error) > 0.01:
        raise ValueError("headings at the two ends differ by %.3f rad; set yaw_step" % path.seam_yaw_error)
    T = float(spec.get("duration", 60))
    surf = C["surfaces"][spec.get("surface", "dry")]
    mood = spec.get("mood", "flow")
    sp = loop_speed(path, spec, surf, DRV["accel"][mood] * surf["accel_scale"], T)
    N, ind = len(sp["s"]), spec.get("indicators", [])
    tex = Texture(path, spec.get("seed", 1), spec.get("joints", ()), spec.get("roughness", 1.0))
    wrap = lambda i: (sp["s"][i % N] + i // N * path.length, sp["v"][i % N], sp["a"][i % N])
    sway = lambda i: CAM["drift"] * np.sin(2 * np.pi * i / N + spec.get("seed", 1))
    clips, meta = {}, dict(id=spec["id"], schema="p992.motion-track/2", loop_length=path.length, yaw_step=path.yaw_step,
                           pace=sp["pace"], smoothing_window=sp["window"], path_closing_fix=path.closing_fix)
    i = np.arange(-PRE, N + PRE)
    state = (0, False)
    for _ in range(4):  # gear and brake lamp depend on history: repeat until one period reproduces itself
        lp = clips["loop"] = simulate(path, *wrap(i), tex, mood, ind, path.length, sway(i), state)
        last, state = state, (int(lp["gear"][N]) - 1, bool(lp["brake"][N]))
        if last == state:
            break
    lp["j"] = np.gradient(lp["a"], DT)
    # Close every wheel on a whole number of turns by trimming its rolling radius (stays well inside tyre tolerance).
    radius, turns = [], []
    for n, w in enumerate(WHEELS):
        q = lp["roll_speed_" + w][PRE:PRE + N + 1]
        d = float(((q[1:] + q[:-1]) / 2).sum() * DT)
        turns.append(int(round(d / ROLL_R[n] / (2 * np.pi))))
        radius.append(d / turns[-1] / (2 * np.pi))
    spin(lp, PRE, [0.0] * 4, radius)
    meta.update(rolling_radius=radius, wheel_turns=turns, radius_trim=max(abs(r / R - 1) for r, R in zip(radius, ROLL_R)))
    M = int(TUN["clip_seconds"] / DT)
    cfg, miss = spec.get("tunnel", {}), {}
    # The app counts loops backwards from the tunnel at the end of the slot, so a place is entered part way in.
    enter = (TUN["transit_seconds"] - TUN["slot_seconds"]) % T
    if enter < TUN["settle"] or enter > T - TUN["settle"]:
        raise ValueError("a %.0f s loop puts the arrival on the seam; use 60 s" % T)
    end = TUN["clip_seconds"]
    now = lambda i: (sp["s"][i], sp["v"][i], sp["a"][i], sp["j"][i])
    # Departure: frame 0 is loop frame 0.
    d, br, miss["departure"] = lead_out(path, wrap, lp, PRE, now(0), cfg, tex, mood, ind, path.length, sway, state, radius)
    clips["departure"] = d
    # Arrival: the picture after its last frame (360) is loop frame 720 (60 s loop).
    e = int(round(enter / DT))
    if any(lp["indicator_" + q][PRE + k - 60:PRE + k + 60].any() for q in "lr" for k in (0, e)):
        raise ValueError("an indicator runs across a tunnel join (loop 0 s or %.0f s); move it" % enter)
    r, br_in, miss["arrival"] = lead_in(path, lambda i: wrap(i + e), lp, PRE + e, now(e), cfg, tex, mood, ind, path.length, lambda i: sway(i + e), radius)
    clips["arrival"] = r
    for c in (d, r):
        c["j"] = np.gradient(c["a"], DT)
    fps = REN["fps"]
    meta["clips"] = {}
    for name, frames, wraps in (("loop", int(round(T * fps)), True), ("departure", int(end * fps), False), ("arrival", int(end * fps), True)):
        keep = render_plan(clips[name], frames, wraps)
        q = clips[name]
        at = PRE + (frames * 4 if name != "arrival" else 0)
        meta["clips"][name] = dict(frames=frames, render=keep, rendered=len(keep),
                                   after_last={"loop": "loop frame 0", "arrival": "loop frame %d" % round(enter * fps), "departure": None}[name],
                                   distance=float(q["s"][PRE + frames * 4] - q["s"][PRE]))
    meta["branches"] = {n: [[round(float(t), 4) for t in row] for row in zip(*(b.at(ss)[k] for k in LoopPath.FIELDS))]
                        for n, b, ss in (("departure", br, d["s"][PRE:PRE + M + 1:20]), ("arrival", br_in, r["s"][PRE:PRE + M + 1:20]))}
    meta["branch_fields"] = LoopPath.FIELDS
    near = int(TUN["open_seconds"] / DT)  # where the tunnel mouths belong, measured from the join with the loop
    meta["mouth_from_join"] = dict(departure=float(d["s"][PRE + near] - d["s"][PRE]), arrival=float(r["s"][PRE + M] - r["s"][PRE + M - near]))
    meta["join_mismatch_before_blend"] = miss
    meta["render"] = dict(REN, shutter_position="CENTER", exposure_seconds=REN["shutter"] / fps, wheel_motion_steps=3)
    meta["camera"] = {k: CAM[k] for k in ("hfov_deg", "aspect", "shift_y")}
    return clips, meta


EXPORT = ("s", "v", "a", "x", "y", "z", "yaw", "road_pitch", "road_roll", "heave", "pitch", "roll", "steer", "steer_FL", "steer_FR",
          *("spin_" + w for w in WHEELS), *("road_" + w for w in WHEELS), "brake", "indicator_l", "indicator_r", "gear", "rpm", *CAM_KEYS)


def export(clips, meta, out):
    """clip.npz: channels at 60 Hz with `frame` = frame number (halves included, two guard frames each side)."""
    os.makedirs(out, exist_ok=True)
    for name, c in clips.items():
        n = meta["clips"][name]["frames"] * 4
        idx = np.arange(PRE - GUARD, PRE + n + GUARD + 1, KEY)
        np.savez_compressed(os.path.join(out, name + ".npz"), frame=(idx - PRE) / 4, **{k: c[k][idx] for k in EXPORT})
    with open(os.path.join(out, "track.json"), "w") as f:
        json.dump(meta, f)


if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        spec = json.load(f)
    clips, meta = build(spec, os.path.dirname(os.path.abspath(sys.argv[1])))
    export(clips, meta, sys.argv[2])
    print(meta["id"], "%.1f m" % meta["loop_length"], {k: c["rendered"] for k, c in meta["clips"].items()}, "->", sys.argv[2])
