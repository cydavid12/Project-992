#!/usr/bin/env python3
"""Measures the synthesised library (cache/audio, Audio/API.md) as far as numbers can, and lists it for the app.
    sounds.py           report on screen, cache/venue/build/sounds.json for pack/pack_sounds.gd
Loudness is ITU-R BS.1770 (K weighting, gated); true peak by 4x oversampling; the seam test compares the loop's junction with its own ordinary steps."""
import json, os, sys, wave
import numpy as np
from concurrent.futures import ProcessPoolExecutor
from scipy import signal
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
A = os.path.join(ROOT, "cache", "audio"); SR = 48000


def read(f):
    w = wave.open(os.path.join(A, f)); n = w.getnchannels()
    return np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, n).astype(np.float64) / 32768


def loudness(x):
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585]
    b2, a2 = [1.0, -2.0, 1.0], [1, -1.99004745483398, .99007225036621]
    y = signal.lfilter(b2, a2, signal.lfilter(b1, a1, x, axis=0), axis=0)
    n, h = int(.4 * SR), int(.1 * SR)
    p = np.array([(y[i:i + n] ** 2).mean(0).sum() for i in range(0, max(len(y) - n, 1), h)])
    l = -.691 + 10 * np.log10(np.maximum(p, 1e-12)); g = p[l > -70]
    if not len(g): return -99.0
    l2 = -.691 + 10 * np.log10(np.maximum(g, 1e-12)); g = g[l2 > -.691 + 10 * np.log10(g.mean()) - 10]
    return float(-.691 + 10 * np.log10(g.mean()))


def one(q):
    x = read(q["file"]); m = x.mean(1); r = dict(id=q["id"], s=round(len(x) / SR, 2), ch=x.shape[1])
    up = signal.resample_poly(x, 4, 1, axis=0); r["peak"] = round(20 * np.log10(np.abs(up).max() + 1e-9), 1)
    r["clip"] = int((np.abs(x) >= .9999).sum()); r["dc"] = round(float(np.abs(x.mean(0)).max()), 5); r["lufs"] = round(loudness(x), 1)
    f, p = signal.welch(m, SR, nperseg=8192); p = p + 1e-20; c = np.cumsum(p) / p.sum()
    r["centre"] = int((f * p).sum() / p.sum()); r["lo90"], r["hi90"] = int(f[np.searchsorted(c, .05)]), int(f[np.searchsorted(c, .95)])
    band = lambda a, b: 10 * np.log10(p[(f >= a) & (f < b)].sum() / p.sum())
    r["sub200"] = round(band(20, 200), 1)                        # what laptop speakers cannot give
    pk = p[(f > 60) & (f < 6000)]; r["tonal"] = round(float(np.sort(pk)[-3:].sum() / p.sum()), 2)
    if q.get("loop"):
        d = np.abs(np.diff(x, axis=0)).max(1); j = np.abs(x[0] - x[-1]).max(); r["seam"] = round(float((d < j).mean() * 100), 1)
        k = int(.05 * SR); e = lambda v: 10 * np.log10((v ** 2).mean() + 1e-12); r["seam_db"] = round(abs(e(x[:k]) - e(x[-k:])), 1)
        env = np.sqrt(signal.fftconvolve(m ** 2, np.ones(4800) / 4800, "same"))[::4800]; env = env / env.mean(); r["swing"] = round(float(env.std()), 2)
    return r


if __name__ == "__main__":
    M = json.load(open(os.path.join(ROOT, "Audio", "manifest.json"))); every = [dict(v, id=k) for g in ("layers", "extra_layers") for k, v in M[g].items()]
    lin = {q["id"]: q for q in every}
    with ProcessPoolExecutor(4) as ex: R = {r["id"]: r for r in ex.map(one, [q for q in every if os.path.exists(os.path.join(A, q["file"]))])}
    keep = ("rpm", "blend_rpm", "blend_throttle", "kind", "loop", "sync_s", "distance_m", "ref_speed_mps", "rt60_s", "lining", "closest_m")
    out = {i: dict(file=os.path.join(A, lin[i]["file"]), lufs=r["lufs"], seconds=r["s"], **{k: lin[i][k] for k in keep if lin[i].get(k) is not None}) for i, r in R.items()}
    os.makedirs(os.path.join(ROOT, "cache", "venue", "build"), exist_ok=True); json.dump(out, open(os.path.join(ROOT, "cache", "venue", "build", "sounds.json"), "w"))
    print(f"{len(R)} sounds; clipped samples {sum(r['clip'] for r in R.values())}; highest true peak {max(r['peak'] for r in R.values())} dBTP; largest DC {max(r['dc'] for r in R.values())}")
    loops = [r for r in R.values() if "seam" in r]
    print("loops", len(loops), "| junction step rarer than 99 % of the loop's own steps:", [f"{r['id']} {r['seam']}" for r in loops if r["seam"] > 99], "| level step at the junction over 3 dB:", [f"{r['id']} {r['seam_db']}" for r in loops if r["seam_db"] > 3])
    print("one narrow tone holds over 40 % of the energy (likely electronic):", [f"{r['id']} {r['tonal']}" for r in sorted(R.values(), key=lambda r: -r["tonal"]) if r["tonal"] > .4])
    print("more than half the energy under 200 Hz (thin on laptop speakers):", [r["id"] for r in R.values() if r["sub200"] > -3])
    print("under 100 ms swing in a loop (steady as a machine) or over .5 (a repeat is easy to notice):", [f"{r['id']} {r['swing']}" for r in loops if r["swing"] > .5])
    b = [r for r in R.values() if r["id"].startswith("place_")]; print("place beds:", [f"{r['id'][6:]} {r['lufs']} LUFS centre {r['centre']} Hz" for r in b])
    if "-v" in sys.argv:
        for r in R.values(): print(r)
