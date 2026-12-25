"""Long routes in chapters: python3 Motion/route.py route.json out_dir [--check]   -> <chapter>.npz each, departure and arrival .npz, track.json

The whole route is driven once as one continuous journey and then cut into chapters on whole frames. Neighbours therefore match
by construction in place, speed, wheels, suspension, steering, lamps and camera. The format is described in Motion/API.md.
"""
import json, math, os, sys
from types import SimpleNamespace
import numpy as np
import track
from constants import C, CAM, CH, DRV, DT, G, L, ROLL_R, V, WHEELS, WHEEL_X, WHEEL_Y, smoothstep
from path import DS, LoopPath, cubic, load_points

PRE, GUARD, KEY, REN, TUN = track.PRE, track.GUARD, track.KEY, track.REN, track.TUN
PER = int(round(1 / REN["fps"] / DT))       # 120 Hz samples in a frame
PAD = 900.0                                 # metres of road known before the start and after the end
TEXTURE = 4096.0                            # period of the road's undulation: the same however long the route becomes
KEYS = ("x", "y", "z", "yaw", "v", "a", "steer", "steer_FL", "steer_FR", "road_pitch", "road_roll", "heave", "pitch", "roll", "brake", "indicator_l", "indicator_r",
        "gear", "rpm", *("road_" + w for w in WHEELS), *track.CAM_KEYS)


def rounded(points, radius, override=None, least=math.radians(12)):
    """Polyline with every corner sharper than `least` replaced by an arc, resampled every 2 m. A street plan becomes a road that can be driven."""
    p = np.asarray(points, float)
    p = np.column_stack([p, np.zeros(len(p))]) if p.shape[1] == 2 else p
    closed = math.dist(p[0, :2], p[-1, :2]) < .05
    n, out = len(p), [p[0]]
    ring = lambda i: p[1] if i == n and closed else p[i % n]
    for i in range(1, n - 1):
        a, b, c = p[i - 1], p[i], ring(i + 1)
        u, w = b - a, c - b
        la, lb = np.hypot(*u[:2]), np.hypot(*w[:2])
        u, w = u / la, w / lb
        turn = math.atan2(u[0] * w[1] - u[1] * w[0], u[0] * w[0] + u[1] * w[1])
        if abs(turn) < least:
            out.append(b)
            continue
        if abs(turn) > math.radians(160):
            raise ValueError("point %d turns back on itself" % i)
        r = (override or {}).get(i, radius)
        cut = min(r * math.tan(abs(turn) / 2), .48 * la, .48 * lb)
        r = cut / math.tan(abs(turn) / 2)
        if r < 5.5:
            raise ValueError("the corner at point %d leaves room for a radius of only %.1f m; the car needs 5.5" % (i, r))
        k = max(4, int(abs(turn) * r / 1.5))
        n0 = np.array([-u[1], u[0]]) * math.copysign(1, turn)
        centre, start = (b - u * cut)[:2] + n0 * r, -n0 * r
        for t in np.linspace(0, 1, k + 1):
            g = turn * t
            q = centre + [start[0] * math.cos(g) - start[1] * math.sin(g), start[0] * math.sin(g) + start[1] * math.cos(g)]
            z = (b - u * cut)[2] * (1 - t) ** 2 + 2 * b[2] * t * (1 - t) + (b + w * cut)[2] * t * t
            out.append(np.array([*q, z]))
    out = np.array([*out, p[-1]])
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(out[:, :2], axis=0).T))])
    keep = np.concatenate([[True], np.diff(s) > 1e-6])
    out, s = out[keep], s[keep]
    # Fixed steps on an open route: more road at the far end then leaves the road before it exactly as it was.
    at = np.linspace(0, s[-1], max(8, int(round(s[-1] / 2))) + 1) if closed else np.append(np.arange(0, s[-1] - 1e-6, 2.), s[-1])
    return np.column_stack([np.interp(at, s, out[:, k]) for k in range(3)])


