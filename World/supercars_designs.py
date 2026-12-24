"""Five original supercar designs (numpy only). No real marque, badge or model is reproduced.
`build(design, lod)` -> (parts: dict name -> Mesh, meta: dict). Run this file to print sizes and timings."""
import os, sys, time, json, hashlib
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import supercars_geo as G
import supercars_parts as P
from supercars_geo import Mesh, Guide, Loft, Blob, smin, smax, mid, PI

PAINTS = ("Paint", "Paint2", "Carbon", "Roundel")


def rrect(cx, cy, w, h, r=.015, n=5):
    r = min(r, w / 2 - 1e-4, h / 2 - 1e-4)
    pts = []
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, PI / 2), (-1, -1, PI), (1, -1, 1.5 * PI)):
        for a in np.linspace(a0, a0 + PI / 2, n):
            pts.append((cx + sx * (w / 2 - r) + r * np.cos(a), cy + sy * (h / 2 - r) + r * np.sin(a)))
    return np.array(pts)


def rpoly(pts, r=.03, n=5):
    """Polygon with every corner rounded to radius r (quadratic arcs)."""
    P = [np.asarray(p, float) for p in pts]
    P = [p for i, p in enumerate(P) if np.linalg.norm(p - P[i - 1]) > 1e-6]
    out = []
    for i, c in enumerate(P):
        a, b = P[i - 1] - c, P[(i + 1) % len(P)] - c
        la, lb = np.linalg.norm(a), np.linalg.norm(b)
        rr = min(r, .45 * la, .45 * lb)
        A, B = c + a / la * rr, c + b / lb * rr
        for t in np.linspace(0, 1, n):
            out.append((1 - t) ** 2 * A + 2 * t * (1 - t) * c + t * t * B)
    return np.array(out)


def sym(half):
    """Mirror a half outline (x >= 0, listed top to bottom) into a full symmetric polygon."""
    h = [tuple(p) for p in half]
    return h + [(-x, y) for x, y in reversed(h)]


def side_f(p, Wf, zf, deg):
    """Plane along the body through (|x| = Wf(y), z = zf(y)), normal deg above horizontal."""
    a, y = np.radians(deg), p[..., 1]
    return (np.abs(p[..., 0]) - G.ev(Wf, y)) * np.cos(a) + (p[..., 2] - G.ev(zf, y)) * np.sin(a)


def side_cut(d, p, Wf, zf, deg, k=.03):
    """Cut the body with side_f: gives a crease line (shoulder or rocker)."""
    return smax(d, side_f(p, Wf, zf, deg), k)


def cuts(pre, tail=None, chin=None, kt=.015, kc=.02, body=None, sides=()):
    """Add a cut-off tail (y0, slope, zref) and an undercut chin (y0, z, slope) to a body field.
    Returns (dist, crease fields) for Builder.shell, which puts mesh vertices exactly on those edges."""
    fs = []
    if tail:
        fs.append((lambda p: (tail[0] - tail[1] * (p[..., 2] - tail[2])) - p[..., 1], kt))
    if chin:
        fs.append((lambda p: (p[..., 1] - chin[0]) + chin[2] * (chin[1] - p[..., 2]), kc))

    def dist(p):
        d = pre(p)
        for f, k in fs:
            d = smax(d, f(p), k)
        return d
    cr = [lambda p, f=f: f(p) - pre(p) for f, k in fs]
    return dist, cr + [lambda p, c=c: side_f(p, *c) - body.d(p) for c in sides]


def ellipse(cx, cy, rx, ry, n=48):
    a = np.linspace(0, 2 * PI, n, endpoint=False)
    return np.stack([cx + rx * np.cos(a), cy + ry * np.sin(a)], 1)


