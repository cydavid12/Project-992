"""The known towers of Miami seen from the street: the same forms as the far skyline (Runtime/skyline/known.py draws both), built with the parts of the tower kit. What is one flat wall out there has
windows with rooms, slabs, rails, fins and a street floor here. Outline, height, paint and glass come from that one file, so nothing changes shape when the near level comes.
Houses of the city factory that stand on such a lot are left out (`also`). Off: P992_KNOWN=0 while building."""
import gzip, importlib.util, json, math, os, random, zlib
import numpy as np
from shapely.geometry import Point, Polygon
from . import tower as T
from fx.roads import clear
from .tower import House, Kit, NEAR, PAINT, PRECAST, METAL, ROOF, LOUVRE, SOFFIT, kind, row, lin
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); FAR = os.path.join(ROOT, "Runtime/skyline"); REACH = 650.0
_s = importlib.util.spec_from_file_location("p992_known", os.path.join(FAR, "known.py")); K = importlib.util.module_from_spec(_s); _s.loader.exec_module(K)
COAT = [(.13, .18, .215), (.10, .185, .175), (.15, .13, .105), (.085, .185, .29), (.07, .21, .23), (.28, .33, .365), (.24, .15, .095), (.04, .05, .06)]      # COATS in Runtime/skyline/facade.gdshader
GEL = {1: (1.0, .72, .42), 2: (.86, .94, 1.0), 3: (.22, .45, 1.0), 4: (.95, .14, .70), 5: (.08, .85, .80), 6: (1.0, .52, .16), 7: (1.0, .72, .42), 8: (.72, .86, 1.0), 9: (.9, .2, .75), 10: (.10, .35, 1.0), 12: (.9, .2, .5)}
UNBUILT = ["f875a9e2"]      # drawn on the map with its planned height, still an empty lot in December 2026
MODELS = {9396621, 25312625, 290629021, 314061996}      # these have a finer model of their own: Runtime/venue/miami
_way = []


def way():
    if not _way: l = np.array(json.load(open(os.path.join(ROOT, "Runtime/director/paths/miami.json")))["line"]); _way.append(np.c_[l[::2, 0], -l[::2, 2]])
    return _way[0]


