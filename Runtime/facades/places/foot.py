"""Street level of the towers and old houses of downtown and Brickell, the part that fills the picture of the chase camera. A long side is a row of bays between stone piers, and no two neighbours are alike:
shops, cafes, a lobby behind a portal with doors, a bank hall, louvres with the fire connection beside them, service doors, the mouth of the garage, a planted stone field. In front of them, only where the lot
leaves room for people to pass: hedges in long troughs with a seat, tables, a canopy over the drive on posts, bollards. Names are invented. Drawn from the house's id alone."""
import math
import numpy as np
from fx.mesh import lin
from fx.parts import rnd, dark
from fx import street as st, neon as nn
from fx.roads import room, near as road, GROUND, HOUSES
from . import tower as T
from .tower import NEAR, PAINT, PRECAST, STONE, METAL, SOFFIT, BRIGHT, LOUVRE, kind, row

FINE = (0, 0)
STONES = ["#b9ab95", "#8d8579", "#c9bda8", "#6f6a66", "#66625e", "#d9d2c4", "#e4dfd4", "#9a8f86", "#a58c78", "#56585b", "#cfc6b4", "#7e8482"]
GOODS = ["PHARMACY", "DELI", "FLOWERS", "BAKERY", "CIGARS", "MARKET", "WINE ROOM", "BOOKS", "PRINT SHOP", "JUICE LAB", "HARDWARE", "PAPER & INK", "PET SUPPLY", "GELATO"]
WEAR = ["TAILOR", "SHOES", "OPTICA", "SARTORIA LUME", "LINEN HOUSE", "MODA NORTE", "WATCHES", "SWIM CO", "ATELIER 9", "LUGGAGE"]
DESK = ["TRAVEL", "REALTY", "NOTARY", "DENTAL", "TITLE & ESCROW", "CREDIT UNION", "LAW OFFICE", "PILATES"]
EAT = ["CAFE", "CAFE BRISA", "SUSHI", "TAQUERIA", "CEVICHERIA", "PANE", "ESPRESSO BAR", "LA ESQUINA", "NOODLES", "TAPAS", "BISTRO SOL", "GRILL"]
HOUSE = ["ALAMAR", "TORRE NOVA", "MERIDIEL", "THE CORDELL", "PALISADE", "ONE CORALIS", "BAYLINE", "SOLANA PLACE", "VENTANA", "THE ARDEN", "CASA ALTA", "MARLOWE", "NORTHLIGHT", "ISLA VERDE", "KESTREL", "THE LANTERN"]
BANK = ["BANCO MAREA", "FIRST TIDEWATER", "GULFSTONE TRUST", "CORAL SAVINGS", "BISMARINE BANK", "PELICAN CREDIT"]
CANVAS = ["#1f3b32", "#4e2220", "#22324a", "#c9b98f", "#2c2c2c", "#e9e4d6", "#75624c", "#3a5a62"]