class Builder:
    def __init__(self, sp, lod):
        self.sp, self.lod, self.x, self.ymid = sp, lod, Mesh(), sp["wb"] / 2
        self.meta = dict(name=sp["name"], heads=[], plate=None, wing=None)

    def shell(self, dist, creases=()):
        sp = self.sp
        self.dist = dist
        q = dict(nr=240, step=.02, nf=44) if self.lod == 0 else dict(nr=128, step=.04, nf=22)
        m = self.m = G.shell(dist, sp["tail"] + sp["spine"][0], sp["nose"] - sp["spine"][1], sp["zc"], **q)
        for g in creases:  # vertices on the crease and 12 mm either side of it, so cut edges stay straight
            n0 = len(m.V)
            for iso in (-.012, 0., .012):
                m.split(g(m.V), iso)
            if len(m.V) > n0:
                P, N = G.project(dist, m.V[n0:])
                ok = np.linalg.norm(P - m.V[n0:], axis=1) < .006
                m.V[n0:][ok], m.N[n0:][ok] = P[ok], N[ok]
        fn, fz = m.N[m.F].mean(1)[:, 2], m.V[m.F].mean(1)[:, 2]
        m.M[(fn < -.75) & (fz < sp["zfloor"] + .08)] = mid("Underbody")

    # --- surface solvers -------------------------------------------------------------------------------------
    def ysurf(self, x, z, front=True):
        x, z = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(z, float))
        lo = np.stack([x, np.full_like(x, self.ymid), z], 1)
        hi = lo.copy()
        hi[:, 1] = self.sp["nose"] + .3 if front else self.sp["tail"] - .3
        return G.bisect(self.dist, lo, hi)

    def zsurf(self, x, y):
        x, y = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float))
        lo = np.stack([x, y, np.full_like(x, self.sp["zc"])], 1)
        hi = lo.copy()
        hi[:, 2] = 1.8
        return G.bisect(self.dist, lo, hi)

    def xsurf(self, y, z, xin):
        lo = np.stack([np.full_like(y, xin), y, z], 1)
        hi = lo.copy()
        hi[:, 0] = self.sp["half"] + .25
        ins = self.dist(lo) < 0
        p = G.bisect(self.dist, lo, hi)
        return np.where(ins, p[:, 0], xin)

    # --- fields ----------------------------------------------------------------------------------------------
    def fv(self, poly, view, side=0, r=.03):
        """Field of an outline drawn in a view: top (|x|, y), front/rear (|x|, z), side (y, z). r rounds corners."""
        pl = rpoly(poly, r) if r else np.asarray(poly, float)
        ymid, nose, tail = self.ymid, self.sp["nose"], self.sp["tail"]

        def fn(V, N):
            ax = np.abs(V[:, 0])
            if view == "top":
                Q, ok = np.stack([ax, V[:, 1]], 1), N[:, 2] > 0.
            elif view == "front":
                Q, ok = np.stack([ax, V[:, 2]], 1), V[:, 1] > nose - 1.0
            elif view == "rear":
                Q, ok = np.stack([ax, V[:, 2]], 1), V[:, 1] < tail + .5
            else:
                Q, ok = V[:, 1:3], ax > .2
            if side:
                ok = ok & (V[:, 0] * side > 0)
            return np.where(ok, G.sdf_poly(pl, Q), -.08)
        return fn

    # --- features --------------------------------------------------------------------------------------------
    def lower(self, zs, mat="Carbon"):
        self.m.region(lambda V, N: zs(V[:, 1]) - V[:, 2], mat, only=("Paint",))

    def pane(self, fn, frit=.02):
        self.m.region(fn, "GlassFrit", only=("Paint",))
        self.m.region(lambda V, N: fn(V, N) - frit, "Glass", only=("GlassFrit",))

    def glazing(self, dlo, bands, zlow, wc, nxa=.45, nxb=.70):
        """Side glass from a side-view outline; windscreen/backlight from plan bands (y0, y1, bow0, bow1)."""
        fd = self.fv(dlo, "side", r=.05) if dlo is not None else None

        def f(V, N):
            nx, x2, y = np.abs(N[:, 0]), V[:, 0] ** 2, V[:, 1]
            a = np.full(len(V), -.08)
            if fd is not None:
                a = np.minimum(fd(V, N), (nx - nxb) * .25)
            cab = np.minimum(V[:, 2] - zlow(y), wc(y) - np.abs(V[:, 0]))
            for y0, y1, b0, b1 in bands:
                b = np.minimum.reduce([y - (y0 + b0 * x2), (y1 + b1 * x2) - y, (nxa - nx) * .25, cab])
                a = np.maximum(a, b)
            return a
        self.pane(f)

    def canopy(self, zlow, wc, y0, y1, mat="GlassFrit"):
        """Paint the whole cabin above the shoulders gloss black (floating-roof look)."""
        self.m.region(lambda V, N: np.minimum.reduce([V[:, 2] - zlow(V[:, 1]), wc(V[:, 1]) - np.abs(V[:, 0]), V[:, 1] - y0, y1 - V[:, 1]]),
                      mat, only=("Paint",))

    def gap(self, poly, view, where=None, r=.04, only=("Paint", "Paint2", "Roundel")):
        if self.lod == 0:
            self.m.groove(self.fv(poly, view, r=r), only=only, where=where)

    def opening(self, poly, view, depth=.08, axis=(0, -1, 0), mat="Grille", wall=.014, side=0, r=.03,
                only=PAINTS + ("TrimBlack",)):
        fn = self.fv(poly, view, side=side, r=r)
        if self.lod:
            self.m.region(fn, mat, only=only)
        else:
            self.m.recess(fn, depth, axis, wall, mat, "TrimBlack", only=only)

    def lamp(self, poly, view, depth=.05, axis=(0, -1, 0), units=(), drl=(.004, .016), r=.02, emit="HeadEmit", drl_dir=None):
        """Clear lens cut from the body, a sunk housing behind it, a DRL band round its edge and round units."""
        fn, m = self.fv(poly, view, r=r), self.m
        axis = G.unit(axis)
        if self.lod:
            m.region(fn, "DRLEmit" if drl else "LampHousing", only=PAINTS)
            m.region(lambda V, N: fn(V, N) - (drl[1] if drl else .01), emit, only=("DRLEmit", "LampHousing"))
            return
        f = m.region(fn, "LampLens", only=PAINTS)
        sel = (m.M == mid("LampLens")) & (m.fmean(f) > 0)
        h, vid = m.sub(sel)
        hf = f[vid]
        if drl:
            hf = h.split(hf, drl[0])
            hf = h.split(hf, drl[1])
        h.setmat("LampHousing")
        if drl:
            fm = h.fmean(hf)
            band = (fm > drl[0]) & (fm < drl[1])
            if drl_dir is not None:  # light blade along one side of the lamp only
                c = h.V[h.F].mean(1)
                Q = np.stack([np.abs(c[:, 0]), c[:, 1] if view == "top" else c[:, 2]], 1) - rpoly(poly, r or .001).mean(0)
                band &= (Q * G.unit(drl_dir)).sum(1) > 0
            h.M[band] = mid("DRLEmit")
        h.V = h.V + axis * (depth * G.smoothstep(0., .035, hf))[:, None]
        m.add(h)
        for u, v, rr in units:
            p = (self.zsurf(u, v) if view == "top" else self.ysurf(u, v, view == "front"))[0] + axis * depth * .8
            self.x.add(P.lamp_unit(p, rr, view != "rear", emit, depth=.02).both())
        if view != "rear" and units:
            self.meta["heads"] = [float(units[0][0]), float(p[1]), float(p[2])]

    def unit(self, x, z, r, front=True, emit="HeadEmit", ring="Chrome", sink=.004):
        p = self.ysurf(x, z, front)[0]
        p[1] += -sink if front else sink
        u = P.lamp_unit(p, r, front, emit, ring)
        self.x.add(u.both() if x > 1e-6 else u)
        return p

    def tail(self, poly, turn_x=None, r=.012, view="rear", bezel=.012):
        fn = self.fv(poly, view, r=r)
        if bezel:
            self.m.region(lambda V, N: fn(V, N) + bezel, "GlassFrit", only=PAINTS)
        self.m.region(fn, "TailLens", only=PAINTS + ("TrimBlack", "GlassFrit"))
        if turn_x is not None:
            self.m.region(lambda V, N: np.abs(V[:, 0]) - turn_x, "TurnLens", only=("TailLens",))

    def plate(self, z, w=.52, h=.11):
        y = self.ysurf(0., z, False)[0][1] - .008
        self.x.add(G.grid(np.array([[(-w / 2, y, z - h / 2), (w / 2, y, z - h / 2)], [(-w / 2, y, z + h / 2), (w / 2, y, z + h / 2)]]),
                          "Plate", N=np.tile([0., -1., 0.], (2, 2, 1)), orient=False))
        self.x.add(G.blob((0, y + .007, z), (w / 2 + .01, .006, h / 2 + .01), "TrimBlack", e=6., n=(8, 16)))
        self.meta["plate"] = [0., float(z)]

    def exhausts(self, pts, r=.045, out=.03):
        for x, z in pts:
            y = self.ysurf(x, z, False)[0][1]
            self.x.add(P.exhaust((x, y, z), r, out=out))

    def diffuser(self, w, z0, z1, depth=.14, fins=5):
        """Black recess low in the tail with vertical strakes inside it."""
        zc = (z0 + z1) / 2
        self.opening(rrect(0, zc, w, z1 - z0, .03), "rear", depth=depth, axis=(0, 1, 0), mat="Underbody", r=0)
        if self.lod == 0:
            xs = np.linspace(-w / 2, w / 2, fins + 2)[1:-1]
            ys = self.ysurf(np.abs(xs), np.full(len(xs), zc), False)[:, 1]
            for x, y in zip(xs, ys):
                self.x.add(G.blob((x, y + depth / 2 + .004, zc), (.005, depth / 2, (z1 - z0) / 2 - .004), "Carbon", e=6., n=(8, 14)))

    def splitter(self, body, y0, ext=.035, z=(.07, .095), inset=.0, mat="Carbon"):
        ys = np.concatenate([np.linspace(y0, self.sp["nose"] - .25, 8), self.sp["nose"] + ext - .25 * (1 - np.linspace(0, 1, 26)) ** 2])
        self.x.add(P.slab(ys, body.plan(ys - ext) - inset, z[0], z[1], mat))

    def cabin(self, sx, ys, zs, yd, zd, wd, driver="helmet"):
        top = np.array([[-sx, ys - .19, zs + .64 + .135]])
        self.meta["head_clear"] = float(-self.dist(top)[0])
        self.x.add(P.cabin(sx, ys, zs, yd, zd, wd, driver, self.lod))

    def arches(self, gap=.045, lip="Paint"):
        sp, m, lod = self.sp, self.m, self.lod
        for yw, xw, (R, w, Rr) in ((sp["wb"], sp["xf"], sp["tyre_f"]), (0., sp["xr"], sp["tyre_r"])):
            Ra, xin = R + gap, xw - w / 2 - .05
            m.drop(lambda V, N: np.minimum(Ra - np.hypot(V[:, 1] - yw, V[:, 2] - R), np.abs(V[:, 0]) - xin))
            th = np.linspace(-.6, PI + .6, 56 if lod == 0 else 14)
            yy, zz = yw + Ra * np.cos(th), R + Ra * np.sin(th)
            xo = self.xsurf(yy, zz, xin)
            rad = np.stack([np.zeros_like(th), np.cos(th), np.sin(th)], 1)
            A = np.stack([np.full_like(th, xin), yy, zz], 1) + rad * .004
            B = np.stack([xo, yy, zz], 1) + rad * .004
            part = G.grid(np.stack([A, B], 1), "Underbody", N=np.stack([-rad, -rad], 1), orient=False)
            C = np.tile([xin, yw, R], (len(th), 1))
            part.add(G.grid(np.stack([C, A], 1), "Underbody", N=np.tile([1., 0, 0], (len(th), 2, 1)), orient=False))
            ok = xo > xin + .03
            runs = np.split(np.arange(len(th)), np.where(np.diff(ok.astype(int)) != 0)[0] + 1)
            run = max((r_ for r_ in runs if ok[r_[0]]), key=len, default=[])
            if lod == 0 and lip and len(run) > 3:
                part.add(G.tube(np.stack([xo - .004, yy, zz], 1)[run], .007, lip, n=6))
            self.x.add(part.both())

    def finish(self, rim="twin5", rim_mat="Rim", dish=(.03, .06), wing=None):
        sp = self.sp
        parts = {"body": self.m.add(self.x).compact()}
        for tag, (R, w, Rr), ds, ang in (("f", sp["tyre_f"], dish[0], PI), ("r", sp["tyre_r"], dish[1], 0.)):
            parts["wheel_" + tag], info = P.wheel(R, w, Rr, rim, rim_mat, self.lod, dish=ds)
            parts["caliper_" + tag] = P.caliper(info["Rd"], info["ad"], ang, self.lod)
        if wing is not None:
            parts["wing"] = wing
        zf, zr = sp["tyre_f"][0] - .006, sp["tyre_r"][0] - .006
        V = parts["body"].V
        self.meta.update(hubs=dict(FL=[-sp["xf"], sp["wb"], zf], FR=[sp["xf"], sp["wb"], zf], RL=[-sp["xr"], 0., zr], RR=[sp["xr"], 0., zr]),
                         radius=[sp["tyre_f"][0], sp["tyre_r"][0]], wb=sp["wb"],
                         size=[float(V[:, 1].max() - V[:, 1].min()), float(2 * np.abs(V[:, 0]).max()), float(V[:, 2].max())],
                         nose=float(V[:, 1].max()), tail=float(V[:, 1].min()),
                         tris={k: int(len(v.F)) for k, v in parts.items()})
        if not self.meta["heads"]:
            self.meta["heads"] = [.65, sp["nose"] - .4, .6]
        return parts, self.meta


