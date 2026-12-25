#!/usr/bin/env python3
"""Exports the traffic: python3 Runtime/vehicle/export/vehicles.py [KIND ...] -> cache/runtime/vehicle/traffic/<kind>.glb, traffic.json, text.png
Takes the vehicles of World/traffic*.py and the supercars of World/supercars*.py (plain numpy, no Blender), drops what cannot be seen, makes four detail levels and
stores shade per point. Looks (paint, plate, lamps, dirt) are chosen per car by the shader. A kind is made again only when its sources change."""
import glob, hashlib, json, os, sys, time, traceback
from concurrent.futures import ProcessPoolExecutor
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..")); sys.path[:0] = [HERE, os.path.join(ROOT, "World")]
OUT = os.path.join(ROOT, "cache", "runtime", "vehicle", "traffic"); C3 = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
SUPER = ("wedge", "hyper", "gt", "roadster", "classic")
CH = ["", "head", "drl", "tail", "brake", "turn_l", "turn_r", "reverse", "interior", "sign", "beacon", "tailbrake"]
POWER = dict(head=40., drl=9., tail=1.0, brake=3.2, turn_l=3.4, turn_r=3.4, reverse=3., interior=.8, sign=1.6, beacon=8., tailbrake=3.2)       # radiance next to the Porsche's own lamps
MODE = dict(Paint=1, Accent=2, Livery=4, LiveryBox=5, Plate=6, Led=7, Rim=8, Helmet=9, Check=10, Cargo=11)
LEVEL = [dict(err=.0008, nw=.03, small=.004), dict(err=.0025, nw=.05, small=.012), dict(err=.008, nw=.08, small=.05), dict(err=.03, nw=.12, small=.15)]
BUDGET = {"car": (75000, 24000, 6000, 1500), "super": (120000, 36000, 8000, 1800), "large": (95000, 32000, 8000, 2000), "bike": (40000, 14000, 4000, 1000)}
REACH = (13., 38., 100., 0.)