class Front:
    """What one side needs: its chain, the plane of the glass and the way back to the ground of the place."""
    def __init__(self, H, S, c, rb, low): self.H, self.S, self.K, self.c, self.rb, self.low, self.z = H, S, H.K, c, rb, low, H.z0

    def ground(self, s, d):
        """Height of the pavement above the foot of the house, d metres out at s. Without the prepared district: level."""
        if not GROUND: return 0.0
        p = self.c.at(np.atleast_1d(np.asarray(s, float)), np.atleast_1d(np.asarray(d, float))); q = np.stack([p[:, 0] + self.S.o[0], self.S.o[1] - p[:, 1]], 1); return GROUND[0].H(q) + GROUND[0].kerb_h(q) - self.S.origin[1]

    def free(self, a, b, most):
        """Metres in front of a..b that belong to nobody: neither road nor another house."""
        q = self.c.at(np.linspace(a, b, max(3, int((b - a) / 2.5))), np.zeros(max(3, int((b - a) / 2.5)))); n = self.c.nrm((a + b) / 2); P = np.stack([q[:, 0] + self.S.o[0], self.S.o[1] - q[:, 1]], 1); out = np.array([n[0], -n[1]]); f = room(P, out, most)
        if HOUSES and f > 1:
            import shapely
            line = shapely.MultiPoint(np.concatenate([P + out * d for d in np.arange(1.0, f + .1, 1.0)])); near = [i for i in HOUSES[0].query(line) if HOUSES[1][i] != self.S.id]
            for i in near: f = min(f, max(0.0, float(shapely.distance(HOUSES[0].geometries[i], shapely.MultiPoint(P))) - .5)) if HOUSES[0].geometries[i].intersects(line) else f
        return float(f)

    def floor(self, a, b, h):
        """The floor of a bay lies level with the pavement before it, as shops have it, though the house has one height for all: up to 1.6 m lower, or higher as long as a door still fits. Returns the height of the bay."""
        z0 = self.H.z0; g = float(np.max(self.ground([a, (a + b) / 2, b], [.4 - self.rb] * 3))) + .03 if GROUND else z0; self.z = min(max(g, z0 - 1.6), z0 + max(0.0, min(.8, h - 2.9))); self.buried = g - self.z > .3; return h + z0 - self.z

    def clear(self, a, b, d):
        """Whether a thing d metres out between a and b stands off every road (with its 1.5 m) and off other houses. free() looks straight out only; a road that comes in at an angle is met at the end of a side."""
        import shapely
        q = self.c.at(np.linspace(a, b, max(2, int((b - a) / 1.5) + 1)), np.full(max(2, int((b - a) / 1.5) + 1), float(d))); P = shapely.MultiPoint(np.stack([q[:, 0] + self.S.o[0], self.S.o[1] - q[:, 1]], 1)).buffer(.35); r = road(P)
        if r is not None and r.intersects(P): return False
        return not HOUSES or not any(HOUSES[1][i] != self.S.id for i in HOUSES[0].query(P, predicate="intersects"))

    def wall(self, a, b, z0, z1, r, col, d=None, lod=None):
        """tower_face for these bays alone: r is a row whose storey is z1 - z0 high; a..b holds whole bays."""
        K = self.K; w = T.ROWS[r][0]; h = z1 - z0; d = -self.rb if d is None else d
        for l, e in ((lod or NEAR, .5 if lod and lod[0] >= 1 else 0.0),) + (((1, 1), .5),) * (lod is None): K.m.lod = l; K.sheet(self.c, "tower_face", a, b, z0, z1, d, list(col[:3]) + [K.seed], u=lambda s: (s - a) / w, v=lambda z: (z - z0) / h, wrap=True, U2=lambda p, t: np.stack([np.stack([np.full_like(p, r + e), q], -1) for q in (p, p, t, t)], 2))

    def pane(self, a, b, lo, hi, seed, n, trade, d, door=False):
        """Shop or hall glass with a room behind (vitrine.gdshader)."""
        K = self.K; K.m.lod = NEAR; K.sheet(self.c, "vitrine", a, b, lo, hi, d, [seed, min(n, 15) / 16.0, trade, 0.0 if door else 1.0], u=lambda s: (s - a) / (b - a), v=lambda z: (z - lo) / (hi - lo), U2=lambda p, t: np.broadcast_to(np.array([b - a, hi - lo]), p.shape + (4, 2)))

    def text(self, s, z, d, txt, h, col, style=None, font="BebasNeue-Regular", spacing=3):
        S = self.S
        if S.signs is None: return
        q = self.c.at(np.array([s - .5, s + .5]), np.array([d, d])); e = q[1] - q[0]; e /= np.hypot(*e); m = q.mean(0); right = np.array([e[0], 0, e[1]])
        k = len(self.K.m.parts)
        nn.lettering(self.K.m, S.signs, txt, np.array([m[0], z, m[1]]), right, np.array([0, 1.0, 0]), h, col, neon=False, style=style, font=font, px=40, spacing=spacing)
        for j in range(k, len(self.K.m.parts)): v = self.K.m.parts[j]; self.K.m.parts[j] = (v[0], (v[1][0], min(v[1][1], 1)), *v[2:])      # nobody reads a shop's name from 620 m

    def lamps(self, a, b, d, z, n, size=.09, power=.6, col="#ffe2b4"):
        K = self.K; K.m.lod = NEAR
        for x in self.c.at(np.linspace(a, b, n + 2)[1:-1], np.full(n, d)): K.m.quad("lamp", np.array([(x[0] - size, z, x[1] - size), (x[0] + size, z, x[1] - size), (x[0] + size, z, x[1] + size), (x[0] - size, z, x[1] + size)]), lin(col), uv2=(power, 0))

    def posts(self, S_, d, z0, z1, r, col, n=10):
        p = self.c.at(np.asarray(S_, float), np.full(len(S_), float(d)))
        for q in p: self.K.m.cyl("tower_solid", (q[0], z0, q[1]), (q[0], z1, q[1]), r, r, col, n, (0, 0))

    # ------------------------------------------------ bays: a..b clear between the piers, z heights above the foot, h height of the street storey
    def doorleaf(self, a, w, d, met, h=2.4, two=False):
        """Glass door in a steel frame, with its pull."""
        if min(self.H.near[i] for i in self.c.ids) > 50: return
        K, c = self.K, self.c; K.m.lod = NEAR; z0 = self.z
        for x in (a, a + w): K.block(c, x - .035, x + .035, z0, z0 + h, d - .02, d + .07, met, "fe")
        K.block(c, a - .035, a + w + .035, z0 + h, z0 + h + .09, d - .02, d + .07, met, "fb"); K.m.lod = FINE
        if two: K.block(c, a + w / 2 - .03, a + w / 2 + .03, z0, z0 + h, d - .02, d + .06, met, "f")
        for x in ((a + w / 2 - .14, a + w / 2 + .1) if two else (a + w - .2,)): K.block(c, x, x + .035, z0 + .8, z0 + 1.6, d + .06, d + .11, kind(lin("#c8ccd0"), BRIGHT), "f")

    def shop(self, a, b, h, r, st_, fr, look):
        """Display windows on a stall riser, a door, the name on its board; canvas, metal or nothing above them."""
        K, c, z0, d = self.K, self.c, self.z, -self.rb; q = r.random(); eat = look == "cafe"; trade = .62 if eat or q < .4 else .2 if q < .72 else .9; name = r.choice(EAT if eat else GOODS if trade == .62 else WEAR if trade < .5 else DESK); sill = r.choice([.18, .45, .45, .6]); board = r.choice(["#1f2a33", "#2f2f2f", "#47201e", "#234436", "#5f5240", "#33475a", "#e9e6dc", "#d8cfbb", "#6a3a2c", "#18424a", "#101214"]); col = lin(board)
        hi = min(max(h - .95, min(h - .4, 2.2)), 3.0 + r.uniform(-.2, .3)); left = r.random() < .5; w = 1.0; da = a + .16 if left else b - .16 - w; seed = r.randrange(1, 250) / 255.0; ga, gb = (a, b)
        if b - a < 2.4: self.pane(a, b, z0 + .02, z0 + hi, seed, 1, trade, d); K.m.lod = NEAR
        else:
            ga, gb = (da + w + .1, b) if left else (a, da - .1); self.pane(ga, gb, z0 + sill, z0 + hi, seed, max(1, round((gb - ga) / 1.6)), trade, d); self.pane(min(da - .16, da + w + .1) if left else da - .1, da + w + .1 if left else b, z0 + .02, z0 + hi, seed, 1, trade, d - .001, True)
            K.m.lod = NEAR; K.block(c, ga, gb, self.low, z0 + sill, d, d + .1, kind(st_ if q > .5 else col, STONE if q > .5 else PAINT), "fte"); self.doorleaf(da, w, d, fr, min(2.3, hi - .1)); self.stoop(da, da + w, d)
        K.m.lod = NEAR; top = min(hi + .7, h); K.block(c, a, b, z0 + hi, z0 + top, d, d + .14, kind(col, METAL), "fbt"); lum = sum(col[:3]); ink = lin("#f4f2ea") if lum < 1.0 else lin("#20242a"); lit = r.random() if lum < 1.0 else 1.0
        size = min(.5, (b - a) / max(len(name), 4) * 1.8); s = (a + b) / 2 if r.random() < .6 else a + (b - a) * .36; self.text(s, z0 + (hi + top) / 2, d + .15, name, min(size, (top - hi) * .7), lin("#ffedd0") if lit < .55 else ink, nn.ACRYLIC if lit < .55 else None, r.choice(["BebasNeue-Regular", "BebasNeue-Regular", "Oswald", "Pacifico-Regular"]))
        if h - top > .15: K.m.lod = NEAR; K.block(c, a, b, z0 + top, z0 + h, d - .01, d + .02, kind(st_, STONE), "f")
        out = min(self.free(a, b, 1.7), 1.6); u = r.random()
        if out > .8 and u < .42:      # canvas
            z = z0 + hi + .02; cv = lin(r.choice(CANVAS)); drop = .75; p = c.at(np.array([a + .05, b - .05]), np.array([d + .16] * 2)); q_ = c.at(np.array([a + .05, b - .05]), np.array([out] * 2)); K.m.lod = NEAR; uv2 = (r.choice([0, 0, 1.6]), .8); n = 3
            P = np.array([[(p[0] * (1 - t) + p[1] * t) * (1 - v) + (q_[0] * (1 - t) + q_[1] * t) * v for t in np.linspace(0, 1, n)] for v in (0, .5, 1)]); Y = np.array([[z - drop * v - .07 * math.sin(math.pi * v) for _ in range(n)] for v in (0, .5, 1)]); G = np.stack([P[..., 0], Y, P[..., 1]], -1); G = np.concatenate([G, G[-1:] - (0, .24, 0)]); C = np.tile(np.array(cv), (4, n, 1)); C[3, :, 3] = 0; UV = np.stack(np.meshgrid(np.linspace(a, b, n), [0, .5, 1, 1.2]), 2); K.m.grid("cloth", G, C, UV, uv2=uv2)
            for i in (0, 1): K.m.add("cloth", [(p[i][0], z, p[i][1]), (q_[i][0], z - drop, q_[i][1]), (p[i][0], z - drop, p[i][1])], [(c.t[0][0], 0, c.t[0][1])], [(0, 0), (0, 1), (0, 1)], [(0, 1, 2)], cv, [(0, 0)] * 3)
        elif out > .8 and u < .66:      # a thin roof of metal on two rods, lamps under it
            K.m.lod = NEAR; K.block(c, a - .1, b + .1, z0 + top + .02, z0 + top + .14, d, out, kind(lin(r.choice(["#2c2f31", "#c9cbc9", "#6e5a44"])), METAL), "ftbe", soffit=kind(lin("#d9d7d0"), SOFFIT)); self.lamps(a, b, out * .55, z0 + top + .01, 2, .07, .5)
        elif u > .86 and out > .7: K.m.lod = NEAR; x = a + .1; K.block(c, x, x + .08, z0 + 2.5, z0 + 3.1, .1, .75, kind(col, METAL), "ftbe")      # a small sign across the pavement
        if eat: self.cafe(a, b, r)

    def cafe(self, a, b, r):
        f = self.free(a, b, 7.0)
        if not self.clear(a, b, 1.5) or f < 4.6 or min(self.H.near[i] for i in self.c.ids) > 38: return
        d = .95; n = min(max(1, int((b - a) / 1.9)), 3); K, c = self.K, self.c; t = c.t[0]; yaw = math.atan2(-t[1], t[0]); col = lin(r.choice(["#2f3a36", "#b9b4a6", "#54433a", "#8f7a5c"])); g = self.ground(np.linspace(a, b, n + 2)[1:-1], np.full(n, d)); g = np.zeros(n) + g
        for i, (s, p) in enumerate(zip(np.linspace(a, b, n + 2)[1:-1], c.at(np.linspace(a, b, n + 2)[1:-1], np.full(n, d)))):
            q = np.array([p[0], g[i], p[1]]); table(K.m, q, yaw)
            for sg in (-1, 1): e = c.at(np.array([s + sg * .62]), np.array([d]))[0]; chair(K.m, (e[0], g[i], e[1]), yaw - sg * math.pi / 2 + r.uniform(-.3, .3), col)
        if f > 5.4 and b - a > 3 and r.random() < .7: p = c.at(np.array([(a + b) / 2]), np.array([1.5]))[0]; K.m.lod = NEAR; canopy(K.m, (p[0], float(np.mean(self.ground((a + b) / 2, 1.5))), p[1]), 1.45, 2.65, lin(r.choice(CANVAS)), yaw)

    def hall(self, a, b, h, r, st_, seed, trade=1.0):
        """Tall glass before a lobby or a bank hall, transom at door height."""
        K, c, z0, d = self.K, self.c, self.z, -self.rb; top = min(h - .35, 5.4); n = max(1, round((b - a) / 1.7)); self.pane(a, b, z0 + .16, z0 + top, seed, n, trade, d); K.m.lod = NEAR; K.block(c, a, b, self.low, z0 + .16, d, d + .12, kind(dark(st_, .8), STONE), "fte"); K.block(c, a, b, z0 + top, z0 + h, d, d + .1, kind(st_, STONE), "fbt")

    def door(self, a, b, h, r, st_, fr, seed, name, big):
        """The way in: a frame of another stone that stands out, doors as high as people need them, light under the lintel, the house's name."""
        K, c, z0, d = self.K, self.c, self.z, -self.rb; other = lin(r.choice(["#2b2b2d", "#e9e4d8", "#7a5a3c", "#a98f6a", "#54504c"])); hc = min(h - .5, 3.7 if big else 3.0); m = (a + b) / 2; w = min((b - a) / 2 - .02, 2.9 if big else 1.7); jut = min(.55, self.rb + .3); k = kind(other, STONE if r.random() < .7 else METAL); z1 = z0 + hc
        self.pane(m - w + .3, m + w - .3, z0 + .02, z0 + hc - .3, seed, max(2, round((2 * w - .6) / 1.0)), 1.0, d - .05); K.m.lod = NEAR
        for sg in (-1, 1): x = m + sg * (w - .15); K.block(c, x - .15, x + .15, self.low, z1, d - .06, d + jut, k, "fe")
        K.block(c, m - w, m + w, z1 - .32, z1 + .3, d - .06, d + jut, k, "ftbe"); self.lamps(m - w + .3, m + w - .3, d + jut * .5, z1 - .33, 4, .07, .9)
        n = 2 if w > 2 else 1
        for i in range(n): self.doorleaf(m - n * .95 + i * 1.9 + .02, 1.86, d - .05, fr, 2.45, True)
        self.stoop(m - w + .3, m + w - .3, d)
        if m - w - a > .04:
            for x0, x1 in ((a, m - w), (m + w, b)): self.pane(x0, x1, z0 + .16, z0 + min(h - .35, 5.4), seed, max(1, round((x1 - x0) / 1.7)), 1.0, d); K.m.lod = NEAR; K.block(c, x0, x1, self.low, z0 + .16, d, d + .12, kind(dark(st_, .8), STONE), "ft")
        K.m.lod = NEAR; top = min(h - .35, 5.4); K.block(c, a, b, z0 + top, z0 + h, d, d + .1, kind(st_, STONE), "fbt")
        if top > hc + .35: self.pane(m - w, m + w, z1 + .28, z0 + top, seed, max(2, round(w * 2 / 1.7)), 1.0, d - .01)
        self.text(m, z1 + .02, d + jut + .02, name, .34 if len(name) < 14 else .27, lin("#fff0d8"), nn.HALO if sum(other[:3]) > 1.2 else nn.ACRYLIC, r.choice(["Oswald", "BebasNeue-Regular"]), 8)

    def vent(self, a, b, h, r, st_, bw):
        """Plant room: louvres in a stone field, the red pipes of the fire brigade, a steel plate over the pavement."""
        K, c, z0, d = self.K, self.c, self.z, -self.rb; K.m.lod = NEAR; m = (a + b) / 2; w = min((b - a) * .4, 1.9); hi = min(h - .8, 3.3); K.block(c, a, b, self.low, z0 + h, d - .01, d + .06, kind(st_, STONE), "fte"); K.block(c, m - w, m + w, z0 + .5, z0 + hi, d + .05, d + .1, kind(lin(r.choice(["#8f9496", "#6f6a62", "#b4b8b8"])), LOUVRE), "f"); met = kind(lin("#7d8284"), METAL)
        for x in (m - w, m, m + w): K.block(c, x - .04, x + .04, z0 + .46, z0 + hi + .04, d + .05, d + .16, met, "fe")
        for z in (z0 + .46, z0 + hi): K.block(c, m - w - .04, m + w + .04, z, z + .05, d + .05, d + .16, met, "ftb")
        K.m.lod = FINE; x = a + .35; p = c.at(np.array([x, x + .3]), np.array([d + .1, d + .1])); q = c.at(np.array([x, x + .3]), np.array([d + .34, d + .34]))
        for i in (0, 1): K.m.cyl("tower_solid", (p[i][0], z0 + .75, p[i][1]), (q[i][0], z0 + .7, q[i][1]), .055, .075, kind(lin("#b5241c"), METAL), 8, (0, 1))
        K.block(c, x - .15, x + .45, z0 + .95, z0 + 1.1, d + .06, d + .09, kind(lin("#b5241c"), METAL), "fe")

    def service(self, a, b, h, r, st_, bw):
        """Steel doors, a lamp in a cage, meters, a pipe, a second small window high up."""
        K, c, z0, d = self.K, self.c, self.z, -self.rb; K.m.lod = NEAR; K.block(c, a, b, self.low, z0 + h, d - .01, d + .06, kind(st_, STONE), "fte"); col = kind(lin(r.choice(["#5b6f73", "#4a4d50", "#7b7f7c", "#3f5a4c", "#8a8c88"])), METAL); two = b - a > 3.2; w = 1.8 if two else 1.0; x = a + .5; e = .16
        K.block(c, x - .08, x + w + .08, z0, z0 + 2.3, d + .05, d + .13, kind(lin("#6b6e6d"), METAL), "fte"); K.block(c, x, x + w, z0 + .02, z0 + 2.2, d + .1, d + .1 + .045, col[:3] + [1.0], "fte", mat="metal"); K.m.lod = FINE
        self.stoop(x, x + w, d + .1); K.m.lod = FINE
        if two: K.block(c, x + w / 2 - .012, x + w / 2 + .012, z0 + .02, z0 + 2.2, d + .13, d + .15, kind(lin("#1c1d1e"), METAL), "f")
        K.block(c, x + w * (.44 if two else .84), x + w * (.44 if two else .84) + .05, z0 + .95, z0 + 1.15, d + .14, d + .2, kind(lin("#c8ccd0"), BRIGHT), "fe"); K.block(c, x + w / 2 - .16, x + w / 2 + .16, z0 + 2.55, z0 + 2.72, d + .05, d + .2, kind(lin("#3a3c3d"), METAL), "ftbe"); self.lamps(x + w / 2 - .1, x + w / 2 + .1, d + .13, z0 + 2.54, 1, .07, .9)
        if b - x - w > 1.0:
            for i in range(int(min((b - x - w - .5) / .42, 2))): y = x + w + .4 + i * .42; K.m.lod = FINE; K.block(c, y, y + .32, z0 + 1.1, z0 + 1.62, d + .05, d + .22, kind(lin("#a9aaa4"), METAL), "ftbe"); K.block(c, y + .13, y + .18, z0 + 1.62, z0 + h - .1, d + .05, d + .1, kind(lin("#8c8f8e"), METAL), "fe")
        if h > 3.6: K.m.lod = NEAR; K.block(c, a + .4, b - .4, z0 + h - .95, z0 + h - .35, d + .05, d + .1, kind(lin("#8f9496"), LOUVRE), "f")

    def stonefield(self, a, b, h, r, st_, bw):
        """A closed field: panels that stand out in steps, light from the ground, green before it."""
        K, c, z0, d = self.K, self.c, self.z, -self.rb; K.m.lod = NEAR; K.block(c, a, b, self.low, z0 + h, d - .01, d + .03, kind(st_, STONE), "fte"); n = max(2, int((b - a) / .55)); w = (b - a) / n; alt = kind(dark(st_, .72), STONE)
        for i in range(n): e = r.choice([.08, .14, .2]); K.block(c, a + i * w + .03, a + (i + 1) * w - .03, self.low, z0 + h - .45, d, d + e, alt if e == .14 else kind(st_, STONE), "fet")
        if self.free(a, b, 4.0) > 3.4: self.hedge(a + .1, b - .1, .3, .95, .35, .5)

    def stoop(self, a, b, d):
        """Where the pavement falls away under a door: a slab before it and steps down to the real ground, as far as they stay off the road."""
        z0 = self.z; g = float(np.min(self.ground([a, b], [d + 1.0, d + 1.0]))) if GROUND else 0.0; n = int(math.ceil((z0 - g - .06) / .17))
        if n < 1 or z0 - g < .2: return
        K, c = self.K, self.c; n = min(n, 9); K.m.lod = NEAR; k = kind(lin("#a9a498"), STONE)
        for i in range(n):
            if i and not self.clear(a, b, d + .8 + .3 * i): break
            K.block(c, a - .1, b + .1, self.low, z0 - .02 - .17 * i, d, d + .8 + .3 * i, k, "fte")

    def garage(self, a, b, h, r, st_, bw):
        """Mouth of the garage: decks with their lamps behind it, a rolled shutter, the height bar and yellow posts."""
        K, c, z0, d = self.K, self.c, self.z, -self.rb; hi = min(2.95, h - .7); w = b - a; q = row(w, hi, a=0.0, b=1.0, lo=0.0, hi=hi, rec=.5, use=3, mull=.001, streak=0); self.wall(a, b, z0, z0 + hi, q, st_, d - .02, NEAR); K.m.lod = NEAR; g = kind(lin("#8f9496"), METAL)
        K.block(c, a, b, z0 + hi, z0 + hi + .42, d - .02, d + .3, g, "ftb"); K.block(c, a, b, z0 + hi + .42, z0 + h, d - .02, d + .04, kind(st_, STONE), "f"); K.block(c, a + .3, b - .3, z0 + hi - .28, z0 + hi - .14, d + .34, d + .42, kind(lin("#d9a912"), METAL), "ftbe"); self.text((a + b) / 2, z0 + hi + .21, d + .31, "PARKING", .3, lin("#ffffff"), nn.ACRYLIC)
        for x in (a + .25, b - .25): p = c.at(np.array([x]), np.array([max(d + .5, .25)]))[0]; K.m.cyl("tower_solid", (p[0], self.low, p[1]), (p[0], z0 + 1.05, p[1]), .09, .09, kind(lin("#d9a912"), PAINT), 8, (0, 1))

    # ------------------------------------------------ in front of the house
    def hedge(self, a, b, d0, d1, trough, green, seat=False):
        """Long trough of stone on the real slope with a clipped hedge, and a slab to sit on along it."""
        if b - a < 1.2: return
        K, c = self.K, self.c; n = max(1, int((b - a) / 7.0)); xs = np.linspace(a, b, n + 1); col = lin("#8f8a82" if self.H.K.seed < .5 else "#c4beb2")
        for x0, x1 in zip(xs[:-1], xs[1:] - (.25 if n > 1 else 0)):
            if not self.clear(x0, x1, d1 + (.46 if seat else 0)): continue
            g = self.ground([x0, x0, x1, x1], [d0, d1, d0, d1]) + np.zeros(4); lo, hi = float(g.min()) - .25, float(g.max()) + trough; K.m.lod = NEAR; K.block(c, x0, x1, lo, hi, d0, d1, kind(col, PRECAST), "ftek"); lf = lin("#3b5a22"); K.block(c, x0 + .12, x1 - .12, hi - .02, hi + green - .06, d0 + .12, d1 - .12, kind(dark(lf, .35), PAINT), "ftek")
            for i, al in ((0.0, 1.0), (.04, .7)): K.m.lod = NEAR if not i else FINE; K.block(c, x0 + .06 + i, x1 - .06 - i, hi, hi + green - i, d0 + .06 + i, d1 - .06 - i, list(lf[:3]) + [al], "ftek", mat="leaf")
            if seat: K.m.lod = NEAR; K.block(c, x0 + .2, x1 - .2, hi - .12 if hi - lo < .75 else float(g.max()) + .4, (hi - .12 if hi - lo < .75 else float(g.max()) + .4) + .07, d1, d1 + .46, kind(lin("#a88a64"), PAINT), "ftbe"); [K.block(c, x, x + .12, lo, float(g.max()) + .4, d1, d1 + .4, kind(col, PRECAST), "fe") for x in np.linspace(x0 + .4, x1 - .55, max(2, int((x1 - x0) / 2)))]

    def drive(self, a, b, f, h, r, met):
        """Canopy over the drive: a deep roof on posts, lamps in its ceiling, a carpet of other stone to the door."""
        K, c, z0 = self.K, self.c, self.H.z0; out = min(f - 2.4, 6.4); z = z0 + min(h - .6, 4.6); K.m.lod = (0, 1); K.block(c, a, b, z, z + .5, 0.0, out, met, "fte"); K.flat(c, "tower_solid", a, b, z, 0.0, out, kind(lin("#ece8de"), SOFFIT), -1.0); K.m.lod = NEAR
        K.block(c, a + .02, b - .02, z + .5, z + .56, 0.0, out + .08, kind(lin("#c9cccc"), BRIGHT), "ftbe"); xs = np.linspace(a + .7, b - .7, max(2, int((b - a) / 5.0) + 1)); q = kind(lin(r.choice(["#d8d4ca", "#55575a", "#8a8378"])), STONE)
        for x in (x for x in xs if self.clear(x - .3, x + .3, out - .8)): K.block(c, x - .26, x + .26, self.low, z, out - 1.1, out - .58, q, "fek")
        for i in range(3): self.lamps(a + .5, b - .5, out * (i + .7) / 3.4, z - .01, max(2, int((b - a) / 2.2)), .1, .7)


