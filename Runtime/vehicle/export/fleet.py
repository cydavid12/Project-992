#!/usr/bin/env python3
"""Service vehicles: python3 Runtime/vehicle/export/fleet.py [KIND ...] -> cache/runtime/vehicle/traffic/<kind>.glb, <kind>.json, <kind>_marks.glb, fleet.png
Police (off-roader and saloon), ambulance, fire engine, recovery truck, bin lorry, street sweeper, road crew truck, road works at the kerb.
Bodies are made with the builders of World/traffic*.py and go through vehicles.make, so they carry the looks, levels and shade of all traffic. What only these have,
letters, reflecting stripes and warning lamps, is a second small mesh (<kind>_marks.glb) with a shader of its own (godot/shaders/fleet*.gdshader). All names and signs are invented."""
import glob, hashlib, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..")); sys.path[:0] = [HERE, os.path.join(ROOT, "World")]
import traffic as tr, traffic_cars as tc, traffic_large as tl, traffic_text as tt, incidents_props as ip  # noqa: E402
from traffic_geo import Mesh, blob, fix_out, front_field, grid, lathe, rot, rounded, side_field, tube, unit  # noqa: E402
from traffic_large import Body, box, boxes, rect  # noqa: E402
from traffic_parts import arches, pane, plate, wheel  # noqa: E402

C3 = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
# ---- letters: one sheet of signed distances, 1024 x 1024, rows of 64 ---------------------------------------------------------------------------
WORDS = ["POLICE", "FIRE RESCUE", "AMBULANCE", "DIAL 911", "TIDEWAY TOWING", "24 HOUR RECOVERY", "MANGROVE WASTE", "KEEP IT CLEAN", "CITY STREETS", "ROAD CREW", "KEEP BACK 200 FEET", "WIDE TURNS", "ROAD", "WORK", "AHEAD"]
UNITS = ["1407", "2216", "0831", "1952", "0644", "3078", "2519", "1163"]                       # chosen by the car's number
SHEET, ROW, SPREAD = 1024, 64, 7.
INK = ["black", "white", "red", "blue", "gold", "orange", "lime", "green"]                     # colours of fleet.gdshaderinc
LAMP = ["amber", "red", "blue", "white"]


def sheet():
    """Letters as distance to their edge, and where each word lies: {word: (u0, v0, u1, v1, width / height)}. Row 0 at the top."""
    import cv2
    k = 4; big = np.zeros((SHEET * k, SHEET * k), np.float32); at = {}

    def word(t, x, y, w, sx=1.):
        h = 40 * k; r = 4.6 * k; _, W = tt.lines(t, h); s = min(sx, (w * k - 2 * r - 10 * k) / W); img = np.zeros((ROW * k, w * k), np.float32); tt.raster(img, t, w * k / 2, ROW * k / 2, h, r, None, s)
        big[y * k:(y + ROW) * k, x * k:(x + w) * k] = img[::-1]; at[t] = (x / SHEET, y / SHEET, (x + w) / SHEET, (y + ROW) / SHEET, w / ROW)
    x, y = 0, 0
    for t in WORDS:
        w = int(min(1024, np.ceil(tt.lines(t, 40)[1] + 26)))
        if x + w > SHEET:
            x, y = 0, y + ROW
        word(t, x, y, w); x += w
    y += ROW
    for i, t in enumerate(UNITS):
        word(t, i * 128, y, 128, .75)
    y += ROW; q = 256; yy, xx = np.mgrid[0:q * k, 0:q * k]; u, v = (xx + .5) / (q * k) * 2 - 1, 1 - (yy + .5) / (q * k) * 2; big_s = np.zeros_like(u, np.float32)      # own badge: shield, sun over three waves
    half = np.where(v > .1, .72, .72 * np.sqrt(np.clip(1 - ((.1 - v) / .95) ** 2, 0, 1))); shield = (np.abs(u) < half) & (v < .78 + .08 * np.cos(u * 6)); inner = (np.abs(u) < half * .88) & (v < .68 + .08 * np.cos(u * 6)) & (v > -.72)
    sun = np.hypot(u, v - .12) < .24; ray = (np.abs(((np.arctan2(v - .12, u) / np.pi * 8) % 1) - .5) < .22) & (np.hypot(u, v - .12) > .30) & (np.hypot(u, v - .12) < .45) & (v > .1); sea = (np.sin((v + .035 * np.sin(u * 9)) * 32) > 0) & (v < .02) & (v > -.60)
    big_s[(shield & ~inner) | (inner & (((sun | ray) & (v > .06)) | sea))] = 1.; big[y * k:(y + q) * k, :q * k] = big_s; at["BADGE"] = (0, y / SHEET, q / SHEET, (y + q) / SHEET, 1.)
    on = (big > .5).astype(np.uint8); d = cv2.distanceTransform(on, cv2.DIST_L2, 5) - cv2.distanceTransform(1 - on, cv2.DIST_L2, 5); d = cv2.resize(d.astype(np.float32), (SHEET, SHEET), interpolation=cv2.INTER_AREA) / k
    return np.clip(.5 + d / (2 * SPREAD), 0, 1), at