INWARD = lambda V: -np.sign(V[:, :1]) * np.array([[1., 0, 0]])


def _doors(b, y0, y1, zsill, zbelt, lean=.14):
    b.gap([(y0, zsill), (y1, zsill), (y1 + lean, zbelt), (y1 + lean, 1.5), (y0 - .03, 1.5)], "side",
          where=lambda V, N: V[:, 2] < zbelt)


# =============================================================================================================
def wedge(lod):
    """Low mid-engine wedge: cab forward, short nose, black canopy, long deck with glass engine cover, side scoops."""
    sp = dict(name="wedge", wb=2.66, nose=3.68, tail=-.89, half=.995, xf=.825, xr=.815, tyre_f=(.340, .245, .254),
              tyre_r=(.364, .325, .267), zc=.40, zfloor=.10, spine=(.45, .5))
    b = Builder(sp, lod)
    Wg = Guide([(-.95, .93), (-.3, .985), (.3, .99), (1.0, .955), (1.6, .935), (2.3, .955), (2.9, .96), (3.3, .94), (3.68, .88)])
    zt = Guide([(-.95, .87), (-.3, .90), (.4, .91), (1.2, .86), (2.0, .77), (2.66, .66), (3.2, .55), (3.68, .45)])
    zm = Guide([(-.95, .58), (0, .56), (1.3, .50), (2.66, .45), (3.68, .36)])
    zb = Guide([(-.95, .17), (-.35, .12), (.5, .10), (3.0, .10), (3.68, .15)])
    body = Loft(-.95, 3.68, Wg, zt, zm, zb, pt=4.2, pb=5., capf=(.6, 2.6), capr=(.25, 4.), sidef=(.2, 2.2), sider=(.05, 2.))
    Wc = Guide([(-.4, .50), (.2, .64), (.9, .75), (1.5, .78), (2.1, .74), (2.8, .62)])
    roof = Guide([(-.4, .88), (.2, 1.0), (.8, 1.10), (1.35, 1.14), (1.75, 1.11), (2.2, .985), (2.8, .70)])
    cab = Loft(-.4, 2.8, Wc, roof, .60, .30, pt=2.8, pb=2., capf=(.55, 2.2), capr=(.5, 2.2))
    ff, rf = Blob((.80, 2.66, .50), (.20, .80, .25), e=2.6), Blob((.79, 0., .56), (.205, .82, .29), e=2.6)
    sc = Blob((1.06, 1.15, .50), (.10, .78, .15), e=3.)
    S = [(lambda y: Wg(y) - .09, lambda y: zt(y) - .015, 38), (Wg, lambda y: zm(y) - .08, -10)]

    def dist(p):
        d = side_cut(side_cut(body.d(p), p, *S[0]), p, *S[1])
        d = smin(smin(smin(d, cab.d(p), .05), ff.d(p), .07), rf.d(p), .07)
        return smax(d, -sc.d(p), .04)
    b.shell(*cuts(dist, tail=(-.845, .08, .3), chin=(3.65, .37, .7), body=body, sides=S))
    b.lower(Guide([(-.95, .34), (-.4, .26), (1.0, .27), (2.0, .22), (3.0, .17), (3.68, .155)]))
    zl = lambda y: zt(y) + .035
    b.glazing([(.55, .86), (2.45, .74), (2.2, 1.02), (1.6, 1.25), (.75, 1.25)], [(1.70, 2.62, -.10, -.45)], zl, Wc)
    b.pane(b.fv(rrect(0, .24, .70, .74, .10), "top", r=0))
    b.canopy(zl, Wc, -.2, 2.8)
    b.lamp([(.60, 3.37), (.74, 3.31), (.88, 3.02), (.85, 2.92), (.70, 3.12), (.58, 3.28)], "top", depth=.04, axis=(0, -.5, -.85),
           units=[(.77, 3.08, .022), (.68, 3.22, .022)], drl_dir=(-1, -.2))
    b.opening([(.46, .17), (.88, .19), (.90, .34), (.50, .31)], "front", depth=.09)
    b.opening(rrect(0, .215, .72, .09, .03), "front", depth=.07, r=0)
    b.opening([(.50, .40), (.98, .37), (1.20, .50), (1.02, .68), (.56, .62)], "side", depth=.06, axis=INWARD)
    b.opening(rrect(0, .56, 1.44, .15, .04), "rear", depth=.05, axis=(0, 1, 0), r=0)
    b.tail([(.34, .70), (.92, .70), (.95, .745), (.34, .745)], turn_x=.80)
    _doors(b, 1.02, 2.20, .27, .80)
    b.gap(sym([(0, 3.30), (.50, 3.28), (.62, 2.95), (.64, 2.72), (0, 2.74)]), "top", r=.06)
    b.diffuser(1.40, .17, .31, depth=.14, fins=6)
    b.arches(.045)
    b.plate(.41)
    b.exhausts([(-.17, .56), (.17, .56)], .05, out=.02)
    b.splitter(body, 2.75, ext=.04, z=(.075, .10))
    b.cabin(.34, 1.22, .25, 2.05, .74, .62, "cap")
    b.x.add(P.mirror((.92, 2.12, .90), (.80, 2.20, .845), "Carbon", (.07, .035, .042)))
    return b.finish("twin5", "RimDark")