class Near:
    """Takes the same calls as Tower in Runtime/skyline/model.py and builds them with the kit. East and north in metres of the place, heights above the skyline's ground."""
    def __init__(self, S, code, seed):
        self.S, self.kit, self.r = S, Kit(S.m, seed), random.Random(seed); self.paint = np.array(code[0]); self.coat = code[1]; self.top = 0.0; self.lift = 1.4 - S.origin[1]; w = way(); self.w = w[np.hypot(*(w - S.o).T) < 1500]; self.vol = 0
        self.edge = []      # crown rings for the lamps

    def colour(self, p): self.paint = np.array(p)
    def white(self, k=.63): return [float(min(v * k, .80)) for v in self.paint] + [1.0]
    def local(self, p): a = np.asarray(p, float); return np.stack([a[:, 0] - self.S.o[0], -(a[:, 1] - self.S.o[1])], 1)

    def sides(self, ring):
        """Level and distance of every side: None where the drive never sees it."""
        lv, near = [], []
        for a, b in zip(ring, np.roll(ring, -1, 0)):
            d = b - a; n = np.array([d[1], -d[0]]) / max(np.hypot(*d), 1e-6); v = self.w - (a + b) / 2; f = v @ n > 1.0; q = float(np.hypot(*v[f].T).min()) if f.any() else 9e3; near.append(q); lv.append(None if q > 1400 else 0 if q < 260 else 1 if q < 700 else 2)
        return lv, near

    def solid(self, p, z0, z1, mat, col):
        ring = K.ccw(p); L = self.local(ring); H = House(self.kit, L, z0, 0, 1, 0, z1, *self.sides(ring), None); H.roof = z0; self.S.m.lod = (0, 3)
        for c in H.ch: self.kit.sheet(c, "tower_solid", 0, c.L, z0, z1, 0.0, kind(col, mat))
        self.kit.lid(L, z1, kind(col, mat if mat != LOUVRE else ROOF)); self.kit.lid(L, z0, kind(col, mat if mat != LOUVRE else PAINT), -1.0)

    def sunk(self, p):
        """How far down a wall must go to stand in the ground of its own lot."""
        from .foot import lowest
        return lowest(self.S, self.local(K.ccw(p)))

    def block(self, p, z0, z1, layer):
        if z1 - z0 < .5 or p.is_empty or p.area < 4 or p.geom_type != "Polygon": return
        ground = z0 < .5; a, b = (0.0 if ground else z0 + self.lift), z1 + self.lift; self.vol += 1; p = clear(Polygon(p.exterior))
        a_ = self.sunk(p) if ground else a
        if layer == K.PLANT: self.solid(p, a_, b, LOUVRE, lin("#9a9d9d")); return
        if layer == K.WHITE or b - a < 3.0:
            self.solid(p, a_, b, PAINT, self.white()); return
        fh = 4.0 if layer in (K.CURTAIN, K.FINS, K.RIBBON, K.PRECAST) else 3.2; deep = 1.45 if layer in (K.SLABS, K.WAVE, K.GLASSY) and b - a > 6 else 0.0
        q = p.simplify(.35 if deep else .1); q = K.less(q, deep) if deep else q; ring = K.ccw(q); g = min(5.6, b - a) if ground and b > 3 else 0.0; n = max(1, int(round((b - a - g) / fh))) if b - a - g > 2 else 0
        H = House(self.kit, self.local(ring), a, g, (b - a - g) / max(n, 1), n, b, *self.sides(ring), None); H.roof = b
        if n: self.face(H, layer, deep)
        col = self.white(); self.S.m.lod = (0, 3); roof = kind(lin("#8f8d88"), ROOF); self.kit.lid(H.ring, b, roof)
        if not ground: self.kit.lid(H.ring, a, kind(self.white(.58), SOFFIT), -1.0)
        if n and layer != K.GARAGE: H.ledge(b - .25, b + .55, .12 + deep * .5, col)
        if g: T.foot(H, self.r, {"family": "parking" if layer == K.GARAGE else "condo_glass", "tower": True}, self.S, col)
        if layer != K.GARAGE and b > 60: self.edge.append((b, p))

    def face(self, H, layer, D):
        """The wall pictures of the far skyline as rows of the tower kit."""
        r, k = self.r, self.kit; white = self.white(); F = [min(v * 1.05 + .012, .3) for v in COAT[self.coat]]; fr = [.26, .27, .28]; fh = H.fh; zs = H.z0 + H.g + fh * np.arange(H.n); g0 = H.z0 + H.g; met = kind([.55 * v for v in self.paint], METAL)
        zs = zs[1:] if len(zs) and zs[0] < .5 else zs
        if layer == K.GARAGE: T.parking(H, r, {}, below=self.white(.6)); return
        blank = row(4.0, fh, a=.5, b=.5, lo=1.0, hi=1.0, streak=.4)
        for c in H.ch:
            lv = H.level(c)
            if lv is None: H.closed(c, g0, H.top, [v * .55 for v in white[:3]] + [1.0]); continue
            if c.L < 1.0 and not D: H.wall(c, 0, c.L, g0, H.top, blank, white, lambda s: s / 4.0); continue
            bay = {K.CURTAIN: 1.6, K.FINS: 3.2, K.SLABS: 4.0, K.GLASSY: 4.0, K.WAVE: 4.0, K.STACKS: 4.0, K.STUCCO: 4.0, K.RIBBON: 4.0, K.PRECAST: 2.0, K.FRAMES: 4.0}[layer]; nb, bw = H.grid(c, bay); u = lambda s, bw=bw: s / bw; full = dict(rec=.10, lo=0.0, hi=fh - .28, n=3, mull=.05, F=F, frame=fr, slab=.22, streak=.3)
            if D:                         # a slab round every floor; the outline of the map is its edge
                H.wall(c, 0, c.L, g0, H.top, row(bw, fh, D=D, rail=0, **full), white, u, far=row(bw, fh, D=D, rail=1, **full)); q0 = r.random() * 6
                f = (lambda s, z: D * (.80 + .42 * np.sin(s * .19 + z * .05 + q0) * np.sin(z * .021 + 1.0))) if layer == K.WAVE else D
                H.balconies(c, 0, c.L, zs, f, white, 1, [.62, .80, .82], wrap=True, th=.34 if layer != K.GLASSY else .24, step=6.0 if layer == K.WAVE else None)
                if layer != K.WAVE and lv != 2 and c.L > 10: k.m.lod = NEAR; [k.block(c, x - .09, x + .09, float(zs[0]), H.top, 0.0, D - .03, kind(white, PAINT), "fe") for x in np.linspace(0, c.L, max(2, int(round(c.L / (9.0 if layer == K.SLABS else 17.0)))) + 1)[1:-1]]
            elif layer in (K.CURTAIN, K.FINS):
                H.wall(c, 0, c.L, g0, H.top, row(bw, fh, rec=.05 if layer == K.CURTAIN else .14, n=1 if layer == K.CURTAIN else 2, lo=0.0, hi=fh, streak=.12, mull=.06, sp=.26, F=F, rough=.04, frame=fr, use=1, second=[v * .5 for v in F]), met, u)
                if layer == K.FINS and lv != 2 and c.L > 3: k.m.lod = NEAR; [k.block(c, x - .22, x + .22, g0, H.top, 0.0, .42, kind(white, PAINT), "fe") for x in np.clip(np.arange(nb + 1) * bw, .22, c.L - .22)]; k.m.lod = (1, 1); [k.block(c, x - .22, x + .22, g0, H.top, 0.0, .42, kind(white, PAINT), "f") for x in np.clip(np.arange(nb + 1) * bw, .22, c.L - .22)]
            elif layer == K.RIBBON: H.wall(c, 0, c.L, g0, H.top, row(bw, fh, a=0.0, b=1.0, lo=1.7, hi=fh - .28, rec=.32, n=3, mull=.05, F=F, frame=fr, use=1, streak=.4), white, u)
            elif layer == K.PRECAST: H.wall(c, 0, c.L, g0, H.top, row(bw, fh, a=.2, b=.8, lo=1.0, hi=3.2, rec=.45, n=1, F=F, frame=fr, use=1, panel=(2.0, fh / 3), streak=.6, speck=.1), self.white(.46), u)
            elif layer == K.FRAMES:
                H.wall(c, 0, c.L, g0, H.top, row(bw, fh, **full), white, u)
                if lv != 2 and c.L > 5:
                    for lod in (NEAR, (1, 1)): k.m.lod = lod; [k.block(c, x - .4, x + .4, g0, H.top, 0.0, .9, kind(white, PAINT), "fe") for x in np.clip(np.arange(0, nb + 1, 2) * bw, .4, c.L - .4)]; k.block(c, 0, c.L, zs[::2], zs[::2] + .6, 0.0, .9, kind(white, PAINT), "ftb")
            else:
                pat = "BBWGWPBBPB" if layer == K.STACKS else "WBWW"; q = T.spread(pat, nb) if c.L > 7 else ["W"] * nb; i = 0
                R = {"B": (row(bw, fh, D=1.3, rail=0, **full), row(bw, fh, D=1.3, rail=1, **full)), "G": (row(bw, fh, **full),) * 2, "P": (row(bw, fh, a=.18, b=.82, lo=.9, hi=2.6, rec=.2, n=2, F=F, frame=fr, streak=.8),) * 2, "W": (row(bw, fh, a=.24, b=.76, lo=.9, hi=2.45, rec=.2, n=2, F=F, frame=fr, streak=.8),) * 2}
                while i < nb:
                    j = i
                    while j < nb and q[j] == q[i]: j += 1
                    H.wall(c, i * bw, j * bw, g0, H.top, R[q[i]][0], white, u, far=R[q[i]][1])
                    if q[i] == "B": H.balconies(c, i * bw, j * bw, zs, 1.3, white, 1, [.62, .80, .82], th=.28)
                    i = j

    def wall(self, lower, upper, z0, z1, layer, smooth=False):
        """A leaning wall: a pile of upright floors, each on its own outline, as such a house is really built."""
        lower, upper = np.asarray(lower, float), np.asarray(upper, float); go = float(np.hypot(*(upper - lower).T).max())
        if layer == K.WHITE or z1 - z0 < 3.0:      # smooth skin
            A, B = self.local(lower), self.local(upper); a, b = z0 + self.lift, z1 + self.lift; k = np.roll(np.arange(len(A)), -1); t = A[k] - A; n = np.stack([-t[:, 1], np.full(len(t), .3 if go > 1 else 0), t[:, 0]], 1); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-6)[:, None]; self.S.m.lod = (0, 3); y = np.ones(len(A))
            P = np.stack([np.c_[A[:, 0], y * a, A[:, 1]], np.c_[A[k][:, 0], y * a, A[k][:, 1]], np.c_[B[k][:, 0], y * b, B[k][:, 1]], np.c_[B[:, 0], y * b, B[:, 1]]], 1); self.kit.quads("tower_solid", P, n, np.array([(0, a), (1, a), (1, b), (0, b)], float), np.array([9.0, a]), kind(self.white(), PAINT)); return
        fh = 4.0 if layer in (K.CURTAIN, K.FINS, K.RIBBON, K.PRECAST) else 3.2; m = max(1, min(int(math.ceil(go / .9)), int((z1 - z0) / fh / 2)))
        for i in range(m): s = (i + .5) / m; q = Polygon(lower * (1 - s) + upper * s).buffer(0); self.block(q if q.geom_type == "Polygon" else max(q.geoms, key=lambda g: g.area), z0 + (z1 - z0) * i / m, z0 + (z1 - z0) * (i + 1) / m, layer)

    def soffit(self, p, z): pass      # every block has its underside

    def beam(self, a, b, w, layer=None):
        P = [np.array([q[0] - self.S.o[0], q[2] + (self.lift if q[2] > .5 else 0), -(q[1] - self.S.o[1])]) for q in (a, b)]; d = P[1] - P[0]; L = np.linalg.norm(d)
        if L < .3: return
        d /= L; s = np.cross(d, (0, 1.0, 0)); s = np.array([1.0, 0, 0]) if np.linalg.norm(s) < .1 else s / np.linalg.norm(s); t = np.cross(s, d); h = w / 2; self.S.m.lod = (0, 3)
        for x, y in ((s, t), (t, -s), (-s, -t), (-t, s)): self.kit.quads("tower_solid", [[P[0] + x * h - y * h, P[0] + x * h + y * h, P[1] + x * h + y * h, P[1] + x * h - y * h]], x, np.array([(0, 0), (w, 0), (w, L), (0, L)], float), np.array([9.0, 9.0]), kind(self.white(), PAINT))

    def lamp(self, x, y, z, candela, kind_): self.S.m.lod = (0, 3); self.S.m.box("lamp", np.array([x - self.S.o[0], z + self.lift, -(y - self.S.o[1])]), (.5, .5, .5), lin("#ff2412"), uv2=(.6, 0))
    def mast(self, x, y, z0, z1, width): p = (x - self.S.o[0], -(y - self.S.o[1])); self.S.m.lod = (0, 2); self.S.m.cyl("tower_solid", (p[0], z0 + self.lift, p[1]), (p[0], z1 + self.lift, p[1]), width * .3, width * .15, kind(lin("#c9c9c6"), METAL), 6, (0, 0))

    def crown(self, night, h):
        """Lamps along the top edges, in the colour the house has from afar. The tiers of the floodlit houses carry a band each."""
        if night not in GEL or not self.edge: return
        hue = list(GEL[night]) + [1.0]; top = max(z for z, _ in self.edge); done = set()
        for z, p in self.edge:
            if (z < top - 1 and night not in (7, 8, 9, 10)) or round(z) in done: continue
            done.add(round(z)); ring = K.ccw(p.buffer(.35).simplify(.4)); L = self.local(ring); self.S.m.lod = (0, 3)
            for c in T.chains(L): self.kit.sheet(c, "lamp", 0, c.L, z - .55, z - .1, 0.0, hue, U2=lambda a, b: np.broadcast_to(np.array([.35, 0.0]), (*np.shape(a), 4, 2)))


