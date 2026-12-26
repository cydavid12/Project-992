"""Wynwood, km 17 to 19.5: low buildings beside the lane become blank stucco warehouses so a mural has a wall.

A punched window grid leaves only a spandrel. The paint is not allowed to cross a window, so those houses
would never take a picture. Taller buildings, and everything off this stretch, keep the city rules.
"""
import importlib.util
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
_M = _B = None

STYLES = {
    # tiny windows are skipped by the grid (width under 0.25 m), so the wall stays one plaster quad
    "warehouse": dict(fh=3.3, gh=3.8, bay=8.0, w=0.15, h=0.3, sill=1.0, par=0.45, frame="slider", shops=False,
                      mat="wall", age=(0.4, 0.95), fam="masonry",
                      wall=["d9d4c8", "cfc8b8", "e4d5c4", "c8c2b4", "ddd6c8"]),
}


def beach():
    """South Beach, km 0 to 3.5 (beach.py). Its styles are entries of ours, so the module is loaded once, here."""
    global _B
    if _B is None:
        spec = importlib.util.spec_from_file_location("p992_beach", os.path.join(HERE, "beach.py"))
        _B = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_B)
        STYLES.update(_B.STYLES)
    return _B


def faces(city, h, w):
    beach().faces(city, h, w)


def finish(city, h):
    beach().finish(city, h)


def roof(city, m, h, deck, lod):
    beach().roof(city, m, h, deck, lod)


def murals():
    global _M
    if _M is None:
        p = os.path.normpath(os.path.join(HERE, "..", "..", "facades", "murals.py"))
        spec = importlib.util.spec_from_file_location("p992_murals", p)
        _M = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_M)
    return _M


def classify(city, h):
    q = beach().classify(city, h)
    if q:
        return q
    if h.kind in ("roof", "shelter", "carport") or getattr(h, "z_min", None):
        return None
    if not (3.2 < h.H < 14):
        return None
    c = np.asarray(h.poly.exterior.coords)[:-1, :2]
    # the lane between those kilometres sits in this box; anything else is not Wynwood
    if c[:, 0].min() > -3000 or c[:, 0].max() < -4300 or c[:, 1].min() > 4100 or c[:, 1].max() < 1500:
        return None
    pts, _km = murals().route()
    samples = np.vstack([c, (c + np.roll(c, -1, 0)) * 0.5])
    d = np.hypot(samples[:, None, 0] - pts[None, :, 0], samples[:, None, 1] - pts[None, :, 1]).min()
    if d > 30:
        return None
    return "masonry", "warehouse"


def _quad(m, w, rect, uv, wc, c0, proud):
    u0, v0, u1, v1 = rect
    au, vt, au1, vb = uv
    # image v = 0 is the top, so the foot of the wall takes the larger v
    uvs = np.array([[[au, vb], [au1, vb], [au1, vt], [au, vt]]], float)
    uv2 = np.array([[[u0, v0], [u1, v0], [u1, v1], [u0, v1]]], float)
    m.quads("mural", w.rect(u0, u1, v0, v1, proud), uv=uvs, uv2=uv2, col=wc, c0=c0)


def dress(city, m, h, w, rows, lod, rk, wc, top):
    beach().dress(city, m, h, w, rows, lod, rk, wc, top)
    if lod > 2 or getattr(h, "z_min", None):
        return
    hit = murals().plan_for(city).get((h.id, int(w.k)))
    if not hit:
        return
    if hit.get("mural") and hit.get("uv"):
        _quad(m, w, hit["rect"], hit["uv"], wc, (h.seed * 97, h.base, top, float(hit["night"])), 0.012)
    if lod > 0:
        return
    for s in hit["small"]:
        # negative night is the cutout flag in the shader; the wash is the magnitude
        nit = -max(abs(float(s["night"])), 0.02)
        _quad(m, w, s["rect"], s["uv"], wc, (h.seed * 97, h.base, top, nit), 0.028)
