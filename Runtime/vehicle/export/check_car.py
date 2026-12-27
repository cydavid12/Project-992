"""Has the exported Porsche cracks, holes or wrong normals? python3 check_car.py [DIR with car_L*.glb]     no engine, no picture, a minute; ends with 1 when something is wrong
Level 0 is the measure. A picture of rays (one per PIXEL millimetres at the car) from the eyes each level is made for meets level 0 and the level; counted, as a share of the car's outline, is
  hole: the level's face is missing, turns its back or lies more than 3 cm deeper than level 0's, over a patch of at least three rays each way (thin rods and the rims of the outline do not count);
  turned: paint or carbon whose shading leans more than 12 degrees (level 2: 25) away from level 0's;
and, without rays, crack: open edges with somebody else's corner in the middle of them, up to 1 mm away and not on them: light falls through there at every bend."""
import os, sys
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
from zebra import glb, world
from cull import G, init
PIXEL = .007
EYES = {1: dict(chase=(0, 1.75, 6.6), right=(3.2, 1.7, 6.0), left=(-3.2, 1.7, 6.0), high=(0, 3.0, 6.2)), 2: dict(back=(0, 1.5, 7), right=(7.2, 1.15, .2), left=(-7.2, 1.15, .2), front=(2.6, 1.05, -5.2), nose=(0, 1., -6.6), above=(2, 6, -2))}
LIMIT = {1: dict(hole=.0025, turned=.002, crack=40), 2: dict(hole=.01, turned=.04, crack=60)}          # level 1: 0.2 % are a strip inside the front arch that only a swing wider than the app's shows


def load(p, glass=False):
    """Every opaque triangle of the car on its wheels: corners, normals, class (0 plain, 1 paint, 2 carbon; 9 a pane or a lamp cover, what stands behind it is not judged)."""
    j, acc = glb(p); W = world(j); A, N, K = [], [], []
    for i, n in enumerate(j["nodes"]):
        for q in j["meshes"][n["mesh"]]["primitives"] if "mesh" in n else []:
            c = j["materials"][q["material"]]["name"].split("|")[0]
            if c in ("glass", "lamp") and not glass:
                continue
            m = W[i]; F = acc(q["indices"]).reshape(-1, 3).astype(int); v = acc(q["attributes"]["POSITION"]).astype(float) @ m[:3, :3].T + m[:3, 3]; k = acc(q["attributes"]["NORMAL"]).astype(float) @ m[:3, :3].T
            A.append(v[F]); N.append(k[F]); K.append(np.full(len(F), dict(paint=1, carbon=2, glass=9, lamp=9).get(c, 0)))
    return np.concatenate(A), np.concatenate(N), np.concatenate(K)


def shot(A, N, K, eye):
    eye = np.array(eye, float); at = np.array([0, .6, 0.]); L = np.linalg.norm(at - eye); f = (at - eye) / L; r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, f); x = np.arange(-2.7, 2.7, PIXEL); y = np.arange(-1.7, 1.7, PIXEL)
    D = (f * L + x[None, :, None] * r + y[:, None, None] * u).reshape(-1, 3); D /= np.linalg.norm(D, axis=1)[:, None]; g = np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]); on = np.nonzero((g * (A[:, 0] - eye)).sum(1) < 0)[0]          # the engine draws no backs
    init(A[on].astype(np.float32)); h = G["s"].run(np.broadcast_to(eye, D.shape).astype(np.float32).copy(), D.astype(np.float32), output=1); p = h["primID"]; ok = p >= 0; t = np.where(ok, h["tfar"], 1e3); i = on[np.where(ok, p, 0)]; P = eye + D * t[:, None]; T = A[i]
    a, b, c = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0], P - T[:, 0]; aa, bb, ab, ca, cb = ((q * w).sum(1) for q, w in ((a, a), (b, b), (a, b), (c, a), (c, b))); k = np.maximum(aa * bb - ab * ab, 1e-24); v, w = (bb * ca - ab * cb) / k, (aa * cb - ab * ca) / k
    n = (N[i] * np.stack([1 - v - w, v, w], 1)[..., None]).sum(1); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]; s = (len(y), len(x)); return ok.reshape(s), t.reshape(s), n.reshape(*s, 3), np.where(ok, K[i], 0).reshape(s)


def cracks(A, K):
    n = 0
    for k in (1, 2):
        P, w = np.unique(np.rint(A[K == k].reshape(-1, 3) * 2e5), axis=0, return_inverse=True); P /= 2e5; I = w.reshape(-1, 3); I = I[(I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2])]; I = I[np.unique(np.sort(I, 1), axis=0, return_index=True)[1]]
        E = np.sort(np.concatenate([I[:, [0, 1]], I[:, [1, 2]], I[:, [2, 0]]]), 1); E, m = np.unique(E, axis=0, return_counts=True); E = E[m == 1]; c = np.unique(E); a, b = P[E[:, 0]], P[E[:, 1]]; L = np.linalg.norm(b - a, axis=1); tree = cKDTree(P[c])
        for e, near in enumerate(tree.query_ball_point((a + b) / 2, L / 2)):
            q = P[c[near]]; d = (b[e] - a[e]) / max(L[e], 1e-9); s = (q - a[e]) @ d; off = np.linalg.norm(q - a[e] - s[:, None] * d, axis=1); n += bool(((s > .003) & (s < L[e] - .003) & (off > 2e-5) & (off < .001)).any())
    return n


def main(d):
    A0 = load(os.path.join(d, "car_L0.glb"), True); bad = 0
    for lod, eyes in EYES.items():
        A = load(os.path.join(d, f"car_L{lod}.glb")); c = cracks(A[0], A[2]); print(f"L{lod}: {len(A[0])} triangles, {c} cracks"); bad += c > LIMIT[lod]["crack"]
        for name, eye in eyes.items():
            o0, t0, n0, k0 = shot(*A0, eye); o, t, n, k = shot(*A, eye); whole = ndimage.binary_erosion(o0 & (k0 != 9), iterations=2) & (np.abs(t0 - ndimage.median_filter(t0, 5)) < .02); hole = ndimage.binary_opening(whole & (t > t0 + .03), np.ones((3, 3)))
            lean = whole & (k0 > 0) & (k == k0) & (np.abs(t - t0) < .012) & ((n * n0).sum(2) < np.cos(np.radians(12 if lod < 2 else 25))); s = dict(hole=hole.sum() / o0.sum(), turned=lean.sum() / o0.sum()); w = [q for q in s if s[q] > LIMIT[lod][q]]; bad += len(w)
            print(f"  {name}: hole {s['hole'] * 100:.2f} %, turned {s['turned'] * 100:.2f} %" + ("   FAULT " + " ".join(w) if w else ""), flush=True)
            if len(sys.argv) > 2:
                from PIL import Image
                Image.fromarray((np.where(hole[..., None], [255, 0, 0], np.where(lean[..., None], [255, 220, 0], ((n * [.3, .8, .5]).sum(2).clip(0, 1) * o * 160)[..., None])))[::-1].astype("u1")).save(f"{sys.argv[2]}_L{lod}_{name}.png")
    print(f"car: {bad} faults"); return bad


if __name__ == "__main__":
    sys.exit(1 if main((sys.argv[1:] or [os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../cache/runtime/vehicle")])[0]) else 0)