def gt(lod):
    """Long-nose front-engine GT: cabin set back, fastback tail, wide mouth, bonnet bulge and vents."""
    sp = dict(name="gt", wb=2.74, nose=3.64, tail=-1.06, half=.98, xf=.81, xr=.80, tyre_f=(.345, .265, .254),
              tyre_r=(.358, .305, .267), zc=.42, zfloor=.12, spine=(.5, .5))
    b = Builder(sp, lod)
    Wg = Guide([(-1.12, .88), (-.4, .965), (.1, .975), (.9, .93), (1.5, .905), (2.4, .945), (2.9, .955), (3.3, .93), (3.64, .86)])
    zt = Guide([(-1.12, .82), (-.5, .90), (.2, .93), (1.0, .90), (1.6, .90), (2.2, .87), (2.74, .82), (3.2, .74), (3.64, .62)])
    zm = Guide([(-1.12, .60), (0, .58), (1.4, .55), (2.74, .52), (3.64, .47)])
    zb = Guide([(-1.12, .19), (-.5, .14), (.3, .12), (3.1, .12), (3.64, .19)])
    body = Loft(-1.12, 3.64, Wg, zt, zm, zb, pt=3.8, pb=4.5, capf=(.6, 2.4), capr=(.45, 2.8), sidef=(.25, 2.2), sider=(.08, 2.))
    Wc = Guide([(-1.0, .50), (-.4, .69), (.4, .78), (1.1, .77), (1.85, .66)])
    roof = Guide([(-1.0, .84), (-.55, 1.03), (0, 1.21), (.5, 1.29), (.9, 1.27), (1.3, 1.15), (1.85, .86)])
    cab = Loft(-1.0, 1.85, Wc, roof, .64, .30, pt=3.0, pb=2., capf=(.45, 2.2), capr=(.5, 2.2))
    ff, rf = Blob((.785, 2.74, .52), (.195, .72, .315), e=2.5), Blob((.765, 0., .58), (.205, .78, .33), e=2.5)
    bulge = Blob((0, 2.45, .70), (.32, .85, .185), e=2.8, sym=False)
    S = [(lambda y: Wg(y) - .06, lambda y: zt(y) - .012, 32), (Wg, lambda y: zm(y) - .10, -9)]

    def dist(p):
        d = side_cut(side_cut(body.d(p), p, *S[0]), p, *S[1])
        d = smin(smin(smin(d, cab.d(p), .05), ff.d(p), .07), rf.d(p), .07)
        d = smin(d, bulge.d(p), .08)
        return d
    b.shell(*cuts(dist, tail=(-1.00, .12, .3), chin=(3.62, .46, .45), body=body, sides=S))
    b.lower(Guide([(-1.12, .33), (-.5, .26), (3.1, .225), (3.64, .27)]))
    b.glazing([(-.42, .92), (1.50, .875), (1.30, 1.07), (1.0, 1.35), (.1, 1.35), (-.2, 1.2)],
              [(.95, 1.72, -.10, -.40), (-.85, -.05, .35, .10)], lambda y: zt(y) + .035, Wc, nxa=.36, nxb=.76)
    b.lamp([(.56, 3.31), (.72, 3.28), (.87, 3.02), (.85, 2.86), (.74, 2.90), (.62, 3.10)], "top", depth=.045, axis=(0, -.5, -.85),
           units=[(.68, 3.20, .028), (.78, 3.00, .022)], drl_dir=(-1, -.3))
    b.opening(sym([(0, .51), (.50, .51), (.56, .40), (.44, .27), (0, .27)]), "front", depth=.10, r=.05)
    b.opening([(.62, .24), (.86, .27), (.86, .36), (.66, .34)], "front", depth=.06, r=.02)
    b.opening(rrect(.36, 2.05, .13, .34, .04), "top", depth=.03, axis=(0, 0, -1), r=0)
    b.opening([(1.98, .46), (2.26, .46), (2.30, .66), (2.03, .62)], "side", depth=.03, axis=INWARD, r=.02)
    b.tail([(.30, .72), (.84, .72), (.90, .745), (.84, .77), (.30, .77)], turn_x=.74)
    _doors(b, .55, 1.80, .25, .885)
    b.gap(sym([(0, 3.30), (.55, 3.26), (.70, 2.9), (.74, 1.95), (0, 1.88)]), "top", r=.08)
    b.diffuser(1.30, .18, .31, depth=.12, fins=4)
    b.arches(.048)
    b.opening(rrect(0, .55, .56, .14, .02), "rear", depth=.012, axis=(0, 1, 0), mat="TrimBlack", r=0, wall=.008)
    b.plate(.55)
    b.exhausts([(-.50, .245), (-.37, .245), (.37, .245), (.50, .245)], .042, out=.0)
    b.splitter(body, 2.8, ext=.02, z=(.10, .12))
    b.cabin(.36, .50, .31, 1.25, .84, .66, "cap")
    b.x.add(P.mirror((.93, 1.52, .99), (.80, 1.60, .915), "Paint", (.075, .04, .045)))
    return b.finish("ten", "Rim")


