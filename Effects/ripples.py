"""Rain rings on standing water. A tiling slope map is recomputed from the drops of the last half second for every frame."""
import numpy as np
import bpy
from state import marshall_palmer, sample_diameters, terminal_velocity

TILE = 1.0           # m covered by the map
RES = {"draft": 384, "final": 768}
LIFE = 0.5           # s
MAX_RINGS = 220      # alive per tile; beyond this the surface is saturated and rings only average out
IMAGE = "P992_FX_RippleSlope"


def drops_per_second(rate, dmin=1.0):
    """Impacts per m^2 and second above dmin mm: concentration times fall speed."""
    if rate <= 0:
        return 0.0
    _, n = marshall_palmer(rate, dmin)
    d = sample_diameters(np.linspace(.02, .98, 64), rate, dmin)
    return n * float(terminal_velocity(d).mean())


def slope_map(state, frame, res):
    """(res, res, 2) surface slopes dh/dx, dh/dy."""
    out = np.zeros((res, res, 2), np.float32)
    per_frame = min(drops_per_second(state.precip) * TILE ** 2 / state.fps, MAX_RINGS / (LIFE * state.fps))
    px = TILE / res
    for fb in range(frame - int(LIFE * state.fps), frame + 1):
        r = np.random.default_rng([state.seed, 71, state.birth(fb)])
        n = r.poisson(per_frame) if per_frame > 0 else 0
        for cx, cy, da, ds in r.random((n, 4)):
            age = (frame - fb + da) / state.fps
            d = float(sample_diameters(ds, state.precip, 1.0))          # mm
            lam = .008 + .0035 * d                                      # wavelength m
            c = .31                                                     # group speed of 1..2 cm waves, m/s
            rad = c * age; sig = lam * (.75 + 2.2 * age)
            amp = min(.10 + .06 * d, .34) * np.exp(-age / .15) / np.sqrt(1 + rad / .025)
            if amp < .004:
                continue
            h = int((rad + 3 * sig) / px) + 2
            h = min(h, res // 2 - 1)
            i0, j0 = int(cx * res), int(cy * res)
            ax = np.arange(-h, h + 1)
            X, Y = np.meshgrid(ax * px, ax * px)
            R = np.sqrt(X * X + Y * Y) + 1e-6
            s = amp * np.exp(-((R - rad) / sig) ** 2) * np.sin(2 * np.pi * (R - rad) / lam)
            I, J = (i0 + ax) % res, (j0 + ax) % res
            out[np.ix_(J, I)] += np.stack([s * X / R, s * Y / R], -1).astype(np.float32)
    return np.clip(out, -.7, .7)


def update(state, frame, quality="draft"):
    res = RES[quality]
    im = bpy.data.images.get(IMAGE)
    if im is None or im.size[0] != res:
        if im:
            im.scale(res, res)
        else:
            im = bpy.data.images.new(IMAGE, res, res, float_buffer=True, is_data=True)
    px = np.zeros((res, res, 4), np.float32); px[..., 3] = 1
    if state.precip > 0 and state.on("ripples"):
        px[..., :2] = slope_map(state, frame, res)
    im.pixels.foreach_set(px.ravel()); im.update()
    return im
