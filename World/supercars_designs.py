"""The classic racer, drawing helpers and the mesh cache (numpy only). The modern designs are in supercars_modern.py.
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

    def plate(self, z, w=.31, h=.155):
        y = (self.on([(0., z)], "rear") if hasattr(self, "on") else self.ysurf(0., z, False))[0][1] - .008      # `on` starts behind the wheel, not in an open cockpit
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
    b.plate(.50)
    b.exhausts([(-.24, .30), (-.12, .30), (.12, .30), (.24, .30)], .03, out=.07)
    p = b.zsurf(.50, -.42)[0]
    b.x.add(G.lathe([(p[2] - .01, .05), (p[2] + .012, .05), (p[2] + .016, .042), (p[2] + .016, 0.)], "Chrome", 24, "z").moved(t=(-.50, -.42, 0)))
    b.cabin(.30, .42, .17, 1.05, .74, .52, "helmet")
    b.x.add(P.mirror((.70, 1.32, .90), (.62, 1.36, .80), "Chrome", (.05, .03, .045)))
    return b.finish("wire", "Chrome", dish=(.02, .03))


DESIGNS = dict(wedge=None, gt=None, roadster=None, hyper=None, cruiser=None, tourer=None, classic=classic)     # None: see supercars_modern.MODERN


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
    parts, meta = (M.MODERN.get(design) or DESIGNS[design])(lod)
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
            import supercars_modern as M
            parts, meta = (M.MODERN.get(name) or DESIGNS[name])(lod)
            print("%-8s L%d %5.1fs tris %7d  LxWxH %.2f x %.2f x %.2f  head clearance %.3f" % (
                name, lod, time.time() - t, sum(meta["tris"].values()), *meta["size"], meta.get("head_clear", 0)), flush=True)
