"""Detail builders shared by all traffic bodies: wheels, arches, glass, lamps, grilles, mirrors, cabins (traffic2). numpy only.
sh is a traffic_shell.Skin (or anything with mesh, s, lod, y0, y1, side, end, front, top)."""
import numpy as np
from traffic_geo import (Mesh, Guide, grid, blob, lathe, tube, rot, unit, smoothstep, rounded, sdf, side_field,
                         front_field, wrap_field, top_field, smooth_line, fix_out)


def smax(a, b, k=.01):
    h = np.clip(.5 + .5 * (a - b) / k, 0, 1)
    return b + (a - b) * h + k * h * (1 - h)


def _disc(x, r, mat, n):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    rr = np.array([.001, r])[:, None]
    m = grid(np.stack([np.full((2, n), x), rr * np.cos(a), rr * np.sin(a)], 2), mat, closed_v=True)
    m.N[:] = (1, 0, 0)
    return fix_out(m)


def _out(m, axial=False):
    """Orient a lathe about x so normals point away from its axis."""
    c, n = m.centres(), m.fnormals()
    if (c[:, 1:] * n[:, 1:]).sum() < 0:
        m.N, m.F = -m.N, m.F[:, ::-1]
    return fix_out(m)


def arches(sh, liner=True):
    m, s = sh.mesh, sh.s
    W = s["W"] / 2
    for (yw, zw, Ra, fl) in s.get("arches", []):
        xi = W - s.get("arch_in", .32)
        if sh.lod == 2:
            q = (np.hypot(m.centres()[:, 1] - yw, m.centres()[:, 2] - zw) < Ra) & (np.abs(m.centres()[:, 0]) > xi)

        def f(P):
            d = np.hypot(P[:, 1] - yw, (P[:, 2] - zw)) - Ra
            return np.where((np.abs(P[:, 0]) < xi) | (P[:, 2] > zw + Ra * 1.1), .3, d)
        k = m.cut(f)
        E = m.border(k)
        P = m.V
        if sh.lod < 2:
            c = m.V[E].mean(1)
            side = np.abs(np.hypot(c[:, 1] - yw, c[:, 2] - zw) - Ra) < .01
            off = np.zeros_like(P)
            off[:, 0] = -np.sign(P[:, 0]) * .035
            lip = m.M[k][0] if k.any() else "Paint"
            m.wall(E[side], off, s.get("lip_mat", lip))
        m.drop(np.concatenate([k, np.zeros(len(m.F) - len(k), bool)]))
        if liner:
            a = np.linspace(-.05 * np.pi, 1.05 * np.pi, {0: 36, 1: 16, 2: 8}[sh.lod])
            for sg in (1, -1):
                xo = W - .075
                G = np.stack([np.stack([np.full(len(a), sg * x), yw + (Ra + .004) * np.cos(a), zw + (Ra + .004) * np.sin(a)], 1) for x in (xi - .03, xo)])
                L = grid(G, "Liner")
                rad = L.V - [0, yw, zw]
                rad[:, 0] = 0
                L.N = -unit(rad)
                m.add(fix_out(L))
                D = grid(np.stack([np.stack([np.full(len(a), sg * (xi - .03)), yw + r * np.cos(a), zw + r * np.sin(a)], 1) for r in (.001, Ra + .004)]), "Liner")
                D.N[:] = (sg, 0, 0)
                m.add(fix_out(D))



