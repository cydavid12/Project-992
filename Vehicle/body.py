"""P992 painted body shell (w01). Original procedural geometry: a fitted Catmull-Clark master surface is
displaced for creases, trimmed along measured curves and finished with rolled panel edges."""
import json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import body_surf as bs
from body_surf import Mesh, closest, fillet, grid, join, nrm, relax, resample, smooth01

GAP, R = .00175, .0013
W = GAP + R


def _data():
    return json.load(open(os.path.join(HERE, "body_data.json")))


# ---------------------------------------------------------------- shape features
def ridge(y):
    """half width of the lid's fold line, outlet corner to screen corner (measured, fitted with a quadratic)"""
    return np.polyval(np.polyfit([2.183, 2.29, 2.506, 2.615, 2.722, 2.931, 3.043], [0.554, 0.534, 0.494, 0.475, 0.454, 0.397, 0.361], 2), y)


def crease_lines(C):
    """The stored flank creases, carried on past the point where their steps have faded to zero. Ending a line inside its own step
    leaves the signed distance undefined beyond the end point: normals flip there and show as dark specks."""
    f, r = np.asarray(C["fcrease"], float), np.asarray(C["rcrease"], float)
    f = np.vstack([f, f[-1] + (f[-1] - f[-4]) / np.linalg.norm(f[-1] - f[-4]) * np.linspace(.03, .33, 11)[:, None]])
    r = np.vstack([r, [(.4637, -.984, .6567), (.4251, -1.0062, .6572), (.40, -1.018, .6575), (.35, -1.035, .6582), (.30, -1.0465, .6588), (.25, -1.054, .6594)]])
    out = []
    for c in (f, r):       # faired, the height most: every corner of the polyline would print a dash into the step
        c = relax(resample(c, .008), 14); c[:, 2] = relax(c, 90)[:, 2]; out.append(c)
    return out


