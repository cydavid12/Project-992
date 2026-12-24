#!/usr/bin/env python3
"""Measures the finished WAV files. Numbers only: this does not replace listening.

  python3 Audio/check.py [files|engine|doppler|drive ...]     (default: all)      --demo also writes test drives to cache/audio/demo
"""
import sys, wave
from snd_core import *
import snd_engine

OUT = HERE.parent / "cache" / "audio"
MAN = json.loads((HERE / "manifest.json").read_text())
ALL = {**MAN["layers"], **MAN["extra_layers"]}
bad = []


def need(ok, text):
    if not ok:
        bad.append(text)
        print("  FAIL", text)


def read(name):
    with wave.open(str(OUT / ALL[name]["file"])) as w:
        assert (w.getframerate(), w.getsampwidth()) == (SR, 2)
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, w.getnchannels()).T / 32768


def files():
    worst = (0, "")
    for k, e in ALL.items():
        x = read(k)
        need(x.shape == (e["channels"], e["frames"]), f"{k}: size differs from the manifest")
        need(upsampled_peak(x) < 10 ** (-2 / 20), f"{k}: peak above -2 dBTP")
        need(not e["loop"] or abs(x.mean()) < 2e-5, f"{k}: DC {x.mean():.5f}")
        need(np.mean(np.abs(x) > .98 * np.abs(x).max()) < 2e-4, f"{k}: flat tops, looks clipped")
        if e["loop"]:
            # A click is a broadband burst: compare the second difference at the seam with the rest of the loop.
            d = np.abs(np.diff(np.concatenate([x, x[:, :3]], 1), 2)).max(0)
            q = float(np.mean(d < d[-3:].max()))
            two = np.concatenate([x[:, -secs(.2):], x[:, :secs(.2)]], 1)
            jump = abs(db(two[:, :secs(.2)].std()) - db(two[:, secs(.2):].std()))
            e40 = [db(x[:, i:i + secs(.2)].std()) for i in range(0, x.shape[1] - secs(.2), secs(.2))]
            usual = np.percentile(np.abs(np.diff(e40)), 99)
            need(q < .9998, f"{k}: click at the seam")
            need(jump <= usual + 1.5, f"{k}: level jump {jump:.1f} dB at the seam, usual {usual:.1f}")
            worst = max(worst, (q, k))
        elif "impulse" not in e["kind"]:
            pk = np.abs(x).max()
            need(np.abs(x[:, 0]).max() < .02 * pk and np.abs(x[:, -1]).max() < .02 * pk, f"{k}: starts or ends with a step")
    print(f"files: {len(ALL)} entries, {MAN['total_bytes'] / 1e6:.1f} MB; roughest seam {worst[1]}: its curvature is above {worst[0]:.1%} of all samples in that loop")


def engine():
    print("engine: strongest single partial, crest dB, partials-to-noise dB at 125/500/2k, 2-8 kHz pulsing at the firing rhythm, spectral centre Hz")
    for l in RECIPE["engine"]["layers"]:
        x = read(l["id"])[0]
        n, cyc = x.size, l["cycles"]
        P, f = np.abs(np.fft.rfft(x)) ** 2, np.fft.rfftfreq(n, 1 / SR)
        part = np.array([P[i * cyc - 2:i * cyc + 3].sum() for i in range(1, 60)])
        line_ = np.zeros(P.size, bool)
        for j in range(-2, 3):
            line_[np.arange(cyc, P.size - 5, cyc) + j] = True
        hnr = [10 * np.log10(P[(f > c * .7) & (f < c * 1.4) & line_].sum() / P[(f > c * .7) & (f < c * 1.4) & ~line_].sum()) for c in (125, 500, 2000)]
        X = np.fft.rfft(x) * ((f > 2000) & (f < 8000))
        ev = np.abs(np.fft.ifft(X, n)) ** 2
        V = np.abs(np.fft.rfft(ev))
        pulse = 2 * np.sqrt(sum(V[int(o * 2 * cyc)] ** 2 for o in (1.5, 3, 4.5, 6))) / V[0]
        crest = db(np.abs(x).max() / x.std())
        print(f"  {l['id']:20s} {part.max() / P.sum():.2f}  {crest:4.1f}  {hnr[0]:4.0f} {hnr[1]:4.0f} {hnr[2]:4.0f}   {pulse:.2f}  {(P * f).sum() / P.sum():5.0f}")
        need(part.max() / P.sum() < .72, f"{l['id']}: one partial dominates, it would sound like an oscillator")
        need(crest > 9 and pulse > .25, f"{l['id']}: not pulsed enough")


def track_hz(x, lo, hi, win=.12, hop=.02):
    """Strongest line between lo and hi over time."""
    m, z = secs(win), 1 << 17
    w = np.hanning(m)
    f = np.fft.rfftfreq(z, 1 / SR)
    b = (f > lo) & (f < hi)
    at = np.arange(0, x.size - m, secs(hop))
    return (at + m / 2) / SR, np.array([f[b][np.abs(np.fft.rfft(x[i:i + m] * w, z))[b].argmax()] for i in at])


