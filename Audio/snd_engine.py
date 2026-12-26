"""Flat-six: six cylinders, two banks, pipes, silencer, outlet. Physics-shaped synthesis, not measured Porsche data."""
from snd_core import *

# Firing alternates between the banks; each bank alone fires every 240 degrees, which gives the 1.5 order.
E = RECIPE["engine"]
_c = rng_for("engine-build")                                  # one engine: the same small build differences in every layer
CYL_AMP = 1 + _c.normal(0, .11, 6)
CYL_LATE = _c.normal(0, .016, 6)                              # fraction of a firing interval
CYL_FALL = 1 + _c.normal(0, .10, 6)
PRIMARY = .00115 * (1 + _c.normal(0, .09, 6))                # s, valve to collector
VALVE = _c.uniform(.35, 1.25, 12)                             # tick loudness of each valve group

_d = np.sort(_c.exponential(.0032, (2, 36)), axis=1)          # packing and baffles: many small, late reflections per side
_a = _c.normal(0, 1, (2, 36)) * np.exp(-_d / .006)


def silencer(f, b):
    w = -2j * np.pi * f
    return .55 + .23 * np.exp(-f / 6000) * sum(a * np.exp(w * d) for a, d in zip(_a[b], _d[b]))


def engine_sound(r, n, pos, cyl, amp, gap, load, circular=True, lift=False, cold=0.0):
    """pos: firing positions in samples; cyl: cylinder 0-5; amp: strength; gap: local firing interval in seconds.
    load 0..1. Returns exhaust, intake, combustion knock, valve gear and hiss as separate mono signals."""
    F = shape if circular else filt
    N = n if circular else n + secs(.3)
    fires = pos.size
    tr = (.00055 - .00040 * load) * (1.35 if lift else 1)
    tf = (.0013 - .00035 * load) * CYL_FALL[cyl] * (1.2 if lift else 1)
    L = int(np.max(1.5 * gap) * SR + .010 * SR) + 4
    t = (np.arange(L)[None] - (pos % 1)[:, None]) / SR
    on = t > 0
    tt = np.maximum(t, 0)
    # Blow-down when the valve cracks open, then the piston pushes the rest out over half a revolution.
    blow = (1 - np.exp(-tt / tr)) * np.exp(-tt / tf[:, None])
    u = np.clip((tt - .0004) / (1.5 * gap[:, None]), 0, 1)
    push = (.16 + .10 * (1 - load)) * np.sin(np.pi * u) ** 1.3
    if lift:                                                  # closed throttle: pumping, almost no blow-down
        blow, push = blow * .75, push * 1.25 - .10 * np.sin(2 * np.pi * u) * (u < 1)
    G = on * (blow * amp[:, None] + push)
    raw = [scatter(N, pos[cyl == c], G[cyl == c]) for c in range(6)]
    banks = []
    for b in (0, 1):
        s = 0
        for c in (b, b + 2, b + 4):
            d = PRIMARY[c]
            s = s + F(raw[c], lambda f, d=d: np.exp(-2j * np.pi * f * d) * 1 / (1 + .46 * np.exp(-f / 3000) * np.exp(-4j * np.pi * f * d)))
        s = s / s.std()
        # Finite-amplitude waves steepen on the way down the pipe: crests travel faster than troughs.
        k = np.arange(N) + (.4 + 7.5 * load ** 1.4 * min(1.0, .0040 / np.mean(gap)) ** .7) * np.clip(s, -2, 4) * .9
        s = np.interp(k, np.arange(-8, N + 40), np.concatenate([s[-8:], s, s[:40]])) if circular else np.interp(k, np.arange(N), s)
        flow = np.clip(F(s, lp(900, 1)) + .6, 0, None) ** 1.5
        jet = noise(r, N, curve((60, -30), (300, -12), (1200, 0), (3500, 0), (9000, -9), (16000, -22)))
        s = s + (.045 + .10 * load + .04 * cold + (.05 if lift else 0)) * jet * flow
        banks.append(s)

    def outlet(b):
        d2, d3 = .0056 + .0003 * b, .0014 + .00006 * b        # collector-to-silencer and tailpipe round trips
        def h(f):
            loss = np.exp(-f / 2200)
            pipe = 1 / (1 + .34 * loss * np.exp(-2j * np.pi * f * d2)) / (1 + .30 * loss * np.exp(-2j * np.pi * f * d3))
            body = .62 + .8 * bp(104 + 5 * b, 1.0)(f) + (.12 if lift else .30 if load < .45 else .50) * bp(250 + 12 * b, 1.0)(f) + (.65 + .35 * load) * bp(490 + 21 * b, 1.4)(f) \
                + (.65 + .85 * load) * bp(960 + 35 * b, 1.4)(f) + (.35 + 1.0 * load) * bp(1800 + 60 * b, 1.5)(f) + .8 * load * bp(3300, 1.4)(f)
            quiet = 1 / (1 + 1j * f / (1500 + 6000 * load + (1600 if lift else 0)))   # packed silencer
            rad = (1j * f / 1500) / (1 + 1j * f / 1500)         # small outlet: pressure follows the change of flow
            far = .80 * np.exp(-2j * np.pi * f * .00074) if b else 1.0
            return pipe * body * silencer(f, b) * quiet * rad * far * hp(30, 2)(f)
        return h
    ex = F(banks[0], outlet(0)) + F(banks[1], outlet(1))
    # Inlet: six throttles draw one interval after firing; plenum and trumpets ring.
    ip = -scatter(N, pos + 3.45 * gap * SR, np.repeat(np.sin(np.pi * np.clip(np.arange(L) / SR / (1.15 * gap[:, None]), 0, 1)) ** 2 * (.85 + .15 * amp[:, None]), 1, 0))
    ip = F(ip - ip.mean(), lambda f: 1j * f / 400)
    ip = ip / max(ip.std(), 1e-9)
    ip = ip * (1 + .35 * noise(r, N, bp(1500, .6)))
    inn = F(ip, lambda f: (.8 * bp(190, 2)(f) + 1.0 * bp(410, 2.6)(f) + 1.0 * bp(790, 2.6)(f) + .7 * bp(1450, 2.2)(f) + .35 * bp(2700, 2)(f)) * lp(6000, 1)(f))
    # Combustion shakes the crankcase: a short rattle in the low kilohertz with every firing.
    m = 260
    Gk = noise(r, fires * m, curve((400, -14), (900, 0), (2200, 0), (4500, -10), (9000, -24))).reshape(fires, m) * np.exp(-np.arange(m) / 55) * amp[:, None]
    knock = scatter(N, pos + .0006 * SR, Gk)
    # Valve gear: twelve seats per cycle, every one with its own fixed loudness and a little lash scatter.
    vp = np.concatenate([pos + 1.35 * gap * SR, pos + 2.6 * gap * SR]) + r.normal(0, .00012 * SR, 2 * fires)
    va = VALVE[np.concatenate([cyl, cyl + 6])] * (1 + r.normal(0, .22, 2 * fires))
    Gt = strikes(r, 2 * fires, .006, r.choice([2650., 3500., 4300., 5900.], 2 * fires) * r.uniform(.97, 1.03, 2 * fires), .0007, .00004) * va[:, None]
    ticks = F(scatter(N, vp, Gt), hp(1200, 1))
    hiss = noise(r, N, curve((200, -20), (900, -4), (2500, 0), (7000, -5), (14000, -18)))
    un = lambda x: x[:n] / max(x[:n].std(), 1e-9)
    return un(ex), un(inn), un(knock), un(ticks), un(hiss)


