#!/usr/bin/env python3
"""Numbers for the recordings of listen.gd: loudness (ITU-R BS.1770), true peak, loudest 0.4 s, colour. Not a listener.   listen.py <folder>"""
import glob, os, sys
import numpy as np
from scipy import signal
from scipy.io import wavfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import sounds
print(f"{'situation':20s} {'LUFS':>6s} {'max':>6s} {'range':>6s} {'peak':>6s} {'centre':>7s} {'<200':>6s} {'2-8k':>6s}   (LUFS, loudest 0.4 s, 95th minus 10th percentile, dBTP, Hz, share dB)")
for f in sorted(glob.glob(os.path.join(sys.argv[1], "*.wav"))):
    sr, x = wavfile.read(f); x = x.astype(float) / 32768
    if sr != 48000: x = signal.resample_poly(x, 48000, sr, axis=0) if 48000 % sr == 0 else signal.resample(x, int(len(x) * 48000 / sr), axis=0)
    n = 19200; short = [sounds.loudness(x[i:i + n + 4801]) for i in range(0, len(x) - n - 4801, 4800)]
    p, q = signal.welch(x.mean(1), 48000, nperseg=8192); q = q + 1e-20; s = lambda a, b: 10 * np.log10(q[(p >= a) & (p < b)].sum() / q.sum())
    print(f"{os.path.basename(f)[:-4]:20s} {sounds.loudness(x):6.1f} {max(short):6.1f} {np.percentile(short, 95) - np.percentile(short, 10):6.1f} {20 * np.log10(np.abs(signal.resample_poly(x, 4, 1, axis=0)).max() + 1e-9):6.1f} {int((p * q).sum() / q.sum()):7d} {s(20, 200):6.1f} {s(2000, 8000):6.1f}")