def palette():
    """Every material once: base colour, roughness, metal, coat, mode, lamp channel, lit colour, tint of glass."""
    import traffic as tr
    P = {}
    def add(n, base, rough, metal=0., coat=0., mode=0, ch="", lit=(0, 0, 0), glass=0.):
        P[n] = dict(base=list(base), rough=rough, metal=float(metal), coat=float(coat), mode=mode, channel=CH.index(ch), power=POWER.get(ch, 0.), lit=list(lit), glass=glass)
    for k, (c, r, m, _) in tr.PLAIN.items():
        add("T:" + k, c, r, m, 1. if k in ("TrimGloss", "Frit") else 0., MODE.get(k, 0))
    for k, (ch, off, on, _) in tr.GLOW.items():
        add("T:" + k, off, .18, 0., .6, 0, ch, on)
    for k in ("Paint", "Accent", "Livery", "LiveryBox", "Plate", "Led", "Helmet", "Check", "Cargo"):
        add("T:" + k, (.5, .5, .5), .42 if k == "Cargo" else .38 if k == "Plate" else .34, 0., {"Cargo": .25, "Plate": 0, "Led": 0}.get(k, 1.), MODE[k])
    add("T:GlassDark", (.0045, .005, .0055), .03, 0, 1.); add("T:LensClear", (.95, .96, .97), .03, glass=1.); add("T:LensRed", (.80, .16, .13), .03, glass=1.); add("T:Glass", (.50, .55, .53), .02, glass=1.); add("T:GlassTint", (.22, .24, .24), .02, glass=1.)
    S = dict(TrimBlack=((.012, .012, .013), .42, 0, 0), Gap=((.002, .002, .002), 1., 0, 0), Underbody=((.008, .008, .008), .9, 0, 0), Tyre=((.016, .016, .017), .80, 0, 0), Skin=((.50, .30, .22), .6, 0, 0), Suit=((.02, .02, .025), .85, 0, 0), Glove=((.015, .015, .015), .7, 0, 0),
             Cap=((.03, .03, .035), .8, 0, 0), ExhaustInner=((.004, .004, .004), .9, 0, 0), Roundel=((.78, .78, .75), .35, 0, 1), RoundelNum=((.01, .01, .01), .4, 0, 0), GlassFrit=((.004, .004, .005), .06, 0, 1), TrimGloss=((.006, .006, .007), .10, 0, 1), Marker=((.10, .045, .004), .1, 0, 0),
             Hair=((.02, .014, .010), .7, 0, 0), Visor=((.01, .01, .012), .05, 0, 1), Chrome=((.90, .90, .90), .08, 1, 0), Rim=((.58, .58, .60), .26, 1, .5), RimDark=((.035, .035, .04), .32, 1, .5), Disc=((.42, .41, .40), .34, 1, 0), DiscCarbon=((.10, .10, .105), .38, .6, 0), Exhaust=((.62, .55, .46), .22, 1, 0),
             LampHousing=((.42, .42, .44), .30, 1, 0), Interior=((.03, .025, .022), .62, 0, 0), Seat=((.05, .04, .035), .62, 0, 0), Grille=((.012, .012, .013), .5, 0, 0), Paint2=((.012, .012, .013), .30, 0, 1), Carbon=((.045, .046, .048), .35, .3, 1), Screen=((.004, .005, .006), .08, 0, 0))
    for k, v in S.items():
        add("S:" + k, *v)
    add("S:Paint", (.5,) * 3, .33, .4, 1, 1); add("S:Caliper", (.5,) * 3, .3, 0, 1, 2); add("S:Accent", (.5,) * 3, .28, .6, .5, 2); add("S:Helmet", (.5,) * 3, .2, 0, 1, 9); add("S:Plate", (.5,) * 3, .38, 0, 0, 6)
    add("S:Glass", (.42, .44, .45), .02, glass=1.); add("S:LampLens", (.88, .88, .88), .03, glass=1.); add("S:LensCracked", (.7, .72, .74), .2, glass=1.)
    add("S:HeadEmit", (.8, .8, .8), .12, .4, 1, 0, "head", (1., .95, .88)); add("S:DRLEmit", (.75, .75, .75), .3, 0, 0, 0, "drl", (1., .97, .92)); add("S:TailLens", (.16, .004, .004), .08, 0, 1, 0, "tailbrake", (1., .014, .006)); add("S:BrakeEmit", (.16, .004, .004), .08, 0, 1, 0, "brake", (1., .014, .006))
    add("S:TurnLensL", (.45, .16, .01), .08, 0, 1, 0, "turn_l", (1., .30, .012)); add("S:TurnLensR", (.45, .16, .01), .08, 0, 1, 0, "turn_r", (1., .30, .012)); add("S:ReverseLens", (.6, .6, .6), .08, 0, 1, 0, "reverse", (1., 1., 1.))
    return P


