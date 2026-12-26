#!/usr/bin/env python3
"""Numbers for the recordings of listen.gd: loudness (ITU-R BS.1770), true peak, loudest 0.4 s, colour. Not a listener.   listen.py <folder>"""
import glob, os, sys
import numpy as np
from scipy import ndimage, signal
from scipy.io import wavfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import sounds


def clicks(x, sr=48000, limit=3.0):
    """Sample jumps, the mark of a stream cut, swapped or looped badly: a step from one sample to the next, `limit` times larger than any other step in the 2 ms before and after.
    Grit under a tyre and the pulses of an exhaust rise over several samples and pass. Returns [(second, times)]."""
    out = {}
    for c in x.T:
        d = np.abs(np.diff(c)); m = ndimage.maximum_filter1d(d, 97)
        before, after = np.r_[np.zeros(51), m[:-51]], np.r_[m[51:], np.zeros(51)]              # the largest step 3 to 99 samples away on each side
        q = d / (np.maximum(before, after) + 2e-5)
        for i in np.flatnonzero(q > limit): out[int(i / sr * 100)] = max(out.get(int(i / sr * 100), 0), float(q[i]))
    return [(k / 100, round(v, 1)) for k, v in sorted(out.items())]


def step_test(x, sr=48000):
    """Does the search find a jump put in on purpose? Smallest step (share of full scale) that it reports in this recording, in the middle."""
    for size in (.002, .005, .01, .02, .05):
        y = x.copy(); i = len(y) // 2 + 777; y[i:] += size
        if any(abs(t - i / sr) < .011 for t, _ in clicks(y, sr)): return size
    return None


if len(sys.argv) < 2: sys.exit(__doc__)
print(f"{'situation':20s} {'LUFS':>6s} {'max':>6s} {'range':>6s} {'peak':>6s} {'centre':>7s} {'<200':>6s} {'2-8k':>6s} {'jumps':>5s} {'finds':>6s}   (LUFS, loudest 0.4 s, 95th minus 10th percentile, dBTP, Hz, share dB, sample jumps found, smallest jump the search would find)")
for f in sorted(glob.glob(os.path.join(sys.argv[1], "*.wav"))):
    sr, x = wavfile.read(f); x = x.astype(float) / 32768
    if sr != 48000: x = signal.resample_poly(x, 48000, sr, axis=0) if 48000 % sr == 0 else signal.resample(x, int(len(x) * 48000 / sr), axis=0)
    n = 19200; short = [sounds.loudness(x[i:i + n + 4801]) for i in range(0, len(x) - n - 4801, 4800)]
    p, q = signal.welch(x.mean(1), 48000, nperseg=8192); q = q + 1e-20; s = lambda a, b: 10 * np.log10(q[(p >= a) & (p < b)].sum() / q.sum())
    print(f"{os.path.basename(f)[:-4]:20s} {sounds.loudness(x):6.1f} {max(short):6.1f} {np.percentile(short, 95) - np.percentile(short, 10):6.1f} {20 * np.log10(np.abs(signal.resample_poly(x, 4, 1, axis=0)).max() + 1e-9):6.1f} {int((p * q).sum() / q.sum()):7d} {s(20, 200):6.1f} {s(2000, 8000):6.1f} {len(c := clicks(x)):5d} {str(step_test(x)):>6s}  {c[:6] if c else str()}")