def make_displacement(C):
    fc, rc = crease_lines(C); rc = resample(np.vstack([rc[:1] + [.02, .22, -.015], rc]), .02)

    def below(P, N, crv, m):
        p, e, o = closest(P, N, crv, False, m)
        ref = np.array([crv[len(crv) // 2] - [0, 0, .02]])
        s = np.sign(closest(ref, np.array([[.95, 0, 0.2]]), crv, False, .1)[0][0])
        return np.where(np.isnan(p), -1., p * s)

    def step(d, w, rho=.003):
        t = np.clip(np.where(d > rho, d, np.where(d < -rho, 0, (d + rho) ** 2 / (4 * rho))) / w, 0, 1)
        return 1 - (1 - t) ** 2.4

    def fn(P, N):
        D = np.zeros_like(P); x, y, z = P.T
        q = (y > 1.05) & (y < 2.3) & (z < .72) & (x > .6)
        if q.any():
            A = np.interp(y[q], [1.08, 1.3, 1.6, 1.93, 2.06, 2.22], [0, .003, .013, .031, .056, .080])
            A *= smooth01((y[q] - 1.08) / .25)
            d = below(P[q], N[q], fc, .6); D[q, 0] -= A * step(d, np.maximum(.030, A * 1.1))
        q = (y < -.02) & (z < .70) & (x > .30)
        if q.any():
            A = np.interp(-y[q], [.25, .35, .45, .536, .67, .8, .92], [.080, .066, .050, .034, .013, .007, .004]) * smooth01((-y[q] - .02) / .2)
            A *= smooth01((x[q] - .36) / .3)
            d = below(P[q], N[q], rc, .6); dr = nrm(np.stack([-x[q], .2 - y[q], 0 * y[q]], 1))
            D[q] += (A * step(d, np.maximum(.030, A * 1.1), .005))[:, None] * dr
        # roof: shallow centre channel between two soft ridges
        q = (y > .3) & (y < 1.5) & (z > 1.1) & (x < .25)
        if q.any():
            a = .009 * smooth01((1.42 - y[q]) / .16) * smooth01((y[q] - .36) / .55)
            D[q] -= (a * smooth01((.172 - x[q]) / .050))[:, None] * N[q]
        # front lid: dished centre behind the nostrils, ridge running to the screen corners
        q = (y > 1.9) & (y < 3.05) & (z > .55) & (x < .62)
        if q.any():
            xr = ridge(y[q])
            a = .011 * smooth01((y[q] - 2.12) / .28) * smooth01((3.02 - y[q]) / .35)
            a *= smooth01((xr - x[q]) / .030) * (1 - smooth01((xr - .05 - x[q]) / .26))
            D[q] -= a[:, None] * N[q]
        return D
    return fn


def network(C):
    """gap curves: name -> (points, closed, half width)"""
    c = {k: np.asarray(v, float) for k, v in C.items()}
    st = .006
    ext = lambda p, d: np.vstack([p[:1] + nrm(p[:1] - p[2:3]) * d, p])
    c["fpaint"] = ext(c["fpaint"], .025); c["rgbot"] = ext(c["rgbot"], .02)
    c["rtips"] = ext(c["rtips"], .03); c["fend_rear"] = ext(c["fend_rear"], .02); c["bumper_arch"] = ext(c["bumper_arch"], .02)
    hood = fillet(np.vstack([c["hood"]]), .012)
    hr = c["hoodrear"][:34]
    ws = c["wside"]
    hr2 = np.vstack([hr, ws[-1:]])
    # run the lid's side seam on until it meets the rear seam, wherever the measured line stops
    e, dv = hood[-1], nrm(hood[-1] - hood[-6]); q = resample(hr2, .002)
    w = (q - e)[:, :2]; ahead = w @ dv[:2]; k = np.argmin(np.abs(w[:, 0] * dv[1] - w[:, 1] * dv[0]) + 9. * (ahead < 0))
    hd = np.vstack([hood, q[k], q[k] + dv * .004])
    top = c["wtop"].copy(); top[-1] = ws[0]
    roof = c["roofseam"].copy(); roof[0] = ws[0]; roof[-1] = c["rgtop"][-1]
    rg = c["rgside"].copy(); rg[0] = c["rgtop"][-1]
    rb = c["rgbot"].copy()
    tt, tb = c["tailtop"][::-1], c["tailbot"]
    tail = np.vstack([tt, tb]); tail = tail[np.r_[True, np.linalg.norm(np.diff(tail, axis=0), axis=1) > 1e-3]]
    tip = tt[-1]
    lid = c["lidline"].copy(); lid[0] = rg[-1]; lid = np.vstack([lid, lid[-1] + (lid[-1] - lid[-3]) * .8])
    dlo = c["dlo"]
    dF = c["doorF"].copy(); dF[0] = dlo[0]
    dR = np.vstack([c["doorR"], c["doorB"][1:]])
    dR = relax(resample(dR, .01), 3)
    dR = np.vstack([dR, dR[-1] + [-.004, .05, 0]])
    bl = np.vstack([c["bumplineR"], tip[None]])
    rt = c["rtips"]
    ar = c["archR"]; ar = ar[(ar[:, 1] < 0) | (ar[:, 2] > .30)]
    ar = np.vstack([ar, [[.91, ar[-1, 1] + .003, z] for z in (.26, .20, .15, .11)]])
    out = {
        "hood": (hd, 0, W), "hoodrear": (hr2, 0, .003 + R), "wtop": (fillet(np.vstack([top[:-1], ws]), .03, ang=10), 0, W),
        "bumperline": (c["bumperline"], 0, W), "doorF": (dF, 0, W), "doorR": (dR, 0, W),
        "dlo": (fillet(dlo, .02, True), 1, .002 + R), "divider": (c["divider"], 0, .003 + R),
        "apil": (np.vstack([ws[-1:], dlo[:1]]), 0, W), "roofseam": (roof, 0, W),
        "rgtop": (c["rgtop"], 0, W), "rgside": (fillet(rg, .02), 0, W), "rgbot": (rb, 0, W), "coverrear": (np.asarray(c["coverrear"]), 0, W), "bumpbot": (c["bumpbot"], 0, .003),
        "lidline": (lid, 0, W), "tail": (fillet(relax(resample(tail, .012), 1), .004), 0, .0025),
        "bumplineR": (bl, 0, W), "fpaint": (relax(resample(c["fpaint"], .01), 2), 0, .003),
        "rpaint": (relax(resample(c["rpaint"], .01), 2), 0, .003), "rtips": (fillet(rt, .02), 0, .003),
        "bumper_arch": (c["bumper_arch"], 0, .003), "fend_rear": (relax(resample(c["fend_rear"], .01), 3), 0, .003),
        "sill": (c["sill"], 0, .003), "archF": (c["archF"], 0, .0035), "archR": (ar, 0, .0035),
        "lamp": (relax(c["lamp"], 2, True), 1, W), "intake": (relax(c["intake"], 2, True), 1, .005),
        "handle": (relax(resample(c["handle"], .005, True), 14, True), 1, .0021),
        "louvre": (fillet(c["louvre"], .012, True), 1, .0018), "nostril": (fillet(c["nostril"], .014, True), 1, .003),
    }
    res = {}
    for k, (p, cl, w) in out.items():
        p = resample(p, st, bool(cl))
        if not cl:  # curves that reach the symmetry plane continue across it
            if abs(p[0, 0]) < 1e-6:
                p = np.vstack([p[4:0:-1] * [-1, 1, 1], p])
            if abs(p[-1, 0]) < 1e-6:
                p = np.vstack([p, p[-2:-6:-1] * [-1, 1, 1]])
        res[k] = (p, bool(cl), w)
    return res


SEEDS = dict(
    hood=(.2, 3.2, .62), bumper=(.4, 3.38, .47), fender=(.70, 2.3, .86), door=(.86, 1.2, .55), side=(.86, -.1, .79),
    windscreen=(.0, 1.75, 1.07), roof=(.3, .9, 1.27), rearglass=(0, -.1, 1.07), lid=(.55, -.70, .80), cover=(0, -.5, .94),
    rbumper=(.80, -.60, .60), doorglass=(.66, 1.2, 1.0), quarter=(.65, .40, 1.0),
    lamp=(.70, 2.95, .70), tail=(.3, -.88, .74), intake=(.86, .40, .68), louvre=(.87, 2.45, .78), nostril=(.25, 2.9, .70), handle=(.85, .85, .69), fblack=(0, 3.47, .25), rblack=(0, -1.0, .40))


def haunch_tip(P):
    """Outward flare of the shoulder where the bumper meets the arch (direct_back and _BKOS0298): the tip stands as wide as the blade
    below it and overhangs the opening through which the tyre shows. The body data stops up to 36 mm short of the photographs here."""
    x, y, z = np.asarray(P, float).T
    a = np.interp(-y, [.08, .14, .20, .26, .32, .36, .40, .44, .50, .56, .62, .68], [0, .003, .011, .020, .029, .034, .036, .033, .023, .011, .003, 0])
    a = a * smooth01((x - .79) / .07) * smooth01((z - .540) / .060) * smooth01((.780 - z) / .155)
    return np.stack([a, 0 * a, 0 * a], 1)


def fair_bumper(M, crease):
    """Rear bumper as y = f(x, height above its shoulder line): at every height the plan curve becomes one even polynomial
    across the car, which takes the lateral waves out of the shoulder without touching its cross-section."""
    c = np.asarray(crease, float); X = np.r_[c[:, 0], np.repeat(0., 8)]; Z = np.r_[c[:, 2], np.repeat(.6635, 8)]
    zc = np.poly1d(np.linalg.lstsq(np.stack([X ** 0, X ** 2, X ** 4, X ** 6], 1), Z, rcond=None)[0][::-1])
    V = M.V; h = V[:, 2] - zc(V[:, 0] ** 2); k = (V[:, 1] < -.45) & (V[:, 0] < .80) & (np.abs(h) < .13); x, y, h = V[k, 0], V[k, 1], h[k]
    lv = np.linspace(-.105, .085, 77); B = lambda x: np.stack([(x / .8) ** (2 * j) for j in range(6)], 1); K = []
    for q in lv:
        d = (h - q) / .006; g = np.exp(-.5 * d * d) * (1 - .8 * smooth01((x - .66) / .12)); i = g > 1e-3; b = B(x[i])
        A = np.hstack([b, b[:, :4] * d[i, None], b[:, :3] * d[i, None] ** 2]) * g[i, None]
        K.append(np.linalg.lstsq(A, y[i] * g[i], rcond=1e-9)[0][:6])
    K = relax(np.array(K), 2)
    # section: below the shoulder's rearmost point the real panel drops almost plumb to the paint edge (outline of direct_side)
    xk = np.linspace(0, .80, 81); Y = B(xk) @ K.T; r = (lv > -.045) & (lv < .02); j = np.where(r)[0][Y[:, r].argmin(1)]
    old = relax(np.c_[Y[np.arange(81), j], lv[j], 0 * xk], 6)
    want = np.interp(xk, [0, .05, .10, .15, .20, .25, .30, .35, .40], [-1.0640, -1.0637, -1.0628, -1.0612, -1.0585, -1.0540, -1.0465, -1.0350, -1.0180])
    k = smooth01((.44 - xk) / .14); new = relax(np.c_[old[:, 0] * (1 - k) + want * k, xk, xk], 8)[:, 0]

    def fn(P, N):
        D = np.zeros_like(P); u = P[:, 2] - zc(P[:, 0] ** 2)
        i = np.where((P[:, 1] < -.45) & (P[:, 0] < .75) & (u > -.19) & (u < lv[-1]))[0]
        if len(i):
            x, u = P[i, 0], u[i]; w = smooth01((.74 - x) / .14) * smooth01((u + .185) / .06) * smooth01((.080 - u) / .012)
            f = np.sum(B(x) * np.stack([np.interp(u, lv, K[:, j]) for j in range(6)], 1), 1)
            y0, h0, y1 = np.interp(x, xk, old[:, 0]), np.interp(x, xk, old[:, 1]), np.interp(x, xk, new); d = np.maximum(h0 - u, 0)
            f = np.where(u < h0, y0 + .008 * (d / .10) ** 2, f) + (y1 - y0) * (1 - smooth01((u - h0) / .065))
            D[i, 1] = w * np.clip(f - P[i, 1], -.075, .02)
        return D
    M.displace(fn, 1e-3)


def fair_door(M, C=None):
    """Door and sill flank redrawn as one long, even sheet; it fades into the fender, haunch and beltline. The spline coefficients
    are stored in body_data.json, because Blender's numpy has no fast solver: after a change of the cage run `python3 Vehicle/body.py`."""
    box = (-.85, 3.10, .10, .95)
    def zone(P, N):
        x, y, z = P.T
        return smooth01((z - .13) / .14) * smooth01((.80 - z) / .22) * smooth01((2.08 - y) / .42) * smooth01((y - .36) / .42) * (x > .45)

    def hold(V, N):
        a = 1 + 60 * (1 - zone(V, N)) ** 2
        for y, z in ((-.003, .325), (2.450, .309)):
            a = a * (.05 + .95 * smooth01((np.hypot(V[:, 1] - y, V[:, 2] - z) - .33) / .05))
        return a
    if C is None:
        C = bs.side_sheet(M, box, .8, .4, hold)

    def fn(P, N):
        w = zone(P, N); D = np.zeros_like(P); i = w > 0
        D[i, 0] = w[i] * .014 * np.tanh((bs.sheet_eval(C, box, P[i, 1], P[i, 2]) - P[i, 0]) / .014); return D
    M.displace(fn)
    return C


def panels(quality="draft", log=None):
    d = _data(); C = d["curves"]
    M = bs.base_surface(d["verts"], d["quads"], 3)
    def zone(V):   # doors, flanks and haunches; the bumpers, glasshouse, arch cuts and ground edge keep their own shape
        x, y, z = V.T
        a = smooth01((z - .22) / .10) * smooth01((.88 - z) / .08) * smooth01((2.0 - y) / .20)
        a *= smooth01((x - .42) / .16) * smooth01((y + .62) / .16)
        for yc, zc in ((-.003, .325), (2.450, .309)):
            a *= smooth01((np.hypot(y - yc, z - zc) - .36) / .07)
        return a
    fair_bumper(M, C["rcrease"])
    rp = np.array(C["rpaint"], float); k = np.where((M.V[:, 1] < -.6) & (M.V[:, 2] > .46) & (M.V[:, 2] < .64))[0]   # carry the paint edge onto the new section
    for i in np.where((rp[:, 2] > .50) & (rp[:, 0] < .76))[0]:
        q = np.sum((M.V[k][:, [0, 2]] - rp[i, [0, 2]]) ** 2, 1); j = np.argsort(q)[:6]; w = 1 / (q[j] + 1e-7); rp[i, 1] = w @ M.V[k][j, 1] / w.sum()
    C = d["curves"] = {**C, "rpaint": rp.tolist()}
    tip = lambda P: (P[:, 0] > .77) & (P[:, 1] < -.06) & (P[:, 1] > -.70) & (P[:, 2] > .52) & (P[:, 2] < .80)
    M.refine(tip, .009)
    M.displace(lambda P, N: haunch_tip(P))
    C = d["curves"] = {k: (np.asarray(v, float) + haunch_tip(v)).tolist() for k, v in C.items()}
    M.fair(zone, .07, .0025)
    sheet = fair_door(M, d.get("door_sheet"))
    if quality == "sheet":
        return sheet
    fine = 1.0 if quality == "final" else 1.4
    fc, rc = crease_lines(C)

    def near(P, crv, r):
        out = np.zeros(len(P), bool)
        for k in range(0, len(P), 20000):
            out[k:k + 20000] = (np.linalg.norm(P[k:k + 20000, None] - crv[None], axis=2).min(1) < r)
        return out
    M.refine(lambda P: near(P, np.vstack([fc[fc[:, 1] > 1.05], rc[rc[:, 0] > .34]]), .05), .006 * fine)
    M.refine(lambda P: near(P, np.vstack([fc[fc[:, 1] > 1.05], rc[rc[:, 0] > .34]]), .011), .003 * fine)
    M.refine(lambda P: near(P, rc[rc[:, 0] > .34], .008), .0018 * fine)
    M.refine(lambda P: (P[:, 0] > .75) & (P[:, 1] > 2.14) & (P[:, 1] < 2.60) & (P[:, 2] > .64), .006 * fine)
    M.refine(lambda P: (P[:, 1] > 2.05) & (P[:, 1] < 3.06) & (P[:, 2] > .55) & (np.abs(P[:, 0] - ridge(P[:, 1]) + .015) < .028), .005 * fine)
    M.refine(lambda P: (P[:, 1] > .34) & (P[:, 1] < 1.5) & (P[:, 2] > 1.1) & (np.abs(P[:, 0] - .147) < .035), .007 * fine)
    hc = resample(C["handle"], .008, True); M.refine(lambda P: near(P, hc, .03), .0055); M.refine(lambda P: near(P, hc, .010), .0026)
    disp = make_displacement({k: np.asarray(v) for k, v in C.items()})
    net = network(C); net2 = {}
    for k, (p, cl, w) in net.items():
        for _ in range(2):   # cutting curves must lie on the surface: one that floats off it leaves gaps the panel leaks through
            i = np.array([np.argmin(np.sum((M.V - q) ** 2, 1)) for q in np.c_[np.abs(p[:, 0]), p[:, 1:]]]); s = np.where(p[:, :1] < 0, -1., 1.)
            q = p * np.c_[s, s * 0 + 1, s * 0 + 1]; h = np.sum((q - M.V[i]) * M.N[i], 1); h[(np.abs(h) > .04) | (np.abs(q[:, 0]) < 1e-9)] = 0
            p = (q - h[:, None] * M.N[i]) * np.c_[s, s * 0 + 1, s * 0 + 1]
        net2[k] = (p + disp(np.c_[np.abs(p[:, 0]), p[:, 1:]], M.N[i]) * np.c_[np.sign(p[:, :1] + 1e-12), np.ones((len(p), 2))], cl, w)
    M.displace(disp)
    for k, (p, cl, w) in net2.items():
        M.gap(p, w, cl)
        if log:
            log(k, len(M.F))
    P = M.pick(SEEDS)
    for k in ("side", "rbumper", "fender", "bumper", "door"):   # an arch disc still joined to a panel is a cutting fault, not a shape
        c = P[k].V[P[k].F].mean(1)
        if any(((np.hypot(c[:, 1] - y, c[:, 2] - z) < .30) & (c[:, 0] > .6)).any() for y, z in ((-.003, .325), (2.450, .309))):
            raise RuntimeError("wheel arch not cut free of " + k)
    if log:
        log("merged", M.merged, "rest", M.rest[:14])
    return P, net2, M


# ---------------------------------------------------------------- swept parts
def _frames(M, C, closed):
    i = np.array([np.argmin(np.sum((M.V - q) ** 2, 1)) for q in C]); N = M.N[i]
    T = (np.roll(C, -1, 0) - np.roll(C, 1, 0)) if closed else np.gradient(C, axis=0)
    T = nrm(T); N = nrm(N - np.sum(N * T, 1)[:, None] * T)
    N = nrm(relax(N, 6, closed)); return N, nrm(np.cross(T, N))


def sweep(M, C, closed, prof, step=.008):
    """sweep a cross section [(side, height)...] along C; side is in-surface, height along the normal."""
    C = resample(C, step, closed); N, O = _frames(M, C, closed); pr = np.asarray(prof, float)
    P = C[:, None] + pr[None, :, :1] * O[:, None] + pr[None, :, 1:] * N[:, None]
    m = grid(P, closed_u=closed)
    mid = np.sum(m.N * np.repeat(N, len(pr), 0), 1).reshape(len(C), len(pr))[:, len(pr) // 2].mean()
    return m if mid > 0 else grid(P, closed_u=closed, flip=True)


def curtain(C, vec, rows=6, step=.012, toward=None):
    """wall extruded from a curve; both faces are visible because materials are not culled."""
    C = resample(C, step); t = np.linspace(0, 1, rows)
    P = C[:, None] + t[None, :, None] * np.asarray(vec, float)[None, None]
    return grid(P)


def liner(yc, zc, r, x_out, x_in, a0, a1, vent=None):
    """wheel-house shell. vent = (angle, x): beyond that angle the shell stops at x, so the tyre shows through the rear arch opening."""
    a = np.radians(np.linspace(a0, a1, 72)); k = .035
    pr = [(x_out, r)] + [(x, r + .004 * np.sin(np.pi * (x_out - x) / (x_out - x_in))) for x in np.linspace(x_out - .01, x_in + k, 9)]
    pr += [(x_in + k - k * np.sin(t), r - k + k * np.cos(t)) for t in np.linspace(.2, np.pi / 2, 6)] + [(x_in, q) for q in np.linspace(r - k - .03, .02, 5)]
    pr = np.array(pr)
    lim = lambda t: x_out if vent is None else x_out + (vent[1] - x_out) * smooth01((np.degrees(t) - vent[0]) / 7)
    P = np.stack([np.stack([np.minimum(pr[:, 0], lim(t)), yc + pr[:, 1] * np.cos(t), zc + pr[:, 1] * np.sin(t)], 1) for t in a])
    return grid(P)


def honeycomb(M, inner, outer, depth, cell=.0085, r=.00075):
    """open hexagon wire mesh hung below the surface inside a closed outline."""
    def inpoly(q, poly):
        a, b = poly, np.roll(poly, -1, 0); c = np.zeros(len(q), bool)
        for (x0, y0), (x1, y1) in zip(a[:, :2], b[:, :2]):
            w = (y0 > q[:, 1]) != (y1 > q[:, 1]); c ^= w & (q[:, 0] < (x1 - x0) * (q[:, 1] - y0) / (y1 - y0 + 1e-15) + x0)
        return c
    lo, hi = inner.min(0)[:2] - .01, inner.max(0)[:2] + .01; h = cell / np.sqrt(3)
    E = []
    for i in range(int((hi[0] - lo[0]) / cell) + 2):
        for j in range(int((hi[1] - lo[1]) / (1.5 * h)) + 2):
            c = lo + [(i + .5 * (j % 2)) * cell, j * 1.5 * h]; a = np.radians([30, 90, 150, 210])
            v = c + h * np.stack([np.cos(a), np.sin(a)], 1); E += [(v[0], v[1]), (v[1], v[2]), (v[2], v[3])]
    E = np.array(E); mid = E.mean(1); E = E[inpoly(mid, inner) & inpoly(mid, outer)]
    sub = (np.abs(M.V[:, 0] - mid[:, 0].mean()) < .3) & (np.abs(M.V[:, 1] - mid[:, 1].mean()) < .35) & (M.V[:, 2] > .55); SV, SN = M.V[sub], M.N[sub]

    def lift(q):
        out = np.zeros((len(q), 3))
        for k in range(0, len(q), 1500):
            D = np.sum((q[k:k + 1500, None] - SV[None, :, :2]) ** 2, 2); i = D.argmin(1); n = SN[i]
            z = SV[i, 2] - np.sum((q[k:k + 1500] - SV[i, :2]) * n[:, :2], 1) / n[:, 2]; out[k:k + 1500] = np.c_[q[k:k + 1500], z] + n * depth
        return out
    A, B = lift(E[:, 0]), lift(E[:, 1]); T = nrm(B - A); U = nrm(np.cross(T, [0, 0, 1.])); Wv = np.cross(U, T)
    V, N, F = [], [], []; n = len(A)
    for k in range(4):
        a = np.pi / 2 * k + np.pi / 4; o = U * np.cos(a) + Wv * np.sin(a) * 1.6; V += [A + o * r - T * r * .5, B + o * r + T * r * .5]; N += [nrm(o), nrm(o)]
    i = np.arange(n)
    for k in range(4):
        a, b, c, d = 2 * k * n + i, (2 * k + 1) * n + i, ((2 * k + 3) % 8) * n + i, ((2 * k + 2) % 8) * n + i
        F += [np.stack([a, b, c], 1), np.stack([a, c, d], 1)]
    return Mesh(np.vstack(V), np.vstack(N), np.vstack(F))


def border(m, width):
    """split a trimmed glass piece into (all, edge band) using distance to its own outline."""
    b = m.copy(); L = [(b.V[np.array(i)], c) for i, c in b.loops()]
    L = [(resample(p, .006, c), c) for p, c in L if len(p) > 20]

    def f(V, N):
        d = np.full(len(V), .2)
        for p, c in L:
            q, e, o = closest(V, N, p, c, width + .035); d = np.fmin(d, np.abs(np.nan_to_num(q, nan=.2)))
        return d - width, np.ones(len(V), bool), np.zeros_like(V)
    b.split(f, snap=1e-6)
    d, _, _ = f(b.V[b.F].mean(1), nrm(b.N[b.F].sum(1)))
    return b.compact(d < 0)


def ducktail(M, net, seam):
    """structured engine-lid centre with the fixed ducktail lip, blending to the plain surface at x = seam."""
    cr, tl = net["coverrear"][0], net["tail"][0]
    cr = cr[np.argsort(cr[:, 0])]; ll = net["lidline"][0]; cr = np.vstack([cr, ll[ll[:, 0] > cr[-1, 0] + .002]]); tl = tl[tl[:, 2] > .757]; tl = tl[np.argsort(tl[:, 0])]
    xs = np.linspace(0, seam, 216); nv = 190      # even spacing: a change of step makes the relaxing below push a ripple into the sheet there
    at = lambda c, x: np.stack([x, np.interp(x, c[:, 0], c[:, 1]), np.interp(x, c[:, 0], c[:, 2])], 1)
    A, B = at(cr, xs), at(tl, xs); A[:, 1] -= W; B[:, 1] += .0025; B[:, 2] += .0008
    sub = (M.V[:, 1] < -.55) & (M.V[:, 2] > .72) & (M.V[:, 0] < .56); SV, SN = M.V[sub], M.N[sub]
    # base profile per x: the master surface sampled between the two trim edges
    t = np.linspace(0, 1, nv); u = np.array([0, 0, 1.])
    base = np.zeros((len(xs), nv, 3))
    for i in range(len(xs)):
        p = A[i] + t[:, None] * (B[i] - A[i]); d = nrm(np.array([0, -.55, .84]))
        for _ in range(4):
            D = np.sum((SV[None] - p[:, None]) ** 2, 2); k = np.argsort(D, 1)[:, :6]
            w = 1 / (np.take_along_axis(D, k, 1) + 1e-7); w /= w.sum(1, keepdims=True)
            n = nrm(np.einsum('ij,ijk->ik', w, SN[k])); h = np.einsum('ij,ijk,ijk->i', w, SV[k] - p[:, None], SN[k])
            p = p + (h / np.maximum(n @ d, .2))[:, None] * d
        p[0], p[-1] = A[i], B[i]
        base[i] = p
    for _ in range(12):   # remove sampling noise only
        base[:, 2:-2] = .5 * base[:, 2:-2] + .25 * (base[:, 1:-3] + base[:, 3:-1])
        base[1:-1] = .5 * base[1:-1] + .25 * (base[:-2] + base[2:])
        base[0, :, 0] = 0
    Ax = np.stack([(xs / seam) ** (2 * k) for k in range(5)], 1)      # fair the sampled sheet across the car
    ok = xs < .455
    fit = np.einsum('ik,kjc->ijc', Ax, np.linalg.lstsq(Ax[ok], base[ok][:, :, 1:].reshape(ok.sum(), -1), rcond=None)[0].reshape(5, nv, 2))
    k = smooth01((xs - .385) / .065)[:, None, None]
    base[:, :, 1:] = fit * (1 - k) + base[:, :, 1:] * k
    b0 = base[0, :, 1:]
    lip = np.array([(-.743, .8765), (-.804, .8868), (-.860, .8922), (-.897, .8925), (-.912, .8902), (-.9178, .8862), (-.9168, .8795),
                    (-.910, .862), (-.901, .838), (-.8952, .818), (-.8948, .804), (-.8985, .790)])
    root = np.array([-.9012, .7780]); lip = lip + (b0[-1] - root) + smooth01((lip[:, 1:] - .80) / .08) * (np.array([-.958, .902]) - np.array([-.9178, .8862]) - b0[-1] + root)
    T = np.vstack([b0[0], lip[lip[:, 0] < b0[0, 0] - .02], b0[-1]])
    T = relax(resample(np.c_[0 * T[:, :1], T], .0012), 22)[:, 1:]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(T, axis=0), axis=1))]; s /= s[-1]
    # cluster rows round the lip
    dens = 1 + 3.5 * np.exp(-((T[:, 0] + .948) / .018) ** 2 * (T[:, 1] > .868)) * (T[:, 1] > .868); cs = np.r_[0, np.cumsum(.5 * (dens[1:] + dens[:-1]) * np.diff(s))]; cs /= cs[-1]
    q = np.interp(t, cs, s)
    tgt = np.stack([np.interp(q, s, T[:, c]) for c in (0, 1)], 1)
    sb = np.r_[0, np.cumsum(np.linalg.norm(np.diff(b0, axis=0), axis=1))]; sb /= sb[-1]
    P = np.zeros_like(base); S0 = np.sum(np.linalg.norm(np.diff(b0, axis=0), axis=1))
    off = tgt - np.stack([np.interp(q, sb, b0[:, c]) for c in (0, 1)], 1)
    # the spoiler keeps its full section almost to the end, then turns down into the shoulder within 90 mm
    bl = 1 - smooth01((xs - .405) / .110)
    for i in range(len(xs)):   # section laid out by distance from the tail edge, so the lip does not drift with the lid's length
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(base[i], axis=0), axis=1))]; r = max(L[-1] / S0, 1.)
        rows = 1 - np.interp(1 - q, [0, .75, 1], [0, .75 / r, 1]); P[i] = np.stack([np.interp(rows, L / L[-1], base[i, :, c]) for c in range(3)], 1)
        P[i, :, 1:] += bl[i] * off
    g = grid(P)
    if g.N[:, 2].mean() < 0:
        g = grid(P, flip=True)
    c = g.V[:, 0] < 1e-9; g.N[c, 0] = 0; g.N = nrm(g.N)
    return g