def ground_comb(x, F=shape):
    """Chase camera 6 m behind, 1.5 m up; outlets 0.35 m up: the road adds a second path 0.5 ms later."""
    return F(x, lambda f: 1 + .32 * np.exp(-f / 5000) * np.exp(-2j * np.pi * f * .00050))


def blend(load, rev, ex, inn, knock, ticks, hiss):
    slow = np.clip((1700 / 60 - rev) / 14, 0, 1)
    return ex + (.10 + .50 * load ** 1.2) * inn + (.05 + .02 * load + .07 * slow) * knock + (.035 + .10 * slow) * ticks + (.016 + .016 * load) * hiss


def layer(d):
    r = rng_for(d["id"])
    rpm, cyc, load, lift = d["rpm"], d["cycles"], d["load"], d["throttle"] == "off"
    n = int(round(cyc * 120 / rpm * SR))
    assert abs(n - cyc * 120 / rpm * SR) < 1e-6, d["id"]      # whole cycles in whole samples
    fires = cyc * 6
    step, cyl = n / fires, np.tile(np.arange(6), cyc)
    ja, jt = d["jitter_amp"], d["jitter_time"]
    slow = np.repeat(r.normal(0, 1, cyc), 6)                  # neighbouring firings share part of the mixture error
    amp = 1 + (CYL_AMP[cyl] - 1) * (2.4 if lift else 1)      # with a closed throttle the cylinders fill unevenly: more half orders, less of one tone
    amp = amp + ja * (.45 * slow + .9 * r.normal(0, 1, fires))
    if lift or rpm < 1200:                                    # weak burns with little charge
        amp *= np.where(r.random(fires) < (.17 if lift else .05), r.uniform(.2, .6, fires), 1)
    # The crank never turns perfectly evenly: a slow hunt that closes over the loop.
    hunt = drift(r, n, 1.6 if rpm < 1200 else 3.0) * d["hunt"]
    warp = np.cumsum(hunt - hunt.mean())
    at = np.arange(fires) * step
    pos = at + np.interp(at, np.arange(n), warp) + (CYL_LATE[cyl] + jt * r.normal(0, 1, fires)) * step
    pos -= pos[0]                                             # cylinder 1 fires at frame 0 in every layer
    parts = engine_sound(r, n, pos % n, cyl, np.clip(amp, .1, 2), np.full(fires, step / SR), load, True, lift)
    x = ground_comb(blend(load, rpm / 60, *parts)) * lfo(r, n, 2.0, .5)
    meta = dict(kind=d.get("kind", "engine"), bus="engine", rpm=rpm, load=load, throttle=d["throttle"], firing_hz=SR / step,
                crank_rev_s=rpm / 60, blend_rpm=d["blend_rpm"], blend_throttle=d["blend_throttle"], cylinder1_frame=0, loop=True)
    return level(x[None], d["rms_db"]), meta


