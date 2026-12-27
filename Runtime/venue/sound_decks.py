#!/usr/bin/env python3
"""Where the set drive of Miami passes under a bridge deck (echo, shelter from rain) and where it runs on one (joints under the tyres).
Everything from the laser-measured decks of Runtime/worldgen/districts/miami_measured.json; writes Runtime/venue/godot/sound_decks_miami.json.
    python3 Runtime/venue/sound_decks.py
Line points are [x, y, z] in the app's world metres (x east, y up, z south). Decks missing in the scan stay silent: elevated railways and the
Julia Tuttle bridges over open water."""
import json, os
import numpy as np
from scipy.spatial import cKDTree
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
P = np.array(json.load(open(f"{ROOT}/Runtime/director/paths/miami.json"))["line"], float)
B = json.load(open(f"{ROOT}/Runtime/worldgen/districts/miami_measured.json"))["bridges"]
T = cKDTree(P[:, [0, 2]]); over, on = [], []


def dense(L):
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(L[:, [0, 2]], axis=0).T))]; q = np.arange(0, s[-1] + .5, 1.0)
    return np.stack([np.interp(q, s, L[:, k]) for k in range(3)], 1)


for b in B:
    if len(b.get("line") or []) < 2: continue
    L = np.array(b["line"], float); L = np.stack([L[:, 0], L[:, 2], -L[:, 1]], 1); half = max(float(b.get("clear_width") or 9.0) / 2 + .6, 4.0); D = dense(L)
    d, i = T.query(D[:, [0, 2]]); near = d < half; gap = D[:, 1] - P[i, 1]
    up = near & (gap > 3.5); level = (d < 5.0) & (np.abs(gap) < 1.2)
    if up.any():
        k = np.flatnonzero(up); c = D[k].mean(0); keep = np.hypot(*(L[:, [0, 2]] - c[[0, 2]]).T) < 60; keep |= np.r_[keep[1:], False] | np.r_[False, keep[:-1]]
        over.append(dict(way=b["ways"][0], km=round(float(i[k].mean()) * 5 / 1000, 2), clear=round(float(gap[k].mean()), 1), half=round(half, 1), line=np.round(L[keep], 1).tolist()))
    if level.sum() > 12:
        k = np.flatnonzero(level); on.append(dict(way=b["ways"][0], km=round(float(i[k].min()) * 5 / 1000, 2), metres=int(level.sum()), half=round(half, 1), span=b.get("pier"), line=np.round(L[::2] if len(L) > 6 else L, 1).tolist()))
over.sort(key=lambda q: q["km"]); on.sort(key=lambda q: q["km"])
json.dump(dict(schema="p992.sound-decks/1", credit="USGS 3DEP (Miami-Dade 2024), NOAA topobathymetric lidar 2019; US public domain", over=over, on=on), open(f"{ROOT}/Runtime/venue/godot/sound_decks_miami.json", "w"), separators=(",", ":"))
for n, q in (("over", over), ("on", on)): print(n, len(q), [(r["km"], r.get("clear", r.get("metres")), r["half"]) for r in q])