class Marks:
    """Letters (surface "ink", see-through round the letters) and stripes and lamps (surface "marks"). COLOR: r what, g colour, b second colour or lamp group, a free."""
    LETTER, NUMBER, PLAIN, CHEVRON, LENS, CUP = range(6)

    def __init__(self):
        self.q = {"ink": [], "marks": []}

    def put(self, P, N, UV, what, a=0, b=0):
        """P, N [nu, nv, 3], UV [nu, nv, 2] in the body's axes."""
        P, N, UV = np.asarray(P, float), np.asarray(N, float), np.asarray(UV, float); nu, nv = P.shape[:2]; i = np.arange(nu * nv).reshape(nu, nv); p = P.reshape(-1, 3)
        F = np.concatenate([np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:]], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 3)]); n = unit(N.reshape(-1, 3))
        g = np.cross(p[F[:, 1]] - p[F[:, 0]], p[F[:, 2]] - p[F[:, 0]]); bad = (g * n[F[:, 0]]).sum(1) < 0; F[bad] = F[bad][:, ::-1]
        self.q["ink" if what <= Marks.NUMBER else "marks"].append((p, n, UV.reshape(-1, 2), F, np.tile(np.array([what, a, b, 255], np.uint8), (len(p), 1))))

    def flat(self, c, face, w, h, what, a=0, b=0, uv=None, n=(2, 2), mirror=False):
        """A flat piece w wide and h high round c, facing "R", "L", "back", "front" or "up"; u runs to the reader's right, v upward."""
        nrm, right, up = {"R": ((1, 0, 0), (0, 1, 0), (0, 0, 1)), "L": ((-1, 0, 0), (0, -1, 0), (0, 0, 1)), "back": ((0, -1, 0), (1, 0, 0), (0, 0, 1)), "front": ((0, 1, 0), (-1, 0, 0), (0, 0, 1)), "up": ((0, 0, 1), (1, 0, 0), (0, 1, 0))}[face]
        U, V = np.meshgrid(np.linspace(-.5, .5, n[0]), np.linspace(-.5, .5, n[1]), indexing="ij"); nrm, right, up = (np.array(q, float) for q in (nrm, right, up))
        self.put(np.asarray(c, float) + U[..., None] * w * right + V[..., None] * h * up, np.broadcast_to(nrm, (*U.shape, 3)), self.box_uv(uv, U, V, w, h, mirror), what, a, b)

    @staticmethod
    def box_uv(uv, U, V, w, h, mirror=False):
        if uv is None:
            return np.stack([U * w, V * h], -1)                  # metres from the middle
        u0, v0, u1, v1 = uv[:4]; s = -U if mirror else U; return np.stack([u0 + (s + .5) * (u1 - u0), v1 + (V + .5) * (v0 - v1)], -1)

    def word(self, t, h, c, face, ink, mirror=False):
        """h: height of the row; the letters are two thirds of it."""
        uv = AT[t]; self.flat(c, face, h * uv[4], h, Marks.LETTER, INK.index(ink), 0, uv, mirror=mirror)

    def number(self, h, c, face, ink):
        uv = AT[UNITS[0]]; self.flat(c, face, h * uv[4], h, Marks.NUMBER, INK.index(ink), 0, uv)

    def follow(self, sh, y0, y1, z0, z1, what, a=0, b=0, uv=None, n=(12, 3), lift=.004, sides=(1, -1)):
        """The same on both flanks of a rounded body, laid on its surface."""
        U, V = np.meshgrid(np.linspace(-.5, .5, n[0]), np.linspace(-.5, .5, n[1]), indexing="ij"); Y, Z = (y0 + y1) / 2 + U * (y1 - y0), (z0 + z1) / 2 + V * (z1 - z0)
        P, N = sh.side(Y.ravel(), Z.ravel()); P = (P + N * lift).reshape(*U.shape, 3); N = N.reshape(*U.shape, 3)
        for s in sides:
            self.put(P * [s, 1, 1], N * [s, 1, 1], self.box_uv(uv, U * s, V, y1 - y0, z1 - z0), what, a, b)

    def side_word(self, sh, t, h, y, z, ink, **k):
        uv = AT[t]; w = h * uv[4] / 2; self.follow(sh, y - w, y + w, z - h / 2, z + h / 2, Marks.NUMBER if t in UNITS else Marks.LETTER, INK.index(ink), 0, uv, n=(max(4, int(w * 12)), 4), **k)

    def lens(self, c, size, group, colour, cup=False):
        """One lamp module: a small box, size = whole (x, y, z). group: see pattern() in fleet.gdshaderinc. The body hides the faces that cannot be seen."""
        c, h = np.asarray(c, float), np.asarray(size, float) / 2
        for ax in range(3):
            for s in (1, -1):
                if ax == 2 and s < 0:
                    continue
                u, v = [i for i in range(3) if i != ax]; U, V = np.meshgrid([-1., 1.], [-1., 1.], indexing="ij"); P = np.zeros((2, 2, 3)); P[..., ax] = s * h[ax]; P[..., u] = U * h[u]; P[..., v] = V * h[v]; N = np.zeros_like(P); N[..., ax] = s
                self.put(P + c, N, np.stack([U * h[u] * 2, V * h[v] * 2], -1), Marks.CUP if cup else Marks.LENS, LAMP.index(colour), group)

    def save(self, path, off):
        from pack import Glb
        G = Glb(); prim = []
        for name in ("marks", "ink"):
            q = self.q[name]
            if not q:
                continue
            b = np.cumsum([0] + [len(x[0]) for x in q]); P, N, U, F, C = (np.concatenate([x[j] + (b[i] if j == 3 else 0) for i, x in enumerate(q)]) for j in range(5))
            prim.append(dict(attributes=dict(POSITION=G.acc(((P + off) @ C3.T).astype(np.float32), "VEC3", 34962), NORMAL=G.acc((N @ C3.T).astype(np.float32), "VEC3", 34962), TEXCOORD_0=G.acc(U.astype(np.float32), "VEC2", 34962), COLOR_0=G.acc(C, "VEC4", 34962, True)), indices=G.acc(F.ravel().astype(np.uint32), "SCALAR", 34963), material=G.material(name)))
        G.j["meshes"].append(dict(name="marks", primitives=prim)); G.node("Marks", mesh=0); G.save(path); return sum(len(x[3]) for q in self.q.values() for x in q)


AT = {}
LEFT, RIGHT, LEFT2, RIGHT2, SPIN, STEADY = 0, 1, 2, 3, 4, 5      # lamp groups; 8 and up: an arrow board, column by column


def bar(m, k, y, z, w, d=.27, h=.085, left="red", right="blue", n=4, white=True):
    """Low light bar across the roof: dark foot and lid, modules side by side, open to the front and the back."""
    boxes(m, [((0, y, z + .012), (w / 2, d / 2, .012), "Trim", .006), ((0, y, z + h + .006), (w / 2 - .01, d / 2 - .012, .010), "TrimGloss", .008), ((0, y, z + h / 2), (.05, d / 2 - .02, h / 2), "Trim", .01), *[((s * w * .33, y, z - .025), (.05, .06, .035), "Trim", .01) for s in (1, -1)]])
    e = (w / 2 - .06) / n
    for i in range(n):
        for s in (1, -1):
            c = left if s < 0 else right; col = "white" if white and i == 0 else c
            k.lens((s * (.06 + (i + .5) * e), y, z + .018 + h / 2), (e - .012, d - .035, h - .012), (0 if s < 0 else 1) + (2 if i % 2 == 0 else 0), col)


def prism(poly, x0, x1, mat, axis="x"):
    """Flat-sided piece: convex outline in (y, z) from x0 to x1."""
    q = np.asarray(poly, float); n = len(q); c = q.mean(0); V, N, F = [], [], []

    def face(p, nn):
        k = len(V); V.extend(p); N.extend([nn] * len(p)); F.extend((k, k + i, k + i + 1) for i in range(1, len(p) - 1))
    for i in range(n):
        a, b = q[i], q[(i + 1) % n]; d = np.array([b[1] - a[1], a[0] - b[0]]); d = d / (np.linalg.norm(d) + 1e-12); d = d if d @ (a - c) > 0 else -d; face([(x0, *a), (x1, *a), (x1, *b), (x0, *b)], (0, *d))
    face([(x0, *p) for p in q], (-1, 0, 0)); face([(x1, *p) for p in q], (1, 0, 0))
    m = fix_out(Mesh(np.array(V, float), np.array(N, float), np.array(F), np.full(len(F), mat, object)))
    return m if axis == "x" else m.moved(R=rot("z", np.pi / 2))


def tail_lamps(m, x, y, z, dz=.115):
    """A stack of round lamps in a bright bezel, both sides."""
    for s in (1, -1):
        t = "R" if s > 0 else "L"; m.add(box((s * x, y + .012, z), (.075, .014, dz * 1.95), "Chrome2", .012))
        for i, mat in enumerate(("Tail", "Brake", "Turn" + t, "Reverse")):
            m.add(blob((s * x, y - .004, z + dz * (1.5 - i)), (.050, .014, .046), mat, 3, (8, 18)))


def shutter(m, s, x, y0, y1, z0, z1):
    """Roller shutter of a tool locker: frame, slats, bar handle. x: the flank."""
    c = ((y0 + y1) / 2, (z0 + z1) / 2); boxes(m, [((s * (x - .004), c[0], c[1]), (.012, (y1 - y0) / 2, (z1 - z0) / 2), "Alu", .006)])
    z = np.arange(z0 + .05, z1 - .05, .052); Y = np.array([y0 + .045, y1 - .045]); prof = []
    for q in z:
        prof += [(.010, q), (.017, q + .014), (.017, q + .038), (.010, q + .050)]
    P = np.array([[[s * (x + a), y, q] for a, q in prof] for y in Y]); g = grid(P, "Alu"); g.N = g.N * np.where((g.N[:, :1] * s) < 0, -1, 1); m.add(fix_out(g))
    m.add(tube([(s * (x + .034), y0 + .12, z0 + .10), (s * (x + .034), y1 - .12, z0 + .10)], .010, "Chrome", 8))


# ---- police ---------------------------------------------------------------------------------------
def _band(y0, y1):
    return rounded([(y0, .46), (y1, .46), (y1, .70), (y1 - .9, .74), (y1 - 1.9, .92), (y0 + .8, .99), (y0, .97)], [0, 0, 0, .3, .4, .3, 0])


