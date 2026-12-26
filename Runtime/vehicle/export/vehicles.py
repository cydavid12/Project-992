#!/usr/bin/env python3
"""Exports the traffic: python3 Runtime/vehicle/export/vehicles.py [KIND ...] -> cache/runtime/vehicle/traffic/<kind>.glb, traffic.json, text.png
Takes the vehicles of World/traffic*.py and the supercars of World/supercars*.py (plain numpy, no Blender), drops what cannot be seen, makes four detail levels and
stores shade per point. Looks (paint, plate, lamps, dirt) are chosen per car by the shader. A kind is made again only when its sources change.
One mesh per level holds the whole car, wheels included; the shader turns and steers them. COLOR.b says what a point belongs to (PART), and for a wheel the texture
coordinates carry its centre: u = whole centimetres across + height as the fraction, v = metres along."""
import glob, hashlib, json, os, sys, time, traceback
from concurrent.futures import ProcessPoolExecutor
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..")); sys.path[:0] = [HERE, os.path.join(ROOT, "World")]
OUT = os.path.join(ROOT, "cache", "runtime", "vehicle", "traffic"); C3 = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
SUPER = ("concept", "classic", "wedge", "gt", "cruiser", "tourer")      # the crumpled tails and flanks came from the coarse reducer, not from the designs (rare.py)
CH = ["", "head", "drl", "tail", "brake", "turn_l", "turn_r", "reverse", "interior", "sign", "beacon", "tailbrake"]
POWER = dict(head=40., drl=9., tail=1.0, brake=3.2, turn_l=3.4, turn_r=3.4, reverse=3., interior=.05, sign=.15, beacon=8., tailbrake=3.2)       # radiance next to the Porsche's own lamps
MODE = dict(Paint=1, Accent=2, Trim=3, Livery=4, LiveryBox=5, Plate=6, Led=7, Rim=8, Helmet=9, Check=10, Cargo=11, LampRed=12, LampDark=13, Tyre=14, LampBowl=13)
LEVEL = [dict(err=.0012, nw=.03, small=.005), dict(err=.003, nw=.05, small=.014), dict(err=.010, nw=.08, small=.05), dict(err=.032, nw=.12, small=.15)]       # about half a pixel at 2560 wide where the level begins
BUDGET = {"car": (27000, 11000, 4200, 1100), "super": (27000, 11000, 4200, 1100), "rare": (56000, 26000, 9000, 1900), "odd": (34000, 15000, 5500, 1400), "large": (44000, 16000, 5200, 1400), "bike": (22000, 7500, 2400, 600)}
STEPS = [[(1, 200), (1.3, 200), (1.7, 200), (1.7, 8), (2.2, 8), (3, 8), (3, 1.4)], [(1, 60), (1.3, 60), (1.3, 8), (1.7, 8), (1.7, 1.4), (2.2, 1.4), (2.2, .3), (3, .3), (4.2, .3)], [(1, 1.4), (1, .3), (1.4, .3), (2, .3), (3, .3), (4.2, .3), (6, .3)]]      # (times err, how finely normals are told apart; below .5 a point keeps one, the mean)
REACH = (12., 32., 85., 0.)
PART = dict(body=0, front=1, rear=2, driver=3, guest=4, option=5)
PEOPLE = {"T:" + k for k in ("Skin", "Hair", "Cloth", "ClothDark", "Cloth2", "Cloth3")} | {"S:" + k for k in ("Skin", "Suit", "Glove", "Cap", "Hair", "Visor", "Helmet", "Shirt", "Shirt2")}
INSIDE = PEOPLE | {"T:Dash", "T:Seat", "T:SeatBus", "T:Screen", "S:Interior", "S:Seat", "S:Screen", "S:Vinyl", "S:Vinyl2"}       # behind tinted glass: three times the tolerance
LOWEST = -.35                                                   # the camera hangs 1.75 m up: what shows only to an eye steeper than this from below is never seen


def cast(a):
    """As cull.cast, but only towards places the chase camera can be."""
    from cull import G
    P, N, k, seed = a; r = np.random.default_rng(seed); out = np.zeros(len(P), bool)
    for _ in range(k):
        i = np.nonzero(~out)[0]
        if not len(i):
            break
        d = r.normal(size=(len(i), 3)); d /= np.linalg.norm(d, axis=1)[:, None]; d[:, 2] = np.where(d[:, 2] < LOWEST, -d[:, 2], d[:, 2]); s = np.sign((d * N[i]).sum(1))[:, None]
        out[i[G["s"].run((P[i] + N[i] * s * 2e-4).astype(np.float32), d.astype(np.float32), query="OCCLUDED") < 0]] = True
    return out


