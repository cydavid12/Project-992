"""Street geometry: numpy only. Input frame x east, y north, z up (World/geo.py); GLB output is Godot (x, z, -y). See API.md."""
import json, struct, numpy as np
KIND = dict(box=1, glyph=2, crosswalk=3, patch=4, cover=5, skid=6, hatch=7, stain=8, pavers=9)
STYLE = dict(none=0, solid=1, dash=2, short=3, double=4, wide=5, dash_solid=6, tee=7); YELLOW = 16
SURF = dict(asphalt=0, gutter=1, bike=2, concrete=3, plain=4); PSURF = dict(kerb=0, main=1, band=2, tactile=3, concrete=4, bed=5)
def style(s):
    if isinstance(s, int): return s
    y = s.startswith("y_"); return STYLE[s[2:] if y else s] + (YELLOW if y else 0)

class Mesh:
    """Grid strips with named channels. put(P[n,m,3], uv, uv2, col, c0, c1)"""
    def __init__(self): self.v, self.t, self.n = [], [], 0
    def put(self, P, uv, uv2, col, c0=None, c1=None, face=(0, 0, 1)):
        P = np.asarray(P, float); a, b = P.shape[:2]; f = lambda x, k: np.broadcast_to(np.asarray(x, float), (a, b, k)).reshape(-1, k)
        du, dv = np.gradient(P, axis=0), np.gradient(P, axis=1); N = np.cross(du, dv); face = np.asarray(face, float)
        i = np.arange(a * b).reshape(a, b); q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4); tri = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
        flip = (N * face).sum() < 0
        if flip: tri = tri[:, ::-1]; N = -N
        N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
        self.v.append(np.hstack([P.reshape(-1, 3), N.reshape(-1, 3), f(uv, 2), f(uv2, 2), f(col, 4), f(0 if c0 is None else c0, 4), f(0 if c1 is None else c1, 4)])); self.t.append(tri + self.n); self.n += a * b
    def arrays(self):
        V, T = np.vstack(self.v).astype(np.float32), np.vstack(self.t)
        A = V[T][:, :, :3]; ok = np.linalg.norm(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), axis=1) > 1e-7; return V, T[ok].astype(np.uint32)

def glb(path, prims, nodes=None):
    """prims: {name: (V, T)} with V from Mesh.arrays. One mesh and node per name, material slot named the same."""
    B, bv, ac, me, no, ma = bytearray(), [], [], [], [], []
    def acc(a, ty, target, mm=False, norm=False):
        while len(B) % 4: B.append(0)
        bv.append(dict(buffer=0, byteOffset=len(B), byteLength=a.nbytes, target=target)); B.extend(a.tobytes())
        d = dict(bufferView=len(bv) - 1, componentType={"f": 5126, "I": 5125, "B": 5121}[a.dtype.char], count=a.shape[0], type=ty)
        if mm: d["min"], d["max"] = a.min(0).tolist(), a.max(0).tolist()
        if norm: d["normalized"] = True
        ac.append(d); return len(ac) - 1
    for name, (V, T) in prims.items():
        g = lambda i, k: np.ascontiguousarray(V[:, i:i + k], np.float32); sw = lambda a: np.ascontiguousarray(np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1), np.float32)
        at = dict(POSITION=acc(sw(V[:, :3]), "VEC3", 34962, True), NORMAL=acc(sw(V[:, 3:6]), "VEC3", 34962), TEXCOORD_0=acc(g(6, 2), "VEC2", 34962), TEXCOORD_1=acc(g(8, 2), "VEC2", 34962),
                  COLOR_0=acc((np.clip(V[:, 10:14], 0, 1) * 255 + .5).astype(np.uint8), "VEC4", 34962, norm=True))
        if np.abs(V[:, 14:22]).max() > 0:
            for k in range(4): at[f"TEXCOORD_{k + 2}"] = acc(g(14 + 2 * k, 2), "VEC2", 34962)
        ma.append(dict(name=name.split(":")[0])); me.append(dict(name=name, primitives=[dict(attributes=at, indices=acc(T.ravel(), "SCALAR", 34963), material=len(ma) - 1)])); no.append(dict(name=name, mesh=len(me) - 1))
    J = dict(asset=dict(version="2.0", generator="p992 streets"), scene=0, scenes=[dict(nodes=list(range(len(no))))], nodes=no, meshes=me, materials=ma, accessors=ac, bufferViews=bv, buffers=[dict(byteLength=len(B))])
    j = json.dumps(J, separators=(",", ":")).encode(); j += b" " * (-len(j) % 4); B.extend(b"\0" * (-len(B) % 4))
    with open(path, "wb") as f: f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(j) + len(B)) + struct.pack("<II", len(j), 0x4E4F534A) + j + struct.pack("<II", len(B), 0x004E4942) + B)

