#!/usr/bin/env python3
"""Median sRGB of a patch of a reference picture: colour.py <place> "<start of note>" x0,y0,x1,y1 [more boxes]   (0..1, from top left)
Camera values as photographed (exposure and white balance included): compare RATIOS between patches of one picture, not absolute albedo."""
import csv, pathlib, sys; from PIL import Image; import numpy as np
H = pathlib.Path(__file__).resolve().parent
def med(place, note, box):
    r = next(r for r in csv.DictReader(open(H/"refs_manifest.csv", encoding="utf-8")) if r["place"] == place and r["note"].startswith(note))
    a = np.asarray(Image.open(H.parents[1]/"cache/refs"/place/r["file"]).convert("RGB")); h, w = a.shape[:2]; x0, y0, x1, y1 = box
    p = a[int(y0*h):int(y1*h), int(x0*w):int(x1*w)].reshape(-1, 3); return np.median(p, 0).astype(int), p.std(0).mean()
if __name__ == "__main__":
    for b in sys.argv[3:]:
        m, s = med(sys.argv[1], sys.argv[2], tuple(map(float, b.split(",")))); print(sys.argv[2][:28].ljust(28), b, "#%02x%02x%02x" % tuple(m), "spread %.0f" % s)