def source(kind):
    """(parts {body, wheel_F, wheel_R: (V, N, F, material names)}, sheet) in the car's own axes: right, forward, up; origin under the rear axle."""
    if kind in SUPER:
        import supercars_designs as D, supercars_geo as G
        parts, m = D.build(kind, 0); names = np.array(G.MATS)
        def get(k):
            q = parts[k]; M = np.char.add("S:", names[q.M].astype(str)); x = q.V[q.F][:, :, 0].mean(1); M = np.where(M == "S:TurnLens", np.where(x > 0, "S:TurnLensR", "S:TurnLensL"), M); return np.asarray(q.V, float), np.asarray(q.N, float), np.asarray(q.F), M
        B = [get(k) for k in ("body", "cabin", "driver") if k in parts]
        for tag, p in m["hubs"].items():
            V, N, F, M = get("caliper_" + ("f" if tag[0] == "F" else "r"))
            if tag[1] == "L":
                V, N, F = V * [-1, 1, 1], N * [-1, 1, 1], F[:, ::-1]
            B.append((V + p, N, F, M))
        if m.get("wing") and "wing" in parts:
            a = -m["wing"]["angle"][0]; R = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]]); V, N, F, M = get("wing"); B.append((V @ R.T + m["wing"]["hinge"], N @ R.T, F, M))
        b = np.cumsum([0] + [len(x[0]) for x in B]); body = tuple(np.concatenate([x[j] + (b[i] if j == 2 else 0) for i, x in enumerate(B)]) for j in range(4))
        h = m["hubs"]; return dict(body=body, wheel_F=get("wheel_f"), wheel_R=get("wheel_r")), dict(WB=m["wb"], RF=m["radius"][0], RR=m["radius"][1], wheels={k: list(v) for k, v in h.items()}, L=m["size"][0], W=m["size"][1], H=m["size"][2], heads=[.68, m["nose"] - .35, .62], group="super")
    import traffic as tr, traffic_cars as tc, traffic_large as tl, traffic_small  # noqa: F401
    get = lambda q: (np.asarray(q.V, float), np.asarray(q.N, float), np.asarray(q.F), np.array(["T:" + {"LiveryR": "Livery", "LiveryL": "Livery", "LiveryBoxR": "LiveryBox", "LiveryBoxL": "LiveryBox"}.get(x, x) for x in q.M.astype(str)]))
    if kind in tl.LARGE:
        sh = tl.LARGE[kind](0); s = sh.s; mk = s.get("make_wheel") or (lambda front: tl.truck_wheel(s["R"], s["tw"], 0, not front, front)); w = [mk(True), mk(False)]; group = "large"
    else:
        sh = tc.car({**tc.SHEETS[kind], "lhd": kind not in ("kei", "kei_van", "taxi_black")}, 0); s = sh.s; style = tr.STYLES.get(kind, ("steel",))[0]
        w = [tc.wheel(R=s["R"], w=s["tw"], rim=s.get("wheel", {}).get("rim", s["R"] * tr.RIMS.get(kind, .705)), style=style, lod=0, col="Steel" if style == "steel" else "Rim")] * 2; group = "car"
    if "scooter" in kind or kind in ("motorcycle", "three_wheeler"):
        group = "bike"
    tr_ = s["W"] / 2 - s["tw"] / 2 - (.032 if kind not in tl.LARGE else .035); wh = {}
    for i, xs in enumerate(s.get("wheel_x", ((tr_, -tr_), (tr_, -tr_)))):
        for x in xs:
            wh["FR"[i] + ("L" if x < 0 else "R")] = [x, s["WB"] if i == 0 else 0., s["R"] - .006]
    return dict(body=get(sh.mesh), wheel_F=get(w[0]), wheel_R=get(w[1])), dict(WB=s["WB"], RF=s["R"], RR=s["R"], wheels=wh, L=s["L"], W=s["W"], H=s["H"], heads=[.62, s["y1"] - .1, .66 if group != "large" else .82], group=group)


def letters(P, m, tag):
    """0..1 across each plate, sign or painted side, reading correctly from outside. P: body axes; m: names per point."""
    uv = np.zeros((len(P), 2), np.float32)
    for k in np.unique(m):
        n = k[2:]
        if n in ("Plate", "Led"):
            for sg in (1, -1):
                s = (m == k) & ((P[:, 1] > 1.2) == (sg > 0))
                if s.any():
                    lo, hi = P[s].min(0), P[s].max(0); uv[s] = np.stack([.5 - sg * (P[s, 0] - (lo[0] + hi[0]) / 2) / max(hi[0] - lo[0], 1e-6), (P[s, 2] - lo[2]) / max(hi[2] - lo[2], 1e-6)], 1)
        elif n in ("Livery", "LiveryBox"):
            for sg in (1, -1):
                s = (m == k) & (np.sign(P[:, 0]) == sg)
                if s.any():
                    lo, hi = P[s].min(0), P[s].max(0); uv[s] = np.stack([.5 + sg * (P[s, 1] - (lo[1] + hi[1]) / 2) / (hi[1] - lo[1]), (P[s, 2] - lo[2]) / (hi[2] - lo[2])], 1)
    return uv