def doppler():
    # The same path code as the event sounds, fed with a plain tone, against the closed formula.
    for name, v, cam, off in (("oncoming 35 m/s, camera 16", -35., 16., 5.5), ("overtaking 30, camera 16", 30., 16., 3.6), ("jet 95", 95., 0., 600.)):
        rel = v - cam
        pre, T = (4.6, 6.) if off > 100 else (.9, 5.)
        x = np.sin(2 * np.pi * 1000 * np.arange(secs(T + pre + .3)) / SR)
        t = np.arange(secs(T)) / SR
        src = lambda q: np.array([off, -rel * T / 2, 1.5])[:, None] + np.array([0, v, 0])[:, None] * q
        ear = lambda q: np.array([0, 0, 1.5])[:, None] + np.array([0, cam, 0])[:, None] * q
        y, _ = passby(x, T, src, ear, pre, ground=0)
        tt, hz = track_hz(y.sum(0), 700, 1500, .05)
        te, d = emission(t, src, ear)
        u = (ear(t) - src(te)) / d
        want = 1000 * (1 - cam * u[1] / C) / (1 - v * u[1] / C)
        err = np.abs(hz / np.interp(tt, t, want) - 1)
        print(f"doppler: {name}: tone {hz[0]:.0f} -> {hz[-1]:.0f} Hz, formula {want[0]:.0f} -> {want[-1]:.0f}; median error {np.median(err):.2%}, end error {max(err[0], err[-1]):.2%}")
        need(np.median(err) < .006 and max(err[0], err[-1]) < .006, f"doppler {name}")
    # And in the finished file: firing pitch of the oncoming car, corrected for its own rpm rise.
    e, x = ALL["supercar_oncoming"], read("supercar_oncoming").mean(0)
    n = secs(5 + .75 + .3)
    rpm = np.interp(np.arange(n) / SR, [.75, 5.75], e["rpm_range"])
    tt, hz = track_hz(x, 240, 460, .15)
    fire = lambda s: np.interp(s + .75, np.arange(n) / SR, rpm / 20)
    a, b = (tt > .6) & (tt < 1.5), (tt > 3.2) & (tt < 4.0)
    ra, rb = np.median(hz[a] / fire(tt[a] - .15)), np.median(hz[b] / fire(tt[b] - .15))
    print(f"doppler: supercar_oncoming.wav firing pitch ratio before {ra:.3f}, after {rb:.3f}; path says {e['doppler_ratio']}")
    need(abs(ra / e["doppler_ratio"][0] - 1) < .025 and abs(rb / e["doppler_ratio"][1] - 1) < .025, "doppler in the finished file")


# ---------- a copy of the app's SoundDirector and MixerCore, engine and road only ----------
def shoulder(x, b):
    if x <= b[0] or x >= b[3]:
        return 1.0 if x <= b[0] and b[0] == 0 else 0.0
    if x < b[1]:
        return np.sin((x - b[0]) / (b[1] - b[0]) * np.pi / 2)
    if x > b[2]:
        return np.cos((x - b[2]) / (b[3] - b[2]) * np.pi / 2)
    return 1.0


def drive(tr, three=False, road=True):
    """tr: time, speed, throttle, gear, rpm arrays at 30 Hz. three=True uses the part-load layers through blend_throttle."""
    t, v, th, gear, rpm = tr
    k = max(1, int(SR / 64 / 30))
    n = len(t) * k * 64
    out, sm = np.zeros((2, n)), 1 - np.exp(-(64 / SR) / .05)
    cut, last, dip = 0, gear[0], np.ones(len(t))
    for i, g in enumerate(gear):
        cut = .09 if g > last else max(0, cut - 1 / 30)
        dip[i], last = 10 ** (-7 / 20) if cut > 0 else 1, g
    on = np.clip((th - .08) / .37, 0, 1)
    on = on * on * (3 - 2 * on)

    def voice(name, gain, rate):
        g, r = np.repeat(gain, k), np.repeat(rate, k)
        a, b, x0, y0 = np.empty(g.size), np.empty(g.size), 0.0, 1.0
        for i in range(g.size):
            x0 += (g[i] - x0) * sm; y0 += (r[i] - y0) * sm
            a[i], b[i] = x0, y0
        if a.max() < 1e-4:
            return
        x = read(name)
        at = np.cumsum(np.repeat(b, 64)) % x.shape[1]
        q = np.arange(a.size) * 64
        a = np.interp(np.arange(n), q, a)
        i0 = at.astype(int)
        for c in (0, 1):
            y = x[min(c, len(x) - 1)]
            y = np.concatenate([y, y[:1]])
            out[c] += a * (y[i0] + (y[i0 + 1] - y[i0]) * (at - i0))
    for l in RECIPE["engine"]["layers"]:
        if l["throttle"] == "part" and not three:
            continue
        g = np.array([shoulder(q, l["blend_rpm"]) for q in rpm])
        if three:
            g = g * [shoulder(q, l["blend_throttle"]) for q in th]
        elif l["throttle"] != "any":
            g = g * np.sqrt(on if l["throttle"] == "on" else 1 - on)
        voice(l["id"], g * dip * (.72 + .28 * th), rpm / l["rpm"])
    if road:
        voice("road_dry", np.minimum(1.4, (v / 22) ** 1.5), np.clip(.85 + .15 * v / 22, .8, 1.25))
        voice("wind", np.minimum(1.3, (v / 22) ** 2.2 * .8), np.ones(len(t)))
    return out