def _patrol(sh, suv):
    m, k = sh.mesh, sh.marks; z = .06 if suv else 0.; top = 1.68 if suv else float(sh.top(0., .70)[0][0, 2]); yb = .72 if suv else .66
    b = _band(sh.y0 - .1, sh.y1 - .55) + [0, z]; m.paint(side_field(b, .55), "Accent", only=("Paint",))
    k.side_word(sh, "POLICE", .30, 1.17 if suv else 1.02, .79 + z, "white"); k.side_word(sh, UNITS[0], .13, -.62 if suv else -.55, .84 + z * 1.6, "white"); k.side_word(sh, "BADGE", .24, 1.98 if suv else 1.90, .80 + z, "gold", lift=.005)
    k.side_word(sh, "DIAL 911", .085, .30, .625 + z, "white")
    z = .775 if suv else .745; P, _ = sh.front(np.array([0., .3]), np.full(2, z), "tail"); k.word("POLICE", .13, (0, float(P[:, 1].min()) - .008, z), "back", "blue")
    bar(m, k, yb, top + .035, 1.16)
    ny = sh.y1; w = .40                                          # push bar at the nose
    boxes(m, [((s * w, ny + .055, .56), (.022, .020, .24), "Trim", .008) for s in (1, -1)] + [((s * w, ny - .06, .46), (.020, .13, .025), "Trim", .006) for s in (1, -1)])
    m.add(*[tube([(-w, ny + .06, q), (w, ny + .06, q)], .020, "Trim", 8) for q in (.46, .62, .77)])
    for s in (1, -1):
        k.lens((s * .20, ny + .075, .69), (.15, .03, .045), 0 if s < 0 else 1, "red" if s < 0 else "blue")       # in the push bar
        Q, _ = sh.top(.45, sh.s["rs"][1][0] + .02); k.lens((s * .33, Q[0, 1] - .03, Q[0, 2] - .055), (.24, .03, .035), 1 if s < 0 else 0, "red" if s < 0 else "blue")       # inside the rear window's upper edge
        R, _ = sh.side(sh.s["ws"][0][0] - .32, sh.s["ws"][0][1] + .11); p = R[0] * [s, 1, 1]
        m.add(blob(p + [s * .075, .03, .03], (.062, .055, .062), "TrimGloss", 2.4, (12, 18)), blob(p + [s * .075, .078, .03], (.052, .012, .052), "LampBowl", 2.4, (8, 18)), tube([p, p + [s * .05, .01, .01]], .012, "Trim", 7))        # search lamp at the pillar
    for x, y, h in ((-.36, -.35, .42), (.30, -.42, .28), (0., -.28, .05)):
        q = sh.top(abs(x), y)[0][0]; m.add(tube([(x, y, q[2] - .01), (x, y, q[2] + h)], .0035 if h > .1 else .025, "Trim", 6), blob((x, y, q[2] + .006), (.022, .022, .016), "Trim", 3, (6, 10)))


# ---- ambulance ------------------------------------------------------------------------------------
def ambulance(lod=0):
    """Box ambulance on a van's front: 6.7 m, square body with lockers, side door, two rear doors with windows, step."""
    q = {**tc.VAN, "extra": [], "plates": [(.60, "nose", .26, .0575)], "lhd": True}; q["bpillar"] = (2.42, .01)
    q["lamps"] = q["lamps"][:1]; q["cap_gaps"], q["strips"] = [], []
    sh = tc.car(q, lod); m = sh.mesh; k = sh.marks = Marks(); cut = 2.36; m.cut(lambda P: P[:, 1] - cut); m.drop(m.centres()[:, 1] < cut); y0, y1, W = -2.05, 2.40, 2.34; z1 = 2.92
    s = dict(W=W, y0=y0, y1=y1, z0=.46, z1=z1, r_top=.07, r_nose=.10, r_tail=.05, R=.355, tw=.235, arches=[(0, .355, .455, 0)], arch_in=.62); b = Body(s, lod); g = b.mesh; X = W / 2
    g.paint(side_field(rect(y0 - .1, y1 + .1, .3, .66, .001), .9), "Alu", only=("Paint",)); tl.undertray(b, .6); arches(b)
    gap = dict(w=.004, depth=.010, only=("Paint", "Alu", "Accent"))
    g.paint(side_field(rect(y0 - .2, y1 + .2, 1.10, 1.42, .001), .9), "Accent", only=("Paint",)); g.paint(front_field(rect(-2, 2, 1.10, 1.42, .001), ymax=y0 + .03), "Accent", only=("Paint",))
    for r in (rect(y0 + .10, -.66, .70, 2.62, .05), rect(-.52, .52, 1.02, 2.62, .05), rect(.66, 1.42, .70, 2.62, .05)):
        g.groove(side_field(r, .9, side=-1), **gap)
    for r in (rect(y0 + .10, -.66, .70, 2.62, .05), rect(-.52, .30, 1.02, 1.95, .05), rect(.70, 1.52, .56, 2.68, .06), rect(1.64, 2.24, .70, 2.62, .05)):
        g.groove(side_field(r, .9, side=1), **gap)
    pane(b, side_field(rect(.82, 1.40, 1.62, 2.32, .06), .9, side=1), "GlassDark", .03, .010, "Rubber"); pane(b, side_field(rect(-.42, .32, 2.08, 2.50, .06), .9, side=1), "GlassDark", .03, .010, "Rubber")
    for x in (-.52, .52):
        pane(b, front_field(rounded([(x - .28, 1.62), (x + .28, 1.62), (x + .28, 2.30), (x - .28, 2.30)], .06), ymax=y0 + .05, sym=False), "GlassDark", .03, .010, "Rubber")
    g.groove(front_field(rect(-.92, .92, .66, 2.58, .04), ymax=y0 + .05), **gap); g.groove(front_field(rect(-.004, .004, .66, 2.58, .001), ymax=y0 + .05), **gap)
    m.add(g)
    for sd, ys in ((-1, (-.74, .0, .74)), (1, (-.74, .78, 1.72))):                                      # locker latches
        boxes(m, [((sd * (X + .008), y, 1.02 if y else 1.55), (.010, .055, .035), "Chrome", .006) for y in ys])
    boxes(m, [((s_ * .10, y0 - .014, 1.25), (.035, .016, .10), "Chrome", .008) for s_ in (1, -1)] + [((s_ * (X - .03), y0 - .006, 1.65), (.026, .012, .95), "Alu", .006) for s_ in (1, -1)] + [((0, y0 - .24, .46), (.92, .20, .030), "Alu", .008), ((0, y0 - .42, .43), (1.02, .035, .075), "Trim", .015), ((0, y0 - .004, .60), (.95, .010, .055), "Alu", .004)])
    boxes(m, [((s_ * .62, y0 - .20, .43), (.05, .22, .05), "Under", .01) for s_ in (1, -1)]); m.add(*[tube([(s_ * .98, y0 - .05, 1.5), (s_ * .98, y0 - .10, 1.55), (s_ * .98, y0 - .10, 2.25), (s_ * .98, y0 - .05, 2.3)], .014, "Tape", 7) for s_ in (1, -1)])
    tail_lamps(m, 1.05, y0 - .012, .90, .10); m.add(tl._slab(.15, .08, .004, "Plate").moved((-.62, y0 - .012, .80), rot("z", np.pi)))
    boxes(m, [((0, y1 - .75, z1 + .09), (.62, .42, .10), "Paint", .06), ((.35, -.6, z1 + .03), (.20, .20, .035), "Trim", .02)])
    for s_ in (1, -1):                                           # square lamps high on every corner, white scene lamps between
        a, c = (0, "red") if s_ < 0 else (1, "red")
        for y, col, gr in ((y0 + .28, c, a), (y1 - .28, c, 1 - a), (.10, "white", STEADY)):
            boxes(m, [((s_ * (X + .004), y, 2.755), (.010, .125, .085), "Chrome2", .006)]); k.lens((s_ * (X + .016), y, 2.755), (.030, .21, .13), gr, col)
        boxes(m, [((s_ * .92, y0 - .004, 2.755), (.125, .010, .085), "Chrome2", .006), ((s_ * .92, y1 + .004, 2.755), (.125, .010, .085), "Chrome2", .006)]); k.lens((s_ * .92, y0 - .016, 2.755), (.21, .030, .13), a, "red"); k.lens((s_ * .92, y1 + .016, 2.755), (.21, .030, .13), a + 2, "red")
        k.lens((s_ * .30, y1 + .016, 2.755), (.19, .030, .11), 3 - a, "white" if s_ > 0 else "red"); k.lens((s_ * .34, y0 - .016, 2.755), (.17, .030, .10), a + 2, "amber")
        f = "R" if s_ > 0 else "L"; k.word("AMBULANCE", .34, (s_ * (X + .004), .16, 1.26), f, "white"); k.number(.15, (s_ * (X + .004), y0 + .62, 2.40), f, "blue"); k.word("BADGE", .42, (s_ * (X + .004), -1.36, 1.85), f, "red")
        k.flat((s_ * (X + .003), (y0 + y1) / 2, 1.055), f, y1 - y0 - .2, .035, Marks.PLAIN, INK.index("lime")); k.flat((s_ * (X + .003), (y0 + y1) / 2, 1.465), f, y1 - y0 - .2, .035, Marks.PLAIN, INK.index("lime"))
        k.flat((s_ * .50, y0 - .004, .86), "back", .82, .34, Marks.CHEVRON, INK.index("red"), INK.index("lime"))
    k.word("AMBULANCE", .26, (0, y0 - .004, 1.26), "back", "white"); k.word("DIAL 911", .13, (0, y0 - .004, 2.45), "back", "blue")
    P, N = sh.front(np.array([0.]), np.array([1.03])); T = AT["AMBULANCE"]; U, V = np.meshgrid(np.linspace(-.5, .5, 14), np.linspace(-.5, .5, 3), indexing="ij"); w, h = .21 * T[4], .21      # mirrored on the bonnet, right in a mirror ahead
    Y = 4.42 + V * h; P, N = sh.top(np.abs(U.ravel() * w), Y.ravel()); P[:, 0] = U.ravel() * w; N[:, 0] *= np.sign(U.ravel()); k.put((P + N * .005).reshape(14, 3, 3), N.reshape(14, 3, 3), Marks.box_uv(T, U, V, w, h), Marks.LETTER, INK.index("red"))
    sh.s = {**sh.s, "L": 4.7 - y0 + .42, "H": 3.0, "W": 2.05, "tw": .235, "wheel_x": ((.875, -.875), (.98, -.98)), "make_wheel": lambda front: tl.truck_wheel(.355, .235, 0, not front, front)}
    return sh