def roadster(lod):
    """Open two-seater: front-mid engine, low screen, twin fairings behind the seats, round tail lamps."""
    sp = dict(name="roadster", wb=2.56, nose=3.48, tail=-.92, half=.96, xf=.805, xr=.795, tyre_f=(.327, .245, .241),
              tyre_r=(.343, .295, .254), zc=.40, zfloor=.11, spine=(.5, .5))
    b = Builder(sp, lod)
    Wg = Guide([(-.92, .86), (-.3, .95), (.1, .955), (.9, .915), (1.5, .895), (2.2, .93), (2.7, .935), (3.1, .915), (3.48, .85)])
    zt = Guide([(-.92, .74), (-.4, .84), (.2, .87), (.9, .86), (1.5, .86), (2.0, .83), (2.56, .77), (3.0, .69), (3.48, .57)])
    zm = Guide([(-.92, .58), (0, .56), (1.3, .52), (2.56, .50), (3.48, .46)])
    zb = Guide([(-.92, .27), (-.45, .15), (.3, .11), (3.0, .11), (3.48, .18)])
    body = Loft(-.92, 3.48, Wg, zt, zm, zb, pt=3.4, pb=4.5, capf=(.55, 2.5), capr=(.45, 2.6), sidef=(.25, 2.2), sider=(.2, 2.4))
    ff, rf = Blob((.78, 2.56, .50), (.20, .76, .30), e=2.4), Blob((.75, 0., .55), (.205, .74, .32), e=2.4)
    hump = Blob((.37, .22, .82), (.23, .62, .16))
    S = [(Wg, lambda y: zm(y) - .10, -9)]

    def dist(p):
        d = side_cut(body.d(p), p, *S[0])
        d = smin(smin(d, ff.d(p), .08), rf.d(p), .08)
        return smin(d, hump.d(p), .06)
    b.shell(*cuts(dist, chin=(3.46, .45, .4), body=body, sides=S))
    b.lower(Guide([(-.92, .34), (-.45, .24), (3.0, .215), (3.48, .26)]))
    cock = b.fv(sym([(0, .68), (.60, .68), (.72, 1.0), (.70, 1.50), (0, 1.64)]), "top", r=.14)
    if lod == 0:
        b.m.recess(cock, .50, (0, 0, -1), .02, "Interior", "Interior", only=("Paint",))
    else:
        b.m.region(cock, "Interior", only=("Paint",))
    b.lamp([(.62, .52), (.80, .55), (.86, .66), (.76, .71), (.63, .63)], "front", depth=.055, units=[(.745, .62, .036), (.675, .58, .022)], r=.03, drl_dir=(-.3, 1))
    b.opening(sym([(0, .45), (.46, .45), (.55, .36), (.46, .27), (0, .26)]), "front", depth=.10, r=.05)
    b.opening([(.64, .23), (.84, .26), (.84, .33), (.66, .32)], "front", depth=.05, r=.02)
    b.opening([(1.95, .44), (2.2, .44), (2.22, .62), (1.98, .58)], "side", depth=.03, axis=INWARD, r=.02)
    b.tail(ellipse(.78, .63, .062, .062), r=0)
    b.m.region(b.fv(ellipse(.615, .625, .05, .05), "rear", r=0), "TurnLens", only=PAINTS)
    _doors(b, .72, 1.72, .24, .84)
    b.gap(sym([(0, 3.16), (.52, 3.12), (.66, 2.8), (.70, 1.86), (0, 1.80)]), "top", r=.08)
    b.arches(.048)
    b.opening(rrect(0, .50, .56, .14, .02), "rear", depth=.012, axis=(0, 1, 0), mat="TrimBlack", r=0, wall=.008)
    b.plate(.50)
    b.exhausts([(-.33, .29), (.33, .29)], .05)
    b.splitter(body, 2.7, ext=.02, z=(.09, .11))
    b.cabin(.35, 1.0, .43, 1.52, .80, .60, "cap")
    if lod == 0:
        for x, r in ((.78, .068), (.615, .056)):
            p = b.ysurf(x, .63, False)[0]
            b.x.add(G.lathe([(p[1] + .01, r + .012), (p[1] - .006, r + .010), (p[1] - .008, r)], "Chrome", 28, "y").moved(t=(x, 0, .63 if x > .7 else .625)).both())
    # windscreen: curved glass with a dark frame, leaning back
    u = np.linspace(-1, 1, 25)[None]
    v = np.linspace(0, 1, 7)[:, None]
    xs = u * (.71 - .08 * v)
    yb = 1.72 - .26 * u ** 2 - .36 * v
    z0 = b.zsurf(np.abs(xs[0]) * .98, yb[0])[:, 2] - .01
    Pw = np.stack([xs, yb + 0 * u, z0[None] + (.325 - .02 * u ** 2) * v], -1)
    b.x.add(G.grid(Pw, "Glass", orient=False))
    b.x.add(G.tube(np.concatenate([Pw[:, 0], Pw[-1], Pw[::-1, -1]]), .011, "TrimBlack", n=6))
    b.x.add(G.tube(Pw[0], .012, "TrimBlack", n=6))
    for sg in (-1, 1):
        a = np.linspace(0, PI, 12)
        b.x.add(G.tube(np.stack([sg * .35 + .16 * np.cos(a), np.full(12, .74), .86 + .15 * np.sin(a)], 1), .016, "Chrome", n=8))
    b.x.add(P.mirror((.92, 1.58, .94), (.80, 1.62, .885), "Paint", (.07, .038, .042)))
    return b.finish("ystar", "Rim")