def test_drive():
    """Idle, hard pull through three upshifts, lift, cruise."""
    t = np.arange(0, 24, 1 / 30)
    ratio = {1: 330, 2: 230, 3: 172, 4: 138}                  # rpm per m/s, stand-in values
    v = np.interp(t, [0, 2, 5, 8.3, 12.5, 14, 17, 24], [0, 0, 20, 33, 45, 44, 38, 37])
    gear = np.select([t < 4.6, t < 7.9, t < 11.9], [1, 2, 3], 4)
    want = np.maximum(960, v * [ratio[g] for g in gear])
    rpm = want.copy()
    for i in range(1, len(t)):                                # the crank needs about 0.1 s to follow a shift
        rpm[i] = rpm[i - 1] + (want[i] - rpm[i - 1]) * (1 - np.exp(-1 / 30 / .045))
    th = np.interp(t, [0, 1.9, 2.3, 12.4, 12.6, 16.8, 17.2, 24], [0, 0, 1, 1, 0, 0, .22, .22])
    return t, v, th, gear, rpm


def drive_check(demo=False):
    tr = test_drive()
    t, v, th, gear, rpm = tr
    for three in (False, True):
        y = drive(tr, three, road=False)
        m = y.mean(0)
        e = np.array([db(m[i:i + secs(.04)].std()) for i in range(0, m.size - secs(.04), secs(.02))])
        te = np.arange(e.size) * .02 + .02
        for s in t[1:][np.diff(gear) > 0]:
            before, low = np.median(e[(te > s - .4) & (te < s - .03)]), e[(te > s) & (te < s + .2)].min()
            tt, hz = track_hz(m[secs(s - .5):secs(s + .7)], 60, 480, .1)
            fire = rpm / 20
            fa, fb = np.interp(s - .15, t, fire), np.interp(s + .4, t, fire)
            if three:
                print(f"drive: upshift at {s:.1f} s: level dips {low - before:.1f} dB, firing pitch {fa:.0f} -> {fb:.0f} Hz")
            need(-16 < low - before < -4, f"upshift dip {low - before:.1f} dB")
        # Slow rpm sweep: neighbouring layers must hand over without a hole.
        q = np.arange(0, 20, 1 / 30)
        for load in (.05, .22, 1.0):
            s = drive((q, q * 0, q * 0 + load, np.ones(q.size, int), 1000 + 7500 * q / 20), three, road=False).mean(0)
            w = np.array([db(s[i:i + secs(.25)].std()) for i in range(secs(.5), s.size - secs(.25), secs(.25))])
            trend = np.polyval(np.polyfit(np.arange(w.size), w, 3), np.arange(w.size))
            print(f"drive: {'three' if three else 'app today, two'} load layers, sweep at throttle {load:.2f}: {w[0]:.1f} to {w[-1]:.1f} dB, off the smooth trend by at most {np.abs(w - trend).max():.1f} dB")
            need(np.abs(w - trend).max() < 6, f"hole in the sweep at throttle {load}")
        full = drive(tr, three)
        print(f"drive: full mix peak {db(np.abs(full).max()):.1f} dBFS, idle {db(full[:, :secs(1.5)].std()):.1f}, full load {db(full[:, secs(9):secs(11)].std()):.1f}, cruise {db(full[:, secs(19):].std()):.1f} dB rms")
        need(np.abs(full).max() < 1, "mix clips before the limiter")
        if demo:
            (OUT / "demo").mkdir(exist_ok=True)
            p = OUT / "demo" / ("drive_three_loads.wav" if three else "drive_app_today.wav")
            with wave.open(str(p), "wb") as w_:
                w_.setnchannels(2); w_.setsampwidth(2); w_.setframerate(SR)
                w_.writeframes((np.clip(full.T * .9, -1, 1) * 32767).astype("<i2").tobytes())
            print("  wrote", p)


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    for k, fn in (("files", files), ("engine", engine), ("doppler", doppler), ("drive", lambda: drive_check("--demo" in sys.argv))):
        if not a or k in a:
            fn()
    print("ALL CHECKS PASSED" if not bad else f"{len(bad)} FAILED")
    sys.exit(bool(bad))
