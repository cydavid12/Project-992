"""Counts sudden changes in a film of flash.gd: python3 Runtime/nature/godot/tools/flash_measure.py <film folder> [curve.jpg] [other film folder: drawn as "before"]
The picture is cut into 24 x 14 blocks. While one drives, a block changes from picture to picture by an amount that itself changes slowly. A SUDDEN change is a block whose change is more than 2.5 times the median of the
nine pictures around it and at least 0.02 of full brightness above it: something appeared, vanished or jumped. One switched plant gives one event for each block it covers. Thrown pixels come from the engine's movement vectors."""
import json, os, sys
import cv2, numpy as np
from scipy.ndimage import median_filter
BX, BY = 24, 14
def film(d):
    out = {}
    for r in json.load(open(d + "/manifest.json"))["runs"]:
        sp, F = "%d" % r["speed"], []
        for i in range(len(r["thrown"])): F.append(cv2.cvtColor(cv2.imread(f"{d}/{sp}_{i:04d}.png"), cv2.COLOR_BGR2RGB).astype(np.float32) / 255)
        F = np.stack(F); D = np.abs(np.diff(F, axis=0)).mean(-1); n, h, w = D.shape; ys, xs = np.linspace(0, h, BY + 1).astype(int), np.linspace(0, w, BX + 1).astype(int)
        B = np.add.reduceat(np.add.reduceat(D, ys[:-1], 1), xs[:-1], 2) / (np.diff(ys)[:, None] * np.diff(xs)[None]); M = median_filter(B, (9, 1, 1), mode="nearest"); E = (B > 2.5 * M) & (B - M > .02)
        out[sp] = dict(events=E.sum((1, 2)), worst=(B - M).max((1, 2)), thrown=np.array(r["thrown"]), step=r["step"], ms=np.array(r["ms"][3:]), B=B, E=E)
        q = np.argsort(-(B - M).max((1, 2)))[:5]
        print(f"{d} {sp} m/s: {n + 1} pictures, {int(E.sum())} sudden block changes in {int((E.any((1, 2))).sum())} pictures, largest {float((B - M).max()):.3f}, at pictures {sorted(int(v) + 1 for v in q)}; thrown pixels mean {100 * np.mean(r['thrown']):.2f} %, worst {100 * np.max(r['thrown']):.1f} %, in {int((np.array(r['thrown']) > .002).sum())} pictures; script {np.median(r['ms'][3:]):.1f} ms, worst {np.max(r['ms'][3:]):.1f}")
    return out
def curve(path, films):
    im = np.full((900, 1500, 3), 250, np.uint8); speeds = list(films[0][1]); rows = [("sudden block changes per picture", "events", 1), ("largest jump of a block (share of full brightness)", "worst", 1), ("pixels with a false movement vector, %", "thrown", 100)]; ph = 270; pw = 1440 // len(speeds)
    for c, sp in enumerate(speeds):
        for r, (t, k, f) in enumerate(rows):
            x0, y0 = 40 + c * pw, 50 + r * (ph + 15); top = max(max(float((v[sp][k] * f).max()) for _, v in films if sp in v), 1e-3); cv2.rectangle(im, (x0, y0), (x0 + pw - 30, y0 + ph - 40), (200, 200, 200), 1); cv2.putText(im, f"{sp} m/s: {t}, top {top:.3g}", (x0 + 4, y0 - 6), 0, .5, (30, 30, 30), 1, cv2.LINE_AA)
            for j, (name, v) in enumerate(films):
                y = v[sp][k] * f; p = np.stack([x0 + np.arange(len(y)) / max(len(y) - 1, 1) * (pw - 30), y0 + ph - 41 - y / top * (ph - 44)], 1).astype(np.int32); cv2.polylines(im, [p], False, ((60, 60, 220), (60, 150, 40))[j], 1, cv2.LINE_AA); r == 0 and cv2.putText(im, name, (x0 + 8 + j * 90, y0 + 18), 0, .5, ((60, 60, 220), (60, 150, 40))[j], 1, cv2.LINE_AA)
    cv2.imwrite(path, im, [1, 88])
if __name__ == "__main__":
    a = sys.argv[1:]; new = film(a[0])
    if len(a) > 1: curve(a[1], ([("before", film(a[2]))] if len(a) > 2 else []) + [("after", new)])
