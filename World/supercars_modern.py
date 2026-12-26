"""The four modern designs and the fifties cruiser (numpy only), built from feature lines with supercars_body. Original shapes, no marque.
Each function returns (parts, meta) like supercars_designs.classic. `python3 World/supercars_modern.py wedge` prints sizes."""
import os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import supercars_geo as G
import supercars_body as B
import supercars_parts as P
import supercars_trim as T
from supercars_geo import Mesh, Guide, smin, smax, mid, PI
from supercars_body import pl, lines, bump, Solid
from supercars_designs import Builder, rpoly, rrect, sym, ellipse


def poly(pts, view, r=.02, lim=None, n=5):
    """Field > 0 inside an outline drawn in a view: top (|x|, y), front/rear (|x|, z), side (y, z)."""
    pl_ = rpoly(pts, r, n) if r else np.asarray(pts, float)
    a, b = dict(top=(0, 1), front=(0, 2), rear=(0, 2), side=(1, 2))[view]

    def f(V):
        if lim is not None:
            g = lim(V)
        else:
            g = V[:, 2] - .35 if view == "top" else V[:, 1] - 1.6 if view == "front" else .6 - V[:, 1] if view == "rear" else V[:, 0] - .35
        s = np.full(len(V), -.12)
        k = g > -.12
        s[k] = np.minimum(G.sdf_poly(pl_, V[k][:, [a, b]], .12), g[k])
        return s
    return f


