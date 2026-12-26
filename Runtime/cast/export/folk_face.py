"""Heads for the reduced levels: one unbroken skin. The library's head is a skin with a bag behind the lids, a loose dome for each eye before it and a cavity with teeth behind the lips; a reducer drops the domes and tears the lips open.
shut(): the bag comes forward onto the dome, the dome goes, the cavity goes, the lips are joined. paint(): iris and white go into the bag's own piece of the sheet (nobody sees it on the full model, the dome stands before it). holes(): the proof."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def weld(p): return np.unique(np.round(p, 5), axis=0, return_inverse=True)[1].ravel()


def pieces(T): return connected_components(coo_matrix((np.ones(len(T) * 2), (np.r_[T[:, 0], T[:, 1]], np.r_[T[:, 1], T[:, 2]])), shape=(T.max() + 1,) * 2), False)[1][T[:, 0]]


def edges(I): return np.concatenate([I[:, [0, 1]], I[:, [1, 2]], I[:, [2, 0]]])


def rim(I, w):
    """Directed edges (as corners) without a neighbour, by place."""
    e = edges(I); k = w[e[:, 0]] * 10 ** 7 + w[e[:, 1]]; r = w[e[:, 1]] * 10 ** 7 + w[e[:, 0]]; return e[~np.isin(k, r)]


class Dome:
    """The front of an eyeball as a height y over (x, z), with the place of each point on the sheet."""
    def __init__(s, p, uv, n, I): s.a, s.uv, s.n = p[I], uv[I], n[I]
    def at(s, q):
        """-> y, sheet place, normal of the nearest point; inside: under the dome."""
        A = s.a[:, :, [0, 2]]; q = np.atleast_2d(q); d1, d2 = A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]; det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]; det = np.where(abs(det) < 1e-14, 1e-14, det); e = q[:, None] - A[None, :, 0]; b = (e[..., 0] * d2[:, 1] - e[..., 1] * d2[:, 0]) / det; c = (d1[:, 0] * e[..., 1] - d1[:, 1] * e[..., 0]) / det; g = np.stack([1 - b - c, b, c], -1); t = np.argmax(np.minimum(g.min(-1), 0) * (1 + 0 * b), 1); k = np.arange(len(q)); inside = g[k, t].min(-1) > -1e-4
        c = A.mean((0, 1)); m = ~inside
        if m.any():                                                      # beyond the rim: the point of the rim in that direction
            v = q[m] - c; f = np.linspace(1, .2, 60)[:, None, None]; r = (c + v * f); G = np.stack([((r[..., None, 0] - A[:, 0, 0]) * d2[:, 1] - (r[..., None, 1] - A[:, 0, 1]) * d2[:, 0]) / det, (d1[:, 0] * (r[..., None, 1] - A[:, 0, 1]) - d1[:, 1] * (r[..., None, 0] - A[:, 0, 0])) / det], -1); G = np.concatenate([1 - G.sum(-1, keepdims=True), G], -1); ok = G.min(-1) > -1e-4; first = np.argmax(ok.any(-1), 0); x = np.arange(m.sum()); tt = np.argmax(ok[first, x], 1); g[k[m], tt] = G[first, x, tt]; t[m] = tt
        w = np.clip(g[k, t], 0, 1); w /= np.maximum(w.sum(1, keepdims=True), 1e-9); f = lambda a: (a[t] * w[:, :, None]).sum(1); return f(s.a)[:, 1], f(s.uv), unit(f(s.n)), inside


def parts(m):
    """Triangles of the domes, of the cavity of the mouth; corners of the bags."""
    H = m["p"][:, 2].max(); w = weld(m["p"]); skin = ~m["hair"]; I = m["i"]; T = w[I]; L = np.full(len(I), -1); L[skin] = pieces(T[skin]); size = np.bincount(L[skin]); eye = skin & (size[np.maximum(L, 0)] == 126) & (abs(m["p"][I].mean(1)[:, 0]) < .03 * H); domes = []
    for l in np.unique(L[eye]): domes.append(L == l)
    assert len(domes) == 2, "two eyeballs"
    uv = m["uv"] * [2, 3] - [0, 2]; q = uv[I].mean(1); c = m["p"][I].mean(1); mouth = skin & (m["part"][I[:, 0]] == 1) & ~eye & (q[:, 0] < .195) & (q[:, 1] > .59) & (abs(c[:, 0]) < .03 * H)
    k = np.where(mouth)[0]; l = pieces(T[k]); big = np.bincount(l); mouth[k[l != np.argmax(big)]] = False      # bits of a child's neck lie in the same corner of the sheet
    bags = np.zeros(len(m["p"]), int); at = [Dome(m["p"], m["uv"], m["n"], I[d]) for d in domes]; box = [(D.a[:, :, [0, 2]].min((0, 1)), D.a[:, :, [0, 2]].max((0, 1))) for D in at]; v = np.unique(I[skin & ~eye & (m["part"][I[:, 0]] == 1)])
    for k, (D, (lo, hi)) in enumerate(zip(at, box)):
        s = v[((m["p"][v][:, [0, 2]] > lo - .003) & (m["p"][v][:, [0, 2]] < hi + .003)).all(1)]; y = D.at(m["p"][s][:, [0, 2]])[0]; d = y - m["p"][s, 1]; bags[s[(d > -.0002) & (d < .045)]] = k + 1
    return H, w, domes, at, mouth, bags


def shut(m):
    H, w, domes, at, mouth, bags = parts(m); o = {k: v.copy() for k, v in m.items() if isinstance(v, np.ndarray)}; p = o["p"]
    for k, D in enumerate(at):
        s = np.where(bags == k + 1)[0]; y, _, n, _ = D.at(p[s][:, [0, 2]]); p[s, 1] = y + .0002; o["n"][s] = n; o["ao"][s] = np.maximum(o["ao"][s], .8)
    keep = ~(domes[0] | domes[1] | mouth); I = m["i"][keep]; hair = m["hair"][keep]; e = rim(I[~hair], w); mid = p[e[:, 0]]; before = rim(m["i"][~m["hair"]], w); old = set(map(tuple, w[before])); e = np.array([x for x in e if tuple(w[x]) not in old and abs(p[x[0], 0]) < .035 * H]); new = []
    # the slit: walk round it, then close it from corner to corner, always across the shorter gap
    nxt = {w[a]: (w[b], a, b) for a, b in e}; loops = []
    while nxt:
        a0 = next(iter(nxt)); loop = []; a = a0
        while a in nxt: b, i, j = nxt.pop(a); loop.append(i); a = b
        loops.append((loop, a == a0))
    for loop, ring in loops:
        assert ring, "the edge of the lips is a ring"; x = p[loop, 0]; r = np.roll(loop, -int(np.argmin(x))); c = int(np.argmax(p[r, 0])); up, lo = list(r[:c + 1]), [r[0]] + list(r[:c - 1:-1]); i = j = 0
        if len(up) == len(lo):                                             # corner to corner: both lips meet in the middle, no strip between them
            for a, b in zip(up[1:-1], lo[1:-1]): q = (p[a] + p[b]) / 2; q[1] = max(p[a, 1], p[b, 1]); p[(w == w[a]) | (w == w[b])] = q
            continue
        while i < len(up) - 1 or j < len(lo) - 1:
            du = np.linalg.norm(p[up[i + 1]] - p[lo[j]]) if i < len(up) - 1 else 9.; dl = np.linalg.norm(p[lo[j + 1]] - p[up[i]]) if j < len(lo) - 1 else 9.
            if du <= dl: t = (up[i + 1], up[i], lo[j]); i += 1
            else: t = (up[i], lo[j], lo[j + 1]); j += 1
            if len({w[q] for q in t}) == 3: new.append(t)
    I = np.concatenate([I, np.array(new, int).reshape(-1, 3)]); hair = np.concatenate([hair, np.zeros(len(new), bool)]); o.update(i=I, hair=hair)
    # few corners must not carry the direction of a lip's edge or a nostril: light runs softly over the face, its small forms are in the picture
    v = np.unique(I[~hair]); v = v[(m["part"][v] == 1) & (p[v, 2] > .80 * H) & (m["uv"][v, 1] * 3 - 2 < .64)]      # the skin alone: no earrings, no plaits
    _, k, back = np.unique(w[v], return_index=True, return_inverse=True); q = p[v[k]]; n = o["n"][v[k]]; g = np.exp(-((q[:, None] - q[None]) ** 2).sum(2) / (2 * (.0085 * H) ** 2)) * np.clip(n @ n.T + .3, 0, 1); area = np.zeros(len(m["p"])); a = np.linalg.norm(np.cross(p[I[:, 1]] - p[I[:, 0]], p[I[:, 2]] - p[I[:, 0]]), axis=1)
    np.add.at(area, w[I].ravel(), np.repeat(a, 3)); g = g * area[w[v[k]]][None]; b = np.clip((q[:, 2] / H - .80) / .04, 0, 1)[:, None]; soft = unit(n * (1 - b) + unit(g @ n) * b); curl = (soft * n).sum(1) < .35; soft[curl] = n[curl]; ao = (g @ o["ao"][v[k]]) / g.sum(1); o["n"][v] = soft[back.ravel()]; o["ao"][v] = (o["ao"][v[k]] * (1 - b[:, 0]) + np.maximum(ao, .55) * b[:, 0])[back.ravel()]; return o


def paint(m, c, g):
    """c: sheet of colours (float array), g: normal and gloss, half as large. Writes the eyes into the bags' piece of the sheet."""
    H, w, domes, at, mouth, bags = parts(m); p = m["p"].copy()
    for k, D in enumerate(at): s = bags == k + 1; p[s, 1] = D.at(p[s][:, [0, 2]])[0]
    keep = ~(domes[0] | domes[1] | mouth) & ~m["hair"]; I = m["i"][keep]; src = c.copy(); h, wd = c.shape[:2]
    for t in I[(bags[I] > 0).any(1)]:
        D = at[int(bags[t].max()) - 1]; e = m["uv"][t] * [wd, h]; lo, hi = np.floor(e.min(0)).astype(int) - 1, np.ceil(e.max(0)).astype(int) + 2; X, Y = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1])); M = np.concatenate([e.T, np.ones((1, 3))])
        if abs(np.linalg.det(M)) < 1e-6: continue
        b = np.linalg.solve(M, np.stack([X.ravel() + .5, Y.ravel() + .5, np.ones(X.size)])).T; k = b.min(1) > -.12; b = b[k]; x, y = X.ravel()[k], Y.ravel()[k]
        if not len(b): continue
        q = b @ p[t]; yy, uv, _, _ = D.at(q[:, [0, 2]]); k = q[:, 1] < yy + .0006; f = uv[k] * [wd, h] - .5; i = np.clip(np.floor(f).astype(int), 0, [wd - 2, h - 2]); f = f - i; at_ = lambda a, b: src[i[:, 1] + b, i[:, 0] + a]; col = at_(0, 0) * ((1 - f[:, 0]) * (1 - f[:, 1]))[:, None] + at_(1, 0) * (f[:, 0] * (1 - f[:, 1]))[:, None] + at_(0, 1) * ((1 - f[:, 0]) * f[:, 1])[:, None] + at_(1, 1) * (f[:, 0] * f[:, 1])[:, None]
        c[y[k], x[k], :3] = col[:, :3]; g[y[k] // 2, x[k] // 2] = (128, 128, 110)


def check(m, I, wide=0., nose=None):
    """Open edges by place, and triangles turned against their own corners, in the face region (from the chin up, from the ears forward). nose: how far forward the tip is, where a reduced head has lost it. wide: the builder looks a little farther and stricter than the test."""
    p, H = m["p"], m["p"][:, 2].max(); w = weld(p); T = w[I]; I = I[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])]; tip = nose if nose is not None else p[(abs(p[:, 0]) < .03 * H) & (p[:, 2] > .87 * H) & (p[:, 2] < .95 * H) & (m["part"] == 1), 1].max(); face = lambda q: (q[:, 2] > (.862 - wide) * H) & (q[:, 1] > tip - (.05 + wide) * H) & (abs(q[:, 0]) < (.045 + wide) * H)
    e = rim(I, w); n = np.cross(p[I[:, 1]] - p[I[:, 0]], p[I[:, 2]] - p[I[:, 0]]); size = np.linalg.norm(n, axis=1); turned = (size > 2e-7 * (1 - wide * 20)) & ((unit(n) * unit(m["n"][I].sum(1))).sum(1) < -.2 + wide * 5)
    f = turned & face(p[I].mean(1)); o = face((p[e[:, 0]] + p[e[:, 1]]) / 2); return int(o.sum()), int(f.sum()), I[f], e[o]