# ---- fire engine ----------------------------------------------------------------------------------
def fire_engine(lod=0):
    """10 m pumper: crew cab, pump panel, lockers with shutters, ladder, hose bed."""
    WB, W = 5.2, 2.46; y1, y0 = WB + 1.85, -2.75; X = W / 2; deep = 3.55; H = 2.80; sh = tl._cab(lod, y1, W=W, H=H, WB=WB, deep=deep); m = sh.mesh; k = sh.marks = Marks(); yc = y1 - deep
    m.paint(lambda P: 2. - P[:, 2], "Accent", only=("Paint",))                                       # white upper half
    pane(sh, side_field(rounded([(y1 - 3.30, 1.52), (y1 - 2.05, 1.52), (y1 - 2.05, H - .33), (y1 - 3.30, H - .33)], .07), .6), "Glass", .022, .008, "Rubber")
    m.groove(side_field(rounded([(y1 - 3.42, .92), (y1 - 1.94, .92), (y1 - 1.94, H - .22), (y1 - 3.42, H - .22)], .06), .6), w=.003, depth=.010, only=("Paint", "Accent", "Trim"))
    boxes(m, [((0, y1 + .20, .56), (1.16, .23, .135), "Chrome", .03), ((0, y1 + .20, .702), (1.10, .20, .006), "Alu", .003), ((0, y1 + .006, 1.12), (.74, .020, .20), "Chrome", .02), ((0, y1 + .022, 1.12), (.68, .012, .155), "Mesh", .004)])
    boxes(m, [((0, y1 + .032, z), (.68, .008, .010), "Chrome", .004) for z in np.linspace(.99, 1.25, 6)]); boxes(m, [((s * .93, y1 - .03, 1.12), (.15, .035, .085), "Chrome", .02) for s in (1, -1)])
    m.add(lathe([(-.16, .02), (-.16, .075), (.02, .085), (.07, .11), (.075, .105), (.03, .02)], "Chrome", 24, "y").moved((-.55, y1 + .32, .80)))                                        # horn
    b1 = 2.10; b = Body(dict(W=W, y0=y0, y1=b1, z0=.52, z1=2.30, r_top=.03, r_nose=.03, r_tail=.03, R=.46, tw=.27, arches=[(0, .46, .60, 0)], arch_in=.62), lod); g = b.mesh; g.paint(side_field(rect(y0 - .1, b1 + .1, .4, .74, .001), .9), "Alu", only=("Paint",)); tl.undertray(b, .7); arches(b); m.add(g)
    for s in (1, -1):
        shutter(m, s, X, y0 + .14, -.78, .80, 2.12); shutter(m, s, X, .78, b1 - .10, .80, 2.12); shutter(m, s, X, -.68, .68, 1.24, 2.12); a = np.linspace(.02 * np.pi, .98 * np.pi, 22); m.add(tube(np.stack([np.full(22, s * (X + .004)), .60 * np.cos(a), .46 + .60 * np.sin(a)], 1), .022, "Chrome", 8))
        x = s * (X - .02)                                         # pump panel: gauges, valves, capped outlets
        boxes(m, [((s * (X - .06), (b1 + yc) / 2 - .02, 1.50), (.05, (yc - b1) / 2 - .03, .82), "Chrome2", .01), ((s * (X - .30), (b1 + yc) / 2, 1.42), (.24, (yc - b1) / 2, .85), "Trim", .01), ((s * (X - .02), (b1 + yc) / 2, .60), (.10, (yc - b1) / 2 - .02, .03), "Alu", .008)])
        ym = (b1 + yc) / 2 - .02
        for i, (dy, z, r) in enumerate(((-.36, 2.05, .085), (.36, 2.05, .085), (0, 2.08, .11), (-.45, 1.78, .055), (-.15, 1.80, .055), (.15, 1.80, .055), (.45, 1.78, .055))):
            m.add(blob((x, ym + dy, z), (.022, r, r), "Chrome", 2.6, (8, 22)), blob((x + s * .018, ym + dy, z), (.008, r * .82, r * .82), "Rubber" if i % 2 else "Cargo", 2.4, (6, 20)))
        for dy, z, r in ((-.38, 1.10, .075), (0, 1.10, .13), (.38, 1.10, .075), (-.38, 1.40, .06), (.38, 1.40, .06)):
            m.add(blob((x + s * .02, ym + dy, z), (.085, r, r), "Chrome", 3.4, (10, 22)), blob((x + s * .10, ym + dy, z), (.016, r * .45, r * .45), "Chrome2", 3, (6, 12)))
        for i in range(6):
            m.add(blob((x + s * .02, ym - .40 + i * .16, 1.60), (.04, .026, .026), ("Tape", "Alu", "Cloth", "Marker", "Trim", "Tape")[i], 3, (6, 10)))
    boxes(m, [((s * (X - .03), (y0 + b1) / 2, 2.40), (.03, (b1 - y0) / 2, .16), "Paint", .012) for s in (1, -1)] + [((0, b1 - .04, 2.40), (X - .04, .03, .16), "Paint", .012), ((0, (y0 + b1) / 2, 2.31), (X - .08, (b1 - y0) / 2 - .05, .02), "Under", .01), ((0, (yc + b1) / 2 - .05, 2.36), (X - .10, (yc - b1) / 2 - .1, .05), "Alu", .01)])
    r = np.random.default_rng(3)                                  # hose laid in folds, open to the back
    for i in range(9):
        z = 2.35 + .012 * (i % 2); x = -.60 + i * .15; m.add(box((x, (y0 + b1) / 2 - .1, z + .05 + r.uniform(0, .02)), (.062, (b1 - y0) / 2 - .18, .055), "Canvas" if i % 3 else "Cloth3", .03))
    for s in (1,):                                                # ladder on the right, two suction hoses on the left
        x = X - .12; m.add(*[tube([(x + d, y0 + .25, 2.74), (x + d, b1 - .1, 2.74)], .024, "Alu", 8, e=4.) for d in (-.22, .16)]); m.add(*[tube([(x - .22, y, 2.74), (x + .16, y, 2.74)], .013, "Alu", 6) for y in np.arange(y0 + .45, b1 - .2, .32)]); boxes(m, [((x - .03, y, 2.62), (.20, .02, .08), "Alu", .008) for y in (y0 + .5, -.2, b1 - .4)])
    m.add(*[tube([(-X + .16 + d, y0 + .20, 2.66), (-X + .16 + d, b1 - .15, 2.66)], .070, "Rubber", 12) for d in (0, .17)])
    m.add(tube([(0, 2.75, 2.42), (0, 2.75, 2.70), (0, 2.95, 2.82), (0, 3.25, 2.84)], .050, "Chrome2", 12, k=14), blob((0, 2.75, 2.52), (.11, .11, .06), "Chrome2", 3, (8, 16)))                  # monitor
    boxes(m, [((0, y0 - .20, .56), (1.12, .21, .035), "Alu", .010), ((0, y0 - .012, 1.42), (.62, .014, .70), "Alu", .006), ((0, y0 - .018, .86), (.58, .012, .12), "Trim", .006)]); m.add(*[tube([(s * .70, y0 - .02, 1.0), (s * .70, y0 - .09, 1.04), (s * .70, y0 - .09, 2.05), (s * .70, y0 - .02, 2.1)], .017, "Chrome", 8) for s in (1, -1)])
    boxes(m, [((x_, y0 - .10, z_), (.17, .09, .012), "Alu", .006) for x_, z_ in ((-.42, 1.10), (.42, 1.10), (-.42, 1.62), (.42, 1.62))]); tail_lamps(m, 1.09, y0 - .012, 1.02, .115); m.add(tl._slab(.15, .08, .004, "Plate").moved((-.86, y0 - .016, .82), rot("z", np.pi)))
    tl._chassis(m, y0 + .3, y1 - 1.0, 2.3, tanks=False); red = INK.index("red"); lime = INK.index("lime")
    for s in (1, -1):
        f = "R" if s > 0 else "L"
        k.flat((s * .93, y0 - .006, 1.72), "back", .42, 1.10, Marks.CHEVRON, red, lime)
        k.follow(sh, yc + .06, y1 - .42, 1.22, 1.36, Marks.PLAIN, INK.index("white"), n=(26, 3), sides=(s,)); k.follow(sh, yc + .06, y1 - .42, 1.375, 1.395, Marks.PLAIN, INK.index("gold"), n=(26, 2), sides=(s,))
        k.flat((s * (X + .024), (y0 + b1) / 2, .765), f, b1 - y0 - .06, .05, Marks.PLAIN, INK.index("white"))
        k.word("FIRE RESCUE", .30, (s * (X + .004), (y0 + b1) / 2, 2.435), f, "white")
        k.side_word(sh, "BADGE", .36, y1 - .98, 1.14, "gold", sides=(s,), lift=.006); k.side_word(sh, UNITS[0], .22, y1 - 2.85, 1.10, "white", sides=(s,), lift=.006)
        for y, z, g_, c in ((y0 + .25, 2.45, 0, "red"), (b1 - .25, 2.45, 1, "white"), (yc + .30, 2.52, 0, "red")):                              # flank lamps
            x = X + .012 if y < yc else sh.side(y, z)[0][0, 0] + .01; boxes(m, [((s * (x - .008), y, z), (.012, .115, .070), "Chrome2", .006)]); k.lens((s * (x + .006), y, z), (.028, .195, .11), (g_ + (s < 0)) % 2, c)
        k.lens((s * .93, y1 + .034, 1.335), (.24, .035, .085), 0 if s < 0 else 1, "red"); k.lens((s * .33, y1 + .44, .60), (.17, .03, .07), 3 if s < 0 else 2, "red" if s < 0 else "white")
        boxes(m, [((s * .93, y0 - .012, 2.47), (.15, .016, .085), "Chrome2", .008)]); k.lens((s * .93, y0 - .034, 2.47), (.26, .035, .135), 0 if s < 0 else 1, "red" if s < 0 else "blue")
    k.word("KEEP BACK 200 FEET", .105, (0, y0 - .034, .86), "back", "white"); k.word("FIRE RESCUE", .17, (0, y1 + .006, 1.385), "front", "gold")
    bar(m, k, y1 - .95, H + .035, 1.75, d=.32, h=.12, left="red", right="red", n=6)
    sh.s.update(L=y1 + .43 - y0 + .41, H=2.98, W=W, twin=(True, False), y0=y0); return sh