class Leg:
    """One carriageway piece between two junctions.
    points [[x,y,z]..] centre line; lanes [{w, use, kind}] left to right along the points; lines [style]*(n+1) for the strip borders
    (a style, or [style seen by the left strip, style seen by the right strip]); sides {left,right}: {gutter, kerb, band, path, bed, paint:[[s0,s1,colour]], tint}"""
    def __init__(self, points, lanes, lines, sides=None, crown=.018, u0=None, step=4., seed=0):
        P = np.asarray(points, float); d = np.r_[0, np.cumsum(np.hypot(*np.diff(P[:, :2], axis=0).T))]; n = max(2, int(np.ceil(d[-1] / step)) + 1)
        self.S = d[-1] * np.linspace(0, 1, n); self.d, self.P = d, P; self.L = d[-1]; self.lanes, self.lines, self.crown, self.seed = lanes, lines, crown, seed
        self.sides = {k: {**dict(gutter=.45, kerb=.15, band=1.2, path=2.4, bed=0., paint=[], tint=0.), **((sides or {}).get(k) or {})} for k in ("left", "right")}
        self.W = sum(l["w"] for l in lanes); self.u0 = -self.W / 2 if u0 is None else u0; self.b = self.u0 + np.r_[0, np.cumsum([l["w"] for l in lanes])]; self.drops = {"left": [], "right": []}
    def at(self, s):
        s = np.asarray(s, float); c = np.stack([np.interp(s, self.d, self.P[:, k]) for k in range(3)], -1)
        a, b = np.clip(s - 1.5, 0, self.L), np.clip(s + 1.5, 0, self.L); t = np.stack([np.interp(b, self.d, self.P[:, k]) - np.interp(a, self.d, self.P[:, k]) for k in range(2)], -1); t /= np.linalg.norm(t, axis=-1, keepdims=True); return c, t
    def edge(self, side): return self.b[0] - self.sides["left"]["gutter"] if side == "left" else self.b[-1] + self.sides["right"]["gutter"]
    def z(self, u): return -self.crown * np.abs(np.asarray(u) - (self.b[0] + self.b[-1]) / 2)
    def pos(self, s, u, dz=0.):
        c, t = self.at(s); u, dz = np.broadcast_arrays(np.asarray(u, float), dz); r = np.stack([t[..., 1], -t[..., 0]], -1)
        return np.concatenate([c[..., :2] + r * u[..., None], (c[..., 2] + self.z(u) + dz)[..., None]], -1)
    def cuts(self, lo, hi, extra=()): return np.unique(np.r_[lo, hi, self.S[(self.S > lo + .05) & (self.S < hi - .05)], [e for e in extra if lo < e < hi]])
    def strips(self):
        for side in ("left",): 
            g = self.sides[side]["gutter"]
            if g: yield self.b[0] - g, self.b[0], 1, 0, 0, 0.
        for i, l in enumerate(self.lanes):
            f = lambda k, side: style(self.lines[k][side] if isinstance(self.lines[k], (list, tuple)) else self.lines[k])
            yield self.b[i], self.b[i + 1], SURF[l.get("kind", "asphalt")], f(i, 1), f(i + 1, 0), l.get("use", .7)
        g = self.sides["right"]["gutter"]
        if g: yield self.b[-1], self.b[-1] + g, 1, 0, 0, 0.
    def ed(self, u): return np.minimum(np.asarray(u) - self.edge("left"), self.edge("right") - np.asarray(u))
    def road(self, M):
        for a, b, sc, l0, l1, use in self.strips():
            us = np.unique(np.r_[a, b, [x for x in (self.edge("left") + 1.5, self.edge("right") - 1.5, (self.b[0] + self.b[-1]) / 2) if a + .02 < x < b - .02]])
            s, u = np.meshgrid(self.S, us, indexing="ij"); sty = (l0, l1)
            M.put(self.pos(s, u), np.stack([s, u - a], -1), np.stack([np.full_like(s, b - a), np.minimum(self.ed(u), 2.)], -1), (sty[0] / 255, sty[1] / 255, use, sc / 255))
    def mark(self, M, kind, s0, s1, u0, u1, variant=0, param=0., seed=0., flip=False):
        """Overlay between stations s0..s1 and offsets u0..u1, cut at the strip borders so that lines and wheel tracks run on beneath it."""
        for a, b, sc, l0, l1, use in self.strips():
            lo, hi = max(a, u0), min(b, u1)
            if hi - lo < .01: continue
            mid = (self.b[0] + self.b[-1]) / 2; us = np.unique(np.r_[lo, hi, [x for x in (self.edge("left") + 1.5, self.edge("right") - 1.5, mid) if lo + .01 < x < hi - .01]])
            s, u = np.meshgrid(self.cuts(s0, s1), us, indexing="ij"); mx, my = (u - u0, s - s0) if not flip else (u1 - u, s1 - s)
            M.put(self.pos(s, u), np.stack([s, u - a], -1), np.stack([np.full_like(s, b - a), np.minimum(self.ed(u), 2.)], -1), (l0 / 255, l1 / 255, use, sc / 255), np.stack([mx, my, np.full_like(s, u1 - u0), np.full_like(s, s1 - s0)], -1), (KIND[kind], variant, param, seed))
    def hk(self, side, s):
        h = np.full_like(np.asarray(s, float), self.sides[side]["kerb"])
        for c, half in self.drops[side]: h *= np.clip((np.abs(s - c) - half) / 1.2, .08, 1)
        return h
    def pave(self, M):
        for side, sg in (("left", -1), ("right", 1)):
            q = self.sides[side]
            if q["kerb"] <= 0: continue
            ex = [c + k * (h + j) for c, h in self.drops[side] for k in (-1, 1) for j in (0, 1.2)] + [x for p in q["paint"] for x in (p[0], p[0] + .01, p[1], p[1] + .01)]
            S = self.cuts(0, self.L, ex); e = self.edge(side)
            prof = lambda s, u, dz: self.pos(s, e + sg * u, 0) * [1, 1, 0] + np.stack([0 * s, 0 * s, self.at(s)[0][..., 2] + self.z(e) + dz], -1)
            sweep_side(M, S, prof, lambda s: self.hk(side, s), q, self.seed + (side == "left"), self.drops[side])