WIDE = .008


def unfold(m, I):
    """Folds that are left: the shortest edge of the turned triangle closes, in every copy of the corner at once, so that nothing opens."""
    open_, n, F, _ = check(m, I, WIDE)
    place = weld(m["p"]); p = m["p"]
    spare = 12
    while n:
        best = level = None
        near = I[np.isin(place[I], place[F.ravel()]).any(1)]
        for t in np.concatenate([F, near]):                              # the turned one itself, then its neighbours
            pairs = sorted(((t[i], t[(i + 1) % 3]) for i in range(3)), key=lambda e: np.linalg.norm(p[e[0]] - p[e[1]]))
            for a, b in [q for e in pairs for q in (e, e[::-1])]:
                J = I.copy(); at = np.isin(place[J], place[a]); to = np.unique(I[place[I] == place[b]]); v = J[at]; J[at] = to[np.argmin(((m["uv"][v][:, None] - m["uv"][to][None]) ** 2).sum(2) + 9. * (m["part"][v][:, None] != m["part"][to][None]), 1)]; T = place[J]; J = J[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])]; o, k, f, _ = check(m, J, WIDE)
                if o <= open_ and k < n: best = (J, k, f); break
                if o <= open_ and k == n and level is None: level = (J, k, f)
            if best: break
        if not best: spare -= 1; best = level if spare else None
        if not best: break
        I, n, F = best
    return I