def wheel(R=.33, w=.205, rim=.215, style="five", lod=0, disc=True, col="Rim", deep=.03, fine=True):
    """Wheel with tyre, axis x, outer face +x, centred on its hub. Alloy styles: five ten twin turbine multi blade; steel."""
    m = Mesh(); steel = style == "steel"
    n = {0: 96, 1: 36, 2: 16}[lod]
    h, sw = R - rim, w / 2
    if lod < 2:
        prof = [(-sw * .74, rim - .012), (-sw * .80, rim + .004), (-sw * .95, rim + h * .30), (-sw, rim + h * .55), (-sw * .97, R - h * .20), (-sw * .87, R - .009), (-sw * .70, R - .0015), (0, R),
                (sw * .70, R - .0015), (sw * .87, R - .009), (sw * .97, R - h * .20), (sw, rim + h * .55), (sw * .95, rim + h * .30), (sw * .885, rim + .012), (sw * .84, rim + .001), (sw * .76, rim - .012)]
        P = smooth_line(prof, 46 if lod == 0 else 20)
        if lod == 0:                                        # circumferential tread grooves
            gv = []
            for x0 in (-.44 * sw, -.15 * sw, .15 * sw, .44 * sw):
                gv += [(x0 - .0048, R - .0008), (x0 - .0036, R - .007), (x0 + .0036, R - .007), (x0 + .0048, R - .0008)]
            mid = np.abs(P[:, 0]) < sw * .62
            P = np.vstack([P[(P[:, 0] < 0) & ~mid], gv, P[(P[:, 0] >= 0) & ~mid]])
    else:
        P = np.array([(-sw * .75, rim), (-sw, rim + h * .5), (-sw * .8, R), (sw * .8, R), (sw, rim + h * .5), (sw * .75, rim)])
    m.add(_out(lathe(P, "Tyre", n)))
    face = sw * (.80 if not steel else .62)
    if steel:
        d = [(0, .035), (.03, .034), (.055, .028), (.075, .006), (.55 * rim, -.004), (.72 * rim, .012), (.86 * rim, .004), (.93 * rim, .010), (rim, .016)]
    else:                                                   # dished: spokes run in towards the hub
        d = [(0, -deep * .75), (.030, -deep * .75), (.036, -deep * .95), (.062, -deep * .9), (.45 * rim, -deep * .62), (.80 * rim, -.006), (.93 * rim, .0), (rim, .003)]
    rr = np.linspace(.004, rim - .003, {0: 30 if fine else 18, 1: 10, 2: 4}[lod])
    dz = np.interp(rr, *np.array(d).T)
    if lod == 0:
        dz = np.convolve(np.pad(dz, 1, "edge"), [.25, .5, .25], "valid")
    th = np.linspace(0, 2 * np.pi, int(n * (1.5 if lod == 0 and fine else 1)), endpoint=False); nt = len(th)
    G = np.stack([np.broadcast_to((face + dz)[:, None], (len(rr), nt)), rr[:, None] * np.cos(th), rr[:, None] * np.sin(th)], 2)
    f = grid(G, col, closed_v=True)
    if f.N[:, 0].sum() < 0:
        f.N, f.F = -f.N, f.F[:, ::-1]
    f = fix_out(f)
    if lod < 2:
        # count, half width at rim, half width at hub, split, inner radius, twist
        ns, sp, sh_, split, inr, tw = {"five": (5, .030, .036, 0, .070, 0), "ten": (10, .0115, .016, 0, .068, 0), "twin": (5, .046, .034, .0135, .070, 0), "turbine": (10, .024, .010, 0, .070, .30),
                                       "steel": (9, .030, .030, 0, .55 * rim, 0), "multi": (16, .0085, .009, 0, .066, 0), "blade": (7, .034, .016, 0, .068, .16)}[style]
        ro = rim * (.915 if not steel else .70); seg = 2 * np.pi / ns

        def spoke(P):
            r, a = np.hypot(P[:, 1], P[:, 2]), np.arctan2(P[:, 2], P[:, 1])
            a = a - tw * (r / rim - .5)
            return r, np.abs((a + seg / 2) % seg - seg / 2) * r, np.clip((r - .06) / (rim - .06), 0, 1)

        def win(P):
            r, u, q = spoke(P); hw = sh_ + (sp - sh_) * q
            if style == "steel":
                return np.hypot(r - rim * .63, u) - rim * .075
            return smax(smax(inr - r, r - ro, .016), hw - u, .018)
        if lod == 0:
            k = f.recess(f.cut(win), (-.034, 0, 0), "RimDark" if style in ("twin", "blade", "turbine") else col); f.drop(k)
            if split:
                def slot(P):
                    r, u, q = spoke(P)
                    return smax(smax(rim * .34 - r, r - rim * .86, .012), u - split * (.35 + .65 * q), .012)
                f.recess(f.cut(slot), (-.022, 0, 0), "RimDark")
        else:
            f.M[win(f.centres()) < 0] = "Gap"
    elif not steel:
        f.M[:] = "RimDark"                                   # spokes and gaps average to a dark disc
    m.add(f)
    m.add(_out(lathe([(face + .002, rim - .003), (face + .010, rim + .003), (face + .010, rim + .008), (face + .002, rim + .010), (sw * .74, rim - .002)], col, n)))
    if lod < 2:
        b = fix_out(lathe([(face + .002, rim - .006), (face - .03, rim - .014), (.1 * sw, rim - .020), (-.7 * sw, rim - .022)], "RimDark", n))
        if (b.N[:, 1] * b.V[:, 1]).sum() > 0:
            b.N, b.F = -b.N, b.F[:, ::-1]
        m.add(b)
        x0 = face - deep - .050
        if disc:
            rd = rim * .78
            m.add(_out(lathe([(x0 + .012, .02), (x0 + .012, .055), (x0, .062), (x0, rd - .001), (x0 - .002, rd), (x0 - .022, rd), (x0 - .024, .02)][::-1], "Disc", n), axial=True))
        m.add(_disc(x0 - .03, rim - .02, "RimDark", n))
    if lod == 0:
        hub = np.interp(.03, *np.array(d).T)
        for i in range(5):
            a = 2 * np.pi * (i + .5) / 5
            m.add(blob((face + (hub if not steel else .024) - .003, .049 * np.cos(a), .049 * np.sin(a)), (.008, .0085, .0085), "Chrome2", 3, (6, 10)))
        m.add(blob((face + (hub if not steel else .034), 0, 0), (.006, .028, .028), "RimDark", 2.5, (8, 24), e2=2.5))
        m.add(tube([(sw * .60, rim - .001, .02), (sw * .92, rim - .012, .02)], .004, "Rubber", 6))
    return m