# ---------------------------------------------------------------- assembly
def parts(quality="draft"):
    P, net, M = panels(quality)
    out = {}  # name -> (mesh, material, symmetric)
    add = lambda n, m, mat, sym=False: out.__setitem__(n, (m, mat, sym))
    near = lambda k, d=.02: (lambda c: np.min(np.linalg.norm(net[k][0] - c, axis=1)) < d)
    loopc = {k: net[k][0].mean(0) for k in ("lamp", "intake", "louvre", "nostril", "handle", "dlo")}
    is_ = lambda k: (lambda c: np.linalg.norm(c - loopc[k]) < .05)

    def trimmed(m, special=(), depth=.012, r=R):
        base = m; extra = []
        names = [k for k, _, _ in special]
        res = base.lip(r, depth, only=lambda c: not any(is_(k)(c) for k in names))
        nb = len(base.V); ms = [res]
        for k, rr, dd in special:
            e = base.lip(rr, dd, only=is_(k)); F = e.F[len(base.F):]
            ms.append(Mesh(e.V, e.N, F).compact(np.ones(len(F), bool)))
        return join(ms)

    add("Hood", trimmed(P["hood"], [("nostril", .0025, .060)]), "Carbon", True)
    add("Roof", trimmed(P["roof"]), "Carbon", True)
    add("Bumper_Front", trimmed(P["bumper"], depth=.018), "Paint", True)
    add("Fender", trimmed(P["fender"], [("lamp", R, .022), ("louvre", .0012, .007)], depth=.018), "Paint")
    add("Door", trimmed(P["door"], [("handle", R, .006)], depth=.018), "Paint")
    add("Side", trimmed(P["side"], [("intake", .0045, .016)], depth=.018), "Paint")
    seam = .540; ld = P["lid"]
    ld.split(lambda V, N: (V[:, 0] - seam, np.ones(len(V), bool), (V - [seam, 0, 0]) * [1, 0, 0]), snap=1e-4)
    ld = ld.compact(ld.V[ld.F][:, :, 0].mean(1) > seam)
    add("Lid", join([ld.lip(R, .014, seam=seam), ducktail(M, net, seam).lip(R, .014, seam=seam)]), "Paint", True)
    add("Bumper_Rear", trimmed(P["rbumper"], depth=.020), "Paint", True)

    # door handle: a pull standing proud of a shallow dish
    h = P["handle"]; hc = net["handle"][0]
    h.refine(lambda q: np.ones(len(q), bool), .0045, 5)
    ax = nrm(hc[np.argmax(hc[:, 1])] - hc[np.argmin(hc[:, 1])])

    def dome(V, N):
        p, e, o = closest(V, N, hc, True, .06); d = np.abs(np.nan_to_num(p)) - .0021
        s = np.clip((V[:, 1] - hc[:, 1].min()) / np.ptp(hc[:, 1]), 0, 1)
        t = np.clip(d / .017, 0, 1)
        return N * ((.011 + .007 * np.sin(np.pi * s)) * (1 - (1 - t) ** 2.3))[:, None]
    h.displace(dome); add("Handle", h.lip(.0015, .012), "Paint")
    # glass
    hr = net["hoodrear"][0]; hr = hr[hr[:, 0] > -.03]
    ws = P["windscreen"]
    cut = hr + np.stack([0 * hr[:, 0], -.060 + .040 * np.clip(np.abs(hr[:, 0]) / .72, 0, 1) ** 2, 0 * hr[:, 0]], 1)
    cut = np.array([M.V[np.argmin(np.sum((M.V[:, :2] - q[:2]) ** 2, 1) + 1e3 * (M.V[:, 2] < .6))] * [0, 0, 1] + q * [1, 1, 0] for q in cut])
    cut = relax(np.vstack([cut, cut[-1] + (cut[-1] - cut[-4])]), 8)
    ws.gap(cut, .002)
    Q = ws.pick(dict(glass=(0, 1.75, 1.07), cowl=(.02, float(np.interp(0, hr[:, 0], hr[:, 1])) - .025, .885)))
    add("Cowl", Q["cowl"].offset(-.013), "PlasticBlack", True)
    for n, g, w, sym in (("Windscreen", Q["glass"], .038, True), ("RearGlass", P["rearglass"], .032, True),
                         ("DoorGlass", P["doorglass"], .016, False), ("QuarterGlass", P["quarter"], .034, False)):
        g0 = g.offset(-.0015)
        add(n, g0.lip(.0008, .0035), "GlassTint", sym)
        add(n + "_Frit", border(g0, w).offset(-.0045), "TrimBlack", sym)
    seal = [(-.0062, -.0065), (-.0058, -.0026), (-.004, -.0012), (0, -.0007), (.004, -.0012), (.0058, -.0026), (.0062, -.0065)]
    thin = [(a * .62, b) for a, b in seal]
    add("Seal_Side", sweep(M, net["dlo"][0], True, seal), "Rubber")
    add("Seal_Divider", sweep(M, net["divider"][0], False, thin), "Rubber")
    for k in ("wtop", "rgtop", "rgside", "rgbot"):
        c = net[k][0]; c = c[c[:, 0] >= -1e-9]; add("Seal_" + k, sweep(M, c, False, thin), "Rubber")
    # dark backing behind every shut line so no light leaks through
    back = [(-.012, -.016), (0, -.0165), (.012, -.016)]
    ms = []
    for k in ("hood", "bumperline", "doorF", "doorR", "apil", "roofseam", "lidline", "bumplineR", "coverrear"):
        c = net[k][0]; c = c[c[:, 0] >= -1e-9]; c = c[c[:, 2] > .785] if k == "lidline" else c; c = c[np.hypot(c[:, 1] - 2.450, c[:, 2] - .309) > .41]; ms.append(sweep(M, c, False, back))
    add("GapBacking", join(ms), "UnderbodyBlack")
    # side intake duct
    d = P["intake"].offset(-.085); add("Intake_Floor", d, "UnderbodyBlack")
    c = net["intake"][0]; N, O = _frames(M, resample(c, .008, True), True); c = resample(c, .008, True); cc = c.mean(0)
    if np.sum(O * (cc - c)) < 0:
        O = -O
    t = np.linspace(0, 1, 8)[None, :, None]
    duct = c[:, None] + O[:, None] * (.0015 + .010 * t ** 1.5) - N[:, None] * (.012 + .080 * t)
    add("Intake_Duct", grid(duct, closed_u=True), "PlasticBlack")
    # tail lamp recess back wall
    add("Tail_Recess", P["tail"].offset(-.055), "TrimBlack", True)
    # engine cover well
    add("Cover_Well", P["cover"].offset(-.055), "UnderbodyBlack", True)
    c = np.vstack([net[k][0][net[k][0][:, 0] >= -1e-9] for k in ("coverrear",)]); add("Cover_WallR", curtain(c, (0, 0, -.06)), "UnderbodyBlack")
    # front lid outlets
    nz = P["nostril"]; no = net["nostril"][0]
    ni = fillet(np.asarray(_data()["curves"]["nosin"]), .016, True); ni = resample(ni, .006, True)
    sgn = np.sign(closest(ni.mean(0)[None], np.array([[0, .2, 1.]]), ni, True, .3)[0][0])

    def inside(V, N):
        p, e, o = closest(V, N, ni, True, .30); return np.nan_to_num(p, nan=-1.) * sgn, ~np.isnan(p), o * 0
    for lv in (-.004, -.001, .0015, .006):
        nz.split(lambda V, N: (inside(V, N)[0] - lv,) + inside(V, N)[1:], snap=1e-5)
    cen = nz.V[nz.F].mean(1); d = inside(cen, nrm(nz.N[nz.F].sum(1)))[0]
    floor = nz.compact(d > .006); rim = nz.compact(d < .006)

    def flap(V, N):
        d = inside(V, N)[0]; out = np.interp(-d, [0, .02, .05, .09], [.0135, .0095, .004, .002])
        t = np.clip((d + .003) / .009, 0, 1)
        return -N * (out + (.056 - .0135) * (1 - np.sqrt(np.clip(1 - t * t, 0, 1))))[:, None]
    rim.displace(flap); add("Lid_Outlet", rim, "CarbonMatte")
    add("Lid_Outlet_Floor", floor.offset(-.085), "UnderbodyBlack")
    add("Lid_Outlet_Mesh", honeycomb(M, ni, no, -.044), "MeshGrille")
    # wing-top louvres: one satin insert, two ramped blades with proud rolled trailing edges, deep outlets behind them and a flush
    # outer arm that runs down behind the wheel
    lo, lc = P["louvre"], net["louvre"][0]
    q_ = lambda V: (V[:, 0] - .83) * .77 - (V[:, 2] - .78) * .64      # across the insert, inboard to outboard
    lead = lambda q: np.interp(q, [-.067, -.016, .037, .083], [2.474, 2.529, 2.567, 2.596])
    r1 = lambda q: np.interp(q, [-.078, .0297, .10], [2.392, 2.478, 2.515]); r2 = lambda q: np.interp(q, [-.078, .040, .10], [2.283, 2.364, 2.395])
    end = lambda y: np.interp(y, [2.322, 2.362, 2.366, 2.432, 2.476, 2.482], [.064, .044, .050, .054, .032, .030])      # outboard end of the outlets
    e1, e2, eq = (lambda V: V[:, 1] - r1(q_(V))), (lambda V: V[:, 1] - r2(q_(V))), (lambda V: q_(V) - end(V[:, 1]))
    for fn, lv in ((e1, (.004, .0024, .0012, 0, -.0014, -.0024, -.0034, -.0046, -.0058, -.0070, -.0095)), (e2, (.004, .0024, .0012, 0, -.0014, -.0024, -.0034, -.0046, -.0058, -.0070, -.0095)), (eq, (0, -.003, -.006, -.009))):
        for c in lv:
            lo.split(lambda V, N: (fn(V) - c, np.ones(len(V), bool), N * 0), snap=1e-5)
    lo.refine(lambda q: np.ones(len(q), bool), .0032 if quality == "final" else .0042, 6)
    DEEP = .042

    def blades(V, N):
        q, y = q_(V), V[:, 1]; a, b = e1(V), e2(V)
        k = 1 - smooth01((eq(V) + .009) / .009); soft = 1 - smooth01((eq(V) + .030) / .045)
        up1 = -.001 + .0150 * (1 - np.clip(a / np.maximum(lead(q) - r1(q), .02), 0, 1)) ** 1.5
        f = np.clip((r1(q) - .007 - y) / np.maximum(r1(q) - .007 - r2(q), .02), 0, 1); up2 = -DEEP + (DEEP + .0140) * (1 - (1 - f) ** 1.9)
        nose = lambda e: .0022 * (1 - np.sqrt(np.clip(1 - np.clip(1 - e / .0024, 0, 1) ** 2, 0, 1)))      # rolled trailing edge
        drop = lambda e: smooth01(-e / .007)
        h = np.where(a >= 0, up1 - nose(a), np.where(b >= 0, np.minimum(up2, 1.) - nose(b), 0))
        h1 = .0118 * (1 - drop(a)) + np.where(b >= 0, up2 - nose(b), 0) * drop(a); h = np.where((a < 0) & (b >= 0), h1, h)
        h = np.where(b < 0, .0118 * (1 - drop(b)) - DEEP * drop(b), h)
        h = np.where(h > -.001, -.001 + (h + .001) * soft, h); h = -.001 * (1 - k) + h * k + (1 - k) * np.maximum(h + .001, 0)
        d = np.nan_to_num(np.abs(closest(V, N, lc, True, .02)[0]), nan=.02) - .0018; t = np.clip(1 - d / .0022, 0, 1)
        h = np.where(h < -.001, -.001 + (h + .001) * smooth01((d - .0022) / .0060), h)      # a narrow flange frames the outlets
        return N * (h - .0020 * (1 - np.sqrt(np.clip(1 - t * t, 0, 1))))[:, None]
    B0, N0 = lo.V.copy(), lo.N.copy(); lo.displace(blades); sk = [lo]
    for L, cl in lo.loops():      # skirt under the rim, straight down along the body normal
        i = np.array(L); sk.append(grid(lo.V[i][:, None] - N0[i][:, None] * np.linspace(0, .022, 5)[None, :, None], closed_u=cl))
    add("Louvre", join(sk), "PlasticBlack")
    c = resample(lc, .005, True); N, O = _frames(M, c, True)
    if np.sum(O * (c.mean(0) - c)) > 0:
        O = -O
    add("Louvre_Well", grid(c[:, None] + O[:, None] * .0036 - N[:, None] * np.linspace(.0045, .052, 8)[None, :, None], closed_u=True), "UnderbodyBlack")
    # wheel arches and closing walls
    add("Liner_F", liner(2.450, .309, .403, .900, .585, -25, 205), "UnderbodyBlack")
    add("Liner_R", liner(-.003, .325, .421, .915, .545, -25, 205, vent=(134, .800)), "UnderbodyBlack")
    add("Wall_FR", curtain(net["fend_rear"][0], (-.30, 0, 0)), "UnderbodyBlack")
    add("Wall_FF", curtain(net["bumper_arch"][0], (-.28, 0, 0)), "UnderbodyBlack")
    add("Wall_RR", curtain(net["rtips"][0], (-.26, 0, 0)), "UnderbodyBlack")
    for n, k, dy, q in (("Closing_Front", "fblack", -.062, lambda c: (c[:, 1] > 3.02)), ("Closing_Rear", "rblack", -.075, lambda c: c[:, 1] < -.55)):
        b = P[k]; b = b.compact(q(b.V[b.F].mean(1))); add(n, b.offset(dy), "UnderbodyBlack", True)
    # floor
    def plate(x0, x1, y0, y1, z=.118, th=.018):
        r = .012; ys = np.linspace(y0, y1, 24)
        sec = [(x0, 0), (x1 - r, 0), (x1 - r * .3, r * .3), (x1, r), (x1, th + .03)]
        return grid(np.array([[(x, y, z + dz) for x, dz in sec] for y in ys]), flip=True)
    add("Floor_Mid", plate(0, .58, -.47, 3.22), "UnderbodyBlack", True)
    add("Floor_Sill", plate(.56, .835, .40, 2.05), "UnderbodyBlack")
    add("Floor_Front", plate(.56, .74, 2.86, 3.15), "UnderbodyBlack")
    return out