def make(kind):
    import cull, ao, mesh
    from pack import Glb
    t0 = time.time(); pal = list(palette()); idx = {n: i for i, n in enumerate(pal)}; parts, sheet = source(kind); glass = np.array([palette()[n]["glass"] > 0 for n in pal]); W = {}
    for n, (V, N, F, M) in parts.items():
        miss = set(np.unique(M)) - set(idx); assert not miss, f"{kind}: no look for {miss}"
        W[n] = (V, N, F, np.array([idx[x] for x in M], np.int32))
    place = [("body", np.zeros(3), 1)] + [("wheel_" + k[0], np.array(p), -1 if k[1] == "L" else 1) for k, p in sheet["wheels"].items()]
    whole = np.concatenate([(W[n][0] * [s, s, 1] + p)[W[n][2]][~glass[W[n][3]]] for n, p, s in place]); road = np.array([[[-12, -12, 0], [12, -12, 0], [12, 16, 0]], [[-12, -12, 0], [12, 16, 0], [-12, 16, 0]]], float)
    done = {}
    for n in ("body", "wheel_F", "wheel_R"):                    # what gets no light from outside goes
        V, N, F, M = W[n]; occ = whole if n == "body" else V[F]; cull.init(occ.astype(np.float32)); A = V[F]; c = A.mean(1); f = np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]); f /= np.maximum(np.linalg.norm(f, axis=1), 1e-20)[:, None]; seen = np.zeros(len(F), bool)
        for step, k in enumerate((8, 24)):
            i = np.nonzero(~seen)[0]; seen[i] = cull.cast((c[i], f[i], k, step))
        hit = np.zeros(len(V), bool); hit[F[seen].ravel()] = True; done[n] = (F[hit[F].any(1)], M[hit[F].any(1)])
    bud = BUDGET[sheet["group"]]; info, G = [], Glb(); G.node("Vehicle"); off = np.array([0, -sheet["WB"] / 2, 0]); nw = len(sheet["wheels"])
    for lod, L in enumerate(LEVEL):
        for k in (1, 1.6, 2.6, 4.2, 7, 12, 20):
            R = {}
            for n in ("body", "wheel_F", "wheel_R"):
                V, N, _, _ = W[n]; F, M = done[n]; r = mesh.weld(V, F, N[F], M, (200, 60, 1.4, .6)[lod], (1e5, 1e5, 2e3, 3e2)[lod]); r = mesh.drop_small(*r[:4], L["small"] * min(k, 3)); R[n] = mesh.simplify(*r, L["err"] * k, L["nw"])
            tris = len(R["body"][2]) + sum(len(R["wheel_" + q[0]][2]) for q in sheet["wheels"])
            if tris <= bud[lod]:
                break
        if tris > bud[lod]:
            share = bud[lod] / tris * .95; R = {n: mesh.sloppy((r, share)) for n, r in R.items()}; tris = len(R["body"][2]) + sum(len(R["wheel_" + q[0]][2]) for q in sheet["wheels"])
        info.append(tris); cull.init(np.concatenate([whole, road]).astype(np.float32)); fused = []
        for n in ("body", "wheel_F", "wheel_R"):
            P, N, I, M = R[n]; at = [(np.zeros(3), 1)] if n == "body" else [(np.array(p), -1 if q[1] == "L" else 1) for q, p in sheet["wheels"].items() if q[0] == n[-1]]
            if not at:
                continue
            nn = N / np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]; uv = letters(P, np.array(pal)[M], n)
            if n == "body":
                shade = ao.cast((P + nn * .002, nn, 3))
            else:
                r = np.hypot(P[:, 1], P[:, 2]) / max(np.hypot(P[:, 1], P[:, 2]).max(), 1e-6); cull.init(np.concatenate([P[I]]).astype(np.float32)); shade = ao.cast((P + nn * .002, nn, 5)); cull.init(np.concatenate([whole, road]).astype(np.float32))
            if n != "body" and lod < 2:
                fused.append((n + f"_L{lod}", P, nn, I, M, uv, shade, False))
            else:
                for p, s in at:
                    fused.append(("body" + f"_L{lod}", P * [s, s, 1] + p + off, nn * [s, s, 1], I, M, uv, shade, True))
        for name in dict.fromkeys(q[0] for q in fused):
            Q = [q for q in fused if q[0] == name]; b = np.cumsum([0] + [len(q[1]) for q in Q]); P, N, I, M, U, S = (np.concatenate([q[j] + (b[i] if j == 3 else 0) for i, q in enumerate(Q)]) for j in range(1, 7)); prim = []
            h = P[:, 2] / 3.6 if Q[0][7] else np.full(len(P), .06)
            for g in (False, True):
                T = I[glass[M[I[:, 0]]] == g]
                if not len(T):
                    continue
                u, J = np.unique(T.ravel(), return_inverse=True); col = np.clip(np.stack([M[u] / 255, S[u], np.zeros(len(u)), h[u]], 1) * 255 + .5, 0, 255).astype(np.uint8)
                prim.append(dict(attributes=dict(POSITION=G.acc((P[u] @ C3.T).astype(np.float32), "VEC3", 34962), NORMAL=G.acc((N[u] @ C3.T).astype(np.float32), "VEC3", 34962), TEXCOORD_0=G.acc((U[u] * [1, -1] + [0, 1]).astype(np.float32), "VEC2", 34962), COLOR_0=G.acc(col, "VEC4", 34962, True)), indices=G.acc(J.astype(np.uint32), "SCALAR", 34963), material=G.material("glass" if g else "solid")))
            if prim:
                G.j["meshes"].append(dict(name=name, primitives=prim)); G.node(name, None, 0, len(G.j["meshes"]) - 1)
    os.makedirs(OUT, exist_ok=True); G.save(os.path.join(OUT, kind + ".glb")); g = lambda p: [round(float(x), 4) for x in (C3 @ (np.array(p) + off))]
    sheet.update(triangles=info, wheels={k: g(p) for k, p in sheet["wheels"].items()}, heads=g(sheet["heads"])); json.dump({k: v for k, v in sheet.items()}, open(os.path.join(OUT, kind + ".json"), "w")); return kind, info, round(time.time() - t0, 1), sum(len(q[2]) for q in parts.values())


