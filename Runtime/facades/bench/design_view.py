#!/usr/bin/env python3
"""The Design District alone, without a city build: houses, court and kerb of places/miami/design.py on flat streets, counted, tested for bare walls and drawn in seconds. For shape and order only: no engine, no plants, no cars.
    python3 Runtime/facades/bench/design_view.py <cut.pkl> <out prefix | -> [e40 w39 court ...] [--night]
cut.pkl: (dict D, urban, paved, seed, car, land; City with the houses round the district), cut from state.pkl once."""
import collections, os, pickle, sys
import numpy as np, shapely
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
os.environ.setdefault("P992_WORLDGEN", os.path.join(ROOT, "cache", "worldgen")); sys.path[:0] = [ROOT + "/Runtime/worldgen", ROOT + "/Runtime/streets", HERE]
import wg_buildings as B, wg_common as C                                    # noqa: E402
import slice as SL                                                          # noqa: E402
from shapely.geometry import Point, Polygon                                 # noqa: E402
CAMS = {"e40": ((-3345, 4062.5), (-3300, 4064.5)), "f40": ((-3290, 4065), (-3240, 4066.5)), "g40": ((-3232, 4067), (-3190, 4068.5)), "h40": ((-3160, 4069.5), (-3110, 4071)), "court": ((-3105, 4071), (-3060, 4066)), "in40": ((-3075, 4072), (-3057, 4050)), "s2": ((-2968, 4060), (-2966, 4010)),
        "w39": ((-2990, 4001), (-3040, 3999.5)), "x39": ((-3060, 3998), (-3110, 3996.5)), "s1": ((-3172, 3985), (-3170, 3930)), "t1": ((-3171, 3965), (-3185, 3925))}


class Ground:
    def __init__(s, d): s.__dict__.update(d)
    def H(s, p): return np.full(np.shape(p)[:-1], 3.9)
    def kerb_h(s, p): return np.full(np.shape(p)[:-1], .15)


def load(f):
    d, K = pickle.load(open(f, "rb")); K.g = Ground(d); K.seen = None; st = B.own("miami"); de = st.design()
    lots = [h for h in K.houses if not getattr(h, "z_min", 0) and de.COURT.intersection(h.poly).area > 30 and h.poly.area < 600]
    K.houses = [h for h in K.houses if h not in lots and getattr(h, "part_of", None) not in {q.id for q in lots}]; K.tree = shapely.STRtree([h.poly for h in K.houses])
    n = SL.again(K, lambda h: de.AREA.buffer(60).contains(Point(h.c))); K.tree = shapely.STRtree([h.poly for h in K.houses]); print("classified again", n, "left out for the court", len(lots)); return K, de


def main():
    if os.environ.get("P992_DD_LINE"):                                     # a drive that is not published yet: its corners, x east y north
        import json; R = np.array(json.load(open(os.environ["P992_DD_LINE"])), float); d = np.r_[0, np.cumsum(np.hypot(*np.diff(R, axis=0).T))]; t = np.arange(0, d[-1], 5.0); B.own("miami").design()._line = np.c_[np.interp(t, d, R[:, 0]), np.interp(t, d, R[:, 1])]
    K, de = load(sys.argv[1]); out = sys.argv[2]; hs = [h for h in K.houses if getattr(h, "dd", None)]; ln = shapely.LineString(de.path()); near = [h for h in hs if h.poly.distance(ln) < 60]
    P = de.plan(K); print(len(hs), "houses,", len(near), "near;", collections.Counter(q["kit"] for q in P.values()))
    tris = {}; M = C.Mesh(); mats = collections.Counter()
    for l in (0, 1, 2):
        T = C.Mesh(); [T.merge(K.build(h, l)) for h in near]; o = C.Mesh(); [de.tile(K, o, i, j, l) for i in range(-14, -11) for j in range(-17, -14)]; tris[l] = T.tris(), o.tris()
        if l == 0: M = T; M.merge(o); mats = {k: sum(len(p[1]) for p in v) for k, v in T.parts.items()}
    print("triangles, houses and things, levels 0 1 2:", tris); print(mats); print("things", collections.Counter(q[0] for q in de.things(K)[0]), len(de.things(K)[1]), "plants")
    import bare
    rows = []
    for h in near:
        for r, L, H, x in bare.bare(K, h):
            if x > 0: rows.append((round(x), h.id[:8], h.id[-2:], r, round(L), round(H, 1)))
    print("bare metres", sum(r[0] for r in rows), sorted(rows, reverse=True)[:12])
    if out != "-": draw(K, M, de, out, [a for a in sys.argv[3:] if not a.startswith("--")] or list(CAMS), "--night" in sys.argv)