# -- glass --------------------------------------------------------------------------------------
def pane(sh, f, glass="Glass", frit=.022, seal=.010, seal_mat="Trim", sink=.004, only=("Paint", "Trim", "TrimGloss", "Cowl")):
    """Bonded pane: seal strip, black border, glass set slightly below the surface. f: distance field, negative inside."""
    m = sh.mesh
    if sh.lod == 2:
        k = (f(m.centres()) < 0) & np.isin(m.M, only); m.M[k] = "GlassDark"
        return
    if seal:
        m.paint(lambda P: f(P) - seal, seal_mat, only=only)
    k = m.cut(f) & np.isin(m.M, (*only, seal_mat)); m.M[k] = "Frit"
    k = m.cut(lambda P: f(P) + frit) & (m.M == "Frit"); m.M[k] = glass
    if sh.lod == 0 and sink:
        m.recess(k, lambda V, N: -N * sink, "Rubber")


# -- lamps --------------------------------------------------------------------------------------
_side = lambda n, sd: n + ("R" if sd > 0 else "L") if n == "Turn" else n


def lamp(sh, poly, end="nose", units=(), guides=(), zones=(), lens=None, depth=.055, bowl=None, reach=.95, sides=(1, -1), gap=.0035):
    """Lamp unit let into the body: clear outer lens on the body surface, dark housing behind it, with
    units  [(a, z, radius, material)] projector barrels, guides [(material, [(a, z), ...], radius)] light guides, zones [(material, outline)] flat reflectors.
    a = |x| + distance back from the end plane, so everything wraps round the corner."""
    m = sh.mesh; nose = end == "nose"; yend, sg = (sh.y1, 1) if nose else (sh.y0, -1)
    lens = lens or ("LensClear" if nose else "LensRed"); bowl = bowl or ("LampDark" if nose else "LampRed"); poly = np.asarray(poly, float)
    for sd in sides:
        f = wrap_field(poly, yend, sg, reach, sd)
        if sh.lod == 2:
            k = m.cut(f); m.M[k] = "Head2" if nose else "Tail"
            continue
        if sh.lod == 0 and gap:
            m.paint(lambda P: f(P) - gap, "Gap", only=("Paint", "Trim", "TrimGloss"))
        k = m.cut(f)
        if not k.any():
            continue
        L = m.sub(k, lens); m.M[k] = bowl
        for mat, out in zones:
            q = m.cut(wrap_field(np.asarray(out, float), yend, sg, reach, sd)) & (m.M == bowl); m.M[q] = _side(mat, sd)
        names = {bowl, *(_side(z[0], sd) for z in zones)}
        k = (f(m.centres()) < 1e-5) & np.isin(m.M, list(names))
        m.recess(k, (-sd * depth * .45, -sg * depth, 0), "LampDark" if nose else bowl)
        if lens == "LensRed" and any(z[0] in ("Turn", "Reverse") for z in (*zones, *guides)):
            for mat, out in zones:
                if mat in ("Turn", "Reverse"):
                    q = L.cut(wrap_field(np.asarray(out, float), yend, sg, reach, sd)); L.M[q] = "LensClear"
        L.V -= L.N * .0012; m.add(L)
        n = 10 if sh.lod == 0 else 5
        for mat, pts, r in guides:
            pts = np.asarray(pts, float); q = smooth_line(pts, (len(pts) - 1) * (8 if sh.lod == 0 else 3) + 1) if len(pts) > 2 else np.linspace(pts[0], pts[1], 9 if sh.lod == 0 else 4)
            P, N = sh.end(q[:, 0], q[:, 1], end); P = P - N * (r + .010); P[:, 0] *= sd
            m.add(tube(P, r, _side(mat, sd), n, e=2.6))
        for a, z, r, mat in units:
            P, N = sh.end(a, z, end); p = P[0] - N[0] * .016; p[1] -= sg * r * .25; nn = 30 if sh.lod == 0 else 12
            u = Mesh()
            u.add(_out(lathe([(-.05, r * 1.24), (-.002, r * 1.26)], "LampDark", nn)), _out(lathe([(-.002, r * 1.26), (.004, r * 1.32), (.007, r * 1.25), (.000, r * 1.12), (-.012, r * 1.04)], "Chrome", nn)))
            u.add(blob((-.006, 0, 0), (r * .42, r, r), mat, 2, (10, nn)))
            u = u.moved(R=np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.]]))
            if sg < 0:
                u = u.moved(R=rot("z", np.pi))
            m.add(u.moved((p[0] * sd, p[1], p[2])))