# ---- recovery truck -------------------------------------------------------------------------------
def tow_truck(lod=0):
    """Slide-bed recovery truck of World/incidents_props with its lettering, lamps and lockers."""
    sh = ip.recovery(lod); m = sh.mesh; k = sh.marks = Marks(); y1, y0 = sh.y1, sh.s["y0"]; m.drop(np.isin(m.M, ("Beacon", "BeaconL", "BeaconR"))); m.M[m.M == "Bed"] = "Steel"
    bar(m, k, y1 - 1.25, 2.665, 1.30, left="amber", right="amber", n=4, white=False)
    for y in np.arange(y0 + 1.0, y1 - 2.5, .42):                   # tread on the deck
        boxes(m, [((0, y, 1.108), (1.10, .012, .004), "Alu", .002)])
    for s in (1, -1):
        f = "R" if s > 0 else "L"; boxes(m, [((s * 1.05, -1.52, .72), (.13, .50, .21), "Accent", .02), ((s * 1.05, 1.95, .70), (.145, .72, .235), "Accent", .02), ((s * 1.199, 1.95, .70), (.006, .10, .02), "Chrome", .003)])
        k.word("TIDEWAY TOWING", .165, (s * 1.199, 1.95, .76), f, "white"); k.word("24 HOUR RECOVERY", .10, (s * 1.199, 1.95, .585), f, "white"); k.side_word(sh, UNITS[0], .13, y1 - 1.16, 1.06, "black", sides=(s,), lift=.005)
        k.flat((s * 1.213, (y0 + y1 - 2.25) / 2 + .1, 1.10), f, y1 - 2.6 - y0, .045, Marks.PLAIN, INK.index("white"), INK.index("red")); k.lens((s * .98, y0 - .02, 1.02), (.14, .03, .055), 0 if s < 0 else 1, "amber")
        k.lens((s * 1.0, y1 - 2.33, 2.10), (.10, .05, .07), STEADY, "white")                         # work lamps on the frame
        m.add(tube([(s * .55, 2.6, 1.12), (s * .55, 3.0, 1.30)], .008, "Chrome2", 5))
    sh.s.update(W=2.30); return sh


