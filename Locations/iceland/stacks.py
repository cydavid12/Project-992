"""Sea stacks: remnants of the headland, each with several broken summits, jointed faces, ledges, an undercut foot and turf where birds nest."""
import numpy as np

import terrain as T
from terrain_core import facets, fbm, smooth

#        station, metres right, height, half width, elongation, turn, summits (offset, height share, sharpness)
STACKS = [(760, 330, 50, 22, 1.45, .5, ((-.28, 1.0, 1.7), (.34, .70, 1.5), (.02, .74, 1.2))), (812, 388, 36, 15, 1.2, 1.3, ((0, 1.0, 1.4), (.45, .52, 1.6))),
          (690, 440, 19, 13, 1.7, .2, ((-.2, 1.0, 1.5), (.4, .66, 1.3))), (1010, 300, 27, 16, 1.3, 2.1, ((.1, 1.0, 1.3), (-.42, .62, 1.6)))]


def stack(c, h, r, el, turn, tops, seed, n=150):
    g = np.linspace(-1.5, 1.5, n); X, Y = np.meshgrid(g, g, indexing="ij"); x, y = X * r * el, Y * r; rr = np.hypot(X, Y) * (1 + .22 * fbm(x / 13 + seed, y / 13, 3, seed=seed)) + .05 * facets(x / 4.5, y / 4.5, seed + 1, .9)
    z = np.zeros(X.shape)
    for i, (o, k, p) in enumerate(tops):                       # steep-sided summits; the exponent sets how blunt
        q = np.hypot((X - o) / .62, Y / .85) * (1 + .25 * fbm(x / 9 + 5 * i, y / 9, 3, seed=seed + 3 + i)); z = np.maximum(z, k * np.clip(1 - np.clip(q, 0, 1.4) ** (2.4 * p), 0, 1) ** .55)
    body = smooth(1.06, .80, rr); z = h * np.maximum(z * smooth(1.10, .74, rr), .16 * body); led = 5.5; f = z / led + .35 * fbm(x / 12, y / 12, 2, seed=seed + 7); z = .55 * z + .45 * led * (np.floor(f) + smooth(.25, .8, f - np.floor(f)))
    z = z + body * (1.7 * facets(x / 3.2, y / 3.2, seed + 8, .9) + 1.5 * fbm(x / 5, y / 5, 4, seed=seed + 9)) - 5 * smooth(1.0, 1.25, rr) - 1.0
    i, j = np.meshgrid(np.arange(n - 1), np.arange(n - 1), indexing="ij"); q = (i * n + j).ravel(); F = np.c_[q, q + n, q + n + 1, q + 1]; F = F[z.ravel()[F].max(1) > -2.5]; ca, sa = np.cos(turn), np.sin(turn)
    e = np.hypot(*np.gradient(z, g[1] * r - g[0] * r)); top = smooth(1.4, .5, e) * smooth(.35 * h, .6 * h, z); V = np.c_[(c[0] + ca * x - sa * y).ravel(), (c[1] + sa * x + ca * y).ravel(), z.ravel()]
    return T.MeshData(V, [F], dict(rock=(1 - top).ravel(), grass=(.5 * top).ravel(), moss=(.5 * top).ravel(), wet=smooth(5, 1, z).ravel() * .5))


def build(col, at):
    return T.merge([stack(at(s, u)[0], h, r, el, t, p, 60 + 11 * i) for i, (s, u, h, r, el, t, p) in enumerate(STACKS)]).build(col, "P992_Ice_Stacks", T.material("lava"), sharp_deg=40)