def guarded(k):
    try:
        return make(k)
    except Exception:
        return k, None, 0, traceback.format_exc()[-900:]


def main(kinds):
    import traffic as tr, traffic_text, cv2
    allk = [k for k in tr.KINDS if not k.startswith("exotic")] + list(SUPER); kinds = kinds or allk; os.makedirs(OUT, exist_ok=True); h = hashlib.sha256()
    for f in sorted(glob.glob(os.path.join(ROOT, "World", "traffic*.py")) + glob.glob(os.path.join(ROOT, "World", "supercars*.py")) + [os.path.join(HERE, x) for x in ("vehicles.py", "mesh.py", "cull.py", "ao.py", "pack.py")]):
        h.update(open(f, "rb").read())
    key = h.hexdigest()[:16]; sf = os.path.join(OUT, "stamp.json"); stamp = json.load(open(sf)) if os.path.exists(sf) else {}
    json.dump(dict(materials=[dict(name=n, **v) for n, v in palette().items()], channels=CH, reach=REACH), open(os.path.join(OUT, "traffic.json"), "w")); cv2.imwrite(os.path.join(OUT, "text.png"), (np.clip(traffic_text.atlas()[::-1], 0, 1) * 255).astype(np.uint8))
    todo = [k for k in kinds if stamp.get(k) != key or not os.path.exists(os.path.join(OUT, k + ".glb"))]; print(len(kinds) - len(todo), "unchanged,", len(todo), "to make", flush=True); bad = 0
    with ProcessPoolExecutor(int(os.environ.get("P992_JOBS", 4))) as ex:
        for k, info, dt, n in ex.map(guarded, todo):
            if info is None:
                bad += 1; print("FAILED", k, n, flush=True); continue
            stamp[k] = key; json.dump(stamp, open(sf, "w")); print(f"{k}: {n} -> {info} triangles, {os.path.getsize(os.path.join(OUT, k + '.glb')) / 1e6:.1f} MB, {dt} s", flush=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