def pattern(q, A, c):
    """The surfaces of dd_skin.gdshader, roughly: (colour, normal lean along u and v, share of mirror, light at night)."""
    k = np.floor(A[:, 8] + .0005); s = np.maximum(A[:, 9], .02); u, v = A[:, 4], A[:, 5]; e = np.zeros((len(A), 2)); mir = np.zeros(len(A)); idn = A[:, 8] % 1; gl = c * A[:, 11:12] * np.exp(-np.maximum(v - A[:, 10], 0) * .42)[:, None] * (v > A[:, 10] - .05)[:, None] * [1, .8, .56]
    fr = lambda x: x - np.floor(x)
    i = k == 0; y = v[i] / s[i]; x = u[i] / s[i] / 2 + .5 * (np.floor(y) % 2); d = np.minimum((.5 - abs(fr(x) - .5)) * 2 * s[i], (.5 - abs(fr(y) - .5)) * s[i]); c[i] *= np.where(d < .008, .5, 1)[:, None] * (.95 + .1 * fr(np.sin(np.floor(x) * 12.9 + np.floor(y) * 78.2) * 437.5))[:, None]
    i = k == 1; x = fr(u[i] / s[i]) - .5; e[i, 0] = x * 1.7; c[i] *= np.where(abs(x) > .42, .6, 1)[:, None]
    i = k == 2; a = np.c_[u[i], v[i]] / s[i][:, None]; K = np.array([1, 1.732]); p, z = a % K - K / 2, (a + [.5, .866]) % K - K / 2; d = np.minimum(np.hypot(*p.T), np.hypot(*z.T)); X, Y, I = A[i, 6], A[i, 7], idn[i]; g = .5 + .25 * (np.sin(X * 7 + I * 40 + 3 * np.sin(Y * 2.6 + I * 9)) + np.sin(Y * 5 - X * 4 + I * 23)); h = d < .16 + .27 * g; c[i] = np.where(h[:, None], .018, c[i]); gl[i] += h[:, None] * np.array([1, .72, .42]) * 26
    i = k == 3; y = v[i] / s[i]; f = np.c_[fr(u[i] / s[i] + .5 * (np.floor(y) % 2)) - .5, fr(y) - .5]; h = np.hypot(*f.T) < .44; e[i] = -f * 2.6 * h[:, None]; c[i] = np.where(h[:, None], [.06, .09, .1], c[i]); mir[i] = h * .5; gl[i] += h[:, None] * np.array([1, .8, .58]) * 9
    i = k == 4; a = np.c_[u[i] / s[i], v[i] / s[i] / 1.7]; n = np.floor(a); r = lambda b: fr(np.sin(n @ [12.9, 78.2] + b) * 437.5) - .5; e[i] = np.c_[r(1), r(2)] * .045; mir[i] = .85; j = ((.5 - abs(fr(a) - .5)) * np.c_[s[i], s[i] * 1.7]).min(1) < .012; c[i] = np.where(j[:, None], .03, c[i]); mir[i] *= ~j
    i = k == 6; a = np.c_[u[i] + v[i], u[i] - v[i]] / s[i][:, None]; n = np.floor(a); f = fr(a); o = n.sum(1) % 2 > .5; b = np.where(o, f[:, 0], f[:, 1]); h = fr(np.sin(np.where(o, n[:, 1], n[:, 0]) * 12.9 + o * 78.2 + idn[i] * 13) * 437.5); q_ = np.array([[.70, .68, .62], [.045, .10, .16], [.62, .25, .13]]); c[i] = np.where((h < .24)[:, None], c[i], np.where((h < .46)[:, None], q_[0], np.where((h < .64)[:, None], c[i][:, [1, 2, 0]] * .8, np.where((h < .82)[:, None], q_[1], q_[2])))) * (.8 + .2 * b)[:, None]
    i = k == 7; gl[i] = [210, 189, 155]
    i = k == 8; y = v[i] / s[i]; f = np.c_[fr(u[i] / s[i] + .5 * (np.floor(y) % 2)) - .5, fr(y) - .5]; h = abs(f[:, 0]) > abs(f[:, 1]); e[i] = np.where(h[:, None], np.c_[np.sign(f[:, 0]), 0 * h], np.c_[0 * h, np.sign(f[:, 1])]) * .42
    i = k == 9; c[i] = np.where((abs(fr(u[i] / s[i]) - .5) > .2)[:, None], .04, c[i])
    return c, e, mir, gl