def strip(sh, pts, r, mat, end="tail", sink=.0, both=False):
    """Thin bar following the nose or tail at (x, z) points across the car: light bars, reflectors, trim."""
    pts = np.asarray(pts, float); q = smooth_line(pts, (len(pts) - 1) * (10 if sh.lod == 0 else 4) + 1) if len(pts) > 2 else np.linspace(pts[0], pts[1], 17 if sh.lod == 0 else 5)
    P, N = sh.front(np.abs(q[:, 0]), q[:, 1], end); P = P - N * sink; P[:, 0] *= np.sign(q[:, 0]) + (q[:, 0] == 0)
    t = tube(P, r, mat, 10 if sh.lod == 0 else 5, e=2.8); sh.mesh.add(t.both() if both else t)


def surf_point(sh, x, z, end):
    """Nearest mesh point and normal on the nose or tail at front-view position (x,z)."""
    m = sh.mesh; yy = m.V[:, 1] * (1 if end == "nose" else -1); i = np.argmin(np.hypot(m.V[:, 0] - x, m.V[:, 2] - z) - .15 * (yy - yy.max()))
    return m.V[i], m.N[i]


def grille(sh, poly, end="nose", bars=None, bar_mat="Trim", depth=.045, back="Mesh", rim=None, reach=.35):
    """Opening with depth, a dark core and optional slats standing in it. bars = (pitch, duty, angle or "hex")."""
    m = sh.mesh; sg = 1 if end == "nose" else -1
    f = front_field(poly, ymin=sh.y1 - reach) if sg > 0 else front_field(poly, ymax=sh.y0 + reach)
    if sh.lod == 2:
        k = m.cut(f); m.M[k] = "Trim"
        return
    if rim:
        m.paint(lambda P: f(P) - rim[1], rim[0])
    k = m.cut(f); m.M[k] = back; m.recess(k, (0, -sg * depth, 0), "Trim")
    if not bars or sh.lod:
        return
    pitch, duty, ang = bars; lo, hi = poly.min(0), poly.max(0); lo[0] = max(lo[0], 0.); hexa = ang == "hex"
    st = pitch * duty / 2; nz = int(np.ceil((hi[1] - lo[1]) / st)) + 1; nx = int(np.ceil((hi[0] - lo[0]) / (st * 1.3 if hexa else .035))) + 1
    X, Z = np.meshgrid(np.linspace(lo[0], hi[0], nx), np.linspace(lo[1], hi[1], nz), indexing="ij"); P, N = sh.front(X.ravel(), Z.ravel(), end)
    q = fix_out(grid(P.reshape(nx, nz, 3), bar_mat, N=N.reshape(nx, nz, 3)))

    def g(P):
        if hexa:                                            # honeycomb: distance to the nearest cell border
            u, v = P[:, 0] / pitch, P[:, 2] / (pitch * .8660254); d1 = d2 = np.full(len(P), 9.)
            for i in (-1, 0, 1, 2):
                for j in (-1, 0, 1, 2):
                    r = np.floor(v) + j; c = np.floor(u - .5 * (r % 2)) + i + .5 * (r % 2); e = np.hypot(u - c, (v - r) * .8660254)
                    d1, d2 = np.minimum(d1, e), np.where(e < d1, d1, np.minimum(d2, e))
            return (d2 - d1) * pitch / 2 - pitch * duty / 2
        v = P[:, 2] * np.cos(ang) + np.abs(P[:, 0]) * np.sin(ang)
        return np.abs((v / pitch) % 1 - .5) * pitch - pitch * duty / 2
    q.drop(~q.cut(lambda P: f(P) - .002)); q.drop(~q.cut(g))
    if not len(q.F):
        return
    q.V[:, 1] -= sg * .010; n = len(q.F); E = q.border(np.ones(n, bool)); q.wall(E, (0, -sg * .016, 0), bar_mat)
    s = Mesh(q.V, q.N, q.F, q.M); w = np.unique(s.F[n:]); c = q.sub(np.arange(len(q.F)) >= n)
    A, B, C = (s.V[s.F[n:, i]] for i in range(3)); fn = np.cross(B - A, C - A); s.N[s.F[n:]] = unit(fn)[:, None]   # walls: outward from the bar
    s.F[n:] = s.F[n:, ::-1]; s.N[w] *= -1
    m.add(s, s.moved(scale=(-1, 1, 1)))


