"""python3 test_roadside.py [scene dir] [streets dir]: rails, lamps, signs, poles and wires on three stretches of the real drive with a stand-in road model (no city data needed).
Exit code 1 on failure. With a folder it also writes ground.glb and rows.json per stretch for godot/roadside_shot.gd. streets dir: take placement and assets from another copy (pictures of before)."""
import json, math, os, sys
import numpy as np, shapely
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union
HERE = os.path.dirname(os.path.abspath(__file__)); RUN = os.path.dirname(HERE); OUT = sys.argv[1] if len(sys.argv) > 1 else None; SRC = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else HERE; OLD = SRC != HERE
sys.path[:0] = [os.path.join(RUN, "worldgen"), SRC]
import wg_common as C, wg_net as N, wg_props
from streetmesh import glb
LINE = np.array(json.load(open(os.path.join(RUN, "director", "paths", "miami.json")))["line"])[:, [0, 2, 1]] * [1, -1, 1]; D = json.load(open(os.path.join(RUN, "worldgen", "districts", "miami.json")))

def link(name, p, ul, ur, lanes, kind, oneway, urban, bridge=False, wall=None, z=None):
    l = N.Link(); l.p, l.s = N.resample([tuple(q) for q in p], 4.); l.p = N.smooth(l.p); l.length = float(np.hypot(*np.diff(l.p, axis=0).T).sum()); l.s = np.r_[0, np.cumsum(np.hypot(*np.diff(l.p, axis=0).T))]; l.t = N.tangents(l.p); l.r = np.stack([l.t[:, 1], -l.t[:, 0]], 1); n = len(l.s)
    l.kind, l.name, l.oneway, l.bridge, l.urban, l.ways, l.id = kind, name, oneway, bridge, urban, ["w0"], "t%s%d_%d" % (name, *l.p[0].astype(int)); l.ul, l.ur = np.full(n, ul), np.full(n, ur); l.z = np.zeros(n) if z is None else np.full(n, z); l.poly = l.strip(l.ul, l.ur); l.prof = [(0, l.length, dict(lanes=lanes, ul=ul, ur=ur, pl=0, pr=0, w=lanes[0][1], n=len(lanes)), False)]
    if wall: l.wall = np.full(n, wall)
    return l
class Ground:
    seed = 992
    def __init__(s, links, sea):
        s.D, s.links, s.bridges = D, links, [l for l in links if l.bridge]; s.car = unary_union([l.poly for l in links]).buffer(1.25).buffer(-1.25); s.median = shapely.Polygon(); s.bridge_poly = unary_union([l.poly for l in s.bridges]) if s.bridges else shapely.Polygon()
        s.land = unary_union([LineString(l.p).buffer(sea) for l in links]); s.blds = [box(1e6, 1e6, 1e6 + 1, 1e6 + 1)]; s.ramps = np.zeros((0, 2)); s.juncs = [dict(id="none", area=box(2e6, 0, 2e6 + 1, 1), arms=[])]; s.cross = []
    def H(s, p): return np.full(np.asarray(p).shape[:-1], 1.5)
    def kerb_h(s, p): return np.full(np.asarray(p).shape[:-1], .15 if s.links[0].urban else 0.)
    def link(s, i): return next(l for l in s.links if l.id == i)
