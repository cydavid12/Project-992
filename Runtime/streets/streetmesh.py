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
        f = E[(i + 1) % n]; ring.append((e["row"], 0)); A, B = e["row"][-1], f["row"][0]; da, db = -e["out"], f["out"]; M_ = np.stack([da, -db], 1)
        if abs(np.linalg.det(M_)) > .08:
            k = np.linalg.solve(M_, B[:2] - A[:2]); X = A[:2] + da * k[0]
            tt = np.linspace(0, 1, narc + 1)[:, None]; w = 2 * (1 - tt) * tt * .7; den = (1 - tt) ** 2 + w + tt ** 2; arc = ((1 - tt) ** 2 * A[:2] + w * X + tt ** 2 * B[:2]) / den
        else: tt = np.linspace(0, 1, 5)[:, None]; arc = A[:2] * (1 - tt) + B[:2] * tt
        z = A[2] + (B[2] - A[2]) * np.linspace(0, 1, len(arc)); arc = np.c_[arc, z]; ring.append((arc, 1))
        q, q2 = e["L"].sides[e["right"]], f["L"].sides[f["left"]]
        if q["kerb"] > 0 and q2["kerb"] > 0:
            S = np.r_[0, np.cumsum(np.linalg.norm(np.diff(arc[:, :2], axis=0), axis=1))]; t = np.gradient(arc[:, :2], axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); nr = np.stack([t[:, 1], -t[:, 0]], 1); nr[0] = [-e["out"][1], e["out"][0]] if np.dot(nr[0], [-e["out"][1], e["out"][0]]) > 0 else [e["out"][1], -e["out"][0]]
            cen = np.mean([x["row"].mean(0)[:2] for x in E], 0)
            if np.dot(nr[len(nr) // 2], arc[len(arc) // 2, :2] - cen) < 0: nr = -nr
            W = .16 + q["bed"] + q["band"] + q["path"]; W2 = .16 + q2["bed"] + q2["band"] + q2["path"]; lat = lambda out, ref: (lambda v: v if np.dot(v, ref) > 0 else -v)(np.array([-out[1], out[0]]))
            ra, rb = lat(e["out"], nr[0]), lat(f["out"], nr[-1]); nr[0], nr[-1] = ra, rb; a0, b0 = A[:2] + ra * W, B[:2] + rb * W2; m = len(arc) // 2
            det = np.stack([da, -db], 1); O = a0 + da * np.linalg.solve(det, b0 - a0)[0] if abs(np.linalg.det(det)) > .08 else (a0 + b0) / 2
            tt = np.linspace(0, 1, len(arc)); outer = np.where(tt[:, None] < .5, a0 + (O - a0) * np.clip(tt[:, None] * 2, 0, 1), O + (b0 - O) * np.clip(tt[:, None] * 2 - 1, 0, 1)); wd = q["path"] + q["band"] + q["bed"]
            def prof(s, u, dz, arc=arc, nr=nr, outer=outer, S=S, wd=wd):
                i = lambda y: np.interp(s, S, y); base = np.stack([i(arc[:, 0]) + i(nr[:, 0]) * np.minimum(u, .16), i(arc[:, 1]) + i(nr[:, 1]) * np.minimum(u, .16)], -1); k = np.clip((u - .16) / wd, 0, 1.4)[..., None]
                o = np.stack([i(outer[:, 0]), i(outer[:, 1])], -1); xy = base + (o - base) * k; return np.concatenate([xy, (i(arc[:, 2]) + dz)[..., None]], -1)
            h0, h1 = float(e["L"].hk(e["right"], np.array([e["s"]]))[0]), float(f["L"].hk(f["left"], np.array([f["s"]]))[0])
            sweep_side(MP, S, prof, lambda s, k=q["kerb"], h0=h0, h1=h1, l=S[-1]: np.minimum(k, np.minimum(h0 + np.asarray(s, float) / 1.2 * k, h1 + (l - np.asarray(s, float)) / 1.2 * k)), {**q, "paint": [[0, S[-1], q["corner_paint"]]] if q.get("corner_paint") else []}, seed + i)
    R = np.vstack([r if j == 0 else r[:-0 or None] for j, (r, _) in enumerate(ring)]); K = np.concatenate([np.full(len(r), k) for r, k in ring]); keep = np.r_[True, np.linalg.norm(np.diff(R, axis=0), axis=1) > 1e-3]; K2 = K.copy(); K2[1:] = np.maximum(K[1:], np.where(~keep[1:], K[:-1], 0)); R, K = R[keep], K[keep]
    cen = np.array([*R[:, :2].mean(0), R[:, 2].mean() + .03]); R = np.vstack([R, R[:1]]); K = np.r_[K, K[0]]; rad = np.linalg.norm(R[:, :2] - cen[:2], axis=1)
    f = np.array([1, .86, .6, .3, 0.])[None, :, None]; P = cen + (R[:, None] - cen) * f; e = np.minimum(np.where(K > 0, 0, 2.)[:, None] + rad[:, None] * (1 - f[..., 0]), 2.)
    MR.put(P, np.stack([P[..., 0], P[..., 1]], -1), np.stack([np.full(e.shape, 2.), e], -1), (0, 0, .55, SURF["plain"] / 255)); return cen, R

def trim(half_a, half_b, radius, angle=np.pi / 2):
    """Distance from the crossing of two centre lines to the end of the leg with half width half_a's neighbour half_b."""
    return (half_b + radius) / max(np.sin(angle), .3)

def pave_pos(L, side, s, x):
    """Point on the pavement of leg L: station s, x metres behind the kerb face. Same formula as sweep_side, so nothing floats or sinks."""
    q = L.sides[side]; e = L.edge(side); sg = -1 if side == "left" else 1; p = L.pos(np.array([float(s)]), np.array([e + sg * x]))[0]; h = float(L.hk(side, np.array([float(s)]))[0]); k = np.clip((x - .16) / 1.5, 0, 1)
    p[2] = L.at(np.array([float(s)]))[0][0, 2] + L.z(e) + h * (1 - k) + q["kerb"] * k + .015 * max(x - .16, 0); return p