def gauss(y, sigma):
    """Gaussian filter of an open row; both ends go on in a straight line."""
    n = int(4 * sigma) + 2
    k = np.exp(-.5 * (np.arange(-n, n + 1) / sigma) ** 2)
    left, right = y[0] - (y[1] - y[0]) * np.arange(n, 0, -1), y[-1] + (y[-1] - y[-2]) * np.arange(1, n + 1)
    return np.convolve(np.concatenate([left, y, right]), k / k.sum(), "valid")


def box(y, n):
    """Centred moving average over an odd number of samples; both ends go on in a straight line."""
    h = n // 2
    left, right = y[0] - (y[1] - y[0]) * np.arange(h, 0, -1), y[-1] + (y[-1] - y[-2]) * np.arange(1, h + 1)
    c = np.cumsum(np.concatenate([[0], left - y[0], y - y[0], right - y[0]]))
    return y[0] + (c[n:] - c[:-n]) / n


class RoutePath:
    """The driven line. s = 0 at the first point; road is known from -PAD to length + PAD (the route's other end when it is closed, else straight on)."""

    def __init__(self, spec, base):
        pts = load_points(spec, base)
        dense = "turn_radius" in spec
        raw = rounded(pts, spec["turn_radius"], {int(k): v for k, v in spec.get("turn_radii", {}).items()}) if dense else np.asarray(pts, float)
        raw = np.column_stack([raw, np.zeros(len(raw))]) if raw.shape[1] == 2 else raw
        self.closed = math.dist(raw[0, :2], raw[-1, :2]) < .05
        # Lane changes: sideways steps along the way, measured on the line as given.
        c = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(raw[:, :2], axis=0).T))])
        if c[-1] < 200:
            raise ValueError("a route needs at least 200 m")
        if not self.closed:                                                                        # the same for the fine steps
            c[-1] = max(c[-2] + 1e-6, int(c[-1] / DS) * DS)
        grid = np.linspace(0, c[-1], int(round(c[-1] / DS)) + 1)
        line = np.column_stack([np.interp(grid, c, raw[:, k]) for k in range(3)])
        self.lanes = spec.get("lanes", [])
        ds = grid[1]
        if self.closed:
            m = int(PAD / ds)
            if m >= len(line) - 1:
                raise ValueError("a closed route must be longer than %.0f m" % PAD)
            line, k0 = np.concatenate([line[-m - 1:-1], line, line[1:m + 1]]), m
        else:
            m = int(PAD / ds)
            head, tail = line[0] - line[1], line[-1] - line[-2]
            j = np.arange(1, m + 1)[:, None]
            line, k0 = np.concatenate([(line[0] + head * [1, 1, 0] * j)[::-1], line, line[-1] + tail * [1, 1, 0] * j]), m
        s = (np.arange(len(line)) - k0) * ds
        sig = spec.get("smooth", 1.6 if dense else 4.0) / ds
        z0 = gauss(line[:, 0], sig) + 1j * gauss(line[:, 1], sig)
        side = 1j * np.gradient(z0) / np.abs(np.gradient(z0))                                      # to the left
        off = np.zeros(len(s))
        for q in self.lanes:
            for lap in (-1, 0, 1) if self.closed else (0,):
                off += q["metres"] * (1 if q["side"] == "l" else -1) * smoothstep(q["s0"], q["s1"], s - lap * c[-1])
        if self.closed and abs(sum(q["metres"] * (1 if q["side"] == "l" else -1) for q in self.lanes)) > .01:
            raise ValueError("the lane changes of a closed route must add up to nothing")
        if self.closed:
            off -= np.interp(0, s, off)
        z0 = z0 + side * off
        step = np.abs(np.diff(z0))
        driven = np.concatenate([[0], np.cumsum(step)])
        driven -= driven[k0]
        self._given, self._driven, self.drawn = s, driven, float(c[-1])
        self.length = float(np.interp(c[-1], s, driven))
        self.first = float(driven[0])
        q = np.arange(int((driven[-1] - driven[0]) / DS)) * DS + driven[0]
        self.s = q
        x, y, h = np.interp(q, driven, z0.real), np.interp(q, driven, z0.imag), np.interp(q, driven, gauss(line[:, 2], max(sig, 4 / ds)))
        two = 1.0 / DS                                                                             # heading over a metre, so that the resampling leaves no ripple
        yaw = gauss(np.unwrap(np.arctan2(-np.gradient(x, DS), np.gradient(y, DS))), two)
        pos = np.concatenate([[0], np.cumsum(1j * np.exp(1j * (yaw[1:] + yaw[:-1]) / 2))]) * DS
        slip = x + 1j * y - pos
        pos = pos + gauss(slip.real, 40 / DS) + 1j * gauss(slip.imag, 40 / DS)                     # heading and place agree, and the line stays where it was drawn
        self.drift = float(np.abs(pos - x - 1j * y).max())
        self.f = dict(x=pos.real, y=pos.imag, z=h, yaw=yaw, kappa=np.gradient(yaw, DS), grade=np.gradient(h, DS),
                      bank=gauss(self.profile(spec.get("bank", 0.0), q), 5 / DS))

    def to_driven(self, s):
        """Metres on the drawn line to metres driven: lane changes and rounding make a small difference."""
        return np.interp(s, self._given, self._driven)

    def profile(self, value, s):
        if np.ndim(value) == 0:
            return np.full(len(s), float(value))
        k = np.asarray(value, float)
        return np.interp(s, self.to_driven(k[:, 0]), k[:, 1], **(dict(period=self.length) if self.closed else {}))

    def at(self, s):
        q = (np.asarray(s, float) - self.first) / DS
        return {k: cubic(a, q) for k, a in self.f.items()}


