"""Rare cars of the beach that grow out of the sheets of World/traffic_cars.py and more.py: a stretched saloon and a lifted off-roader. The open cars, the wedge and the gt are drawn in World/supercars_modern.py.
RARE[kind] = (sheet, move, dress): the car is built from its sheet, then every point is moved (longer, higher), then dressed with what only this kind has. Panel gaps are moved the same way back.
Own designs without a marque."""
import copy
import numpy as np
import traffic as tr, traffic_cars as tc, traffic_large as tl, more, traffic_geo as tg
from traffic_geo import tube, blob, rot
from traffic_parts import wheel

OPEN = ("cruiser", "tourer")                                     # no roof: people and seats are seen from above, so they keep their points and stay at the farthest level


KINDS = ("wedge", "gt", "tourer", "cruiser", "trail", "limo")       # one car in thirty: a finer budget costs next to nothing, and tyres keep their round shape


class Move:
    """Body lengthened by `long` between y = a and b, everything above `z0` raised by `up`, all scaled by k (across, along, up)."""

    def __init__(self, k=(1., 1., 1.), a=0., b=0., long=0., up=0.):
        self.k, self.a, self.b, self.long, self.up = np.array(k), a, b, long, up

    def __call__(self, P):
        P = np.array(P, float); y = P[..., 1]
        if self.long:
            P[..., 1] = y + self.long * np.clip((y - self.a) / (self.b - self.a), 0, 1)
        return P * self.k + [0, 0, self.up]

    def back(self, P):
        P = (np.asarray(P, float) - [0, 0, self.up]) / self.k; y = P[..., 1].copy()
        if self.long:
            w = self.b - self.a; P[..., 1] = np.where(y < self.a, y, np.where(y > self.b + self.long, y - self.long, self.a + (y - self.a) * w / (w + self.long)))
        return P


def built(kind):
    """The finished Skin. Gaps asked for by lines.hooked see the points where they were before the move."""
    sheet, mv, dress = RARE[kind]; own = tg.Mesh.groove; cut = own.__name__ == "groove"
    if not cut:
        tg.Mesh.groove = lambda self, field, *a, **k: own(self, lambda P: field(mv.back(P)) * mv.k[2], *a, **k)
    try:
        sh = tc.car({**sheet, "lhd": True, "cabin_kw": {**sheet.get("cabin_kw", {}), "guest": True}}, 0)
    finally:
        tg.Mesh.groove = own
    m, s = sh.mesh, sh.s; m.V = mv(m.V); n = m.N / mv.k; m.N = n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]; WB = float(mv([0, s["WB"], 0])[1]); y0, y1 = (float(mv([0, s[q], 0])[1]) for q in ("y0", "y1"))
    s = dict(s, RW=TYRE[kind]["R"], WB=WB, y0=y0, y1=y1, L=y1 - y0, W=s["W"] * mv.k[0], H=s["H"] * mv.k[2] + mv.up, R=s["R"] * mv.k[2]); dress(m, s); sh.s = s; return sh


# ---- stretched saloon -------------------------------------------------------------------------------
LIMO_AT, LIMO_LONG = (.44, .50), 2.75


def _limo(m, s):
    """Dark glass behind the driver, broad posts, bright strip along the sill, aerials on the lid."""
    a = LIMO_AT[0] * 1.09; b = a + LIMO_LONG * 1.09
    side = lambda P: np.where(np.abs(P[:, 0]) < .55, .3, -1.)
    m.M[(m.M == "Glass") & (m.centres()[:, 1] < b + .02)] = "GlassTint"
    for y, w in ((a - .02, .050), (a + 1.06, .035), (b - .92, .035), (b - .02, .055)):
        m.paint(lambda P: np.maximum(side(P), np.abs(P[:, 1] - y) - w), "TrimGloss", only=("GlassTint", "Glass"))
    m.paint(lambda P: np.maximum(side(P), np.maximum(np.abs(P[:, 2] - .335) - .016, np.abs(P[:, 1] - s["WB"] / 2) - (s["WB"] / 2 - .43))), "Chrome", only=("Paint", "Trim"))
    y = -.80; z = float(m.V[(np.abs(m.V[:, 1] - y) < .06) & (np.abs(m.V[:, 0]) < .1)][:, 2].max()); m.add(blob((0, y, z + .010), (.030, .034, .014), "Trim", 3, (8, 14)))          # foot and wing of the aerial
    for q in (1, -1):
        m.add(tube([(q * .012, y, z + .02), (q * .10, y - .02, z + .055), (q * .19, y - .03, z + .060)], .0045, "Trim", 6))


LIMO = copy.copy(more.OLD)
LIMO.update(chrome=True, mirror_mat="Paint", handle_mat="Chrome", rear_glass="GlassDark", strips=[("Chrome", [(-.70, .470), (0, .472), (.70, .470)], .022, "tail", .008), ("Chrome", [(-.70, .470), (0, .472), (.70, .470)], .022, "nose", .008)],
            grilles=[dict(poly=[(-.6, .555), (.300, .555), (.320, .735), (-.6, .750)], r=[0, .02, .02, 0], bars=(.030, .50, 0), bar_mat="Chrome2", depth=.05, rim=("Chrome", .014)), more.OLD["grilles"][1]], exhaust=((.50, -.50), .255, .028))