def sweep_side(M, S, prof, hk, q, seed, drops=()):
    """Kerb (battered face, rounded nose), band, main paving, back edge down to -0.4 m so that no gap shows beside a building or lawn."""
    K = np.array([[0, 0], [.012, .55], [.03, .86], [.06, .98], [.09, 1.], [.16, 1.]]); h = hk(S)[:, None]
    s = np.broadcast_to(S[:, None], (len(S), len(K))); u = np.broadcast_to(K[:, 0], s.shape); col = np.zeros(s.shape + (4,))
    for a, b, c in q["paint"]: col[(s >= a - 1e-6) & (s <= b + .011), 2] = c / 255
    arc = np.r_[0, np.cumsum(np.hypot(np.diff(K[:, 0]), np.diff(K[:, 1]) * .15))]
    P = prof(s, u, h * K[:, 1]); fv = P[:, 0].mean(0) - P[:, -1].mean(0); fv = np.array([0, 0, 1.])
    M.put(P, np.stack([s, np.broadcast_to(arc, s.shape)], -1), (0, seed), col, face=fv)
    x0 = .16; full = q["kerb"]
    for name, w in (("bed", q["bed"]), ("band", q["band"]), ("main", q["path"])):
        if w <= 0: continue
        us = np.unique(np.r_[x0, min(x0 + w, max(1.5, x0 + .01)), x0 + w]) if x0 < 1.4 else np.array([x0, x0 + w]); us = np.unique(np.r_[us, [2.] if x0 < 2 < x0 + w else []])
        s, u = np.meshgrid(S, us, indexing="ij"); k = np.clip((u - .16) / 1.5, 0, 1); z = h * (1 - k) + full * k + .015 * (u - .16)
        M.put(prof(s, u, z), np.stack([s, u], -1), np.stack([u, np.full_like(u, seed)], -1), (PSURF[name] / 255, q["tint"], 0, 0)); x0 += w
    s = np.broadcast_to(S[:, None], (len(S), 2)); u = np.full(s.shape, x0); P = prof(s, u, np.stack([np.full(len(S), full + .015 * (x0 - .16)), np.full(len(S), -.4)], -1)); cen = prof(S, np.full(len(S), x0 + 1.), 0 * S).mean(0) - P[:, 0].mean(0)
    M.put(P, np.stack([s, u], -1), (3, seed), (PSURF["concrete"] / 255, 0, 0, 0), face=cen * [1, 1, 0])
    for c, half in drops:   # tactile plate on the ramp
        ss = np.linspace(c - half * .85, c + half * .85, 4); s, u = np.meshgrid(ss, [.17, .78], indexing="ij"); hh = hk(ss)[:, None]; k = np.clip((u - .16) / 1.5, 0, 1)
        M.put(prof(s, u, hh * (1 - k) + full * k + .015 * (u - .16) + .006), np.stack([s, u], -1), (1, seed), (PSURF["tactile"] / 255, 0, 0, 0))

