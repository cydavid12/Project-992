"""Dogs of the avatar library (mesh and coat MIT, no motion comes with them): a trot and a stand made here, paws pinned to the ground by two-bone legs. Packed like a person, so that shader, buffers and draw calls are the people's own."""
import os
import numpy as np
import folk_move as M
LEG = ("Clavicle", "UpperArm", "Forearm", "Hand", "Finger0", "Thigh", "Calf", "Foot", "Toe0"); BONES = ["Pelvis", "Spine", "Spine1", "Spine2", "Neck", "Neck1", "Neck2", "Head", "Tail", "Tail1", "Tail2"] + [f"{s} {b}" for s in M.SIDE for b in LEG]; IX = {b: i for i, b in enumerate(BONES)}
# name: metres of one full stride at a walker's pace, share of it that a paw is down, phase of the paws (left hind, left fore, right hind, right fore), tail wags per stride
DOGS = {"Dog_Beagle_01": (.74, .52, (0, .46, .5, .96), 1), "Dog_GermanShepard_01": (1.06, .60, (0, .26, .5, .76), 1)}


def rot(axis, a):
    x, y, z = M.unit(np.asarray(axis, float)); K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]]); a = np.atleast_1d(a)[:, None, None]; return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * (K @ K)


def model(z):
    names = [str(b).split(" ", 1)[1] for b in z["bones"]]; P = {b: M.TURN @ z["rest"][names.index(b)][:3, 3] for b in BONES}; W = np.zeros((len(z["co"]), len(BONES)))
    for i, b in enumerate(names): W[:, IX.get(b, IX["Head"] if b[:4] in ("Ear ", "EarR", "Xtra") else IX["Tail2"] if b == "Tail3" else IX["Head"])] += z["w"][:, i]
    lv, tri = z["lv"], z["tri"]; uv = z["uv"].copy(); uv[:, 1] = 1 - uv[:, 1]; uv *= [1, 2 / 3]; key = np.concatenate([lv[:, None], np.round(uv * 8192), np.round(z["no"] * 60)], 1); _, u, J = np.unique(key, axis=0, return_index=True, return_inverse=True)
    w = W[lv[u]]; o = np.argsort(-w, 1)[:, :4]; ww = np.take_along_axis(w, o, 1); ww /= np.maximum(ww.sum(1, keepdims=True), 1e-9); I = J.ravel()[tri]
    return P, dict(leg=np.zeros(len(u), bool), p=(z["co"] @ M.TURN.T)[lv[u]], n=z["no"][u] @ M.TURN.T, uv=uv[u], j=o, w=ww, i=I, hair=np.zeros(len(I), bool))