# ---- bin lorry ------------------------------------------------------------------------------------
def bin_lorry(lod=0):
    """Rear loader: ribbed packer body, tailgate with an open hopper, rams, foot boards."""
    WB = 4.2; y1, y0 = WB + 1.32, -2.72; W = 2.42; X = W / 2; sh = tl._cab(lod, y1, WB=WB); m = sh.mesh; k = sh.marks = Marks(); b0, b1 = -1.30, y1 - 2.05
    prof = rounded([(-X, 1.0), (-X, 3.05), (-X + .30, 3.32), (X - .30, 3.32), (X, 3.05), (X, 1.0)], [.05, .2, .2, .2, .2, .05], 5)
    P = np.stack([np.stack([prof[:, 0], np.full(len(prof), y), prof[:, 1]], 1) for y in np.linspace(b0, b1, 9)]); g = grid(P, "Accent", closed_v=True); c = g.centres() - [0, 1, 2.1]; bad = (g.fnormals() * c)[:, [0, 2]].sum(1).mean() < 0; g.N = -g.N if bad else g.N; m.add(fix_out(g))
    for y, sg in ((b1, 1), (b0, -1)):
        V = np.column_stack([prof[:, 0], np.full(len(prof), y), prof[:, 1]]); m.add(fix_out(Mesh(V, np.tile([0., sg, 0], (len(V), 1)), np.array([(0, i, i + 1) for i in range(1, len(V) - 1)]), np.full(len(V) - 2, "Accent", object))))
    for y in (b0 + .10, *np.linspace(b0 + .75, b1 - .7, 4), b1 - .10):   # pressed ribs round the body
        q = prof * [1.022, 1.] + [0, 0]; q[:, 1] = 2.1 + (q[:, 1] - 2.1) * 1.018; m.add(tube(np.column_stack([q[:, 0], np.full(len(q), y), q[:, 1]]), .036, "Accent", 6, e=4.))
    boxes(m, [((s * (X + .012), (b0 + b1) / 2, z), (.022, (b1 - b0) / 2, .045), "Accent", .008) for s in (1, -1) for z in (1.06, 1.62)])
    out = np.array([(-1.30, 3.26), (-1.80, 3.26), (-2.42, 2.62), (-2.60, 2.18), (-2.72, 1.42), (-2.62, 1.05), (-2.05, .72), (-1.30, .82)])
    for s in (1, -1):
        m.add(prism(out, s * (X - .10), s * X, "Accent")); m.add(tube(np.column_stack([np.full(8, s * (X + .01)), out]), .030, "Accent", 6, e=4.))
        m.add(tube([(s * (X + .05), -1.05, 2.95), (s * (X + .05), -1.85, 2.10)], .045, "Trim", 10), tube([(s * (X + .05), -1.75, 2.21), (s * (X + .05), -2.25, 1.62)], .025, "Chrome", 8), blob((s * (X + .05), -1.05, 2.95), (.05, .07, .07), "Trim", 3, (6, 12)), blob((s * (X + .05), -2.25, 1.62), (.05, .06, .06), "Trim", 3, (6, 12)))
        boxes(m, [((s * .98, y0 + .02, .60), (.19, .19, .02), "Alu", .006), ((s * 1.12, y0 + .14, .70), (.02, .04, .12), "Trim", .006)]); m.add(tube([(s * (X - .03), -2.60, 1.35), (s * (X + .05), -2.76, 1.45), (s * (X + .05), -2.72, 2.05), (s * (X - .03), -2.56, 2.15)], .016, "Tape", 7, k=14))
    w = X - .10; m.add(prism([(-1.30, 3.24), (-1.80, 3.24), (-2.42, 2.60), (-2.52, 2.36), (-1.60, 2.30), (-1.30, 2.6)], -w, w, "Accent"), prism([(-2.70, 1.42), (-2.60, 1.06), (-2.05, .74), (-2.03, .80), (-2.52, 1.12), (-2.60, 1.42)], -w, w, "Accent"))
    for a, q in (((-1.62, 2.34), (-1.42, 1.5)), ((-1.42, 1.5), (-1.62, .96)), ((-1.62, .96), (-2.06, .80)), ((-2.06, .80), (-2.50, 1.13))):       # the bowl, worn bright
        a, q = np.array(a), np.array(q); d = q - a; nn = np.array([d[1], -d[0]]); nn = nn / np.linalg.norm(nn); nn = nn if nn @ (np.array([-2.1, 1.7]) - (a + q) / 2) > 0 else -nn; V = np.array([[-w, *a], [w, *a], [w, *q], [-w, *q]]); m.add(fix_out(Mesh(V, np.tile([0, *nn], (4, 1)), np.array([[0, 1, 2], [0, 2, 3]]), np.full(2, "Steel", object))))
    boxes(m, [((0, -1.86, 2.18), (w - .02, .05, .32), "Steel", .02), ((0, -2.70, 1.43), (w, .035, .035), "Alu", .01)])
    r = np.random.default_rng(8)
    for i in range(11):                                           # bags in the bowl
        m.add(blob((r.uniform(-.85, .85), r.uniform(-2.35, -1.75), 1.02 + r.uniform(0, .16)), (r.uniform(.17, .27), r.uniform(.15, .22), r.uniform(.13, .2)), ("Rubber", "Trim", "Rubber", "Cargo", "TrimGloss")[i % 5], 2.2, (8, 12), R=rot("z", r.uniform(0, 3))))
    tl._chassis(m, y0 + .9, y1 - .8, 2.3); lime = INK.index("lime"); red = INK.index("red")
    for s in (1, -1):
        f = "R" if s > 0 else "L"; t = "R" if s > 0 else "L"; k.word("MANGROVE WASTE", .46, (s * (X + .003), (b0 + b1) / 2, 2.36), f, "white"); k.word("KEEP IT CLEAN", .22, (s * (X + .003), (b0 + b1) / 2, 1.88), f, "gold"); k.side_word(sh, UNITS[0], .15, y1 - 1.16, 1.06, "green", sides=(s,), lift=.005)
        for i, mat in enumerate(("Tail", "Brake", "Turn" + t)):
            m.add(blob((s * (X - .30 - .15 * i), -2.495, 2.50), (.055, .016, .042), mat, 3, (6, 14)))
        k.lens((s * .62, -2.12, 3.02), (.20, .05, .09), 0 if s < 0 else 1, "amber"); k.flat((s * .60, -2.66, 1.26), "back", .95, .16, Marks.CHEVRON, red, lime)
    m.add(tl._slab(.15, .08, .004, "Plate").moved((-.45, -2.40, .92), rot("z", np.pi)), box((0, -2.40, .86), (1.1, .03, .08), "Trim", .01)); bar(m, k, y1 - 1.1, 2.66, .60, d=.18, left="amber", right="amber", n=2, white=False)
    sh.s.update(L=y1 - y0 + .05, H=3.4, W=2.32, y0=y0, twin=(True, False)); return sh


# ---- street sweeper -------------------------------------------------------------------------------
def street_sweeper(lod=0):
    """Vacuum sweeper: sloped hopper, broom at each kerb, suction mouth, hose on the back."""
    WB = 3.3; y1, y0 = WB + 1.32, -1.70; W = 2.24; X = W / 2; sh = tl._cab(lod, y1, WB=WB); m = sh.mesh; k = sh.marks = Marks(); b1 = y1 - 2.05
    m.add(prism([(b1, 1.0), (b1, 2.70), (-.55, 2.78), (-1.55, 2.45), (-1.62, 1.12), (-1.30, 1.0)], -X, X, "Paint")); boxes(m, [((s * (X + .008), .35, z), (.014, 1.75, .035), "Accent", .006) for s in (1, -1) for z in (1.14, 2.30)]); boxes(m, [((s * (X + .008), y, 1.72), (.014, .03, .58), "Paint", .006) for s in (1, -1) for y in (-1.2, -.35, .5, 1.35, 2.2)])
    boxes(m, [((0, -1.62, 1.78), (.98, .03, .56), "Paint", .02), ((0, -.2, 2.80), (.55, .55, .05), "Trim", .02)]); boxes(m, [((x, -1.655, 1.78), (.03, .02, .50), "Alu", .006) for x in (-.72, .72)])
    m.add(tube([(.55, -1.60, 2.36), (.55, -1.88, 2.45), (.55, -1.95, 2.10), (.55, -1.86, 1.25), (.55, -1.60, 1.02)], .10, "Rubber", 14, k=30))
    for s in (1, -1):                                             # brooms: steel plate, splayed bristles, arm and motor
        c = np.array([s * 1.02, 1.62, 0.]); n = 60; a = np.linspace(0, 2 * np.pi, n, endpoint=False); wob = 1 + .06 * np.sin(a * 23) * np.cos(a * 7)
        q = np.stack([np.stack([r * wob ** p * np.cos(a), r * wob ** p * np.sin(a), np.full(n, z)], 1) for r, z, p in ((.20, .25, 0), (.27, .20, 0), (.42, .012, 1), (.36, .010, 1), (.20, .20, 0))]); g = grid(q, "Wood", closed_v=True); g.N = unit(g.V * [1, 1, 0] + [0, 0, .35]); m.add(fix_out(g).moved(c))
        m.add(blob(c + [0, 0, .26], (.24, .24, .022), "Steel", 2.4, (6, 26)), blob(c + [0, 0, .36], (.08, .08, .10), "Trim", 3, (8, 14)), tube([c + [0, 0, .44], c + [-s * .15, .25, .62], c + [-s * .45, .45, .74]], .035, "Accent", 8, k=10))
        k.flat((s * (X + .004), .92, 1.30), "R" if s > 0 else "L", 2.3, .16, Marks.CHEVRON, INK.index("orange"), INK.index("white")); k.word("CITY STREETS", .30, (s * (X + .004), .92, 1.88), "R" if s > 0 else "L", "blue"); k.side_word(sh, UNITS[0], .15, y1 - 1.16, 1.06, "blue", sides=(s,), lift=.005)
        k.flat((s * .50, -1.654, 1.36), "back", .92, .24, Marks.CHEVRON, INK.index("orange"), INK.index("white")); k.lens((s * .84, -1.58, 2.56), (.20, .05, .08), 0 if s < 0 else 1, "amber")
        boxes(m, [((s * .84, -1.545, 2.55), (.12, .04, .06), "Trim", .01)])
    boxes(m, [((0, 1.62, .22), (.62, .22, .14), "Trim", .03), ((0, 1.62, .08), (.72, .26, .05), "Rubber", .02), ((-.72, 2.05, .78), (.22, .35, .22), "Alu", .05), ((.75, 2.05, .78), (.20, .35, .22), "Trim", .05)])
    tl._chassis(m, y0 + .2, y1 - .8, 2.2, tanks=False); sh.y0 = y0; tl._tail_bar(sh, y0 + .02, .84, 2.2); m.add(tl._slab(.15, .08, .004, "Plate").moved((0, y0 + .03, .66), rot("z", np.pi)), box((0, y0 + .06, .66), (.2, .02, .10), "Trim", .01)); bar(m, k, y1 - 1.1, 2.66, .90, d=.18, left="amber", right="amber", n=2, white=False)
    sh.s.update(L=y1 - y0 + .25, H=2.85, W=2.30, y0=y0, twin=(True, False)); return sh


