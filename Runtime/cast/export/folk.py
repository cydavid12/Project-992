#!/usr/bin/env python3
"""The people of the streets: avatar library (mesh, skin, cloth from photographs of the makers, MIT licence) and its recorded motion -> cache/runtime/cast/raw/people_folk.p9ca, sheets -> cache/runtime/cast/folk/sheet.
folk.py [--only=Name,...]   after folk_fetch.sh, folk_skin.py, folk_read.py (install.sh does it all)
Per person: four detail levels (the two far ones packed so that EVERYBODY is one draw call), a table of poses with pinned feet, sixteen sets of colours, a mask that says what is cloth of the upper body, what is skin."""
import os, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..")); sys.path[:0] = [HERE]
import folk_acts  # noqa: E402
import folk_dog as K9  # noqa: E402
import folk_face as FACE  # noqa: E402
import folk_move as M  # noqa: E402
import store  # noqa: E402
F = os.path.join(ROOT, "cache", "runtime", "cast", "folk"); OUT = os.path.join(ROOT, "cache", "runtime", "cast", "raw"); C = np.array([[1., 0, 0], [0, 0, 1], [0, -1, 0]])
FPS = 8; LONG = 8.5; COLOURS = 16; TRIS = (7400, 2700, 900, 260); SHEET = (1024, 1536)
# name: where they belong (s summer street, a cooler days, e evening, b beach, j jogs, c child, p police, g guard, w works, o office) and what the clothes allow: T the top takes other colours, S its long sleeves can be short, L long trousers take other colours or end above the knee, H hair of this head may be darker
CAST = {"Female_Adult_01": "sa TLH", "Female_Adult_02": "sa TSH", "Female_Adult_03": "se TLH", "Female_Adult_05": "a LH", "Female_Adult_08": "sa TLH", "Female_Adult_11": "ae H", "Female_Adult_12": "sa H", "Female_Adult_13": "sa LH", "Female_Adult_14": "a LH", "Female_Adult_15": "sae TSH",
        "Female_Adult_17": "s TLH", "Female_Party_01": "se H", "Female_Party_02": "se H", "Business_Female_01": "ao H", "Sports_Female_01": "b H", "Sports_Female_02": "sj TLH",
        "Male_Adult_01": "s TH", "Male_Adult_02": "sa TSLH", "Male_Adult_04": "a LH", "Male_Adult_06": "sa TSLH", "Male_Adult_08": "sae TLH", "Male_Adult_09": "s TLH", "Male_Adult_11": "se TLH", "Male_Adult_12": "a LH", "Male_Adult_14": "sae TSL", "Male_Adult_16": "s TLH",
        "Male_Adult_18": "a TSL", "Male_Adult_20": "a TSLH", "Business_Male_05": "o H", "Business_Male_06": "soe TSLH", "Business_Male_07": "so TSL", "Male_Child_01": "c TSLH", "Male_Child_02": "c", "Female_Child_01": "c TLH", "Sports_Male_01": "b H", "Sports_Male_04": "j TH",
        "Security_Male_01": "g", "Security_Female_01": "g", "Police_Male_06": "p", "Delivery_Male_01": "a", "Construction_Male_07": "w"}
can = lambda n, k: k in CAST[n].split()[1] if " " in CAST[n] else False
# cloth of a warm city: linear-ish display colours; the first four sets keep the garment as it was made
TOPS = [None, None, None, None, (.90, .90, .88), (.62, .76, .90), (.93, .62, .52), (.60, .83, .74), (.13, .17, .28), (.10, .10, .11), (.62, .62, .63), (.80, .70, .55), (.94, .80, .42), (.72, .18, .17), (.12, .42, .45), (.52, .56, .40)]
# trousers and shorts: stone, white linen, sand, light denim, denim, navy, black, olive, grey, dusty rose, terracotta
LEGS = [(.72, .64, .52), (.88, .87, .83), (.60, .50, .37), (.52, .62, .72), (.26, .35, .48), (.12, .15, .24), (.09, .09, .10), (.34, .35, .26), (.52, .52, .53), (.76, .55, .52), (.58, .33, .24)]
lum = lambda c: c @ np.array([.2126, .7152, .0722])


def load(n):
    z = dict(np.load(os.path.join(F, "npz", n + ".npz"))); z["bones"] = np.array([str(b).replace("Bip02", "Bip01") for b in z["bones"]])      # the children's skeleton has its own number
    if "w" in z and (z["w"].sum(1) < .5).any(): k = z["w"].sum(1) < .5; c = z["co"]; z["w"][k] = z["w"][~k][np.argmin(((c[k][:, None] - c[~k][None]) ** 2).sum(2), 1)]      # a point nobody holds goes with its neighbour
    return z


def collapse(names):
    out = []
    for b in names:
        b = b.replace("Bip01 ", ""); s = b[:2]; k = b[2:]
        if b in M.CHAIN: t = b
        elif s in ("L ", "R ") and k.startswith("Finger"): t = s + ("Finger0" if k[6] == "0" else "Finger2" if len(k) == 7 else "Finger21")
        elif s in ("L ", "R ") and k.startswith("Toe"): t = s + "Toe0"
        elif s in ("L ", "R "): t = s + next((q for q in ("Clavicle", "UpperArm", "Forearm", "Hand", "Thigh", "Calf", "Foot") if q[:4] in k), "UpperArm")
        else: t = "Head"
        out.append(M.IX[t] if b != "Bip01" else 0)
    return np.array(out)


