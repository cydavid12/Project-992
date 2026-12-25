"""Where street furniture stands. Pure rules on Leg objects; output is Godot-axis placement rows for StreetKit.furnish(). See API.md.
Rules: a clear walking line of at least `clear` metres is always kept; nothing stands in a ramp, crossing or driveway; every item owns a stretch of kerb;
spacing, offset, turn, lean, wear and age differ from item to item; pieces of one kind are never closer than their own minimum."""
import json, os, numpy as np
from streetmesh import *
HERE = os.path.dirname(os.path.abspath(__file__)); INFO = json.load(open(os.path.join(HERE, "furniture.json"))); RULES = json.load(open(os.path.join(HERE, "placement_rules.json")))
def yaw_to(d): return float(np.degrees(np.arctan2(-d[0], d[1])))

class Placer:
    def __init__(self, region="miami", seed=0): self.R = RULES[region]; self.rng = np.random.default_rng(seed); self.items = {}; self.used = {}; self.log = []; self.trees = []
    def put(self, asset, p, yaw, scale=1., state=.75, blade=0, wear=None, lean=.5):
        r = self.rng; w = float(np.clip(r.beta(2, 3) if wear is None else wear, 0, 1)); l = r.normal(0, lean, 2)
        self.items.setdefault(asset, []).append([round(float(v), 4) for v in (p[0], p[2], -p[1], yaw, scale, state, r.random(), blade / 255, w, l[0], l[1])])
    def free(self, key, a, b):
        U = self.used.setdefault(key, []); return all(b <= x or a >= y for x, y in U) and (U.append((a, b)) or True)
    def kerbside(self, L, side, s, asset, x=None, face="road", pad=.4, back=False, clear=1.5, **k):
        """Try to stand `asset` at station s. Returns True if it fits."""
        q = L.sides[side]; W = q["bed"] + q["band"] + q["path"]; m = INFO[asset]; lo, hi = m["min"], m["max"]; along = face == "road"; tall = m["max"][2] > 4; foot = max(abs(c) for c in (lo[0], hi[0])) if along and not tall else .3
        dep = (.25, .25) if tall else ((hi[1], -lo[1]) if along else (max(-lo[0], .1), max(hi[0], .1)))
        if x is None: x = (W - dep[1] - .12) if back else .45 + dep[0] + float(self.rng.uniform(0, .12))
        used = (W - x + dep[0]) if back else (x + dep[1])
        if W - used < clear or s - foot < .5 or s + foot > L.L - .5: self.log.append((asset, "no room")); return False
        if any(abs(s - c) < h + 1.4 + foot for c, h in L.drops[side]): return False
        if not self.free((id(L), side, back), s - foot - pad, s + foot + pad): return False
        p = pave_pos(L, side, s, x); _, t = L.at(np.array([s])); t = t[0]; sg = -1 if side == "left" else 1; toroad = -sg * np.array([t[1], -t[0]]); d = toroad if face == "road" else -toroad if face == "shops" else (-t if side == self.R["drive"] else t)
        self.put(asset, p, yaw_to(d) + float(self.rng.normal(0, 1.2 if not tall else .8)), **k); return True
    def along(self, L, side, asset, every, first=None, jitter=.25, **k):
        s = float(first if first is not None else self.rng.uniform(.2, .8) * every); n = 0
        while s < L.L: 
            for t in (0, 1.6, -1.6, 3.4):
                if self.kerbside(L, side, float(np.clip(s + self.rng.uniform(-jitter, jitter) * min(every, 12) * .5 + t, 1, L.L - 1)), asset, **k): n += 1; break
            s += every
        return n
    def run(self, L, side, asset, s0=0., s1=None, x=None, face_road=True, drop=0.):
        """Barrier or fence: whole modules, stretched under 4 % to fit, following the line. x = metres outside the kerb face or carriageway edge."""
        s1 = L.L if s1 is None else s1; m = INFO[asset]; mod = {"wbeam": 3.81, "wbeam_wood": 3.81, "jersey": 3.05, "balustrade": 3., "fence_picket": 2.4, "guard_pipe": 2., "parapet_stone": 2.5, "scaffold_bay": 2.4}[asset]; n = max(1, round((s1 - s0) / mod)); st = (s1 - s0) / n; sg = -1 if side == "left" else 1
        for i in range(n):
            a, b = s0 + i * st, s0 + (i + 1) * st; P = [pave_pos(L, side, v, x) if L.sides[side]["kerb"] > 0 else L.pos(np.array([v]), np.array([L.edge(side) + sg * x]))[0] for v in (a, b)]; c = (P[0] + P[1]) / 2; d = P[1] - P[0]; toroad = -sg * np.array([d[1], -d[0]]) * (1 if face_road else -1)
            y = yaw_to(toroad); pitch = np.degrees(np.arctan2(d[2], np.hypot(*d[:2]))); self.put(asset, c - [0, 0, drop], y, 1., wear=.3 + .3 * np.sin(i * .37) ** 2, lean=.12); self.items[asset][-1][10] = round(float(pitch) * (1 if np.dot([np.cos(np.radians(y)), np.sin(np.radians(y))], d[:2]) > 0 else -1), 4)
    def street(self, L, sides=("left", "right"), kind="avenue"):
        R = self.R; K = R[kind]; r = self.rng
        for si, side in enumerate(sides):
            if L.sides[side]["kerb"] <= 0: continue
            for q in K:   # ordered: the first in the list gets its place first
                if q.get("side") and q["side"] != ("drive" if side == R["drive"] else "off"): continue
                k = {a: q[a] for a in ("x", "face", "back", "clear", "pad") if a in q}
                A = q["asset"] if isinstance(q["asset"], list) else [q["asset"]]
                if "near" in q: [self.kerbside(L, side, (e if e > 0 else L.L + e) + r.uniform(-.8, .8), A[r.integers(len(A))], **k) for e in (q["near"] if isinstance(q["near"], list) else [q["near"]]) if r.random() < q.get("p", 1)]
                else:
                    s = q["every"] * (r.uniform(.25, .75) if not q.get("stagger") else (.25 + .5 * si))
                    while s < L.L - 2:
                        if r.random() < q.get("p", 1):
                            a = A[r.integers(len(A))]
                            for t in (0, 1.8, -1.8, 3.6):
                                if self.kerbside(L, side, s + t + r.normal(0, q.get("jitter", .6)), a, **k): break
                        s += q["every"]
            g = R.get("trees", {}).get(kind)
            if g:   # free gaps for rt/nature: position, clear radius
                s = g * .6
                while s < L.L - 4:
                    if not any(abs(s - c) < h + 5 for c, h in L.drops[side]) and self.free((id(L), side, False), s - .8, s + .8): p = pave_pos(L, side, s, .75); self.trees.append([round(float(v), 3) for v in (p[0], p[2], -p[1])])
                    s += g * r.uniform(.8, 1.25)
    def signals(self, legs, green=0, blades=None):
        """legs [(Leg, 'start'|'end')] of a signalled junction; green = index of the pair with green. Masts on the far right corner, pedestrian posts at the ramps."""
        E = []
        for i, (L, e) in enumerate(legs):
            c, t = L.at(np.array([0. if e == "start" else L.L])); E.append((L, e, c[0], t[0] if e == "end" else -t[0]))   # t: heading into the junction
        for i, (L, e, c, h) in enumerate(E):
            j = min((k for k in range(len(E)) if k != i), key=lambda k: E[k][3] @ h); F, fe, _, fh = E[j]
            if fh @ h > -.5: continue
            side = ("right" if fe == "start" else "left") if self.R["drive"] == "right" else ("left" if fe == "start" else "right"); s = .55 if fe == "start" else F.L - .55; p = pave_pos(F, side, s, .85); st = .5 if (i % 2 if len(E) == 4 else j) == green or abs(h @ E[green][3]) > .7 else 0.
            need = abs(F.edge(side)); M = self.R["masts"]; a = next((n for n, w in M if need <= w), M[-1][0]); self.put(a, p, yaw_to(-h) + self.rng.normal(0, .5), state=st, blade=(blades or {}).get(i, 0), lean=.15)
            for sd in ("left", "right"):
                q = .35 if e == "start" else L.L - .35
                if INFO.get(self.R["ped_post"]): self.put(self.R["ped_post"], pave_pos(L, sd, 4.6 if e == "start" else L.L - 4.6, .75), yaw_to(-h if sd == "left" else h) + self.rng.normal(0, 3), state=.5 - st, lean=.3)
    def studs(self, L, every=12.2, lost=.3):
        """Raised markers on lane borders; the shader paints the black scars of the lost ones."""
        for i in range(1, len(L.lines) - 1):
            v = L.lines[i]; v = v if isinstance(v, (list, tuple)) else [v]; y = str(v[0]).startswith("y_")
            if v[0] == "none": continue
            for s in np.arange(every / 2, L.L - 3, every):
                for o in ((-.0,) if not y else (-.32, .32)):
                    if self.rng.random() > lost: p = L.pos(np.array([s]), np.array([L.b[i] + o]))[0]; t = L.at(np.array([s]))[1][0]; self.put("stud" if y else "stud_white", p, yaw_to(-t), wear=.5, lean=0)
    def cables(self, pts, M, sag=.035, r=.012, offs=((-1.1, 0), (-.6, 0), (.6, 0), (1.1, 0), (0, -2.6)), top=11.06):
        """Catenaries between pole feet pts (geo axes) into Mesh-like Asset M."""
        for a, b in zip(pts[:-1], pts[1:]):
            d = np.array(b) - a; n = np.array([d[1], -d[0], 0]); n /= np.linalg.norm(n); L = np.linalg.norm(d)
            for o, dz in offs: t = np.linspace(0, 1, 9)[:, None]; M.tube("rubber", (.03, .03, .03), np.array(a) + d * t + n * o + np.array([0, 0, 1.]) * (top + dz - 4 * sag * L * t * (1 - t)), r * (2.2 if dz else 1), n=4, cap=False)
    def save(self, path): json.dump(dict(items=self.items, trees=self.trees), open(path, "w")); return {k: len(v) for k, v in self.items.items()}