def _slab(w, h, t, mat, r=.012, n=5):
    """Thin rounded plate facing +y with a bevelled edge."""
    o = rounded([(-w, -h), (w, -h), (w, h), (-w, h)], r, n)
    rings = [(o * 0, t), (o * (1 - .003 / np.array([w, h])), t), (o, t - .002), (o, -t)]
    G = np.stack([np.stack([q[:, 0], np.full(len(q), y), q[:, 1]], 1) for q, y in rings])
    g = grid(G, mat, closed_v=True)
    flat = np.arange(len(g.V)) < 2 * len(o)
    g.N[flat[:len(g.N)]] = (0, 1, 0)
    if g.N[:, 1].sum() < 0:
        g.N = -g.N
    g.N[:, 1] = np.abs(g.N[:, 1])
    side = ~flat[:len(g.N)]
    g.N[side] = unit(g.V[side] * [1 / w, 0, 1 / h] + [0, .3, 0])
    return fix_out(g)


def exhausts(sh, xs, z, r=.032, y=None):
    if sh.lod == 2:
        return
    p = sh.front(abs(xs[0]), z + .07, "tail")[0][0] if hasattr(sh, "front") else surf_point(sh, xs[0], z + .06, "tail")[0]
    y = p[1] + .07 if y is None else y                           # the bumper draws in below: the tip ends under it, not behind it
    t = lathe([(.16, r * .9), (0, r), (-.003, r * .97), (0, r * .9), (.14, r * .85)], "Chrome2", 24 if sh.lod == 0 else 10, "y")
    a = fix_out(t)
    c = _disc(0, r, "Gap", 20).moved((0, .06, 0), rot("z", -np.pi / 2))
    for x in xs:
        sh.mesh.add(a.moved((x, y, z)), c.moved((x, y, z)))



