"""heroes_sculpt: shared craft for heroes*.py and creatures_fx*.py (see HEROES_API.md): sculpted bodies from blended distance
fields, two-bone IK, key tables, and a cloth solver whose result is baked to one shape per frame (any frame renders alone)."""
import math
import numpy as np
import people_core as K
from heroes_core import *  # noqa


# ---------------------------------------------------------------- key tables
def kf(t, keys, ease=True):
    """Keyed value: keys = [(time, scalar or vector), ...]; monotone cubic through the keys (flat where two keys repeat a value)."""
    t = np.asarray(t, float)
    x = np.array([k[0] for k in keys], float); y = np.array([np.atleast_1d(k[1]) for k in keys], float)
    h = np.diff(x)[:, None]; d = np.diff(y, axis=0) / h
    m = np.zeros_like(y)
    if ease and len(x) > 2:
        a, b = d[:-1], d[1:]
        w1, w2 = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]
        with np.errstate(divide="ignore", invalid="ignore"):
            m[1:-1] = np.where(a * b > 0, (w1 + w2) / (w1 / a + w2 / b), 0)
    tc = np.clip(t, x[0], x[-1]); i = np.clip(np.searchsorted(x, tc, side="right") - 1, 0, len(x) - 2)
    hh = h[i]; u = ((tc - x[i]) / h[i, 0])[:, None]
    out = (2 * u ** 3 - 3 * u ** 2 + 1) * y[i] + (u ** 3 - 2 * u ** 2 + u) * hh * m[i] + (3 * u ** 2 - 2 * u ** 3) * y[i + 1] + (u ** 3 - u ** 2) * hh * m[i + 1]
    return out[:, 0] if np.ndim(keys[0][1]) == 0 else out


def slerp(R0, R1, e):
    """Rotation from R0 to R1 (3,3), fraction e (T,)."""
    D = R0.T @ R1
    c = np.clip((np.trace(D) - 1) / 2, -1, 1); a = math.acos(c)
    ax = np.array([D[2, 1] - D[1, 2], D[0, 2] - D[2, 0], D[1, 0] - D[0, 1]])
    if np.linalg.norm(ax) < 1e-6:
        ax = np.array([0, 0, 1.0])
    return R0 @ rot(unit(ax), a * np.asarray(e, float))


def mirror_x(v):
    return np.asarray(v, float) * [-1, 1, 1]


# ---------------------------------------------------------------- limbs by target
def ik(sk, Gd, J, chain, parent, target, pole, w=None):
    """Turn a two-bone limb (names a, b[, end]) so that the tail of b reaches target (T,3); pole = side the joint bends to. w blends from the present pose."""
    a, b = chain[:2]
    l1, l2 = sk.length(a), sk.length(b)
    A = J[a]; cur = sk.tip(b, Gd, J)
    w = np.ones(len(A)) if w is None else np.asarray(w, float)
    tgt = cur + (np.asarray(target, float) - cur) * w[:, None]
    d = tgt - A; L = np.linalg.norm(d, axis=1)
    Lc = np.clip(L, abs(l1 - l2) + .02, (l1 + l2) * .998); dh = d / np.maximum(L, 1e-6)[:, None]
    mid = sk.tip(a, Gd, J) - A
    pole = np.broadcast_to(np.asarray(pole, float), A.shape) * w[:, None] + unit(mid - (mid * dh).sum(1, keepdims=True) * dh) * (1 - w)[:, None]
    pn = unit(pole - (pole * dh).sum(1, keepdims=True) * dh)
    ca = np.clip((l1 * l1 + Lc * Lc - l2 * l2) / (2 * l1 * Lc), -1, 1); sa = np.sqrt(1 - ca * ca)
    e = A + l1 * (ca[:, None] * dh + sa[:, None] * pn)
    end = A + Lc[:, None] * dh
    P = Gd[parent]
    for n, v in ((a, e - A), (b, end - e)):
        Gd[n] = P @ align(sk.dir(n), unit(np.einsum("tji,tj->ti", P, v)))
    J[b] = e
    if len(chain) > 2:
        n = chain[2]
        if parent == "chest":
            Gd[n] = P @ align(sk.dir(n), unit(np.einsum("tji,tj->ti", P, end - e)))
        J[n] = end
    return J