class Car(Builder):
    """Builder on a Solid: the half body is cut and painted first, then mirrored."""

    def __init__(self, sp, lod):
        super().__init__(sp, lod)
        self.h = .018 if lod == 0 else .036

    def body(self, solid, extra=()):
        self.solid = self.dist = solid
        sp = self.sp
        self.m = B.mesh(solid, (0, sp["tail"] - .12, .03), (sp["half"] + .10, sp["nose"] + .10, sp["height"] + .08), self.h, self.lod, extra)

    def region(self, f, mat, only=("Paint",), iso=0.):
        self.m.region(lambda V, N: f(V), mat, only=only, iso=iso)

    def line(self, f, w=.0052, depth=.008, where=None, only=("Paint", "Paint2", "Carbon", "TrimGloss")):
        if self.lod == 0:
            self.m.groove(lambda V, N: f(V), w=w, depth=depth, only=only, where=where)

    def pane(self, f, frit=.022, gap=True):
        """Flush glass: outline f > 0, black ceramic edge, thin seal gap round it."""
        self.region(f, "GlassFrit", only=("Paint", "TrimGloss"))
        self.region(f, "Glass", only=("GlassFrit",), iso=frit)
        if gap and self.lod == 0:
            self.m.groove(lambda V, N: f(V), w=.005, depth=.004, only=("Paint", "TrimGloss", "GlassFrit"))

    def patch(self, solid, f, upto, lo, hi, mat="LampLens", h=.008, lift=0.):
        """Piece of the surface as it was before op `upto`, inside f > 0: lamp covers and flush panels."""
        d = lambda Q: solid(Q, upto) - lift
        m = B.nets(d, lo, hi, h if self.lod == 0 else .02, half=False)
        m.drop(lambda V, N: -f(V))
        m.setmat(mat)
        return m.compact()

    def on(self, q, view, upto=None, off=0.):
        """Points of a view outline dropped onto the body (before op upto), moved out by off."""
        q = np.asarray(q, float)
        d = lambda Q: self.solid(Q, upto)
        lo = np.zeros((len(q), 3))
        if view == "top":
            lo[:, :2], lo[:, 2] = q, self.sp["zc"]
            hi = lo + [0, 0, 1.2]
        elif view in ("front", "rear"):
            sp = self.sp                        # start between wheel house and nose or tail
            lo[:, 0], lo[:, 2], lo[:, 1] = q[:, 0], q[:, 1], sp["wb"] + sp["tyre_f"][0] + .04 if view == "front" else -sp["tyre_r"][0] - .04
            hi = lo + [0, 1.3 if view == "front" else -1.2, 0]
        else:
            lo[:, 1:], lo[:, 0] = q, .45
            hi = lo + [.9, 0, 0]
        p = G.bisect(d, lo, hi)
        return p + off * G.grad(d, p)

    def rod(self, q, view, r, mat, upto=None, off=0., flat=1., n=8, closed=False):
        path = self.on(q, view, upto, off)
        self.x.add(G.tube(path, r, mat, n=n if self.lod == 0 else 4, flat=flat, closed=closed).both())
        return path

    def projector(self, p, r, dirn=(0, 1, .0), emit="HeadEmit", housing="TrimGloss"):
        """Lens unit: dark barrel, bright ring and glass lens looking along +Y."""
        m = G.lathe([(-.05, r * 1.30), (.0, r * 1.30), (.0, r * 1.30), (.004, r * 1.22), (-.006, r * 1.04)], housing, 28, "y")
        m.add(G.lathe([(-.006, r * 1.04), (-.004, r * 1.0), (-.004, r * .93)], "Chrome", 28, "y"))
        m.add(G.lathe([(-.004, r * .93), (.35 * r, .72 * r), (.52 * r, .40 * r), (.56 * r, 0.)], emit, 28, "y"))
        self.x.add(m.moved(t=p).both())

    def box(self, c, r, mat, e=8., R=None, both=True, n=(10, 20)):
        m = G.blob(c, r, mat, e=e, n=n if self.lod == 0 else (6, 8), R=R)
        self.x.add(m.both() if both else m)

    def arches(self, gap=.032):
        """Inner wheel-house liners (the openings themselves are cut from the Solid by `arch_cut`)."""
        sp = self.sp
        for yw, xw, (R, w, Rr) in ((sp["wb"], sp["xf"], sp["tyre_f"]), (0., sp["xr"], sp["tyre_r"])):
            Ra, xin = R + gap + .012, xw - w / 2 - .03
            th = np.linspace(-.5, PI + .5, 40 if self.lod == 0 else 14)
            yy, zz = yw + Ra * np.cos(th), R + Ra * np.sin(th)
            rad = np.stack([0 * th, np.cos(th), np.sin(th)], 1)
            A, Bq = np.stack([0 * th + xin, yy, zz], 1), np.stack([0 * th + xw + w * .18, yy, zz], 1)
            m = G.grid(np.stack([A, Bq], 1), "Underbody", N=np.stack([-rad, -rad], 1), orient=False)
            C = np.tile([xin, yw, R], (len(th), 1))
            m.add(G.grid(np.stack([C, A], 1), "Underbody", N=np.tile([1., 0, 0], (len(th), 2, 1)), orient=False))
            self.x.add(m.both())

    def on_house(self, f):
        """Limit a field to the cabin surfaces."""
        i = next(i for i, op in enumerate(self.solid.ops) if op[0] == "add")
        return lambda V: np.minimum(np.where(np.abs(self.house(V)) < .02, f(V), -.05), self.solid.fields(i, V)[0] * -1. if False else -self.solid.pair(i, V)[1] + self.solid.pair(i, V)[0])

    def seats(self, sx, ys, zs, yd, zd, wd, driver="cap"):
        self.cab, self.man = T.cabin(sx, ys, zs, yd, zd, wd, driver, self.lod)

    def fins(self, xs, y0, y1, z0, z1, thick=.0045, rake=.05):
        """Upright diffuser strakes: plates from y0 (rear) to y1 with a raked trailing edge."""
        for x in xs:
            q = np.array([(y0 + rake, z0), (y0, z1), (y1, z1), (y1, z0 - .02)])
            V = np.concatenate([np.column_stack([np.full(4, x + s_ * thick), q]) for s_ in (-1, 1)])
            F = [(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6)] + [t for i in range(4) for t in ((i, (i + 1) % 4, 4 + i), ((i + 1) % 4, 4 + (i + 1) % 4, 4 + i))]
            V = V[np.array(F).ravel()]
            N = np.repeat(G.unit(np.cross(V[1::3] - V[::3], V[2::3] - V[::3])), 3, 0)
            sg = np.sign(((V - V.mean(0)) * N).sum(1).reshape(-1, 3).sum(1))
            m = Mesh(V, N * np.repeat(sg, 3)[:, None], np.arange(len(V)).reshape(-1, 3), np.full(len(F), mid("Carbon"))).fix_winding()
            self.x.add(m.both() if x > 1e-6 else m)

    def blade(self, fas, prof, w, mat="Carbon", n=49):
        """Splitter: profile (dy ahead of the fascia, z) swept across the nose."""
        u = np.linspace(-1, 1, n if self.lod == 0 else 15) * w
        P_ = np.stack([np.stack([u, fas(np.abs(u)) + a, np.full(len(u), b_)], 1) for a, b_ in prof], 1)
        self.x.add(G.grid(P_, mat, closed_v=True).renormal() if self.lod else G.grid(P_, mat, closed_v=True))

    def screen(self, w, y0, bow, rake, h, taper, mat, r):
        """Framed windscreen: half width w and foot at y0, bent back by bow at the pillars, leaning back by rake, h high."""
        n = 33 if self.lod == 0 else 11
        u, v = np.linspace(-1, 1, n)[None], np.linspace(0, 1, 9)[:, None]
        X, Y = u * (w - taper * v), y0 - bow * np.abs(u) ** 2.4 - rake * v
        z0 = self.on(np.stack([np.abs(X[0]), Y[0]], 1), "top")[:, 2] - .008
        W = np.stack([X, Y, z0[None] + (h + float(z0[n // 2]) - z0 - .022 * u[0] ** 2) * v], -1)
        self.x.add(G.grid(W, "Glass", orient=False))
        self.x.add(G.tube(np.concatenate([W[:, 0], W[-1], W[::-1, -1]]), r, mat, n=10), G.tube(W[0], r * .8, "TrimBlack", n=6))
        if self.lod == 0:                       # inner mirror and its foot
            p = W[-1, n // 2] + [0, -.045, -.055]
            self.x.add(G.blob(p, (.105, .014, .030), "TrimBlack", e=3., n=(10, 18)), G.tube([p, W[-1, n // 2]], .006, "TrimBlack", n=6))

    def finish(self, rim="twin5", rim_mat="RimDark", dish=(.035, .06), wing=None, wheels=None):
        sp = self.sp
        parts = {"body": self.m.both().add(self.x).compact(), "cabin": self.cab, "driver": self.man}
        for t, (R, w, Rr), ds, ang in (("f", sp["tyre_f"], dish[0], PI - .25), ("r", sp["tyre_r"], dish[1], .25)):
            parts["wheel_" + t], parts["caliper_" + t], parts["flat_" + t], parts["rim_" + t] = wheels(R, w, Rr, self.lod) if wheels else T.wheelset(R, w, Rr, rim, rim_mat, self.lod, ds, ang)
        if wing is not None:
            parts["wing"] = wing
        zf, zr = sp["tyre_f"][0] - .004, sp["tyre_r"][0] - .004
        V = parts["body"].V
        self.meta.update(hubs=dict(FL=[-sp["xf"], sp["wb"], zf], FR=[sp["xf"], sp["wb"], zf], RL=[-sp["xr"], 0., zr], RR=[sp["xr"], 0., zr]),
                         radius=[sp["tyre_f"][0], sp["tyre_r"][0]], sidewall=[sp["tyre_f"][0] - sp["tyre_f"][2], sp["tyre_r"][0] - sp["tyre_r"][2]], wb=sp["wb"], half=sp["half"],
                         size=[float(np.ptp(V[:, 1])), float(2 * np.abs(V[:, 0]).max()), float(V[:, 2].max())], nose=float(V[:, 1].max()), tail=float(V[:, 1].min()),
                         tris={k: int(len(v.F)) for k, v in parts.items()})
        return parts, self.meta


def arch_cut(sp, gap=.032):
    """Field of both wheel openings (negative outside)."""
    A = [(yw, xw - w / 2 - .025, R) for yw, xw, (R, w, Rr) in ((sp["wb"], sp["xf"], sp["tyre_f"]), (0., sp["xr"], sp["tyre_r"]))]

    def f(V):
        return np.maximum.reduce([np.minimum(R + gap - np.hypot(V[:, 1] - yw, V[:, 2] - R + .004), V[:, 0] - xin) for yw, xin, R in A])
    return f


def flare(sp, V, amp=.012, gap=.032, w=.055):
    """Narrow raised lip round the wheel openings (added to the half width)."""
    o = 0.
    for yw, (R, _, _) in ((sp["wb"], sp["tyre_f"]), (0., sp["tyre_r"])):
        rr = np.hypot(V[:, 1] - yw, V[:, 2] - R) - (R + gap)
        o = o + amp * np.exp(-(np.maximum(rr, 0) / w) ** 2) * (V[:, 2] > .12)
    return o


# =============================================================================================================
def wedge(lod):
    """Mid-engine wedge: one straight line from nose to cowl, cab forward, hard shoulder line that opens into the side
    intake ahead of the rear wheel, louvred engine cover, cut-off tail with a deep black panel."""
    sp = dict(name="wedge", wb=2.62, nose=3.66, tail=-.90, half=1.0, height=1.17, xf=.843, xr=.832, tyre_f=(.345, .245, .267),
              tyre_r=(.362, .315, .267), zc=.42, zfloor=.10)
    c = Car(sp, lod)
    # side section: sill bottom, rocker edge, waist, shoulder line, shoulder top
    zs = [.10, Guide([(-.9, .30), (0, .30), (.6, .27), (1.6, .235), (2.3, .22), (3.0, .22), (3.66, .22)]),
          Guide([(-.9, .46), (.3, .47), (1.2, .45), (2.1, .42), (3.0, .38), (3.66, .33)]),
          Guide([(-.9, .765), (0, .755), (.6, .735), (1.4, .690), (2.1, .645), (2.62, .605), (3.2, .53), (3.66, .455)]), 1.10]
    x3 = Guide([(-.9, .945), (-.5, .985), (0, .997), (.5, .990), (1.0, .955), (1.7, .930), (2.2, .950), (2.62, .972), (3.05, .962), (3.4, .93), (3.66, .89)])
    x2 = Guide([(-.9, .915), (-.45, .975), (0, .990), (.45, .975), (.9, .905), (1.4, .872), (1.9, .880), (2.25, .930), (2.62, .966), (3.05, .955), (3.4, .915), (3.66, .87)])
    x1 = Guide([(-.9, .90), (-.4, .965), (0, .985), (.45, .975), (.9, .950), (1.5, .930), (2.0, .925), (2.3, .945), (2.62, .962), (3.05, .950), (3.4, .905), (3.66, .86)])
    xs = [lambda y: x1(y) - .035, x1, x2, x3, lambda y: x3(y) - .30]
    # top: centre, bonnet edge, valley, wing crest, outer edge
    zt = [Guide([(-.9, .885), (-.4, .915), (.4, .93), (1.4, .88), (2.0, .81), (2.62, .705), (3.2, .585), (3.66, .475)]),
          Guide([(-.9, .88), (-.4, .908), (.4, .92), (1.4, .872), (2.0, .80), (2.62, .692), (3.2, .572), (3.66, .463)]),
          Guide([(-.9, .885), (-.4, .915), (.1, .912), (1.0, .855), (1.6, .825), (2.1, .81), (2.62, .806), (3.2, .610), (3.66, .466)]),
          Guide([(-.9, .875), (-.4, .930), (.05, .935), (.7, .865), (1.5, .790), (2.1, .785), (2.62, .822), (3.2, .605), (3.66, .455)])]
    xt = [0., Guide([(-.9, .46), (1.5, .46), (2.62, .45), (3.66, .36)]), Guide([(-.9, .66), (1.5, .70), (2.62, .70), (3.66, .62)]), 1.02]
    # plan sweep of nose and tail
    sweep = Guide([(-.2, 0), (0, 0), (.3, .02), (.55, .085), (.75, .20), (.88, .36), (.97, .62), (1.1, 1.1)])
    tsw = Guide([(-.2, 0), (0, 0), (.4, .008), (.7, .035), (.88, .10), (.97, .20), (1.1, .45)])
    front = lambda z: pl(z, [.05, .15, .30, .46, .70], [3.50, 3.60, 3.585, 3.665, 3.35], [.01, .006, .010, .006, .02])
    rear = lambda z: pl(z, [.05, .30, .60, .80, .91, 1.1], [-.55, -.80, -.745, -.790, -.842, -.90], [.01, .006, .02, .012, .005, .02])
    Wg = Guide([(-.7, .40), (-.2, .56), (.4, .70), (1.0, .765), (1.6, .775), (2.1, .735), (2.6, .62)])
    roof = lambda y: pl(y, [-.9, -.35, .55, 1.12, 1.52, 2.55], [.80, .905, 1.095, 1.160, 1.115, .715], [.05, .06, .10, .10, .07, .05])

    def side(V):
        w = lines(V[:, 2], V[:, 1], list(zip(zs, xs)), [0, .008, .035, .0045, 0]) + flare(sp, V)
        return (V[:, 0] - w) * .93

    def top(V):
        return (V[:, 2] - lines(V[:, 0], V[:, 1], list(zip(xt, zt)), [0, .012, .03, 0])) * .96

    def nose(V):
        return (V[:, 1] - front(V[:, 2]) + sweep(V[:, 0])) * .85

    def tail(V):
        return (rear(V[:, 2]) + tsw(V[:, 0]) - V[:, 1]) * .92

    def bottom(V):
        return .10 + .03 * G.smoothstep(3.2, 3.7, V[:, 1]) + (.03 + .13 * G.smoothstep(.80, .76, V[:, 0])) * G.smoothstep(-.30, -.90, V[:, 1]) - V[:, 2]

    def house(V):
        x, y, z = V.T
        s = (x - (Wg(y) - .46 * (z - .85) - .10 * (z - .85) ** 2)) * .9
        r = (z - roof(y + .30 * x * x) + .085 * x * x) * .93
        return np.maximum(smax(s, r, .075), .60 - z)
    b = Solid(lambda V: np.maximum(side(V), bottom(V)))
    b.cut(top, .035)
    b.add(house, .016)
    b.cut(nose, .014)
    b.cut(tail, .008)
    b.cut(arch_cut(sp), .006, "Underbody")
    # side intake: a ramp that starts at the door and is deepest at the hard front edge of the rear wing
    intake = poly([(1.42, .470), (.62, .325), (.47, .40), (.50, .60), (.66, .705), (.80, .690)], "side", .03)
    b.pocket(intake, lambda V: .006 + .17 * G.smoothstep(1.42, .60, V[:, 1]), .005, "Paint", "Paint", draft=.05)
    b.pocket(poly([(.72, .40), (.60, .372), (.505, .42), (.535, .59), (.66, .672), (.72, .66)], "side", .02), .05, .004, "TrimBlack", "Grille", draft=.02)
    # nose: two big outer intakes and a thin centre slot
    noseL = poly([(.44, .150), (.765, .160), (.815, .33), (.70, .385), (.52, .31)], "front", .02)
    b.pocket(noseL, .12, .005, "TrimGloss", "Grille", axis=(.45, .9, 0))
    slot = poly(sym([(0, .235), (.33, .235), (.385, .175), (.36, .150), (0, .145)]), "front", .015)
    b.pocket(slot, .08, .005, "TrimGloss", "Grille")
    # lamps: slim blade over the wing
    lampP = [(.545, 3.405), (.72, 3.325), (.868, 3.06), (.872, 2.96), (.80, 3.03), (.66, 3.215)]
    lamp = poly(lampP, "top", .012)
    nl = len(b.ops)
    b.pocket(lamp, .070, .003, "TrimGloss", "TrimGloss", draft=.05, axis=(.30, .55, .78))
    # tail: full-width black panel with mesh, lamp slots sit in it
    panel = poly(sym([(0, .800), (.86, .800), (.915, .745), (.86, .57), (.62, .535), (0, .535)]), "rear", .02)
    nt = len(b.ops)
    b.pocket(panel, .055, .004, "TrimGloss", "Grille", draft=.05, axis=(.12, -1, 0))
    diff = poly(sym([(0, .385), (.62, .385), (.74, .31), (.78, .10), (0, .02)]), "rear", .02, lim=lambda V: .1 - V[:, 1])
    b.pocket(diff, .20, .005, "Carbon", "Underbody", draft=.02)
    # bonnet duct outlets
    duct = poly([(.16, 2.90), (.40, 2.80), (.40, 2.62), (.16, 2.72)], "top", .03)
    b.pocket(duct, lambda V: .004 + .07 * G.smoothstep(2.62, 2.86, V[:, 1]), .004, "TrimGloss", "TrimBlack")
    c.body(b, extra=())
    c.region(lambda V: pl(V[:, 1], [-.9, -.4, .5, 2.2, 3.2, 3.66], [.43, .33, .195, .185, .16, .155], [.02] * 6) - V[:, 2], "Carbon")
    c.house = house
    # cabin: gloss black pillars and roof, flush glass
    c.region(c.on_house(lambda V: V[:, 1] + .30), "TrimGloss")
    dlo = poly([(.50, .885), (2.27, .795), (1.50, 1.085), (1.05, 1.115), (.72, 1.075)], "side", .03)
    c.pane(c.on_house(dlo))
    ws = lambda V: np.minimum.reduce([(roof(V[:, 1] + .30 * V[:, 0] ** 2) - .782) * .9, 1.098 - roof(V[:, 1] + .30 * V[:, 0] ** 2), V[:, 1] - 1.35,
                                      Wg(V[:, 1]) - .46 * (V[:, 2] - .85) - .062 - V[:, 0]])
    c.pane(c.on_house(ws))
    # shut lines
    door = poly([(.83, .20), (1.98, .20), (2.16, .40), (2.30, .80), (2.30, 1.4), (.78, 1.4), (.72, .72)], "side", .05)
    c.line(door, where=lambda V, N: V[:, 2] < .835)
    c.line(poly(sym([(0, 3.36), (.44, 3.33), (.54, 3.12), (.60, 2.66), (.56, 2.44), (0, 2.52)]), "top", .05), where=lambda V, N: V[:, 1] > 2.5)
    c.line(poly(sym([(0, .30), (.46, .26), (.62, -.20), (.60, -.74), (0, -.79)]), "top", .05), only=("Paint", "TrimGloss"), where=lambda V, N: N[:, 2] > .4)
    # louvred engine cover
    if lod == 0:
        for i in range(5):
            y0 = .20 - .135 * i
            w = .40 - .012 * i
            u = np.linspace(-1, 1, 21)
            q = np.stack([np.abs(u) * w, y0 - .05 * (1 - u ** 2) * 0 - .03 * np.abs(u) ** 2], 1)
            z = c.on(q, "top")
            z[:, 0] = u * w
            for off, mat, r in ((.004, "TrimBlack", .040), (.017, "TrimGloss", .034)):
                c.x.add(G.tube(z + [0, .0 if off < .01 else .012, off], r, mat, n=12, flat=.16, up=(0, 0, 1)))
    # lamp internals
    if lod == 0:
        c.x.add(c.patch(b, lamp, nl, (.50, 2.85, .5), (.95, 3.45, .85)).both())
        for x, y, r in ((.700, 3.235, .026), (.785, 3.105, .024)):
            c.projector(c.on([(x, y)], "top", nl, -.034)[0] + [0, .0, .004], r)
        c.rod(G.bspline([(.575, 3.375), (.700, 3.318), (.79, 3.18), (.848, 3.06), (.860, 3.0)], 30), "top", .0042, "DRLEmit", nl, -.007)
        c.meta["heads"] = [.74, 3.2, .62]
    else:
        c.region(lamp, "TrimGloss")
        c.region(lamp, "DRLEmit", only=("TrimGloss",), iso=.012)
    # tail lamps: thin light pipes with a hooked end, over a dark glass strip
    zl = .765
    hook = G.bspline([(.30, zl), (.55, zl), (.80, zl), (.872, zl - .012), (.862, zl - .055), (.80, zl - .078), (.66, zl - .080)], 44)
    c.rod(hook, "rear", .0085, "TailLens", nt, -.006, n=8)
    c.rod(np.stack([np.linspace(0, .285, 9), np.full(9, zl)], 1), "rear", .0045, "TailLens", nt, -.008, n=6)
    c.rod(np.stack([np.linspace(.66, .82, 9), np.full(9, zl - .036)], 1), "rear", .0075, "TurnLens", nt, -.012, n=8)
    c.rod(np.stack([np.linspace(0, .10, 5), np.full(5, .855)], 1), "rear", .005, "BrakeEmit", None, .001, n=6)
    # mesh and vanes in the openings
    c.rod(np.stack([np.linspace(.455, .80, 9), np.full(9, .262)], 1), "front", .020, "Carbon", 4, -.03, flat=.22, n=10)
    c.arches()
    c.plate(.455)
    c.exhausts([(-.115, .575), (.115, .575)], .052, out=.03)
    c.fins((0., .19, .38, .56), -.80, -.50, .165, .375)
    c.blade(lambda x: 3.60 - sweep(x), [(-.16, .098), (.030, .098), (.034, .104), (.030, .110), (-.16, .112)], .90)
    c.seats(.36, 1.06, .27, 2.04, .74, .60, "cap")
    c.x.add(T.mirror((.985, 1.98, .900), (.845, 2.10, .805), lod=lod))
    return c.finish(rim="twin5", rim_mat="RimDark")


def hyper(lod):
    """Hypercar: teardrop cabin that runs out into a spine, wings that stand apart from it, doors tucked in so deep
    that air runs past the cabin into the side ducts, open mesh tail under a single light line, active wing."""
    sp = dict(name="hyper", wb=2.70, nose=3.78, tail=-.98, half=1.03, height=1.13, xf=.868, xr=.848, tyre_f=(.348, .255, .267),
              tyre_r=(.366, .335, .274), zc=.36, zfloor=.09)
    c = Car(sp, lod)
    c.h *= 1.12
    zs = [.085, Guide([(-1., .30), (0, .28), (.6, .22), (1.6, .190), (2.3, .19), (3.0, .20), (3.78, .20)]),
          Guide([(-1., .47), (.2, .46), (.8, .43), (1.5, .40), (2.1, .39), (3.0, .36), (3.78, .30)]),
          Guide([(-1., .74), (-.4, .765), (.1, .770), (.6, .700), (1.3, .600), (1.9, .580), (2.4, .600), (2.75, .595), (3.2, .52), (3.78, .42)]), 1.10]
    x3 = Guide([(-1., .955), (-.5, 1.005), (0, 1.028), (.4, 1.015), (.8, .955), (1.4, .868), (1.9, .868), (2.35, .965), (2.70, .997), (3.05, .990), (3.45, .955), (3.78, .90)])
    x2 = Guide([(-1., .92), (-.5, .995), (0, 1.02), (.4, .985), (.75, .87), (1.2, .785), (1.7, .790), (2.05, .86), (2.35, .955), (2.70, .992), (3.05, .982), (3.45, .935), (3.78, .87)])
    x1 = Guide([(-1., .90), (-.45, .985), (0, 1.01), (.4, .995), (.8, .965), (1.4, .955), (1.9, .945), (2.3, .965), (2.70, .988), (3.05, .975), (3.45, .925), (3.78, .86)])
    xs = [lambda y: x1(y) - .02, x1, x2, x3, lambda y: x3(y) - .34]
    zt = [Guide([(-1., .755), (-.5, .800), (.3, .830), (1.2, .800), (2.0, .735), (2.70, .610), (3.3, .490), (3.78, .405)]),
          Guide([(-1., .752), (-.5, .790), (.3, .800), (1.2, .755), (2.0, .690), (2.70, .580), (3.3, .470), (3.78, .395)]),
          Guide([(-1., .790), (-.5, .850), (0, .870), (.5, .820), (1.2, .700), (1.8, .665), (2.3, .765), (2.72, .815), (3.3, .600), (3.78, .425)]),
          Guide([(-1., .790), (-.5, .865), (0, .890), (.5, .825), (1.2, .665), (1.8, .635), (2.3, .765), (2.70, .840), (3.2, .635), (3.78, .425)])]
    xt = [0., Guide([(-1., .52), (.5, .56), (1.6, .58), (2.70, .50), (3.78, .34)]), Guide([(-1., .70), (.5, .74), (1.6, .74), (2.70, .72), (3.78, .60)]), 1.02]
    sweep = Guide([(-.2, 0), (0, 0), (.25, .035), (.5, .12), (.72, .25), (.88, .43), (.98, .72), (1.1, 1.2)])
    tsw = Guide([(-.2, 0), (0, 0), (.4, .0), (.7, .03), (.90, .10), (.99, .22), (1.1, .45)])
    front = lambda z: pl(z, [.05, .125, .25, .40, .70], [3.60, 3.745, 3.70, 3.785, 3.40], [.01, .005, .012, .006, .02])
    rear = lambda z: pl(z, [.05, .36, .60, .745, .82, 1.1], [-.45, -.80, -.80, -.860, -.905, -.98], [.01, .006, .02, .010, .006, .02])
    Wg = Guide([(-1., .03), (-.6, .10), (-.1, .24), (.5, .46), (1.1, .635), (1.6, .690), (2.05, .670), (2.6, .52)])
    roof = lambda y: pl(y, [-1., -.7, .55, 1.25, 1.70, 2.65], [.80, .845, 1.045, 1.115, 1.065, .625], [.05, .08, .14, .12, .08, .05])

    def side(V):
        w = lines(V[:, 2], V[:, 1], list(zip(zs, xs)), [0, .006, .030, .0045, 0]) + flare(sp, V, .010)
        return (V[:, 0] - w) * .92

    def top(V):
        return (V[:, 2] - lines(V[:, 0], V[:, 1], list(zip(xt, zt)), [0, .010, .022, 0])) * .92

    def bottom(V):
        return .09 + .025 * G.smoothstep(3.3, 3.8, V[:, 1]) + (.03 + .20 * G.smoothstep(.86, .82, V[:, 0])) * G.smoothstep(-.15, -1., V[:, 1]) - V[:, 2]

    def house(V):
        x, y, z = V.T
        s = (x - (Wg(y) - .40 * (z - .78) - .22 * (z - .78) ** 2)) * .88
        r = (z - roof(y + .34 * x * x) + .12 * x * x) * .93
        return np.maximum(smax(s, r, .10), .52 - z)
    b = Solid(lambda V: np.maximum(side(V), bottom(V)))
    b.cut(top, .022)
    b.add(house, .020)
    b.cut(lambda V: (V[:, 1] - front(V[:, 2]) + sweep(V[:, 0])) * .82, .012)
    b.cut(lambda V: (rear(V[:, 2]) + tsw(V[:, 0]) - V[:, 1]) * .9, .010)
    b.cut(arch_cut(sp), .005, "Underbody")
    # side duct: swallows the air led along the door
    duct = poly([(1.10, .60), (.93, .30), (.60, .245), (.52, .34), (.56, .60), (.72, .715), (.95, .690)], "side", .03)
    b.pocket(duct, lambda V: .02 + .20 * G.smoothstep(1.15, .62, V[:, 1]), .004, "TrimGloss", "TrimBlack", draft=.04, axis=(.95, .32, 0))
    # front: corner ducts and a wide low mouth
    corner = poly([(.50, .135), (.80, .145), (.845, .30), (.74, .355), (.56, .27)], "front", .018)
    b.pocket(corner, .14, .004, "Carbon", "Grille", axis=(.5, .87, 0))
    mouth = poly(sym([(0, .225), (.36, .225), (.43, .170), (.40, .135), (0, .130)]), "front", .012)
    b.pocket(mouth, .10, .004, "Carbon", "Grille")
    # wing-top louvre fields
    louv = poly([(.66, 2.93), (.83, 2.88), (.85, 2.52), (.70, 2.50)], "top", .02)
    b.pocket(louv, .035, .003, "TrimGloss", "TrimBlack")
    lampP = [(.50, 3.560), (.72, 3.430), (.868, 3.230), (.872, 3.120), (.79, 3.225), (.62, 3.400)]
    lamp = poly(lampP, "top", .008)
    nl = len(b.ops)
    b.pocket(lamp, .055, .0025, "TrimGloss", "TrimGloss", draft=.05, axis=(.35, .60, .72))
    # tail: open mesh from light line to diffuser
    nt = len(b.ops)
    panel = poly(sym([(0, .715), (.90, .715), (.945, .660), (.90, .45), (.72, .385), (.40, .385), (.33, .505), (0, .505)]), "rear", .015)
    b.pocket(panel, .075, .004, "TrimGloss", "Grille", draft=.04, axis=(.12, -1, 0))
    b.pocket(poly(sym([(0, .345), (.68, .345), (.80, .28), (.84, .08), (0, .02)]), "rear", .015, lim=lambda V: .25 - V[:, 1]), .24, .005, "Carbon", "Underbody", draft=.02)
    # intake behind the roof
    snork = poly([(0, 1.02), (.10, 1.0), (.17, .72), (.12, .60), (0, .60)], "top", .04, lim=lambda V: V[:, 2] - .85)
    b.pocket(snork, lambda V: .003 + .09 * G.smoothstep(.62, .98, V[:, 1]), .004, "TrimGloss", "TrimBlack")
    c.body(b)
    c.house = house
    # exposed carbon below a line that climbs towards the tail
    c.region(lambda V: pl(V[:, 1], [-1., -.4, .3, 1.0, 2.2, 3.1, 3.78], [.50, .42, .33, .315, .285, .205, .185], [.02, .02, .05, .05, .05, .05, .02]) - V[:, 2], "Carbon")
    c.region(c.on_house(lambda V: V[:, 1] - .30 + 1.2 * (V[:, 2] - .85)), "TrimGloss")
    dlo = poly([(.72, .830), (2.30, .685), (1.72, 1.01), (1.25, 1.055), (.95, 1.02)], "side", .03)
    c.pane(c.on_house(dlo))
    rf = lambda V: roof(V[:, 1] + .34 * V[:, 0] ** 2)
    c.pane(c.on_house(lambda V: np.minimum.reduce([(rf(V) - .690) * .9, 1.055 - rf(V), V[:, 1] - 1.5, Wg(V[:, 1]) - .40 * (V[:, 2] - .78) - .075 - V[:, 0]])))
    door = poly([(1.02, .17), (2.02, .17), (2.14, .36), (2.20, .62), (2.34, .70), (2.34, 1.4), (1.02, 1.4), (1.12, .66)], "side", .05)
    c.line(door, where=lambda V, N: (V[:, 2] < .72) | (V[:, 0] > .70))
    c.line(poly(sym([(0, 3.50), (.36, 3.45), (.50, 3.18), (.56, 2.74), (.50, 2.50), (0, 2.58)]), "top", .05), where=lambda V, N: V[:, 1] > 2.58)
    c.line(poly([(.20, .28), (.52, .34), (.66, .10), (.66, -.62), (.52, -.80), (.12, -.80)], "top", .05))
    if lod == 0:
        for i in range(5):
            y = 2.845 - .072 * i
            q = np.stack([np.linspace(.672 + .006 * i, .838, 9), np.full(9, y)], 1)
            c.rod(q, "top", .026, "TrimGloss", len(b.ops) - 5, -.004, flat=.13, n=10)
        c.x.add(c.patch(b, lamp, nl, (.46, 3.05, .38), (.93, 3.62, .80)).both())
        for x, y in ((.640, 3.432), (.708, 3.372), (.768, 3.300), (.818, 3.222)):
            c.projector(c.on([(x, y)], "top", nl, -.024)[0] + [0, .004, .004], .0155)
        c.rod(G.bspline([(.515, 3.538), (.63, 3.418), (.75, 3.290), (.80, 3.225), (.858, 3.150)], 30), "top", .0036, "DRLEmit", nl, -.012)
    else:
        c.region(lamp, "TrimGloss")
        c.region(lamp, "DRLEmit", only=("TrimGloss",), iso=.010)
    c.meta["heads"] = [.70, 3.36, .52]
    # one light line across the tail with folded ends, indicators inside the folds
    zl = .690
    bar = G.bspline([(0, zl), (.3, zl), (.6, zl), (.86, zl), (.912, zl - .018), (.895, zl - .075), (.872, zl - .135)], 60)
    c.rod(bar, "rear", .0075, "TailLens", nt, -.004, n=8)
    c.rod(np.stack([np.linspace(.872, .838, 9), np.linspace(.655, .555, 9)], 1), "rear", .0065, "TurnLens", nt, -.010, n=8)
    c.rod(np.stack([np.linspace(0, .16, 7), np.full(7, .665)], 1), "rear", .0045, "BrakeEmit", nt, -.008, n=6)
    c.arches()
    c.plate(.430)
    c.exhausts([(0, .600), (-.105, .600), (.105, .600)], .044, out=.05)
    c.fins((.10, .28, .46, .64), -.84, -.42, .155, .345)
    c.blade(lambda x: 3.735 - sweep(x), [(-.18, .076), (.045, .076), (.050, .082), (.045, .088), (-.18, .092)], .94)
    c.seats(.325, 1.12, .235, 2.10, .640, .50, "helmet")
    c.x.add(T.mirror((.93, 2.02, .845), (.725, 2.12, .700), lod=lod))
    hy, hz = -.70, .935
    w = P.wing(1.72, .30, thick=.09, camber=.045, lod=lod, endplate=None, bow=-.05)
    for s_ in (-1, 1):
        w.add(G.tube(np.array([(s_ * .46, .06, -.24), (s_ * .46, .03, -.12), (s_ * .46, .0, -.02)]), .040, "Carbon", n=12, flat=.14, up=(1, 0, 0)))
    c.meta["wing"] = dict(hinge=[0., hy, hz], lift=.13, angle=[.05, .70])
    return c.finish(rim="turbine", rim_mat="RimDark", dish=(.03, .05), wing=w)


def gt(lod):
    """Front-engine GT: long bonnet with two raised lines, cabin set back over the rear axle, unbroken fastback into a
    ducktail, broad hexagonal mouth, side vent that starts the door line."""
    sp = dict(name="gt", wb=2.72, nose=3.62, tail=-1.02, half=.985, height=1.29, xf=.832, xr=.815, tyre_f=(.345, .255, .264),
              tyre_r=(.358, .305, .267), zc=.46, zfloor=.115)
    c = Car(sp, lod)
    zs = [.115, Guide([(-1., .32), (0, .30), (.8, .255), (2.0, .245), (3.62, .25)]), Guide([(-1., .52), (.2, .50), (1.2, .47), (2.2, .45), (3.62, .40)]),
          Guide([(-1., .800), (-.4, .825), (.1, .805), (1.0, .755), (2.0, .710), (2.72, .672), (3.1, .635), (3.62, .55)]), 1.25]
    x3 = Guide([(-1., .905), (-.5, .962), (0, .980), (.4, .968), (1.0, .925), (1.6, .905), (2.2, .925), (2.72, .957), (3.1, .945), (3.4, .915), (3.62, .87)])
    x2 = Guide([(-1., .885), (-.5, .950), (0, .972), (.45, .945), (1.0, .893), (1.6, .880), (2.1, .900), (2.72, .950), (3.1, .935), (3.4, .900), (3.62, .855)])
    x1 = Guide([(-1., .865), (-.45, .940), (0, .962), (.45, .950), (1.0, .925), (1.7, .912), (2.2, .925), (2.72, .945), (3.1, .930), (3.4, .890), (3.62, .84)])
    xs = [lambda y: x1(y) - .035, x1, x2, x3, lambda y: x3(y) - .33]
    zt = [Guide([(-1.05, .985), (-.6, .985), (.3, .97), (1.4, .965), (2.0, .915), (2.72, .825), (3.2, .725), (3.62, .600)]),
          Guide([(-1.05, .980), (-.6, .980), (.3, .96), (1.4, .945), (2.0, .905), (2.72, .820), (3.2, .715), (3.62, .588)]),
          Guide([(-1.05, .975), (-.6, .985), (.1, .965), (.9, .915), (1.6, .885), (2.2, .855), (2.72, .820), (3.2, .700), (3.62, .572)]),
          Guide([(-1.05, .885), (-.6, .945), (0, .965), (.8, .895), (1.5, .865), (2.2, .845), (2.72, .845), (3.2, .700), (3.62, .562)])]
    xt = [0., Guide([(-1., .50), (1.6, .50), (2.72, .43), (3.62, .30)]), Guide([(-1., .68), (1.6, .72), (2.72, .67), (3.62, .58)]), 1.0]
    sweep = Guide([(-.2, 0), (0, 0), (.3, .018), (.55, .075), (.74, .175), (.88, .35), (.96, .60), (1.1, 1.1)])
    tsw = Guide([(-.2, 0), (0, 0), (.35, .012), (.65, .055), (.85, .14), (.95, .26), (1.1, .5)])
    front = lambda z: pl(z, [.05, .16, .34, .545, .80], [3.50, 3.575, 3.585, 3.625, 3.30], [.01, .008, .03, .012, .02])
    rear = lambda z: pl(z, [.05, .36, .62, .86, .975, 1.2], [-.62, -.905, -.862, -.900, -.936, -1.02], [.01, .007, .03, .02, .006, .02])
    Wg = Guide([(-1.05, .44), (-.6, .57), (-.1, .69), (.4, .745), (.9, .750), (1.4, .715), (1.95, .60)])
    roof = lambda y: pl(y, [-1.05, -.80, .10, .58, .92, 1.84], [.960, 1.000, 1.215, 1.268, 1.225, .800], [.05, .08, .12, .10, .07, .05])

    def side(V):
        return (V[:, 0] - lines(V[:, 2], V[:, 1], list(zip(zs, xs)), [0, .009, .045, .006, 0]) - flare(sp, V, .011)) * .93

    def top(V):
        return (V[:, 2] - lines(V[:, 0], V[:, 1], list(zip(xt, zt)), [0, .011, .035, 0])) * .95

    def bottom(V):
        return .115 + .05 * G.smoothstep(3.2, 3.62, V[:, 1]) + (.03 + .14 * G.smoothstep(.74, .70, V[:, 0])) * G.smoothstep(-.35, -1., V[:, 1]) - V[:, 2]

    def house(V):
        x, y, z = V.T
        s_ = (x - (Wg(y) - .36 * (z - .94) - .30 * (z - .94) ** 2)) * .92
        r = (z - roof(y + .26 * x * x) + .10 * x * x) * .93
        return np.maximum(smax(s_, r, .085), .66 - z)
    b = Solid(lambda V: np.maximum(side(V), bottom(V)))
    b.cut(top, .040)
    b.add(house, .022)
    b.cut(lambda V: (V[:, 1] - front(V[:, 2]) + sweep(V[:, 0])) * .85, .020)
    b.cut(lambda V: (rear(V[:, 2]) + tsw(V[:, 0]) - V[:, 1]) * .92, .008)
    b.cut(arch_cut(sp), .006, "Underbody")
    c.house = house
    b.pocket(poly(sym([(0, .500), (.44, .500), (.545, .385), (.46, .205), (0, .205)]), "front", .03), .10, .006, "TrimGloss", "Grille", axis=(.05, 1, 0))
    b.pocket(poly([(.63, .200), (.80, .215), (.82, .335), (.70, .375)], "front", .018), .09, .005, "TrimGloss", "Grille", axis=(.45, .9, 0))
    b.pocket(poly([(2.27, .395), (2.06, .355), (2.13, .700), (2.255, .685)], "side", .015), lambda V: .008 + .07 * G.smoothstep(2.05, 2.24, V[:, 1]), .004, "TrimGloss", "TrimBlack", draft=.03, axis=(.98, .1, 0))
    lamp = poly([(.50, .572), (.78, .566), (.872, .598), (.868, .640), (.72, .628), (.50, .592)], "front", .006)
    nl = len(b.ops)
    b.pocket(lamp, .060, .0025, "TrimGloss", "TrimGloss", draft=.05, axis=(.22, .60, .77))
    nt = len(b.ops)
    b.pocket(poly(sym([(0, .822), (.80, .822), (.862, .800), (.862, .758), (.80, .742), (.34, .742), (.30, .775), (0, .775)]), "rear", .010), .045, .003, "TrimGloss", "TrimGloss", draft=.04, axis=(.2, -1, 0))
    b.pocket(poly(sym([(0, .625), (.285, .625), (.30, .600), (.30, .475), (.285, .455), (0, .455)]), "rear", .012), .018, .004, "Paint", "Paint", draft=.05, axis=(0, -1, 0))
    b.pocket(poly(sym([(0, .385), (.58, .385), (.68, .32), (.71, .10), (0, .02)]), "rear", .02, lim=lambda V: .1 - V[:, 1]), .20, .005, "Carbon", "Underbody", draft=.02)
    b.pocket(poly([(.17, 2.42), (.36, 2.36), (.36, 2.04), (.17, 2.10)], "top", .02), .022, .0035, "TrimGloss", "TrimBlack")
    c.body(b)
    c.region(lambda V: pl(V[:, 1], [-1., -.4, .5, 2.3, 3.2, 3.62], [.40, .30, .205, .200, .18, .185], [.02] * 6) - V[:, 2], "Carbon")
    rf = lambda V: roof(V[:, 1] + .26 * V[:, 0] ** 2)
    inn = lambda V, m: Wg(V[:, 1]) - .36 * (V[:, 2] - .94) - .30 * (V[:, 2] - .94) ** 2 - m - V[:, 0]
    c.pane(c.on_house(poly([(-.32, 1.010), (.20, .955), (1.62, .905), (1.10, 1.120), (.72, 1.185), (.30, 1.180), (-.02, 1.125)], "side", .03)))
    c.pane(c.on_house(lambda V: np.minimum.reduce([(rf(V) - .885) * .9, 1.198 - rf(V), V[:, 1] - .75, inn(V, .075)])))
    c.pane(c.on_house(lambda V: np.minimum.reduce([(rf(V) - 1.030) * 2, (1.205 - rf(V)) * 2, .3 - V[:, 1], inn(V, .105)])))
    c.line(poly([(.36, .215), (1.60, .215), (1.70, .42), (1.76, .90), (1.76, 1.5), (.30, 1.5), (.24, .80)], "side", .05), where=lambda V, N: (V[:, 2] < .925))
    c.line(poly(sym([(0, 3.50), (.42, 3.43), (.63, 3.02), (.70, 2.60), (.70, 1.78), (.62, 1.70), (0, 1.86)]), "top", .06), where=lambda V, N: np.abs(house(V)) > .004)
    c.line(poly(sym([(0, -.10), (.46, -.14), (.62, -.50), (.60, -.86), (0, -.90)]), "top", .06), where=lambda V, N: N[:, 2] > .4)
    if lod == 0:
        for i in range(4):
            c.rod(np.stack([np.linspace(.178, .352, 7), np.linspace(2.355, 2.335, 7) - .068 * i], 1), "top", .026, "TrimGloss", len(b.ops) - 1, -.006, flat=.13, n=10)
        c.x.add(c.patch(b, lamp, nl, (.44, 2.85, .50), (.95, 3.62, .72)).both())
        for x, z, r in ((.640, .594, .021), (.735, .602, .021), (.815, .612, .021)):
            c.projector(c.on([(x, z)], "front", nl, -.030)[0], r)
        c.rod(G.bspline([(.515, .578), (.70, .573), (.80, .578), (.858, .600), (.860, .628)], 34), "front", .0040, "DRLEmit", nl, -.007)
    else:
        c.region(lamp, "TrimGloss")
        c.region(lamp, "DRLEmit", only=("TrimGloss",), iso=.008)
    c.meta["heads"] = [.74, 3.25, .60]
    zl = .808
    c.rod(G.bspline([(0, zl), (.4, zl), (.72, zl), (.838, zl - .008), (.838, zl - .050), (.76, zl - .052), (.40, zl - .052)], 60), "rear", .0062, "TailLens", nt, -.006, n=8)
    c.rod(np.stack([np.linspace(.50, .78, 15), np.full(15, zl - .026)], 1), "rear", .0062, "TurnLens", nt, -.014, n=8)
    c.rod(np.stack([np.linspace(0, .14, 7), np.full(7, .945)], 1), "rear", .0045, "BrakeEmit", None, .001, n=6)
    # bright bar and vertical vanes in the mouth
    for x in np.linspace(-.40, .40, 11 if lod == 0 else 0):
        c.box((x, 3.505, .352), (.0035, .030, .138 - .11 * max(0, abs(x) - .33)), "TrimGloss", both=False, n=(6, 10))
    c.rod(np.stack([np.linspace(0, .50, 13), np.full(13, .385)], 1), "front", .0075, "Chrome", 4, -.022, n=8)
    c.arches()
    c.plate(.540)
    c.exhausts([(.40, .275), (.51, .275), (-.40, .275), (-.51, .275)], .046, out=.175)
    c.fins((0., .15, .29), -.80, -.48, .165, .38)
    c.blade(lambda x: 3.560 - sweep(x), [(-.16, .118), (.022, .118), (.026, .124), (.022, .130), (-.16, .134)], .88)
    c.seats(.365, .42, .32, 1.36, .835, .62, "cap")
    c.x.add(T.mirror((.965, 1.40, 1.000), (.835, 1.52, .900), "Paint", lod=lod))
    return c.finish(rim="ten", rim_mat="Rim", dish=(.030, .055))


def roadster(lod):
    """Open two-seater: framed screen of real height, roll hoops behind the seats, folded roof under a flat cover, oval lamps,
    lamps drawn round the corners of a tail that is stepped into lid, lamp band and dark lower apron."""
    sp = dict(name="roadster", wb=2.56, nose=3.44, tail=-.90, half=.96, height=.98, xf=.812, xr=.800, tyre_f=(.332, .240, .254),
              tyre_r=(.346, .290, .260), zc=.42, zfloor=.105)
    c = Car(sp, lod)
    zs = [.105, Guide([(-.9, .32), (0, .29), (.8, .24), (2.0, .225), (3.44, .235)]), Guide([(-.9, .48), (.2, .48), (1.2, .45), (2.2, .42), (3.44, .38)]),
          Guide([(-.9, .715), (-.3, .765), (.1, .760), (1.0, .700), (1.9, .655), (2.56, .640), (3.0, .59), (3.44, .50)]), 1.10]
    x3 = Guide([(-.9, .87), (-.45, .935), (0, .958), (.4, .945), (.9, .900), (1.5, .880), (2.1, .905), (2.56, .935), (2.95, .922), (3.25, .885), (3.44, .84)])
    x2 = Guide([(-.9, .85), (-.45, .925), (0, .950), (.4, .920), (.9, .855), (1.5, .838), (2.0, .868), (2.56, .928), (2.95, .912), (3.25, .870), (3.44, .82)])
    x1 = Guide([(-.9, .83), (-.45, .915), (0, .942), (.4, .930), (.9, .905), (1.5, .892), (2.1, .905), (2.56, .925), (2.95, .905), (3.25, .860), (3.44, .80)])
    xs = [lambda y: x1(y) - .035, x1, x2, x3, lambda y: x3(y) - .33]
    zt = [Guide([(-.95, .815), (-.5, .845), (.2, .865), (1.0, .865), (1.7, .850), (2.1, .800), (2.56, .735), (3.0, .650), (3.44, .540)]),
          Guide([(-.95, .810), (-.5, .840), (.2, .860), (1.0, .855), (1.7, .840), (2.1, .790), (2.56, .728), (3.0, .640), (3.44, .528)]),
          Guide([(-.95, .815), (-.5, .865), (0, .885), (.7, .850), (1.3, .820), (1.9, .800), (2.56, .800), (3.0, .672), (3.44, .528)]),
          Guide([(-.95, .735), (-.5, .840), (0, .898), (.7, .840), (1.3, .805), (1.9, .790), (2.56, .826), (3.0, .680), (3.44, .520)])]
    xt = [0., Guide([(-.9, .46), (1.6, .46), (2.56, .42), (3.44, .30)]), Guide([(-.9, .64), (1.6, .68), (2.56, .66), (3.44, .56)]), .98]
    sweep = Guide([(-.2, 0), (0, 0), (.3, .025), (.55, .095), (.72, .20), (.85, .38), (.94, .64), (1.1, 1.2)])
    tsw = Guide([(-.2, 0), (0, 0), (.35, .022), (.62, .085), (.80, .190), (.92, .37), (1.1, .78)])
    front = lambda z: pl(z, [.05, .15, .32, .485, .75], [3.32, 3.395, 3.400, 3.445, 3.10], [.01, .008, .03, .014, .02])
    rear = lambda z: pl(z, [.05, .33, .47, .575, .735, .830, 1.1], [-.55, -.795, -.822, -.752, -.772, -.838, -.93], [.01, .008, .007, .012, .010, .006, .02])      # apron, bumper edge, lamp band, lip

    def side(V):
        return (V[:, 0] - lines(V[:, 2], V[:, 1], list(zip(zs, xs)), [0, .009, .045, .006, 0]) - flare(sp, V, .012)) * .93

    def top(V):
        return (V[:, 2] - lines(V[:, 0], V[:, 1], list(zip(xt, zt)), [0, .012, .035, 0])) * .95

    def bottom(V):
        return .105 + .05 * G.smoothstep(3.0, 3.44, V[:, 1]) + (.03 + .12 * G.smoothstep(.70, .66, V[:, 0])) * G.smoothstep(-.35, -.9, V[:, 1]) - V[:, 2]

    b = Solid(lambda V: np.maximum(side(V), bottom(V)))
    b.cut(top, .040)
    b.cut(lambda V: (V[:, 1] - front(V[:, 2]) + sweep(V[:, 0])) * .85, .022)
    b.cut(lambda V: (rear(V[:, 2]) + tsw(V[:, 0]) - V[:, 1]) * .92, .010)
    b.cut(arch_cut(sp), .006, "Underbody")
    b.pocket(poly(sym([(0, .50), (.56, .50), (.680, .60), (.705, 1.00), (.690, 1.40), (.62, 1.56), (0, 1.66)]), "top", .06, lim=lambda V: V[:, 2] - .22), .56, .012, "Interior", "Interior", draft=.02)
    b.pocket(poly(sym([(0, .420), (.36, .420), (.47, .325), (.40, .195), (0, .195)]), "front", .045), .09, .006, "TrimGloss", "Grille", axis=(.05, 1, 0))
    b.pocket(poly([(.56, .190), (.735, .200), (.76, .30), (.66, .345)], "front", .02), .08, .005, "TrimGloss", "Grille", axis=(.42, .9, 0))
    b.pocket(poly([(.78, .60), (.42, .47), (.40, .585), (.50, .660), (.62, .672)], "side", .02), lambda V: .004 + .09 * G.smoothstep(.78, .44, V[:, 1]), .005, "Paint", "TrimBlack", draft=.05)
    oval = lambda a: (.655 + .112 * np.cos(a), .574 + .036 * np.sin(a) + .16 * (.112 * np.cos(a)))
    q = np.linspace(0, 2 * PI, 36, endpoint=False)
    lamp = poly(np.stack(oval(q), 1), "front", 0)
    nl = len(b.ops)
    b.pocket(lamp, .050, .003, "TrimGloss", "TrimGloss", draft=.05, axis=(.26, .62, .74))
    nt = len(b.ops)
    b.pocket(poly([(.375, .705), (.62, .722), (.90, .712), (.905, .640), (.62, .612), (.40, .625)], "rear", .012), .035, .003, "TrimGloss", "TrimGloss", draft=.04, axis=(.45, -.9, 0))
    b.pocket(poly(sym([(0, .570), (.285, .570), (.30, .550), (.30, .400), (.285, .380), (0, .380)]), "rear", .012), .016, .004, "Paint", "Paint", draft=.05, axis=(0, -1, 0))
    b.pocket(poly(sym([(0, .345), (.54, .345), (.63, .29), (.66, .10), (0, .02)]), "rear", .02, lim=lambda V: .1 - V[:, 1]), .18, .005, "Carbon", "Underbody", draft=.02)
    c.body(b)
    c.house = lambda V: np.full(len(V), 1.)
    c.region(lambda V: pl(V[:, 1], [-.9, -.4, .5, 2.2, 3.0, 3.44], [.36, .28, .195, .190, .17, .175], [.02] * 6) - V[:, 2], "TrimBlack")
    c.region(poly(sym([(0, .335), (.70, .335), (.88, .30), (.88, .05), (0, .05)]), "rear", .02), "TrimBlack")
    c.line(poly([(.70, .205), (1.60, .205), (1.70, .40), (1.74, .80), (1.74, 1.5), (.66, 1.5), (.62, .70)], "side", .05), where=lambda V, N: V[:, 0] > .60)
    c.line(poly(sym([(0, 3.34), (.38, 3.27), (.57, 2.92), (.66, 2.50), (.66, 1.86), (.56, 1.76), (0, 1.88)]), "top", .06))
    cover = poly(sym([(0, .485), (.56, .485), (.665, .52), (.650, .20), (.54, .10), (0, .06)]), "top", .05)      # the folded roof lies under it
    c.line(cover, w=.007, where=lambda V, N: N[:, 2] > .3)
    c.line(poly(sym([(0, .03), (.55, .07), (.635, -.04), (.60, -.66), (0, -.745)]), "top", .06), where=lambda V, N: N[:, 2] > .3)
    c.line(poly([(.80, .520), (1.02, .515), (1.02, .490), (.80, .492)], "side", .010), w=.0035, depth=.004)       # flush handle
    if lod == 0:
        c.x.add(c.patch(b, lamp, nl, (.49, 2.88, .47), (.84, 3.46, .70)).both())
        c.projector(c.on([(.632, .572)], "front", nl, -.030)[0], .028)
        c.projector(c.on([(.712, .584)], "front", nl, -.028)[0], .020)
        o = np.linspace(0, 2 * PI, 40, endpoint=False)
        c.rod(np.stack([.655 + .102 * np.cos(o), .574 + .029 * np.sin(o) + .16 * .102 * np.cos(o)], 1), "front", .0040, "DRLEmit", nl, -.008, closed=True)
    else:
        c.region(lamp, "TrimGloss")
        c.region(lamp, "DRLEmit", only=("TrimGloss",), iso=.010)
    c.meta["heads"] = [.70, 3.2, .60]
    c.rod(G.bspline([(.40, .695), (.62, .706), (.80, .702), (.872, .692), (.880, .664), (.80, .646), (.62, .632), (.42, .640)], 48), "rear", .0068, "TailLens", nt, -.004, n=8)
    c.rod(np.stack([np.linspace(.44, .62, 9), np.full(9, .668)], 1), "rear", .0085, "BrakeEmit", nt, -.012, n=8)
    c.rod(np.stack([np.linspace(.655, .80, 9), np.full(9, .672)], 1), "rear", .0085, "TurnLens", nt, -.012, n=8)
    c.rod(np.stack([np.linspace(.405, .43, 3), np.full(3, .668)], 1), "rear", .0085, "ReverseLens", nt, -.012, n=8)
    c.rod(np.stack([np.linspace(0, .15, 7), np.full(7, .806)], 1), "rear", .0045, "BrakeEmit", None, .001, n=6)
    c.rod(np.stack([np.linspace(0, .425, 13), np.full(13, .325)], 1), "front", .0075, "Chrome", 4, -.022, n=8)
    c.arches()
    c.plate(.468)
    c.exhausts([(.42, .265), (.52, .265), (-.42, .265), (-.52, .265)], .040, out=.03)
    c.fins((0., .16, .30), -.70, -.44, .15, .30)
    c.blade(lambda x: 3.375 - sweep(x), [(-.15, .108), (.020, .108), (.024, .114), (.020, .120), (-.15, .124)], .84)
    c.seats(.355, .92, .375, 1.76, .765, .57, "cap")
    c.screen(.700, 1.93, .30, .43, .335, .085, "TrimGloss", .0135)
    for s_ in (-1, 1):                          # hoops and the draught glass between them
        c.x.add(G.tube(G.bspline([(s_ * .355 - .165, .535, .80), (s_ * .355 - .150, .52, 1.02), (s_ * .355 - .09, .51, 1.075), (s_ * .355 + .09, .51, 1.075), (s_ * .355 + .150, .52, 1.02), (s_ * .355 + .165, .535, .80)], 26), .016, "Rim", n=10))
    c.x.add(G.grid(np.array([[(-.185, .53, .84), (.185, .53, .84)], [(-.170, .52, 1.03), (.170, .52, 1.03)]]), "Glass", orient=False))
    c.x.add(T.mirror((.940, 1.62, .945), (.790, 1.70, .830), "Paint", lod=lod))
    return c.finish(rim="ystar", rim_mat="Rim", dish=(.030, .050))


def cruiser(lod):
    """Open American cruiser as the fifties drew them, own design: long flat deck, shoulder that climbs into low fins, bright bumpers,
    bar grille under four round lamps, wrapped screen, two benches, white-walled tyres. Parked before the old hotels."""
    sp = dict(name="cruiser", wb=3.10, nose=4.06, tail=-1.42, half=.985, height=1.06, xf=.800, xr=.795, tyre_f=(.358, .190, .200),
              tyre_r=(.358, .190, .200), zc=.52, zfloor=.20)
    c = Car(sp, lod)
    c.h *= 1.1
    zs = [.20, .30, Guide([(-1.42, .72), (.2, .715), (2.2, .700), (4.06, .690)]), Guide([(-1.42, .950), (-.6, .925), (.3, .880), (1.4, .865), (2.6, .865), (3.4, .850), (4.06, .800)]), 1.30]
    x3 = Guide([(-1.42, .885), (-.6, .925), (.3, .940), (1.6, .940), (2.9, .945), (3.5, .930), (4.06, .895)])
    x2 = Guide([(-1.42, .925), (-.6, .965), (.3, .975), (1.6, .972), (2.9, .975), (3.5, .960), (4.06, .925)])
    x1 = Guide([(-1.42, .895), (-.6, .940), (.3, .950), (1.6, .945), (2.9, .950), (3.5, .935), (4.06, .90)])
    xs = [lambda y: x1(y) - .04, x1, x2, x3, lambda y: x3(y) - .30]
    zt = [Guide([(-1.42, .835), (-.6, .885), (.3, .905), (2.0, .925), (2.7, .915), (3.4, .880), (4.06, .785)]),
          Guide([(-1.42, .828), (-.6, .878), (.3, .900), (2.0, .918), (2.7, .908), (3.4, .872), (4.06, .775)]),
          Guide([(-1.42, .822), (-.6, .868), (.3, .890), (2.0, .900), (2.7, .880), (3.4, .846), (4.06, .765)]),
          Guide([(-1.42, 1.015), (-.8, .975), (-.1, .925), (.5, .908), (2.0, .902), (2.7, .895), (3.4, .876), (4.06, .815)])]
    xt = [0., .46, Guide([(-1.42, .70), (0, .74), (4.06, .72)]), Guide([(-1.42, .865), (0, .90), (3.0, .90), (4.06, .86)])]
    sweep = Guide([(-.2, 0), (0, 0), (.4, .02), (.7, .065), (.86, .13), (.95, .24), (1.1, .62)])
    tsw = Guide([(-.2, 0), (0, 0), (.4, .012), (.7, .040), (.88, .10), (.96, .22), (1.1, .60)])
    front = lambda z: pl(z, [.15, .34, .60, .82, 1.1], [3.90, 3.965, 3.975, 4.045, 3.85], [.01, .02, .02, .010, .02])
    rear = lambda z: pl(z, [.15, .40, .70, .98, 1.3], [-1.18, -1.285, -1.265, -1.385, -1.45], [.01, .02, .03, .02, .02])

    def side(V):
        return (V[:, 0] - lines(V[:, 2], V[:, 1], list(zip(zs, xs)), [0, .016, .035, .018, 0]) - flare(sp, V, .006, .030, .03)) * .93

    def top(V):
        return (V[:, 2] - lines(V[:, 0], V[:, 1], list(zip(xt, zt)), [0, .02, .03, 0])) * .92
    b = Solid(lambda V: np.maximum(side(V), .20 - V[:, 2]))
    b.cut(top, .030)
    b.cut(lambda V: (V[:, 1] - front(V[:, 2]) + sweep(V[:, 0])) * .85, .022)
    b.cut(lambda V: (rear(V[:, 2]) + tsw(V[:, 0]) - V[:, 1]) * .90, .016)
    b.cut(arch_cut(sp, .030), .008, "Underbody")
    tub = [(0, -.02), (.54, -.02), (.665, .10), (.715, .60), (.725, 1.70), (.68, 1.98), (0, 2.12)]
    nc = len(b.ops)
    b.pocket(poly(sym(tub), "top", .06, lim=lambda V: V[:, 2] - .30), .52, .016, "Interior", "Interior", draft=.02)
    ng = len(b.ops)
    b.pocket(poly(sym([(0, .600), (.80, .600), (.845, .570), (.82, .475), (.76, .455), (0, .455)]), "front", .02), .07, .006, "TrimBlack", "TrimBlack", axis=(.05, 1, 0))
    nt = len(b.ops)
    b.pocket(poly(sym([(0, .695), (.60, .695), (.64, .665), (.64, .575), (0, .575)]), "rear", .02), .020, .005, "Paint", "Paint", draft=.05, axis=(0, -1, 0))
    c.body(b)
    c.house = lambda V: np.full(len(V), 1.)
    c.line(poly([(.92, .315), (2.02, .315), (2.10, .40), (2.12, 1.5), (.84, 1.5), (.86, .40)], "side", .05), where=lambda V, N: V[:, 0] > .66)
    c.line(poly(sym([(0, 3.985), (.62, 3.93), (.655, 3.0), (.60, 2.34), (0, 2.42)]), "top", .06), where=lambda V, N: N[:, 2] > .3)
    c.line(poly(sym([(0, -.16), (.56, -.18), (.635, -.34), (.60, -1.24), (0, -1.36)]), "top", .06), where=lambda V, N: N[:, 2] > .2)
    c.rod(rpoly(tub, .06, 6)[1:-1], "top", .0085, "Chrome", nc, .002, n=8)
    # bright work: spear along the flank that dips towards the tail, handle, sill strip
    c.rod(G.bspline([(3.86, .795), (3.0, .800), (1.8, .800), (.9, .796), (.2, .800), (-.6, .812), (-1.22, .830)], 60), "side", .012, "Chrome", None, .001, flat=.55, n=8)
    c.rod(np.stack([np.linspace(.97, 1.11, 8), np.full(8, .745)], 1), "side", .010, "Chrome", None, .012, n=8)
    c.rod(np.stack([np.linspace(.42, 2.68, 40), np.full(40, .335)], 1), "side", .015, "Chrome", None, .001, flat=.5, n=8)
    for fas, sg, zc, back in ((lambda x: 3.985 - sweep(x), 1., .385, 3.62), (lambda x: -1.285 + tsw(x), -1., .425, -.70)):
        q = np.linspace(0, .88, 24 if lod == 0 else 9)          # half the bar seen from above: along the fascia, round the corner, back to the wheel
        e = float(fas(np.array([.88]))[0])
        q = np.concatenate([np.column_stack([q, fas(q)]), G.bspline([(.915, e - sg * .035), (.930, e - sg * .10), (.934, (e + back) / 2), (.934, back)], 14 if lod == 0 else 5)])
        q = np.concatenate([q[:0:-1] * [-1, 1], q])
        t = np.gradient(q, axis=0)
        nr = np.stack([-t[:, 1], t[:, 0]], 1) * sg
        nr /= np.linalg.norm(nr, axis=1)[:, None]
        prof = [(-.03, -.062), (.040, -.066), (.072, -.040), (.079, 0.), (.072, .040), (.040, .066), (-.03, .062)]
        c.x.add(G.grid(np.stack([np.column_stack([q + nr * a, np.full(len(q), zc + z)]) for a, z in prof], 1), "Chrome"))
        for x in (-.40, .40):
            c.x.add(G.blob((x, fas(np.array([abs(x)]))[0] + sg * .070, zc + .025), (.048, .058, .098), "Chrome", e=2.4, n=(12, 18)))
    if lod == 0:
        for z in (.488, .528, .568):
            c.rod(np.stack([np.linspace(0, .80, 25), np.full(25, z)], 1), "front", .0072, "Chrome", ng, -.018, n=8)
        for x in np.arange(-10, 11) * .075:
            c.box((x, 3.93 - float(sweep(np.array([abs(x)]))[0]), .528), (.0035, .012, .070), "Chrome", both=False, n=(6, 8))
    c.rod(np.stack([np.linspace(0, .80, 25), np.full(25, .612)], 1), "front", .010, "Chrome", ng, .002, n=8)
    for x, z in ((.590, .700), (.775, .702)):
        y = float(c.on([(x, z)], "front")[0, 1])
        c.x.add(P.lamp_unit((x, y + .006, z), .066, depth=.05).both())
    c.meta["heads"] = [.68, 3.80, .70]
    for z, r, emit in ((.845, .052, "TailLens"), (.722, .038, "TailLens")):       # two round lamps in each fin; the lower one also shows the turn
        y = float(c.on([(.800, z)], "rear")[0, 1])
        c.x.add(P.lamp_unit((.800, y - .004, z), r, front=False, emit=emit, depth=.05).both())
    for z, emit in ((.722, "TurnLens"), (.845, "ReverseLens")):          # small lens in the middle of each
        y = float(c.on([(.800, z)], "rear")[0, 1])
        c.x.add(G.blob((.800, y - (.026 if z < .8 else .032), z), (.014, .010, .014), emit, n=(8, 12)).both())
    c.rod(np.stack([np.linspace(0, .635, 21), np.full(21, .697)], 1), "rear", .0075, "Chrome", nt, .002, n=8)
    c.arches(.030)
    c.plate(.632)
    c.exhausts([(.52, .270), (-.52, .270)], .030, out=.02)
    c.cab, c.man = T.cabin(.36, 1.24, .53, 2.03, .850, .64, "hair", lod, sofas=[(1.24, .555), (.42, .575)])
    c.man = T.dressed(c.man, .53).add(T.passenger(.38, 1.24, .53, "long", "Shirt2", lod, arm=(.735, 1.50, .955)))
    c.screen(.745, 2.36, .30, .32, .350, .050, "Chrome", .0125)
    f = [(lambda Q: T.rbox(Q, (0, .085, .935), (.60, .115, .050), .045), "Vinyl"), (lambda Q: T.rbox(Q, (0, .20, .915), (.62, .05, .035), .03), "Vinyl")]      # folded roof under its cover
    c.x.add(T._sculpt(f, (-.70, -.10, .84), (.70, .32, 1.03), .016 if lod == 0 else .035, k=.03, refine=False))
    c.x.add(T.mirror((.955, 2.10, .985), (.900, 2.16, .895), "Chrome", r=(.075, .035, .048), lod=lod))
    return c.finish(wheels=T.whitewall)


def tourer(lod):
    """Big open four-seater of today, own design: tall bright grille with upright bars, long bonnet, one calm line from lamp to lamp, high waist,
    folded roof under a flat cover, pale leather. Always driven with company."""
    sp = dict(name="tourer", wb=3.14, nose=4.06, tail=-1.30, half=1.0, height=1.12, xf=.832, xr=.832, tyre_f=(.374, .255, .272),
              tyre_r=(.374, .275, .272), zc=.55, zfloor=.17)
    c = Car(sp, lod)
    c.h *= 1.1
    zs = [.17, Guide([(-1.3, .40), (.3, .35), (2.6, .33), (4.06, .36)]), Guide([(-1.3, .60), (.3, .56), (2.4, .54), (4.06, .56)]), Guide([(-1.3, .905), (-.6, .925), (.3, .930), (1.6, .915), (2.6, .905), (3.4, .875), (4.06, .815)]), 1.30]
    x3 = Guide([(-1.3, .890), (-.6, .945), (0, .962), (1.0, .945), (2.0, .942), (3.0, .955), (3.6, .935), (4.06, .890)])
    x2 = Guide([(-1.3, .905), (-.6, .960), (0, .975), (1.0, .940), (2.0, .940), (3.0, .968), (3.6, .945), (4.06, .900)])
    x1 = Guide([(-1.3, .895), (-.6, .950), (0, .968), (1.0, .952), (2.0, .950), (3.0, .962), (3.6, .935), (4.06, .890)])
    xs = [lambda y: x1(y) - .045, x1, x2, x3, lambda y: x3(y) - .34]
    zt = [Guide([(-1.3, .960), (-.8, .995), (0, 1.010), (2.0, 1.035), (2.6, 1.015), (3.3, .975), (3.8, .920), (4.06, .860)]),
          Guide([(-1.3, .955), (-.8, .990), (0, 1.005), (2.0, 1.025), (2.6, 1.005), (3.3, .965), (3.8, .908), (4.06, .845)]),
          Guide([(-1.3, .945), (-.8, .980), (0, .995), (2.0, 1.000), (2.6, .975), (3.3, .935), (3.8, .880), (4.06, .820)]),
          Guide([(-1.3, .915), (-.8, .945), (0, .965), (2.0, .960), (2.6, .945), (3.3, .905), (3.8, .845), (4.06, .780)])]
    xt = [0., Guide([(-1.3, .50), (2.2, .52), (4.06, .38)]), Guide([(-1.3, .72), (2.2, .76), (4.06, .66)]), Guide([(-1.3, .90), (0, .95), (3.0, .95), (4.06, .90)])]
    sweep = Guide([(-.2, 0), (0, 0), (.35, .012), (.60, .060), (.78, .145), (.90, .28), (.97, .50), (1.1, .95)])
    tsw = Guide([(-.2, 0), (0, 0), (.4, .020), (.65, .065), (.82, .150), (.93, .31), (1.1, .75)])
    front = lambda z: pl(z, [.10, .24, .42, .80, 1.0], [3.90, 3.985, 4.015, 3.985, 3.80], [.01, .015, .03, .04, .02])
    rear = lambda z: pl(z, [.10, .34, .62, .93, 1.2], [-1.02, -1.215, -1.235, -1.265, -1.31], [.01, .02, .03, .02, .02])

    def side(V):
        return (V[:, 0] - lines(V[:, 2], V[:, 1], list(zip(zs, xs)), [0, .012, .050, .022, 0]) - flare(sp, V, .010, .030, .045)) * .93

    def top(V):
        return (V[:, 2] - lines(V[:, 0], V[:, 1], list(zip(xt, zt)), [0, .03, .04, 0])) * .92
    b = Solid(lambda V: np.maximum(side(V), .17 - V[:, 2]))
    b.cut(top, .050)
    b.cut(lambda V: (V[:, 1] - front(V[:, 2]) + sweep(V[:, 0])) * .85, .035)
    b.cut(lambda V: (rear(V[:, 2]) + tsw(V[:, 0]) - V[:, 1]) * .90, .022)
    b.cut(arch_cut(sp, .026), .008, "Underbody")
    tub = [(0, -.10), (.56, -.10), (.690, .02), (.735, .60), (.745, 1.70), (.70, 2.00), (0, 2.16)]
    nc = len(b.ops)
    b.pocket(poly(sym(tub), "top", .07, lim=lambda V: V[:, 2] - .30), .62, .016, "Interior", "Interior", draft=.02)
    ng = len(b.ops)
    grille = [(0, .840), (.255, .840), (.330, .800), (.345, .640), (.315, .430), (.285, .405), (0, .405)]
    b.pocket(poly(sym(grille), "front", .035), .075, .006, "TrimBlack", "TrimBlack", axis=(.04, 1, 0))
    b.pocket(poly([(.50, .330), (.80, .345), (.79, .425), (.54, .400)], "front", .02), .07, .006, "TrimGloss", "Grille", axis=(.35, .9, 0))
    b.pocket(poly(sym([(0, .335), (.42, .335), (.40, .255), (0, .255)]), "front", .02), .07, .006, "TrimGloss", "Grille", axis=(.05, 1, 0))
    lamp = poly([(.525, .690), (.80, .700), (.855, .735), (.855, .800), (.80, .815), (.525, .800)], "front", .035)
    nl = len(b.ops)
    b.pocket(lamp, .050, .003, "TrimGloss", "TrimGloss", draft=.05, axis=(.30, .90, .10))
    nt = len(b.ops)
    b.pocket(poly([(.690, .560), (.850, .575), (.905, .640), (.900, .850), (.800, .862), (.705, .845)], "rear", .03), .035, .003, "TrimGloss", "TrimGloss", draft=.04, axis=(.40, -.9, 0))
    b.pocket(poly(sym([(0, .650), (.250, .650), (.270, .625), (.270, .485), (.250, .465), (0, .465)]), "rear", .015), .018, .005, "Paint", "Paint", draft=.05, axis=(0, -1, 0))
    c.body(b)
    c.house = lambda V: np.full(len(V), 1.)
    c.region(lambda V: pl(V[:, 1], [-1.3, -.4, .5, 2.6, 3.4, 4.06], [.33, .29, .245, .240, .24, .225], [.02] * 6) - V[:, 2], "TrimBlack")
    c.line(poly([(.98, .275), (2.10, .275), (2.20, .42), (2.22, 1.6), (.86, 1.6), (.90, .50)], "side", .07), where=lambda V, N: V[:, 0] > .70)
    c.line(poly(sym([(0, 3.93), (.33, 3.90), (.50, 3.70), (.60, 3.1), (.62, 2.42), (0, 2.52)]), "top", .06), where=lambda V, N: N[:, 2] > .3)
    c.line(poly(sym([(0, -.16), (.60, -.14), (.700, -.02), (.705, -.36), (.62, -.50), (0, -.54)]), "top", .05), w=.007, where=lambda V, N: N[:, 2] > .3)      # the roof lies under this lid
    c.line(poly(sym([(0, -.60), (.60, -.56), (.655, -.70), (.62, -1.14), (0, -1.20)]), "top", .05), where=lambda V, N: N[:, 2] > .3)
    c.rod(rpoly(tub, .07, 6)[1:-1], "top", .0075, "Chrome", nc, .002, n=8)
    c.rod(np.stack([np.linspace(.46, 2.70, 40), np.full(40, .300)], 1), "side", .011, "Chrome", None, .001, flat=.5, n=8)
    c.rod(np.stack([np.linspace(1.00, 1.22, 8), np.full(8, .855)], 1), "side", .011, "Chrome", None, .012, n=8)
    c.rod(rpoly(sym(grille), .035, 6), "front", .014, "Chrome", ng, .003, n=8, closed=True)
    if lod == 0:                                # upright bars, each a flat blade that follows the lean of the nose
        z = np.linspace(.420, .828, 9)
        for x in np.arange(0, 9) * .0385 + .0193:
            hi = .828 if x < .25 else .80
            c.rod(np.stack([np.full(9, x), np.linspace(.420, hi, 9)], 1), "front", .0085, "Chrome", ng, -.016, flat=.55, n=6)
        c.x.add(c.patch(b, lamp, nl, (.50, 3.50, .66), (.90, 4.08, .84)).both())
    else:
        c.region(poly(sym(grille), "front", .035), "Grille", only=("TrimBlack",))
    for x in (.610, .745):
        c.projector(c.on([(x, .752)], "front", nl, -.030)[0], .030)
    c.rod(G.bspline([(.535, .705), (.79, .712), (.843, .742), (.843, .790), (.79, .803), (.540, .792)], 36), "front", .0055, "DRLEmit", nl, -.006, n=6)
    c.rod(np.stack([np.linspace(.66, .80, 9), np.full(9, .718)], 1), "front", .0055, "TurnLens", nl, -.010, n=6)
    c.meta["heads"] = [.68, 3.80, .75]
    for x, m_, z0, z1 in ((.735, "TailLens", .600, .825), (.785, "TailLens", .605, .835), (.835, "TurnLens", .720, .835), (.835, "BrakeEmit", .605, .705)):
        c.rod(np.stack([np.full(12, x), np.linspace(z0, z1, 12)], 1), "rear", .0135, m_, nt, -.006, n=8)
    c.rod(np.stack([np.linspace(0, .20, 7), np.full(7, .925)], 1), "rear", .0050, "BrakeEmit", None, .001, n=6)
    c.rod(np.stack([np.linspace(.70, .86, 7), np.full(7, .588)], 1), "rear", .0070, "ReverseLens", nt, -.012, n=6)
    c.rod(np.stack([np.linspace(0, .84, 25), np.full(25, .385)], 1), "rear", .011, "Chrome", None, .001, flat=.6, n=8)
    c.rod(np.stack([np.linspace(0, .27, 9), np.full(9, .668)], 1), "rear", .008, "Chrome", None, .003, flat=.6, n=8)
    c.arches(.026)
    c.plate(.558)
    c.exhausts([(.60, .300), (.68, .300), (-.60, .300), (-.68, .300)], .036, out=.015)
    c.cab, c.man = T.cabin(.385, 1.26, .56, 2.05, .945, .66, "cap", lod)
    c.cab.add(T.bench(.36, .60, .60, lod))
    c.cab.M[c.cab.M == mid("Seat")] = mid("Vinyl"); c.cab.M[c.cab.M == mid("Vinyl2")] = mid("Vinyl")
    c.man = T.dressed(c.man, .56).add(T.passenger(.385, 1.24, .56, "long", "Shirt2", lod, arm=(.760, 1.52, 1.020)), T.passenger(-.34, .40, .60, "hair", "Shirt2", lod), T.passenger(.34, .40, .60, "long", "Shirt", lod))
    c.screen(.765, 2.42, .30, .42, .365, .070, "Chrome", .0135)
    c.x.add(T.mirror((1.000, 2.02, 1.075), (.905, 2.10, .975), "Paint", r=(.105, .045, .060), lod=lod))
    return c.finish(rim="ystar", rim_mat="Rim", dish=(.022, .028))


MODERN = dict(wedge=wedge, hyper=hyper, gt=gt, roadster=roadster, cruiser=cruiser, tourer=tourer)

if __name__ == "__main__":
    for name in sys.argv[1:] or MODERN:
        for lod in (0, 1):
            t = time.time()
            parts, meta = MODERN[name](lod)
            print("%-8s L%d %5.1fs tris %7d  LxWxH %.2f x %.2f x %.2f" % (name, lod, time.time() - t, sum(meta["tris"].values()), *meta["size"]), flush=True)