def build(S, P):
    i, t = P["num"], P["t"]; form, h, layer, paint, coat, night = K.KNOWN[i]; h = h or t["h"]; b = Near(S, (paint, coat), 1 + zlib.crc32(str(i).encode()) % 249); top = form(b, t, h, layer); b.crown(night, h)
    if top is not None and h > 60:      # two red lamps on what is over 60 m, as the far tower has them
        q = np.asarray(top.minimum_rotated_rectangle.exterior.coords)[:3]; [b.lamp(*(np.mean(q, 0) * .16 + q[k] * .84), h + 1.5, 160.0, 0) for k in (0, 2)]
    S.H = h


class Site(T.Site):
    def __init__(self, b, street, spec, signs):
        super().__init__(b, street, spec, signs); c = spec["c"]; self.o = np.array(c, float); self.origin = [float(c[0]), float(b["base"]), float(-c[1])]; self.tile = [math.floor(c[0] / 256), math.floor(-c[1] / 256)]


def records():
    J = json.load(gzip.open(os.path.join(FAR, "towers.json.gz"), "rt")); more = {t["id"]: t for t in K.DATA["towers"]}; return {**{t["id"]: t for t in J["towers"] if t["id"] in K.KNOWN and t["id"] not in more}, **more}


def auto(B, taken=()):
    """Specifications of the known towers the drive passes within REACH, by the house of the map they stand for; that house and all others on the lot are left out of the city."""
    if os.environ.get("P992_KNOWN") == "0": return {}
    from shapely.strtree import STRtree
    ids = list(B); tree = STRtree([Point(np.mean(np.asarray(B[i]["footprint"], float)[:, :2], 0)) for i in ids]); out = {}
    for n, t in records().items():
        if n in MODELS: continue
        lot = [K.poly(q["ring"]).buffer(1.5) for q in t["body"]]; c = np.asarray(K.tall(t).centroid.coords[0]); d = float(np.hypot(*(way() - c).T).min())
        if d > REACH: continue
        hit = sorted({ids[k] for q in lot for k in tree.query(q) if q.covers(tree.geometries[k]) or Polygon(np.asarray(B[ids[k]]["footprint"], float)[:, :2]).buffer(0).intersection(q).area > 0}, key=lambda i: -B[i]["top"])
        hit = [i for i in hit if not any(i.startswith(x) for x in taken)]; mine = [i for i in hit if "#" not in i]
        # no upper volumes for the foot: they begin on a roof, and a tower at km 12.5 hung 43 m over its lot
        if mine: b = dict(B[mine[0]])
        else: k = int(np.argmin([1e9 if "#" in i else np.hypot(*(np.asarray(B[i]["footprint"][0][:2]) - c)) for i in ids])); b = dict(id="known-%d" % n, base=B[ids[k]]["base"], roof=B[ids[k]]["base"] + t["h"], top=B[ids[k]]["base"] + t["h"], storeys=int(t["h"] / 3.2), ground_storey=5.0, storey=3.2, style="condo", tile=[0, 0], footprint=np.asarray(t["body"][0]["ring"]).tolist()); B[b["id"]] = b
        out[b["id"]] = dict(site=Site, make=build, name="", num=n, t=t, c=c.tolist(), also=[i for i in hit if i != b["id"]], dist=d)
    return out
