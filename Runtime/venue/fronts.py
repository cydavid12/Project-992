"""Ordinary shop fronts, each its own: tenant, sign, awning, door, window display, room, hours. No two neighbours alike and no strip of equal signs.
Called by Runtime/places/miami/style.py (rt/worldgen's houses, hooks shop_open and shop_dress) and by Runtime/facades (row()).
A wall is anything with p(u along, v up, w out) and rect(u0, u1, v0, v1, w); a mesh anything with quads(material, corners, n, uv, uv2, col, c0).
Materials (places/miami/materials.json, shaders in places/miami/shaders):
  shopglass  UV metres from the tenant's left end and up; UV2 (tenant width, height of the window floor); COLOR covering colour, a = covering (0 none, .25 posters, .5 frosted, .75 blinds, 1 paper);
             CUSTOM0 (room + 32 display + 1024 mirrored, open and close in tenths of an hour: open * 1000 + close, lettering + 128 place + 512 shutter + 2048 seed, pane left in cm * 1000 + width in cm)
  shopart    painted metal, tiles, stone, wood, canvas, boards, light boxes, lamps: CUSTOM0 (kind, stripe or light, hours as above, seed), COLOR linear, a = roughness
  shopcut    letters cut out of the sign sheet, 7 cm deep: COLOR side of the letters, CUSTOM0 (light, 0, hours, seed)
Nothing here moves and nothing is asked of the processor per picture: hours, shutters and lamps are worked out in the shaders from p992_hour."""
import math, os, sys, zlib
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from front_data import BLADE_OF, LIKES, T, TRADES                                                                        # noqa: E402

ROOMS = ["surf", "icecream", "ventanita", "deli", "diner", "pizza", "pharmacy", "sneaker", "electronics", "bookshop", "bakery", "boutique", "salon", "gallery", "laundry", "bistro"]
SHOWS = ["w_dresses", "w_men", "w_surf", "w_shoes", "w_cakes", "w_bottles", "w_phones", "w_plants", "w_jewels", "w_books", "w_souvenirs", "w_fruit", "none"]
METAL, TILE, SUBWAY, STONE, WOOD, CANVAS, BOARD, BOX, CARD, LAMP, RUBBER, PRINT = range(12)
OPENING = .22                                                        # depth of the wall opening, as in wg_buildings.openings


def lin(h): c = np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)]) / 255; return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def grey(c): return float(np.dot(c, (.2126, .7152, .0722)))


FRAME = [("9a9c9c", .38), ("3b3a37", .42), ("1c1d1e", .45), ("e8e6df", .5), ("6a5a48", .45)]      # mill aluminium, bronze, black, white, brown
SOFT = ["f3efe4", "e9dfcc", "dfe6e1", "efd9c8", "cfdedb", "f4e6bf", "e3cbbd", "d7d3c8", "f7f5ef", "c9d3cf"]
CLOTH = ["23483f", "7a2a28", "22324a", "e6e0d0", "2a2a2b", "8a4a35", "31606a", "d9d2c2", "a5352d", "55683f", "c98f3a", "3b4a63"]


class Tenant: pass


def alone(q, street, used, r):
    """Name for a shop the town plan does not know: by the place it stands on."""
    s = int(math.floor(q[0] / 9.0)) + 15 * int(math.floor(q[1] / 9.0))
    while s % len(T) in used and len(used) < len(T): s += 1
    return s % len(T)


class Town:
    """Gives names to all fronts of a town one after the other: always one that is far away already, rather a trade the street likes, never the trade of the neighbour."""
    def __init__(self): self.at = np.zeros((0, 2)); self.who = np.zeros(0, int); self.trade = np.array([sorted(TRADES).index(t[2]) for t in T])

    def __call__(self, q, street, used, r):
        d = np.full(len(T), 700.0); near = np.zeros(len(T))
        if len(self.at):
            l = np.hypot(*(self.at - q).T); np.minimum.at(d, self.who, l)
            for k in self.who[l < 26]: near[self.trade == self.trade[k]] += 1
        like = LIKES.get(street or ""); s = d * (1 if like is None else np.array([1.0 if t[2] in like else .6 for t in T])) * r.uniform(.75, 1, len(T)) * .4 ** near; s[list(used)] = -1
        j = int(np.argmax(s)); self.at = np.vstack([self.at, q]); self.who = np.append(self.who, j); return j


