"""Seated people for cabins and two-wheelers: World/people figures bent into a riding or driving pose (traffic2). numpy only."""
import functools
import numpy as np
import people_body as pb
import people_core as K
import people_motion as pm
from traffic_geo import Mesh, blob, fix_out, unit, sdf, rounded

BUILD = {}


def _rest(seed, lod, season):
    v = pb.variant(seed, season, "adult")
    if v["bottom"] != "trousers":
        v["bottom"] = "trousers"
    if v["outer"] == "longcoat":
        v["outer"] = "jacket"
    v["bag"], v["hat"], v["scarf"] = "none", "none", False
    if v["hair"] in ("long", "pony"):
        v["hair"] = "bob"
    k = (v["shape"], season, lod)
    if k not in BUILD:
        BUILD[k] = pb.build(v, lod)
    return v, BUILD[k]


def pose(v, hip, hands, feet, lean, head_pitch=0., knees=(.0, .3, 1.), foot_pitch=0.):
    """Joint positions and rotations. lean > 0 leans forward. hands and feet: targets [right, left]."""
    S = pm.skeleton(v); one = lambda R: np.asarray(R, float).reshape(3, 3); J, R = {}, {}
    hip = np.asarray(hip, float); PR = one(pm.rx(-lean * .6)); CR = one(pm.rx(-lean)); J["pelvis"], R["pelvis"] = hip, PR
    J["spine"] = hip + PR @ (S["spine"] - S["pelvis"]); R["spine"] = one(pm.rx(-lean * .8))
    J["chest"] = J["spine"] + R["spine"] @ (S["chest"] - S["spine"]); R["chest"] = CR
    J["neck"] = J["chest"] + CR @ (S["neck"] - S["chest"]); R["neck"] = one(pm.rx(-lean * .5 - head_pitch * .4)); R["head"] = one(pm.rx(-head_pitch))
    J["head"] = J["neck"] + R["neck"] @ (S["head"] - S["neck"])
    l1, l2 = S["thigh_R"][2] - S["shin_R"][2], S["shin_R"][2] - S["foot_R"][2]
    for i, (n, s) in enumerate(pm.SIDES if pm.SIDES[0][0] == "R" else pm.SIDES[::-1]):
        A = hip + PR @ (S[f"thigh_{n}"] - S["pelvis"]); T = np.asarray(feet[i], float); pole = unit(np.array([s * knees[0], knees[1], knees[2]]))
        k, e, _ = pm.two_bone(A[None], T[None], l1, l2, pole[None]); k, e = k[0], e[0]; h = np.cross(pole, K.unit(e - A)); h = h * np.sign(h[0] + 1e-9)
        J.update({f"thigh_{n}": A, f"shin_{n}": k, f"foot_{n}": e}); R[f"thigh_{n}"] = pm.limb_R((k - A)[None], h[None])[0]; R[f"shin_{n}"] = pm.limb_R((e - k)[None], h[None])[0]
        F = one(pm.rx(foot_pitch)); R[f"foot_{n}"] = R[f"toe_{n}"] = F; J[f"toe_{n}"] = e + F @ (S[f"toe_{n}"] - S[f"foot_{n}"])
        a = J["chest"] + CR @ (S[f"uarm_{n}"] - S["chest"]); H = v["height"]; T = np.asarray(hands[i], float)
        k, w, _ = pm.two_bone(a[None], T[None], .172 * H, .148 * H, unit(np.array([[s * .75, -.25, -.65]]))); k, w = k[0], w[0]
        h = np.cross(w - k, k - a); h = unit(h) * np.sign(h[0] + 1e-9); R0 = pm.limb_R((S[f"farm_{n}"] - S[f"uarm_{n}"])[None], np.array([[1., 0, 0]]))[0]
        for b, d in ((f"uarm_{n}", k - a), (f"farm_{n}", w - k)):
            R[b] = pm.limb_R(d[None], h[None])[0] @ R0.T
        R[f"hand_{n}"] = R[f"farm_{n}"]; J.update({f"uarm_{n}": a, f"farm_{n}": k, f"hand_{n}": w})
    J["prop"], R["prop"] = J["hand_R"], R["hand_R"]
    return J, R, S