def traffic(path, spec):
    """Share of the free speed that the traffic allows, by driven metre: it thickens and thins over some hundred metres, always the same way."""
    t = spec.get("traffic")
    if not t:
        return np.ones(len(path.s))
    dens = np.clip(path.profile(t.get("density", .3), path.s), 0, 1)
    rng, span = np.random.default_rng(t.get("seed", spec.get("seed", 1))), path.length if path.closed else TEXTURE
    k = np.arange(max(1, math.ceil(span / 900)), max(3, int(span / 160)))
    ph, am = rng.uniform(0, 2 * np.pi, len(k)), 1 / np.sqrt(k)
    wave = np.zeros(len(path.s))
    for a, b, c in zip(k, ph, am):
        wave += c * np.sin(2 * np.pi * a * path.s / span + b)
    wave /= np.sqrt((am ** 2).sum() / 2)
    return 1 - dens * (.18 + .32 * smoothstep(-1.2, 1.6, wave))


def plan(path, cap, stops, up, down):
    """(time, distance) nodes of the fastest drive under `cap`; free at both ends."""
    e = (cap ** 2).tolist()
    hold = {}
    for st in stops:
        i = int(round((st["s"] - path.first) / DS))
        if 0 < i < len(e) - 1:
            e[i], hold[i] = 0., st["hold"]
    for i in range(len(e) - 2, -1, -1):
        e[i] = min(e[i], e[i + 1] + 2 * down * DS)
    for i in range(1, len(e)):
        e[i] = min(e[i], e[i - 1] + 2 * up * DS)
    v = np.sqrt(e)
    leg = np.concatenate([[0], 2 * DS / (v[:-1] + v[1:])])
    T, S, i0, late = [], [], 0, 0.
    t = np.cumsum(leg)
    for i in sorted(hold):
        T += [t[i0:i + 1] + late]; S += [path.s[i0:i + 1]]
        late += hold[i]
        i0 = i
        T[-1] = T[-1] if i else T[-1]
    T.append(t[i0:] + late); S.append(path.s[i0:])
    return np.concatenate(T), np.concatenate(S)


