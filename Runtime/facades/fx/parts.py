"""Walls with real openings and the Art Deco kit: windows, portholes, eyebrows, bands, ribs, fins, parapets, air conditioners, pipes."""
import math, random, zlib
import numpy as np
from .mesh import lin, mixc

def rnd(*key): return random.Random(zlib.crc32(repr(key).encode()))
def dark(c, k): return [c[0] * k, c[1] * k, c[2] * k, c[3]]
STEEL = lin("#d9d9d2"); CHROME = lin("#b8bcc0"); RUSTY = 0.25   # colour alpha below 1 on stucco = rust in the streaks


def wall(m, plan, mat, s0, s1, h0, h1, holes, paint, drips=(), cuts_s=(), cuts_h=(), d=0.0, inside=None, merge=None):
    """Wall sheet s0..s1 x h0..h1 with holes cut out (dicts a, b, lo, hi, rev, round) and reveals behind them.
    paint(s, h) -> linear RGBA per cell; drips: (sa, sb, h[, alpha]) edges that leave streaks below; inside(s, h): outline test for stepped tops."""
    S = set(plan.breaks(s0, s1)) | {v for v in cuts_s if s0 < v < s1}; H = {h0, h1} | {v for v in cuts_h if h0 < v < h1}
    for o in holes:
        S |= {v for v in (o["a"], o["b"]) if s0 < v < s1}; H |= {v for v in (o["lo"], o["hi"]) if h0 < v < h1}
    S = sorted(S); H = sorted(H)
    S = [S[0]] + [v for i, v in enumerate(S[1:]) if v - S[i] > 1e-5]; H = [H[0]] + [v for i, v in enumerate(H[1:]) if v - H[i] > 1e-5]
    D = list(drips) + [(o["a"] - 0.05, o["b"] + 0.05, o["lo"]) for o in holes if not o.get("door")] + [(s0, s1, h1)]
    fr = {}      # (s, side) -> place and direction of the wall as the piece after (1) or before (-1) the line s has them
    for i, s in enumerate(S):
        for sd in (1, -1): p = plan.out(s, sd, d, 0 < i < len(S) - 1); n = plan.frame(s, sd)[2]; fr[s, sd] = (p, (n[0], 0.0, n[1]))
    V = []; N = []; UV = []; U2 = []; C = []; F = []
    def attr(sa, sb, ha, hb):
        sm, hm = (sa + sb) / 2, (ha + hb) / 2; col = list(paint(sm, hm)); hl = 99.0
        for e in D:
            if e[0] < sb - 1e-4 and e[1] > sa + 1e-4 and e[2] >= hb - 1e-4 and e[2] < hl: hl = e[2]; al = e[3] if len(e) > 3 else 1.0
        if hl < 99 and hl - hb < 2.5: col[3] = al
        return (tuple(col), hl)
    def cell(sa, sb, ha, hb, a):
        col, hl = a; k = len(V)
        for s, h, sd in ((sa, ha, 1), (sb, ha, -1), (sb, hb, -1), (sa, hb, 1)):
            p, n = fr[s, sd]; V.append((p[0], h, p[1])); N.append(n); UV.append((s, h)); U2.append((min(hl - h, 9.0), h - h0)); C.append(col)
        F.extend([(k, k + 1, k + 2), (k, k + 2, k + 3)])
    nS, nH = len(S) - 1, len(H) - 1; info = [[None] * nH for _ in range(nS)]
    for i in range(nS):
        for j in range(nH):
            sm, hm = (S[i] + S[i + 1]) / 2, (H[j] + H[j + 1]) / 2
            if any(o["a"] < sm < o["b"] and o["lo"] < hm < o["hi"] for o in holes): continue
            if inside and not inside(sm, hm): continue
            info[i][j] = attr(S[i], S[i + 1], H[j], H[j + 1])
    # equal neighbours on straight wall join into larger sheets where merge(s) allows it (far levels, side and rear walls)
    ok = [merge is not None and 0 < i < nS and merge(S[i]) and float(np.abs(np.subtract(fr[S[i - 1], 1][1], fr[S[i + 1], -1][1])).max()) < 1e-6 for i in range(nS + 1)]
    run = {}
    for j in range(nH):
        new = {}; i = 0
        while i < nS:
            a = info[i][j]
            if a is None: i += 1; continue
            k = i + 1
            while k < nS and ok[k] and info[k][j] == a: k += 1
            key = (i, k, a); new[key] = (run.pop(key)[0] if (key in run and ok[i + 1 if k - i == 1 else i + 1]) or (key in run and merge is not None and merge((S[i] + S[k]) / 2)) else j, j + 1); i = k
        for (i0, i1, a), (j0, j1) in run.items(): cell(S[i0], S[i1], H[j0], H[j1], a)
        run = new
    for (i0, i1, a), (j0, j1) in run.items(): cell(S[i0], S[i1], H[j0], H[j1], a)
    if V: m.add(mat, V, N, UV, F, C, U2)
    for o in holes:
        a, b, lo, hi, rev = o["a"], o["b"], o["lo"], o["hi"], o.get("rev", 0.15); pc = dark(paint((a + b) / 2, (lo + hi) / 2), 0.86)
        if o.get("round"):
            cs, ch, r = (a + b) / 2, (lo + hi) / 2, o["round"]; A = {k * math.pi / 16 for k in range(32)}
            for s in S:
                if a < s < b: A |= {math.atan2(sg * (hi - ch), s - cs) % (2 * math.pi) for sg in (-1, 1)}
            for h in H:
                if lo < h < hi: A |= {math.atan2(h - ch, sg * (b - cs)) % (2 * math.pi) for sg in (-1, 1)}
            A = sorted(A); A.append(A[0] + 2 * math.pi); V = []; N = []; UV = []; U2 = []; F = []; q = (b - a) / 2; col = list(paint(cs, ch))
            for t in A:
                c, s_ = math.cos(t), math.sin(t); k = q / max(abs(c), abs(s_))
                for rr in (r, k):
                    s, h = cs + c * rr, ch + s_ * rr; V.append(plan.P(s, h, d)); N.append(plan.V(s, (0, 0, 1))); UV.append((s, h)); U2.append((9.0, h - h0))
            for i in range(len(A) - 1): F += [(2 * i, 2 * i + 1, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 2)]
            m.add(mat, V, N, UV, F, col, U2)
            lod = m.lod; m.lod = (lod[0], min(lod[1], 1)) if lod[1] != 0.5 else lod; V = []; N = []; UV = []; F = []
            for i in range(33):
                t = i * math.pi / 16; c, s_ = math.cos(t), math.sin(t)
                for dd in (d, d - rev): V.append(plan.P(cs + c * r, ch + s_ * r, dd)); N.append(plan.V(cs, (-c, -s_, 0))); UV.append((t * r, dd))
            for i in range(32): F += [(2 * i, 2 * i + 1, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 2)]
            m.add(mat, V, N, UV, F, pc); m.lod = lod
        else:
            lod = m.lod; m.lod = (lod[0], min(lod[1], 1)) if lod[1] != 0.5 else lod
            m.strip(plan, mat, (a, lo, d - rev), (a, lo, d), (a, hi, d - rev), (a, hi, d), pc, (1, 0, 0))
            m.strip(plan, mat, (b, lo, d - rev), (b, lo, d), (b, hi, d - rev), (b, hi, d), pc, (-1, 0, 0))
            m.strip(plan, mat, (a, hi, d - rev), (b, hi, d - rev), (a, hi, d), (b, hi, d), dark(pc, 0.8), (0, -1, 0))
            if not o.get("door"): m.strip(plan, mat, (a, lo, d - rev), (b, lo, d - rev), (a, lo, d), (b, lo, d), pc, (0, 1, 0))
            m.lod = lod