def town(seed, walls):
    """walls: [(key, street, wall, n, cw, hw)] of the whole place -> {key: tenants}. Same order, same result, in every process."""
    c = Town(); return {w[0]: tenants(seed, *w, choose=c) for w in sorted(walls, key=lambda w: (str(w[1]), repr(w[0])))}


def tenants(seed, key, street, W, n, cw, hw, choose=None):
    """List of Tenant for a wall with n openings cw apart and 2 hw wide. Depends on place and wall only: every level and every rebuild gives the same people."""
    r = np.random.Generator(np.random.PCG64(zlib.crc32(repr((seed, key, "fronts")).encode()))); out, i, used = [], 0, set()
    a = W.p(0.0, 0.0, 0.0)[:2]; t = W.p(1.0, 0.0, 0.0)[:2] - a
    while i < n:
        k = min(int(r.choice([1, 2, 3], p=[.34, .46, .20])), n - i)
        if n - i - k == 1 and cw < 3.0: k += 1
        j = int((choose or alone)(a + t * (cw * (i + k / 2)), street, used, r))
        used.add(j); e = Tenant(); e.id, e.first, e.bays = j, i, k; e.name, e.sub, e.trade, _, bg, fg, _ = T[j]; e.empty = r.random() < .055
        if e.empty: e.trade = "empty"
        q = TRADES[e.trade]; e.r = r.random(24); e.pick = lambda l, z, e=e: l[int(e.r[z] * len(l)) % len(l)]; e.bg, e.fg = lin(bg), lin(fg); e.room = ROOMS.index(e.pick(q["rooms"], 0)); e.shows = q["shows"]; e.cards = q["cards"]
        o, c = q["hours"]; j_ = round((e.r[1] - .5) * 2) * .5; e.hours = 0.0 if c == 0 else (0 * 1000 + 240 if c - o >= 24 else round((o + j_ + e.r[2] * .1) * 10) * 1000 + round((c + j_ * .5 + e.r[3] * .2) * 10))
        e.u0, e.u1 = i * cw, (i + k) * cw; e.seed = int(e.r[4] * 97); e.frame = FRAME[int(r.choice(5, p=[.34, .24, .20, .14, .08]))]; e.fcol = np.array([*lin(e.frame[0]), e.frame[1]])
        e.kind = str(r.choice(["alu", "full", "wood", "market"], p=[.46, .26, .16, .12])) if q["cover"] != "posters" else str(r.choice(["alu", "market"], p=[.45, .55]))
        e.clad = str(r.choice(["none", "paint", "tile", "stone", "slats", "panel"], p=[.30, .37, .10, .08, .06, .09])); soft = lin(e.pick(SOFT, 5)); e.clad_col = {"tile": lin(e.pick(["1f4d4a", "e9e6dd", "23324a", "7d2f2b", "c9b48c", "dfe8e6"], 5)), "stone": lin(e.pick(["b8ab96", "8c8880", "cfc7b8"], 5)), "slats": lin(e.pick(["8a5a34", "5b3b26", "a47a4c"], 5)), "panel": e.bg * .9 if grey(e.bg) < .5 else soft}.get(e.clad, soft)
        e.awning = str(r.choice(["slope", "box", "dome", "flat"], p=[.50, .22, .10, .18])) if e.r[6] < q["awning"] else "none"
        e.sign = str(r.choice(["letters", "board", "box", "glass"], p=[.40, .27, .20, .13])) if not e.empty else ("none" if e.r[7] < .6 else "board")
        base = min([lin(c) for c in CLOTH], key=lambda c: float(((c - e.bg) ** 2).sum())) if e.r[8] < .55 else lin(e.pick(CLOTH, 9)); e.cloth = base; e.stripe = 1.0 if e.r[10] < .28 and e.awning in ("slope", "dome") else 0.0
        out.append(e); i += k
    return out