def model(n):
    z = load(n); B = M.body(z); col = collapse([str(b) for b in z["bones"]]); W = np.zeros((len(z["co"]), len(M.BONES)))
    for i, c in enumerate(col): W[:, c] += z["w"][:, i]
    V = z["co"] @ M.TURN.T; lv = z["lv"]; uv = z["uv"].copy(); tri, mat = z["tri"], z["mat"]; names = [str(x) for x in z["mats"]]; part = np.zeros(len(lv), int)
    for i, m in enumerate(names):
        c = tri[mat == i].ravel(); part[c] = 0 if "body" in m else 1 if "head" in m else 2 if "opacity" in m else 3
    v = uv[:, 1]; uv[:, 1] = 1 - v; sheet = np.zeros_like(uv); k = part == 0; sheet[k] = uv[k] * [1, 2 / 3]; k = part == 1; sheet[k] = uv[k] * [.5, 1 / 3] + [0, 2 / 3]; k = part == 2; sheet[k] = uv[k] * [.5, 1 / 3] + [.5, 2 / 3]
    key = np.concatenate([lv[:, None], np.round(sheet * 8192), np.round(z["no"] * 60)], 1); _, u, J = np.unique(key, axis=0, return_index=True, return_inverse=True); J = J.ravel(); I = J[tri]; keep = part[tri[:, 0]] < 3; I = I[keep]; hair = part[tri[keep, 0]] == 2
    w = W[lv[u]]; o = np.argsort(-w, 1)[:, :4]; ww = np.take_along_axis(w, o, 1); ww /= np.maximum(ww.sum(1, keepdims=True), 1e-9)
    leg = np.zeros(len(u), bool)
    if can(n, "L"):                                                      # the trousers are their own islands of the sheet, from the waist to the shoe
        from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
        q = V[lv[u]]; tall = q[:, 2].max(); _, weld = np.unique(np.round(np.concatenate([q, sheet[u]], 1), 4), axis=0, return_inverse=True); weld = weld.ravel(); t = weld[I]; _, isle = connected_components(coo_matrix((np.ones(len(t) * 2), (np.r_[t[:, 0], t[:, 1]], np.r_[t[:, 1], t[:, 2]])), shape=(weld.max() + 1,) * 2), False); isle = isle[weld]
        for c in np.unique(isle): k = isle == c; up = q[k, 2] / tall; leg[k] = (up.min() < .13) and (.35 < up.max() < .65)
    return B, dict(leg=leg, p=V[lv[u]], n=z["no"][u] @ M.TURN.T, uv=sheet[u], j=o, w=ww, i=I, hair=hair, part=part[u])


def shade(m, dirs=64):
    """How open to the sky each point is, by the body itself: armpits, neck, between the legs."""
    p, I = m["p"], m["i"][~m["hair"]]; r = np.random.default_rng(3); a, b, c = p[I[:, 0]], p[I[:, 1]], p[I[:, 2]]; ar = np.linalg.norm(np.cross(b - a, c - a), axis=1); q = r.choice(len(I), 90000, p=ar / ar.sum()); u, v = r.random((2, 90000)); f = u + v > 1; u[f], v[f] = 1 - u[f], 1 - v[f]; S = np.concatenate([a[q] + (b - a)[q] * u[:, None] + (c - a)[q] * v[:, None], p]); out = np.zeros(len(p)); tot = np.zeros(len(p)); cell = .011
    for k in range(dirs):
        z = 1 - 1.55 * (k + .5) / dirs; t = k * 2.39996; d = np.array([np.cos(t) * np.sqrt(1 - z * z), np.sin(t) * np.sqrt(1 - z * z), z]); x = M.unit(np.cross(d, [.3, .8, .1])); y = np.cross(d, x); g = np.floor(np.stack([S @ x, S @ y], 1) / cell).astype(int); g -= g.min(0); id_ = g[:, 0] * (g[:, 1].max() + 1) + g[:, 1]; h = S @ d; top = np.full(id_.max() + 1, -9.); np.maximum.at(top, id_, h)
        co = np.maximum(m["n"] @ d, 0) * (1 if z > 0 else .5); out += co * (top[id_[-len(p):]] < h[-len(p):] + .022 + .02 * (1 - np.minimum(co, 1))); tot += co
    return np.clip(out / np.maximum(tot, 1e-6), 0, 1)


