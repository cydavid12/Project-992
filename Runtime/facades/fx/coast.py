"""Mid-Beach kit: Collins Avenue, Indian Creek Drive and 41st Street. A house is built on its REAL outline (every edge of the map's footprint, upper volumes of the laser
scan on top), storeys divide the measured height. Upper floors per visible edge: ribbon, balcony (a loggia cut 1.3 m into the wall, so nothing leaves the plot), cells (egg-crate),
gallery (motel walk with doors), punched, curtain. Ground floors: shops, lobby with drive and canopy, flats behind a hedge, garage with louvres. Unseen edges are one closed sheet.
Used by places/collins.py; one dictionary of choices per house."""
import math
import numpy as np
from .mesh import Plan, lin, mixc
from .parts import Front, coping, roof, rnd, dark, service
from .parts import wall as sheet
from .neon import lettering, tube, TUBE, ACRYLIC
from . import street as st

MAT = "coast"; ALU = lin("#b9bdbf"); BRONZE = lin("#3b322b"); WHITE = lin("#eeece5"); LOW = -0.6      # walls go this deep, the pavement falls along a front
GROUND = -0.13      # worldgen sets a house's base 15 cm above the ground at its wall: what stands on the pavement stands here


def pier_of(P, f, L):
    """(depth, closed wall at both ends) of a side with loggias: the ends are wider than the loggia is deep, or two of them run into each other behind the corner."""
    dep = 0.85 if f == "cells" else P.get("depth", 1.45 if f == "gallery" else 1.35); pier = min(max(P.get("pier", 0.9) if f != "gallery" else 0.45, dep + 0.12), L * 0.2); return min(dep, pier - 0.1), pier


class Edge:
    def __init__(s, a, b, nz, share, cva, cvb): s.a, s.b, s.nz, s.share, s.cva, s.cvb = a, b, nz, share, cva, cvb; s.L = b - a; s.street = nz > 0.7; s.seen = share > 0


def outline(pts, share):
    """Corner list (x, z) -> clockwise as Plan wants it, front edge first, straight runs joined. Returns corners and the seen share of every edge."""
    P = [np.array(p, float) for p in pts]; sh = list(share); n = len(P)
    if sum(P[i][0] * P[(i + 1) % n][1] - P[(i + 1) % n][0] * P[i][1] for i in range(n)) > 0: P = P[::-1]; sh = [sh[(n - 2 - i) % n] for i in range(n)]
    while len(P) > 3:      # drop corners that turn less than 3 degrees and edges under 0.25 m
        n = len(P); best = None
        for i in range(n):
            a, b, c = P[i - 1], P[i], P[(i + 1) % n]; u, v = b - a, c - b; lu, lv = np.hypot(*u), np.hypot(*v)
            if lu < 0.25 or lv < 0.25 or abs(u[0] * v[1] - u[1] * v[0]) / (lu * lv) < 0.05 and u @ v > 0: best = i; break
        if best is None: break
        sh[best - 1] = max(sh[best - 1], sh[best]); P.pop(best); sh.pop(best)
    n = len(P); score = []
    for i in range(n):
        d = P[(i + 1) % n] - P[i]; L = float(np.hypot(*d)); score.append(L * max(d[0] / L, 0.0) ** 3 + 0.4 * min(P[i][1], P[(i + 1) % n][1]) * (d[0] / L > 0.7) - 99 * (d[0] / L < 0.5))
    k = int(np.argmax(score)); return P[k:] + P[:k], sh[k:] + sh[:k]