def junction(MR, MP, legs, radius=6., narc=12, seed=0):
    """legs: [(Leg, 'start'|'end')]. Their ends must already be trimmed to `trim()`. Builds the asphalt field and the kerb returns with pavements."""
    E = []
    for L, end in legs:
        s = 0. if end == "start" else L.L; o = -1 if end == "start" else 1   # o: +1 the leg runs into the junction
        c, t = L.at(s); out = -t * o; us = sorted({round(float(x), 4) for a, b, *_ in L.strips() for x in (a, b)} | {round(float((L.b[0] + L.b[-1]) / 2), 4)})
        row = L.pos(np.full(len(us), s), np.array(us)); 
        if o < 0: row = row[::-1]                    # ordered left to right for somebody driving INTO the junction
        E.append(dict(L=L, s=s, o=o, out=out, row=row, ang=np.arctan2(out[1], out[0]), left="left" if o > 0 else "right", right="right" if o > 0 else "left"))
    E.sort(key=lambda e: e["ang"]); ring = []; n = len(E)
    for i, e in enumerate(E):                       # counter-clockwise; driving in, the right-hand kerb is the counter-clockwise side
        f = E[(i + 1) % n]; ring.append((e["row"], 0)); A, B = e["row"][-1], f["row"][0]; q, q2 = e["L"].sides[e["right"]], f["L"].sides[f["left"]]
        wid = lambda q: q["bed"] + q["band"] + q["path"] if q["kerb"] > 0 else .6
        arc, nr, outer = corner(A[:2], -e["out"], B[:2], -f["out"], radius, .16 + wid(q), .16 + wid(q2), narc); d = np.r_[0, np.cumsum(np.maximum(np.linalg.norm(np.diff(arc, axis=0), axis=1), 1e-4))]; arc = np.c_[arc, A[2] + (B[2] - A[2]) * d / max(d[-1], 1e-6)]; ring.append((arc, 1))
        if q["kerb"] > 0 and q2["kerb"] > 0:
            S = d; wd = wid(q)
            def prof(s, u, dz, arc=arc, nr=nr, outer=outer, S=S, wd=wd):
                i = lambda y: np.interp(s, S, y); base = np.stack([i(arc[:, 0]) + i(nr[:, 0]) * np.minimum(u, .16), i(arc[:, 1]) + i(nr[:, 1]) * np.minimum(u, .16)], -1); k = np.clip((u - .16) / wd, 0, 1.4)[..., None]
                o = np.stack([i(outer[:, 0]), i(outer[:, 1])], -1); xy = base + (o - base) * k; return np.concatenate([xy, (i(arc[:, 2]) + dz)[..., None]], -1)
            h0, h1 = float(e["L"].hk(e["right"], np.array([e["s"]]))[0]), float(f["L"].hk(f["left"], np.array([f["s"]]))[0])
            sweep_side(MP, S, prof, lambda s, k=q["kerb"], h0=h0, h1=h1, l=S[-1]: np.minimum(k, np.minimum(h0 + np.asarray(s, float) / 1.2 * k, h1 + (l - np.asarray(s, float)) / 1.2 * k)), {**q, "paint": [[0, S[-1], q["corner_paint"]]] if q.get("corner_paint") else []}, seed + i)
    R = np.vstack([r if j == 0 else r[:-0 or None] for j, (r, _) in enumerate(ring)]); K = np.concatenate([np.full(len(r), k) for r, k in ring]); keep = np.r_[True, np.linalg.norm(np.diff(R, axis=0), axis=1) > 1e-3]; K2 = K.copy(); K2[1:] = np.maximum(K[1:], np.where(~keep[1:], K[:-1], 0)); R, K = R[keep], K[keep]
    cen = np.array([*fan_centre(R[:, :2]), R[:, 2].mean() + .03]); R = np.vstack([R, R[:1]]); K = np.r_[K, K[0]]; rad = np.linalg.norm(R[:, :2] - cen[:2], axis=1)
    f = np.array([1, .86, .6, .3, 0.])[None, :, None]; P = cen + (R[:, None] - cen) * f; e = np.minimum(np.where(K > 0, 0, 2.)[:, None] + rad[:, None] * (1 - f[..., 0]), 2.)
    MR.put(P, np.stack([P[..., 0], P[..., 1]], -1), np.stack([np.full(e.shape, 2.), e], -1), (0, 0, .55, SURF["plain"] / 255)); return cen, R