# ---- lifted off-roader ------------------------------------------------------------------------------
LIFT = .150


def _trail(m, s):
    """Tall tyres under broad flares, steel bars front and rear, a row of lamps over the screen, axles and springs that show, a dark cloth roof."""
    roof = lambda P: 1.262 * 1.05 + LIFT - P[:, 2] + .02 * np.abs(P[:, 0]); m.paint(roof, "Liner", only=("Paint",))
    y1, y0 = s["y1"], s["y0"]; z = .60
    def bar(pts, r, mat="Trim", n=9, k=0): m.add(tube(pts, r, mat, n, k=k) if k else tube(pts, r, mat, n))
    bar([(-.88, y1 - .20, z + .02), (-.72, y1 + .02, z), (.72, y1 + .02, z), (.88, y1 - .20, z + .02)], .070, k=30, n=12)          # bumper, winch, hoop, hooks
    m.add(blob((0, y1 + .055, z + .055), (.27, .070, .060), "TrimGloss", 5, (10, 20)), blob((0, y1 + .10, z + .01), (.11, .018, .018), "Steel", 4, (6, 10)))
    bar([(-.34, y1 + .03, z + .05), (-.31, y1 + .07, z + .34), (.31, y1 + .07, z + .34), (.34, y1 + .03, z + .05)], .026, k=26)
    for q in (1, -1):
        m.add(blob((q * .20, y1 + .10, z + .235), (.066, .040, .066), "Trim", 2.4, (12, 18)), blob((q * .20, y1 + .134, z + .235), (.056, .012, .056), "Head2", 2.2, (8, 16)))
        bar([(q * .52, y1 + .06, z - .02), (q * .52, y1 + .13, z - .02), (q * .52, y1 + .13, z + .045), (q * .52, y1 + .06, z + .045)], .012, "Tape", 7, k=12)
        bar([(q * .90, .62, .55), (q * 1.00, .74, .52), (q * 1.00, s["WB"] - .74, .52), (q * .90, s["WB"] - .62, .55)], .030, k=22)                       # rock slider
    bar([(-.80, y0 + .01, z + .04), (.80, y0 + .01, z + .04)], .062, n=12)
    zt = float(m.V[:, 2].max()); yt = 1.50 * 1.05
    m.add(blob((0, yt, zt + .055), (.55, .032, .036), "Trim", 7, (10, 24)), blob((0, yt + .026, zt + .055), (.53, .010, .026), "LampBowl", 8, (6, 24)), *[blob((q * .50, yt - .01, zt + .015), (.018, .030, .045), "Trim", 4, (6, 8)) for q in (1, -1)])
    m.add(wheel(R=.43, w=.30, rim=.225, style="five", lod=1, disc=False, col="RimDark").moved((0, 0, 0), rot("z", -np.pi / 2)).moved((.06, y0 - .13, 1.29)), blob((.06, y0 + .02, 1.29), (.14, .06, .14), "Trim", 4, (8, 14)))
    for y in (0., s["WB"]):                                       # solid axles, coils, dampers
        bar([(-.70, y, s["RW"]), (.70, y, s["RW"])], .042, "Under", 10); m.add(blob((.18, y, s["RW"]), (.15, .15, .15), "Under", 2.3, (12, 16)))
        for q in (1, -1):
            t = np.linspace(0, 1, 60); m.add(tube(np.stack([q * .56 + .055 * np.cos(t * 31), y + .055 * np.sin(t * 31), s["RW"] + .04 + t * .30], 1), .010, "Tape", 5)); bar([(q * .64, y - .12, s["RW"]), (q * .58, y - .16, s["RW"] + .38)], .022, "Trim")


TRAIL = copy.copy(tc.FOUR); TRAIL.update(cladding=.085, rear_dark=.78, extra=[])
RARE = dict(limo=(LIMO, Move((1.09, 1.09, 1.05), *LIMO_AT, LIMO_LONG), _limo), trail=(TRAIL, Move((1.03, 1.05, 1.05), up=LIFT), _trail))
TYRE = dict(limo=dict(R=.335, w=.225, rim=.215, style="multi", col="Rim"), trail=dict(R=.470, w=.315, rim=.235, style="five", col="RimDark"))


def source(kind, get):
    """As vehicles.source: get turns a Mesh into arrays."""
    t = TYRE[kind]; RW = t["R"];
    sh = built(kind); s = sh.s; w = get(wheel(R=RW, w=t["w"], rim=t["rim"], style=t["style"], lod=0, col=t["col"])); x = s["W"] / 2 - t["w"] / 2 - (.032 if kind == "limo" else -.030)
    hubs = {a + b: [q * x, s["WB"] if a == "F" else 0., RW - .006] for a in "FR" for b, q in (("L", -1), ("R", 1))}
    return dict(body=get(sh.mesh), wheel_F=w, wheel_R=w), dict(WB=s["WB"], RF=RW, RR=RW, wheels=hubs, L=s["L"], W=s["W"], H=float(sh.mesh.V[:, 2].max()), heads=[.62, s["y1"] - .1, .70 if kind == "limo" else 1.10], group="car")