def paint(n, m, H):
    """Sheets as the app wants them: colour as it is; normal x, y, gloss, and what the cloth is (1 top that may change colour, .5 skin, 0 the rest; for hair cards their cover)."""
    from PIL import Image; from scipy import ndimage as nd
    c = Image.open(os.path.join(F, "tex", n + "_c.png")); g = np.asarray(Image.open(os.path.join(F, "tex", n + "_n.png")), np.uint8); h, w = g.shape[:2]; A = np.asarray(c.resize((w, h), Image.BOX), np.float32) / 255; rgb = A[..., :3]; body = w
    zmap = np.full((h, w), -1.); arm = np.zeros((h, w)); hand = np.zeros((h, w)); legs_ = np.zeros((h, w)); I = m["i"][~m["hair"]]; px = m["uv"] * [w, h]; W = np.zeros((len(m["p"]), len(M.BONES))); np.put_along_axis(W, m["j"], m["w"], 1)
    ia = [M.IX[f"{s} {b}"] for s in M.SIDE for b in ("UpperArm", "Forearm", "Clavicle")]; ih = [M.IX[f"{s} {b}"] for s in M.SIDE for b in ("Hand", "Finger2", "Finger21", "Finger0")]; wa, wh = W[:, ia].sum(1), W[:, ih].sum(1)
    for t in I:
        e = px[t]; k = int(np.ceil(max(np.linalg.norm(e[0] - e[1]), np.linalg.norm(e[1] - e[2]), np.linalg.norm(e[2] - e[0])) * 1.3)) + 1; a, b = np.meshgrid(np.linspace(0, 1, k + 1), np.linspace(0, 1, k + 1)); s = a + b <= 1.0001; a, b = a[s], b[s]; q = e[0] + (e[1] - e[0]) * a[:, None] + (e[2] - e[0]) * b[:, None]; x = np.clip(q.astype(int), 0, [w - 1, h - 1]); f = lambda v: v[t[0]] * (1 - a - b) + v[t[1]] * a + v[t[2]] * b
        zmap[x[:, 1], x[:, 0]] = f(m["p"][:, 2]); arm[x[:, 1], x[:, 0]] = f(wa); hand[x[:, 1], x[:, 0]] = f(wh); legs_[x[:, 1], x[:, 0]] = m["leg"][t[0]]
    face = rgb[body + int(.30 * w / 2):body + int(.42 * w / 2), int(.40 * w / 2):int(.60 * w / 2)].reshape(-1, 3); ref = np.median(face, 0); s = rgb.sum(2) + 1e-3; ch = rgb / s[..., None]; rc = ref / ref.sum(); dist = np.hypot(ch[..., 0] - rc[0], ch[..., 1] - rc[1]); L = lum(rgb); skin = np.clip((.062 - dist) / .02, 0, 1) * np.clip((L / lum(ref) - .38) / .1, 0, 1) * np.clip((1.75 - L / lum(ref)) / .2, 0, 1); skin = np.where(hand > .6, 1, skin); used = zmap >= 0
    top = used & (hand < .3) & ((zmap > .60 * H) & (zmap < .87 * H) | (arm > .35)); T = np.zeros((h, w)); med = .3
    if can(n, "T"):
        core = used & (zmap > .64 * H) & (zmap < .78 * H) & (arm < .2) & (skin < .4) & (np.arange(h)[:, None] < body); c0 = np.median(rgb[core], 0); l0 = lum(c0); med = float(lum(np.median(rgb[core] ** 2.2, 0))); k0 = c0 / (c0.sum() + 1e-3); low = used & (zmap > .47 * H) & (hand < .3) & (legs_ < .5); wide = 1. if np.ptp(k0) < .22 else 2.4      # a strong colour shifts in its folds
        near = np.clip((.075 * wide - np.hypot(ch[..., 0] - k0[0], ch[..., 1] - k0[1])) / .025, 0, 1) if l0 > .12 else np.clip((3.2 - L / (l0 + .02)) / 1., 0, 1); T = near * (1 - skin * (dist < .035)) * np.where(top, 1, np.where(low & (np.abs(np.log((L + .02) / (l0 + .02))) < .45), near, 0)); T[np.arange(h) >= body] *= .0; T *= legs_ < .5; T = nd.grey_closing(T, 5)
        T = np.asarray(Image.fromarray((T * 255).astype(np.uint8)).resize((w // 2, h // 2), Image.BOX).resize((w, h), Image.BILINEAR), np.float32) / 255; T = np.clip(T * 1.6 - .3, 0, 1)
    far, at = nd.distance_transform_edt(~used, return_indices=True); T, skin = (np.where(far < 10, v[at[0], at[1]], v) for v in (T, skin * used)); a = np.where(T > .3, .55 + .45 * T, .5 * skin);      # both run on past the seams of the sheet: no dark stitches
    a[body:, w // 2:] = A[body:, w // 2:, 3]; os.makedirs(os.path.join(F, "sheet"), exist_ok=True)
    x = np.asarray(c.convert("RGB"), np.float32).copy(); g = g.copy(); FACE.paint(m, x, g); c = Image.fromarray(np.rint(np.clip(x, 0, 255)).astype(np.uint8))
    c.convert("RGB").resize(SHEET, Image.LANCZOS).save(os.path.join(F, "sheet", n + "_c.png"), compress_level=1); Image.fromarray(np.dstack([g, np.rint(a * 255).astype(np.uint8)])).resize((SHEET[0] // 2, SHEET[1] // 2), Image.BOX).save(os.path.join(F, "sheet", n + "_n.png"), compress_level=1)
    low = legs_ > .5; legs = float(lum(np.median(rgb[low] ** 2.2, 0))) if low.sum() > 500 else .1; bare = rgb[(hand > .6) & (np.arange(h)[:, None] < body)]
    return med, [float(x) for x in np.median(bare, 0)], legs


def level(m, lod, n):
    """One reduced level. A fold in the face: the corners round it stay as they are, once more; if that does not help, the head counts a little more or less and all begins again."""
    if lod == 0 or n not in CAST: return reduce(m, lod, n, None)
    place = FACE.weld(m["p"]); best = None; most = max(TRIS[lod], len(reduce(m, lod, n, np.zeros(len(m["p"]), np.uint8))[0])) + 8      # locked corners must not cost triangles
    for more in (1., 1.25, .75, 1.5, .5):
        lock = np.zeros(len(m["p"]), np.uint8)
        for _ in range(5):
            parts = reduce(m, lod, n, lock, more); q = FACE.check(m, parts[0], FACE.WIDE); bad = np.concatenate([q[2].ravel(), q[3].ravel()]).astype(int)
            if not len(bad) and len(parts[0]) <= most: return parts
            if not len(bad): break
            near = np.isin(place[m["i"]], place[bad]).any(1); lock[np.isin(place, place[m["i"][near].ravel()])] = 1
        parts[0] = FACE.unfold(m, parts[0]); q = FACE.check(m, parts[0], FACE.WIDE); k = q[0] + q[1] + max(0, len(parts[0]) - most)
        if not best or k < best[0]: best = (k, parts)
        if k == 0: break
    return best[1]


def reduce(m, lod, n, lock, more=1.):
    import ctypes, meshoptimizer as mo, meshoptimizer.simplifier as ms; _f, _u, _z = ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_uint), ctypes.c_size_t
    ms.lib.meshopt_simplifyWithAttributes.argtypes = [_u, _u, _z, _f, _z, _z, _f, _z, _f, _z, ctypes.POINTER(ctypes.c_ubyte), _z, ctypes.c_float, ctypes.c_uint, _f]      # the wheel forgets to say so
    I = m["i"]; parts = []; z = m["p"][:, 2] / m["p"][:, 2].max(); big = 1 + (1.6 if lod > 1 else .5) * more * np.clip((z - (.76 if "Child" in n else .82)) / .05, 0, 1); mid = np.array([0, 0, .93 * m["p"][:, 2].max()]); Q = ((m["p"] - mid) * big[:, None] + mid).astype(np.float32) if n in CAST else m["p"].astype(np.float32)      # a head counts as larger than it is: the face keeps its corners
    for h in (False, True):
        J = I[m["hair"] == h]
        if not len(J) or h and lod > 1: continue
        share = min(1., TRIS[lod] / len(I))
        if share < 1:
            a = np.concatenate([m["n"], m["uv"] * 3], 1).astype(np.float32); d = np.zeros(J.size, np.uint32); k = mo.simplify_with_attributes(d, J.ravel().astype(np.uint32), Q, a, np.array([.012, .012, .012, .05, .05], np.float32), target_index_count=int(len(J) * share) * 3, target_error=1., options=mo.SIMPLIFY_ERROR_ABSOLUTE, result_error=np.zeros(1, np.float32), vertex_lock=lock); q = d[:k].reshape(-1, 3)
            if len(q) > TRIS[lod] * 1.15:                                # many small islands of the sheet: seams may then be bridged
                d = np.zeros(J.size, np.uint32); k = mo.simplify_sloppy(d, J.ravel().astype(np.uint32), Q, target_index_count=int(TRIS[lod] * 1.) * 3, target_error=1.); q = d[:k].reshape(-1, 3)
            J = q.astype(int)
        parts.append(J)
    return parts


# ---------------------------------------------------------------- motion
WALK = dict(m=["m_walk_neutral", "m_walk_neutral_01", "m_walk_neutral_02", "m_walk_cool_02", "m_walk_cool_01"], f=["f_walk_neutral", "f_walk_neutral_01", "f_walk_neutral_02", "f_walk_self-assured", "f_walk_neutral_03"])
SLOW = dict(m=["m_walk_neutral_01", "m_walk_slow_01", "m_walk_slow_02", "m_walk_cool_01"], f=["f_walk_slow_01", "f_walk_slow_02", "f_walk_stroll_01", "f_walk_cool_01"])
JOG = dict(m=["m_run_neutral_01"], f=["f_run_neutral_01"])
IDLE = ["idle_neutral_01", "idle_neutral_02", "idle_neutral_03", "idle_neutral_05", "idle_neutral_07", "idle_neutral_09"]


class Person:
    def __init__(s, n, B, m, H):
        z = load(n); s.B, s.H, s.n = B, H, n; s.r = np.random.default_rng(sum(map(ord, n))); s.g = "f" if "Female" in n else "m"; W = np.zeros((len(m["p"]), len(M.BONES))); np.put_along_axis(W, m["j"], m["w"], 1); s.sole = {}; s.rows, s.clips = [], {}; names = [str(b) for b in z["bones"]]
        s.inv = {b: B["R"][b].T for b in M.CHAIN}; s.thumb = {d: B["R"][f"{d} Finger0"].T @ (M.TURN @ z["rest"][names.index(f"Bip01 {d} Finger02")][:3, 3] - B["P"][f"{d} Finger0"]) for d in M.SIDE}
        for d in M.SIDE:
            q = m["p"][W[:, [M.IX[f"{d} Foot"], M.IX[f"{d} Toe0"]]].sum(1) > .6]; low = q[:, 2].min(); y0, y1 = q[:, 1].min(), q[:, 1].max(); at = lambda lo, hi: (lambda k: np.array([k[:, 0].mean(), k[:, 1].mean(), k[:, 2].min()]))(q[(q[:, 1] >= y0 + (y1 - y0) * lo) & (q[:, 1] <= y0 + (y1 - y0) * hi)])
            f, t = B["P"][f"{d} Foot"], B["P"][f"{d} Toe0"]; s.sole[d] = [B["R"][f"{d} Foot"].T @ (at(0, .16) - f), B["R"][f"{d} Toe0"].T @ (at(.62, .76) - t), B["R"][f"{d} Toe0"].T @ (at(.86, .97) - t)]
        s.slip = []

    def rec(s, n): return M.motion(load(f"{s.g}_{n}" if n[1] != "_" else n))
    def pick(s, l): return l[s.r.integers(len(l))]

    def put(s, name, R, P, prop=None, **kw):
        k = len(P["Pelvis"]); A = np.zeros((k, len(M.BONES), 3, 4))
        for i, b in enumerate(M.CHAIN): q = R[b] @ s.inv[b]; A[:, i, :, :3] = q; A[:, i, :, 3] = P[b] - q @ s.B["P"][b]
        if prop:
            what, hand, Rl, pl = prop; i = M.IX[what]; A[:, i, :, :3] = R[f"{hand} Hand"] @ Rl; A[:, i, :, 3] = P[f"{hand} Hand"] + M.app(R[f"{hand} Hand"], pl)
        if name in ("walk_walk", "wait"): kw["grip"] = np.round((P["R Finger2"] + P["R Finger21"]) / 2 @ C.T, 3).tolist()      # where a dog's lead ends
        G = np.zeros_like(A); G[..., :3] = C @ A[..., :3] @ C.T; G[..., 3] = A[..., 3] @ C.T; s.clips[name] = dict(row=sum(len(r) for r in s.rows), frames=k - 1, **kw); s.rows.append(G)

    def hold(s, R, P, what, hand):
        """A thing in the hand: turned as it must be in the middle of the clip, then it goes with the hand."""
        k = len(P["Pelvis"]) // 2; h = f"{hand} Hand"; grip = (P[f"{hand} Finger21"][k] + P[f"{hand} Finger0"][k] + R[f"{hand} Finger0"][k] @ s.thumb[hand]) / 2; eye = P["Head"][k] + [0, .06, .09]; up = np.array([0, 0, 1.])
        if what == "phone":
            y = M.unit(eye - grip); f = M.unit(P[f"{hand} Finger2"][k] - P[h][k]); z = M.unit(f - y * (f @ y)); grip = grip + y * .012 + z * .02
        elif what == "ear":
            what = "phone"; side = 1 if P[h][k][0] > P["Head"][k][0] else -1; y = np.array([-side, 0, 0.]); z = M.unit(np.array([0, -.45, .9])); grip = grip + y * .01
        elif what == "umbrella": z = M.unit(P["Head"][k] + [0, .10, .95] - grip); y = M.unit(np.cross(z, [1., 0, 0]))
        else: z = up; y = np.array([0, 1., 0])
        x = np.cross(y, z); return what, hand, R[h][k].T @ np.stack([x, y, z], 1), R[h][k].T @ (grip - P[h][k])

    def gait(s, name, rec, arms=None, what=None, sides=None, head=0.):
        m = s.rec(rec); n = len(m["P"]["Pelvis"]) - 1; R = {b: v[:n].copy() for b, v in m["R"].items()}; k = M.leg(s.B) / M.legm(m); p = m["P"]["Pelvis"][:n] * k; travel = (m["P"]["Pelvis"][n, 1] - m["P"]["Pelvis"][0, 1]) * k / n; p[:, 1] -= np.arange(n) * travel; p[:, :2] -= p[:, :2].mean(0)
        if arms: a = s.rec(arms); sides = sides or [s.hand(a)]; M.overlay(R, a, sides, head, .25)
        P = M.fk(s.B, R, p); i = M.ground(s.B, R, P, travel, s.sole); s.slip.append([name, max(i[d]["miss"][i[d]["on"]].max() for d in M.SIDE)]); prop = s.hold(R, P, what, sides[0]) if what else None
        for D in (R, P):
            for b in D: D[b] = np.concatenate([D[b], D[b][:1]])
        s.put(name, R, P, prop, stride=travel * n, speed=travel * n / (n / m["fps"]))

    def hand(s, a): return max(M.SIDE, key=lambda d: a["P"][f"{d} Hand"][:, 2].mean())

    def still(s, name, rec, what=None, seat=False, arms=None, head=0., long=LONG):
        m = s.rec(rec); n0 = len(m["P"]["Pelvis"]); n = min(int(long * FPS), int((n0 - 1) / m["fps"] * FPS)); start = int(s.r.integers(0, max(1, n0 - 1 - int(n / FPS * m["fps"])))) if not what else 0; x = np.minimum(start + np.arange(n) / FPS * m["fps"], n0 - 1.001); i = x.astype(int); f = (x - i); R = {b: M.ortho(v[i] * (1 - f)[:, None, None] + v[i + 1] * f[:, None, None]) for b, v in m["R"].items()}; q = m["P"]["Pelvis"]; p = (q[i] * (1 - f)[:, None] + q[i + 1] * f[:, None]) * (M.leg(s.B) / M.legm(m)); p[:, :2] -= p[:, :2].mean(0); sides = None
        if arms: a = s.rec(arms); sides = [s.hand(a)] if what else list(M.SIDE); M.overlay(R, a, sides, head, .6)
        elif what: sides = [s.hand(m)]
        M.closed(R, dict(Pelvis=p), 6)
        if seat: p[:, 2] += .46 + .052 * s.H - p[:, 2].mean(); p[:, 1] += .02
        P = M.fk(s.B, R, p); info = M.ground(s.B, R, P, 0., s.sole); s.slip.append([name, max(info[d]["miss"].max() for d in M.SIDE)]); prop = s.hold(R, P, what, sides[0]) if what else None
        for D in (R, P):
            for b in D: D[b] = np.concatenate([D[b], D[b][:1]])
        s.put(name, R, P, prop, fps=FPS)

    def all(s, tags):
        w = s.pick(WALK[s.g]); s.gait("walk_walk", w)
        if "j" in tags or "b" in tags or "s" in tags: s.gait("jog", s.pick(JOG[s.g]))
        s.gait("walk_talk", s.pick(SLOW[s.g])); s.gait("walk_pockets", s.pick(SLOW[s.g])); ids = list(s.r.permutation(IDLE))
        s.still("wait", ids[0]); s.still("look", s.pick(["idle_look_around_01", "idle_look_around_02"])); s.still("chat", s.pick(["gestic_talk_neutral_01", "gestic_talk_neutral_02", "gestic_talk_relaxed_01", "gestic_listen_neutral_01", "gestic_listen_relaxed_01"])); s.still("crossed", ids[1]); s.still("laugh", "gestic_laugh_low", long=5.)
        s.still("phone", "cell_phone_textmessage", "phone")
        if "c" not in tags:
            s.gait("walk_phone", w, "cell_phone_textmessage", "phone", head=.75); s.gait("walk_coffee", w, "drink_idle", "cup"); s.gait("walk_umbrella", w, "umbrella_idle_01", "umbrella"); s.still("umbrella", "umbrella_idle_01", "umbrella"); s.still("coffee", s.pick(["drink_idle", "drink_drinking"]), "cup"); s.still("call", "cell_phone_talk_01", "ear"); s.still("photo", "take_picture", "phone", long=5.)
            s.still("sit_sit", s.pick(["sit_chair_idle_neutral_01", "sit_chair_idle_neutral_02", "sit_chair_idle_relaxed_01"]), seat=True); s.still("sit_phone", "sit_chair_breathe_01", "phone", seat=True, arms="cell_phone_textmessage", head=.6); s.still("sit_chat", s.pick(["sit_table_gestic_shrug_01", "sit_table_gestic_thoughtful", "sit_chair_idle_relaxed_01"]), seat=True)
        if "s" in tags or "b" in tags or "e" in tags: s.still("act_clap", s.pick(["claphands_01", "claphands_02"]), long=3.)
        rest = {b: v[0] for b, v in s.rec("idle_neutral_01")["R"].items()}
        for a in folk_acts.KNOWS.get(s.n, ()):
            R, P, fps, grip, low = folk_acts.act(s.B, s.H, a, sum(map(ord, s.n)) + len(s.n), rest, s.sole); s.slip.append(["act_" + a, abs(low)])
            for D in (R, P):
                for b in D: D[b] = np.concatenate([D[b], D[b][:1]])
            s.put("act_" + a, R, P, fps=fps, grip=grip)
        if "e" in tags: s.still("dance", s.pick(["dancing_cool", "dancing_neutral"]), long=7.)


def things():
    """Umbrella, phone and cup in their own frames (z up along the shaft, the screen looks along y): points, normals, colour, bone, triangles."""
    P, N, K, J, T = [], [], [], [], []
    def grid(p, col, bone, closed_u=False, flat=False):
        p = np.asarray(p, float); a, b = p.shape[:2]; base = sum(len(x) for x in P); du = np.gradient(p, axis=1) if not closed_u else np.roll(p, -1, 1) - np.roll(p, 1, 1); dv = np.gradient(p, axis=0); n = M.unit(np.cross(du, dv) + 1e-12); P.append(p.reshape(-1, 3)); N.append(n.reshape(-1, 3)); K.append(np.tile(col, (a * b, 1))); J.append(np.full(a * b, M.IX[bone])); w = b if closed_u else b - 1
        q = np.array([[i * b + j, i * b + (j + 1) % b, (i + 1) * b + (j + 1) % b, (i + 1) * b + j] for i in range(a - 1) for j in range(w)]) + base; T.append(np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]))
    def tube(rs, zs, col, bone, k=8): t = np.arange(k) * 2 * np.pi / k; grid([[[r * np.cos(a), r * np.sin(a), z] for a in t] for r, z in zip(rs, zs)], col, bone, True)
    def box(x, y, z, col, bone):
        c = np.array([[i, j, k] for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]) * [x / 2, y / 2, z / 2]
        for f in ([0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]): q = c[f]; grid([[q[0], q[1]], [q[3], q[2]]], col, bone)
    n = 32; t = np.arange(n) * 2 * np.pi / n; rib = np.cos(t * 4) ** 2; rings = []
    for u in np.linspace(.02, 1, 7): rings.append([[u * .54 * (1 - .045 * (1 - r) * u) * np.cos(a), u * .54 * (1 - .045 * (1 - r) * u) * np.sin(a), .80 - .20 * u ** 2.1 - .018 * (1 - r) * u] for a, r in zip(t, rib)])
    grid(rings, (1, 1, 1, 1.), "umbrella", True); grid(np.array(rings)[::-1] - [0, 0, .004], (.72, .72, .72, 1.), "umbrella", True); tube([.006, .006], [-.02, .80], (.35, .35, .36, 0.), "umbrella", 6); tube([.004, .012, .013, .010], [-.10, -.09, 0., .035], (.05, .05, .05, 0.), "umbrella"); tube([.006, .002], [.80, .86], (.3, .3, .3, 0.), "umbrella", 6)
    box(.074, .008, .152, (.03, .03, .035, 0.), "phone"); g = np.array([[[-.034, .0044, -.071], [.034, .0044, -.071]], [[-.034, .0044, .071], [.034, .0044, .071]]]); grid(g[:, ::-1], (.02, .02, .025, .5), "phone")
    tube([.0285, .037, .037], [-.05, .045, .046], (.86, .85, .82, 0.), "cup", 12); tube([.0305, .0365], [-.022, .022], (.42, .30, .20, 0.), "cup", 12); tube([.039, .039, .034, .002], [.045, .053, .058, .058], (.93, .93, .92, 0.), "cup", 12)
    P, N, K, J, T = (np.concatenate(x) for x in (P, N, K, J, T)); return P, N, K, J, T


def bags():
    """Backpack and shoulder bag on a body of 1.78 m, y measured from the back (backpack) or from the middle (bag); the shader moves them to each body's own back and height. Colour a .7: cloth in the colour of the owner."""
    out = []
    for kind in (0, 1):
        P, N, K, J, T = [], [], [], [], []; bone = M.IX["Spine2" if kind == 0 else "Spine1"]
        def grid(p, col, ring):
            p = np.asarray(p, float); a, b = p.shape[:2]; base = sum(len(x) for x in P); du = np.roll(p, -1, 1) - np.roll(p, 1, 1) if ring else np.gradient(p, axis=1); n = M.unit(np.cross(du, np.gradient(p, axis=0)) + 1e-12); P.append(p.reshape(-1, 3)); N.append(n.reshape(-1, 3)); K.append(np.tile(col, (a * b, 1)).astype(float)); J.append(np.full(a * b, bone)); w = b if ring else b - 1
            q = np.array([[i * b + j, i * b + (j + 1) % b, (i + 1) * b + (j + 1) % b, (i + 1) * b + j] for i in range(a - 1) for j in range(w)]) + base; T.append(np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]))
        def sack(c, size, col, sq=4., rows=11, cols=16, taper=0., e=.62):
            """A soft box: rounded square rings, fuller in the middle."""
            r = []
            for v in np.linspace(-1, 1, rows):
                f = (1 - abs(v) ** 5) ** .38 * (1 - taper * (v + 1) / 2); t = np.arange(cols) * 2 * np.pi / cols; x = np.sign(np.cos(t)) * abs(np.cos(t)) ** (2 / sq); y = np.sign(np.sin(t)) * abs(np.sin(t)) ** (2 / sq); r.append(np.stack([c[0] + x * size[0] / 2 * f, c[1] + y * size[1] / 2 * f, np.full(cols, c[2] + v * size[2] / 2)], 1))
            grid(r, col, True)
        def strap(path, w, across, col):
            q = np.asarray(path, float); a = np.asarray(across, float) * w / 2; grid(np.stack([q - a, q + a], 1), col, False)
        cloth = (1, 1, 1, .7); dark = (.03, .03, .035, 0.)
        if kind == 0:
            sack((0, -.075, 1.235), (.29, .17, .45), cloth, taper=.14); sack((0, -.165, 1.14), (.22, .055, .21), (.82, .82, .82, .7), rows=7)
            for s in (-1, 1): strap([(s * .075, -.03, 1.45), (s * .085, .05, 1.505), (s * .092, .13, 1.50), (s * .096, .205, 1.42), (s * .100, .245, 1.30), (s * .125, .215, 1.17), (s * .155, .10, 1.09), (s * .13, -.02, 1.07)], .045, (1, 0, 0), dark)
        else:
            sack((.225, -.05, .90), (.095, .36, .27), cloth, sq=3.2, taper=-.12)
            for y in (-.13, .03): strap([(.205, y, 1.02), (.200, y * .9 - .005, 1.15), (.175, y * .75 - .01, 1.32), (.148, y * .6 - .015, 1.455), (.115, y * .5 - .02, 1.49)], .024, (0, 1, 0), (.75, .75, .75, .7))
        out.append([np.concatenate(x) for x in (P, N, K, J, T)])
    return out


def table(m):
    w = np.rint(m["w"] * 255).astype(int); w[:, 0] += 255 - w.sum(1); return dict(p=(m["p"] @ C.T).astype(np.float32), n=(m["n"] @ C.T).astype(np.float32), uv=m["uv"].astype(np.float32), j=m["j"].astype(np.uint8), w=np.clip(w, 0, 255).astype(np.uint8), ao=np.rint(m["ao"] * 255).astype(np.uint8), leg=m["leg"].astype(np.uint8))


def pack(n, m, arrays, tris):
    full = m; shut = FACE.shut(m) if n in CAST else m                     # the reduced heads are one skin with the eyes painted on
    for l in range(4):
        m = full if l == 0 else shut; G = table(m); parts = level(m, l, n); tris.append(int(sum(len(x) for x in parts)))
        if n in CAST and l: bad = FACE.check(m, parts[0]); assert bad[:2] == (0, 0), f"{n} level {l}: {bad[0]} open edges, {bad[1]} turned triangles in the face"
        for h, I in enumerate(parts):
            if l < 2:
                u, J = np.unique(I.ravel(), return_inverse=True)
                for k, v in G.items(): arrays[f"l{l}{'h' if h else ''}_{k}"] = v[u]
                arrays[f"l{l}{'h' if h else ''}_i"] = J.reshape(-1, 3)[:, ::-1].astype(np.int32)
            else:                                                        # two pixels a corner: place + bones and weight in one whole number; sheet place + normal folded to two numbers
                v = I[:, ::-1].ravel(); o = np.argsort(-m["w"][v], 1)[:, :2]; b = np.take_along_axis(m["j"][v], o, 1); g = np.take_along_axis(m["w"][v], o, 1); g = np.rint(g[:, 0] / np.maximum(g.sum(1), 1e-6) * 255).astype(int); d = G["n"][v]; f = d[:, :2] / np.maximum(np.abs(d).sum(1, keepdims=True), 1e-6); f = np.where(d[:, 2:] < 0, (1 - np.abs(f[:, ::-1])) * np.where(f >= 0, 1, -1), f)
                arrays[f"l{l}_far"] = np.concatenate([G["p"][v], (G["leg"][v][:, None].astype(int) * 2 ** 23 + b[:, :1] * 2 ** 18 + b[:, 1:] * 2 ** 13 + g[:, None] // 2 * 2 ** 6 + G["ao"][v][:, None] // 4).astype(np.float32), G["uv"][v], f.astype(np.float32)], 1).astype(np.float32)


def dog(n):
    t = time.time(); P, m = K9.model(load(n)); m["ao"] = shade(m); H = float(m["p"][:, 2].max()); clips, rows, at = {}, [], 0; arrays, tris = {}, []
    for k, (A, more) in K9.clips(n, P, m).items():
        G = np.zeros((len(A) + 1, len(M.BONES), 3, 4)); A = np.concatenate([A, A[:1]]); G[:, :A.shape[1], :, :3] = C @ A[..., :3] @ C.T; G[:, :A.shape[1], :, 3] = A[..., 3] @ C.T; clips[k] = dict(row=at, frames=len(A) - 1, **more); at += len(A); rows.append(G)
    A = np.concatenate(rows); arrays["pose"] = A.reshape(len(A), -1, 4).astype(np.float16); pack(n, m, arrays, tris); import glob; from PIL import Image
    d = Image.open(glob.glob(os.path.join(F, "coat", n + ".png"))[0]).convert("RGB").resize((SHEET[0],) * 2, Image.LANCZOS); c = Image.new("RGB", SHEET); c.paste(d, (0, 0)); os.makedirs(os.path.join(F, "sheet"), exist_ok=True); c.save(os.path.join(F, "sheet", n + "_c.png"), compress_level=1); Image.new("RGBA", (SHEET[0] // 2, SHEET[1] // 2), (128, 128, 36, 0)).save(os.path.join(F, "sheet", n + "_n.png"))
    feet = [C @ (P[f"{d} Toe0"] * [1, 1, 0]) for d in M.SIDE]; info = dict(name=n, kind="dog", tags="k", height=H, female=False, tris=tris, rows=len(A), clips=clips, top_mean=.2, skin=[.5, .4, .3], legs_mean=.2, tops=[None] * COLOURS, trousers=[None] * COLOURS, cuts=[[0, 0, 0, 0]] * COLOURS, elbow=9., wrist=9., ankle=[0., 0.], back=0., neck=[float(x) for x in C @ (P["Neck1"] + [0, .02, .04 * H])], paws=[K9.IX["L Toe0"], K9.IX["R Toe0"]], feet=[[float(x) for x in f] for f in feet], hair=False)
    return n, arrays, info, [], time.time() - t


def person(n):
    if n in K9.DOGS: return dog(n)
    t = time.time(); B, m = model(n); H = float(m["p"][:, 2].max()); m["ao"] = shade(m); med, skin, legs = paint(n, m, H); q = Person(n, B, m, H); tags = CAST[n].split()[0]; q.all(tags); A = np.concatenate(q.rows); arrays = {"pose": A.reshape(len(A), -1, 4).astype(np.float16)}; tris = []
    pack(n, m, arrays, tris)
    r = np.random.default_rng(sum(map(ord, n)) + 7); T, D, X = [], [], []; dark = lum(np.array(skin) ** 2.2); child = "c" in tags; warm = "s" in tags or child
    for c in range(COLOURS):                                             # sixteen outfits: top, trousers, cut, skin, hair
        o = TOPS[c] if can(n, "T") else None; o = None if o is not None and lum(np.array(o)) > .35 and med < .05 else o; T.append(o)      # what is black by its own weave cannot be made white
        l = LEGS[r.integers(len(LEGS))] if can(n, "L") and c % 4 else None; D.append(None if l is None or lum(np.array(l) ** 2.2) > 6 * legs else l)
        hem = float(r.uniform(.270, .335) if q.g == "m" else r.uniform(.29, .40)) if can(n, "L") and warm and r.random() < (.62 if q.g == "m" else .5) else 0.; hem = 0. if n == "Sports_Female_02" else hem;      # her pockets sit on the shins
        short = can(n, "S") and warm and r.random() < .75
        tone = int(r.choice(5, p=[.34, .26, .18, .12, .10])) if dark > .16 else int(r.choice([0, 5], p=[.6, .4])); hair = int(r.choice(5, p=[.28, .27, .30, .11, .04] if not m["hair"].any() else [.30, .28, .31, .11, 0.])) if tone in (0, 5) else int(r.choice([1, 2], p=[.35, .65])); X.append([hem, float(short), tone, hair if can(n, "H") else 0])
    px = lambda b: abs(float(B["P"][b][0])) / H; back = m["p"][(m["p"][:, 2] > .70 * H) & (m["p"][:, 2] < .78 * H) & (np.abs(m["p"][:, 0]) < .05), 1].min()
    info = dict(name=n, kind="child" if "c" in tags else "adult", tags=tags, height=H, female=q.g == "f", tris=tris, rows=len(A), clips=q.clips, top_mean=med, skin=skin, legs_mean=legs, tops=T, trousers=D, cuts=X, elbow=px("L Forearm"), wrist=px("L Hand"), ankle=[abs(float(B["P"]["L Foot"][0])), -float(B["P"]["L Foot"][1])], back=float(back), feet=[[float(x) for x in C @ ((lambda a, b: (a + b) / 2)(*[B["P"][f"{d} {k}"] + B["R"][f"{d} {k}"] @ q.sole[d][z] for k, z in (("Foot", 0), ("Toe0", 2))]))] for d in M.SIDE], hair=bool(m["hair"].any())); return n, arrays, info, sorted(q.slip, key=lambda x: -x[1])[:2], time.time() - t


if __name__ == "__main__":
    only = next((a[7:].split(",") for a in sys.argv if a.startswith("--only=")), None); names = [n for n in [*CAST, *K9.DOGS] if not only or n in only]; t = time.time(); arrays, bodies = {}, []
    with ProcessPoolExecutor(int(os.environ.get("P992_JOBS", 2))) as ex:
        for n, a, info, slip, dt in ex.map(person, names):
            i = len(bodies); arrays.update({f"b{i}_{k}": v for k, v in a.items()}); bodies.append(info); print(f"{n}: {info['tris']} triangles, {info['rows']} rows, legs too short by {[(k, round(x * 1000)) for k, x in slip]} mm, {dt:.0f} s", flush=True)
    P, N, K, J, I = things(); arrays.update(thing_p=(P @ C.T).astype(np.float32), thing_n=(N @ C.T).astype(np.float32), thing_c=np.rint(np.clip(K, 0, 1) * 255).astype(np.uint8), thing_j=J.astype(np.uint8), thing_i=I[:, ::-1].astype(np.int32))
    for k, (P, N, K, J, I) in enumerate(bags()): arrays.update({f"bag{k}_p": (P @ C.T).astype(np.float32), f"bag{k}_n": (N @ C.T).astype(np.float32), f"bag{k}_c": np.rint(np.clip(K, 0, 1) * 255).astype(np.uint8), f"bag{k}_j": J.astype(np.uint8), f"bag{k}_i": I[:, ::-1].astype(np.int32)})
    out = os.path.join(OUT, "people_folk.p9ca"); store.save(out, dict(bones=len(M.BONES), feet=[M.IX["L Foot"], M.IX["R Foot"]], colours=COLOURS, bodies=bodies), arrays); print("FOLK", len(bodies), "people,", round(os.path.getsize(out) / 1e6, 1), "MB,", round(time.time() - t), "s")