def drive(path, spec, surf, up):
    """120 Hz s, v, a, j of the whole route with a margin at both ends, sample `zero` at s = 0; whole frames from start to end when it is closed."""
    limit = path.profile(spec["speed_limit"], path.s) * traffic(path, spec)
    for q in spec.get("slow", []):
        a, b = path.to_driven([q["s0"], q["s1"]])
        for lap in (-path.length, 0, path.length) if path.closed else (0,):
            limit = np.where((path.s >= a + lap) & (path.s <= b + lap), np.minimum(limit, q["speed"]), limit)
    if limit.min() < 1:
        raise ValueError("the speed limit falls below 1 m/s; use a stop instead")
    curve, soft = .97 * np.sqrt(surf["lateral"] / (np.abs(path.f["kappa"]) + 1e-9)), np.ones(len(path.s))
    given = [dict(s=float(path.to_driven(q["s"])) + lap, hold=q["hold"]) for q in spec.get("stops", []) for lap in ((-path.length, 0, path.length) if path.closed else (0,))]
    n2, window, n1 = 49, 2.5, 61
    for attempt in range(14):
        T, S = plan(path, np.minimum(limit, curve * soft), [dict(q, hold=q["hold"] + window) for q in given], up, surf["decel"])
        t0 = float(np.interp(0, S, T))
        t = np.arange(int(-t0 / DT) + 2, int((T[-1] - t0) / DT) - 2) * DT
        raw = np.interp(t + t0, T, S)
        while True:
            s = box(box(raw, n1), n2)
            v = np.gradient(s, DT)
            a = np.gradient(v, DT)
            j = np.gradient(a, DT)
            edge = slice(400, -400)
            if j[edge].max() <= DRV["jerk_drive"] and -j[edge].min() <= DRV["jerk_brake"]:
                break
            n1 += 6
            if n1 > 721:
                raise ValueError("no smoothing window meets the jerk limits")
        w = (n1 + n2) * DT
        k = np.interp(s, path.s, path.f["kappa"])
        over = v * v * np.abs(k) / surf["lateral"]
        if abs(w - window) < .06 or not given:
            if over[edge].max() <= 1.08:
                break
        window = w
        # The averaging carries some speed into tight corners: ask for less there.
        bad = over > 1.05
        if bad.any():
            worst = np.zeros(len(path.s))
            np.maximum.at(worst, np.clip(((s[bad] - path.first) / DS).astype(int), 0, len(worst) - 1), np.sqrt(over[bad]))
            r = int(6 / DS)
            grown = np.max(np.lib.stride_tricks.sliding_window_view(np.pad(worst, r), 2 * r + 1), 1)
            soft = np.where(grown > 1, soft / (1 + 1.3 * (np.maximum(grown, 1) - 1)), soft)
    else:
        raise ValueError("speed cannot be brought down enough for the corners; worst at %.0f m" % s[int(np.argmax(over))])
    v = np.where(np.abs(v) < 1e-7, 0., np.maximum(v, 0))
    if path.closed:                                                                                # the end must fall on a whole frame
        end = float(np.interp(path.length, s, t)) - float(np.interp(0, s, t))
        k = round(end * REN["fps"]) / REN["fps"] / end
        t1 = (t - np.interp(0, s, t)) * k
        grid = np.arange(int(t1[0] / DT) + 2, int(t1[-1] / DT) - 2) * DT
        s, v, a, j = np.interp(grid, t1, s), np.interp(grid, t1, v) / k, np.interp(grid, t1, a) / k ** 2, np.interp(grid, t1, j) / k ** 3
        t = grid
    zero = int(round(-t[0] / DT))
    return dict(s=s, v=v, a=a, j=j, zero=zero, window=w)


def turns(path, least=math.radians(40)):
    """(s0, s1, side) of every real turn, driven metres."""
    k = path.f["kappa"]
    on = np.abs(k) > 1 / 60
    edge = np.flatnonzero(np.diff(np.concatenate([[False], on, [False]]).astype(int)))
    out = []
    for a, b in zip(edge[::2], edge[1::2]):
        angle = k[a:b].sum() * DS
        if abs(angle) > least:
            out.append((path.s[a], path.s[b - 1], "l" if angle > 0 else "r"))
    return out