def hyper(lod):
    """Hypercar: teardrop canopy between tall separate wings, full-width light bar, active rear wing on struts."""
    sp = dict(name="hyper", wb=2.72, nose=3.80, tail=-.93, half=1.02, xf=.855, xr=.825, tyre_f=(.347, .265, .254),
              tyre_r=(.367, .335, .267), zc=.33, zfloor=.09, spine=(.45, .5))
    b = Builder(sp, lod)
    Wg = Guide([(-1.0, .97), (-.3, 1.015), (.3, 1.02), (1.0, .97), (1.6, .95), (2.4, .985), (2.9, .99), (3.4, .96), (3.8, .90)])
    zt = Guide([(-1.0, .70), (-.3, .74), (.5, .76), (1.3, .72), (2.0, .66), (2.72, .58), (3.3, .48), (3.8, .40)])
    zm = Guide([(-1.0, .54), (0, .52), (1.3, .46), (2.72, .42), (3.8, .34)])
    zb = Guide([(-1.0, .16), (-.35, .11), (.5, .09), (3.2, .09), (3.8, .13)])
    body = Loft(-1.0, 3.80, Wg, zt, zm, zb, pt=4.2, pb=5., capf=(.65, 2.8), capr=(.2, 4.), sidef=(.2, 2.2), sider=(.05, 2.))
    Wc = Guide([(-.9, .28), (-.3, .40), (.5, .58), (1.2, .68), (1.7, .69), (2.2, .65), (2.85, .52)])
    roof = Guide([(-.94, .70), (-.5, .80), (.1, .95), (.8, 1.07), (1.4, 1.12), (1.8, 1.08), (2.3, .90), (2.85, .62)])
    cab = Loft(-.94, 2.85, Wc, roof, .50, .25, pt=2.6, pb=2., capf=(.6, 2.1), capr=(.3, 2.))
    ff, rf = Blob((.85, 2.72, .47), (.195, .88, .29), e=3.), Blob((.815, 0., .50), (.21, 1.0, .345), e=3.)
    sc = Blob((1.08, 1.55, .42), (.12, .80, .17), e=3.)
    S = [(lambda y: Wg(y) - .12, lambda y: zt(y) - .01, 45), (Wg, lambda y: zm(y) - .08, -10)]

    def dist(p):
        d = side_cut(side_cut(body.d(p), p, *S[0]), p, *S[1])
        d = smin(smin(smin(d, cab.d(p), .05), ff.d(p), .06), rf.d(p), .06)
        d = smax(d, -sc.d(p), .04)
        return d
    b.shell(*cuts(dist, tail=(-.90, .06, .3), chin=(3.77, .35, .7), body=body, sides=S))
    b.lower(Guide([(-1.0, .37), (-.4, .29), (1.4, .30), (2.2, .25), (3.1, .16), (3.8, .14)]))
    zl = lambda y: zt(y) + .035
    b.glazing([(.72, .82), (2.48, .64), (2.3, .90), (1.75, 1.2), (.95, 1.2)], [(1.78, 2.70, -.10, -.50)], zl, Wc)
    b.pane(b.fv(rrect(0, .45, .50, .80, .10), "top", r=0))
    b.canopy(zl, Wc, -.5, 2.85)
    b.lamp([(.50, 3.52), (.82, 3.42), (.86, 3.30), (.56, 3.42)], "top", depth=.03, axis=(0, -.5, -.85),
           units=[(.60, 3.45, .014), (.68, 3.42, .014), (.76, 3.39, .014)], drl=(.003, .012), r=.01, drl_dir=(-.3, -1))
    b.opening([(.38, .15), (.88, .17), (.92, .33), (.44, .31)], "front", depth=.10)
    b.opening(rrect(0, .20, .62, .08, .03), "front", depth=.07, r=0)
    b.opening([(.42, .33), (.95, .30), (1.18, .46), (1.0, .64), (.50, .58)], "side", depth=.06, axis=INWARD)
    b.opening(rrect(0, .52, 1.56, .17, .04), "rear", depth=.06, axis=(0, 1, 0), r=0)
    b.tail(sym([(0, .69), (.93, .69), (.955, .672), (.93, .655), (0, .655)]), turn_x=.80, r=.006)
    _doors(b, 1.0, 2.25, .31, .72)
    b.gap(sym([(0, 3.45), (.42, 3.42), (.56, 3.0), (.58, 2.78), (0, 2.80)]), "top", r=.06)
    b.diffuser(1.60, .16, .36, depth=.18, fins=7)
    b.arches(.045, lip="TrimBlack")
    b.exhausts([(0, .545), (-.10, .50), (.10, .50)], .04, out=.01)
    b.splitter(body, 2.8, ext=.05, z=(.055, .08))
    b.cabin(.31, 1.25, .24, 2.05, .66, .52, "helmet")
    b.x.add(P.mirror((.97, 2.10, .86), (.74, 2.2, .77), "Carbon", (.07, .035, .04)))
    hy, hz = -.72, .93
    for sg in (-1, 1):
        b.x.add(G.tube([(sg * .40, hy, .60), (sg * .40, hy, hz - .05)], .026, "Carbon", n=10))
    w = P.wing(1.90, .36, lod=lod, endplate=(.17, .07))
    for sg in (-1, 1):
        w.add(G.tube([(sg * .40, 0, -.30), (sg * .40, 0, -.01)], .015, "Chrome", n=8))
    b.meta["wing"] = dict(hinge=[0., hy, hz], lift=.15, angle=[.06, .80])
    return b.finish("turbine", "RimDark", wing=w)