def cut(a, b): return LINE[int(a * 200):int(b * 200), :2]
def off(p, u): t = N.tangents(p); return p + np.stack([t[:, 1], -t[:, 0]], 1) * u
three = [(u, 3.6, 1) for u in (-3.6, 0., 3.6)]
def causeway(name, a, b, gap, wall, kind, inside=-6.4, outside=7.9): p = cut(a, b); q = off(p, 2 * inside - gap)[::-1]; return Ground([link(name, r, inside, outside, three, kind, True, False, wall=wall) for r in (p, q)], 30.)
def bridge(name, a, b): g = causeway(name, a, b, 6., None, "trunk"); [setattr(l, "bridge", True) or setattr(l, "z", np.full(len(l.s), 9.)) for l in g.links]; g.bridges = g.links; g.bridge_poly = g.car; g.land = shapely.Polygon(); return g
S = dict(km04=causeway("MacArthur Causeway", 4.30, 5.45, 1.6, 8.9, "trunk"), km22=causeway("Julia Tuttle Causeway", 22.60, 23.60, 9.5, None, "motorway", -7.2, 9.2), wires=Ground([link("Northwest 1st Place", cut(16.40, 17.40), -5.6, 5.6, [(-1.7, 3.2, -1), (1.7, 3.2, 1)], "tertiary", False, True)], 60.), bridge=bridge("MacArthur Causeway", 4.30, 4.80))
bad = 0
def check(name, ok, info=""): global bad; print("ok  " if ok else "FAIL", name, info); bad += not ok
for key, G in S.items():
    f = C.out("miami", "props.pkl"); keep = open(f, "rb").read() if os.path.exists(f) else None      # the city's own plan is not touched
    PR = wg_props.Props(G); I = PR.items; os.remove(f); keep and open(f, "wb").write(keep); n = {}
    for it in I: n[it[0]] = n.get(it[0], 0) + 1
    print(key, dict(sorted(n.items()))); pos = lambda *a: [(it, np.array(it[1][:2])) for it in I if it[0].startswith(a)]; lane = unary_union([l.strip(min(u - w / 2 for u, w, _ in l.prof[0][2]["lanes"]), max(u + w / 2 for u, w, _ in l.prof[0][2]["lanes"])) for l in G.links])
    if OUT:
        # the camera of the drive, 1.9 m over the road in the lane of the path; simple ground
        M = {}
        def strip(m, l, u0, u1, z0, z1=None, a=0., b=None):
            b, z1 = b or l.length, z0 if z1 is None else z1; s = np.unique(np.r_[a, l.s[(l.s > a) & (l.s < b)], b]); n, d, k = len(s), math.hypot(u1 - u0, z1 - z0), np.sign(u1 - u0) or 1.; r = l.at(s, 1.) - l.at(s, 0.); V = np.zeros((2 * n, 22), np.float32); i = np.arange(n - 1); L, o = M.setdefault(m, []), 0
            V[:, :2], V[:n, 2], V[n:, 2], V[:, 3:5], V[:, 5] = np.vstack([l.at(s, u0), l.at(s, u1)]), z0, z1, np.vstack([r, r]) * (z0 - z1) * k / d, abs(u1 - u0) / d; V[:, 6], V[n:, 7], V[:, 10:14] = np.r_[s, s], d, 1; o = sum(len(q[0]) for q in L); L.append((V, np.vstack([np.c_[i, i + n, i + 1], np.c_[i + 1, i + n, i + n + 1]]) + o))
        for l in G.links:
            wall = getattr(l, "wall", [None])[0]; z = float(l.z[0]) if l.bridge else 1.5; strip("road", l, l.ul[0] - (.9 if key == "km04" else 0), wall or l.ur[0], z); L = l.prof[0][2]["lanes"]
            if not l.bridge: strip("grass", l, l.ul[0] - 6, 30, z - .03)
            for e, c in ((L[0][0] - L[0][1] / 2, "yellow"), (L[-1][0] + L[-1][1] / 2, "white")): strip(c, l, e - .07, e + .07, z + .006)
            for u in ([L[0][0] + L[0][1] / 2, L[1][0] + L[1][1] / 2] if len(L) > 2 else []):
                for s in np.arange(3, l.length - 4, 12.2): strip("white", l, u - .07, u + .07, z + .006, a=s, b=s + 3.05)
            if key != "wires" and (wall or OLD or l.bridge):
                w = wall or l.ur[0] + (0 if l.bridge else .35); pr = [(0, -.1), (0, .08), (.17, .33), (.23, .95), (.41, .95), (.64, .33), (.65, -.3)]; [strip("wall", l, w + a[0], w + b[0], z + a[1], z + b[1]) for a, b in zip(pr, pr[1:])]
        d = os.path.join(OUT, key); os.makedirs(d, exist_ok=True); glb(d + "/ground.glb", {k: (np.vstack([q[0] for q in m]), np.vstack([q[1] for q in m]).astype(np.uint32)) for k, m in M.items()})
        if OLD:      # the lamps that wg_tiles.py used to add
            for l in G.links:
                r = C.rng(G.seed, l.id, "lamps")
                for s in np.arange(r.uniform(10, 40), l.length - 5, 52.) if not l.urban and not l.bridge else ():
                    h = l.heading(s); rt = np.array([h[1], -h[0]]); p = l.at(s, l.wall[0] + 1. if hasattr(l, "wall") else l.ur[0] + 1.5)
                    if PR.ok(p, .25, .5, .9): PR.put("lamp_cobra", p, -rt, r, .3, lean=.25)
        t0 = G.links[0]; tiles = []; By = {}
        for it in PR.items: By.setdefault((math.floor(it[1][0] / 256), math.floor(-it[1][1] / 256)), []).append(it)
        PR.by = By; tiles = [dict(x=i, y=j, lods=[PR.tile(i, j, k) for k in range(3)]) for i, j in By]; json.dump(dict(tiles=tiles, path=[[round(float(x), 3), round(float(t0.z[0]) if t0.bridge else 1.5, 3), round(float(-y), 3)] for x, y in t0.at(np.arange(0, t0.length, 1.), 3.6 if len(t0.prof[0][2]["lanes"]) > 2 else 1.7)]), open(d + "/rows.json", "w"))
    if OLD: continue
    solid = [it for it, p in pos("wbeam", "barrier", "lamp", "sign", "line_pole") if not it[0].endswith("_far")]; q = [it[0] for it in solid if lane.contains(Point(it[1][:2]))]; check(key + ": nothing in a lane", not q, q[:4])
    F = [p for it, p in pos("lamp")]; check(key + ": lamps along the road", len(F) >= (6 if key != "wires" else 0), len(F))
    lam = [float(np.array([math.cos(it[2] + math.pi / 2), math.sin(it[2] + math.pi / 2)]) @ (np.array(min(((LineString(l.p).distance(Point(p)), l.at(LineString(l.p).project(Point(p)))) for l in G.links), key=lambda v: v[0])[1]) - p)) for it, p in pos("lamp_c")]; check(key + ": arms reach over the road", all(v > 0 for v in lam))
    if key == "km04": B = np.array([p for _, p in pos("barrier_median") if not _[0].endswith("_far")]); gaps = np.sort(np.hypot(*np.diff(B, axis=0).T)); check("median barrier without holes", len(B) > 150 and (gaps > 6.4).sum() == 0, (len(B), gaps[-1:])); check("a cushion at each end", n.get("sand_barrels") == 2)
    if key in ("km04", "km22"): check(key + ": guide signs", sum(v for k, v in n.items() if k.startswith(("gantry", "sign_cantilever"))) >= 1)
    if key == "km22":
        R = [(it, p) for it, p in pos("wbeam_wood") if "_end" not in it[0]]; per = {}
        for it, p in R: per.setdefault(min(range(2), key=lambda i: G.links[i].poly.distance(Point(p))), []).append(p)
        check("rails on both sides of both roads", len(R) > 4 * 230 * .85, len(R)); check("starts of the rails", n.get("wbeam_wood_end_a") == 2 and n.get("wbeam_wood_end_b", 0) >= 2, (n.get("wbeam_wood_end_a"), n.get("wbeam_wood_end_b"))); check("far pieces", n.get("wbeam_far", 0) >= len(R) // 4 - 4, n.get("wbeam_far"))
    if key == "wires":
        poles = np.array([[*it[1]] for it, _ in pos("line_pole")]); e = []
        for it, p in pos("wire_span"): x = np.array([math.cos(it[2]), math.sin(it[2])]); tip = np.array([*(p + x * it[4] * math.cos(it[3][5])), it[1][2] + it[4] * math.sin(it[3][5])]); e.append(np.linalg.norm(poles - tip, axis=1).min())
        check("wires end at a pole", len(e) >= len(poles) - 2 and max(e) < .05, (len(poles), len(e), round(max(e), 3)))
sys.exit(bad > 0)