def signals(path, spec, sp):
    """Blinking lamps for the whole route: {side: 0/1 per sample}. "auto" signals three seconds ahead of every turn and lane change."""
    auto, v = spec.get("indicators", "auto"), sp["v"]
    n, asked = len(v), []
    if auto == "auto":
        spans = turns(path)
        for q in path.lanes:
            a, b = path.to_driven([q["s0"], q["s1"]])
            spans += [(a + lap, a + .7 * (b - a) + lap, q["side"]) for lap in ((-path.length, 0, path.length) if path.closed else (0,))]
        for a, b, side in spans:
            i, j = np.searchsorted(sp["s"], [a, b])
            asked.append((max(0, i - int(CH["indicator_lead"] / DT)), j, side))
    else:
        for q in auto:
            a, b = path.to_driven([q["s0"], q["s1"]])
            for lap in (-path.length, 0, path.length) if path.closed else (0,):
                asked.append((*np.searchsorted(sp["s"], [a + lap, b + lap]), q["side"]))
    on = {k: np.zeros(n, bool) for k in "lr"}
    for i, j, side in asked:
        on[side][i:j] = True
    out = {}
    for k, m in on.items():
        start = np.maximum.accumulate(np.where(m & ~np.append(False, m[:-1]), np.arange(n), 0))
        out[k] = (m & (((np.arange(n) - start) * DT * CH["indicator_hz"]) % 1 < .5)).astype(float)
    return out, on["l"] | on["r"]


def intervals(mask, least=1):
    edge = np.flatnonzero(np.diff(np.concatenate([[False], mask, [False]]).astype(int)))
    return [[int(a), int(b)] for a, b in zip(edge[::2], edge[1::2]) if b - a >= least]


def problems(spec):
    """What is wrong with the list of chapters, in words. Needs no simulation."""
    ch, bad = spec.get("chapters"), []
    if not isinstance(ch, list) or not ch:
        return ["the route has no chapters"]
    ids = [c.get("id") for c in ch]
    if len(set(ids)) != len(ids) or any(i in ("loop", "departure", "arrival", None) for i in ids):
        bad.append("chapter ids must be unique and not loop, departure or arrival")
    for a, b in zip(ch, ch[1:]):
        if a["s1"] == "end" or b["s0"] < a["s1"] - .01:
            bad.append("%s begins before %s ends" % (b["id"], a["id"]))
    for n, c in enumerate(ch):
        if c.get("s1", 0) != "end" and c.get("s1", 0) <= c.get("s0", 0):
            bad.append("%s has no length" % c.get("id"))
        if not c.get("title"):
            bad.append("%s needs a title" % c.get("id"))
    for k in ("departure_after", "arrival_into"):
        v = spec.get(k)
        if v is not None and (v if isinstance(v, str) else v.get("chapter")) not in ids:
            bad.append("%s names no chapter" % k)
    return bad


