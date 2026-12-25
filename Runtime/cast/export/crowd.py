#!/usr/bin/env python3
"""People of World/people*.py (numpy, no Blender) -> cache/runtime/cast/raw/people_<season>.p9ca: python3 crowd.py [summer autumn winter]
Per season: BODIES different people, each in four detail levels, skinned to 22 bones; one table of poses (bone matrices per frame) per person; 16 sets of colours each.
Everyone of one body is drawn in one call; the pose comes from the table in the vertex shader."""
import os, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..")); sys.path[:0] = [HERE, os.path.join(ROOT, "World"), os.path.join(ROOT, "Runtime", "vehicle", "export")]
import people_body as B, people_core as K, people_motion as M, people_props as X, people_wear as W  # noqa: E402
import store  # noqa: E402
import acts  # noqa: E402
OUT = os.path.join(ROOT, "cache", "runtime", "cast", "raw"); C = np.array([[1., 0, 0], [0, 0, 1], [0, -1, 0]])
BONES = list(M.BONES) + ["phone", "cup"]; COLOURS = 16
SLOTS = ["Skin", "Hair", "Top", "Bottom", "Outer", "Shoe", "Sole", "Knit", "Bag", "Eye", "Umbrella", "Metal", "Grip", "Accent", "Accent2", "Screen", "Paper"]
FIXED = dict(Eye=(.40, .38, .36), Metal=(.42, .42, .43), Grip=(.015, .015, .015), Accent=(.024, .022, .026), Accent2=(.020, .019, .021), Screen=(.02, .02, .025), Paper=(.62, .58, .50))
ROUGH = dict(Skin=.5, Hair=.58, Shoe=.45, Sole=.7, Bag=.58, Eye=.12, Umbrella=.45, Metal=.35, Grip=.6, Screen=.2)
TRIS = (9000, 3200, 900, 260); FPS = 8; LOOP = 15.; STEPS = 24
WALKS = ("walk", "phone", "coffee", "strap", "talk", "pockets"); IDLES = ("wait", "look", "phone", "chat", "coffee", "crossed", "pockets", "hips"); SITS = ("sit", "phone", "chat")
KINDS = dict(summer=["adult"] * 17 + ["senior"] * 2 + ["child"] * 2 + ["hiker"] * 3, autumn=["adult"] * 17 + ["senior"] * 2 + ["child"] * 2 + ["hiker"] * 3, winter=["adult"] * 18 + ["senior"] * 2 + ["child"] * 2 + ["hiker"] * 2)
CLEAR = dict(bag="none", hat="none")


def table(E, S, extra=True):
    """[frames, bones, 3, 4] in Godot axes: rest vertex -> posed vertex."""
    n = len(E["J"]["pelvis"]); out = np.zeros((n, len(BONES), 3, 4))
    for i, b in enumerate(BONES):
        if b not in E["J"]:
            continue                                                       # nothing in the hand: the thing shrinks to a point
        R = np.broadcast_to(E["R"][b], (n, 3, 3)); p = E["J"][b] - (M.app(R, np.broadcast_to(S[b], (n, 3))) if b in S and i < 19 else 0)
        out[:, i, :, :3] = C @ R @ C.T; out[:, i, :, 3] = p @ C.T
    return out


def calm(t, seed, period):
    return np.zeros(len(np.atleast_1d(t)))


def walk(v, pose):
    speed = float(np.random.default_rng([v["seed"], 9]).uniform(1.12, 1.48)) * (.8 if v["kind"] == "senior" else 1); keep = M.wander
    if pose != "talk":
        M.wander = calm
    a = M.make_actor(v, [(0, 0, 0), (0, 40, 0)], speed, pose=pose); T = a["stride"] / speed; k = 8; t = np.arange(k * T - .5, (k + 1) * T + .5, 1 / 120)
    E = M.evaluate(a, t); M.wander = keep; E["J"] = {b: p - E["root"] for b, p in E["J"].items()}; A = table(E, v["_skel"]); want = k * T + np.arange(STEPS + 1) / STEPS * T
    x = np.interp(want, t, np.arange(len(t))); i = np.minimum(x.astype(int), len(t) - 2); w = (x - i)[:, None, None, None]; A = A[i] * (1 - w) + A[i + 1] * w; A[-1] = A[0]
    return A, a["stride"], speed