def coarse(m, cell):
    """Merge points on a lattice: cheap figures for bus rows and distance."""
    key = np.floor(m.V / cell).astype(int); _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.reshape(-1); n = inv.max() + 1; c = np.bincount(inv, minlength=n)[:, None]
    V, N = (np.stack([np.bincount(inv, q[:, i], n) for i in range(3)], 1) / c for q in (m.V, m.N)); F = inv[m.F]; k = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
    return Mesh(V, unit(N), F[k], m.M[k])


def seated(seed, hip, hands, feet, lean=0., lod=2, cloth=None, helmet=None, head_pitch=0., season="autumn", foot_pitch=0., knees=(.0, .3, 1.), gloves=False, reach=False):
    """A person as a traffic Mesh. helmet: None, 'open' or 'full'."""
    cell = {3: .036, 4: .05}.get(lod); lod = min(lod, 2)      # 3 and 4: thinned figures
    v, M = _rest(int(seed), lod, season); J, R, S = pose(v, hip, hands, feet, lean, head_pitch, knees, foot_pitch)
    while reach and lean < .85 and np.linalg.norm(J["hand_R"] - np.asarray(hands[0])) > .012:       # bend forward until the hands meet the grips
        lean += .03; J, R, S = pose(v, hip, hands, feet, lean, head_pitch, knees, foot_pitch)
    V = pb.deform(M, R, J, S); Q = np.asarray(M["f"]); mat = np.asarray([M["mats"][i] for i in np.asarray(M["mat"])], object)
    fn = np.cross(V[Q[:, 2]] - V[Q[:, 0]], V[Q[:, 3]] - V[Q[:, 1]]); N = np.zeros_like(V)
    for i in range(4):
        np.add.at(N, Q[:, i], fn)
    top = cloth or ("Cloth", "Cloth2", "ClothDark", "Cloth3")[seed % 4]
    names = dict(Skin="Skin", Eye="Skin", Hair="Hair", Bottom="ClothDark", Shoe="Rubber", Outer=top, Top="Cloth2" if top != "Cloth2" else "Cloth", Knit="Cloth2", Accent="Dash", Accent2="Dash")
    keep = np.ones(len(Q), bool)
    if helmet:
        keep &= mat != "Hair"
    mm = np.array([names.get(q, "ClothDark") for q in mat], object)
    if gloves:
        ax = (np.asarray(M["ww"]) * np.isin(M["wi"], [pb.BONES.index("hand_R"), pb.BONES.index("hand_L")])).sum(1) > .5; mm[ax[Q].all(1)] = "Rubber"
    m = Mesh(V, unit(N), np.vstack([Q[keep][:, [0, 1, 2]], Q[keep][:, [0, 2, 3]]]), np.r_[mm[keep], mm[keep]]); m = fix_out(m)
    if helmet:
        n = (30, 44) if lod < 2 else (12, 18); H = v["height"]; c = J["head"] + R["head"] @ np.array([0, .012, .062 * H])
        h = blob((0, 0, 0), (.128, .150, .142), "Helmet", 2.15, n)
        if helmet == "full":
            h.V[:, 2] -= .055 * np.exp(-((h.V[:, 2] + .10) / .05) ** 2); h.V[:, 1] += .030 * np.exp(-((h.V[:, 2] + .11) / .05) ** 2) * (h.V[:, 1] > 0)
            f = lambda P: np.where(P[:, 1] < 0, .3, sdf(rounded([(-.112, -.052), (.112, -.052), (.120, .046), (-.120, .046)], .03), P[:, [0, 2]]))
            k = h.cut(f); h.M[k] = "GlassDark"; h.recess(k, lambda V, N: -N * .003, "Rubber")
        else:
            f = lambda P: np.maximum(np.maximum(.035 - P[:, 1], P[:, 2] - .040), -.3 - P[:, 2]); h.drop(h.cut(f)); h.drop(h.cut(lambda P: P[:, 2] + .085))
            i = h.copy(); i.V *= .93; i.N *= -1; i.F = i.F[:, ::-1]; i.M[:] = "Dash"; h.add(i)
        m.add(h.moved(c, R["head"]))
    return coarse(m, cell) if cell else m