def classic(lod):
    """1960s-style endurance racer: voluptuous wings, oval mouth, faired-in yellow lamps, Kamm tail, wire wheels."""
    sp = dict(name="classic", wb=2.40, nose=3.26, tail=-.92, half=.85, xf=.70, xr=.705, tyre_f=(.315, .205, .19),
              tyre_r=(.330, .245, .19), zc=.42, zfloor=.13, spine=(.5, .55))
    b = Builder(sp, lod)
    Wg = Guide([(-.92, .74), (-.3, .84), (.1, .85), (.9, .80), (1.5, .78), (2.1, .82), (2.5, .83), (2.9, .78), (3.26, .62)])
    zt = Guide([(-.92, .84), (-.4, .84), (.3, .82), (1.0, .78), (1.45, .78), (2.0, .76), (2.4, .72), (2.9, .62), (3.26, .50)])
    zm = Guide([(-.92, .56), (0, .52), (1.2, .48), (2.4, .47), (3.26, .42)])
    zb = Guide([(-.92, .26), (-.4, .16), (.3, .13), (2.9, .13), (3.26, .22)])
    body = Loft(-.92, 3.26, Wg, zt, zm, zb, pt=2.7, pb=3.2, capf=(.75, 2.1), capr=(.25, 3.2), sidef=(.4, 2.), sider=(.1, 3.))
    Wc = Guide([(-.85, .40), (-.2, .58), (.5, .68), (1.0, .67), (1.55, .56)])
    roof = Guide([(-.85, .82), (-.4, .88), (.1, .98), (.5, 1.04), (.85, 1.03), (1.15, .96), (1.55, .76)])
    cab = Loft(-.85, 1.55, Wc, roof, .56, .30, pt=2.5, pb=2., capf=(.45, 2.1), capr=(.4, 2.1))
    ff, rf = Blob((.67, 2.40, .50), (.19, .72, .30), e=2.2), Blob((.66, 0., .52), (.20, .72, .36), e=2.2)

    def dist(p):
        d = smin(smin(smin(body.d(p), cab.d(p), .05), ff.d(p), .12), rf.d(p), .12)
        return d
    b.shell(*cuts(dist, tail=(-.86, .10, .3), kt=.02))
    m = b.m
    m.region(lambda V, N: np.where(N[:, 2] > .15, np.minimum(np.abs(V[:, 0]) - .035, .17 - np.abs(V[:, 0])), -.05), "Paint2", only=("Paint",))
    yc, zc_, rr = 1.62, .50, .215
    seven = np.array([(-.085, .12), (.09, .12), (.09, .075), (-.005, -.13), (-.06, -.13), (.035, .075), (-.085, .075)])
    m.region(lambda V, N: np.where(np.abs(V[:, 0]) > .3, rr - np.hypot(V[:, 1] - yc, V[:, 2] - zc_), -.05), "Roundel", only=("Paint", "Paint2"))
    m.region(lambda V, N: G.sdf_poly(seven, np.stack([np.sign(V[:, 0]) * (V[:, 1] - yc), V[:, 2] - zc_], 1)), "RoundelNum", only=("Roundel",))
    yh = 2.55
    m.region(lambda V, N: np.where(N[:, 2] > .3, .20 - np.hypot(V[:, 0], V[:, 1] - yh), -.05), "Roundel", only=("Paint", "Paint2"))
    m.region(lambda V, N: np.where(N[:, 2] > .3, G.sdf_poly(seven, np.stack([-V[:, 0], -(V[:, 1] - yh)], 1)), -.05), "RoundelNum", only=("Roundel",))
    b.glazing([(.12, .815), (1.30, .79), (1.2, .92), (.9, 1.12), (.25, 1.12)],
              [(.80, 1.42, -.10, -.45), (-.55, .0, .40, .10)], lambda y: zt(y) + .035, Wc, nxa=.34, nxb=.50)
    b.lamp(ellipse(.60, .62, .085, .095), "front", depth=.07, units=[(.60, .62, .066)], drl=None, r=0)
    b.opening(ellipse(0, .42, .30, .085), "front", depth=.15, r=0)
    _doors(b, .30, 1.30, .22, .79, lean=.10)
    b.gap(sym([(0, 2.95), (.40, 2.90), (.50, 2.5), (.52, 1.56), (0, 1.52)]), "top", r=.08)
    b.arches(.06)
    b.unit(.43, .37, .045)
    b.unit(.60, .46, .022, emit="TurnLens")
    b.unit(.62, .64, .05, front=False, emit="TailLens")
    b.unit(.49, .64, .038, front=False, emit="TurnLens")
    b.exhausts([(-.24, .30), (-.12, .30), (.12, .30), (.24, .30)], .03, out=.07)
    p = b.zsurf(.50, -.42)[0]
    b.x.add(G.lathe([(p[2] - .01, .05), (p[2] + .012, .05), (p[2] + .016, .042), (p[2] + .016, 0.)], "Chrome", 24, "z").moved(t=(-.50, -.42, 0)))
    b.cabin(.30, .42, .17, 1.05, .74, .52, "helmet")
    b.x.add(P.mirror((.70, 1.32, .90), (.62, 1.36, .80), "Chrome", (.05, .03, .045)))
    return b.finish("wire", "Chrome", dish=(.02, .03))