def sit(E, v, pose):
    """The standing pose, sat down on a chair of 0.46 m: upper body lowered, legs and resting hands solved again."""
    S, H = v["_skel"], v["height"]; n = len(E["J"]["pelvis"]); J, R = dict(E["J"]), dict(E["R"]); up = [b for b in J if b[:5] not in ("thigh", "shin_", "foot_", "toe_R", "toe_L")]; drop = np.array([0, .02, .46 + .055 * H]) - J["pelvis"].mean(0) * [0, 1, 1]
    for b in up:
        J[b] = J[b] + drop
    l1, l2 = S["thigh_R"][2] - S["shin_R"][2], S["shin_R"][2] - S["foot_R"][2]; la, lf = .172 * H, .148 * H; r = np.random.default_rng([v["seed"], 5]); far = r.uniform(.20, .29); cross = r.random() < .3
    for name, s in M.SIDES:
        hip = J["pelvis"] + M.app(R["pelvis"], S[f"thigh_{name}"] - S["pelvis"]); T = np.tile([s * .058 * H * r.uniform(.8, 1.6), (far + r.uniform(-.03, .05)) * H, .047 * H], (n, 1)); FR = M.rz(np.full(n, -s * .16))
        pole = np.tile([s * .12, .6, .8], (n, 1)); knee, end, _ = M.two_bone(hip, T, l1, l2, pole); h = np.tile([1., 0, 0], (n, 1))
        J.update({f"thigh_{name}": hip, f"shin_{name}": knee, f"foot_{name}": end, f"toe_{name}": end + M.app(FR, S[f"toe_{name}"] - S[f"foot_{name}"])}); R.update({f"thigh_{name}": M.limb_R(knee - hip, h), f"shin_{name}": M.limb_R(end - knee, h), f"foot_{name}": FR, f"toe_{name}": FR})
        hold = s == v.get("hold", 1.)
        if pose == "phone" and hold or pose == "chat" and s == (1 if v["seed"] % 2 else -1):
            continue
        sh = J[f"uarm_{name}"]; W_ = np.tile([s * .072 * H, .20 * H, .46 + .125 * H], (n, 1)); el, wr, _ = M.two_bone(sh, W_, la, lf, np.tile([s * .6, -.5, -.7], (n, 1))); hg = K.unit(np.cross(wr - el, el - sh)); hg = hg * np.sign(hg[:, :1] + 1e-9); R0 = M.limb_R(S[f"farm_{name}"] - S[f"uarm_{name}"], np.array([1., 0, 0]))
        J.update({f"uarm_{name}": sh, f"farm_{name}": el, f"hand_{name}": wr}); R[f"uarm_{name}"] = M.limb_R(el - sh, hg) @ R0.T; R[f"farm_{name}"] = M.limb_R(wr - el, hg) @ R0.T; R[f"hand_{name}"] = R[f"farm_{name}"]
    J["prop"], R["prop"] = J["hand_R"], R["hand_R"]; return dict(J=J, R=R)


def still(v, pose, seat=False):
    M.LOOP = LOOP; a = M.idle_actor(v, (0, 0, 0), 0., pose="wait" if seat and pose == "sit" else pose); n = int(LOOP * FPS); t = np.arange(0, LOOP + 1., 1 / 30); E = M.evaluate(a, t)
    if seat:
        E = sit(E, v, pose)
    tt = np.arange(n + 1) / FPS; full = table(E, v["_skel"]); x = np.minimum(tt * 30, len(t) - 2); i = x.astype(int); w = (x - i)[:, None, None, None]; A = full[i] * (1 - w) + full[i + 1] * w
    m = 5; tail = full[(np.arange(m + 1) * 30 / FPS).astype(int)]                                                        # the loop closes softly
    for k in range(m + 1):
        g = k / m; g = g * g * (3 - 2 * g); A[n - m + k] = A[n - m + k] * (1 - g) + (A[0]) * g
    return A