def unfolded(inner, outer, W):
    """Smallest signed corner area of the strip between a kerb line and its back edge; negative = folded. Rows as sweep_side() cuts them."""
    w = np.unique([0, .16 / W, min(1.5 / W, 1), min(2 / W, 1), .5, 1])[:, None, None]; g = inner + (outer - inner) * w; x = lambda u, v: u[..., 0] * v[..., 1] - u[..., 1] * v[..., 0]; d1, d2 = np.diff(g, axis=1), np.diff(g, axis=0)
    return -max(x(d1[k], d2[:, m]).max() for k in (slice(None, -1), slice(1, None)) for m in (slice(None, -1), slice(1, None)))

def corner(A, da, B, db, r, Wa, Wb, n=12):
    """Kerb line from A to B between two arms (da, db: unit vectors into the junction). Returns points, unit normals towards the pavement, and the pavement's back edge.
    Straight kerb, true arc of radius r, straight kerb; where the pavement is deeper than the radius its back edge is one sharp corner, so it cannot fold."""
    side = lambda d, ref: (lambda v: v if v @ ref > 0 else -v)(np.array([-d[1], d[0]])); cr = da[0] * db[1] - da[1] * db[0]; c = float(np.clip(da @ db, -1, 1)); th = np.arccos(c); na, nb = np.array([-da[1], da[0]]) * -1, np.array([-db[1], db[0]])
    if abs(cr) > .05: ka = ((B - A)[0] * -db[1] + (B - A)[1] * db[0]) / (-cr); kb = ((B - A)[0] * -da[1] + (B - A)[1] * da[0]) / (-cr); X = A + da * ka
    ok = abs(cr) > .05 and th < np.radians(155) and ka > .05 and kb > .05 and cr < 0
    if ok:
        Pa, Pb = A + na * Wa, B + nb * Wb; O = Pa + da * (((Pb - Pa)[0] * -db[1] + (Pb - Pa)[1] * db[0]) / (-cr)); oa, ob = (O - Pa) @ da, (O - Pb) @ db; ok = oa > -.02 and ob > -.02
    if ok:
        t = min(r / np.tan(th / 2), ka * .98, kb * .98); re = t * np.tan(th / 2); C = X - da * t + na * re; a0, a1 = (np.arctan2(*(p - C)[::-1]) for p in (X - da * t, X - db * t)); a1 = a0 + (a1 - a0 + np.pi) % (2 * np.pi) - np.pi
        fi = np.linspace(a0, a1, n + 1); arc = C + re * np.stack([np.cos(fi), np.sin(fi)], 1); nn = -(arc - C) / max(re, 1e-6); la, lb = ka - t, kb - t
        sa, sb = (np.unique(np.r_[0, np.clip(o, 0, l), np.linspace(0, l, 3)]) for o, l in ((oa, la), (ob, lb))); inner = np.vstack([A + da * sa[:-1, None], arc, (B + db * sb[:-1, None])[::-1]]); N = np.vstack([np.tile(na, (len(sa) - 1, 1)), nn, np.tile(nb, (len(sb) - 1, 1))])
        mid = arc + nn * np.linspace(Wa, Wb, n + 1)[:, None] if re > max(Wa, Wb) + .05 else np.tile(O, (n + 1, 1)); outer = np.vstack([Pa + da * np.minimum(sa[:-1], max(oa, 0))[:, None], mid, (Pb + db * np.minimum(sb[:-1], max(ob, 0))[:, None])[::-1]]); first = (inner, N, outer)
        if unfolded(inner, outer, Wa) > -1e-6: return first
    # arms nearly in line, or a wide outside bend: two matching smooth curves
    t = np.linspace(0, 1, n + 1)[:, None]; h = lambda P, Q, l: P * (2 * t ** 3 - 3 * t ** 2 + 1) + da * l * (t ** 3 - 2 * t ** 2 + t) + Q * (3 * t ** 2 - 2 * t ** 3) - db * l * (t ** 3 - t ** 2)
    L = np.linalg.norm(B - A); Q0, Q1 = A + na * Wa, B + nb * Wb; Lo = np.linalg.norm(Q1 - Q0); best = None
    for ki, ko in ((1, 1), (.7, .7), (.7, 1.2), (1.2, .7), (.4, .4), (.4, 1), (1, .4), (.4, 0), (0, .4), (0, 0)):   # softest first; the last one is straight
        inner, outer = h(A, B, L * ki), h(Q0, Q1, Lo * ko); f = unfolded(inner, outer, Wa)
        if best is None or f > best[0]: best = (f, inner, outer)
        if f > 1e-4: break
    _, inner, outer = best; N = outer - inner; return inner, N / np.linalg.norm(N, axis=1, keepdims=True), outer