class Front:
    """Collects openings and ornaments of one wall, then builds it. All positions are (s, h) on the plan."""
    def __init__(self, m, plan, key, mat="stucco", d=0.0, trim=None, frame=STEEL):
        self.m, self.plan, self.key, self.mat, self.d = m, plan, key, mat, d
        self.holes = []; self.drips = []; self.cs = []; self.ch = []; self.trim = trim or lin("#e8e4d8"); self.frame = frame; self.n = 0

    def _glass(self, a, b, lo, hi, rev, kind, mat="window"):
        m, p = self.m, self.plan; self.n += 1; r = rnd(self.key, "win", self.n)
        col = [r.random(), r.random(), kind, 1.0]; w = [(b - a, hi - lo)] * 4
        for lod, dd in (((0, 1), self.d - rev + 0.035), ((2, 3), self.d - 0.02)):
            keep = m.lod; m.lod = lod
            ts = p.breaks(a, b); V = []; N = []; UV = []; F = []; n = len(ts)
            for h, v in ((lo, 0.0), (hi, 1.0)):
                for s in ts: V.append(p.P(s, h, dd)); N.append(p.V(s, (0, 0, 1))); UV.append(((s - a) / (b - a), v))
            F = [(i, i + 1, n + i + 1) for i in range(n - 1)] + [(i, n + i + 1, n + i) for i in range(n - 1)]
            m.add(mat, V, N, UV, F, col, [(b - a, hi - lo)] * len(V)); m.lod = keep
        return r

    def win(self, a, b, lo, hi, cols=2, bars=2, rev=0.16, sill=True, kind=0.0, frame=None, ac=False, open_=None, lintel=False, simple=False):
        """Steel casement: cols leaves, bars horizontal glazing bars per leaf. kind 0 room, 0.5 shop or lobby, 1 frosted."""
        m, p, d = self.m, self.plan, self.d; fc = frame or self.frame
        self.holes.append(dict(a=a, b=b, lo=lo, hi=hi, rev=rev)); r = self._glass(a, b, lo, hi, rev, kind)
        keep = m.lod; d0, d1 = d - rev + 0.015, d - rev + 0.07; t = 0.045
        if simple:      # far down a side wall: opening, glass and sill only
            m.lod = (0, 1)
            if sill: m.slab(p, self.mat, a - 0.06, b + 0.06, lo - 0.07, lo, d - rev, d + 0.05, self.trim, "ftbe"); self.drips.append((a - 0.06, b + 0.06, lo - 0.07))
            if ac: self.ac(a + (b - a) * 0.25, lo - 0.09)
            m.lod = keep; return
        m.lod = (0, 0)
        for s0_, s1_, h0_, h1_, fcs in ((a, b, lo, lo + t, "ft"), (a, b, hi - t, hi, "fb"), (a, a + t, lo + t, hi - t, "fr"), (b - t, b, lo + t, hi - t, "fl")):      # only the faces the reveal leaves in sight
            m.slab(p, "metal", s0_, s1_, h0_, h1_, d0, d1, fc, fcs)
        w = (b - a) / cols
        for i in range(1, cols): m.slab(p, "metal", a + i * w - 0.03, a + i * w + 0.03, lo + t, hi - t, d0, d1, fc, "fe")
        m.lod = (0, 0)
        for i in range(1, bars + 1):
            h = lo + (hi - lo) * i / (bars + 1); m.slab(p, "metal", a + t, b - t, h - 0.013, h + 0.013, d0 + 0.02, d1 - 0.01, fc, "ftb")
        m.lod = (0, 1)
        if sill:
            m.slab(p, self.mat, a - 0.06, b + 0.06, lo - 0.07, lo, d - rev, d + 0.05, self.trim, "ftbe"); self.drips.append((a - 0.06, b + 0.06, lo - 0.07))
        if lintel: m.slab(p, self.mat, a - 0.1, b + 0.1, hi, hi + 0.1, d, d + 0.04, self.trim, "ftbe")
        m.lod = (0, 0)
        if open_ if open_ is not None else r.random() < 0.12 and kind == 0.0:      # one leaf swung out
            hinge = p.P(a + t, 0, d - rev + 0.05); ang = p.yaw(a) + math.radians(r.uniform(35, 75)); L = w - 0.06
            ex = np.array([math.cos(ang), 0, -math.sin(ang)]); c = hinge + ex * L / 2
            for hh in (lo + t + 0.02, hi - t - 0.02): m.box("metal", c + (0, hh, 0), (L, 0.04, 0.035), fc, ang)
            for e in (0.02, L - 0.02): m.box("metal", hinge + ex * e + (0, (lo + hi) / 2, 0), (0.04, hi - lo - 2 * t, 0.035), fc, ang)
            q = [hinge + ex * 0.03 + (0, lo + t, 0), hinge + ex * (L - 0.03) + (0, lo + t, 0), hinge + ex * (L - 0.03) + (0, hi - t, 0), hinge + ex * 0.03 + (0, hi - t, 0)]
            m.quad("window", q, [0.5, 0.5, 0.0, 0.0], uv2=(L, hi - lo))
        if ac: self.ac(a + (b - a) * (0.5 if cols % 2 else 0.25), lo - 0.07 - 0.02)
        m.lod = keep

    def port(self, s, h, r, rev=0.16, kind=0.0):
        m, p, d = self.m, self.plan, self.d
        self.holes.append(dict(a=s - r - 0.12, b=s + r + 0.12, lo=h - r - 0.12, hi=h + r + 0.12, rev=rev, round=r))
        self.n += 1; rr = rnd(self.key, "port", self.n); col = [rr.random(), rr.random(), kind, 1.0]
        for lod, dd in (((0, 1), d - rev + 0.035), ((2, 3), d - 0.02)):
            keep = m.lod; m.lod = lod; V = [p.P(s, h, dd)]; UV = [(0.5, 0.5)]
            for i in range(24): t = i * math.pi / 12; V.append(p.P(s + math.cos(t) * r, h + math.sin(t) * r, dd)); UV.append((0.5 + math.cos(t) / 2, 0.5 + math.sin(t) / 2))
            m.add("window", V, [p.V(s, (0, 0, 1))], UV, [(0, 1 + i, 1 + (i + 1) % 24) for i in range(24)], col, [(2 * r, 2 * r)] * 25); m.lod = keep
        keep = m.lod; m.lod = (0, 1); V = []; N = []; UV = []; F = []; nrm = p.V(s, (0, 0, 1))
        for i in range(25):
            t = i * math.pi / 12
            for q in (r, r - 0.05): V.append(p.P(s + math.cos(t) * q, h + math.sin(t) * q, d - rev + 0.07)); N.append(nrm); UV.append((t, q))
        for i in range(24): F += [(2 * i, 2 * i + 1, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 2)]
        m.add("metal", V, N, UV, F, self.frame, [(0.45, 0.0)] * len(V))
        m.lod = (0, 0)
        m.slab(p, "metal", s - 0.012, s + 0.012, h - r + 0.04, h + r - 0.04, d - rev + 0.03, d - rev + 0.065, self.frame, "f")
        m.slab(p, "metal", s - r + 0.04, s + r - 0.04, h - 0.012, h + 0.012, d - rev + 0.03, d - rev + 0.065, self.frame, "f"); m.lod = keep
        # raised ring of stucco around the porthole
        m.lod = (0, 1); V = []; N = []; UV = []; F = []
        for i in range(33):
            t = i * math.pi / 16
            for q in (r, r + 0.09): V.append(p.P(s + math.cos(t) * q, h + math.sin(t) * q, d + 0.025)); N.append(nrm); UV.append((s + math.cos(t) * q, h + math.sin(t) * q))
        for i in range(32): F += [(2 * i, 2 * i + 1, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 2)]
        m.add(self.mat, V, N, UV, F, self.trim); m.lod = keep

    def door(self, a, b, hi, leaves=2, rev=0.25, col=None, glass=True, kind=0.5, base=0.0, transom=0.0):
        """Door set from floor height base up to hi: frame, leaves with rails, kick plates, push bars, optional transom light."""
        m, p, d = self.m, self.plan, self.d; fc = col or self.frame; lo = base
        self.holes.append(dict(a=a, b=b, lo=lo, hi=hi, rev=rev, door=True))
        self._glass(a, b, lo, hi, rev, kind) if glass else m.strip(p, "metal", (a, lo, d - rev + 0.03), (b, lo, d - rev + 0.03), (a, hi, d - rev + 0.03), (b, hi, d - rev + 0.03), fc, (0, 0, 1))
        keep = m.lod; m.lod = (0, 1); d0, d1 = d - rev + 0.015, d - rev + 0.09; t = 0.07; top = hi - transom
        for q in ((a, a + t, lo, hi), (b - t, b, lo, hi), (a + t, b - t, hi - t, hi)): m.slab(p, "metal", q[0], q[1], q[2], q[3], d0, d1, fc, "ftbe")
        if transom: m.slab(p, "metal", a + t, b - t, top - t, top, d0, d1, fc, "ftb")
        w = (b - a - 2 * t) / leaves
        for i in range(leaves):
            x0 = a + t + i * w; x1 = x0 + w; e = 0.06
            m.slab(p, "metal", x0, x0 + e, lo, top - t, d0 + 0.01, d1 - 0.01, fc, "fe"); m.slab(p, "metal", x1 - e, x1, lo, top - t, d0 + 0.01, d1 - 0.01, fc, "fe")
            m.slab(p, "metal", x0 + e, x1 - e, lo + 0.02, lo + 0.26, d0 + 0.01, d1 - 0.01, dark(CHROME, 0.8), "ft")     # kick plate
            m.slab(p, "metal", x0 + e, x1 - e, top - t - 0.09, top - t, d0 + 0.01, d1 - 0.01, fc, "fb")
            m.lod = (0, 0); hx = x1 - 0.14 if i % 2 == 0 else x0 + 0.14        # push bar
            m.tube("chrome", [p.P(hx, lo + 0.85, d1 + 0.05), p.P(hx, lo + 1.35, d1 + 0.05)], 0.014, CHROME, 6)
            for hh in (0.9, 1.3): m.tube("chrome", [p.P(hx, lo + hh, d1 - 0.01), p.P(hx, lo + hh, d1 + 0.05)], 0.009, CHROME, 5)
            m.lod = (0, 1)
        m.lod = keep

    def ac(self, s, h, w=0.62, hh=0.4, out=0.28):
        """Through-wall air conditioner with louvres and a rusty drip below."""
        m, p, d = self.m, self.plan, self.d; keep = m.lod; m.lod = (0, 1); c = lin("#b9b6aa")
        m.slab(p, "metal", s - w / 2, s + w / 2, h - hh, h, d, d + out, c, "ftbe", None)
        m.lod = (0, 0)
        for i in range(6): y = h - hh + 0.04 + i * (hh - 0.08) / 5; m.slab(p, "metal", s - w / 2 + 0.03, s + w / 2 - 0.03, y, y + 0.018, d + out, d + out + 0.012, dark(c, 0.7), "ft")
        m.tube("metal", [p.P(s + w / 2 - 0.06, h - hh, d + 0.2), p.P(s + w / 2 - 0.06, h - hh - 0.12, d + 0.22)], 0.008, lin("#d8d4c0"), 5)
        self.drips.append((s - w / 2, s + w / 2, h - hh, RUSTY)); m.lod = keep

    def eyebrow(self, a, b, h, out=0.7, th=0.09, col=None, ends="e", stepped=False):
        m, p, d = self.m, self.plan, self.d; c = col or self.trim
        if stepped: m.slab(p, self.mat, a, b, h + th, h + th + 0.07, d, d + out * 0.55, c, "ft" + ends)
        m.slab(p, self.mat, a, b, h, h + th, d, d + out, c, "ft" + ends); m.slab(p, self.mat, a, b, h, h + th, d, d + out, dark(c, 0.62), "b")
        self.drips.append((a, b, h))

    def band(self, a, b, h, th=0.1, out=0.035, col=None, drip=False):
        self.m.slab(self.plan, self.mat, a, b, h, h + th, self.d, self.d + out, col or self.trim, "ftbe")
        if drip: self.drips.append((a, b, h))

    def rib(self, s, lo, hi, w=0.16, out=0.07, col=None):
        self.m.slab(self.plan, self.mat, s - w / 2, s + w / 2, lo, hi, self.d, self.d + out, col or self.trim, "ftbe")

    def pipe(self, s, lo, hi, r=0.045, col=None):
        """Rainwater pipe with brackets and a shoe; cables are thinner pipes."""
        m, p = self.m, self.plan; keep = m.lod; m.lod = (0, 1 if r > 0.03 else 0); c = col or lin("#cfcab8")
        m.tube("metal", [p.P(s, lo + 0.12, self.d + r + 0.03), p.P(s, hi, self.d + r + 0.03)], r, c, 7)
        if r > 0.03:
            m.tube("metal", [p.P(s, lo + 0.12, self.d + r + 0.03), p.P(s, lo + 0.02, self.d + r + 0.16)], r, c, 7); m.lod = (0, 0); h = lo + 0.6
            while h < hi: m.slab(p, "metal", s - r - 0.02, s + r + 0.02, h, h + 0.035, self.d, self.d + 2 * r + 0.04, dark(c, 0.8), "ftbe"); h += 1.6
            self.drips.append((s - 0.12, s + 0.12, lo + 0.5, RUSTY))
        m.lod = keep

    def build(self, s0, s1, h0, h1, paint, inside=None, fine=None, split=None):
        """fine = (s from, s to): the part of the wall seen from close; everything else joins its sheets already at the nearest level."""
        keep = self.m.lod; hs = [o for o in self.holes if o["b"] > s0 and o["a"] < s1]
        self.m.lod = (0, 0.5); mg = (lambda s: not (fine[0] < s < fine[1])) if fine else None      # 0.5: wall of the nearest level, not one of its small parts
        if split:      # above the ground floor the sheets join already at the nearest level
            wall(self.m, self.plan, self.mat, s0, s1, h0, split, hs, paint, self.drips, self.cs, self.ch, self.d, inside, mg)
            wall(self.m, self.plan, self.mat, s0, s1, split, h1, hs, paint, self.drips[:-0 or None] + [(s0, s1, h1)], self.cs, self.ch, self.d, inside, lambda s: True)
        else: wall(self.m, self.plan, self.mat, s0, s1, h0, h1, hs, paint, self.drips, self.cs, self.ch, self.d, inside, mg)
        self.m.lod = (1, keep[1]); wall(self.m, self.plan, self.mat, s0, s1, h0, h1, hs, paint, self.drips, self.cs, self.ch, self.d, inside, lambda s: True); self.m.lod = keep