def reduced(v, lod):
    """Position, normal, colour factor, slot, bones, weights, triangles, already reduced to TRIS[lod]."""
    from mesh import mo                                                    # rt/vehicle's: it repairs a wrong declaration of the package
    P = B.build(v, 0 if lod == 0 else 1 if lod == 1 else 2); parts = [(P["v"], P["f"], np.array([P["mats"][i] for i in P["mat"]], object), P["tint"], P["wi"], P["ww"])]
    def add(q, bone):
        n = len(q["v"]); wi = np.zeros((n, 4), np.uint8); wi[:, 0] = BONES.index(bone); ww = np.zeros((n, 4)); ww[:, 0] = 1; parts.append((q["v"], q["f"], np.array([q["mats"][i] for i in q["mat"]], object), np.ones((n, 3)), wi, ww))
    if lod < 2:
        add(X.phone(), "phone"); add(X.cup(), "cup")
    out = []
    for V, Q, m, tint, wi, ww in parts:
        for name in dict.fromkeys(m):
            s = SLOTS.index(name if name in SLOTS else "Paper"); q = Q[m == name]; I = np.vstack([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]); u, I = np.unique(I.ravel(), return_inverse=True); I = I.reshape(-1, 3); I = I[(I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2])]
            p = V[u].astype(np.float32); f = np.cross(p[I[:, 1]] - p[I[:, 0]], p[I[:, 2]] - p[I[:, 0]]); N = np.zeros_like(p)
            for k in range(3):
                np.add.at(N, I[:, k], f)
            out.append([p, (N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)).astype(np.float32), tint[u].astype(np.float32), np.full(len(u), s, np.uint8), wi[u].astype(np.uint8), ww[u].astype(np.float32), I.astype(np.uint32)])
    total = sum(len(o[6]) for o in out); share = TRIS[lod] / total
    for o in out:
        if share < 1 and len(o[6]) > 12:
            boost = 1.7 if o[3][0] in (0, 1, 9) and lod < 2 else 1.
            a = np.concatenate([o[1], o[2]], 1).astype(np.float32); d = np.zeros(o[6].size, np.uint32)
            n = mo.simplify_with_attributes(d, o[6].ravel().copy(), o[0].copy(), a.copy(), np.array([.02, .02, .02, .02, .02, .02], np.float32), target_index_count=max(12, int(len(o[6]) * min(1, share * boost))) * 3, target_error=1., options=mo.SIMPLIFY_ERROR_ABSOLUTE, result_error=np.zeros(1, np.float32)); I = d[:n].reshape(-1, 3)
            if n > max(12, len(o[6]) * share) * 3 * 1.6:
                d = np.zeros(o[6].size, np.uint32); n = mo.simplify_sloppy(d, o[6].ravel().copy(), o[0].copy(), target_index_count=max(8, int(len(o[6]) * share)) * 3, target_error=1.); I = d[:n].reshape(-1, 3)
            u, J = np.unique(I.ravel(), return_inverse=True)
            if not len(u):
                o[6] = o[6][:0]; continue
            for k in range(6):
                o[k] = o[k][u]
            o[6] = J.reshape(-1, 3).astype(np.uint32)
    out = [o for o in out if len(o[6])]; b = np.cumsum([0] + [len(o[0]) for o in out]); cat = [np.concatenate([o[k] + (b[i] if k == 6 else 0) for i, o in enumerate(out)]) for k in range(7)]
    return cat


