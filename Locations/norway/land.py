"""Shape of the Norway lap: rock wall and headland, inlet, village spit, sea bed, and the ranges across the fjord. numpy + World/terrain."""
import numpy as np
import layout as P
import terrain as T
from terrain_core import fbm, polyline_query, smooth


def lap_coords(surf, x, y):
    """(s, u) near the road; far from it the plain lap frame, so that bends do not fold the hills."""
    ax = T.loop_axis(surf, 2, 6)[:, :2]; n = int(surf.length / 6); ds = surf.length / n
    x, y = np.asarray(x, float).ravel(), np.asarray(y, float).ravel()
    d, _, _, i, t = polyline_query(x, y, ax)
    e = ax[i + 1] - ax[i]; side = np.sign(e[:, 1] * (x - ax[i, 0]) - e[:, 0] * (y - ax[i, 1]))
    s, u = (i + t - 2 * n) * ds, d * side
    st = np.asarray(surf.c.step[:2]); L = np.hypot(*st); o = np.asarray(surf.c.p[0][:2]); f = st / L
    a = (x - o[0]) * f[0] + (y - o[1]) * f[1]; b = (x - o[0]) * f[1] - (y - o[1]) * f[0]
    w = smooth(60, 260, d)
    return s * (1 - w) + a * w, u * (1 - w) + b * w


def near_field(surf, half=1500., cell=6.):
    y0, y1 = -1060., 1060.
    f = T.plain(size=(2 * half, y1 - y0), center=(-10., 0.), cell=cell, seed=1); X, Y = f.coords()
    s, u = lap_coords(surf, X, Y); s, u = s.reshape(X.shape), u.reshape(X.shape); q = np.mod(s, P.LAP)
    # noise that closes over the lap: the lap is wound on a circle
    R = P.LAP / 2 / np.pi; cx, cy = R * np.cos(q / R), R * np.sin(q / R)
    N = lambda wl, k, o=4, r=False: fbm(cx / wl + .37 * u / wl + 3.1 * k, cy / wl + .93 * u / wl, o, seed=40 + k, ridged=r)
    q0 = q; far = smooth(9, 70, np.abs(u)); q = np.mod(q + far * (26 * N(75, 8, 4) + 30 * N(190, 9, 3) - .16 * np.clip(np.abs(u) - 20, 0, 160) * np.where(q < 200, -1, 1) * (np.abs(q - 199) < 140)), P.LAP)
    left, inlet = P.shore(q); inlet = inlet * smooth(330, 130, u + 60 * N(120, 10, 3)); hz = P.height(q); w = -u
    ruf = N(60, 1); left = left + 9 * N(34, 2, 3) * smooth(25, 60, left)
    head = smooth(P.M0 - 6, P.M0 + 40, q) * smooth(P.M1 + 6, P.M1 - 40, q)
    spit = smooth(P.VIL[0] + 4, P.VIL[0] + 44, q) * smooth(P.VIL[1] - 2, P.VIL[1] - 42, q)
    # sea side
    rise = np.clip(left - w, 0, None)
    ground = np.minimum(hz + 1., 1.7 * rise) * (1 - spit) + spit * np.minimum(1.5 + .12 * rise * .3 + 1.1 * ruf, .5 * rise)
    hill = head * np.minimum(1.35 * rise, 58 + 26 * N(90, 3) + .35 * np.clip(u + 60, 0, 200))
    sea = -np.minimum(.42 * np.clip(w - left, 0, None), 34) - .2
    zl = np.where(w < left, np.maximum(ground, hill), sea)
    # land side: a wall, benches of snow, then the mountain
    back = 7.5 + 150 * inlet + 16 * smooth(-.1, .4, N(150, 4, 3)) + 7 * smooth(0, .35, N(45, 11, 3)) * (1 - inlet) * (1 - head)
    t = np.clip(u - back, 0, None); rid = N(420, 5, 5, True); m = 1 + .9 * N(330, 6, 3)
    lip = 26 + 34 * smooth(-.25, .35, N(110, 12, 3)); wall = 1.5 * np.minimum(t, lip) + (.42 + .5 * smooth(-.2, .3, N(80, 13, 3))) * np.clip(t - lip, 0, 90) * m + .98 * np.clip(t - 124, 0, 420) * (.7 + .75 * rid) * m
    crest = 430 + 260 * N(480, 7, 3); wall = crest * (1 - np.exp(-np.clip(wall, 0, None) / crest)) * 1.25
    zr = hz + wall
    zr = np.where(u < back, np.where(inlet > .02, hz * (1 - inlet) - 5.5 * inlet + .10 * np.clip(u - 70, 0, 90) * inlet, hz), zr)
    zr = np.maximum(zr, head * (56 + 24 * N(90, 3) + .35 * np.clip(u + 60, 0, 200)) * smooth(-90, -20, u))
    k = smooth(-3, 3, u); f.z = zl * (1 - k) + zr * k
    f.z = np.where(inlet > .3, np.minimum(f.z, -4.5 * smooth(.3, .8, inlet) + 60 * (1 - smooth(.3, .8, inlet)) + np.where(u > 70, 1e3, 0)), f.z)
    return f


def far_field(surf):
    """Alpine islands across the water, and the main range on the land side."""
    f = T.mountains(size=(24000, 24000), center=(-1500, 1500), relief=1750, base=-60, axis=T.loop_axis(surf, 9, 120), axis_width=600, glacial=.25, cell=62, seed=11)
    X, Y = f.coords(); n = fbm(X / 2600, Y / 2600, 4, seed=71); X = X + 700 * n; b = X + 20
    sea = smooth(2300, 1250, -b) * smooth(500, -200, b)                     # open fjord beside the road, about 2 km wide
    gap = smooth(700, 0, np.abs(np.arctan2(-b, np.maximum(Y, 1.)) - .16) * np.hypot(X, Y) / 1.3) * smooth(1800, 3500, Y)   # the fjord's mouth, ahead to the left
    behind = smooth(-1500, -3500, Y) * smooth(-200, -1500, b)
    m = np.clip(np.maximum(np.maximum(sea, .97 * gap), behind), 0, 1)
    X, Y = f.coords(); hi = smooth(60, 500, f.z)                             # sharp glacial ridges: horns, not domes
    f.z = f.z * 1.05 + hi * (520 * fbm(X / 1500, Y / 1500, 4, .55, seed=72, ridged=True) + 260 * fbm(X / 520, Y / 520, 2, .55, seed=73, ridged=True) - 60)
    f.z = f.z * (1 - m) - 45 * m
    return f


def carve(land, surf, cut_deg=74, reach=45.):
    """carve_surface, but the bridge lowers the land only within `reach` m of the deck (by station alone it cuts a trench through the hills)."""
    land.carve_surface(surf, cut_deg=cut_deg, fill_deg=58); r = land.roads[-1]; ask = r.query

    def query(x, y):
        q = list(ask(x, y)); q[5] = q[5] & (q[0] < reach)
        q[0] = np.where(q[4], np.maximum(q[0], .59), q[0])              # the hill above the tunnel is hill, not road: snow lies there
        return tuple(q)
    r.query = query
    return land
