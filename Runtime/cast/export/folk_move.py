"""Recorded motion on the bodies of the avatar library (numpy). Rotations are taken over bone by bone; lengths are each body's own; then every foot is pinned to the ground while it carries weight, and the leg is solved again. So nobody slides."""
import numpy as np
SIDE = ("L", "R")
CHAIN = ["Pelvis", "Spine", "Spine1", "Spine2", "Neck", "Head"] + [f"{s} {b}" for s in SIDE for b in ("Clavicle", "UpperArm", "Forearm", "Hand", "Finger2", "Finger21", "Finger0", "Thigh", "Calf", "Foot", "Toe0")]
BONES = CHAIN + ["umbrella", "phone", "cup"]; IX = {b: i for i, b in enumerate(BONES)}
PARENT = {b: "Neck" if b.endswith("Clavicle") else "Pelvis" if b.endswith("Thigh") else None for b in CHAIN}
for _a, _b in zip(CHAIN[1:6], CHAIN[:5]): PARENT[_a] = _b
for _s in SIDE:
    for _a, _b in (("UpperArm", "Clavicle"), ("Forearm", "UpperArm"), ("Hand", "Forearm"), ("Finger2", "Hand"), ("Finger21", "Finger2"), ("Finger0", "Hand"), ("Calf", "Thigh"), ("Foot", "Calf"), ("Toe0", "Foot")): PARENT[f"{_s} {_a}"] = f"{_s} {_b}"
TURN = np.diag([-1., -1., 1.])                                         # library looks along -y, everything of ours along +y
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
T = lambda R: np.swapaxes(R, -1, -2)
app = lambda R, v: np.einsum("...ij,...j->...i", R, v)


def ortho(M):
    x = unit(M[..., :, 0]); y = M[..., :, 1]; y = unit(y - x * np.sum(x * y, -1, keepdims=True)); return np.stack([x, y, np.cross(x, y) * np.sign(np.linalg.det(M[..., :3, :3]))[..., None]], -1)


def body(z):
    """Rest rotation and place of each bone that we keep, from a file of folk_read.py."""
    n = [str(b) for b in z["bones"]]; R, P = {}, {}
    for b in CHAIN:
        m = z["rest"][n.index("Bip01 " + b)]; R[b] = TURN @ ortho(m[:3, :3]); P[b] = TURN @ m[:3, 3]
    return dict(R=R, P=P, off={b: R[p].T @ (P[b] - P[p]) for b, p in PARENT.items() if p})


def motion(z):
    n = [str(b) for b in z["bones"]]; F = z["frames"].astype(np.float64); R = {b: TURN @ ortho(F[:, n.index("Bip01 " + b), :3, :3]) for b in CHAIN}; P = {b: F[:, n.index("Bip01 " + b), :3, 3] @ TURN.T for b in CHAIN}
    return dict(R=R, P=P, fps=float(z["fps"]))


def leg(B): return np.linalg.norm(B["P"]["L Calf"] - B["P"]["L Thigh"]) + np.linalg.norm(B["P"]["L Foot"] - B["P"]["L Calf"])
def legm(m): return np.linalg.norm(m["P"]["L Calf"][0] - m["P"]["L Thigh"][0]) + np.linalg.norm(m["P"]["L Foot"][0] - m["P"]["L Calf"][0])


def fk(B, R, pelvis):
    P = {"Pelvis": pelvis}
    for b in CHAIN[1:]:
        p = PARENT[b]; P[b] = P[p] + app(R[p], B["off"][b])
    return P


def smooth(x, k, loop):
    if k < 1: return x
    w = np.hanning(2 * k + 3)[1:-1]; w /= w.sum(); y = np.concatenate([x[-k:], x, x[:k]]) if loop else np.pad(x, [(k, k)] + [(0, 0)] * (x.ndim - 1), mode="edge")
    return np.apply_along_axis(lambda c: np.convolve(c, w, "valid"), 0, y)


def reach(a, target, l1, l2, knee_dir):
    """Two bones from a to target: knee and end; the knee keeps to the side it was on."""
    d = target - a; n = np.linalg.norm(d, axis=1, keepdims=True); far = l1 + l2; m = np.minimum(n, far * .9995); u = d / np.maximum(n, 1e-9); x = (l1 * l1 - l2 * l2 + m * m) / (2 * m); h = np.sqrt(np.maximum(l1 * l1 - x * x, 0)); k = unit(knee_dir - u * np.sum(knee_dir * u, 1, keepdims=True)); return a + u * x + k * h, a + u * m


def swing(R, old, new):
    """R turned by the shortest turn that takes direction old to new."""
    a, b = unit(old), unit(new); v = np.cross(a, b); c = np.sum(a * b, 1)[:, None, None]; K = np.zeros((len(a), 3, 3)); K[:, 0, 1] = -v[:, 2]; K[:, 0, 2] = v[:, 1]; K[:, 1, 0] = v[:, 2]; K[:, 1, 2] = -v[:, 0]; K[:, 2, 0] = -v[:, 1]; K[:, 2, 1] = v[:, 0]
    return (np.eye(3) + K + K @ K / (1 + c)) @ R