def service(F, a, b, g, key, every=4.4, foot=0.0, lamps=True):
    """Ground floor of a side or rear wall that people do not look at but a passing car sees: high windows, steel doors with a lamp, a grille, a cooler, meters. a..b along the wall, g height of the floor."""
    L = b - a; n = max(1, int(round(L / every))) if L > 2.6 else 0; r = rnd(key, "service", round(a, 1)); m, p = F.m, F.plan; grey = lin(r.choice(["#6d706e", "#8a8f8c", "#5b6a66", "#b9b6aa"])); hi = min(g - 0.55, 2.75)
    for j in range(n):
        c = a + (j + 0.5) * L / n; w = min(L / n * 0.62, 2.6); q = r.random()
        if q < 0.22 and hi > 2.0: F.door(c - 0.5, c + 0.5, min(2.12, hi), 1, base=foot, col=grey, glass=False, rev=0.12); w = 0; lamp = lamps
        elif q < 0.36: F.win(c - w / 2, c + w / 2, foot + 0.35, hi, cols=2, bars=0, kind=0.9, simple=True); lamp = False
        else: F.win(c - w / 2, c + w / 2, max(hi - 0.95, 1.2), hi, cols=2, bars=0, kind=1.0 if q < 0.7 else 0.0, simple=True, ac=q > 0.86); lamp = False
        if lamp: keep = m.lod; m.lod = (0, 1); m.box("lamp", p.P(c, min(hi, 2.12) + 0.28, F.d + 0.1), (0.24, 0.12, 0.16), lin("#ffe0ae"), p.yaw(c), uv2=(0.5, 0)); m.lod = keep
    if L > 7: keep = m.lod; m.lod = (0, 1); c = a + L / max(n, 1); m.slab(p, "metal", c - 0.45, c + 0.05, foot + 0.9, foot + 1.6, F.d, F.d + 0.16, lin("#a9aba6"), "ftbe"); m.lod = keep