# ---------------------------------------------------------------- cloth
class Cloth:
    """Grid cloth (nu, nv) solved with small steps and position constraints. pins: list of (iu, iv) held on given tracks."""

    def __init__(s, rest, pins, stretch=1.0, bend=.25, gravity=9.81, drag=1.3, lift=1.0, mass=.35, damp=.6):
        s.X = np.asarray(rest, float); s.nu, s.nv = s.X.shape[:2]
        s.pins = np.array(pins, int); s.g, s.drag, s.lift, s.m, s.damp = gravity, drag, lift, mass, damp
        s.w = np.ones((s.nu, s.nv)); s.w[s.pins[:, 0], s.pins[:, 1]] = 0
        S = slice; s.con = []

        def add(a, b, k):
            wa, wb = s.w[a], s.w[b]
            if wa.size == 0:
                return
            L = np.linalg.norm(s.X[a] - s.X[b], axis=-1)
            s.con.append((a, b, L, k * wa / np.maximum(wa + wb, 1e-9), k * wb / np.maximum(wa + wb, 1e-9)))
        n, m = s.nu, s.nv
        al = S(None)
        for st, k in ((1, stretch), (2, bend)):
            for o in range(2 * st):
                if o >= 2 * st:
                    continue
                iu = np.array([i for i in range(n - st) if (i // st) % 2 == (o // st) and i % st == o % st], int)
                iv = np.array([i for i in range(m - st) if (i // st) % 2 == (o // st) and i % st == o % st], int)
                if len(iu):
                    add(np.ix_(iu, np.arange(m)), np.ix_(iu + st, np.arange(m)), k)
                if len(iv):
                    add(np.ix_(np.arange(n), iv), np.ix_(np.arange(n), iv + st), k)
        for o in (0, 1):
            iu = np.arange(o, n - 1, 2)
            if len(iu) and m > 1:
                add(np.ix_(iu, np.arange(m - 1)), np.ix_(iu + 1, np.arange(1, m)), .35)
                add(np.ix_(iu, np.arange(1, m)), np.ix_(iu + 1, np.arange(m - 1)), .35)
        d = np.linalg.norm(np.diff(s.X, axis=0), axis=-1).mean() * np.linalg.norm(np.diff(s.X, axis=1), axis=-1).mean()
        s.area = d

    def run(s, tracks, fps, wind, caps=None, box=None, sub=10, warm=1.0, seed=1, gust=.25, thick=.02, vel0=None):
        """tracks (T, npins, 3); wind (3,) or (T,3); caps = list of (A (T,3), B (T,3), ra, rb); box = (lo, hi). Returns (T, nu*nv, 3)."""
        T = len(tracks); h = 1.0 / fps / sub
        wind = np.broadcast_to(np.asarray(wind, float), (T, 3))
        caps = caps or []
        # start from the rest sheet carried rigidly to the first pin positions
        pr = s.X[s.pins[:, 0], s.pins[:, 1]]; c0, c1 = pr.mean(0), tracks[0].mean(0)
        U, _, Vt = np.linalg.svd((pr - c0).T @ (tracks[0] - c1)); D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))])
        R = Vt.T @ D @ U.T
        P = (s.X - c0) @ R.T + c1
        v0 = (tracks[1] - tracks[0]).mean(0) * fps if vel0 is None else np.asarray(vel0, float)
        V = np.tile(v0, (s.nu, s.nv, 1)); out = np.empty((T, s.nu * s.nv, 3))
        W3 = s.w[..., None]; nw = int(warm * fps)
        uu, vv = np.meshgrid(np.linspace(0, 1, s.nu), np.linspace(0, 1, s.nv), indexing="ij")
        for fi in range(-nw, T):
            f0 = max(fi - 1, 0); f1 = max(fi, 0)
            still = fi <= 0
            off = v0 / fps * fi if still else 0.0                       # during warm-up the first pose glides in at its own speed
            tm = fi / fps
            q = 2 * np.pi * (1.7 * tm - 1.3 * vv + .7 * uu + seed * .37)
            gu = 1 + gust * (np.sin(q) + .6 * np.sin(2.3 * q + 1.1 + 5 * uu))
            sidev = gust * np.sin(1.6 * q + 2 + 3 * vv)
            for k in range(sub):
                a = (k + 1) / sub
                pin = tracks[0] + (off - v0 / fps * (1 - a)) if still else tracks[f0] * (1 - a) + tracks[f1] * a
                Q = P.copy()
                du = np.gradient(P, axis=0) if s.nu > 2 else np.repeat(P[1:] - P[:1], s.nu, 0)
                dv = np.gradient(P, axis=1)
                N = np.cross(du, dv); N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
                rel = wind[f1] * gu[..., None] - V
                rn = (rel * N).sum(-1, keepdims=True); sp = np.linalg.norm(rel, axis=-1, keepdims=True)
                F = .5 * 1.2 * (s.lift * 1.3 * sp * rn * N + s.drag * .06 * sp * rel) / s.m + .35 * sidev[..., None] * sp * N
                fm = np.linalg.norm(F, axis=-1, keepdims=True); F *= np.minimum(1, 400 / np.maximum(fm, 1e-6))
                V = (V + h * (F - np.array([0, 0, s.g]))) * (1 - s.damp * h)
                P = P + h * V * W3
                P[s.pins[:, 0], s.pins[:, 1]] = pin
                for it in range(2):
                    for A, B, L, ka, kb in s.con:
                        d = P[B] - P[A]; ln = np.sqrt((d * d).sum(-1)); c = ((ln - L) / np.maximum(ln, 1e-9))[..., None] * d
                        P[A] += ka[..., None] * c; P[B] -= kb[..., None] * c
                for A, B, ra, rb in caps:
                    a0 = A[0] + (off - v0 / fps * (1 - a)) if still else A[f0] * (1 - a) + A[f1] * a
                    b0 = B[0] + (off - v0 / fps * (1 - a)) if still else B[f0] * (1 - a) + B[f1] * a
                    ab = b0 - a0; tt = np.clip(((P - a0) @ ab) / max(ab @ ab, 1e-9), 0, 1)
                    d = P - (a0 + tt[..., None] * ab); ln = np.linalg.norm(d, axis=-1); r = ra + (rb - ra) * tt + thick
                    hit = (ln < r) & (s.w > 0)
                    if hit.any():
                        P[hit] += (d[hit] / np.maximum(ln[hit], 1e-6)[:, None]) * (r[hit] - ln[hit])[:, None]
                if box is not None:
                    lo, hi = np.asarray(box[0], float) - thick, np.asarray(box[1], float) + thick
                    ins = np.all((P > lo) & (P < hi), axis=-1) & (s.w > 0)
                    if ins.any():
                        p = P[ins]; dd = np.concatenate([p - lo, hi - p], 1); dd[:, [0, 3, 2]] = 9e9      # out through the front, back or top only
                        j = dd.argmin(1); ax = j % 3
                        p[np.arange(len(p)), ax] = np.where(j < 3, lo[ax], hi[ax]); P[ins] = p; Q[ins] += .7 * (P[ins] - Q[ins])
                V = np.clip((P - Q) / h, -90, 90)
            if fi >= 0:
                out[fi] = P.reshape(-1, 3)
        return out


def bl_baked(ctx, name, Vt, F, mat, colour=None, sub=1, solid=0.0, smooth=True, uv=None):
    """Mesh whose vertices follow Vt (T,N,3): one absolute shape per frame, played by one key curve."""
    import bpy
    me = bl_mesh(f"{ctx.name}_{name}", Vt[0], F, smooth)
    if colour is not None:
        bl_color(me, np.broadcast_to(np.asarray(colour, float), (Vt.shape[1], 3)) if np.ndim(colour) == 1 else colour)
    if uv is not None:
        a = me.attributes.new("suv", "FLOAT_VECTOR", "POINT"); a.data.foreach_set("vector", np.c_[uv, 0 * uv[:, :1]].ravel())
    me.materials.append(mat)
    ob = ctx.obj(name, me)
    for i in range(len(Vt)):
        k = ob.shape_key_add(name=f"f{i:04d}", from_mix=False)
        k.data.foreach_set("co", np.asarray(Vt[i], np.float32).ravel()); k.interpolation = "KEY_LINEAR"
    sk = me.shape_keys; sk.use_relative = False
    pos = np.array([k.frame for k in sk.key_blocks])
    Anim(sk).key("eval_time", 0, ctx.frames, pos)
    if sub:
        m = ob.modifiers.new("sub", "SUBSURF"); m.levels = m.render_levels = sub
    if solid:
        m = ob.modifiers.new("sol", "SOLIDIFY"); m.thickness = solid; m.offset = 0
    return ob


# ---------------------------------------------------------------- the performer's body (T pose, same skeleton as heroes_city.human_skel)
def body_field(style="acrobat"):
    f = [K.trunk((.86, .92, .99, 1.07, 1.16, 1.26, 1.36, 1.44, 1.505), (.085, .158, .164, .143, .131, .146, .166, .150, .075),
                 (.06, .098, .104, .092, .085, .098, .108, .088, .055), (-.01, -.012, -.008, 0, .002, .004, .002, -.008, -.012), 2.3),
         K.limb((0, -.015, 1.47), (0, .008, 1.62), (0, 1), (.060, .052))]
    for m in (1, -1):
        f += [K.ellipsoid((m * .078, .080, 1.365), (.088, .045, .062)), K.ellipsoid((m * .075, -.075, .945), (.088, .072, .092)),
              K.ellipsoid((m * .115, -.055, 1.30), (.060, .055, .125)), K.limb((m * .03, -.03, 1.56), (m * .17, -.01, 1.475), (0, 1), (.045, .045)),
              K.ellipsoid((m * .195, 0, 1.462), (.068, .064, .066)),
              K.limb((m * .20, 0, 1.46), (m * .47, 0, 1.46), (0, .35, .75, 1), (.052, .056, .046, .040), bow=(0, 0, .006)),
              K.limb((m * .47, 0, 1.46), (m * .735, 0, 1.46), (0, .25, .7, 1), (.041, .047, .034, .028)),
              K.limb((m * .10, 0, .94), (m * .13, .004, .505), (0, .3, .75, 1), (.090, .087, .062, .053), bow=(m * .006, .018, 0)),
              K.limb((m * .13, .004, .505), (m * .15, -.006, .10), (0, .3, .7, 1), (.052, .058, .040, .037), bow=(m * .004, -.020, 0)),
              K.limb((m * .15, -.055, .050), (m * .155, .165, .032), (0, .3, .75, 1), (.042, .045, .042, .028), flat=1.12)]
    g = K.union(f, .035)
    hands = []
    for m in (1, -1):
        if style == "acrobat":                                               # closed fists for the bar
            hands += [K.rbox((m * .795, .008, 1.455), (.046, .040, .034), .022), K.limb((m * .76, .04, 1.45), (m * .81, .052, 1.44), (0, 1), (.014, .012))]
        else:                                                                 # relaxed, slightly curled fingers
            hands += [K.rbox((m * .785, .004, 1.460), (.048, .040, .017), .015), K.limb((m * .755, .035, 1.452), (m * .815, .066, 1.430), (0, 1), (.014, .010))]
            for i, y in enumerate((.031, .011, -.010, -.029)):
                L = (.078, .088, .082, .066)[i]
                hands += [K.limb((m * .825, y, 1.460), (m * (.825 + .55 * L), y * 1.05, 1.449), (0, 1), (.0105, .0095)), K.limb((m * (.825 + .55 * L), y * 1.05, 1.449), (m * (.825 + .95 * L), y, 1.418), (0, 1), (.0095, .008))]
    h = [K.ellipsoid((0, -.004, 1.708), (.076, .096, .088)), K.ellipsoid((0, .026, 1.665), (.060, .068, .082)), K.ellipsoid((0, .066, 1.600), (.030, .026, .026)),
         K.limb((-.045, .072, 1.708), (.045, .072, 1.708), (0, .5, 1), (.018, .022, .018)), K.limb((0, .088, 1.692), (0, .108, 1.652), (0, 1), (.010, .015)),
         K.ellipsoid((.044, .062, 1.663), (.022, .024, .020)), K.ellipsoid((-.044, .062, 1.663), (.022, .024, .020))]
    head = K.union(h, .022)
    parts = [g, K.union(hands, .012), head]
    if style == "watcher":                                                    # deep hood with a real opening, coat skirt, thick collar
        hood = K.union([K.ellipsoid((0, -.018, 1.705), (.118, .142, .135)), K.limb((0, .05, 1.800), (0, .150, 1.772), (0, 1), (.052, .020)),
                        K.limb((0, -.02, 1.60), (0, -.035, 1.47), (0, 1), (.108, .155)), K.ellipsoid((0, -.12, 1.62), (.07, .06, .10))], .05)
        hole = K.union([K.ellipsoid((0, .115, 1.688), (.080, .120, .100)), K.ellipsoid((0, .10, 1.60), (.058, .085, .055))], .03)
        parts.append(lambda p: K.smax(hood(p), -hole(p), .015))
        fold = lambda p: .006 * np.sin(p[:, 2] * 46 + 3 * np.sin(p[:, 0] * 21) + p[:, 1] * 17) * np.sin(p[:, 0] * 31 + 1.3)
        coat = [K.trunk((.80, .86, .95, 1.05, 1.16, 1.28, 1.40, 1.50), (.190, .196, .194, .172, .170, .188, .198, .110), (.135, .138, .136, .118, .115, .128, .130, .080), (-.005,) * 8, 2.4)]
        for m in (1, -1):
            coat += [K.limb((m * .17, 0, 1.46), (m * .47, 0, 1.455), (0, .4, 1), (.080, .070, .060)), K.limb((m * .47, 0, 1.455), (m * .73, 0, 1.455), (0, .5, 1), (.060, .058, .050)),
                     K.limb((m * .105, 0, .90), (m * .135, 0, .50), (0, 1), (.106, .078)), K.limb((m * .135, 0, .50), (m * .15, -.004, .17), (0, .6, 1), (.078, .070, .066))]
        cu = K.union(coat, .03); parts.append(lambda p: cu(p) + fold(p))
        parts.append(K.limb((0, .012, 1.565), (0, .0, 1.50), (0, .5, 1), (.088, .108, .120)))
    elif style == "partner":
        parts += [K.union([K.ellipsoid((0, -.004, 1.712), (.092, .112, .102)), K.limb((0, -.07, 1.76), (0, -.17, 1.70), (0, 1), (.038, .012))], .04),
                  K.rbox((0, -.135, 1.31), (.10, .045, .16), .035)]
    else:                                                                     # belt knot and thicker forearm and shin wraps
        parts += [K.trunk((.985, 1.0, 1.045, 1.06), (.150, .163, .156, .143), (.09, .110, .106, .088), (-.004,) * 4, 2.3)]
        for m in (1, -1):
            wr = lambda q, m=m: .0035 * np.sin(q[:, 0] * 210 + 3 * q[:, 2] * 40)
            a = K.limb((m * .53, 0, 1.46), (m * .73, 0, 1.46), (0, .3, 1), (.050, .049, .036)); parts.append(lambda p, a=a, wr=wr: a(p) + wr(p))
            b = K.limb((m * .135, -.010, .42), (m * .15, -.006, .12), (0, .3, 1), (.057, .060, .045), bow=(0, -.012, 0)); parts.append(lambda p, b=b: b(p) + .0035 * np.sin(p[:, 2] * 200 + 30 * p[:, 0]))
    return K.union(parts, .010)


_BODY = {}


def body_mesh(style, cell=.0125):
    if style not in _BODY:
        _BODY[style] = K.mesh_field(body_field(style), (-.97, -.26, -.03), (.97, .30, 1.90), cell)
    return _BODY[style]


def fabric(name, rough=.6, sheen=.3, weave=220.0, bump=.25, spec=.4, coat=0.0, translucent=0.0, emit=0.0):
    """Cloth surface that reads 'Col', with fine weave and larger creases in object space."""
    import bpy
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bl_mat(name, rough=rough, sheen=sheen, spec=spec, coat=coat, translucent=translucent)
    nt = m.node_tree; N, L = nt.nodes, nt.links; bs = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    a = N.new("ShaderNodeTexNoise"); a.inputs["Scale"].default_value = 14.0; a.inputs["Detail"].default_value = 4.0; a.inputs["Distortion"].default_value = 1.2
    L.new(tc.outputs["Object"], a.inputs["Vector"])
    b = N.new("ShaderNodeBump"); b.inputs["Strength"].default_value = bump; b.inputs["Distance"].default_value = .012
    L.new(a.outputs[0], b.inputs["Height"]); L.new(b.outputs[0], bs.inputs["Normal"])
    if emit:
        L.new(N["Attribute"].outputs["Color"], bs.inputs["Emission Color"]); bs.inputs["Emission Strength"].default_value = emit
    return m