def build(spec, base="."):
    """(clips, meta). clips[id][channel] at 120 Hz; sample PRE is frame 0, as in track.build."""
    if bad := problems(spec):
        raise ValueError("; ".join(bad))
    path, mood = RoutePath(spec, base), spec.get("mood", "flow")
    spec = dict(spec, chapters=[dict(c, s1=path.drawn) if c["s1"] == "end" else c for c in spec["chapters"]])
    if spec["chapters"][-1]["s1"] > path.drawn + .01:
        raise ValueError("the route is only %.1f m long; the last chapter may end at \"end\"" % path.drawn)
    surf = C["surfaces"][spec.get("surface", "dry")]
    sp = drive(path, spec, surf, DRV["accel"][mood] * surf["accel_scale"])
    zero, seed = sp["zero"], spec.get("seed", 1)
    tex = track.Texture(SimpleNamespace(length=TEXTURE), seed, [float(path.to_driven(j)) for j in spec.get("joints", ())], spec.get("roughness", 1.0))
    if path.closed:
        tex.path.length = path.length / max(1, round(path.length / TEXTURE))                       # whole periods round the circuit
        if spec.get("joints"):
            tex.path.length = path.length
    # Channels that remember more than a few seconds are made once for the whole route.
    s, v, a = sp["s"], sp["v"], sp["a"]
    inner = slice(int(2 / DT), len(s) - int(4 / DT))
    p = path.at(np.clip(s, path.first + 5, path.s[-1] - 5))
    force = a + G * p["grade"]
    pedal = -(force + V["rolling_resistance"] * G * (v > .05) + .6 * V["drag_area"] * v * v / V["mass"])
    whole = dict(brake=track.brake_lamp(v, pedal), gear=track.gearbox(v, mood))
    whole["rpm"] = track.engine(v, whole["gear"])
    lamps, busy = signals(path, spec, sp)
    whole["indicator_l"], whole["indicator_r"] = lamps["l"], lamps["r"]
    slope, rate = np.sqrt(1 + p["grade"] ** 2), p["kappa"] * v
    for i, w in enumerate(WHEELS):
        r = np.hypot(v * slope + rate * WHEEL_X[i], rate * WHEEL_Y[i]) / ROLL_R[i]
        whole["spin_" + w] = np.concatenate([[0], np.cumsum((r[1:] + r[:-1]) / 2 * DT)])
    trim = {w: 1. for w in WHEELS}
    if path.closed:                                                                                # whole turns round the circuit
        end = zero + int(round(np.interp(path.length, s, np.arange(len(s))) - zero))
        for w in WHEELS:
            q = (whole["spin_" + w][end] - whole["spin_" + w][zero]) / 2 / np.pi
            trim[w] = round(q) / q
            whole["spin_" + w] = whole["spin_" + w] * trim[w]
    span = path.length / max(1, round(path.length / 900)) if path.closed else 900.
    sway = CAM["drift"] * np.sin(2 * np.pi * s / span + seed)
    calm = (np.abs(p["kappa"]) < 1 / 500) & (np.abs(a) < .25) & (v > 4) & ~busy
    tunnels = np.zeros(len(s))
    for q in spec.get("tunnels", []):
        for lap in (-path.length, 0, path.length) if path.closed else (0,):
            i, j = np.searchsorted(s, path.to_driven([q["s0"], q["s1"]]) + lap)
            tunnels[i:j] = 1

    def frame_at(metres):
        """Frame on which this place is reached, whole route."""
        return int(round((float(np.interp(path.to_driven(metres), s, np.arange(len(s)))) - zero) / PER))

    def cut(f0, n):
        i = zero + f0 * PER + np.arange(-PRE, n * PER + PRE)
        if i[0] < inner.start or i[-1] >= inner.stop:
            raise ValueError("not enough road beyond the end of the route")
        c = track.simulate(path, s[i], v[i], a[i], tex, mood, [], 1e9, sway[i])
        for k, w in whole.items():
            c[k] = w[i] - (2 * np.pi * np.floor(w[i[PRE]] / 2 / np.pi) if k.startswith("spin_") else 0)
        c["j"] = sp["j"][i]
        return c

    fps, clips, ch = REN["fps"], {}, spec["chapters"]
    meta = dict(id=spec["id"], schema="p992.motion-track/2", route_length=path.length, closed=path.closed, pace=1., clips={}, window=sp["window"], drawn_line_error=path.drift)
    frames = []
    for n, c in enumerate(ch + spec.get("bridges", [])):
        f0, f1 = frame_at(c["s0"]), frame_at(c["s1"])
        joins = n < len(ch) and (n + 1 < len(ch) and abs(ch[n + 1]["s0"] - c["s1"]) < .01 or path.closed and n + 1 == len(ch) and abs(c["s1"] - path.drawn) < .01 and ch[0]["s0"] == 0)
        frames.append((f0, f1))
        sim = clips[c["id"]] = cut(f0, f1 - f0)
        at = zero + np.arange(f0, f1 + 1) * PER
        still = intervals((v[at[:-1]] < .01) & (v[at[1:]] < .01))
        meta["clips"][c["id"]] = dict(
            frames=f1 - f0, render=track.render_plan(sim, f1 - f0, True), after_last=None, route_frame=f0, s0=float(s[at[0]]), s1=float(s[at[-1]]),
            kind="chapter" if n < len(ch) else "bridge", order=c.get("order", n + 1), title=c.get("title", c["id"]), priority=c.get("priority", 50), joins_next=bool(joins),
            calm=intervals(calm[at[:-1]], 3 * fps), stops=[dict(start=x, end=y) for x, y in still], distance=float(s[at[-1]] - s[at[0]]))
        meta["clips"][c["id"]]["rendered"] = len(meta["clips"][c["id"]]["render"])
        if tunnels[at].any():
            meta["clips"][c["id"]]["inside"] = intervals(tunnels[at[:-1]] > 0)
            meta["clips"][c["id"]]["tunnel"] = [round(float(x), 2) for x in np.convolve(np.pad(tunnels[at[:-1]], 24, "edge"), np.ones(49) / 49, "valid")[::fps // 10]]

    radius = [ROLL_R[i] / trim[w] for i, w in enumerate(WHEELS)]
    now = lambda i: (s[i], v[i], a[i], sp["j"][i])
    M = int(TUN["clip_seconds"] / DT)
    cfg, half, branches = spec.get("tunnel", {}), int(TUN["clip_seconds"] * fps), {}
    if name := spec.get("departure_after"):
        n = [c["id"] for c in ch].index(name)
        i = zero + frames[n][1] * PER
        ref = clips[name]
        d, br, miss = track.lead_out(path, lambda j: (s[i + j], v[i + j], a[i + j]), ref, len(ref["s"]) - PRE, now(i), cfg, tex, mood, [], 1e9, lambda j: sway[i + j],
                                     (int(whole["gear"][i - PRE]) - 1, bool(whole["brake"][i - PRE])), radius)
        if busy[i - 120:i + 120].any() or v[i] < 5:
            raise ValueError("the departure must leave the route at 5 m/s or more, without a turn signal; %s ends at %.1f m/s" % (name, v[i]))
        clips["departure"], branches["departure"] = d, (br, d)
        meta["clips"]["departure"] = dict(frames=half, render=track.render_plan(d, half, False), after_last=None, joins=name, blended=miss)
        meta["clips"][name]["joins_departure"] = True
    if to := spec.get("arrival_into"):
        n = [c["id"] for c in ch].index(to["chapter"])
        f = int(round(to.get("seconds", 12) * fps))
        i = zero + (frames[n][0] + f) * PER
        if busy[i - 120:i + 120].any() or v[i] < 5:
            raise ValueError("the arrival must join the route at 5 m/s or more, without a turn signal; there it is %.1f m/s" % v[i])
        ref = clips[to["chapter"]]
        r, br, miss = track.lead_in(path, lambda j: (s[i + j], v[i + j], a[i + j]), ref, PRE + f * PER, now(i), cfg, tex, mood, [], 1e9, lambda j: sway[i + j], radius)
        track.settle(r, ref, PRE + M, PRE + f * PER, -1, ("rpm",))
        clips["arrival"], branches["arrival"] = r, (br, r)
        meta["clips"]["arrival"] = dict(frames=half, render=track.render_plan(r, half, False), after_last=None, joins="%s frame %d" % (to["chapter"], f), blended=miss)
        meta["clips"][to["chapter"]]["arrival_frame"] = f
    for k in branches:
        clips[k]["j"] = np.gradient(clips[k]["a"], DT)
        meta["clips"][k]["rendered"] = len(meta["clips"][k]["render"])
    near = int(TUN["open_seconds"] / DT)
    meta["branches"] = {k: [[round(float(t), 4) for t in row] for row in zip(*(b.at(c["s"][PRE:PRE + M + 1:20])[q] for q in LoopPath.FIELDS))] for k, (b, c) in branches.items()}
    meta["branch_fields"] = LoopPath.FIELDS
    meta["mouth_from_join"] = {k: float(c["s"][PRE + near] - c["s"][PRE]) if k == "departure" else float(c["s"][PRE + M] - c["s"][PRE + M - near]) for k, (b, c) in branches.items()}
    meta["render"] = dict(REN, shutter_position="CENTER", exposure_seconds=REN["shutter"] / fps, wheel_motion_steps=3)
    meta["camera"] = {k: CAM[k] for k in ("hfov_deg", "aspect", "shift_y")}
    every = np.arange(int(np.searchsorted(s, 0)), int(np.searchsorted(s, path.length)), int(.5 / DT))
    meta["line_fields"], meta["line"] = ["s", "x", "y", "z", "yaw", "v"], [[round(float(q[i]), 3) for q in (s, p["x"], p["y"], p["z"], p["yaw"], v)] for i in every]
    return clips, meta


def gap(a, end, b, start):
    """(largest difference, channel) between sample `end` of one clip and `start` of another, in value and in slope a second. Whole wheel turns do not count."""
    worst = (0., "")
    for k in (*KEYS, *("spin_" + w for w in WHEELS)):
        d = a[k][end] - b[k][start]
        if k.startswith("spin_"):
            d = (d + np.pi) % (2 * np.pi) - np.pi
        if k in ("yaw", "cam_yaw"):
            d = (d + np.pi) % (2 * np.pi) - np.pi
        e = 0 if k in ("brake", "indicator_l", "indicator_r", "gear", "rpm") else abs((a[k][end + 1] - a[k][end - 1]) - (b[k][start + 1] - b[k][start - 1])) / 2
        worst = max(worst, (float(max(abs(d) * (.01 if k == "rpm" else 1), e)), k))
    return worst


def check(spec, clips, meta):
    ok, lat = True, C["surfaces"][spec.get("surface", "dry")]["lateral"]

    def line(name, text, good=True):
        nonlocal ok
        ok &= bool(good)
        print("  %-34s %s%s" % (name, text, "" if good else "   <-- FAIL"))

    m = meta["clips"]
    names = [c["id"] for c in spec["chapters"]]
    print("%s: %.0f m, %d chapters, %.1f min; smoothing window %.2f s, line kept within %.2f m" % (
        spec["id"], meta["route_length"], len(names), sum(m[n]["frames"] for n in names) / REN["fps"] / 60, meta["window"], meta["drawn_line_error"]))
    for n in names:
        c, i = clips[n], np.arange(PRE, PRE + m[n]["frames"] * PER + 1)
        side, t = np.abs(c["v"][i] ** 2 * np.tan(c["steer"][i]) / L).max(), m[n]["frames"] / REN["fps"]
        line(n, "%.1f s, %.0f m, %.1f..%.1f m/s, accel %.2f..%.2f, sideways %.2f, %d stops, calm %d s" % (
            t, m[n]["distance"], c["v"][i].min(), c["v"][i].max(), c["a"][i].min(), c["a"][i].max(), side, len(m[n]["stops"]), sum(b - a for a, b in m[n]["calm"]) / REN["fps"]),
            40 <= t <= 600 and side <= 1.15 * lat and c["a"][i].min() > -2.6 and c["a"][i].max() < 2.9)
    for a, b in zip(names, names[1:] + names[:1]):
        if m[a]["joins_next"]:
            g, k = gap(clips[a], len(clips[a]["s"]) - PRE, clips[b], PRE)
            line("%s -> %s" % (a, b), "largest difference %.1e (%s)" % (g, k), g < 2e-3)
    for k in ("departure", "arrival"):
        if k in m:
            ref = m[k]["joins"].split(" frame ")
            c, r = clips[k], clips[ref[0]]
            g, q = gap(r, len(r["s"]) - PRE, c, PRE) if k == "departure" else gap(c, PRE + m[k]["frames"] * PER, r, PRE + int(ref[1]) * PER)
            line("%s, %s" % (k, m[k]["joins"]), "largest difference %.1e (%s); mouth %.0f m from the join" % (g, q, meta["mouth_from_join"][k]), g < 2e-3)
    return ok


def export(clips, meta, out):
    track.export(clips, meta, out)


if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        spec = json.load(f)
    made = build(spec, os.path.dirname(os.path.abspath(sys.argv[1])))
    good = check(spec, *made)
    if "--check" not in sys.argv:
        export(*made, sys.argv[2])
    sys.exit(0 if good else 1)