def draw(K, M, de, out, names, night, W=1100, H=620):
    from PIL import Image; from embreex import rtcore_scene as S; from embreex.mesh_construction import TriangleMesh
    X, F, A, G, n = [], [], [], [], 0; glass = {"shopglass": 1, "wyn_glass": 2, "pane": 2, "facade": 2}
    rest = C.Mesh(); [rest.merge(K.build(h, 1)) for h in K.houses if not getattr(h, "dd", None)]
    for m in (M, rest):
        for mat, l in m.parts.items():
            for v, f, nn, uv, uv2, col, c0 in l: X.append(v); F.append(f + n); A.append(np.c_[col, uv, uv2, c0 if mat == "dd_skin" else c0 * 0 + [5, 1, 99, 0]]); G.append(np.full(len(f), glass.get(mat, 3 if mat == "dd_skin" else 0))); n += len(v)
    car = K.g.car; b = shapely.box(-3520, 3680, -2780, 4260)
    for g, z, col in ((car, 3.9, .11), (b.difference(car), 4.05, .62)):
        for p in B.polys(g):
            v, f = B.ear(p); X.append(np.c_[v, np.full(len(v), z)]); F.append(f + n); A.append(np.tile([col, col * .97, col * .92, .8, 0, 0, 0, 0, 5, 1, 99, 0], (len(v), 1))); G.append(np.zeros(len(f), int)); n += len(v)
    X, F, A, G = map(np.concatenate, (X, F, A, G)); o = np.array([-3150, 4030, 0]); T = (X - o)[F].astype(np.float32); N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9); sc = S.EmbreeScene(); TriangleMesh(sc, T); rg = np.random.default_rng(1)
    sun = np.array([.55, -.45, .85]); sun /= np.linalg.norm(sun); t = lambda D: np.clip(D[:, 2:], 0, 1) ** .5; sky = (lambda D: np.array([.010, .012, .02]) + 0 * D) if night else (lambda D: (1 - t(D)) * [.75, .82, .9] + t(D) * [.16, .32, .68])
    def hit(P, D): R = sc.run(P.astype(np.float32), D.astype(np.float32), output=1); return R["primID"], R["tfar"], np.c_[1 - R["u"] - R["v"], R["u"], R["v"]]
    def shade(P, D, i, b, deep=1):
        a = np.einsum("ij,ijk->ik", b, A[F[i]]); nn = N[i].copy(); g = G[i]; c, e, mir, gl = pattern(None, a, a[:, :3].copy()); k = g == 3
        up = np.array([0, 0, 1.0]); tx = np.cross(up, nn); tx /= np.maximum(np.linalg.norm(tx, axis=1, keepdims=True), 1e-6); nn = nn + tx * e[:, :1] + up * e[:, 1:]; nn /= np.linalg.norm(nn, axis=1, keepdims=True); fl = np.einsum("ij,ij->i", N[i], D) > 0; nn[fl] *= -1
        gl[~k] = 0; w = g == 1; c[w] = [.10, .085, .07]; gl[w] = np.array([1, .78, .52]) * 30 * (.35 + .65 * np.exp(-((a[w, 5:6] - 1.6) ** 2) * .5)); w = g == 2; c[w] = [.03, .04, .045]; gl[w] = np.array([1, .8, .55]) * 3; mir = np.where(g == 1, .10, np.where(g == 2, .22, mir))
        q = P + N[i] * np.where(fl, -1, 1)[:, None] * .01; sh = sc.run(q.astype(np.float32), np.broadcast_to(sun, q.shape).astype(np.float32).copy()) < 0; z = rg.standard_normal(P.shape); z /= np.linalg.norm(z, axis=1, keepdims=True); z += nn; j, tj, bj = hit(q, z); amb = np.where((j < 0)[:, None], sky(z), .012 if night else .20)
        if night and deep: w = j >= 0; aj = np.einsum("ij,ijk->ik", bj[w], A[F[j[w]]]); _, _, _, gj = pattern(None, aj, aj[:, :3].copy()); gj[G[j[w]] != 3] = 0; gj[G[j[w]] == 1] = [20, 15, 10]; amb[w] += np.minimum(gj, 40) * .02
        col = c * ((sh * np.clip(nn @ sun, 0, 1))[:, None] * (np.array([2.6, 2.4, 2.1]) * (0 if night else 1)) + amb) + (gl * .02 if night else 0)
        w = mir > 0
        if deep and w.any():
            d = D[w]; r = d - 2 * np.einsum("ij,ij->i", d, nn[w])[:, None] * nn[w]; i2, t2, b2 = hit(q[w], r); rc = sky(r); y = i2 >= 0
            if y.any(): rc[y] = shade(q[w][y] + r[y] * t2[y, None], r[y], i2[y], b2[y], 0)
            f = mir[w] + (1 - mir[w]) * (1 - np.abs(np.einsum("ij,ij->i", d, nn[w]))) ** 5; col[w] = col[w] * (1 - f)[:, None] + rc * f[:, None]
        return col
    for name in names:
        (ex, ey), (ax, ay) = CAMS[name]; eye = np.array([ex, ey, 6.3]) - o; f = np.array([ax, ay, 7.4]) - o - eye; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r); u = np.cross(r, f); s = np.tan(np.radians(62) / 2) * W / H * .62; img = 0
        for _ in range(4):
            x, y = np.meshgrid(np.arange(W), np.arange(H)); D = f + np.outer(((x.ravel() + rg.random(W * H)) / W * 2 - 1) * s, r) + np.outer((1 - (y.ravel() + rg.random(W * H)) / H * 2) * s * H / W, u); D /= np.linalg.norm(D, axis=1, keepdims=True); i, t_, b_ = hit(np.tile(eye, (len(D), 1)), D); q = sky(D); k = i >= 0; q[k] = shade(eye + D[k] * t_[k, None], D[k], i[k], b_[k]); img = img + q
        img = img / 4 * (1.3 if night else .62); img = (img * (2.51 * img + .03) / (img * (2.43 * img + .59) + .14)).clip(0, 1) ** (1 / 2.2); Image.fromarray((img.reshape(H, W, 3) * 255).astype(np.uint8)).save(out + name + ("_n" if night else "") + ".jpg", quality=88); print(out + name)


if __name__ == "__main__":
    main()