DESIGNS = dict(wedge=wedge, gt=gt, roadster=roadster, hyper=hyper, classic=classic)


def _stamp():
    h = hashlib.sha1()
    for f in ("supercars_geo.py", "supercars_parts.py", "supercars_designs.py", "supercars_body.py", "supercars_modern.py", "supercars_trim.py"):
        h.update(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f), "rb").read())
    return h.hexdigest()[:10]


def build(design, lod=0, cache=None):
    """Meshes and rig data for one design; cached on disk under cache/supercars (safe to delete)."""
    cache = cache or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cache", "supercars")
    f = os.path.join(cache, "%s_L%d_%s.npz" % (design, lod, _stamp()))
    if os.path.exists(f):
        z = np.load(f, allow_pickle=False)
        meta = json.loads(str(z["meta"]))
        return {k: Mesh(z[k + "_V"], z[k + "_N"], z[k + "_F"], z[k + "_M"]) for k in meta["tris"]}, meta
    import supercars_modern as M
    parts, meta = M.MODERN.get(design, DESIGNS[design])(lod)
    try:
        os.makedirs(cache, exist_ok=True)
        d = dict(meta=json.dumps(meta))
        for k, m in parts.items():
            d.update({k + "_V": m.V.astype(np.float32), k + "_N": m.N.astype(np.float32), k + "_F": m.F.astype(np.int32), k + "_M": m.M})
        np.savez(f, **d)
    except OSError:
        pass
    return parts, meta


if __name__ == "__main__":
    for name in (sys.argv[1:] or DESIGNS):
        for lod in (0, 1):
            t = time.time()
            parts, meta = DESIGNS[name](lod)
            print("%-8s L%d %5.1fs tris %7d  LxWxH %.2f x %.2f x %.2f  head clearance %.3f" % (
                name, lod, time.time() - t, sum(meta["tris"].values()), *meta["size"], meta.get("head_clear", 0)), flush=True)