def table(m, c, yaw):
    """Bistro table in 50 triangles: seen from a passing car, there are hundreds of them."""
    c = np.asarray(c, float); keep = m.lod; m.lod = FINE; m.cyl("metal", c - (0, .03, 0), c + (0, .71, 0), .035, .03, lin("#2c2c2c"), 4, (0, 0)); m.box("metal", c + (0, .725, 0), (.62, .03, .62), lin("#d8d6cf"), yaw); m.box("metal", c + (0, .015, 0), (.4, .05, .4), lin("#2c2c2c"), yaw); m.lod = keep


def chair(m, c, yaw, col):
    """Woven armchair: tub and back, 24 triangles."""
    c = np.asarray(c, float); cs, sn = math.cos(yaw), math.sin(yaw); keep = m.lod; m.lod = FINE; L = lambda x, y, z: c + (x * cs + z * sn, y, -x * sn + z * cs); m.box("metal", L(0, .28, .02), (.46, .3, .44), col, yaw); m.box("metal", L(0, .62, -.2), (.46, .42, .05), col, yaw)
    m.lod = keep


def canopy(m, c, r, h, col, yaw):
    """Square market umbrella in few triangles: four sagging fields, a loose edge, a pole in a base."""
    c = np.asarray(c, float); e = np.array([math.cos(yaw), 0, -math.sin(yaw)]) * r; f = np.array([math.sin(yaw), 0, math.cos(yaw)]) * r; k = [-e - f, e - f, e + f, -e + f, -e - f]; keep = m.lod
    P = np.array([[c + (0, h, 0) + q * .02 for q in k], [c + (0, h - .24, 0) + q * .5 for q in k], [c + (0, h - .44, 0) + q for q in k], [c + (0, h - .64, 0) + q for q in k]]); C = np.tile(np.array(col), (4, 5, 1)); C[3, :, 3] = 0; m.grid("cloth", P, C, uv2=(0, 0)); m.cyl("metal", c - (0, .05, 0), c + (0, h, 0), .025, .025, lin("#d8d6cf"), 6, (0, 0)); m.lathe("metal", c, [(.28, 0), (.28, .06), (.05, .1)], lin("#3a3a3a"), 10); st.shade(m, c, r, r, .3); m.lod = keep