def running(r, seconds, t_pts, rpm_pts, load, roughness, cold=0.0, amp_pts=None, start=0):
    """The same engine at a changing speed (start-up, pass-by). Returns mono."""
    n = secs(seconds)
    t = np.arange(n) / SR
    rpm = np.interp(t, t_pts, rpm_pts)
    ph = np.cumsum(rpm / 20) / SR
    k = np.arange(1, int(ph[-1]))
    pos = np.interp(k, ph, np.arange(n))
    gap = 20 / np.maximum(rpm[pos.astype(int)], 150)
    cyl = (k + start) % 6
    amp = CYL_AMP[cyl] * (1 + r.normal(0, roughness, k.size))
    if amp_pts is not None:
        amp = amp * np.interp(pos / SR, *amp_pts)
    pos = np.clip(pos + (CYL_LATE[cyl] + r.normal(0, .008, k.size)) * gap * SR, 0, n - 2)
    parts = engine_sound(r, n, pos, cyl, np.clip(amp, 0, 2.5), np.minimum(gap, .03), load, False, False, cold)
    return parts, rpm


def startup():
    """Cold start: starter against compression, uneven first catches, flare, high cold idle settling to 960 rpm."""
    r, T = rng_for("engine_startup"), 5.0
    n = secs(T)
    t = np.arange(n) / SR
    tp, rp = [0, .12, .72, .80, .98, 1.18, 1.5, 2.2, 3.4, 4.4, 5.0], [60, 225, 245, 420, 1250, 1980, 1620, 1290, 1120, 965, 960]
    parts, rpm = running(r, T, tp, rp, .22, .17, .8, ([0, .70, .74, .82, 1.0, 1.3, 1.8, 5], [0, 0, .5, 1.3, 1.7, 1.5, 1.0, .85]))
    lvl = env(t, (0, 0), (.68, 0), (.80, .6), (1.12, 1.45), (1.6, 1.3), (2.4, 1.1), (4.2, 1.0), (5.0, 1.0))
    run = blend(.10, 16, *parts) * lvl
    # Starter: gear whine that sags at each compression stroke, six in two turns.
    w = np.interp(t, [0, .12, .72, .95], [0, 1, 1.05, 1.4])
    comp = 1 - .10 * np.sin(2 * np.pi * np.cumsum(rpm / 20) / SR)
    ph = 2 * np.pi * np.cumsum(610 * w * comp) / SR
    st = (np.sin(ph + .5 * np.sin(ph / 9)) + .5 * np.sin(2 * ph) + .3 * np.sin(3.02 * ph) + .9 * noise(r, n, bp(1700, .8)) * (1.3 - comp))
    st = st * (.7 + 1.6 * np.clip(1 - comp, -.05, 1) * 3) * env(t, (0, 0), (.03, 1), (.74, 1), (.92, 0), (5, 0))
    clunk = strikes(r, 3, .08, np.array([210., 640., 1450.]), .012).sum(0)
    x = run + .42 * st
    x[:clunk.size] += .8 * clunk
    x = fade_ends(ground_comb(x, filt), .003, .12)
    x *= .74 * 10 ** (-26 / 20) / x[secs(4.3):secs(4.85)].std()     # the end matches engine_idle at the app's zero-throttle gain
    return level(x[None], db(x.std())), dict(kind="event", bus="engine", loop=False, sync_s=.80,
        joins="engine_idle by equal-power crossfade over the last 0.12 s")