def ground(B, R, P, travel, sole, loop=True, lift=.0):
    """Pins the feet. travel: metres per frame along +y that the ground runs back under a gait (0: standing). sole: heel and ball under each foot, in the frames of foot and toe."""
    n = len(P["Pelvis"]); go = np.zeros((n, 3)); go[:, 1] = np.arange(n) * travel; info = {}
    for s in SIDE:
        pts = np.stack([P[f"{s} Foot"] + app(R[f"{s} Foot"], sole[s][0]), P[f"{s} Toe0"] + app(R[f"{s} Toe0"], sole[s][1]), P[f"{s} Toe0"] + app(R[f"{s} Toe0"], sole[s][2])], 1)      # heel, ball, tip
        w = pts + go[:, None]; low = np.min(pts[:, :, 2], 1); step = travel * n if loop else 0.
        nx = np.roll(w, -1, 0); v = nx - w
        if loop: v[-1, :, 1] += step
        else: v[-1] = v[-2]
        W = np.exp(-(pts[:, :, 2] - low[:, None]) / .012); W /= W.sum(1, keepdims=True); vc = np.sum(v * W[:, :, None], 1); sp = np.linalg.norm(vc[:, :2], axis=1); base = np.percentile(low, 12)
        if travel == 0.: on = np.ones(n, bool)
        else:
            on = (low < base + .05) & (sp < .62 * travel); on = smooth(on.astype(float)[:, None], 1, True)[:, 0] > .5
            if on.all() or not on.any(): on = low <= np.percentile(low, 60)
        d = np.zeros((n, 3)); idx = np.arange(n)
        if on.all():
            c = np.cumsum(np.vstack([np.zeros(3), -vc[:-1]]), 0); c -= c.mean(0); d[:, :2] = c[:, :2]
            if loop:                                                   # what is left over at the end is given back slowly
                e = d[-1] - vc[-1] * [1, 1, 0] - d[0]; d[:, :2] -= (e[None] * (idx / n)[:, None])[:, :2]
            d[:, 2] = -low
        else:
            st = np.where(on & ~np.roll(on, 1))[0]
            runs = []
            for a in st:
                k = 0
                while on[(a + k) % n] and k < n: k += 1
                i = (a + np.arange(k)) % n; c = np.cumsum(np.vstack([np.zeros(3), -vc[i[:-1]]]), 0); c -= c.mean(0); c[:, 2] = -low[i]; d[i] = c; runs.append((a, k))
            for j, (a, k) in enumerate(runs):
                b = runs[(j + 1) % len(runs)][0]; e = (a + k - 1) % n; gap = (b - e) % n
                for q in range(1, gap):
                    t = q / gap; t = t * t * (3 - 2 * t); i = (e + q) % n; d[i] = d[e] * (1 - t) + d[b] * t; d[i, 2] = max(d[i, 2], -low[i] + .004)
        hip, knee, ank = P[f"{s} Thigh"], P[f"{s} Calf"], P[f"{s} Foot"]; l1 = np.linalg.norm(B["off"][f"{s} Calf"]); l2 = np.linalg.norm(B["off"][f"{s} Foot"]); mid = hip + (ank - hip) * .5; kd = knee - mid + np.array([0, .02, 0]); K, E = reach(hip, ank + d, l1, l2, kd)
        info[s] = dict(on=on, miss=np.linalg.norm(E - ank - d, axis=1), slip=sp, d=d); info[s]["target"] = ank + d; info[s]["K"] = K; info[s]["E"] = E
    drop = np.zeros(n)
    for s in SIDE:                                                     # legs too short for the step: the hips come down a little
        drop = np.maximum(drop, np.where(info[s]["on"], np.minimum(info[s]["miss"], .06), 0) * 1.15)
    if drop.max() > 1e-4:
        dz = smooth(drop[:, None], max(1, n // 12), loop) * [0, 0, -1.]
        for b in P: P[b] = P[b] + dz
    for s in SIDE:
        hip, knee, ank = P[f"{s} Thigh"], P[f"{s} Calf"], P[f"{s} Foot"]; l1 = np.linalg.norm(B["off"][f"{s} Calf"]); l2 = np.linalg.norm(B["off"][f"{s} Foot"]); kd = knee - (hip + ank) * .5 + np.array([0, .02, 0]); K, E = reach(hip, info[s]["target"], l1, l2, kd); toe = P[f"{s} Toe0"] - ank
        R[f"{s} Thigh"] = swing(R[f"{s} Thigh"], knee - hip, K - hip); R[f"{s} Calf"] = swing(R[f"{s} Calf"], ank - knee, E - K); P[f"{s} Calf"] = K; P[f"{s} Foot"] = E; P[f"{s} Toe0"] = E + toe; info[s]["miss"] = np.linalg.norm(E - info[s]["target"], axis=1)
    return info


ARM = [f"{{}} {b}" for b in ("Clavicle", "UpperArm", "Forearm", "Hand", "Finger2", "Finger21", "Finger0")]


def overlay(R, src, sides, head=0., keep=.35):
    """The arms of another recording (held close to its mean pose) on this body: rotations relative to the chest."""
    n = len(R["Pelvis"]); m = len(src["R"]["Pelvis"]); i = np.round(np.linspace(0, m - 1, n)).astype(int) if m > 1 else np.zeros(n, int); C = src["R"]["Spine2"]
    names = [a.format(s) for s in sides for a in ARM] + (["Head", "Neck"] if head else [])
    for b in names:
        L = T(C) @ src["R"][b]; mean = ortho(L.mean(0)); L = ortho(mean * (1 - keep) + L[i] * keep) if keep else np.broadcast_to(mean, (n, 3, 3)); N = R["Spine2"] @ L
        R[b] = N if b[1] == " " else ortho(R[b] * (1 - head) + N * head)


def closed(R, P, m):
    """The last m frames run softly into the first: standing clips loop without a jump."""
    n = len(P["Pelvis"])
    for k in range(m):
        g = (k + 1) / (m + 1); g = g * g * (3 - 2 * g); i = n - m + k
        for b in R: R[b][i] = ortho(R[b][i] * (1 - g) + R[b][0] * g)
        for b in P: P[b][i] = P[b][i] * (1 - g) + P[b][0] * g