def _object(ctx, name, m, mat):
    import bpy
    me = bpy.data.meshes.new(name); F = m.F
    a = np.linalg.norm(np.cross(m.V[F[:, 1]] - m.V[F[:, 0]], m.V[F[:, 2]] - m.V[F[:, 0]]), axis=1)
    F = F[a > 1e-12]
    me.vertices.add(len(m.V)); me.vertices.foreach_set("co", m.V.astype(np.float32).ravel())
    me.loops.add(F.size); me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, F.size, 3, dtype=np.int32))
    me.update(calc_edges=True); me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
    me.normals_split_custom_set_from_vertices(m.N.astype(np.float32).tolist())
    me.materials.append(ctx.mat(mat)); me.update()
    ob = bpy.data.objects.new(name, me); ctx.collection.objects.link(ob); ob.parent = ctx.root
    return ob


def build(ctx):
    res = {}
    for n, (m, mat, sym) in parts(ctx.quality).items():
        if sym:
            nm = "P992_Body_" + n; res[nm] = _object(ctx, nm, m.mirrored(), mat)
        else:
            for sfx, mm in (("_R", m), ("_L", m.left())):
                nm = "P992_Body_" + n + sfx; res[nm] = _object(ctx, nm, mm, mat)
    return res


if __name__ == "__main__":      # refit the stored door sheet to the current cage
    p = os.path.join(HERE, "body_data.json"); D = _data(); D.pop("door_sheet", None); _data = lambda: D
    D["door_sheet"] = np.round(panels("sheet"), 6).tolist(); s = open(p).read()
    json.dump(D, open(p, "w"), separators=(", ", ": ") if '": [[' in s else (",", ":"))