def pose(P, m, n, lift, bob, pitch, look, wag, travel, duty, phase):
    """Matrices per frame and bone. travel: metres per frame that the ground runs back (0: stands)."""
    A = np.zeros((n, len(BONES), 3, 4)); t = np.arange(n) / n; H = P["Spine2"][2]; hip = P["Pelvis"]; I = np.tile(np.eye(3), (n, 1, 1)); up = np.array([0, 0, 1.])
    root = rot([1, 0, 0], pitch); sway = rot(up, .035 * np.sin(2 * np.pi * t) * (travel > 0)); mid = (P["Pelvis"] + P["Spine2"]) / 2; go = lambda R, q: M.app(R, np.asarray(q) - mid) + mid + up * bob[:, None]
    def put(b, R, at): A[:, IX[b], :, :3] = R; A[:, IX[b], :, 3] = at - M.app(R, P[b])
    B = {"Pelvis": root @ sway, "Spine": root @ sway, "Spine1": root, "Spine2": root @ np.swapaxes(sway, 1, 2)}
    at = {b: go(root, P[b]) for b in B}
    for b in B: put(b, B[b], at[b])
    R, last, q = B["Spine2"], "Spine2", at["Spine2"]
    for k, b in enumerate(("Neck", "Neck1", "Neck2", "Head")):
        q = q + M.app(R, P[b] - P[last]); R = rot([1, 0, 0], look[:, 0] * .3) @ rot(up, look[:, 1] * .3) @ R if k < 3 else rot(up, look[:, 1] * .3) @ R; put(b, R, q); last = b
    R, last, q = B["Pelvis"], "Pelvis", at["Pelvis"]
    for b in ("Tail", "Tail1", "Tail2"): q = q + M.app(R, P[b] - P[last]); R = rot([0, 1, 0], wag * .4) @ rot(up, wag * .5) @ R; put(b, R, q); last = b
    for i, s in enumerate(M.SIDE):
        for fore in (False, True):
            top, a, b, c, paw = ("Spine2", "UpperArm", "Forearm", "Hand", "Finger0") if fore else ("Pelvis", "Thigh", "Calf", "Foot", "Toe0"); a, b, c, paw = (f"{s} {x}" for x in (a, b, c, paw)); u = (t + phase[i * 2 + fore]) % 1; S = travel * n; down = u < duty; k = np.where(down, 0, (u - duty) / (1 - duty)); e = k * k * (3 - 2 * k)
            y = np.where(down, S * (duty / 2 - u), S * (-duty / 2 + duty * e)) if travel else np.zeros(n); z = np.where(down, 0, np.sin(np.pi * np.minimum(k * 1.02, 1)) * lift) if travel else np.zeros(n)
            fold = np.where(down, np.clip((u - duty * .72) / (duty * .28), 0, 1) * -.5, -.5 * (1 - e) - 1.05 * np.sin(np.pi * k) * (1 if fore else .62)) if travel else np.zeros(n); F = rot([1, 0, 0], fold if fore else fold)      # the paw rolls off, folds in the air, comes down flat
            foot = P[paw] + np.stack([0 * y, y, z], 1); toe = np.array([0, .035 * H / .34, -P[paw][2]]); foot = foot + toe - M.app(F, toe[None].repeat(n, 0)); C = foot + M.app(F, (P[c] - P[paw])[None].repeat(n, 0)); root_ = at[top] + M.app(B[top], P[a] - P[top])
            if fore: root_ = root_ + np.stack([0 * y, y * .16, 0 * y], 1)
            l1, l2 = np.linalg.norm(P[b] - P[a]), np.linalg.norm(P[c] - P[b]); knee = (P[b] - (P[a] + P[c]) / 2)[None].repeat(n, 0); K, E = M.reach(root_, C, l1, l2, knee); Ra = M.swing(I.copy(), (P[b] - P[a])[None].repeat(n, 0), K - root_); Rb = M.swing(I.copy(), (P[c] - P[b])[None].repeat(n, 0), E - K)
            put(a, Ra, root_); put(b, Rb, K); put(c, F, E); put(paw, np.where(down[:, None, None], np.eye(3), F), E + M.app(F, P[paw] - P[c]))
            if fore: put(f"{s} Clavicle", B[top], at[top] + M.app(B[top], P[f"{s} Clavicle"] - P[top]))
    return A


def clips(name, P, m):
    stride, duty, phase, wags = DOGS[name]; n = 28; t = np.arange(n) / n; w = 2 * np.pi * t; r = np.random.default_rng(len(name)); H = P["Spine2"][2]; drop = -.022 * H / .34; z = np.zeros
    walk = pose(P, m, n, .055 * H / .34, drop + .010 * np.cos(2 * w), .016 * np.sin(2 * w + .8), np.stack([.10 + .05 * np.cos(2 * w), .10 * np.sin(w)], 1), .28 * np.sin(2 * w), stride / n, duty, phase)
    k = 64; q = np.arange(k) / k * 2 * np.pi; turn = .8 * np.sin(q) + .35 * np.sin(3 * q + 1); stand = pose(P, m, k, 0, drop * .4 + .002 * np.sin(8 * q), z(k), np.stack([-.12 + .25 * np.sin(q + 2), turn], 1), .5 * np.sin(12 * q), 0., duty, phase)
    return {"walk_walk": (walk, dict(stride=stride, speed=1.3)), "wait": (stand, dict(fps=8))}