def smooth(P, N, I, M):
    f = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]); S = np.zeros_like(N)
    for i in range(3):
        np.add.at(S, I[:, i], f)
    L = np.linalg.norm(S, axis=1, keepdims=True); return P, np.where(L > 1e-12, S / np.maximum(L, 1e-12), N).astype(np.float32), I, M


def whole_triangles(P, N, I, M):
    """After a merge across materials each triangle gets one material again, or the look would run through all numbers in between."""
    m = M[I]; own = np.where(m[:, 1] == m[:, 2], m[:, 1], m[:, 0]); u, J = np.unique(I.astype(np.int64) * 256 + own[:, None], return_inverse=True); return P[u // 256], N[u // 256], J.reshape(-1, 3).astype(np.uint32), (u % 256).astype(M.dtype)


def turned(V, F, whole):
    """Triangles of pieces whose faces look inward (see turn.py)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from turn import side
    A = V[F]; g = np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]); L = np.linalg.norm(g, axis=1); g /= np.maximum(L, 1e-20)[:, None]; P = A.mean(1); e = np.r_[F[:, :2], F[:, 1:]]
    _, c = connected_components(coo_matrix((np.ones(len(e)), e.T), shape=(len(V),) * 2), False); c = c[F[:, 0]]; a, b = np.bincount(c, side((P, g, 1)) * L), np.bincount(c, side((P, -g, 2)) * L); n = np.bincount(c, L)
    return ((b > a * 1.6) & (b > (.05 if whole else .02) * n) & (n > .002))[c]


def groups(pal, rare_=False):
    """0 paint and glass, 1 the rest, 2 what sits behind glass, turns or lies under the car. The painted skin mirrors its surroundings: a wrong normal there shows as a crumpled panel."""
    skin = [n[2:] in ("Paint", "Paint2", "Accent", "Livery", "LiveryBox", "Glass", "GlassTint", "GlassDeep", "GlassDark", "Plate") for n in pal]; low = [n in INSIDE or n[2:] in ("Tyre", "Disc", "Rubber", "Under", "Underbody", "Grille", "Caliper", "Seat") for n in pal]
    if rare_:                                                   # their rims hold a third of all triangles and pay alone; black panels, tyres, cabin and people keep their shape
        low = [n[2:] in ("Rim", "RimDark", "Disc", "DiscCarbon", "Exhaust", "ExhaustInner") for n in pal]
    return np.where(skin, 0, np.where(low, 2, 1))


def thinner(r, L, k, group):
    """Simplified: the skin with its own strict tolerance, which grows little when the budget is short; the cabin, wheels and underside pay for it."""
    import mesh
    P, N, I, M = r; g = group[M[I[:, 0]]]; out = [mesh.simplify(*mesh.compact(P, N, I[g == q], M), L["err"] * e, L["nw"] * w) for q, e, w in ((0, .8 * k ** .4, 2.5), (1, min(k, 2.), 1.), (2, 3. * k, 2.)) if (g == q).any()]
    b = np.cumsum([0] + [len(o[0]) for o in out]); return tuple(np.concatenate([o[j] + b[i] if j == 2 else o[j] for i, o in enumerate(out)]).astype(r[j].dtype) for j in range(4)) if out else r


RARE = {"S:Vinyl": ((.52, .47, .38), .48, 0, .15), "S:Vinyl2": ((.22, .03, .025), .45, 0, .2), "S:Whitewall": ((.60, .59, .55), .7), "S:Shirt": ((.50, .49, .46), .85, 0, 0, 16), "S:Shirt2": ((.10, .19, .27), .85, 0, 0, 16)}


def far_lamps(r, whole, idx, high):
    """Plates in place of lamps that have lost more than half their surface."""
    P, N, I, M = r; V, _, F, m = whole; size = lambda T: np.abs(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])[:, 1]).sum()
    for names, out, y in ((("S:TailLens", "S:BrakeEmit"), "T:TailFar", -1.), (("S:HeadEmit", "S:DRLEmit"), "T:HeadFar", 1.)):
        q = V[F[np.isin(m, [idx[n] for n in names])].ravel()]
        here = [idx[n] for n in names]
        if size(P[I[np.isin(M[I[:, 0]], here)]]) > .5 * size(q.reshape(-1, 3, 3)):
            continue
        for sg in (-1., 1.):
            t = q[q[:, 0] * sg > .30]
            if not len(t):
                continue
            z = float(np.median(t[:, 2])); h = min(max(np.ptp(t[:, 2]) / 2, .020), high); x = np.linspace(t[:, 0].min(), t[:, 0].max(), 4); at = [t[np.abs(t[:, 0] - a) < .05] for a in x]; e = [(b if len(b) else t)[:, 1] for b in at]; e = [(b.min() if y < 0 else b.max()) + .012 * y for b in e]      # three pieces that follow the corner
            c = np.array([[a, b, z + d] for a, b in zip(x, e) for d in (-h, h)], P.dtype); f = np.array([[2 * i + a for a in q_] for i in range(3) for q_ in ((0, 2, 3), (0, 3, 1))], I.dtype); f = (f if y < 0 else f[:, ::-1]) + len(P)
            P, N, I, M = np.concatenate([P, c]), np.concatenate([N, np.tile([0., y, 0.], (8, 1)).astype(N.dtype)]), np.concatenate([I, f]), np.concatenate([M, np.full(8, idx[out], M.dtype)])
    return P, N, I, M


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
    add("T:GlassDark", (.0045, .005, .0055), .03, 0, 1.); add("T:LensClear", (.95, .96, .97), .03, glass=1.); add("T:LensRed", (.80, .16, .13), .03, glass=1.); add("T:Glass", (.62, .67, .65), .02, glass=1.); add("T:GlassTint", (.40, .43, .43), .02, glass=1.)
    S = dict(TrimBlack=((.012, .012, .013), .42, 0, 0), Gap=((.002, .002, .002), 1., 0, 0), Underbody=((.008, .008, .008), .9, 0, 0), Tyre=((.016, .016, .017), .80, 0, 0), Skin=((.50, .30, .22), .6, 0, 0), Suit=((.02, .02, .025), .85, 0, 0), Glove=((.015, .015, .015), .7, 0, 0),
             Cap=((.03, .03, .035), .8, 0, 0), ExhaustInner=((.004, .004, .004), .9, 0, 0), Roundel=((.78, .78, .75), .35, 0, 1), RoundelNum=((.01, .01, .01), .4, 0, 0), GlassFrit=((.004, .004, .005), .06, 0, 1), TrimGloss=((.006, .006, .007), .10, 0, 1), Marker=((.10, .045, .004), .1, 0, 0),
             Hair=((.02, .014, .010), .7, 0, 0), Visor=((.01, .01, .012), .05, 0, 1), Chrome=((.90, .90, .90), .08, 1, 0), Rim=((.58, .58, .60), .26, 1, .5), RimDark=((.035, .035, .04), .32, 1, .5), Disc=((.42, .41, .40), .34, 1, 0), DiscCarbon=((.10, .10, .105), .38, .6, 0), Exhaust=((.62, .55, .46), .22, 1, 0),
             LampHousing=((.42, .42, .44), .30, 1, 0), Interior=((.03, .025, .022), .62, 0, 0), Seat=((.05, .04, .035), .62, 0, 0), Grille=((.012, .012, .013), .5, 0, 0), Paint2=((.012, .012, .013), .30, 0, 1), Carbon=((.045, .046, .048), .35, .3, 1), Screen=((.004, .005, .006), .08, 0, 0))
    for k, v in S.items():
        add("S:" + k, *v)
    add("S:Paint", (.5,) * 3, .33, .4, 1, 1); add("S:Caliper", (.5,) * 3, .3, 0, 1, 2); add("S:Accent", (.5,) * 3, .28, .6, .5, 2); add("S:Helmet", (.5,) * 3, .2, 0, 1, 9); add("S:Plate", (.5,) * 3, .38, 0, 0, 6)
    add("S:Glass", (.42, .44, .45), .02, glass=1.); add("S:Under", (0, 0, 0), 1., mode=15, glass=1.); add("S:GlassDeep", (.13, .14, .145), .02, glass=1.); add("S:LampLens", (.88, .88, .88), .03, glass=1.); add("S:LensCracked", (.7, .72, .74), .2, glass=1.)
    add("S:HeadEmit", (.8, .8, .8), .12, .4, 1, 0, "head", (1., .95, .88)); add("S:DRLEmit", (.75, .75, .75), .3, 0, 0, 0, "drl", (1., .97, .92)); add("S:TailLens", (.16, .004, .004), .08, 0, 1, 0, "tailbrake", (1., .014, .006)); add("S:BrakeEmit", (.16, .004, .004), .08, 0, 1, 0, "brake", (1., .014, .006))
    add("S:TurnLensL", (.45, .16, .01), .08, 0, 1, 0, "turn_l", (1., .30, .012)); add("S:TurnLensR", (.45, .16, .01), .08, 0, 1, 0, "turn_r", (1., .30, .012)); add("S:ReverseLens", (.6, .6, .6), .08, 0, 1, 0, "reverse", (1., 1., 1.))
    for n in ("Alu", "Trim", "Cargo"):                           # things only some cars of a kind carry
        P["T:Opt" + n] = P["T:" + n]
    for n, like, share in (("TailFar", "Tail", .30), ("HeadFar", "Head2", .12), ("TurnFar", "TurnL", .0)):       # at the last level a whole lamp is one surface
        P["T:" + n] = {**P["T:" + like], "power": P["T:" + like]["power"] * share, "base": [.20, .008, .007] if n == "TailFar" else [.30, .31, .32]}
    P["T:Tail"]["base"] = P["T:Brake"]["base"] = [.30, .012, .010]; P["T:LampRed"].update(base=[.26, .010, .008], rough=.14, metal=.35); P["T:LampBowl"].update(base=[.62, .63, .64])
    P["S:Tyre"]["mode"] = 14; P["S:TailLens"]["base"] = P["S:BrakeEmit"]["base"] = [.24, .008, .007]; P["S:TrimBlack"]["mode"] = P["S:Carbon"]["mode"] = 3
    for k, v in RARE.items():                                    # always last: the numbers of the others stay
        add(k, *v)
    return P


def source(kind):
    """(parts {body, wheel_F, wheel_R: (V, N, F, material names)}, sheet) in the car's own axes: right, forward, up; origin under the rear axle."""
    import ready, more, rare                                     # noqa: F401  adds the pickup and the older saloon, American plates
    if kind in ready.READY:
        return ready.source(kind)
    if kind in SUPER:
        import supercars_designs as D, supercars_geo as G
        D.Builder.plate.__defaults__ = (.305, .152); import supercars_modern as MO; parts, m = (MO.MODERN.get(kind) or D.DESIGNS[kind])(0); names = np.array(G.MATS)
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
        b = np.cumsum([0] + [len(x[0]) for x in B]); body = tuple(np.concatenate([x[j] + b[i] if j == 2 else x[j] for i, x in enumerate(B)]) for j in range(4))
        h = m["hubs"]; return dict(body=body, wheel_F=get("wheel_f"), wheel_R=get("wheel_r")), dict(WB=m["wb"], RF=m["radius"][0], RR=m["radius"][1], wheels={k: list(v) for k, v in h.items()}, L=m["size"][0], W=m["size"][1], H=m["size"][2], heads=[.68, m["nose"] - .35, .62], group="super")
    import traffic as tr, traffic_cars as tc, traffic_large as tl, traffic_small  # noqa: F401
    get = lambda q: (np.asarray(q.V, float), np.asarray(q.N, float), np.asarray(q.F), np.array(["T:" + {"LiveryR": "Livery", "LiveryL": "Livery", "LiveryBoxR": "LiveryBox", "LiveryBoxL": "LiveryBox"}.get(x, x) for x in q.M.astype(str)]))
    if kind in rare.RARE:
        return rare.source(kind, get)
    if kind in tl.LARGE:
        sh = tl.LARGE[kind](0); s = sh.s; mk = s.get("make_wheel") or (lambda front: tl.truck_wheel(s["R"], s["tw"], 0, not front, front)); w = [mk(True), mk(False)]; group = "large"
    else:
        q = tc.SHEETS[kind]; sh = tc.car({**q, "lhd": kind not in ("kei", "kei_van", "taxi_black"), "cabin_kw": {**q.get("cabin_kw", {}), "guest": True}}, 0); s = sh.s; style = tr.STYLES.get(kind, ("steel",))[0]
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


def lines_key(kind, sheet):
    """Height of the rear plate, for the hollow round it."""
    import traffic_cars as tc
    sheet["plate_z"] = next((float(p[0]) for p in tc.SHEETS.get(kind, {}).get("plates", ()) if len(p) > 1 and p[1] == "tail"), 0.)


def make(kind):
    import cull, ao, mesh, lines, ready, rare
    from pack import Glb
    t0 = time.time(); pal = list(palette()); idx = {n: i for i, n in enumerate(pal)}; seams = []; parts, sheet = lines.hooked(lambda: source(kind), seams.append); lines_key(kind, sheet)
    if kind in ready.READY:
        seams = ready.seams(kind)
    if sheet["group"] != "bike":
        lines.maps(kind, (lambda: source(kind)) if kind not in SUPER else seams, sheet, parts["body"])
    glass = np.array([palette()[n]["glass"] > 0 for n in pal]); thin = glass | np.array([n[2:] == "Plate" for n in pal]); W = {}      # a front plate is not on every car: it hides and shades nothing
    for n, (V, N, F, M) in parts.items():
        miss = set(np.unique(M)) - set(idx); assert not miss, f"{kind}: no look for {miss}"
        cull.init(V[F].astype(np.float32)); bad = turned(V, F, n == "body")         # wheel barrels and some trim came inside out
        if bad.any():
            own = np.zeros(len(V), bool); own[F[bad].ravel()] = True; N = np.where(own[:, None], -N, N); F = np.where(bad[:, None], F[:, ::-1], F)
        M = np.array([idx[x] for x in M], np.int32)
        if kind in SUPER and len(F) > 60000:                     # drawn on a fine lattice, up to 800 000 triangles: a quarter of a millimetre says the same with a fifth of them, and every step below is that much quicker
            P_, N_, F, M_ = mesh.simplify(*mesh.weld(V, F, N[F], M, 200, 1e5)[:4], .00025, .06); V, N, M = P_.astype(float), N_.astype(float), M_[F[:, 0]].astype(np.int32); F = F.astype(np.int64); print(kind, n, len(F), flush=True)
        W[n] = (V, N, F, M)
    place = [("body", np.zeros(3), 1)] + [("wheel_" + k[0], np.array(p), -1 if k[1] == "L" else 1) for k, p in sheet["wheels"].items()]
    whole = np.concatenate([(W[n][0] * [s, s, 1] + p)[W[n][2]][~thin[W[n][3]]] for n, p, s in place]); road = np.array([[[-12, -12, 0], [12, -12, 0], [12, 16, 0]], [[-12, -12, 0], [12, 16, 0], [-12, 16, 0]]], float)
    done = {}
    solid = W["body"][0][W["body"][2]][~thin[W["body"][3]]]
    for n in ("body", "wheel_F", "wheel_R"):                    # what no camera beside the road can see goes; a wheel is tried in five positions in its arch
        V, N, F, M = W[n]; seen = np.zeros(len(F), bool); at = [(np.zeros(3), 0.)] if n == "body" else [(np.array(p), a) for q, p in sheet["wheels"].items() if q == n[-1] + "R" for a in np.arange(5) * 1.257]
        for p, a in at:
            R = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]]); A = (V @ R.T + p)[F]; f = np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]); f /= np.maximum(np.linalg.norm(f, axis=1), 1e-20)[:, None]
            cull.init((whole if n == "body" else np.concatenate([A, solid])).astype(np.float32))
            for step, k in enumerate((8, 24, 120)):
                i = np.nonzero(~seen)[0]; w = np.random.default_rng(step).dirichlet((2, 2, 2), len(i)); seen[i] = cast(((A[i] * w[..., None]).sum(1), f[i], k, step))
        hit = np.zeros(len(V), bool); hit[F[seen].ravel()] = True; done[n] = (F[hit[F].any(1)], M[hit[F].any(1)])
    open_ = kind in rare.OPEN; group = groups(pal, kind in rare.KINDS); inside = np.array([n in INSIDE and not open_ for n in pal]); people = np.array([n in PEOPLE for n in pal]); opt = np.array([":Opt" in n for n in pal]); dark = idx["T:GlassDark"]; lhd = kind not in ("kei", "kei_van", "taxi_black")
    bud = BUDGET[sheet["group"] if kind not in rare.KINDS else "rare" if kind in SUPER else "odd"]; info, G = [], Glb(); G.node("Vehicle"); off = np.array([0, -sheet["WB"] / 2, 0]); nw = len(sheet["wheels"])
    for lod, L in enumerate(LEVEL):
        for k, hard in STEPS[min(lod, 2)]:                       # more tolerance and fewer hard edges until the budget holds
            R = {}
            for n in ("body", "wheel_F", "wheel_R"):
                V, N, _, _ = W[n]; F, M = done[n]
                if lod == 3:                                    # far away glass is a dark mirror and the car one single surface
                    q = ~inside[M]; F, M = F[q], M[q]; red = np.isin(M, (idx["T:LensRed"],)); clear = np.isin(M, (idx["T:LensClear"], idx["S:LampLens"])); M = np.where(glass[M], dark, M)
                    if n == "body":
                        y = V[F][..., 1].mean(1); M = np.where(red | clear & (y < 1.), idx["T:TailFar"], np.where(clear, idx["T:HeadFar"], M))
                r = mesh.weld(V, F, N[F], M, min(hard, (200, 60, 1.4, .6)[lod]), (1e5, 1e5, 2e3, 3e2)[lod]); r = mesh.drop_small(*(smooth(*r[:4]) if hard < .5 else r[:4]), L["small"] * min(k, 5)); R[n] = thinner(r, L, k, group)
            tris = len(R["body"][2]) + sum(len(R["wheel_" + q[0]][2]) for q in sheet["wheels"])
            if tris <= bud[lod]:
                break
        count = lambda: len(R["body"][2]) + sum(len(R["wheel_" + q[0]][2]) for q in sheet["wheels"])
        for some in ((2,), (1, 2), (0, 1, 2)):                   # still over: the cabin and underside go through the coarse reducer, then trim, and the painted skin only at the farthest level. It tears whatever it touches
            if tris <= bud[lod] or some != (2,) and lod < (2 if some == (1, 2) else 3):
                break
            hit = lambda r: np.isin(group[r[3][r[2][:, 0]]], some); n = sum((1 if q == "body" else sum(w[0] == q[-1] for w in sheet["wheels"])) * int(hit(R[q]).sum()) for q in R); share = max((bud[lod] - tris + n) / max(n, 1) * .95, .12); k = "coarse"
            for q, r in R.items():
                h = hit(r); a, b = mesh.compact(*r[:2], r[2][~h], r[3]) if (~h).any() else None, whole_triangles(*mesh.sloppy((mesh.compact(*r[:2], r[2][h], r[3]), share))) if h.any() else None
                R[q] = a if b is None else b if a is None else tuple(np.concatenate([x, y + len(a[0]) if c == 2 else y]).astype(x.dtype) for c, (x, y) in enumerate(zip(a, b)))
            tris = count()
        if lod > 1 and kind in rare.KINDS and kind in SUPER:      # their lamps are thin rods and go first: a plate each keeps them lit at night
            R["body"] = far_lamps(R["body"], W["body"], idx, .020 if lod == 2 else .065); tris = count()
        info.append(tris); print(kind, lod, "x", k, tris, flush=True); cull.init(np.concatenate([whole, road]).astype(np.float32)); fused = []
        for n in ("body", "wheel_F", "wheel_R"):
            P, N, I, M = R[n]; at = [(np.zeros(3), 1)] if n == "body" else [(np.array(p), -1 if q[1] == "L" else 1) for q, p in sheet["wheels"].items() if q[0] == n[-1]]
            if not at or not len(I):
                continue
            nn = N / np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]; uv = letters(P, np.array(pal)[M], n)
            if n == "body":
                shade = ao.cast((P + nn * .002, nn, 3))
                paint = np.array([n[2:] in ("Paint", "Livery", "LiveryBox") for n in pal])[M] & (nn[:, 2] > -.5); shade = np.where(paint, np.clip(shade, 0, 1) ** .55, shade)      # one value per point: on a large panel a dark one smears over half a metre
            else:
                cull.init(P[I].astype(np.float32)); shade = ao.cast((P + nn * .002, nn, 5)); cull.init(np.concatenate([whole, road]).astype(np.float32))
            for p, s in at:
                Pc, Nc, U = P * [s, s, 1] + p + off, nn * [s, s, 1], uv * [1, -1] + [0, 1]; part = np.zeros(len(P), np.uint8); h = Pc[:, 2] / 3.6
                if n != "body":
                    c = p + off; U = np.tile([np.round(c[0] * 100) + c[2], -c[1]], (len(P), 1)); part[:] = PART["front" if n[-1] == "F" else "rear"]; h[:] = .06
                elif sheet["group"] in ("car", "super"):
                    left = P[:, 0] < 0; part[people[M]] = np.where(left == lhd, PART["driver"], PART["guest"])[people[M]]
                part[opt[M]] = PART["option"]
                fused.append((Pc, Nc, I, M, U, shade, part, h))
        if lod < 3 and sheet["group"] != "bike":                 # soft shade on the road, two triangles in the glass surface: no draw of its own. Green and alpha: half width / 3 m, half length / 10 m
            q = solid.reshape(-1, 3); y0, y1 = q[:, 1].min() + off[1], q[:, 1].max() + off[1]; w = sheet["W"] / 2; c = np.array([[-w, y0, .02], [w, y0, .02], [w, y1, .02], [-w, y1, .02]]); fused.append((c, np.tile([0., 0, 1], (4, 1)), np.array([[0, 1, 2], [0, 2, 3]]), np.full(4, idx["S:Under"]), np.array([[-1, 1], [1, 1], [1, -1], [-1, -1]], np.float32), np.full(4, w / 3), np.zeros(4, np.uint8), np.full(4, (y1 - y0) / 20)))
        b = np.cumsum([0] + [len(q[0]) for q in fused]); P, N, I, M, U, S, part, h = (np.concatenate([q[j] + (b[i] if j == 2 else 0) for i, q in enumerate(fused)]) for j in range(8)); prim = []; name = f"body_L{lod}"
        for g in (False, True):
            T = I[glass[M[I[:, 0]]] == g]
            if not len(T):
                continue
            u, J = np.unique(T.ravel(), return_inverse=True); col = np.stack([M[u], np.clip(S[u] * 255 + .5, 0, 255), part[u], np.clip(h[u] * 255 + .5, 0, 255)], 1).astype(np.uint8)
            prim.append(dict(attributes=dict(POSITION=G.acc((P[u] @ C3.T).astype(np.float32), "VEC3", 34962), NORMAL=G.acc((N[u] @ C3.T).astype(np.float32), "VEC3", 34962), TEXCOORD_0=G.acc(U[u].astype(np.float32), "VEC2", 34962), COLOR_0=G.acc(col, "VEC4", 34962, True)), indices=G.acc(J.ravel().astype(np.uint32), "SCALAR", 34963), material=G.material("glass" if g else "solid")))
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
    import traffic as tr, traffic_text, cv2, more, lines, rare
    allk = [k for k in tr.KINDS if not k.startswith("exotic")] + list(more.MORE) + list(SUPER) + list(rare.RARE); kinds = kinds or allk; os.makedirs(OUT, exist_ok=True); h = hashlib.sha256()
    for f in sorted(glob.glob(os.path.join(ROOT, "World", "traffic*.py")) + glob.glob(os.path.join(ROOT, "World", "supercars*.py")) + [os.path.join(HERE, x) for x in ("vehicles.py", "mesh.py", "cull.py", "ao.py", "pack.py", "more.py", "lines.py", "ready.py", "rare.py")]):
        h.update(open(f, "rb").read())
    key = h.hexdigest()[:16]; sf = os.path.join(OUT, "stamp.json"); stamp = json.load(open(sf)) if os.path.exists(sf) else {}
    json.dump(dict(materials=[dict(name=n, **v) for n, v in palette().items()], channels=CH, reach=REACH), open(os.path.join(OUT, "traffic.json"), "w")); cv2.imwrite(os.path.join(OUT, "text.png"), (np.clip(traffic_text.atlas()[::-1], 0, 1) * 255).astype(np.uint8))
    todo = [k for k in kinds if stamp.get(k) != key or not os.path.exists(os.path.join(OUT, k + ".glb"))]; print(len(kinds) - len(todo), "unchanged,", len(todo), "to make", flush=True); bad = 0
    with ProcessPoolExecutor(int(os.environ.get("P992_JOBS", 4))) as ex:
        for k, info, dt, n in ex.map(guarded, todo):
            if info is None:
                bad += 1; print("FAILED", k, n, flush=True); continue
            stamp[k] = key; json.dump(stamp, open(sf, "w")); print(f"{k}: {n} -> {info} triangles, {os.path.getsize(os.path.join(OUT, k + '.glb')) / 1e6:.1f} MB, {dt} s", flush=True)
    lines.marks(); lines.sheet([k for k in allk if stamp.get(k)]); sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
