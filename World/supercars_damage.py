"""Crash damage for the supercars (numpy only): one crumpled corner on a copy of the car's body mesh.
hit(parts, meta, corner) -> (body mesh, scuff 0..1 per vertex). corner: FL FR RL RR."""
import numpy as np
import supercars_geo as G
from supercars_geo import Mesh, mid, unit

CORNERS = ("FL", "FR", "RL", "RR")


def _vn(V, F):
    g = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    N = np.zeros_like(V)
    for k in range(3):
        np.add.at(N, F[:, k], g)
    return unit(N)


def _folds(V, seed, n=6, lo=.10, hi=.30):
    """Sum of sharp-ridged sheets, about -1..1: metal folds instead of rippling."""
    g = np.random.RandomState(seed)
    out = 0.
    for _ in range(n):
        k = g.normal(size=3) * [1, 1, .6]
        k /= np.linalg.norm(k)
        lam = g.uniform(lo, hi)
        out = out + (np.abs(((V @ k) / lam + g.uniform()) % 1 - .5) * 4 - 1) * lam / hi
    return out / n * 1.8


def push(V, meta, corner, depth=.40, seed=5):
    """(displacement, hurt 0..1) of points for a hit on one corner."""
    sx, front = (1 if corner[1] == "R" else -1), corner[0] == "F"
    half = meta["half"]
    c = np.array([sx * half * .86, (meta["nose"] - .10) if front else (meta["tail"] + .08), .50])
    d = unit(np.array([-sx * .55, -1. if front else 1., -.05]))
    r = np.linalg.norm((V - c) / [.62, .80, .62], axis=1)
    f = np.clip(1 - r, 0, 1)
    f = f * f * (3 - 2 * f)
    fold = _folds(V, seed)
    D = d * (depth * f)[:, None]
    hurt = np.clip(f * 2.2, 0, 1)
    D = D + unit(np.array([sx * .5, .4 if front else -.4, .75])) * (fold * hurt * (1 - .35 * f) * .055)[:, None]
    # the lid above the hit bows upward, the lower edge tears down
    D[:, 2] += .085 * np.clip(f * (1 - f) * 4, 0, 1) * G.smoothstep(.45, .80, V[:, 2]) - .060 * f * G.smoothstep(.36, .12, V[:, 2])
    return D, hurt


def hit(parts, meta, corner="FR", depth=.40, seed=5):
    b = parts["body"].copy()
    b.M = b.M.copy()
    side, front = (1 if corner[1] == "R" else -1), corner[0] == "F"
    D, hurt = push(b.V, meta, corner, depth, seed)
    glass = np.isin(b.M, [mid("Glass"), mid("GlassFrit")])
    lock = np.zeros(len(b.V), bool)
    lock[b.F[glass]] = True
    D[lock] *= .25
    old = _vn(b.V, b.F)
    b.V = b.V + D
    b.N = unit(b.N + (_vn(b.V, b.F) - old) * np.clip(hurt * 3, 0, 1)[:, None])
    if not front and meta.get("plate"):         # the number plate is torn off
        px, pz = meta["plate"]
        q = parts["body"].V[b.F].mean(1)
        gone = (np.abs(q[:, 0] - px) < .285) & (np.abs(q[:, 2] - pz) < .075) & np.isin(b.M, [mid("Plate"), mid("TrimBlack")])
        b.F, b.M = b.F[~gone], b.M[~gone]
    c = b.V[b.F].mean(1)
    fh = hurt[b.F].mean(1)
    near = (np.sign(c[:, 0]) == side) & (fh > .05)
    dead = np.isin(b.M, [mid(k) for k in ("HeadEmit", "DRLEmit", "TailLens", "BrakeEmit")]) & near
    b.M[dead] = mid("LensCracked")
    lens = (b.M == mid("LampLens")) & near
    g = np.random.RandomState(seed)
    pts = g.normal(size=(26, 3)) * [.20, .22, .10] + (c[lens].mean(0) if lens.any() else 0)
    if lens.any():
        cell = ((c[lens][:, None] - pts[None]) ** 2).sum(2).argmin(1)
        gone = np.zeros(len(b.F), bool)
        gone[np.where(lens)[0][np.isin(cell, np.arange(9))]] = True
        b.M[lens] = mid("LensCracked")
        b.F, b.M = b.F[~gone], b.M[~gone]
    ridge = np.clip(_folds(parts["body"].V, seed) * .9 + .25, 0, 1)            # paint goes first on the ridges
    scuff = np.clip(hurt * (.30 + .62 * ridge), 0, 1)
    # long scrape along the flank behind the hit
    y0, y1 = (1.0, meta["nose"]) if front else (meta["tail"], 1.4)
    fl = (np.sign(b.V[:, 0]) == side) * G.smoothstep(.70 * meta["half"], .86 * meta["half"], np.abs(b.V[:, 0]))
    u = (b.V[:, 1] - y0) / (y1 - y0)
    scuff = np.maximum(scuff, .62 * fl * G.smoothstep(0., .35, u if front else 1 - u) * G.smoothstep(.34, .42, b.V[:, 2]) * G.smoothstep(.66, .56, b.V[:, 2]))
    # torn bumper skin: one end still held near the middle, the other on the road
    n, w = 26, 7
    t = np.linspace(0, 1, n)[:, None]
    v = np.linspace(-.5, .5, w)[None]
    yb = (meta["nose"] - .02) if front else (meta["tail"] - .015)
    s = 1. if front else -1.
    x = side * (.42 + .56 * t) + 0 * v
    y = yb - s * (.05 + .42 * t ** 2.4) + s * (.10 * np.sin(np.pi * t) + .05 * v * t)
    z = .200 - .165 * t ** 1.2 + .060 * v * (1 - .4 * t) + .022 * np.sin(7 * t + 1)
    z = np.maximum(z, .012)
    P = np.stack([x, y, z + 0 * v], -1)
    P += (_folds(P.reshape(-1, 3), seed + 3, lo=.12, hi=.4) * .010).reshape(n, w)[..., None] * np.array([.3, 1., .4])
    a = G.grid(P, "Paint", orient=False)
    a.N *= np.sign((a.N[:, 1] * s).sum())
    a.fix_winding()
    back = a.copy()
    back.V = back.V - a.N * .004
    back.N = -back.N
    back.F = back.F[:, ::-1].copy()
    back.setmat("TrimBlack")
    k = len(b.V)
    b.add(a, back)
    scuff = np.concatenate([scuff, .35 + .5 * np.clip(_folds(a.V, 9, lo=.05, hi=.15), 0, 1), np.zeros(len(back.V))])
    return b, scuff
