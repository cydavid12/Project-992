"""Is every vehicle closed all round? python3 check_shell.py [KIND ...]     reads the finished .glb files, needs no engine and no picture; ends with 1 when something is wrong
Straight rays from behind, in front, both sides and above hit every level of every kind on a 2 cm grid. Counted is, as a share of the outline,
  hole: the outer face is missing or turns its back (the engine draws no backs) and the next one drawn lies more than 12 cm deeper, so one looks into the empty car; dark: the face is right but its shading looks away from the eye, so it draws black;
  fight: a second face of another material lies less than 2 mm behind the first, which flickers from 30 m on;
  black: the shade stored in the corners says "no sky here" (below .15) while the place itself sees more than half of it: the panel is black without direct sun, like a box without doors."""
import glob, json, os, sys
import numpy as np
import ao
from cull import G, init
from vehicles import OUT, REACH
LIMIT = [dict(hole=a, dark=b, fight=b, black=.02 if b < .1 else .05) for a, b in ((.035, .03), (.04, .03), (.055, .06), (.16, .10))]       # per level: from 32 and 85 m on small parts melt together
GRID, DEEP = .02, .12; ENDS = dict(tail=(2, 1), nose=(2, -1), right=(0, 1), left=(0, -1), top=(1, 1))       # glb axes: x right, y up, +z back


def load(p):
    b = open(p, "rb").read(); n = int.from_bytes(b[12:16], "little"); J = json.loads(b[20:20 + n]); B = b[28 + n:]
    def acc(i):
        a = J["accessors"][i]; v = J["bufferViews"][a["bufferView"]]; t = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]]; k = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]; w = np.dtype(t).itemsize
        return np.ndarray((a["count"], k), t, B, v.get("byteOffset", 0) + a.get("byteOffset", 0), (v.get("byteStride") or w * k, w))
    for m in J["meshes"]:
        P, N, I, M, S, n = [], [], [], [], [], 0
        for q in m["primitives"]:
            a = q["attributes"]; P.append(acc(a["POSITION"])); N.append(acc(a["NORMAL"])); c = acc(a["COLOR_0"]); M.append(c[:, 0]); S.append(c[:, 1]); I.append(acc(q["indices"]).reshape(-1, 3).astype(int) + n); n += len(P[-1])
        yield (*(np.concatenate(x) for x in (P, N, I, M, S)),)


def look(P, N, I, M, S, ax, sg, names, pale):
    """Shares of the outline seen along one axis, and what the eye meets there."""
    I = I[names[M[I[:, 0]]] != "S:Under"]; T = P[I].astype(float); f = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); L = np.linalg.norm(f, axis=1); f /= np.maximum(L, 1e-20)[:, None]; init(T.astype(np.float32))
    u, v = [i for i in range(3) if i != ax]; lo, hi = T.reshape(-1, 3).min(0), T.reshape(-1, 3).max(0); g = np.stack(np.meshgrid(np.arange(lo[u], hi[u], GRID) + GRID * .37, np.arange(lo[v], hi[v], GRID) + GRID * .41, indexing="ij"), -1).reshape(-1, 2)
    o = np.zeros((len(g), 3)); o[:, u], o[:, v], o[:, ax] = g[:, 0], g[:, 1], hi[ax] + 1 if sg > 0 else lo[ax] - 1; d = np.zeros_like(o); d[:, ax] = -sg
    cast = lambda o: G["s"].run(o.astype(np.float32), d.astype(np.float32), output=1); r = cast(o); q = r["primID"] >= 0; o, d, near = o[q], d[q], r["tfar"][q]; F = np.nonzero(f @ d[0] < -.02)[0]; init(T[F].astype(np.float32))          # from here on only what the engine draws
    r = cast(o); p, t = F[r["primID"]], r["tfar"]; hole = (r["primID"] < 0) | (t > near + DEEP); h = o + d * np.where(hole, 0, t)[:, None]; w = bary(T[p], h); n = (N[I[p]] * w[..., None]).sum(1); flat = ~hole & (f[p] @ d[0] < -.7); dark = flat & (n @ d[0] > .1)
    r2 = cast(h + d * 5e-5); p2 = F[r2["primID"]]; m = M[I[:, 0]]; fight = flat & (r2["primID"] >= 0) & (r2["tfar"] < .002) & (f[p2] @ d[0] < -.7) & (m[p2] != m[p]); p = np.where(hole, 0, p)
    said = (S[I[p]] / 255. * w).sum(1); q = np.nonzero(flat & (said < .15))[0]; black = np.zeros(len(o), bool); init(T.astype(np.float32)); r = np.random.default_rng(1); q = np.sort(r.choice(q, min(len(q), 1500), replace=False)); some = max(1., np.count_nonzero(flat & (said < .15)) / max(len(q), 1))
    if len(q): black[q] = (ao.cast((h[q] + f[p[q]] * .004, f[p[q]], 1)) > .5) & pale[M[I[p[q], 0]]]
    return {k: x.sum() / len(o) * (some if k == "black" else 1) for k, x in (("hole", hole), ("dark", dark), ("fight", fight), ("black", black))}, {k: sorted(set(names[m[p[x]]])) for k, x in (("dark", dark), ("fight", fight), ("black", black))} | {"hole": []}


def bary(T, h):
    a, b, c = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0], h - T[:, 0]; aa, bb, ab, ca, cb = ((x * y).sum(1) for x, y in ((a, a), (b, b), (a, b), (c, a), (c, b))); k = np.maximum(aa * bb - ab * ab, 1e-20); v, w = (bb * ca - ab * cb) / k, (aa * cb - ab * ca) / k; return np.stack([1 - v - w, v, w], 1)


def main(kinds):
    mats = json.load(open(os.path.join(OUT, "traffic.json")))["materials"]; names = np.array([m["name"] for m in mats]); pale = np.array([max(m["base"]) > .08 or m["mode"] in (1, 2, 4, 5, 11) for m in mats])          # black plastic may be black
    kinds = kinds or sorted(os.path.basename(f)[:-4] for f in glob.glob(os.path.join(OUT, "*.glb"))); bad = n = 0
    for k in kinds:
        for lod, m in enumerate(load(os.path.join(OUT, k + ".glb"))):
            for e, (ax, sg) in ENDS.items():
                s, what = look(*m, ax, sg, names, pale); n += 1
                for q in s:
                    if s[q] > LIMIT[lod][q]:
                        bad += 1; print(f"FAULT {k} level {lod} {e}: {q} {s[q] * 100:.1f} % of the outline {", ".join(what[q][:5])}")
    print(f"shells: {n} views of {len(kinds)} kinds, {bad} faults"); return bad


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1:]) else 0)