def handles(sh, spots, mat="Paint", length=.205, drop=0.):
    """Pull handles standing over a dished cup."""
    if sh.lod == 2:
        return
    m = sh.mesh
    for y, z in spots:
        if sh.lod == 0:
            f = side_field(rounded([(y - .062, z - .024), (y + .050, z - .024), (y + .050, z + .028), (y - .062, z + .028)], .024), .3)
            k = m.cut(f) & np.isin(m.M, ("Paint",)); m.recess(k, lambda V, N: -N * .020, "Paint")
        t = np.linspace(-1, 1, 11 if sh.lod == 0 else 5); P, N = sh.side(y + t * length / 2, z + .004 - drop * t)
        lift = .021 * np.clip((1 - np.abs(t)) / .22, 0, 1) ** .5
        m.add(tube(P + N * lift[:, None], [.0055 if abs(q) == 1 else .0095 for q in t], mat, 10 if sh.lod == 0 else 6, e=3., flat=1.35, up=(1, 0, 0)).both())


def mirror(sh, y, z, size=(.118, .058, .070), mat="Paint", x=None, foot=True):
    """Door mirror: housing with a flat glass, gloss lower half, repeater strip and a foot on the door."""
    m = sh.mesh; n = {0: (24, 36), 1: (10, 14), 2: (5, 8)}[sh.lod]; a, d, h = size
    xb = float(sh.side(y, z - h * .9)[0][0, 0]) if x is None else x
    q = blob((0, 0, 0), (a, d, h), mat, 2.5, n, e2=3.3)
    fr = q.V[:, 1] > 0; t = q.V[:, 0] / a
    q.V[:, 1] = np.where(fr, q.V[:, 1] * 1.55, q.V[:, 1] * .45)
    q.N = unit(q.N * np.where(fr, 1 / 1.55, 1 / .45)[:, None] ** np.array([0, 1, 0]))
    q.V[:, 2] *= 1 - .13 * t; q.V[:, 1] -= .030 * np.maximum(t, 0) ** 2; q.V[:, 2] += .010 * t
    out = Mesh()
    if sh.lod < 2:
        k = q.cut(lambda P: P[:, 2] + .30 * h - .10 * P[:, 0]); q.M[k & (q.M == mat)] = "TrimGloss"
        o = rounded([(-a * .90, -h * .86), (a * .84, -h * .72), (a * .84, h * .76), (-a * .90, h * .92)], .032)
        k = q.cut(lambda P: np.maximum(P[:, 1] + d * .18, sdf(o, P[:, [0, 2]]))); q.M[k] = "Mirror"
        if sh.lod == 0:
            q.recess(k, (0, .007, 0), "Trim")
            k = q.cut(lambda P: np.maximum(np.abs(P[:, 2] + .30 * h - .10 * P[:, 0] - .004) - .0035, .012 - P[:, 1])); k &= q.centres()[:, 0] > -.1 * a; q.M[k] = "TurnR"
    out.add(q.moved((xb + a + .055, y, z), rot("z", -.08)))
    if foot and sh.lod < 2:
        out.add(tube([(xb - .02, y + .030, z - h * .95), (xb + .035, y + .022, z - h * .85), (xb + .085, y + .010, z - h * .62)], [.030, .025, .024], "TrimGloss", 12, k=10, e=2.6, flat=1.2, up=(0, 0, 1)))
    L = out.mirrored(); L.M[L.M == "TurnR"] = "TurnL"; m.add(out, L)


def wipers(sh, yb, sweep=((.62, -.05), (.02, -.62)), up=.05, kw=None):
    """Two arms and flat blades resting at the base of the windscreen. yb: glass base on the centreline."""
    if sh.lod:
        return
    kw = sh.s.get("kw", .2) if kw is None else kw; m = sh.mesh

    def on(x, dy, off):
        x = np.asarray(x, float); P, N = sh.top(np.abs(x), yb - dy - kw * x ** 2); P[:, 0] *= np.where(x < 0, -1, 1); N[:, 0] *= np.where(x < 0, -1, 1)
        return P + N * off
    for x0, x1 in sweep:
        t = np.linspace(0, 1, 13); m.add(tube(on(x0 + (x1 - x0) * t, up + .035 * t, .010), .0045, "Trim", 6, flat=1.6))
        c = on(np.array([x0 + (x1 - x0) * .02, x0 + (x1 - x0) * .25, x0 + (x1 - x0) * .5]), np.array([.0, .032, up + .0175]), np.array([.012, .026, .020])[:, None])
        m.add(tube(c, [.010, .007, .005], "Trim", 7, k=8)); m.add(blob(c[0], (.017, .017, .012), "Trim", 2.4, (8, 12)))


