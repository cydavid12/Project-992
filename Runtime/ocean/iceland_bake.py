"""Runs the Iceland shore model and stores its state at given times: python3 Runtime/ocean/iceland_bake.py NAME SPIN t0 [t1 step]
SPIN 0 resumes the stored solver. Times are seconds of the 60 s lap. Results: cache/ocean/NAME_<ms>.npz."""
import math, os, sys, time
import numpy as np
from scipy import ndimage as ND
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); CACHE = os.path.join(ROOT, "cache", "ocean"); sys.path.insert(0, os.path.join(ROOT, "World"))
import water_ocean as O, water_ocean_shore as S

PAD = 50


def bed():
    """The scene's own beach and rocks above -0.5 m; below that an equilibrium profile with a sand bar and rip gaps, and the sea stacks as solid towers."""
    q = np.load(os.path.join(CACHE, "iceland_bed.npz")); dx, ang = float(q["dx"]), float(q["angle"]); X = np.array([math.cos(ang), math.sin(ang)]); Y = np.array([-X[1], X[0]]); o = q["origin"] - X * PAD * dx; z = np.pad(q["z"], ((0, 0), (PAD, 0)), mode="edge"); ny, nx = z.shape
    land = z > 0; lab, n = ND.label(np.concatenate([land] * 3)); main = np.zeros_like(lab, bool); keep = set(np.unique(lab[:, -1])) - {0}; main = np.isin(lab, list(keep)); e = ND.distance_transform_edt(~main)[ny:2 * ny] * dx
    e = ND.gaussian_filter(e, (14, 2), mode=("wrap", "nearest")); y = (np.arange(ny) + .5) / ny * 2 * math.pi; vary = (.55 * np.sin(4 * y + 1) + .45 * np.sin(7 * y + 2.2) + .3 * np.sin(11 * y))[:, None]
    deep = S.beach_profile(e, vary=vary, bar=1.3); zb = np.where(z > -.5, np.maximum(z, deep), deep); zb = np.where((z > -.5) & (e < 30), .5 * z + .5 * ND.gaussian_filter(zb, .8, mode=("wrap", "nearest")), zb)
    gx, gy = (np.arange(nx) + .5) * dx, (np.arange(ny) + .5) * dx
    for sx, sy, h, r, el, turn in q["stacks"]:
        p = np.array([sx, sy]) - o; u, v = p @ X, (p @ Y) % (ny * dx); a, b = np.meshgrid(gx - u, (gy - v + ny * dx / 2) % (ny * dx) - ny * dx / 2); wx, wy = a * X[0] + b * Y[0], a * X[1] + b * Y[1]; c, s = math.cos(turn), math.sin(turn); lx, ly = (c * wx + s * wy) / el, -s * wx + c * wy
        zb = np.maximum(zb, np.minimum(6 - 1.5 * (np.hypot(lx, ly) - r * .95), 9))
    return zb, dx, o, ang, q["step"]


def sea(ny, dx, ang, depth, seed=6, **k):
    return O.Sea(8.5, math.atan2(2.59, -6.51), 350e3, depth, [dict(hs=2.1, tp=11.5, to=ang + .12, spread=12)], seed=seed, lap=ny * dx, axis=ang + math.pi / 2, **k)


def make(half=False):
    zb, dx, o, ang, step = bed(); d0 = float(-np.median(zb[:, :45])); s = sea(zb.shape[0], dx, ang, d0)
    if half:                                                          # rows are even in number; an odd last column is dropped
        z = zb[:, :zb.shape[1] // 2 * 2]; return S.Shore(.25 * (z[::2, ::2] + z[1::2, ::2] + z[::2, 1::2] + z[1::2, 1::2]), 2 * dx, s, o, ang, True), s
    return S.Shore(zb[:, :zb.shape[1] // 2 * 2], dx, s, o, ang, True), s


if __name__ == "__main__":
    name, spin, t0 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]); t1, st = (float(sys.argv[4]), float(sys.argv[5])) if len(sys.argv) > 5 else (t0 + .001, 1.0); sh, s = make(); w = time.time(); print("d0 %.2f dt %.4f grid %s Hs %.2f" % (sh.d0, sh.dt, sh.zb.shape, s.hs()), flush=True)
    sh.spray = S.Spray(sh, (-6.51, 2.59))
    def save(q):
        k = q.state(); np.savez(os.path.join(CACHE, "%s_%06d.npz" % (name, round(1000 * q.t / 10) * 10)), zb=q.zb, sp=q.spray.p, sr=q.spray.r, **{a: (b.astype("f2") if a in ("F", "D", "u", "v", "B") else b) for a, b in k.items()}); print("t %.2f  %.0f s  max z %.2f  speed %.1f  wet %.3f" % (q.t, time.time() - w, (q.h + q.zb)[q.h > .1].max(), np.abs(q.u).max(), (q.h > .003).mean()), flush=True)
    ck = os.path.join(CACHE, name + "_solver.pkl"); import pickle
    if spin <= 0 and os.path.exists(ck):                              # SPIN 0: go on from the last stored solver
        sh.__dict__.update(pickle.load(open(ck, "rb"))); print("resumed at %.2f" % sh.t, flush=True)
    if not getattr(sh, 'spray', None): sh.spray = S.Spray(sh, (-6.51, 2.59))
    if spin > 25:                                                      # most of the spin-up on the 2 m grid, the last 15 s on the fine one
        co, _ = make(True); co.sea = s; co.run(t0 - 15, t0 - 15, spin=spin - 15); sh.refine(co); print("coarse to %.1f in %.0f s" % (co.t, time.time() - w), flush=True)
    sh.run(t0, t1, spin=spin, each=save, every=st); pickle.dump({k: v for k, v in sh.__dict__.items() if k != "sea"}, open(ck, "wb")); print("stored", flush=True)