# ---- road crew ------------------------------------------------------------------------------------
def drum(m, k, x, y, z=0., lamp=False, group=4):
    """Orange plastic drum with two white reflecting bands and a rubber foot; about 0.95 m."""
    m.add(ip._turn([(.285, .03), (.285, .10), (.262, .12), (.262, .33), (.250, .34), (.250, .56), (.236, .57), (.236, .80), (.222, .81), (.222, .90), (.18, .93), (0., .93)], "Paint", 24).moved((x, y, z)), blob((x, y, z + .025), (.34, .34, .028), "Rubber", 3, (6, 24)), box((x, y, z + .955), (.09, .016, .03), "Paint", .01))
    a = np.linspace(0, 2 * np.pi, 19)
    for r, z0, z1 in ((.2645, .14, .315), (.2525, .36, .545), (.2385, .60, .78)):
        n = np.stack([np.cos(a), np.sin(a), 0 * a], 1); P = np.stack([n * r + [x, y, z + q] for q in (z0, z1)], 1); k.put(P, np.stack([n, n], 1), np.zeros((19, 2, 2)), Marks.PLAIN, INK.index("white"))
    if lamp:
        k.lens((x, y, z + 1.04), (.17, .07, .15), group, "amber")


def cone(m, k, x, y, z=0., stack=1):
    q = ip.cone(); q.M[q.M == "Cone"] = "Paint"; q.M[q.M == "Sleeve"] = "Paint"; m.add(q.moved((x, y, z))); a = np.linspace(0, 2 * np.pi, 15); n = np.stack([np.cos(a), np.sin(a), 0 * a + .24], 1)
    for (r0, z0), (r1, z1) in (((.123, .30), (.094, .44)), ((.076, .52), (.055, .62))):
        P = np.stack([np.stack([x + r * np.cos(a), y + r * np.sin(a), np.full(15, z + q_)], 1) for r, q_ in ((r0, z0), (r1, z1))], 1); k.put(P, np.stack([n, n], 1), np.zeros((15, 2, 2)), Marks.PLAIN, INK.index("white"))
    for i in range(1, stack):
        q = _ring(.150 - .0, .085, z + i * .10, x, y); m.add(q)


def _ring(r0, r1, z, x, y):
    return ip._turn([(r0, .10), (r1, .32), (.05, .55), (.012, .75), (0, .75)], "Paint", 24).moved((x, y, z))


def arrow_board(m, k, y, z, w=2.2, h=1.12, post=True):
    """Board with 15 cup lamps that point left, towards the free lane."""
    boxes(m, [((0, y, z), (w / 2, .035, h / 2), "Trim", .02), ((0, y - .03, z + h / 2 - .02), (w / 2, .02, .02), "Alu", .006), ((0, y - .03, z - h / 2 + .02), (w / 2, .02, .02), "Alu", .006)])
    pts = [(x, 0.) for x in np.linspace(-.92, .92, 9)] + [(-.92 + d, s * d) for d in (.19, .38) for s in (1, -1)]
    for x, dz in pts:
        k.lens((x, y - .047, z + dz), (.105, .022, .105), 8 + int(round((.92 - x) / .23)), "amber", cup=True); m.add(blob((x, y - .045, z + dz + .055), (.075, .035, .012), "Trim", 3, (5, 10)))


def works_truck(lod=0):
    """Road crew's drop-side truck with an arrow board over the tail, drums, cones and signs on the bed."""
    sh = ip.flatbed(lod); m = sh.mesh; k = sh.marks = Marks(); y1, y0 = sh.y1, sh.s["y0"]; m.M[m.M == "Bed"] = "Steel"; bar(m, k, y1 - 1.1, 2.665, 1.10, left="amber", right="amber", n=3, white=False)
    boxes(m, [((s * .85, y0 + .30, 1.75), (.035, .035, .62), "Alu", .008) for s in (1, -1)]); arrow_board(m, k, y0 + .26, 2.75)
    for i, (x, y) in enumerate(((-.70, .1), (-.05, .15), (.62, .05), (-.72, .8), (-.05, .85))):
        drum(m, k, x, y, 1.15)
    for x, y in ((.65, .80), (.68, 1.35), (.25, 1.42)):
        cone(m, k, x, y, 1.15, 5)
    boxes(m, [((-.55, 2.1, 1.42), (.42, .55, .26), "Tape", .04), ((-.55, 2.1, 1.70), (.36, .48, .03), "Trim", .02), ((.55, 2.2, 1.30), (.35, .60, .14), "Wood", .01)]); m.add(tube([(-.2, 1.6, 1.68), (-.2, 1.2, 1.95)], .02, "Trim", 6))
    for s in (1, -1):
        f = "R" if s > 0 else "L"; k.side_word(sh, "ROAD CREW", .16, y1 - 1.14, 1.07, "black", sides=(s,), lift=.005); k.flat((s * 1.152, .6, 1.27), f, 3.0, .10, Marks.CHEVRON, INK.index("orange"), INK.index("white"))
        k.flat((s * .56, y0 - .006, 1.27), "back", 1.08, .19, Marks.CHEVRON, INK.index("red"), INK.index("lime"))
    sh.s.update(W=2.30, H=3.35); return sh


def sign(m, k, x, y, words, z=1.45, r=.62):
    """Orange diamond on a folding stand."""
    q = Mesh(); d = r; V = np.array([[0, -d, 0], [d, 0, 0], [0, d, 0], [-d, 0, 0]], float) * [1, 1, 1]
    for yy, sg, mat in ((-.004, -1, "Paint"), (.004, 1, "Alu")):
        P = np.array([[a, yy, b] for a, b in ((0, -d), (d, 0), (0, d), (-d, 0))]); q.add(fix_out(Mesh(P, np.tile([0., sg, 0], (4, 1)), np.array([[0, 1, 2], [0, 2, 3]]), np.full(2, mat, object))))
    m.add(q.moved((x, y, z)), tube([(x, y + .03, .30), (x, y + .03, z + .3)], .018, "Alu", 6), *[tube([(x, y + .03, .34), (x + a, y + .03 + b, .02)], .016, "Alu", 6) for a, b in ((.55, .30), (-.55, .30), (.55, -.30), (-.55, -.30))])
    U, V_ = np.meshgrid([-.5, .5], [-.5, .5], indexing="ij"); e = d * .97; P = np.stack([x + (U - V_) * e, np.full((2, 2), y - .010), z + (U + V_) * e], -1); k.put(P, np.tile([0., -1, 0], (2, 2, 1)), np.zeros((2, 2, 2)), Marks.PLAIN, INK.index("orange"))
    for i, w in enumerate(words):
        k.word(w, .27, (x, y - .016, z + .22 - i * .22), "back", "black")