def person(a):
    season, i, kind = a; seed = i * 41 + 7
    v = W.variant(seed, season, kind=kind); v["hold"] = 1.; S = M.skeleton(v); arrays, clips, rows = {}, {}, []
    def put(name, A, **kw):
        clips[name] = dict(row=sum(len(r) for r in rows), frames=len(A) - 1, **kw); rows.append(A)
    for p in WALKS if kind != "hiker" else ("walk", "strap"):
        A, stride, speed = walk(v, p); put("walk_" + p, A, stride=stride, speed=speed)
    for p in IDLES if kind != "child" else ("wait", "look", "chat"):
        put(p, still(v, p), fps=FPS)
    for p in SITS:
        put("sit_" + p, still(v, p, True), fps=FPS)
    if kind in ("adult", "senior"):                                         # what they do at events (street.gd)
        for p, (T_, _, *x) in acts.ACTS.items():
            if kind == "adult" or p in ("clap", "film", "vows"):
                A, fps, grip = acts.act(v, p, table); put("act_" + p, A, **(dict(stride=x[1], speed=x[1] / T_) if len(x) > 1 else dict(fps=fps, once=bool(x and x[0]), **(dict(grip=grip) if p in acts.HOLD else {}))))
    u = W.variant(seed, season, kind=kind, umbrella=True) if kind != "child" else None
    if u is not None:
        v2 = dict(v, umbrella=True); A, stride, speed = walk(v2, "walk"); put("walk_umbrella", A, stride=stride, speed=speed); put("umbrella", still(v2, "wait"), fps=FPS)
    tris = []
    for lod in range(4):
        P, N, T, S_, wi, ww, I = reduced(v, lod); w = np.rint(ww * 255).astype(int); w[:, 0] += 255 - w.sum(1); c = np.concatenate([np.clip(T / 1.3, 0, 1) * 255, S_[:, None] * 8. + 4], 1).astype(np.uint8)
        arrays.update({f"b{i}l{lod}_p": (P @ C.T).astype(np.float32), f"b{i}l{lod}_n": (N @ C.T).astype(np.float32), f"b{i}l{lod}_c": c, f"b{i}l{lod}_j": wi, f"b{i}l{lod}_w": np.clip(w, 0, 255).astype(np.uint8), f"b{i}l{lod}_i": I[:, ::-1].astype(np.int32)}); tris.append(len(I))
    A = np.concatenate(rows); arrays[f"b{i}_pose"] = A.reshape(len(A), -1, 4).astype(np.float16); pal = np.zeros((COLOURS, len(SLOTS), 4), np.float32)
    for k in range(COLOURS):
        c = W.variant(seed + W.SHAPES * k * 11, season, kind=kind)
        q = c["colours"]; g = float(np.mean(q["accent"])); col = dict(FIXED, Skin=q["skin"], Hair=q["hair"], Bottom=q["bottom"], Shoe=q["shoe"], Sole=c.get("sole", (.03,) * 3), Bag=q["bag"], Top=q["top"], Outer=q["outer"], Knit=[x * .75 + g * .25 for x in q["accent"]], Umbrella=q["umb"])
        for j, s in enumerate(SLOTS):
            pal[k, j] = (*col[s], ROUGH.get(s, .88))
    arrays[f"b{i}_pal"] = pal; info = dict(kind=kind, height=v["height"], top=v["top"], bottom=v["bottom"], outer=v["outer"], bag=v["bag"], tris=tris, rows=len(A), clips=clips); return arrays, info


def main(seasons):
    for s in seasons:
        t = time.time(); arrays, bodies = {}, []
        with ProcessPoolExecutor(int(os.environ.get("P992_JOBS", 4))) as ex:
            for a, info in ex.map(person, [(s, i, k) for i, k in enumerate(KINDS[s])]):
                arrays.update(a); bodies.append(info)
        U = B.umbrella(2); q = np.vstack([U["f"][:, [0, 1, 2]], U["f"][:, [0, 2, 3]]]); p = U["v"] @ C.T; m = np.array([SLOTS.index(U["mats"][i]) for i in U["mat"]]); m = np.r_[m, m]; F = p[q]; n = np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12); k = len(q) * 3
        arrays.update(umb_p=F.reshape(-1, 3).astype(np.float32), umb_n=np.repeat(n, 3, 0).astype(np.float32), umb_c=np.concatenate([np.full((k, 3), 196), np.repeat(m, 3)[:, None] * 8 + 4], 1).astype(np.uint8), umb_j=np.tile(np.array([BONES.index("prop"), 0, 0, 0], np.uint8), (k, 1)), umb_w=np.tile(np.array([255, 0, 0, 0], np.uint8), (k, 1)), umb_i=np.arange(k, dtype=np.int32).reshape(-1, 3)[:, ::-1])
        store.save(os.path.join(OUT, f"people_{s}.p9ca"), dict(bones=len(BONES), slots=SLOTS, colours=COLOURS, levels=4, bodies=bodies), arrays); print(s, len(bodies), "people", [int(np.mean([b["tris"][l] for b in bodies])) for l in range(4)], "triangles,", max(b["rows"] for b in bodies), "rows,", round(os.path.getsize(os.path.join(OUT, f"people_{s}.p9ca")) / 1e6, 1), "MB,", round(time.time() - t), "s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or ["summer", "autumn", "winter"])