class House:
    def __init__(self, S, P):
        self.S, self.P, self.m, self.r = S, P, S.m, rnd(S.key, "coast"); self.k = 0; self.vols = []; self.kept = {}
        self.body, self.trim, self.acc, self.acc2 = (lin(P[k]) for k in ("body", "trim", "accent", "accent2")); self.frame = lin(P.get("frame", "#b9bdbf")); self.railc = lin(P.get("rail_col", "#e6e6e2"))
        self.kerb = max(2.0, S.gap - P.get("half_road", 6.5)); self.near_edge = {}

    # ---- helpers
    def keep(self, since, hi):
        """What was added since then stays geometry up to level hi (170 to 620 m, 620 to 1500 m); everything else of level 0 ends there and is painted (far)."""
        for i in range(since, len(self.m.parts)):
            if self.m.parts[i][1][1] >= 1: self.kept[i] = hi
    def slab(self, F, *a, mat=MAT, lod=(0, 3), drip=False, **k):
        m = self.m; keep = m.lod; m.lod = lod; m.slab(self.plan, mat, *a, **k); m.lod = keep
        if drip: F.drips.append((a[0], a[1], a[2]))
    def rail(self, s0, s1, h, hgt, d, kind, col, lod=(0, 2)):
        """One sheet of bars, glass or blocks between two points of the front, with a real hand rail that throws the shadow."""
        m, p = self.m, self.plan; keep = m.lod; m.lod = lod; q = [p.P(s0, h, d), p.P(s1, h, d), p.P(s1, h + hgt, d), p.P(s0, h + hgt, d)]
        m.quad("rail", q, list(col[:3]) + [{"bars": 0.2, "glass": 0.5, "blocks": 0.8}[kind]], ((0, 0), (s1 - s0, 0), (s1 - s0, hgt), (0, hgt)), uv2=(s1 - s0, hgt))
        if kind != "blocks": m.lod = (0, 1); m.slab(p, "metal", s0, s1, h + hgt, h + hgt + 0.045, d - 0.035, d + 0.025, col, "ftb")
        m.lod = keep
    def letters(self, txt, s, h, d, cap, col, font="BebasNeue-Regular", neon=True, px=44, vertical=False, plan=None, f=(1, 0, 0), glow=False, weight=None, back=True, wmax=None, at=None, right=None):
        """Letters of a true cap height in metres, standing off the wall on a dark edge. neon with glow: glass tubes before painted letters; neon alone: faces lit from inside. Both light the wall and the pavement (fx/neon.py)."""
        m = self.m; p = plan or self.plan; r = self.S.signs.text(txt, font=font, px=px, vertical=vertical, weight=weight); hp = r[7]; H = cap / (0.70 * px) * hp; W = H * r[4]
        if wmax and W > wmax: H *= wmax / W; W = wmax
        c = p.P(s, h, d) if at is None else np.asarray(at, float); right = p.V(s, f) if right is None else right
        if back: lettering(m, self.S.signs, txt, c + right * 0.012 - np.array([0, 0.022, 0]) - np.cross(right, (0, 1.0, 0)) * 0.035, right, (0, 1.0, 0), H, dark(col, 0.25), neon=False, last=1, font=font, px=px, vertical=vertical, weight=weight)
        lettering(m, self.S.signs, txt, c + np.cross(right, (0, 1.0, 0)) * 0.02, right, (0, 1.0, 0), H, col, neon=False, style=None if not neon else TUBE if glow else ACRYLIC, font=font, px=px, vertical=vertical, weight=weight)
        return W, H

    def ring(self, F, e, h0, h1, out, col, under=0.55):
        """Ledge along a whole side; at outer corners a small square closes the gap to the ledge of the next side."""
        self.slab(F, e.a, e.b, h0, h1, 0.0, out, col, "fte", drip=True); self.slab(F, e.a, e.b, h0, h1, 0.0, out, dark(col, under), "b"); p, m = self.plan, self.m
        if e.cvb:
            c = p.P(e.b, (h0 + h1) / 2); n1, n2 = p.V(e.b - 1e-3, (0, 0, 1)), p.V(e.b + 1e-3, (0, 0, 1))
            if abs(float(n1 @ n2)) < 0.35: keep = m.lod; m.lod = (0, 2); m.box(MAT, c + (n1 + n2) * out / 2, (out, h1 - h0, out), col, p.yaw(e.b - 1e-3)); m.lod = keep
    # ---- one volume: walls of every edge from h0 to its top
    def volume(self, pts, share, h0, storeys, fh, par, ground, first):
        """h0: foot of the volume; storeys above it (first = height of the first of them); ground: function(edge) that fills h0..first, or None for an upper volume."""
        self.plan = plan = Plan([tuple(p) for p in pts]); m = self.m; P = self.P; n = len(pts); E = []; D = [(lambda d: d / np.hypot(*d))(pts[(i + 1) % n] - pts[i]) for i in range(n)]
        turn = [math.degrees(math.atan2(D[i - 1][0] * D[i][1] - D[i - 1][1] * D[i][0], float(D[i - 1] @ D[i]))) for i in range(n)]; sharp = [i for i in range(n) if abs(turn[i]) > 24] or [0]; per = plan.per
        for i, j in zip(sharp, sharp[1:] + [sharp[0] + n]):      # sides that bend a little at a time (a round corner, a curved hotel) are one side
            ids = [k % n for k in range(i, j)]; a, b = plan.edges[i][0], plan.edges[(j - 1) % n][1] + (per if j > n else 0.0); L = [plan.edges[k][1] - plan.edges[k][0] for k in ids]
            if 0 in ids and i > 0: a -= per; b -= per
            e = Edge(a, b, float(np.dot([D[k][0] for k in ids], L) / sum(L)), min(9000, sum(share[k] for k in ids)), turn[i] > 24, turn[j % n] > 24); e.chain = [pts[k] for k in ids] + [pts[j % n]]; e.before, e.after = D[i - 1], D[j % n]; E.append(e)
        E = [e for e in E if e.a <= 1e-6 < e.b] + [e for e in E if not e.a <= 1e-6 < e.b]
        self.E = E; top = first + fh * storeys; self.top, self.par, self.first, self.fh, self.n, self.h0 = top, par, first, fh, storeys, h0
        self.vols.append(dict(pts=pts, E=E, h0=h0, n=storeys, fh=fh, par=par, first=first, ground=bool(ground)))
        for e in E:
            F0 = Front(m, plan, (self.S.key, h0, round(e.a, 1)), mat=MAT, trim=self.trim, frame=self.frame); self.zone = None; self.paints = []; self.cols = []
            face = "none" if e.L < 1.6 or not e.seen else P.get("face", "punched") if e.L > 5.5 and (e.street or e.share > 400 or ground is None) else "punched"
            e.face = face
            if ground: ground(F0, e)
            if face != "none" and storeys: getattr(self, face)(F0, e)
            if ground and e.street and e.L > 6 and P.get("crest"): q = len(m.parts); self.crest(F0, e, P["crest"]); self.keep(q, 2)
            if P.get("stair") and e.street and e.L > 18 and self.n > 2 and ground and e is E[0] and face in ("balcony", "cells", "ribbon"): self.stair(F0, e)
            z = self.zone; H0 = h0 + (LOW if ground else 0.0); m.lod = (0, 3)
            def paint(s, h):
                for a, b, lo, hi, c in reversed(self.paints):
                    if a - 1e-6 <= s <= b + 1e-6 and lo - 1e-6 <= h <= hi + 1e-6: return c
                return self.body
            cs = [v for q in self.paints for v in q[:2]]; ch = [v for q in self.paints for v in q[2:4]] + ([first] if ground else [])
            join = lambda s: True
            if z:
                z0, z1, dep, lo, hi = z      # a loggia: the wall is left open here, piers and parapet round it stay in the wall's plane
                for a, b, h, k in ((e.a, z0, H0, par), (z1, e.b, H0, par), (z0, z1, H0, lo), (z0, z1, hi, par)):
                    if b - a > 0.01 and k - h > 0.01: self._sheet(F0, a, b, h, k, paint, cs, ch, join)
                for s, f in ((z0, 1), (z1, -1)): m.strip(plan, MAT, (s, lo, -dep), (s, lo, 0.0), (s, hi, -dep), (s, hi, 0.0), dark(self.body, 0.82), (f, 0, 0))
                m.strip(plan, MAT, (z0, hi, -dep), (z1, hi, -dep), (z0, hi, 0.0), (z1, hi, 0.0), dark(self.trim, 0.55), (0, -1, 0))
            else: self._sheet(F0, e.a, e.b, H0, par, paint, cs, ch, join)
        m.lod = (0, 3); coping(m, plan, MAT, E[0].a, E[0].a + plan.per, par, self.trim, th=0.08, back=0.24, out=0.05)
        m.strip(plan, MAT, (E[0].a, top, -0.24), (E[0].a + plan.per, top, -0.24), (E[0].a, par, -0.24), (E[0].a + plan.per, par, -0.24), dark(self.body, 0.75), (0, 0, -1)); roof(m, plan, top + 0.02, lin("#8a867d"))
    def stair(self, F, e):
        """The stairs behind one tall field of pierced blocks in a thick frame, from the first floor to over the roof, in the closed end of a hotel."""
        P, m = self.P, self.m; a = e.a + 0.45 if not P.get("pylon_left") else e.b - 2.85; b = a + 2.4; lo, hi = self.first + 0.3, self.top + 0.3; keep = m.lod
        self.paints.insert(0, (a, b, lo, hi, dark(self.body, 0.3))); self.rail(a, b, lo, hi - lo, 0.16, "blocks", self.trim, (0, 3))
        for s0, s1, h0, h1 in ((a - 0.18, a, lo - 0.18, hi + 0.18), (b, b + 0.18, lo - 0.18, hi + 0.18), (a, b, lo - 0.18, lo), (a, b, hi, hi + 0.18)): self.slab(F, s0, s1, h0, h1, 0.0, 0.3, self.acc if P.get("stair") == "paint" else self.trim, "ftbe", lod=(0, 2))
        m.lod = keep
    def _sheet(self, F, a, b, lo, hi, paint, cs, ch, join):
        hs = [o for o in F.holes if o["b"] > a and o["a"] < b and o["hi"] > lo and o["lo"] < hi]; n0 = len(self.m.parts)
        sheet(self.m, self.plan, F.mat, a, b, lo, hi, hs, paint, F.drips + [(a, b, self.par)], cs, ch, F.d, None, join)
        for i in range(n0, len(self.m.parts)):      # height above the foot of the house, not of this sheet
            q = self.m.parts[i]
            if q[0] == F.mat and q[1] == self.m.lod: q[5][:, 1] = q[2][:, 1]
    def bays(self, e, w, pier): z0, z1 = e.a + pier, e.b - pier; n = max(1, round((z1 - z0) / w)); return z0, z1, n, (z1 - z0) / n
    def floors(self): return [(i, self.first + self.fh * i) for i in range(self.n)]

    # ---- upper floors
    def _loggia(self, F, e, dep, pier, w):
        z0, z1, nb, bw = self.bays(e, w, pier); lo, hi = self.first, self.top; self.zone = (z0, z1, dep, lo, hi); return z0, z1, nb, bw, Front(self.m, self.plan, (self.S.key, "in", round(e.a, 1), lo), mat=MAT, d=-dep, trim=self.trim, frame=self.frame)
    def _inner(self, B, z0, z1, base):
        """The wall at the back of a loggia, darker under each slab: the light there comes from the street side only."""
        sl = 0.2
        def paint(s, h):
            f = (h - self.first) % self.fh; c = base(s) if callable(base) else base; return dark(c, 0.76 if f > self.fh - 0.75 else 0.88 if f > self.fh - 1.5 else 0.96)
        ch = [h + v for _, h in self.floors() for v in (0.0, self.fh - 0.75, self.fh - 1.5)]; self.m.lod = (0, 3); self._sheet(B, z0, z1, self.first, self.top, paint, [], ch, lambda s: True)
    def balcony(self, F, e, cells=False):
        P, m, r = self.P, self.m, self.r; dep, pier = pier_of(P, "cells" if cells else "balcony", e.L); z0, z1, nb, bw, B = self._loggia(F, e, dep, pier, P.get("bay", 4.2)); kind = P.get("rail", "bars"); out = 0.0 if cells else P.get("slab_out", 0.22)
        for i, h in self.floors():
            for j in range(nb):
                c = z0 + (j + 0.5) * bw; w = bw - 0.24 if P.get("glassy") else min(bw - 0.7, 3.1); B.win(c - w / 2, c + w / 2, h + 0.06, h + (self.fh - 0.3 if P.get("glassy") else min(2.35, self.fh - 0.45)), cols=3 if w > 2.3 else 2, bars=0, rev=0.1, sill=False, kind=0.15, open_=False)
            self.slab(F, z0, z1, h - 0.2, h, -dep, out, self.trim, "ft", drip=False); self.slab(F, z0, z1, h - 0.2, h, -dep, out, dark(self.trim, 0.55), "b")
            if out > 0.05: self.slab(F, z0, z1, h - 0.2, h, 0.0, out, self.trim, "e")
            d = out - 0.06
            for j in range(nb):
                a, b = z0 + j * bw, z0 + (j + 1) * bw; k = kind
                if k == "panels": self.slab(F, a + 0.07, b - 0.07, h + 0.09, h + 1.0, d - 0.03, d + 0.02, (self.acc if (i + j) % 2 else self.acc2) if P.get("check", True) else self.acc, "fkt", mat="metal", lod=(0, 2))
            if kind == "solid": self.slab(F, z0, z1, h, h + 0.98, d - 0.1, d + 0.03, P.get("rail_paint") and lin(P["rail_paint"]) or self.body, "fkt", drip=False)
            elif kind == "half": self.slab(F, z0, z1, h, h + 0.5, d - 0.1, d + 0.03, self.body, "fkt"); self.rail(z0, z1, h + 0.5, 0.52, d, "bars", self.railc)
            elif kind in ("bars", "glass"): self.rail(z0, z1, h + 0.02, 1.02, d, kind, self.railc)
            for j in range(1, nb):
                if cells or j % P.get("fins", 2) == 0: s = z0 + j * bw; self.slab(F, s - 0.07, s + 0.07, h, h + self.fh - 0.2, -dep, 0.0 if cells else -0.05, self.acc if cells and P.get("fin_paint") else self.trim, "fe", lod=(0, 2))
            if i < 5: self.lived(z0, z1, nb, bw, h, -dep, d)
        self._inner(B, z0, z1, self.body)
    def cells(self, F, e): self.balcony(F, e, True)
    def lived(self, z0, z1, nb, bw, h, d0, d1):
        """What people leave on balconies: a chair and a small table, a pot plant, a towel over the rail. Near level only, about one in three."""
        m, p, r = self.m, self.plan, self.r; keep = m.lod
        for j in range(nb):
            x = z0 + (j + r.uniform(0.25, 0.7)) * bw; q = r.random(); m.lod = (0, 0)
            if q < 0.16: st.chair(m, p.P(x, h, d0 + 0.62), p.yaw(x) + r.uniform(-0.7, 0.7), lin(r.choice(["#e9e7df", "#4a4a48", "#8c6b48"])), key=(self.S.key, j, h)); m.lod = (0, 0); m.cyl("metal", p.P(x + 0.55, h, d0 + 0.6), p.P(x + 0.55, h + 0.5, d0 + 0.6), 0.03, 0.24, lin("#d5d2c8"), 8, (0, 1))
            elif q < 0.25: m.cyl("metal", p.P(x, h, d1 - 0.4), p.P(x, h + 0.34, d1 - 0.4), 0.13, 0.18, lin(r.choice(["#a8593a", "#dcd9d0", "#50524f"])), 8, (0, 1)); st.bush(m, p.P(x, h + 0.3, d1 - 0.4), 0.3, r.uniform(0.5, 1.0), key=(self.S.key, j))
            elif q < 0.32:
                tc = lin(r.choice(["#c8503f", "#33709c", "#e3dccb", "#d8b75a", "#4f8f86"])); G = np.array([[p.P(x + u * 0.6, hh, dd) for u in (0, 0.5, 1)] for hh, dd in ((h + 0.8, d1 - 0.05), (h + 1.1, d1), (h + 0.55, d1 + 0.05))]); m.lod = (0, 1); m.grid("cloth", G, tc, uv2=(r.choice([0.0, 5.0]), 0.8))
        m.lod = keep
    def ribbon(self, F, e):
        P, r = self.P, self.r; z0, z1, nb, bw = self.bays(e, P.get("bay", 3.4), P.get("pier", 0.7)); led = P.get("ledge", 0.55)
        for i, h in self.floors():
            hi = min(h + 2.35, h + self.fh - 0.35)
            for j in range(nb):
                a = z0 + j * bw; F.win(a + 0.06, a + bw - 0.06, h + 0.95, hi, cols=max(2, round(bw / 1.2)), bars=0, rev=0.2, sill=False, ac=r.random() < P.get("ac", 0.1), open_=False)
            if led: self.slab(F, z0 - 0.1, z1 + 0.1, hi + 0.06, hi + 0.18, 0.0, led, self.trim, "fte", drip=True); self.slab(F, z0 - 0.1, z1 + 0.1, hi + 0.06, hi + 0.18, 0.0, led, dark(self.trim, 0.55), "b")
            self.slab(F, z0 - 0.05, z1 + 0.05, h + 0.88, h + 0.95, 0.0, 0.05, self.trim, "ftbe", lod=(0, 1), drip=True); self.paints.append((z0, z1, h, h + 0.9, self.acc2))
        if P.get("fins"):
            for j in range(0, nb + 1, P["fins"]): s = z0 + j * bw; self.slab(F, s - 0.05, s + 0.05, self.first + 0.2, self.top, 0.0, 0.32, self.trim if self.n > 6 else self.acc, "fe", lod=(0, 2))
    def punched(self, F, e):
        P, r = self.P, self.r; z0, z1, nb, bw = self.bays(e, P.get("bay_side", 4.4), 1.0); ww = min(P.get("win_w", 1.7), bw - 0.7); far = e.share < 700
        if e.L < 3.0 or ww < 0.6: return
        for i, h in self.floors():
            hi = min(h + 2.3, h + self.fh - 0.3); small = r.random() < 0.0
            for j in range(nb):
                c = z0 + (j + 0.5) * bw; w = ww * (0.55 if (j * 7 + nb) % 5 == 3 else 1.0); lo = h + (1.35 if w < ww else 0.95)
                F.win(c - w / 2, c + w / 2, lo, hi, cols=1 if w < 1.0 else 2, bars=P.get("jalousie", 0), rev=0.15, ac=w >= ww and r.random() < P.get("ac", 0.22), open_=False, simple=far and j > 1)
                if P.get("brows") == "each" and not far: self.slab(F, c - w / 2 - 0.15, c + w / 2 + 0.15, hi + 0.08, hi + 0.16, 0.0, 0.45, self.trim, "ftbe", drip=True)
            if P.get("brows") == "ring" and e.share > 60: self.ring(F, e, hi + 0.08, hi + 0.17, 0.5, self.trim)
        if P.get("tie") and self.n > 1 and e.share > 60:      # the windows of one bay stand in one upright field of the second colour
            for j in range(nb): c = z0 + (j + 0.5) * bw; w = ww * (0.55 if (j * 7 + nb) % 5 == 3 else 1.0); self.paints.append((c - w / 2 - 0.12, c + w / 2 + 0.12, self.first + 0.5, self.top - 0.12, self.acc2))
        elif P.get("course") and self.n and nb > 1:      # or: the windows of one storey lie in one long field between two thin mouldings, as if they were a ribbon
            for i, h in self.floors():
                hi = min(h + 2.3, h + self.fh - 0.3); a, b = z0 + 0.35, z1 - 0.35; self.paints.append((a, b, h + 0.88, hi, self.acc2)); [self.slab(F, a, b, q, q + 0.06, 0.0, 0.07, self.trim, "ft", lod=(0, 1)) for q in (h + 0.82, *(() if P.get("brows") == "ring" else (hi,)))]
        if P.get("stripe") and e.street: self.paints.append((e.a, e.b, self.first + 0.75, self.first + 0.9, self.acc)); self.paints.append((e.a, e.b, self.first + 0.45, self.first + 0.6, self.acc))
        if e.share > 200: F.pipe(e.a + 0.35 if r.random() < 0.5 else e.b - 0.35, self.h0 if self.h0 else 0.0, self.par - 0.25)
    def framed(self, F, e):
        """A band of windows inside one thick concrete frame that stands out from the wall, the panel under the glass in a second colour: the shop block of 1955."""
        P, r = self.P, self.r; m0 = min(0.9, e.L * 0.08); z0, z1, nb, bw = self.bays(e, P.get("bay", 3.2), m0); lo, hi = self.first + 0.35, self.top - 0.12; d = 0.42
        for i, h in self.floors():
            for j in range(nb):
                a = z0 + j * bw; F.win(a + 0.05, a + bw - 0.05, h + 1.0, min(h + 2.4, h + self.fh - 0.3), cols=max(2, round(bw / 1.3)), bars=0, rev=0.16, sill=False, ac=r.random() < P.get("ac", 0.1), open_=False)
        self.paints.append((z0, z1, lo, hi, self.acc if r.random() < 0.45 else self.acc2))
        for a, b in ((lo - 0.16, lo), (hi, hi + 0.16)): self.slab(F, z0 - 0.16, z1 + 0.16, a, b, 0.0, d, self.trim, "fte", drip=True); self.slab(F, z0 - 0.16, z1 + 0.16, a, b, 0.0, d, dark(self.trim, 0.55), "b")
        for s in (z0 - 0.16, z1): self.slab(F, s, s + 0.16, lo, hi, 0.0, d, self.trim, "fe")
        for j in range(1, nb): s = z0 + j * bw; self.slab(F, s - 0.04, s + 0.04, lo, hi, 0.0, d - 0.08, self.trim, "fe", lod=(0, 1))
    def screen(self, F, e):
        """Pierced concrete blocks hung before the windows as sun screen, open at one or two bays where the glass shows."""
        P, r, m = self.P, self.r, self.m; z0, z1, nb, bw = self.bays(e, P.get("bay", 3.6), 0.6); lo, hi = self.first + 0.45, self.top - 0.1; gap = {r.randrange(nb)} | ({nb // 2} if nb > 5 else set()); d = 0.38; run = None
        for i, h in self.floors():
            for j in range(nb): a = z0 + j * bw; F.win(a + 0.25, a + bw - 0.25, h + 0.9, min(h + 2.35, h + self.fh - 0.35), cols=max(2, round(bw / 1.4)), bars=0, rev=0.14, sill=j in gap, open_=False, simple=j not in gap)
        for j in range(nb + 1):
            if j < nb and j not in gap: run = j if run is None else run; continue
            if run is None: continue
            a, b = z0 + run * bw, z0 + j * bw; run = None; self.rail(a, b, lo, hi - lo, d, "blocks", self.trim if r.random() < 0.7 else self.acc2, (0, 3))
            self.slab(F, a - 0.1, b + 0.1, hi, hi + 0.14, 0.0, d + 0.1, self.trim, "fte", drip=True); self.slab(F, a - 0.1, b + 0.1, hi, hi + 0.14, 0.0, d + 0.1, dark(self.trim, 0.55), "b"); self.slab(F, a - 0.1, b + 0.1, lo - 0.14, lo, 0.0, d + 0.1, self.trim, "ftbe")
            for s in (a - 0.1, b): self.slab(F, s, s + 0.1, lo, hi, 0.0, d + 0.1, self.trim, "fe")
    def blades(self, F, e):
        """Upright metal blades before a band of glass, close together, in the shop's second colour."""
        P, r = self.P, self.r; z0, z1, nb, bw = self.bays(e, P.get("bay", 3.4), min(1.4, e.L * 0.1)); lo, hi = self.first + 0.3, self.top + 0.05; c = self.acc if r.random() < 0.5 else ALU
        for i, h in self.floors():
            for j in range(nb): a = z0 + j * bw; F.win(a + 0.04, a + bw - 0.04, h + 0.7, min(h + 2.5, h + self.fh - 0.25), cols=max(2, round(bw / 1.3)), bars=0, rev=0.16, sill=False, open_=False)
        n = max(2, int((z1 - z0) / (0.62 if e.L < 40 else 0.9)))
        for k in range(n + 1): s = z0 + (z1 - z0) * k / n; self.slab(F, s - 0.025, s + 0.025, lo, hi, 0.05, 0.4, c, "fe", mat="metal", lod=(0, 2))
        for h in (lo - 0.12, hi): self.slab(F, z0 - 0.15, z1 + 0.15, h, h + 0.12, 0.0, 0.46, self.trim, "ftbe", drip=True)
    def crest(self, F, e, kind):
        """What stands up over the roof line of a small house: a stepped middle, a square sign tower at one end, a coloured band with stripes, a fin."""
        P, m, r, p = self.P, self.m, self.r, self.plan; h, t = self.par, P.get("tower_h", 1.4); g = self.first if self.n else self.par - 1.0; w = min(e.L * 0.34, 9.0); c = (e.a + e.b) / 2
        def block(a, b, lo, top, d0, d1, col, cap=True):
            self.slab(F, a, b, lo, top, d0, d1, col, "ftek", drip=False)
            if cap: self.slab(F, a - 0.05, b + 0.05, top, top + 0.09, d0 - 0.05, d1 + 0.06, self.trim, "ftbek")
        if kind == "step": block(c - w / 2, c + w / 2, h - 0.5, h + t * 0.75, -0.3, 0.1, self.body); block(c - w * 0.28, c + w * 0.28, h - 0.5, h + t * 1.2, -0.32, 0.16, self.acc2)
        elif kind == "tower": w = min(3.4, e.L * 0.25); s = e.a + 0.02 if r.random() < 0.5 else e.b - w - 0.02; block(s, s + w, g + 0.1, h + t, -0.35, 0.34, lin(r.choice(["#c9bda8", "#b9a88c", "#5f9a98", "#c07f62", "#d9b98a", "#7f9aa3"])) if r.random() < 0.7 else self.acc2); self.sign_tower(F, s + w / 2, (g + h + t) / 2, h + t - g)
        elif kind == "fin": s = e.a + e.L * r.choice([0.12, 0.34, 0.66, 0.88]); [self.slab(F, s + k * 0.42 - 0.09, s + k * 0.42 + 0.09, g - 0.2 if self.n else 0.3, h + t - 0.35 * abs(k), -0.1, 0.4, self.acc if k == 0 else self.trim, "ftek") for k in (-1, 0, 1)]
        elif kind == "band":
            for q, cc in ((0.12, self.acc), (0.34, self.acc), (0.56, self.acc)): self.slab(F, e.a, e.b, h - q - 0.07, h - q, 0.0, 0.05, cc, "ftbe", lod=(0, 2))
    def sign_tower(self, F, s, y, high):
        """Upright letters on the tower."""
        nm = self.P.get("tower_name"); cap = min(0.5, (high - 1.0) / len(nm) / 1.42) if nm and self.n else 0
        if cap > 0.2: self.letters(nm, s, y, 0.36, cap, lin(self.r.choice(["#fff4e0", "#ffd7c0", "#cfe6ff"])), "BebasNeue-Regular", vertical=True, glow=True)
    def gallery(self, F, e):
        """Motel walk: doors and slatted windows open on an outside corridor with a light rail, thin posts to the roof, one stair cage of pierced blocks."""
        P, m, r = self.P, self.m, self.r; dep, pier = pier_of(P, "gallery", e.L); z0, z1, nb, bw, B = self._loggia(F, e, dep, pier, P.get("bay", 4.4)); kind = "glass" if P.get("rail") == "glass" else "bars"; cage = r.randrange(nb) if nb > 3 else -1; doorc = [lin(c) for c in P.get("doors", ["#3f8f93", "#3f8f93", "#d9d6cc"])]
        for i, h in self.floors():
            for j in range(nb):
                a = z0 + j * bw
                if j == cage: continue
                fl = (j + i) % 2; da = a + 0.35 if fl else a + bw - 1.27; B.door(da, da + 0.92, h + 2.12, 1, rev=0.08, base=h + 0.02, col=doorc[0], glass=False); wa = a + 1.55 if fl else a + 0.45; B.win(wa, wa + min(bw - 2.1, 1.9), h + 0.95, h + 2.12, cols=2, bars=4, rev=0.1, ac=r.random() < 0.25, kind=0.15, open_=False)
                m.lod = (0, 1); m.box("lamp", self.plan.P(da + (1.1 if fl else -0.18), h + 1.9, -dep + 0.06), (0.1, 0.18, 0.1), lin("#ffd9a0"), self.plan.yaw(da), uv2=(0.3, 0))
            self.slab(F, z0, z1, h - 0.17, h, -dep, 0.04, self.trim, "ft"); self.slab(F, z0, z1, h - 0.17, h, -dep, 0.04, dark(self.trim, 0.55), "b")
            for j in range(nb):
                if j != cage: self.rail(z0 + j * bw, z0 + (j + 1) * bw, h + 0.02, 1.02, -0.02, kind, self.railc)
        if cage >= 0: a = z0 + cage * bw; self.rail(a, a + bw, self.first, self.top - self.first, 0.0, "blocks", self.trim, (0, 3))
        for j in range(0, nb + 1, P.get("posts", 1)): s = min(max(z0 + j * bw, z0 + 0.05), z1 - 0.05); self.slab(F, s - 0.05, s + 0.05, self.first, self.top, -0.09, 0.01, self.trim, "fe", mat="metal", lod=(0, 2))
        self._inner(B, z0, z1, self.body)
    def curtain(self, F, e):
        z0, z1, nb, bw = self.bays(e, self.P.get("bay", 3.0), 0.35)
        for i, h in self.floors():
            for j in range(nb): a = z0 + j * bw; F.win(a + 0.03, a + bw - 0.03, h + 0.12, h + self.fh - 0.28, cols=2, bars=0, rev=0.12, sill=False, open_=False)
            self.slab(F, z0 - 0.2, z1 + 0.2, h - 0.24, h + 0.08, 0.0, 0.3, self.trim, "ftbe", drip=False)

    # ---- ground floors
    def lit(self, s0, s1, power=0.5):
        if s1 - s0 > 1 and self.kerb > 2.2: st.pavement_light(self.m, self.S.flat if self.E[0].a <= s0 <= self.E[0].b and len(self.E) == 4 else self.plan, s0, s1, 0.05, min(self.kerb - 0.4, 4.0), lin("#ffe0b4"), power, GROUND + 0.05, band=True)
    def shops(self, F, e):
        """Shops under one common canopy or under awnings: tiled foot, wide panes with a set-back door, letters on the wall above. Nothing repeats: name, letters and colour belong to the shop."""
        P, m, r, p = self.P, self.m, self.r, self.plan; g = self.first
        if not e.seen: return
        if not (e.street or e.share > 900) or e.L < 4.0:
            if e.L > 3 and e.share > 20:
                service(F, e.a + 0.4, e.b - 0.4, g, (self.S.key, "side"), lamps=e.share > 200)
                if self.n == 0 and self.par > 5.6 and e.share > 60: k_ = max(1, round(e.L / 4.6)); [F.win(e.a + (j + 0.5) * e.L / k_ - 0.95, e.a + (j + 0.5) * e.L / k_ + 0.95, self.par - 1.75, self.par - 0.8, cols=2, bars=0, rev=0.12, simple=True) for j in range(k_)]      # the upper half of a high hall
                for q in range(1, int(e.L / 9.0) + 1 if e.share > 200 else 0): x = e.a + q * e.L / (int(e.L / 9.0) + 1); self.slab(F, x - 0.16, x + 0.16, LOW, self.par - 0.1, 0.0, 0.07, self.body, "fe", lod=(0, 1))      # piers of the block wall under the plaster
            self.paints.append((e.a, e.b, LOW, 0.45, dark(self.body, 0.72)))
            return
        name = P["shops"]; manner = P.get("manner", "canopy"); sign_h = P.get("sign_band", 0.95); hh = min(P.get("head", 3.0), g - sign_h - 0.15); z0, z1 = e.a + 0.35, e.b - 0.35; ws = []; s = z0
        while z1 - s > 0.5:      # bays of different width, as leased
            w = r.uniform(*P.get("widths", (5.0, 9.5))); w = z1 - s if z1 - s < w + 4.2 else w; ws.append((s, s + w)); s += w
        self.high = rnd(self.S.key, "high").choice(["blocks", "windows", "blocks"]); fascia = []; cw = P.get("canopy", 1.7); cw = min(cw, self.kerb - 0.9)
        for j, (a, b) in enumerate(ws):
            sp = name(); a += 0.17; b -= 0.17; dw = 0.98 * (2 if b - a > 7.5 and r.random() < 0.5 else 1); left = r.random() < 0.5; mid = b - a > 6.5 and r.random() < 0.45; da = (a + b - dw) / 2 if mid else a + 0.12 if left else b - 0.12 - dw; db = da + dw; bulk = r.choice([0.3, 0.42, 0.42, 0.6]); c = [r.random(), 0, sp["trade"], 1.0]
            for x0, x1 in ((a, da - 0.1), (db + 0.1, b)):
                if x1 - x0 < 0.5: continue
                self.pane(F, x0, x1, bulk, hh, [c[0], max(1, round((x1 - x0) / 1.55)) / 16.0, c[2], 1.0], 0.16); self.paints.append((x0 - 0.1, x1 + 0.1, LOW, bulk, sp["foot"]))
            self.pane(F, da, db, 0.02, hh, [c[0], (dw > 1.2 and 2 or 1) / 16.0, c[2], 0.0], 0.55, True)      # door set back from the window line
            m.lod = (0, 0)
            for x in ([da + dw / 2 - 0.09, da + dw / 2 + 0.09] if dw > 1.2 else [da + 0.13 if left else db - 0.13]): m.tube("chrome", [p.P(x, 0.8, -0.47), p.P(x, 1.45, -0.47)], 0.015, ALU, 5)
            m.lod = (0, 2); m.slab(p, "metal", da - 0.03, db + 0.03, 2.2, 2.27, -0.55, -0.45, ALU, "fb"); m.lod = (0, 3)
            if manner == "awnings" and cw > 0.7:
                m.lod = (0, 3); st.awning(m, p, a - 0.05, b + 0.05, hh + 0.35, cw * 0.75, 0.75, sp["awning"], (self.S.key, j), sp["stripes"], frame=True, bay=1.6, valance=0.2)
            if manner == "tiles": self.paints.append((a - 0.17, b + 0.17, hh, g + 0.02, sp["band"]))
            fascia.append((a, b, sp))
        cy = hh + 0.12
        if manner == "canopy" and cw > 0.6:      # one concrete shelf along the whole front, lamps under it
            q = len(m.parts); self.slab(F, e.a, e.b, cy, cy + 0.2, 0.0, cw, self.trim, "fte", drip=False); self.slab(F, e.a, e.b, cy, cy + 0.2, 0.0, cw, dark(self.trim, 0.5), "b"); self.keep(q, 1); self.slab(F, e.a, e.b, cy + 0.06, cy + 0.12, cw, cw + 0.012, self.acc, "f", mat="metal", lod=(0, 1))
            m.lod = (0, 1)
            for q in range(int(e.L / 2.6)): c = p.P(e.a + (q + 0.5) * e.L / int(e.L / 2.6), cy, cw * 0.55); m.cyl("lamp", c - (0, 0.015, 0), c, 0.09, 0.09, lin("#fff0d2"), 8, (1, 0), uv2=(0.6, 0))
            for x in np.arange(e.a + 1.2, e.b - 0.6, 5.2): m.lod = (0, 1); m.tube("metal", [p.P(x, cy + 0.2, cw - 0.25), p.P(x, min(cy + 1.1, g + 0.4), 0.02)], 0.014, ALU, 4)
            m.lod = (0, 3)
        for a, b, sp in fascia:
            w = b - a; base = cy + 0.24 if manner == "canopy" else hh + 0.42 if manner == "awnings" else hh + 0.12; room = min(self.par if self.n == 0 else g + 0.75, base + 1.3) - base - 0.1; cap = min(sp["cap"], room * 0.62); mid = base + room / 2; col = sp["ink"]; lt = sp["kind"]
            if cap < 0.16: continue
            back = 0.0
            if lt != "box" and manner != "tiles" and w > 3 and room > 0.55 and rnd(self.S.key, "panel", round(a, 1)).random() < 0.5:      # the tenant's own board of enamelled sheet or timber over the full width of the shop
                back = 0.06; pc = sp["plate"]; dk = sum(pc[:3]) < 0.6; self.slab(F, a - 0.08, b + 0.08, base, base + room, 0.0, back, pc, "ftbe", mat="metal", lod=(0, 2))
                if dk != (sum(col[:3]) > 1.2) and lt == "plain": col = lin("#f3f1ea") if dk else lin("#22262a")
            if lt == "box":      # lit cabinet
                hb = min(room, cap * 1.75); W = min(w - 0.4, max(1.8, len(sp["name"]) * cap * 0.62 + 0.6)); c = (a + b) / 2; self.slab(F, c - W / 2, c + W / 2, mid - hb / 2, mid + hb / 2, 0.0, 0.16, sp["plate"], "ftbe", mat="metal", lod=(0, 2)); m.lod = (0, 2)
                m.quad("glow", [p.P(x, y, 0.17) for x, y in ((c - W / 2, mid - hb / 2), (c + W / 2, mid - hb / 2), (c + W / 2, mid + hb / 2), (c - W / 2, mid + hb / 2))], sp["plate"], ((-0.4, -0.2), (0.4, -0.2), (0.4, 0.2), (-0.4, 0.2)), uv2=(2.6, 1)); self.letters(sp["name"], c, mid, 0.17, cap, col, sp["font"], neon=False, back=False, wmax=W - 0.3)
            else: self.letters(sp["name"], (a + b) / 2 if sp["mid"] else a + min(w * 0.5, 0.35 + len(sp["name"]) * cap * 0.36), mid, 0.02 + back, cap, col, sp["font"], neon=lt == "lit", wmax=w - 0.5, glow=lt == "lit")
            y0, y1 = base + room + 0.12, self.par - 0.42      # a tall front of one storey: over the names pierced blocks before the vents, or a row of high windows
            if self.n == 0 and y1 - y0 > 0.55 and w > 3:
                if self.high == "blocks": self.rail(a, b, y0, y1 - y0, 0.07, "blocks", self.trim, (0, 3)); self.paints.insert(0, (a, b, y0, y1, dark(self.body, 0.32))); self.slab(F, a - 0.1, b + 0.1, y0 - 0.1, y0, 0.0, 0.16, self.trim, "ftbe", lod=(0, 1)); self.slab(F, a - 0.1, b + 0.1, y1, y1 + 0.1, 0.0, 0.16, self.trim, "ftbe", lod=(0, 1))
                else: k_ = max(1, round(w / 2.2)); [F.win(a + i * w / k_ + 0.12, a + (i + 1) * w / k_ - 0.12, y0, y1, cols=2, bars=0, rev=0.12, simple=True) for i in range(k_)]
            if sp["blade"] and cw > 1.0 and manner != "awnings":      # small sign hung across the pavement, read by people on foot
                x = a + 0.7; y = cy - 0.36; m.lod = (0, 1); m.slab(p, "metal", x - 0.03, x + 0.03, y - 0.17, y + 0.17, cw * 0.25, cw * 0.25 + 1.0, sp["plate"], "ftbe")
                for sg in (-1, 1): self.letters(sp["name"], x, y, 0, 0.13, col, sp["font"], neon=False, back=False, wmax=0.86, at=p.P(x + sg * 0.035, y, cw * 0.25 + 0.5) - p.V(x, (sg, 0, 0)) * 0.06, right=p.V(x, (0, 0, -sg)))
        m.lod = (0, 3); self.lit(e.a, e.b, 0.55)
    def pane(self, F, a, b, lo, hi, col, rev, door=False):
        """One sheet of shop glass over all panes of a window (vitrine draws the bars); the far levels keep it nearly flush."""
        F.holes.append(dict(a=a, b=b, lo=lo, hi=hi, rev=rev, door=door)); m, p = self.m, self.plan; keep = m.lod
        for lod, d in (((0, 1), -rev + 0.02), ((2, 3), -0.03)): m.lod = lod; m.quad("vitrine", [p.P(a, lo, d), p.P(b, lo, d), p.P(b, hi, d), p.P(a, hi, d)], col, uv2=(b - a, hi - lo))
        m.lod = (0, 1)
        if not door: m.slab(p, "metal", a - 0.02, b + 0.02, lo - 0.03, lo + 0.03, -rev, 0.03, ALU, "ft"); F.drips.append((a, b, lo - 0.03))
        m.lod = keep
    def lobby(self, F, e):
        """Hotel or tall flats: high glass to the hall, a flat canopy over the drive on its own legs, planters, the name; a hedge towards the pavement where the house stands back."""
        P, m, r, p = self.P, self.m, self.r, self.plan; g = self.first
        if not e.seen: return
        if not e.street or e.L < 9:
            if e.L > 5 and e.share > 250: self.louvres(F, e.a + 1.0, e.b - 1.0, 0.9, g - 1.0)
            return
        cx = e.a + e.L * P.get("door_at", 0.5); hw = min(5.5, e.L * 0.3); top = min(g - 0.55, 4.2); c = [r.random(), 0, 0.9, 1]
        n = max(2, round(2 * hw / 1.5)); self.pane(F, cx - hw, cx - 1.25, 0.05, top, [c[0], (n // 2) / 16, 0.3, 1.0], 0.3); self.pane(F, cx + 1.25, cx + hw, 0.05, top, [c[0] * 0.7, (n // 2) / 16, 0.3, 1.0], 0.3); self.pane(F, cx - 1.1, cx + 1.1, 0.02, top, [c[0], 2 / 16, 0.3, 0.0], 0.3, True)
        m.lod = (0, 0)
        for x in (cx - 0.1, cx + 0.1): m.tube("chrome", [p.P(x, 0.7, -0.2), p.P(x, 1.6, -0.2)], 0.018, ALU, 5)
        self.paints.append((cx - hw - 0.5, cx + hw + 0.5, LOW, g - 0.1, self.acc2 if P.get("stone") is None else lin(P["stone"])))
        for a, b in ((e.a + 1.0, cx - hw - 1.2), (cx + hw + 1.2, e.b - 1.0)):
            if b - a < 2.5: continue
            q = P.get("wings", "glass")
            if q == "louvres": self.louvres(F, a, b, 0.7, g - 0.7)
            elif q == "blocks": F.holes.append(dict(a=a, b=b, lo=0.6, hi=g - 0.7, rev=0.3, door=True)); self.rail(a, b, 0.6, g - 1.3, -0.12, "blocks", self.trim, (0, 3)); m.lod = (0, 3); m.strip(p, "solid_matt", (a, 0.6, -0.3), (b, 0.6, -0.3), (a, g - 0.7, -0.3), (b, g - 0.7, -0.3), lin("#17181a"), (0, 0, 1))
            else: self.pane(F, a, b, 0.5, min(g - 0.8, 3.3), [r.random(), max(1, round((b - a) / 1.7)) / 16, 0.86, 1.0], 0.2)
        dep = min(P.get("canopy", 5.0), self.kerb - 1.0); ch = min(3.5, g - 0.4)
        if dep > 1.2:
            m.lod = (0, 3); x0, x1 = cx - hw * 0.8, cx + hw * 0.8; k = P.get("canopy_shape", "flat")
            up = 0.0
            if k in ("arch", "wing"):      # a thin shell of concrete: one flat arch over the drive, or a wing that rises towards the street
                nf = 10 if k == "arch" else 1; rise = 1.05 if k == "arch" else 0.0; lift = 0.75 if k == "wing" else 0.0; up = rise * 0.72 + lift; th = 0.16; cc, dc = self.trim, dark(self.trim, 0.55); q0 = len(m.parts)
                z = [(x0 + (x1 - x0) * i / nf, ch - 0.35 * (rise > 0) + rise * (1 - (2 * i / nf - 1) ** 2)) for i in range(nf + 1)]
                for (sa, ha), (sb, hb) in zip(z[:-1], z[1:]):
                    f = np.array([-(hb - ha) / (sb - sa), 1.0, -lift / dep]); m.strip(p, MAT, (sa, ha + th, 0.0), (sb, hb + th, 0.0), (sa, ha + th + lift, dep), (sb, hb + th + lift, dep), cc, tuple(f)); m.strip(p, MAT, (sa, ha, 0.0), (sb, hb, 0.0), (sa, ha + lift, dep), (sb, hb + lift, dep), dc, tuple(-f)); m.strip(p, MAT, (sa, ha + lift, dep), (sb, hb + lift, dep), (sa, ha + th + lift, dep), (sb, hb + th + lift, dep), cc, (0, 0, 1))
                for (sa, ha), sg in ((z[0], -1), (z[-1], 1)): m.strip(p, MAT, (sa, ha, 0.0), (sa, ha + lift, dep), (sa, ha + th, 0.0), (sa, ha + th + lift, dep), cc, (sg, 0, 0))
                self.keep(q0, 2)
            elif k == "folded":      # thin folded plate, a favourite of the coast in 1957
                nf = max(3, round((x1 - x0) / 1.6)); z = [(x0 + (x1 - x0) * i / (2 * nf), ch + (0.42 if i % 2 else 0.0)) for i in range(2 * nf + 1)]
                for (sa, ha), (sb, hb) in zip(z[:-1], z[1:]):
                    f = (-(hb - ha) / (sb - sa), 1.0, 0.0); m.strip(p, MAT, (sa, ha + 0.1, 0.0), (sb, hb + 0.1, 0.0), (sa, ha + 0.1, dep), (sb, hb + 0.1, dep), self.trim, f); m.strip(p, MAT, (sa, ha, 0.0), (sb, hb, 0.0), (sa, ha, dep), (sb, hb, dep), dark(self.trim, 0.55), (-f[0], -1.0, 0.0)); m.strip(p, MAT, (sa, ha, dep), (sb, hb, dep), (sa, ha + 0.1, dep), (sb, hb + 0.1, dep), self.trim, (0, 0, 1))
            else:
                q = len(m.parts); self.slab(F, x0, x1, ch, ch + 0.32, 0.0, dep, self.trim, "fte"); self.slab(F, x0, x1, ch, ch + 0.32, 0.0, dep, dark(self.trim, 0.5), "b"); self.keep(q, 1); m.lod = (0, 2); m.tube("lamp", [p.P(x0, ch - 0.01, dep - 0.12), p.P(x1, ch - 0.01, dep - 0.12)], 0.02, lin("#ffe2b0"), 4, uv2=(0.35, 0))
            m.lod = (0, 2)
            for x in (x0 + 0.5, x1 - 0.5): m.cyl(MAT, p.P(x, GROUND - 0.3, dep - 0.5), p.P(x, ch + (0.65 if k == "wing" else 0.1), dep - 0.5), 0.13, 0.13, self.trim, 10, (0, 0))
            m.lod = (0, 1)
            for i in range(3):
                for q in (0.35, 0.72): c = p.P(x0 + (x1 - x0) * (i + 0.5) / 3, ch + {"wing": 0.75 * q, "arch": -0.35 + 1.05 * (1 - (2 * (i + 0.5) / 3 - 1) ** 2)}.get(k, 0.0), dep * q); m.cyl("lamp", c - (0, 0.02, 0), c, 0.1, 0.1, lin("#fff0d2"), 8, (1, 0), uv2=(0.7, 0))
            st.shade(m, p.P(cx, GROUND, dep * 0.5), hw * 0.8, dep * 0.6, 0.3, p.yaw(cx), True); m.lod = (0, 3)
        for sg in (-1, 1): st.planter(m, p.P(cx + sg * 2.1, GROUND, 0.55), 1.4, 0.5, 0.6, dark(self.trim, 0.9), 0.8, p.yaw(cx), (self.S.key, sg))
        if P.get("name"):
            cap = P.get("name_cap", 0.5); y = min(ch + 0.42 + (up if dep > 1.2 else 0.0) + cap * 0.7, g + 0.25 + (up if dep > 1.2 else 0.0))
            if P.get("sign", "canopy") == "canopy" and dep > 1.2: self.letters(P["name"], cx, y, dep - 0.15, cap, lin(P.get("neon", "#fff2d8")), P.get("font", "JosefinSans"), weight=P.get("weight"), wmax=hw * 1.5)
            elif P.get("sign") == "wall": self.letters(P["name"], e.a + e.L * 0.2, g - 0.9, 0.02, cap, lin(P.get("neon", "#fff2d8")), P.get("font", "JosefinSans"), weight=P.get("weight"), wmax=e.L * 0.33, glow=True)
        if dep > 1.2 and P.get("name"): self.valet(cx, hw, dep)
        self.lit(cx - hw, cx + hw, 0.7); self.forecourt(e, cx, max(3.2, hw * 0.75), P.get("hedge", True))
    def valet(self, cx, hw, dep):
        """What makes a hotel's door look open: a paved drive from the kerb, the valet's desk under its umbrella, brass posts with a rope, a luggage cart."""
        m, p, r = self.m, self.plan, self.r; y = GROUND; x = cx + hw * 0.8 * r.choice([-1, 1]); s1 = 1 if x > cx else -1; yaw = p.yaw(cx); wood = lin(r.choice(["#4a3322", "#2b2d2f", "#6b4a32"])); brass = lin("#a8874a"); cloth = lin(r.choice(["#1f2c44", "#e9e4d6", "#5b1f22", "#2f6f6a"]))
        m.lod = (0, 1); m.slab(p, MAT, cx - hw * 0.85, cx + hw * 0.85, y - 0.2, y + 0.035, 0.0, max(self.kerb - 0.25, 1.0), lin(r.choice(["#b7a58d", "#a89c8b", "#c2b6a4", "#9a8f86"])), "fte")
        d = min(dep + 0.5, self.kerb - 1.2); c = p.P(x, 0, d); m.lod = (0, 0); m.box("metal", c + (0, y + 0.55, 0), (0.62, 1.1, 0.46), wood, yaw); m.box("metal", c + (0, y + 1.13, 0), (0.72, 0.05, 0.56), lin("#e8e4da"), yaw); m.box("metal", c + np.array([0, y + 0.7, 0]) + p.V(x, (0, 0, 1)) * 0.24, (0.4, 0.4, 0.02), cloth, yaw)
        if self.kerb > 4: m.lod = (0, 1); st.umbrella(m, p.P(x + s1 * 0.7, y, d), 1.15, 2.35, cloth, (self.S.key, "valet"), lamp=False)
        m.lod = (0, 0); q = [p.P(cx + sg * 1.35, y, u) for sg in (-1, 1) for u in (0.9, min(2.4, dep))]
        for v in q: m.cyl("chrome", v, v + (0, 0.95, 0), 0.025, 0.025, brass, 7, (0, 1)); m.cyl("chrome", v, v + (0, 0.03, 0), 0.16, 0.14, brass, 10, (0, 1))
        for u, v in ((q[0], q[1]), (q[2], q[3])): m.tube("cloth", [u + (v - u) * t + (0, 0.88 - 0.22 * (1 - (2 * t - 1) ** 2), 0) for t in (0, 0.25, 0.5, 0.75, 1)], 0.018, lin("#6b1f24"), 5)
        if r.random() < 0.6 and hw > 3: v = p.P(cx - s1 * hw * 0.62, y, 1.0); m.box("metal", v + (0, 0.22, 0), (1.05, 0.05, 0.55), lin("#5b1f22"), yaw); e_ = p.V(cx, (1, 0, 0)) * 0.5; m.tube("chrome", [v - e_ + (0, 0.22, 0), v - e_ + (0, 1.5, 0), v + (0, 1.78, 0), v + e_ + (0, 1.5, 0), v + e_ + (0, 0.22, 0)], 0.018, brass, 6); m.box("cloth", v + (0, 0.45, 0), (0.6, 0.42, 0.3), lin("#3b3f46"), yaw + 0.1)
        m.lod = (0, 3)
    def forecourt(self, e, cx, gate, hedge=True):
        """Between the house and the pavement: clipped hedge on a low wall with openings for the drive, beds and palms behind it."""
        m, p, r = self.m, self.plan, self.r; line = self.kerb - 3.2      # three metres of pavement stay free
        if line < 1.4: 
            return
        m.lod = (0, 3)
        for a, b in ((e.a + 0.3, cx - gate), (cx + gate, e.b - 0.3)):
            if b - a < 2.0 or not hedge: continue
            wc = dark(self.trim, 0.93); m.lod = (0, 3); m.slab(p, MAT, a, b, LOW, 0.38, line - 0.55, line, wc, "ftek"); m.lod = (0, 2); st.hedge(m, p, a + 0.05, b - 0.05, line - 0.5, line - 0.05, 0.36, 0.36 + r.uniform(0.5, 0.95), lin(r.choice(["#34491f", "#3d5426", "#2f4a26"])), key=self.S.key)
            if line > 3.0:
                n = max(1, int((b - a) / 7.5))
                for i in range(n): self.S.obj("palm_coconut_tall" if r.random() < 0.6 else "palm_date", p.P(a + (b - a) * (i + 0.5) / n + r.uniform(-0.8, 0.8), GROUND - 0.05, line - 1.4), r.uniform(0, 6.28), r.uniform(0.6, 0.95))
                for i in range(int((b - a) / 2.4)): x = a + 0.8 + i * 2.4; m.lod = (0, 2); st.bush(m, p.P(x, GROUND - 0.1, line - 1.2 - r.uniform(0, 0.6)), r.uniform(0.35, 0.6), r.uniform(0.7, 1.3), lin(r.choice(["#46682a", "#3d5a2b", "#5f7434", "#6a3f33"])), key=(self.S.key, i))
        m.lod = (0, 3)
    def louvres(self, F, a, b, lo, hi):
        """Garage or plant room behind fixed blades."""
        m, p = self.m, self.plan; F.holes.append(dict(a=a, b=b, lo=lo, hi=hi, rev=0.25, door=True)); m.lod = (0, 3); m.strip(p, "solid_matt", (a, lo, -0.25), (b, lo, -0.25), (a, hi, -0.25), (b, hi, -0.25), lin("#121314"), (0, 0, 1)); m.lod = (0, 1); n = max(3, int((hi - lo) / 0.24))
        for i in range(n): h = lo + (hi - lo) * i / n; m.strip(p, "metal", (a, h, -0.04), (b, h, -0.04), (a, h + 0.17, -0.17), (b, h + 0.17, -0.17), dark(self.trim, 0.72), (0, 0.6, 0.8))
        m.lod = (2, 3); m.strip(p, "metal", (a, lo, -0.1), (b, lo, -0.1), (a, hi, -0.1), (b, hi, -0.1), dark(self.trim, 0.38), (0, 0, 1)); m.lod = (0, 3)
    def flats(self, F, e):
        """Low flats and motels: doors with a step and a lamp, slatted windows, pierced blocks beside the entrance, name in script, hedge in front."""
        P, m, r, p = self.P, self.m, self.r, self.plan; g = self.first
        if not e.seen or e.L < 3.5: return
        z0, z1, nb, bw = self.bays(e, P.get("bay", 4.4), 0.6); ent = nb // 2 if e.street and e.L > 7 else -1
        for j in range(nb):
            a = z0 + j * bw; c = a + bw / 2
            if j == ent:
                F.door(c - 0.95, c + 0.95, 2.45, 2, base=0.02, col=self.frame, rev=0.35); self.slab(F, c - 1.6, c + 1.6, 2.65, 2.8, 0.0, min(1.5, self.kerb - 1.0), self.trim, "fte", drip=True); self.slab(F, c - 1.6, c + 1.6, 2.65, 2.8, 0.0, min(1.5, self.kerb - 1.0), dark(self.trim, 0.5), "b")
                m.lod = (0, 2); m.deck(p, MAT, [(c - 1.3, 0), (c + 1.3, 0), (c + 1.3, 1.1), (c - 1.3, 1.1)], LOW, 0.0, dark(self.trim, 0.8), "ts"); m.lod = (0, 1); q = p.P(c, 2.65, 0.6); m.cyl("lamp", q - (0, 0.03, 0), q, 0.12, 0.12, lin("#ffe2b0"), 8, (1, 0), uv2=(0.6, 0))
                if P.get("name"): self.letters(P["name"], c + (bw * 1.1 if nb > 2 else 0), g + (0.45 if self.n and P.get("face") != "gallery" else 0.0) - (0.35 if P.get("face") == "gallery" or not self.n else 0), 0.02, P.get("name_cap", 0.42), lin(P.get("neon", "#2d4f58")), P.get("script", "Yellowtail-Regular"), neon=P.get("lit_name", False), wmax=bw * 1.9)
                continue
            if e.street and abs(j - ent) == 1 and P.get("blocks", True) and r.random() < 0.6: self.rail(c - bw * 0.32, c + bw * 0.32, 0.5, g - 1.1, 0.03, "blocks", self.trim, (0, 3)); continue
            w = min(1.9, bw - 1.0); F.win(c - w / 2, c + w / 2, 0.95, min(2.3, g - 0.4), cols=2, bars=P.get("jalousie", 4), rev=0.14, ac=r.random() < 0.3, open_=False)
        self.paints.append((e.a, e.b, LOW, 0.32, dark(self.acc if P.get("dado") else self.body, 0.62)))
        if e.street: self.forecourt(e, z0 + (ent + 0.5) * bw if ent >= 0 else (e.a + e.b) / 2, 1.7, True)
        m.lod = (0, 3)
    def garage(self, F, e):
        if e.seen and e.L > 4: self.louvres(F, e.a + 0.8, e.b - (4.8 if e.street and e.L > 12 else 0.8), 0.9, self.first - 0.8)
        if e.street and e.L > 12: F.door(e.b - 4.0, e.b - 0.9, min(2.6, self.first - 0.6), 4, base=0.0, col=dark(self.trim, 0.6), glass=False, rev=0.3)


def pylon(H, e, s0, s1, top, name, neon):
    """Blank coloured slab that rises over the roof with the name down it."""
    m, p, P = H.m, H.plan, H.P; m.lod = (0, 3); m.slab(p, MAT, s0, s1, LOW, top, -0.4, 0.45, H.acc, "fte", drip=top); m.slab(p, MAT, s0, s1, H.par, top, -0.4, 0.45, H.acc, "k"); m.slab(p, MAT, s0 - 0.05, s1 + 0.05, top, top + 0.08, -0.45, 0.5, H.trim, "ftbek")
    n = len(name); cap = min(0.62, (top - H.first - 1.6) / n / 1.42); H.letters(name, (s0 + s1) / 2, (top + H.first) / 2 + 0.3, 0.47, cap, neon, P.get("font", "JosefinSans"), vertical=True, weight=P.get("weight"), glow=True)
    T = P.get("lights")
    if T and T["crown"]: m.lod = (0, 2); tube(m, [p.P(s0 + 0.08, H.first + 0.4, 0.49), p.P(s0 + 0.08, top - 0.1, 0.49), p.P(s1 - 0.08, top - 0.1, 0.49), p.P(s1 - 0.08, H.first + 0.4, 0.49)], lin(T["crown"]), 0.03 + 0.9 * (H.S.origin[0] * 0.137 % 1.0))


def coast(S, P):
    """make= of every house here. P: face, base (shops, lobby, flats, garage), colours; S.fp the true outline, P['upper'] volumes above it, P['seen'] shares by edge."""
    H = House(S, P); g = P.get("ground", 4.2); parh = P.get("parapet", 0.7); tot = max(S.H, 3.2); n = P["storeys"]; m = S.m
    if n <= 1 or tot - parh - g < 2.5: n = 1; par = tot; first = tot - min(parh, tot * 0.18); fh = 3.0
    else:
        n = min(n, max(2, int((tot - parh - g) / 2.6) + 1)); fh = (tot - parh - g) / (n - 1)
        if fh > 3.9: n = int(round((tot - parh - g) / 3.1)) + 1; fh = (tot - parh - g) / (n - 1)
        par = tot; first = g
    seen = P.get("seen") or [1000] * len(S.fp); base = getattr(H, P.get("base", "flats")); pts, sh = outline(S.fp, seen)
    H.volume(pts, sh, 0.0, n - 1, fh, par, base, first); lead = H.E[0]; plan = H.plan
    if P.get("pylon") and lead.L > 12:
        q = len(m.parts); w = P["pylon"]; s0 = lead.a + 0.5 if P.get("pylon_left") else lead.b - 0.5 - w; pylon(H, lead, s0, s0 + w, par + P.get("pylon_over", 2.2), P["name"], lin(P.get("neon", "#fff2d8"))); H.keep(q, 2)
    if P.get("roof_sign") and lead.L > 14:
        q = len(m.parts); cap = P.get("roof_cap", 1.1); W, hh = H.letters(P["name"], (lead.a + lead.b) / 2, par + 0.75 + cap / 2, -0.8, cap, lin(P.get("neon", "#fff2d8")), P.get("font", "JosefinSans"), weight=P.get("weight"), wmax=lead.L * 0.6, back=False); H.keep(q, 2); m.lod = (0, 1); c = (lead.a + lead.b) / 2
        for i in range(6): x = c + W * (i / 5 - 0.5) * 0.9; m.tube("metal", [plan.P(x, par, -0.85), plan.P(x, par + 0.8 + cap, -0.85)], 0.03, lin("#6a6a68"), 4); m.tube("metal", [plan.P(x, par, -2.0), plan.P(x, par + 0.6 + cap, -0.86)], 0.025, lin("#6a6a68"), 4)
    T = P.get("lights"); sid = 0.04 + 0.9 * (S.origin[0] * 0.137 % 1.0)
    if T and T["storeys"] and lead.L > 8:      # the edge of the roof and of the first floor in light: thin, on hotels only
        q = len(m.parts); m.lod = (0, 2)
        for k, (h, gas) in enumerate(((par - 0.06, T["storeys"]), (first - 0.05, T["crown"]))[:2 if T["ribs"] else 1]): tube(m, [plan.P(s, h, 0.14) for s in plan.breaks(lead.a + 0.15, lead.b - 0.15)], lin(gas), sid + 0.002 * k, light=k == 0)
        H.keep(q, 2)
    for u in P.get("upper", []):      # volumes the laser saw standing on this roof
        up, us = outline(S.local(u["footprint"]), u.get("seen") or [600] * (len(u["footprint"]))); h0 = u["base"] - S.base; hi = u["top"] - S.base; k = max(1, round((hi - h0 - 0.5) / 3.0)) if hi - h0 > 2.6 else 0
        H.volume(up, us, h0, k, (hi - h0 - 0.5) / k if k else 3.0, hi, None, h0 + (0.0 if k else hi - h0 - 0.3))
    if P.get("plant", True) and S.W > 9:      # a few machines so that no roof is bare; Runtime/rooftops may replace them
        m.lod = (0, 2); c = np.mean(pts, 0)
        for i in range(min(4, 1 + int(S.W / 12))): m.box("metal", np.array([c[0] + (i - 1.2) * 3.1 + H.r.uniform(-0.6, 0.6), H.top + 0.65 if not P.get("upper") else first + fh * (n - 1) + 0.65, c[1] + H.r.uniform(-1.5, 1.5)]), (1.7, 1.25, 1.2), lin("#a5a39b"), H.r.uniform(0, 0.4))
    fl = lin(P.get("flood", "#ffe9c8")); S.flood = [fl[0], fl[1], fl[2], P.get("flood_power", 0.0)]; S.flood_geo = [first + 0.1, P.get("flood_step", 4.2), 6.0, H.r.random()]; S.cover = [0, 0, 0, 0]
    out = []
    for i, p in enumerate(m.parts):
        lo, hi = p[1]
        if p[0] in ("window", "vitrine") and lo >= 1: continue      # the flush panes of the far levels: painted now
        if i in H.kept: hi = H.kept[i]
        elif lo >= 1 or hi == 0: pass
        elif p[0] == "rail" and abs(p[6][0][3] - 0.8) < 0.05: hi = 2      # pierced blocks: two triangles each
        elif p[0] == "tube": hi = 2
        elif p[0] == "neon" or p[0] == "leaf" and hi >= 2: hi = 1
        elif p[0] == "metal" and hi == 2 and len(p[7]) == 12 and P.get("plant", True) and p[2][:, 1].min() > H.par: hi = 1      # machines on the roof
        else: hi = 0.5
        out.append((p[0], (lo, hi), *p[2:]))
    m.parts = out; far(H, S, P); S.own_far = True


def far(H, S, P):
    """Levels 1 to 3 (from 170 m): the bare volumes, one sheet a side, with windows, reveals, ledges, balconies and rails worked out by tower_face from the same bays and heights as the real ones."""
    from places import tower as T
    m = S.m; K = T.Kit(m, 1 + H.r.randrange(250)); F = [0.045, 0.06, 0.066]; fr = H.frame; led = {"ring": 0.5, "each": 0.4}.get(P.get("brows"), 0.0); flat = lambda bw, fh: T.row(bw, fh, a=0.5, b=0.5, lo=1, hi=1, streak=0.0)
    def side(c, a, b, z0, z1, r, col, base, fh, bw, s0=0.0, d=0.0):
        if z1 - z0 > 0.02 and b - a > 0.02: m.lod = (1, 3); K.sheet(c, "tower_face", a, b, z0, z1, d, list(col[:3]) + [K.seed], u=lambda s: (s - s0) / bw, v=lambda z: (z - base) / fh, U2=lambda p, t: np.stack([np.stack([np.full_like(p, r + 0.5), h], -1) for h in (p, p, t, t)], 2))
    for v in H.vols:
        n, fh, first, par, h0 = v["n"], v["fh"], v["first"], v["par"], v["h0"]; top = first + n * fh; m.lod = (1, 3); K.lid([tuple(p) for p in v["pts"]], par - 0.15, T.kind(lin("#8a867d"), T.ROOF)); low = h0 + (LOW if v["ground"] else 0.0)
        for e in v["E"]:
            nrm = lambda t: np.array([-t[1], t[0]]); c = T.Chain(e.chain, nrm(e.before), nrm(e.after), []); L = c.L; col = H.body; q = None
            if not e.seen or e.face == "none" or not n: side(c, 0, L, low if not v["ground"] else first, par, flat(3.0, 3.0), col, h0, 3.0, 3.0)
            else:
                f = e.face; pier = {**dict.fromkeys(("balcony", "cells", "gallery"), pier_of(P, f, L)[1]), "ribbon": P.get("pier", 0.7), "punched": 1.0, "framed": min(0.9, L * 0.08), "screen": 0.6, "blades": min(1.4, L * 0.1), "curtain": 0.35}[f]
                w = {"gallery": 4.4, "ribbon": 3.4, "framed": 3.2, "screen": 3.6, "blades": 3.4, "curtain": 3.0}.get(f, 4.2); w = P.get("bay_side", 4.4) if f == "punched" else P.get("bay", w); nb = max(1, round((L - 2 * pier) / w)); bw = (L - 2 * pier) / nb; g = lambda h: min(h, fh - 0.3); com = dict(F=F, frame=fr, rough=0.06)
                kind = {"bars": 3, "glass": 1, "solid": 2, "half": 2, "panels": 2}.get(P.get("rail", "bars"), 3)
                if f in ("balcony", "cells"): gl = P.get("glassy"); ww = bw - 0.24 if gl else min(bw - 0.7, 3.1); q = dict(D=pier_of(P, f, L)[0], rec=0.1, a=0.5 - ww / bw / 2, b=0.5 + ww / bw / 2, lo=0.06, hi=fh - 0.3 if gl else min(2.35, fh - 0.45), n=3 if ww > 2.3 else 2, rail=kind, slab=0.2)
                elif f == "gallery": q = dict(D=pier_of(P, f, L)[0], rec=0.1, a=0.1, b=0.9, lo=0.6, hi=2.12, n=3, mull=0.25, rail=1 if P.get("rail") == "glass" else 3, slab=0.17); q["frame"] = H.body
                elif f == "ribbon": q = dict(rec=0.2, a=0.06 / bw, b=1 - 0.06 / bw, lo=0.95, hi=g(2.35), n=max(2, round(bw / 1.2)), second=H.acc2, mode=0.5, ledge=P.get("ledge", 0.55))
                elif f == "framed": q = dict(rec=0.3, a=0.05 / bw, b=1 - 0.05 / bw, lo=1.0, hi=g(2.4), n=max(2, round(bw / 1.3)), second=H.acc2, mode=0.5)
                elif f == "screen": q = dict(rec=0.14, a=0.25 / bw, b=1 - 0.25 / bw, lo=0.9, hi=min(2.35, fh - 0.35), n=2)
                elif f == "blades": q = dict(rec=0.3, a=0.0, b=1.0, lo=0.7, hi=g(2.5), n=max(2, round(bw / 0.62)), mull=0.1, ledge=0.3); q["frame"] = H.acc2
                elif f == "curtain": q = dict(rec=0.12, a=0.0, b=1.0, lo=0.12, hi=fh - 0.28, n=2, ledge=0.3)
                elif L > 3.0 and min(P.get("win_w", 1.7), bw - 0.7) >= 0.6: ww = min(P.get("win_w", 1.7), bw - 0.7); q = dict(rec=0.15, a=0.5 - ww / bw / 2, b=0.5 + ww / bw / 2, lo=0.95, hi=g(2.3), n=2, ledge=led, streak=0.8)
                rr = T.row(bw, fh, **{**com, **q}) if q else flat(bw, fh); fl = flat(3.0, 3.0)
                if pier > 0.5 and q: side(c, 0, pier, first, par, fl, col, h0, 3.0, 3.0); side(c, L - pier, L, first, par, fl, col, h0, 3.0, 3.0); a, b = pier, L - pier
                else: a, b = 0.0, L
                side(c, a, b, first, top, rr, col, first, fh, bw, pier); side(c, a, b, top, par, fl, col, h0, 3.0, 3.0)
                if not v["ground"] and first > h0 + 0.05: side(c, 0, L, h0, first, fl, col, h0, 3.0, 3.0)
            if not v["ground"]: continue
            base = P.get("base", "flats"); g0 = first; q = None; bw = 4.0      # the ground floor: shop glass, hall, windows or louvres
            if e.seen and L > 4 and g0 > 2.8:
                if base == "shops" and (e.street or e.share > 900): bw = L / max(1, round(L / 7.0)); q = dict(use=2, rec=0.16, a=0.02, b=0.98, lo=0.14, hi=min(3.0, g0 - 1.1), n=max(2, round(bw / 1.55)), F=[0.05, 0.06, 0.06], frame=ALU, second=dark(H.body, 0.8), mode=0.0)
                elif base == "lobby" and e.street: bw = L / max(1, round(L / 6.0)); q = dict(use=2, rec=0.3, a=0.03, b=0.97, lo=0.2, hi=min(g0 - 0.55, 4.2), n=max(2, round(bw / 1.5)), F=[0.05, 0.06, 0.06], frame=ALU)
                elif base == "garage": bw = L; q = dict(use=4, rec=0.1, a=0.03, b=0.97, lo=0.9, hi=g0 - 0.8, frame=dark(H.trim, 0.72))
                elif base == "flats": bw = L / max(1, round(L / 4.4)); q = dict(rec=0.14, a=0.28, b=0.72, lo=0.95, hi=min(2.3, g0 - 0.4), n=2, F=F, frame=fr)
            side(c, 0, L, low, g0, T.row(bw, max(g0, 1.0), streak=0.4, **{k: w for k, w in q.items()}) if q else flat(3.0, 3.0), H.body, 0.0 if q else h0, max(g0, 1.0) if q else 3.0, bw if q else 3.0)


def bare(S, P):
    """Levels 2 and 3 (beyond 620 m) of a hotel of the other kits: its box with painted windows."""
    from .mesh import Mesh
    from places import tower as T
    m = Mesh(); K = T.Kit(m, 1 + sum(map(ord, S.key)) % 250); x0, x1, z = 0.0, S.W, -(S.D - S.set_back); m.lod = (0, 3); ring = [(x0, 0.0), (x1, 0.0), (x1, z), (x0, z)]; n = max(1, int(P.get("storeys", round(S.H / 3.1)))); fh = max((S.H - 0.8) / n, 2.0); col = lin(P.get("body", "#f3f0e6"))
    K.lid(ring, S.H - 0.3, T.kind(lin("#8a867d"), T.ROOF))
    for c in T.chains(ring):
        nb = max(1, round(c.L / 3.6)); bw = c.L / nb; r = T.row(bw, fh, rec=0.15, a=0.25, b=0.75, lo=0.9, hi=min(2.3, fh - 0.3), n=2, F=[0.045, 0.06, 0.066], frame=lin("#d9d7d0"), ledge=0.4)
        K.sheet(c, "tower_face", 0, c.L, -0.6, S.H, 0.0, list(col[:3]) + [K.seed], u=lambda s: s / bw, v=lambda h: h / fh, U2=lambda p, t: np.stack([np.stack([np.full_like(p, r + 0.5), h], -1) for h in (p, p, t, t)], 2))
    return m