def railing(m, plan, a, b, h, d, col, height=1.0, rails=3, r=0.02):
    """Ship's rail of steel tube: posts and horizontal rails, following the outline."""
    keep = m.lod; m.lod = (0, 0); ss = plan.breaks(a, b)
    for i in range(rails): hh = h + height * (i + 1) / rails; m.tube("metal", [plan.P(s, hh, d) for s in ss], r if i == rails - 1 else r * 0.7, col, 5)
    n = max(1, round((b - a) / 1.25))
    for i in range(n + 1): s = a + (b - a) * i / n; m.tube("metal", [plan.P(s, h, d), plan.P(s, h + height, d)], r, col, 5)
    m.lod = keep


def coping(m, plan, mat, s0, s1, h, col, th=0.07, back=0.22, out=0.04):
    m.slab(plan, mat, s0, s1, h, h + th, -back, out, col, "ftbek")


def roof(m, plan, h, col, mat="roofing", inset=0.2, n=96):
    """Flat roof inside the parapet, following the outline."""
    import mapbox_earcut as ec
    ss = []
    for g in plan.segs: ss += plan.breaks(g[1], g[2])[:-1]
    P = np.array([plan.P(s, h, -inset) for s in ss]); F = ec.triangulate_float64(P[:, [0, 2]].copy(), np.array([len(P)], np.uint32)).reshape(-1, 3)
    m.add(mat, P, [(0, 1, 0)], P[:, [0, 2]], F, col)