class Kit:
    """Emits quads for one tenant."""
    def __init__(self, m, w, e): self.m, self.w, self.e = m, w, e

    def art(self, P, kind, col, rough=.5, uv=None, par=0.0, n=None):
        P = np.asarray(P, float).reshape(-1, 4, 3)
        if uv is None: a, b = np.linalg.norm(P[:, 1] - P[:, 0], axis=1), np.linalg.norm(P[:, 3] - P[:, 0], axis=1); z = a * 0; uv = np.stack([np.stack([z, z], 1), np.stack([a, z], 1), np.stack([a, b], 1), np.stack([z, b], 1)], 1)
        self.m.quads("shopart", P, n=n, uv=np.broadcast_to(np.asarray(uv, float), (len(P), 4, 2)), uv2=(0, 0), col=np.array([*np.clip(col[:3], 0, 1), rough]), c0=(kind, par, self.e.hours, self.e.seed + 1))

    def box(self, u0, u1, v0, v1, w0, w1, kind, col, rough=.5, faces="flrtb"):
        p = self.w.p; f = {"f": ((u0, v0, w1), (u1, v0, w1), (u1, v1, w1), (u0, v1, w1)), "l": ((u0, v0, w0), (u0, v0, w1), (u0, v1, w1), (u0, v1, w0)), "r": ((u1, v0, w1), (u1, v0, w0), (u1, v1, w0), (u1, v1, w1)),
                           "t": ((u0, v1, w1), (u1, v1, w1), (u1, v1, w0), (u0, v1, w0)), "b": ((u0, v0, w0), (u1, v0, w0), (u1, v0, w1), (u0, v0, w1))}
        U = dict(f=lambda q: (q[0], q[1]), l=lambda q: (q[2], q[1]), r=lambda q: (q[2], q[1]), t=lambda q: (q[0], q[2]), b=lambda q: (q[0], q[2]))      # metres along the wall: tiles and boards run through
        self.art([[p(*q) for q in f[k]] for k in faces], kind, col, rough, [[U[k](q) for q in f[k]] for k in faces])

    def rod(self, a, b, r, col, rough=.35):
        """Thin square bar between two points (u, v, w): three faces towards the street."""
        A, B = self.w.p(*a), self.w.p(*b); d = (B - A) / max(np.linalg.norm(B - A), 1e-6); s = np.cross(d, (0, 0, 1.0)); s = s / np.linalg.norm(s) if np.linalg.norm(s) > .05 else self.w.p(1, 0, 0) - self.w.p(0, 0, 0); q = np.cross(s, d); c = [s * r + q * r, -s * r + q * r, -s * r - q * r, s * r - q * r]
        self.art([[A + c[i], A + c[(i + 1) % 4], B + c[(i + 1) % 4], B + c[i]] for i in range(4)][::1], METAL, col, rough); 

    def cell(self, i, u0=0.0, u1=1.0):
        x, y = i % 4 / 4, i // 4 * 144 / 3072; return [[x + u0 / 4, y + 143 / 3072], [x + u1 / 4, y + 143 / 3072], [x + u1 / 4, y + 1 / 3072], [x + u0 / 4, y + 1 / 3072]]

    def card(self, i): x, y = i % 16 / 16, (2016 + i // 16 * 384) / 3072; return [[x, y + .125], [x + .0625, y + .125], [x + .0625, y], [x, y]]

    def glass(self, u0, u1, v0, v1, w, left, riser, show, letters=(127, 0), shutter=0):
        e = self.e; W = e.u1 - e.u0; mir = int(e.r[11] < .5) if e.bays == 1 else int((left - e.u0) // 3) % 2; q = TRADES[e.trade]; cov = {"none": 0, "posters": .25, "frost": .5, "blinds": .75, "paper": 1.0}[q["cover"]]
        if cov in (.5, .75) and e.r[12] < .62: cov = 0
        cc = {1.0: lin("b79b72"), .25: e.bg, .5: lin("eef0ee"), .75: lin("d9d6cc")}.get(cov, e.bg); a, b = max(u0 - e.u0, 0), u1 - e.u0
        self.m.quads("shopglass", self.w.rect(u0, u1, v0, v1, w), uv=np.array([[a, v0], [b, v0], [b, v1], [a, v1]]), uv2=(W, riser), col=np.array([*cc, cov]),
                     c0=(e.room + 32 * show + 1024 * mir, e.hours, letters[0] + 128 * letters[1] + 512 * shutter + 2048 * e.seed, round(a * 100) * 1000 + round((b - a) * 100)))


def open_front(m, w, ts, cw, hw, off, b):
    """Everything inside the wall openings: frames, sills, doors, glass. Level 0 only. b = height of the opening."""
    for e in ts:
        k = Kit(m, w, e); fr, ro = e.fcol[:3], e.fcol[3]; W = 2 * hw; riser = {"alu": .30, "full": .06, "wood": .55, "market": .75}[e.kind]; rk, rc, rr = {"alu": (METAL, fr, ro), "full": (METAL, fr, ro), "wood": (METAL, e.bg if grey(e.bg) < .35 else lin("26413c"), .45), "market": (TILE, lin("d8d4c8"), .3)}[e.kind]
        if e.clad == "tile": rk, rc, rr = TILE, e.clad_col, .25
        if e.kind == "wood": fr, ro = rc, .45
        bar = {"alu": .05, "full": .035, "wood": .075, "market": .05}[e.kind]; tr = 2.30 if b > 2.75 and e.kind != "full" else None; doors = {int(e.r[13] * e.bays)} | ({e.bays - 1} if e.bays == 3 and e.r[14] < .4 else set())
        zg = -OPENING + .06; double = e.kind == "full" and e.r[15] < .5 or e.trade in ("market", "drugs"); dw = min(1.9 if double else 1.02, W - .5); rec = -1.0 if e.r[16] < .26 and w.L > 6 else 0.0; sh = 0 if e.hours in (0.0, 240) else 1 if e.r[17] < .45 else 2 if e.r[17] < .62 else 0; first = True
        for j in range(e.bays):
            c = off + cw * (e.first + j + .5); x0, x1 = c - hw, c + hw; show = SHOWS.index(e.shows[(j + int(e.r[18] * 2)) % len(e.shows)]); segs = [(x0, x1, False)]
            if j in doors:
                s = 0 if e.r[19] < .4 else 2 if e.r[19] < .8 else 1; d0 = [x0, (x0 + x1 - dw) / 2, x1 - dw][s]; segs = [q for q in ((x0, d0, False), (d0, d0 + dw, True), (d0 + dw, x1, False)) if q[1] - q[0] > .12]
            k.box(x0, x1, b - bar, b, -OPENING, zg + .05, METAL, fr, ro, "fb")                                         # head
            for a0, a1, door in segs:
                if not door:
                    k.box(a0, a1, 0, riser, -OPENING, zg + .03, rk, rc, rr, "ft"); n = max(1, round((a1 - a0) / (1.45 if e.kind != "full" else 1.9))); st = (a1 - a0) / n
                    if e.kind == "wood" and riser > .4: [k.box(a0 + i * st + .10, a0 + (i + 1) * st - .10, .12, riser - .1, zg + .03, zg + .045, METAL, rc * 1.15, .45, "flrtb") for i in range(n)]
                    for i in range(n + 1): x = min(max(a0 + i * st, a0 + bar / 2), a1 - bar / 2); k.box(x - bar / 2, x + bar / 2, riser, b - bar, -OPENING, zg + .05, METAL, fr, ro, "flr")
                    k.box(a0, a1, riser, riser + bar, -OPENING, zg + .05, METAL, fr, ro, "ft")
                    if tr: k.box(a0, a1, tr, tr + bar, -OPENING, zg + .045, METAL, fr, ro, "ftb")
                    let = (127, 0); wide = a1 - a0 > 1.2
                    if wide and (e.sign == "glass" or e.r[20] < .3) and not e.empty: let = (e.id, 0) if first else (56 + e.cards[(j + 1) % len(e.cards)], 1 + int(e.r[21] * 2))
                    elif wide: let = (56 + 21, 2) if (first and .25 < e.r[21] < .8 and not e.empty) else (56 + e.cards[j % len(e.cards)], 1 + (j + int(e.r[21] * 2)) % 2)
                    k.glass(a0, a1, riser, b, zg, a0, riser, show, let, sh); first = first and not wide; continue
                z = zg + rec
                if rec:                                                                                                       # set back door: side walls, floor, ceiling with a lamp
                    P = w.p; k.art([[P(a0, 0, zg), P(a0, 0, z), P(a0, b, z), P(a0, b, zg)], [P(a1, 0, z), P(a1, 0, zg), P(a1, b, zg), P(a1, b, z)]], TILE if e.clad == "tile" else METAL, rc if e.clad == "tile" else e.clad_col, .5)
                    k.art([[P(a0, .02, zg + .16), P(a1, .02, zg + .16), P(a1, .02, z), P(a0, .02, z)]], SUBWAY if e.r[22] < .5 else STONE, lin("a9a49a"), .4); k.art([[P(a0, b - .05, z), P(a1, b - .05, z), P(a1, b - .05, zg), P(a0, b - .05, zg)]], METAL, lin("e9e6df"), .7)
                    q = (a0 + a1) / 2; k.art([[P(q - .1, b - .055, z + .6), P(q + .1, b - .055, z + .6), P(q + .1, b - .055, z + .4), P(q - .1, b - .055, z + .4)]], LAMP, lin("ffe2b4"), .4)
                nl = 2 if double else 1; lw = (a1 - a0) / nl; top = tr or b - bar; br = .24 if e.kind != "full" else .10; sr = .09 if e.kind != "full" else .045
                k.box(a0, a1, top, top + bar, -OPENING + rec, z + .05, METAL, fr, ro, "fb"); dc = rc if e.kind == "wood" else fr
                for i in range(nl):
                    q0, q1 = a0 + i * lw + .012, a0 + (i + 1) * lw - .012; k.box(q0, q0 + sr, .02, top, z, z + .045, METAL, dc, ro, "flr"); k.box(q1 - sr, q1, .02, top, z, z + .045, METAL, dc, ro, "flr"); k.box(q0 + sr, q1 - sr, .02, br, z, z + .045, METAL, dc, ro, "ft"); k.box(q0 + sr, q1 - sr, top - sr, top, z, z + .045, METAL, dc, ro, "fb")
                    hx = (q1 - sr * .6) if (nl == 2 and i == 0) or (nl == 1 and e.r[23] < .5) else (q0 + sr * .6); k.box(hx - .014, hx + .014, .85, 1.35 if e.kind != "full" else 1.9, z + .085, z + .112, METAL, lin("d6d6d2"), .22, "flrtb")
                k.glass(a0, a1, br, b - bar, z + .012, a0, 0.0, 12, (56 + 8 + int(e.r[21] * 4), 0), sh)
                k.box(a0 + .05, a1 - .05, .0, .03, zg + .08, zg + .62, RUBBER, lin("26272a"), .95, "flrt")                                 # mat
    return


def dress(m, w, ts, cw, hw, off, b, top, height, lod, shade=True, wall=None):
    """What hangs on the wall over and beside the openings. top = height up to which a tenant may use the wall, wall(u0, u1, v0, v1, d, colour) draws painted plaster or None."""
    for e in ts:
        k = Kit(m, w, e); P = w.p; e0, e1 = off + e.u0, off + e.u1; u0, u1 = e0 + cw / 2 - hw, e1 - cw / 2 + hw; mid = (u0 + u1) / 2; wide = u1 - u0; r = e.r; face = 0.0
        if e.clad != "none":                                                                                                  # the tenant's own face on the ground floor: over the openings and on the piers
            d = {"paint": .014, "tile": .03, "stone": .05, "slats": .05, "panel": .04}[e.clad]; face = d; a, z = e0 + .02, e1 - .02; hole = [(off + cw * (e.first + j + .5) - hw, off + cw * (e.first + j + .5) + hw) for j in range(e.bays)]; R = []
            x = a
            for h0, h1 in hole: R.append((x, h0, 0, b)); x = h1
            R += [(x, z, 0, b), (a, z, b, top)]; kind = dict(tile=TILE if r[5] < .5 else SUBWAY, stone=STONE, slats=WOOD, panel=METAL).get(e.clad)
            for a0, a1, v0, v1 in R:
                if a1 - a0 < .02: continue
                if e.clad == "paint" and wall: wall(a0, a1, v0, v1, d, e.clad_col)
                else: k.box(a0, a1, v0, v1, 0, d, kind if kind is not None else METAL, e.clad_col, .3 if e.clad == "tile" else .62, "flrt" if lod == 0 else "f")
        room = top - b; lift = 0.0; aw = e.awning if room > .3 else "none"; out = 1.05 + .75 * r[3]; low = max(2.28, b - .55)
        lamp_on = e.hours
        if aw != "none":
            a, z = max(u0 - .12, e0 + .04), min(u1 + .12, e1 - .04); val = .22 if aw != "box" else .52; hi = min(b + .42, top - .02) if aw != "flat" else b + .10; lo = max(hi - (.85 if aw == "slope" else .55 if aw == "box" else 1.0), low + val); lift = hi - b + .05; cl = e.cloth; print_ = aw == "box" or (aw == "slope" and e.sign in ("letters", "board") and room < 1.15)
            if aw in ("slope", "box"):
                q = [P(a, lo, out), P(z, lo, out), P(z, hi, .03), P(a, hi, .03)]; uv = [[0, 0], [z - a, 0], [z - a, 1], [0, 1]]; k.art([q], CANVAS, cl, .85, uv, e.stripe); k.art([q[::-1]], CANVAS, cl * .75, .9, uv[::-1], e.stripe)
                fr = [P(a, lo - val, out), P(z, lo - val, out), P(z, lo, out), P(a, lo, out)]; k.art([fr], CANVAS, cl, .85, [[0, 1 - val], [z - a, 1 - val], [z - a, 1], [0, 1]], e.stripe + 2 * (aw == "slope" and r[2] < .5)); k.art([fr[::-1]], CANVAS, cl * .7, .9, None, e.stripe)
                for u, s in ((a, 1), (z, -1)):
                    t = [P(u, lo, .03), P(u, lo, out), P(u, hi, .03), P(u, hi, .03)]; tq = [P(u, lo - (val if aw == "box" else 0), .03), P(u, lo - (val if aw == "box" else 0), out), P(u, lo, out), P(u, lo, .03)]
                    k.art([t if s > 0 else [t[1], t[0], t[3], t[3]]], CANVAS, cl * .9, .85, [[0, 0], [out, 0], [0, .6], [0, .6]]); k.art([t[::-1] if s < 0 else [t[1], t[0], t[3], t[3]]], CANVAS, cl * .7, .9, [[0, 0], [out, 0], [0, .6], [0, .6]])
                    if aw == "box": k.art([tq if s > 0 else tq[::-1]], CANVAS, cl * .9, .85); k.art([tq[::-1] if s > 0 else tq], CANVAS, cl * .7, .9)
                    if lod == 0: k.rod((u + .03 * s, lo - .02, .03), (u + .03 * s, lo - .02, out - .03), .014, lin("8f9190"))
                if print_ and not e.empty:                                                                                      # the name on the canvas: on the hanging face of a box, on the slope of a sloping one
                    hs = min(val * .74 if aw == "box" else .52, (z - a) * .86 / 7.11); ws = hs * 7.11; mu = (a + z) / 2; c = lin("f2ecdc") if grey(cl) < .32 else e.fg if grey(e.fg) < .3 else lin("2a2c2e")
                    if aw == "box": y = lo - val / 2; Q = [P(mu - ws / 2, y - hs / 2, out + .004), P(mu + ws / 2, y - hs / 2, out + .004), P(mu + ws / 2, y + hs / 2, out + .004), P(mu - ws / 2, y + hs / 2, out + .004)]
                    else:
                        L = math.hypot(hi - lo, out); g = lambda t: (lo + (hi - lo) * t + .006, out * (1 - t) + .03 * t + .004); t0, t1 = .5 - hs / L / 2 - .06, .5 + hs / L / 2 - .06; Q = [P(mu - ws / 2, *g(t0)), P(mu + ws / 2, *g(t0)), P(mu + ws / 2, *g(t1)), P(mu - ws / 2, *g(t1))]
                    k.m.quads("shopcut", np.array([Q]), uv=np.array(k.cell(e.id)), uv2=(0, 0), col=np.array([*c, 1.0]), c0=(0, 1, e.hours, e.seed))
            elif aw == "dome":
                N = 6; an = np.linspace(0, math.pi / 2, N + 1); hh = hi - lo; o_ = min(out, 1.15)
                for i in range(N):
                    (y0, w0), (y1, w1) = [(lo + hh * math.sin(t), .03 + (o_ - .03) * math.cos(t)) for t in an[i:i + 2]]; q = [P(a, y0, w0), P(z, y0, w0), P(z, y1, w1), P(a, y1, w1)]; nn = [w.p(0, math.sin(t) / hh, math.cos(t) / o_) - w.p(0, 0, 0) for t in (an[i], an[i], an[i + 1], an[i + 1])]; nn = np.array([v / np.linalg.norm(v) for v in nn])
                    k.art([q], CANVAS, cl, .8, [[0, i / N], [z - a, i / N], [z - a, (i + 1) / N], [0, (i + 1) / N]], e.stripe, n=nn[None]); k.art([q[::-1]], CANVAS, cl * .7, .9)
                    for u, s in ((a, 1), (z, -1)): t = [P(u, lo, .03), P(u, y0, w0), P(u, y1, w1), P(u, y1, w1)]; k.art([t if s > 0 else [t[1], t[0], t[3], t[3]]], CANVAS, cl * .9, .85)
                fr = [P(a, lo - .2, o_), P(z, lo - .2, o_), P(z, lo, o_), P(a, lo, o_)]; k.art([fr], CANVAS, cl, .85, [[0, .8], [z - a, .8], [z - a, 1], [0, 1]], 2.0); k.art([fr[::-1]], CANVAS, cl * .7, .9)
            else:                                                                                                             # thin metal canopy on two rods, lamps below
                c = lin(["2a2b2c", "e9e7e0", "8d8f8f"][int(r[9] * 3)]); k.box(a, z, hi - .13, hi, 0, out, METAL, c, .45, "flrtb")
                if lod == 0:
                    for u in (a + wide * .12, z - wide * .12): k.rod((u, hi, out - .12), (u, min(hi + .95, height - .1), .02), .012, c)
                    for i in range(max(2, round(wide / 1.8))): u = a + (z - a) * (i + .5) / max(2, round(wide / 1.8)); k.art([[P(u - .07, hi - .132, out * .55 - .07), P(u + .07, hi - .132, out * .55 - .07), P(u + .07, hi - .132, out * .55 + .07), P(u - .07, hi - .132, out * .55 + .07)]], LAMP, lin("ffe2b4"), .4)
            if aw != "flat" and print_ : pass
        else: print_ = False
        # the sign on the wall
        y0 = b + max(lift, .06); free = top - y0 - .04
        if e.sign != "none" and not (aw != "none" and aw != "flat" and print_) and e.sign != "glass" and free > .24 and not (e.empty and e.sign == "none"):
            hs = min(free, .30 + .34 * r[13] + (.2 if free > 1.2 else 0), wide * (.94 if e.sign == "board" else .84) / 7.11); ws = hs * 7.11; mu = mid + (0 if r[14] < .7 else (-1 if r[14] < .85 else 1) * max(0, (wide - ws) / 2 - .1)); y = y0 + (free - hs) * (.5 if free < .9 else .25); f = face
            R = lambda d: [P(mu - ws / 2, y, d), P(mu + ws / 2, y, d), P(mu + ws / 2, y + hs, d), P(mu - ws / 2, y + hs, d)]; uv = np.array(k.cell(e.id))
            if e.sign == "board": k.box(mu - ws / 2 - .03, mu + ws / 2 + .03, y - .03, y + hs + .03, f, f + .05, METAL, e.fg * .6, .5); k.art([R(f + .054)], BOARD, (1, 1, 1), .5, uv) if not e.empty else k.art([R(f + .054)], METAL, lin("cfcbc0"), .7)
            elif e.sign == "box": k.box(mu - ws / 2, mu + ws / 2, y, y + hs, f, f + .20, METAL, lin("55585a") if r[15] < .6 else e.bg, .4); k.art([R(f + .204)], BOX, (1, 1, 1), .35, uv, 1.0)
            else:
                bgw = e.clad_col if e.clad != "none" else lin("e8e2d6"); c = e.fg if abs(grey(e.fg) - grey(bgw)) > .22 else e.bg if abs(grey(e.bg) - grey(bgw)) > .22 else lin("24282b") if grey(bgw) > .3 else lin("f4f0e6")
                hl = hs * 1.12; k.m.quads("shopcut", np.array([R(f + .075)]), uv=uv, uv2=(0, 0), col=np.array([*c, .5]), c0=(1.0 if r[16] < .72 else 0.0, 0, e.hours, e.seed))
        if lod: continue
        if r[7] < .34 and not e.empty and height > b + .3:                                                                                     # small sign across the pavement
            s = .62 + .16 * r[8]; u = e0 + .16 if r[9] < .5 else e1 - .16; y = max(b + .12 + (.35 if aw != "none" else 0), 2.75); d = .22; x, vy = BLADE_OF[e.trade] / 16, 2784 / 3072; uv = [[x, vy + 256 / 3072], [x + .0625, vy + 256 / 3072], [x + .0625, vy], [x, vy]]
            lit = 1.0 if r[10] < .4 else 0.0; k.art([[P(u - .03, y, d), P(u - .03, y, d + s), P(u - .03, y + s, d + s), P(u - .03, y + s, d)][::1]], BOX if lit else BOARD, (1, 1, 1), .4, uv, lit); k.art([[P(u + .03, y, d + s), P(u + .03, y, d), P(u + .03, y + s, d), P(u + .03, y + s, d + s)]], BOX if lit else BOARD, (1, 1, 1), .4, uv, lit)
            k.box(u - .03, u + .03, y, y + s, d, d + s, METAL, lin("2b2c2d"), .45, "ftb"); k.rod((u, y + s + .05, 0), (u, y + s + .05, d + s + .04), .014, lin("2b2c2d"))
        elif e.sign == "board" and aw == "none" and room > .5:                                                                             # goosenecks over a painted board
            for i in range(max(2, round(wide / 1.7))): u = u0 + wide * (i + .5) / max(2, round(wide / 1.7)); y = min(top + .06, height - .3); k.rod((u, y, 0), (u, y + .12, .34), .010, lin("26282a")); k.rod((u, y + .12, .34), (u, y + .02, .46), .010, lin("26282a")); k.box(u - .09, u + .09, y - .07, y + .02, .37, .55, METAL, lin("26282a"), .4, "flrt"); k.art([[P(u - .075, y - .066, .38), P(u + .075, y - .066, .38), P(u + .075, y - .066, .54), P(u - .075, y - .066, .54)]], LAMP, lin("ffdfae"), .4)
        if r[11] < .22 and not e.empty and e.trade not in ("office", "wash"):                                                                    # standing board on the pavement
            u = mid + (r[12] - .5) * wide * .6; a = .30; w0 = 1.15 + .4 * r[17]; uv = k.card(e.cards[0]); h0, h1 = .06, .96
            k.art([[P(u - a, h0, w0 + .22), P(u + a, h0, w0 + .22), P(u + a, h1, w0), P(u - a, h1, w0)]], PRINT, (1, 1, 1), .6, uv); k.art([[P(u + a, h0, w0 - .22), P(u - a, h0, w0 - .22), P(u - a, h1, w0), P(u + a, h1, w0)]], PRINT, (1, 1, 1), .6, uv)
            [k.rod((u + s * (a + .015), 0, w0 + t * .24), (u + s * (a + .015), h1 + .02, w0), .014, lin("6d4a2c"), .6) for s in (-1, 1) for t in (-1, 1)]
        if .22 < r[11] < .34 and e.trade in ("gifts", "surf", "books", "market", "dress"):                                                       # things put out in front: a rack of cloths, crates
            u = u0 + .7 if r[12] < .5 else u1 - .7; [k.rod((u + s * .55, 0, .62), (u + s * .55, 1.5, .62), .013, lin("b9bbbb")) for s in (-1, 1)]; k.rod((u - .55, 1.5, .62), (u + .55, 1.5, .62), .013, lin("b9bbbb"))
            for i in range(11): x = u - .5 + i * .1; c = lin(["d5533f", "2c7f8c", "efe6d2", "e9b13a", "24364f", "d98aa0"][(i * 5 + e.seed) % 6]); k.box(x - .022, x + .022, .55 + .12 * ((i * 7) % 3) / 2, 1.44, .40, .84, CANVAS, c, .9, "flr")
        if r[22] < .16: u = e0 + .55 + r[23] * max(wide - 1.0, .1); y = top - .5; k.box(u - .38, u + .38, y, y + .42, .02, .42, METAL, lin("cbc9c0"), .6) if (aw == "none" and e.sign == "glass") else None      # air conditioner over the door