def fan_centre(R):
    """A point that sees the whole outline (counter-clockwise), as far from every edge as possible."""
    a, b = R, np.roll(R, -1, 0); d = b - a; L = np.linalg.norm(d, axis=1); k = L > 1e-6; a, d, L = a[k], d[k], L[k]; m = R.mean(0); s = np.ptp(R, axis=0) / 2; best = m
    for z in (1., .25, .06):
        g = best + np.stack(np.meshgrid(*[np.linspace(-1, 1, 17)] * 2), -1).reshape(-1, 2) * s * z; e = ((d[None, :, 0] * (g[:, None, 1] - a[None, :, 1]) - d[None, :, 1] * (g[:, None, 0] - a[None, :, 0])) / L).min(1); best = g[e.argmax()]
    return best

def trim(half_a, half_b, radius, angle=np.pi / 2, pave=3.8):
    """How far from the crossing of two centre lines the arm with half width half_a must end, next to an arm half_b wide at `angle` (radians).
    pave = depth of the deeper pavement (kerb .16 + bed + band + path). Take the largest value over both neighbours. Arms more than 150 degrees apart need none."""
    return (half_b + half_a * np.cos(angle)) / np.sin(angle) + max(radius, pave) / np.tan(angle / 2)
def pave_pos(L, side, s, x):
    """Point on the pavement of leg L: station s, x metres behind the kerb face. Same formula as sweep_side, so nothing floats or sinks."""
    q = L.sides[side]; e = L.edge(side); sg = -1 if side == "left" else 1; p = L.pos(np.array([float(s)]), np.array([e + sg * x]))[0]; h = float(L.hk(side, np.array([float(s)]))[0]); k = np.clip((x - .16) / 1.5, 0, 1)
    p[2] = L.at(np.array([float(s)]))[0][0, 2] + L.z(e) + h * (1 - k) + q["kerb"] * k + .015 * max(x - .16, 0); return p