def plate(sh, z, end="tail", w=.26, h=.055, y=None, sink=0.):
    """Registration plate in a frame. Its text comes from the plate atlas of the material."""
    if sh.lod == 2:
        return
    if hasattr(sh, "front"):
        q, _ = sh.front(np.array([0., w * .9]), np.array([z, z]), end); yy = q[:, 1].max() if end == "nose" else q[:, 1].min()
        yy = q[:, 1].mean() if y is None else y
    else:
        yy = surf_point(sh, 0, z, end)[0][1] if y is None else y
    sg = 1 if end == "nose" else -1
    m = _slab(w, h, .004, "Plate"); m.add(_slab(w + .010, h + .010, .002, "Trim"))
    sh.mesh.add(m.moved((0, yy + sg * (.012 - sink), z), rot("z", 0 if sg > 0 else np.pi)))


def seat(x, y, floor, w=.25, h=.62, lod=0, mat="Seat"):
    """Car seat: cushion and backrest with bolsters, headrest on posts."""
    q = (12, 18) if lod == 0 else (6, 10); m = Mesh(); R = rot("x", .24)
    m.add(blob((x, y + .16, floor + .22), (w * .80, .27, .075), mat, 4, q, e2=2.6), blob((x, y - .12, floor + .28 + h * .5), (w * .76, .060, h * .5), mat, 4, q, R=R, e2=3.4))
    for s in (1, -1):
        m.add(blob((x + s * w * .82, y + .16, floor + .245), (w * .20, .26, .085), mat, 2.6, q), blob((x + s * w * .80, y - .085, floor + .24 + h * .45), (w * .18, .075, h * .36), mat, 2.6, q, R=R))
        m.add(tube([(x + s * .05, y - .20, floor + .22 + h), (x + s * .05, y - .225, floor + .34 + h)], .006, "Chrome2", 5))
    m.add(blob((x, y - .222, floor + .385 + h), (.125, .045, .080), mat, 3.2, q, e2=2.6))
    return m