def works_site(lod=0):
    """Kerbside road works, 21 m: sign, board on a trailer, drums along the lane, barrier, open trench with a steel plate, rubble, generator. Traffic comes from behind; the lane is on the left."""
    class Bare:
        pass
    sh = Bare(); m = sh.mesh = Mesh(); k = sh.marks = Marks(); sh.lod = 0; WB = 9.6
    arrow_board(m, k, .05, 2.35); boxes(m, [((s * .60, .10, 1.10), (.035, .035, .75), "Alu", .008) for s in (1, -1)] + [((0, .45, .58), (.55, .75, .06), "Accent", .015), ((0, .75, .86), (.42, .34, .24), "Accent", .04), ((0, .10, .55), (.80, .05, .05), "Trim", .01), ((0, 1.75, .56), (.04, .60, .04), "Trim", .01), ((0, .25, 1.70), (.50, .30, .02), "GlassDark", .01)])
    m.add(tube([(0, 2.25, .56), (0, 2.25, .05)], .03, "Alu", 7))
    sign(m, k, .10, -5.6, ("ROAD", "WORK", "AHEAD"))
    for i, y in enumerate(np.linspace(-3.4, 13.2, 9)):
        drum(m, k, -.98 + max(0., (-1.2 - y) * .36), y + (.09 if i % 3 else -.12), 0., lamp=i in (0, 1, 2, 5, 8), group=SPIN + (i % 2) * 2)
    for y in (2.9, 7.6):                                          # barrier across the works, striped boards
        for z in (.55, .95):
            m.add(box((.12, y, z), (.92, .018, .10), "Accent", .006)); k.flat((.12, y - .021, z), "back", 1.80, .185, Marks.CHEVRON, INK.index("orange"), INK.index("white"))
        boxes(m, [((x, y + .03, .55), (.022, .022, .54), "Alu", .006) for x in (-.70, .94)] + [((x, y + .02, .03), (.03, .36, .03), "Trim", .01) for x in (-.70, .94)]); k.lens((-.70, y, 1.16), (.17, .07, .15), SPIN, "amber"); k.lens((.94, y, 1.16), (.17, .07, .15), SPIN + 2, "amber")
    boxes(m, [((.10, 5.2, .012), (.95, 1.95, .014), "Under", .004), ((.10, 4.35, .036), (.88, .80, .013), "Steel", .006), ((-.80, 6.3, .10), (.05, .70, .09), "Wood", .01)]); r = np.random.default_rng(5)
    for i in range(46):                                           # broken asphalt and earth beside the hole
        a, d = r.uniform(0, 6.28), r.random() ** .6; s = r.uniform(.05, .15) * (1.25 - d * .6); m.add(blob((.45 + .50 * d * np.cos(a), 6.55 + .55 * d * np.sin(a), .34 * (1 - d) + s * .4), (s, s * r.uniform(.6, 1), s * r.uniform(.4, .8)), ("Canvas", "Dash", "Canvas", "Trim")[i % 4], 3.2, (5, 7), R=rot("z", a) @ rot("x", r.uniform(-.5, .5))))
    boxes(m, [((.05, WB, .88), (.62, .95, .42), "Paint", .10), ((.05, WB, .40), (.55, 1.05, .05), "Trim", .01), ((.05, WB - .955, .88), (.40, .012, .26), "Mesh", .004), ((.05, WB + 1.45, .42), (.035, .50, .035), "Trim", .01)]); boxes(m, [((.05, WB - .97, z), (.40, .010, .012), "Trim", .004) for z in np.linspace(.68, 1.08, 7)]); m.add(tube([(-.3, WB + .4, 1.28), (-.3, WB + .4, 1.50), (-.3, WB + .55, 1.56)], .03, "Chrome2", 8, k=10))
    boxes(m, [((.35, 11.9, .22), (.55, .42, .20), "Cargo", .03), ((.35, 11.9, .52), (.50, .38, .08), "Canvas", .05)]); cone(m, k, .85, 13.0); cone(m, k, .2, 13.5)
    sh.s = dict(L=20.5, W=2.30, H=2.92, WB=WB, R=.33, tw=.20, y1=14.0, y0=-6.4, wheel_x=((.68, -.58), (.78, -.78)), make_wheel=lambda front: wheel(R=.33, w=.20, rim=.20, style="steel", lod=0, disc=False, col="Steel", fine=False)); return sh


# ---- register, make, save -------------------------------------------------------------------------
LARGE = dict(ambulance=ambulance, fire_engine=fire_engine, tow_truck=tow_truck, bin_lorry=bin_lorry, street_sweeper=street_sweeper, works_truck=works_truck, works_site=works_site)
KEPT = {}


def _car(base, suv, **k):
    q = {**tc.SHEETS[base], "livery": lambda sh: (setattr(sh, "marks", Marks()), _patrol(sh, suv), KEPT.__setitem__("police" if suv else "police_car", sh)) and None, **k}
    for n in ("fin", "rails", "pano"):
        q.pop(n, None)
    return q


KINDS = ("police", "police_car", *LARGE)


def register():
    if AT:
        return
    AT.update(sheet()[1]); tc.SHEETS["police"] = _car("suv", True, chrome=False); tc.SHEETS["police_car"] = _car("sedan", False, chrome=False)
    for k in ("police", "police_car"):
        tr.STYLES[k] = ("steel",); tr.RIMS[k] = .66

    def keep(n, f):
        def g(lod=0):
            KEPT[n] = f(lod); return KEPT[n]
        return g
    tl.LARGE.update({n: keep(n, f) for n, f in LARGE.items()})


def make(kind):
    import vehicles as V
    register(); t = time.time(); f = os.path.join(V.OUT, kind)
    out = V.make(kind); sh = KEPT[kind]; wb = json.load(open(f + ".json"))["WB"]; n = sh.marks.save(f + "_marks.glb", np.array([0, -wb / 2, 0])); return kind, out[1], n, round(time.time() - t)


def main(kinds):
    import cv2, vehicles as V
    os.makedirs(V.OUT, exist_ok=True); h = hashlib.sha256()
    for q in sorted(glob.glob(os.path.join(ROOT, "World", "traffic*.py"))) + [os.path.join(ROOT, "World", "incidents_props.py")] + [os.path.join(HERE, x) for x in ("fleet.py", "vehicles.py", "mesh.py", "cull.py", "ao.py", "pack.py")]:
        h.update(open(q, "rb").read())
    key = h.hexdigest()[:16]; sf = os.path.join(V.OUT, "fleet_stamp.json"); stamp = json.load(open(sf)) if os.path.exists(sf) else {}; cv2.imwrite(os.path.join(V.OUT, "fleet.png"), (sheet()[0] * 255 + .5).astype(np.uint8)); j = os.path.join(V.OUT, "traffic.json")
    if not os.path.exists(j):                                    # this script alone, for tests: the table of looks that vehicles.py writes
        import traffic_text
        json.dump(dict(materials=[dict(name=n, **v) for n, v in V.palette().items()], channels=V.CH, reach=V.REACH), open(j, "w")); cv2.imwrite(os.path.join(V.OUT, "text.png"), (np.clip(traffic_text.atlas()[::-1], 0, 1) * 255).astype(np.uint8))
    todo = [k for k in kinds or KINDS if stamp.get(k) != key or not os.path.exists(os.path.join(V.OUT, k + "_marks.glb"))]; print("fleet:", len(todo), "to make", flush=True)
    with ProcessPoolExecutor(int(os.environ.get("P992_JOBS", 2))) as ex:
        for k, tris, n, dt in ex.map(make, todo):
            stamp[k] = key; json.dump(stamp, open(sf, "w")); print(f"{k}: {tris} triangles, marks {n}, {dt} s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