def crackle(k, seconds, pops):
    """Unburnt charge popping in the hot pipes after a lift: sharp fronts, pipe ring, uneven spacing."""
    def job():
        r = rng_for(f"engine_crackle_{k}")
        n = secs(seconds)
        x = np.zeros(n)
        gap, q = 20 / 4200., .02
        for i in range(pops):
            m = secs(.05)
            t = np.arange(m) / SR
            w = r.uniform(.0005, .0013)
            g = np.where(t < 2 * w, 1 - t / w, 0) + .55 * r.standard_normal(m) * np.exp(-t / r.uniform(.0015, .005))
            p = secs(q)
            if p + m < n:
                x[p:p + m] += g * r.lognormal(-.25, .6) * np.exp(-1.2 * q / seconds)
            q += gap * r.integers(1, 2 + int(7 * (i + 1) / pops)) + r.normal(0, .0008)
        def pipe(f):
            loss = np.exp(-f / 3000)
            return (.7 + 1.3 * bp(150, 1.4)(f) + bp(330, 1.8)(f) + .8 * bp(900, 2)(f) + .5 * bp(2100, 2)(f)) / (1 + .45 * loss * np.exp(-2j * np.pi * f * .0056)) * hp(45)(f) * lp(9000, 1)(f)
        return peak_level(fade_ends(ground_comb(filt(x, pipe), filt), .001, .08)[None], -9), dict(kind="event", bus="engine", loop=False, sync_s=.02,
            use="within 0.05-0.4 s after a lift from throttle > 0.6 above 3500 rpm; pick a variant at random, gain 0.4-1")
    return job


def upshift():
    """Ignition cut and re-light: a soft gap, a driveline knock, then one hard exhaust crack."""
    r, n = rng_for("engine_upshift"), secs(.45)
    t = np.arange(n) / SR
    x = np.zeros(n)
    kn = strikes(r, 4, .09, np.array([88., 152., 430., 1150.]), np.array([.03, .02, .008, .004])) * np.array([[1.], [.8], [.3], [.2]])
    x[secs(.015):secs(.015) + kn.shape[1]] += .45 * kn.sum(0)
    q = secs(.085)
    u = t[:n - q]
    x[q:] += 1.4 * (np.where(u < .0022, 1 - u / .0011, 0) + .5 * r.standard_normal(u.size) * np.exp(-u / .006))
    x = filt(x, lambda f: (.7 + 1.2 * bp(135, 1.3)(f) + bp(300, 1.6)(f) + .7 * bp(880, 2)(f)) * hp(40)(f) * lp(6500, 1)(f))
    return peak_level(fade_ends(x, .001, .15)[None], -10), dict(kind="event", bus="engine", loop=False, sync_s=0.0,
        use="start with the torque cut of an upshift under load; gain = throttle")


def heat_ticks():
    r, n = rng_for("evt_heat_ticks"), secs(5)
    out, t = np.zeros(n), .3
    while t < 4.6:
        f = r.uniform(2300, 4600)
        g = strikes(r, 1, .06, f, .006, partials=((1, 1), (1.51, .5), (2.63, .3)))[0] * r.uniform(.3, 1)
        out[secs(t):secs(t) + g.size] += g
        t += r.exponential(.5) + .12
    return level(fade_ends(out)[None], -48), dict(kind="event", bus="engine", loop=False, use="quiet, only after sustained load, never while moving fast")