def cabin(sh, floor, dash, seats, bench=None, lhd=True, driver=True, seed=1, guest=False, wheel_r=.180, W=None, hip=.33, seat_h=.62, lean=-.20):
    """Interior seen through the glass. dash (y, z): top rear edge of the dashboard. seats [(x, y)] front, bench (y) rear row."""
    if sh.lod == 2:
        return
    import traffic_people as tp
    m = Mesh(); lod = sh.lod; q = (12, 20) if lod == 0 else (6, 10); W = W or sh.s["W"] / 2 - .17; dy, dz = dash
    m.add(blob((0, dy + .22, dz - .10), (W, .30, .115), "Dash", 6, q, e2=2.8), blob((0, dy - .02, dz - .30), (W, .10, .20), "Dash", 6, q, e2=3))
    m.add(blob((0, (dy + sh.y0) / 2 + .2, floor), (W + .04, (dy - sh.y0) / 2, .03), "Dash", 8, (5, 16)))
    m.add(blob((0, dy - .55, floor + .17), (.10, .55, .16), "Dash", 5, q, e2=3))
    for s in (1, -1):                                       # door cards and sills of the glasshouse
        ys = np.linspace(sh.y0 + .55, dy + .1, 7); P, N = sh.side(ys, np.full(7, dz - .06))
        m.add(tube(P - N * .085, .040, "Dash", 8, e=3).moved(scale=(s, 1, 1)))
    for x, y in seats:
        m.add(seat(x, y, floor, h=seat_h, lod=lod))
    if bench is not None:
        w = W - .03
        m.add(blob((0, bench + .16, floor + .23), (w, .26, .09), "Seat", 6, q, e2=2.6), blob((0, bench - .14, floor + .55), (w, .070, .33), "Seat", 6, q, R=rot("x", .28), e2=3.2))
        for x in (-w * .6, w * .6):
            m.add(blob((x, bench - .27, floor + .92), (.12, .042, .070), "Seat", 3, q, e2=2.6))
    d = -1 if lhd else 1
    if seats:
        sx, sy = d * abs(seats[0][0]), seats[0][1]; c = np.array([sx, dy - .17, dz - .045]); T = rot("x", -.42)
        a = np.linspace(0, 2 * np.pi, 32, endpoint=False)
        ring = np.stack([wheel_r * np.cos(a), 0 * a, wheel_r * np.sin(a)], 1) @ T.T + c
        m.add(tube(ring, .0135, "Trim", 8, closed=True), blob(c + [0, .015, 0], (wheel_r * .9, .016, .028), "Trim", 3, q, R=T), blob(c + [0, .01, 0], (.058, .03, .050), "Trim", 2.6, q, R=T))
        m.add(blob((sx, dy + .02, dz + .010), (.155, .010, .058), "Screen", 6, (6, 16)), blob((0, dy - .01, dz + .015), (.125, .008, .070), "Screen", 8, (6, 16)), blob((sx, dy + .08, dz + .035), (.19, .10, .035), "Dash", 4, q))
        hip = np.array([sx, sy + .05, floor + hip])
        if driver:
            m.add(tp.seated(seed, hip, hands=[c + T @ np.array([s * wheel_r * .97, -.01, .05]) for s in (1, -1)], feet=[hip + [s * .11, .74, -.24] for s in (1, -1)], lean=lean, lod=4 if lod else 2))
        if guest:
            h2 = hip * [-1, 1, 1]; m.add(tp.seated(seed + 7, h2, hands=[h2 + [s * .12, .28, .10] for s in (1, -1)], feet=[h2 + [s * .11, .70, -.24] for s in (1, -1)], lean=lean, lod=4 if lod else 2))
    sh.mesh.add(m)


def occupant(hip, lod=0, hands=None, cloth="Cloth"):
    """Seated person at a hip point (older interface)."""
    import traffic_people as tp
    h = np.asarray(hip, float); hd = [np.asarray(hands) + [s * .165, -.02, .05] for s in (1, -1)] if hands is not None else [h + [s * .13, .30, .10] for s in (1, -1)]
    return tp.seated(int(abs(h @ [7.1, 13.3, 3.7]) * 10) % 9, h, hd, [h + [s * .11, .50, -.38] for s in (1, -1)], lean=-.10, lod=4 if lod else 3, cloth=cloth)


def taxi_sign(sh, y, col="Sign", w=.20, text=True):
    z = float(sh.top(0., y)[0][0, 2]); m = sh.mesh; q = {0: (20, 40), 1: (8, 14), 2: (5, 8)}[sh.lod]
    b = blob((0, 0, .072), (w, .058, .056), col, 6, q, e2=3.4); b.V[:, 1] *= 1 - .30 * np.clip(b.V[:, 2] / .13, 0, 1)
    m.add(b.moved((0, y, z)), blob((0, y, z + .008), (w * .92, .066, .014), "Trim", 5, q))
    if sh.lod or not text:
        return
    import traffic_text as tt
    for s in (0, np.pi):
        m.add(tt.stroke_mesh("TAXI", .060, .0050, "Dash").moved((0, 0, 0), rot("x", .13)).moved((0, .0535, .072)).moved((0, y, z), rot("z", s)))


def roof_rails(sh, ya, yb, x, h=.040, mat="Trim"):
    if sh.lod == 2:
        return
    P, N = sh.top(np.full(14, x), np.linspace(ya, yb, 14)); P[1:-1, 2] += h; P[0, 2] += .004; P[-1, 2] += .004
    sh.mesh.add(tube(P, .013, mat, 10 if sh.lod == 0 else 6, k=30 if sh.lod == 0 else 12, e=2.6).both())


def fin(sh, y):
    if sh.lod:
        return
    p = sh.top(0., y)[0][0]; f = blob((0, 0, 0), (.020, .080, .058), "Paint", 2, (16, 24)); f.V[:, 1] -= .9 * np.clip(f.V[:, 2], 0, 1)
    sh.mesh.add(f.moved(p + [0, 0, -.004]))