SHUT = ("vent", "service", "stone")


def plan(r, n, main, tower, fam, busy, L, home=False):
    """What stands in the n bays of a side. No bay is the twin of its neighbour unless it is glass of one hall."""
    out = [None] * n
    if home: q = [r.choices(("flat", "service"), (6, 1))[0] for _ in range(n)]; return ["flat" if i and q[i - 1] == "service" else v for i, v in enumerate(q)]
    if main and (tower or fam in ("stone", "office")) and L > 7:
        k = min(max(int(round(n * r.choice([.5, .5, .38, .62]) - .5)), 0), n - 1); out[k] = "door"; reach = r.choice([1, 1, 2]) if tower else 0
        for d in range(1, reach + 1):
            for i in (k - d, k + d):
                if 0 <= i < n: out[i] = "hall"
    pool = [("shop", 5), ("cafe", 3 if busy else 1), ("vent", 1.0), ("service", 1.0), ("stone", 1.2 if tower else .3)] if not tower or not main else [("shop", 3), ("cafe", 2), ("hall", 2), ("stone", 1.6), ("vent", .6)]
    if not busy: pool = [("shop", 2), ("vent", 1.4), ("service", 1.6), ("stone", 1.5), ("cafe", .6)]
    for i in range(n):
        if out[i] is None: w = [v * (0 if i and out[i - 1] == k and k not in ("shop",) else 1) * (0 if k in SHUT and (i and out[i - 1] in SHUT or i + 1 < n and out[i + 1] in SHUT) else 1) for k, v in pool]; out[i] = r.choices([k for k, _ in pool], w)[0]
    if not any(q in ("shop", "cafe", "hall", "door") for q in out): out[len(out) // 2] = "shop"
    return out


def lowest(S, ring):
    """Height of the lowest ground round an outline (x, z), 0.25 m deeper, never above -1.6: on a slope some walls ended up to 1.6 m over the pavement."""
    if not GROUND: return -1.6
    P = np.asarray(ring, float); Q = np.roll(P, -1, 0); n = max(2, int(np.hypot(*(Q - P).T).max() / 4)); t = np.linspace(0, 1, n, endpoint=False)[:, None, None]; X = (P * (1 - t) + Q * t).reshape(-1, 2); X = np.concatenate([X, X + (1.5, 0), X - (1.5, 0), X + (0, 1.5), X - (0, 1.5)])
    return float(min(GROUND[0].H(np.stack([X[:, 0] + S.o[0], S.o[1] - X[:, 1]], 1)).min() - S.origin[1] - .25, -1.6))


def highest(S, ring):
    if not GROUND: return 0.0
    P = np.asarray(ring, float); Q = np.roll(P, -1, 0); t = np.linspace(0, 1, 12, endpoint=False)[:, None, None]; X = (P * (1 - t) + Q * t).reshape(-1, 2); return float(GROUND[0].H(np.stack([X[:, 0] + S.o[0], S.o[1] - X[:, 1]], 1)).max() - S.origin[1])


def foot(H, r0, P, S, wall):
    K = H.K; g = H.g; z0 = H.z0; fam = P["family"]; tower = H.top > 34 or bool(P.get("tower")); low = lowest(S, H.ring); r = rnd(S.id, "foot", round(H.z0, 1)); st_ = lin(r.choice(STONES)); fr = kind(lin(r.choice(["#2b2f33", "#8d9296", "#3b4146", "#5a5f62", "#6b5236"])), METAL); F = [.07, .085, .085]
    short = min(c.L for c in H.ch); rb = min(1.6 if tower else .5, short * .3) if g > 3.2 and len(H.ch) < 26 else 0.0; rb = 0.0 if rb < .25 or fam == "parking" else rb
    from shapely.geometry import Polygon
    hull = Polygon(H.ring); rb = min(rb, .5) if short < 5 or hull.area < .96 * hull.convex_hull.area else rb      # round narrow sides and inner corners one looked through a deep loggia at the backs of the next side
    if rb and highest(S, H.ring) > z0 + g - 2.7: rb = 0.0      # beside a ramp the ground reaches up to the ceiling of the loggia
    dst = {id(c): min(H.near[i] for i in c.ids) for c in H.ch}; main_ = min((c for c in H.ch if c.L > 7 and H.level(c) is not None), key=lambda c: (dst[id(c)] // 6, -c.L), default=None); name = r.choice(HOUSE); seed = r.randrange(1, 250) / 255.0; bank = tower and fam in ("stone", "office") and r.random() < .45; mouth = tower or fam == "parking"
    home = not tower and g < 3.4 and P.get("b", {}).get("style") in ("apart", "house", "condo", "villa"); upper = r.choice(["glass", "glass", "stone", "louvre"]); garage = None
    if mouth: garage = min((c for c in H.ch if c is not main_ and c.L > 13 and H.level(c) is not None and dst[id(c)] < 120), key=lambda c: dst[id(c)], default=main_ if main_ is not None and main_.L > 34 else None)
    for c in H.ch:
        lv = H.level(c)
        if lv is None: K.m.lod = (0, 3); K.sheet(c, "tower_solid", 0, c.L, low, z0 + g, -rb, kind(wall, PAINT), wrap=True); continue
        A = Front(H, S, c, rb, low); near = dst[id(c)]; close = lv != 2 and near < 85; nb = max(1, int(round(c.L / r.uniform(4.6, 6.6)))) if c.L > 3.4 else 1; bw = c.L / nb; glass = c.L > 3.4; pw = min(.42 if tower else .24, bw * .2); dp = .12 if rb else .2
        h = g if g < 5.2 else min(4.3 if upper != "glass" or r.random() < .5 else 5.0, g - 1.6); h = max(h, min(g, 2.8)); busy = near < 60; what = plan(r, nb, c is main_, tower, fam, busy, c.L, home) if glass else []
        if glass and c is garage and nb > 1: i = r.choice([q for q in range(nb) if what[q] != "door"] or [0]); what[i] = "garage"; what = [("shop" if v in SHUT and abs(k - i) == 1 else v) for k, v in enumerate(what)]
        q = row(bw, h, a=.03, b=.97, lo=.18, hi=max(h - .8, 2.0), rec=.12, n=max(1, int(round(bw / 1.7))), mull=.05, F=F, frame=[.3, .31, .32], use=2, panel=(1.2, .75), streak=.3, gloss=.5, speck=.15); blank = row(bw, max(h, 1.0), a=.5, b=.5, lo=1, hi=1, panel=(1.2, .75), streak=0, gloss=.5, speck=.15); flat = row(bw, h, a=.26, b=.74, lo=.85, hi=min(h - .4, 2.25), rec=.18, n=2, cross=.5, mull=.05, F=F, frame=[.6, .6, .57], use=0, streak=.5); lou = row(bw, h, a=.1, b=.9, lo=.5, hi=max(h - .8, 1.6), rec=.12, use=4, frame=[.4, .41, .42], panel=(1.2, .75), streak=.3)
        if not close:      # seen small: painted bays, each kind its own row
            i = 0
            while i < max(nb, 1):
                w_ = what[i] if glass else "stone"; j = i
                while j < nb and glass and what[j] == w_: j += 1
                j = max(j, i + 1); A.wall(i * bw, j * bw, z0, z0 + h, q if w_ in ("shop", "cafe", "hall", "door", "garage") else lou if w_ == "vent" else flat if w_ == "flat" else blank, st_ if not home else wall); i = j
        else:      # near: real bays; the levels from 170 m on are painted as above
            for i in range(nb): A.wall(i * bw, (i + 1) * bw, z0, z0 + h, (q if what[i] in ("shop", "cafe", "hall", "door", "garage") else lou if what[i] == "vent" else flat if what[i] == "flat" else blank) if glass else blank, st_ if not home else wall, lod=(1, 1)) if glass else A.wall(0, c.L, z0, z0 + h, blank, st_)
        if g - h > .3:      # the storey above the doors
            ub = max(1, int(round(c.L / (bw / 2)))); uw = c.L / ub; k = upper if glass and c.L > 6 else "stone"
            u = row(uw, g - h, a=0.0 if tower else .12, b=1.0 if tower else .88, lo=.25, hi=max(g - h - .45, .6), rec=.2, n=2, mull=.05, F=F, frame=[.3, .31, .32], use=1, panel=(1.2, .75), streak=.3, gloss=.5) if k == "glass" else row(uw, g - h, a=.04, b=.96, lo=.2, hi=max(g - h - .4, .5), rec=.15, use=4, frame=[.42, .43, .43], streak=.3, panel=(1.2, .75)) if k == "louvre" else row(uw, g - h, a=.5, b=.5, lo=1, hi=1, panel=(1.2, .75), streak=0, gloss=.5, speck=.15); A.wall(0, c.L, z0 + h, z0 + g, u, st_)
        A.wall(0, c.L, z0, z0 + g, row(bw, g, a=.06, b=.94, lo=.3, hi=max(g - .9, 2.0), rec=.12, n=3, mull=.05, F=F, frame=[.3, .31, .32], use=2, panel=(1.2, .75), streak=.3, gloss=.5, speck=.15) if glass else row(bw, max(g, 1.0), a=.5, b=.5, lo=1, hi=1, panel=(1.2, .75), streak=0, gloss=.5, speck=.15), st_, lod=(2, 3))      # from 620 m on: one plain sheet
        K.m.lod = (0, 3); K.sheet(c, "tower_solid", 0, c.L, low, z0, -rb, kind(st_, STONE), wrap=True)
        if rb: K.m.lod = (0, 1); K.flat(c, "tower_solid", 0, c.L, z0 + g, -rb, 0.0, kind(lin("#e6e4dd"), SOFFIT), -1.0, True)
        if lv == 2: continue
        K.m.lod = NEAR; two = near < 32 and tower      # piers on a foot of their own
        for x in np.arange(nb + 1) * bw:
            x = min(max(x, pw), c.L - pw); K.m.lod = NEAR; K.block(c, x - pw, x + pw, low, z0 + g, -rb, dp, kind(st_, STONE), "fek" if rb and (x < 2 * pw or x > c.L - 2 * pw) else "fe")      # round the corner one looks at the back of the last pier
            if two: K.block(c, x - pw - .06, x + pw + .06, low, z0 + .42, dp - .1, dp + .06, kind(dark(st_, .7), STONE), "ft" + "e" * (near < 24))
        K.block(c, 0, c.L, z0 + g - .28, z0 + g + .12, 0.0, dp + .1, kind(st_ if tower else wall, PRECAST), "ftbe", True)
        if g - h > .3 and close: K.block(c, 0, c.L, z0 + h - .09, z0 + h + .09, -rb, -rb + .16, kind(dark(st_, .85), PRECAST), "ftbe", True)
        K.m.lod = (1, 1); K.sheet(c, "tower_solid", 0, c.L, z0 + g - .28, z0 + g + .12, dp + .1, kind(st_ if tower else wall, PRECAST), wrap=True)
        if rb and close: A.lamps(0, c.L, -rb * .45, z0 + g - .01, max(1, int(c.L / 3.0)), .08, .55)
        if not close or not glass: continue
        d_ = -rb
        if rb:      # the back of the loggia between the corner and the first bay: in an inner corner it was open
            for x0, x1 in ((0, max(2 * pw, rb)), (c.L - max(2 * pw, rb), c.L)): A.K.m.lod = NEAR; K.sheet(c, "tower_solid", x0, x1, low, z0 + h, -rb, kind(st_, STONE), wrap=True)
        for i, w_ in enumerate(what):
            a, b = i * bw + (pw if i else max(2 * pw, rb)), (i + 1) * bw - (pw if i < nb - 1 else max(2 * pw, rb))      # a loggia turns the corner: what stands at its back begins where the glass of the other side ends
            if b - a < 1.6 and w_ not in ("vent", "stone"): w_ = "stone"
            if w_ == "flat": A.wall(i * bw, (i + 1) * bw, z0, z0 + h, flat, wall, lod=NEAR); K.m.lod = NEAR; K.block(c, (i + .22) * bw, (i + .78) * bw, z0 + .74, z0 + .84, d_, d_ + .1, kind(st_, PRECAST), "ftbe"); continue
            if b - a < .5: K.m.lod = NEAR; A.wall(i * bw, (i + 1) * bw, z0, z0 + h, blank, st_, lod=NEAR); continue
            h_ = A.floor(a, b, h)
            if A.buried and w_ != "stone":      # beside a ramp the pavement stands so high that no door would clear it: plain stone
                K.m.lod = NEAR; K.block(c, a, b, low, z0 + h, -rb - .01, -rb + .06, kind(st_, STONE), "fte"); continue
            if w_ == "shop" or w_ == "cafe": A.shop(a, b, h_, r, st_, fr, w_)
            elif w_ == "hall": A.hall(a, b, h_, r, st_, seed)
            elif w_ == "door": A.door(a, b, h_, r, st_, fr, seed, r.choice(BANK) if bank else name, tower)
            else: dict(vent=A.vent, service=A.service, stone=A.stonefield, garage=A.garage)[w_](a, b, h_, r, st_, bw)
        if c is main_ and "door" in what:
            i = what.index("door"); m = (i + .5) * bw; f = A.free(max(m - 7, 0), min(m + 7, c.L), 14.0); span = min(8.5, c.L / 2 - .3); m = min(max(m, span + .2), c.L - span - .2)
            if tower and f > 8.4 and c.L > 18 and r.random() < .75: A.drive(m - span, m + span, f, g, r, kind(lin(r.choice(["#c9ccc9", "#e6e3da", "#4a4d50", "#8c7a5c"])), METAL))
            elif f > 1.8: w = min(bw * .5 + .4, 4.2); x = (i + .5) * bw; z = z0 + min(h - .1, 4.1); o = min(f, 2.8); K.m.lod = (0, 1); K.block(c, max(x - w, .1), min(x + w, c.L - .1), z, z + .2, -rb, o, kind(lin(r.choice(["#b9bdbf", "#3b4146", "#8c7a5c"])), METAL), "fte"); K.flat(c, "tower_solid", max(x - w, .1), min(x + w, c.L - .1), z, -rb, o, kind(lin("#e9e6dd"), SOFFIT), -1.0); A.lamps(x - w, x + w, o * .55, z - .01, 5, .09, .7)
            if f > 6.2:      # green and seats beside the way in, never across it
                d0 = min(f - 4.6, 5.0) if f > 9 else 1.4; x0, x1 = (i - .1) * bw, (i + 1.1) * bw
                for a, b in ((.6, x0), (x1, c.L - .6)):
                    if b - a > 2.4 and not any(what[min(max(int(t / bw), 0), nb - 1)] in ("garage", "cafe") for t in np.linspace(a, b, 9)): A.hedge(a, min(b, a + 24), d0, d0 + 1.0, .42, .5, True)
            if tower and f > 5 and near < 70:
                n = int(min(c.L, 24) / 1.7); xs = np.linspace(max(m - 12, .5), min(m + 12, c.L - .5), max(n, 2)); y = A.ground(xs, np.full(len(xs), f - 1.2)) + np.zeros(len(xs)); K.m.lod = FINE
                for x, yy, p in zip(xs, y, c.at(xs, np.full(len(xs), f - 1.2))):
                    if A.clear(x - .1, x + .1, f - 1.2): K.m.cyl("tower_solid", (p[0], yy - .1, p[1]), (p[0], yy + .92, p[1]), .06, .06, kind(lin("#b9bdbf"), BRIGHT), 7, (0, 1))
