"""Sides of the causeways and overhead lines, called by wg_props.Props: rails, median barrier, lamps, guide signs, small signs, poles and wires.
Rules in roadside_<slug>.json; a place without that file gets only the lamps along its fast roads. Every item is tested against the real road surface (PR.car), water and bridges."""
import json, math, os, numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree
HERE = os.path.dirname(os.path.abspath(__file__)); STEP = 3.81
yaw_to = lambda d: math.atan2(-d[0], d[1])
right = lambda h: np.array([h[1], -h[0]])
fast = lambda l: l.kind.replace("_link", "") in ("trunk", "motorway")

def rules(slug): p = os.path.join(HERE, f"roadside_{slug}.json"); return json.load(open(p)) if os.path.exists(p) else {}
def build(PR):
    """Everything outside the town streets. Order: what stands at a fixed place first, then what gives way."""
    G, Q = PR.G, rules(PR.G.D["slug"]); L = [l for l in G.links if fast(l) and not l.urban]
    guides(PR, Q, L); rails(PR, Q, L); median(PR, Q, L); lamps(PR, L); small_signs(PR, Q, L); lines(PR, Q)

def edge(l, s, side):
    """Offset of the paved edge or, where a concrete wall was measured, of its face."""
    return float(np.interp(s, l.s, l.wall)) if side > 0 and hasattr(l, "wall") else float(np.interp(s, l.s, l.ur if side > 0 else l.ul))
def item(PR, a, p, d, rng, z=None, scale=1., tilt=0., wear=None, state=.75, lean=0.):
    z = float(PR.G.H(np.asarray(p)[None])[0]) if z is None else z; q = np.radians(rng.normal(0, lean, 2)) if lean else (0., 0.)
    PR.items.append((a, (float(p[0]), float(p[1]), z), yaw_to(d), [state, round(float(rng.random()), 3), 0, round(float(rng.beta(2.4, 2.4)) if wear is None else wear, 3), round(float(q[0]), 4), round(float(q[1] + tilt), 4)], scale))
def claim(PR, p, r): PR.grid.setdefault((int(p[0] // 4), int(p[1] // 4)), []).append((p[0], p[1], r))
def deck(PR, g): return 1e9 if PR.keep.is_empty else PR.keep.distance(g)      # to the nearest bridge
def free(PR, p, room, off=3.): q = Point(p); return PR.car.distance(q) >= room and PR.land.contains(q) and deck(PR, q) >= off

def rails(PR, Q, L):
    """Steel rails. {"street": {"median": asset, "right": asset}}. Beside the grass of the median only when the other carriageway is near."""
    R = Q.get("rails", {}); rows = [l for l in L if not l.bridge and l.oneway]; tree = STRtree([LineString(l.p) for l in rows]) if rows else None; M = []
    for l in rows:
        for side, key in ((-1, "median"), (1, "right")):
            a = R.get(l.name, {}).get(key)
            if not a: continue
            for s in np.arange(STEP / 2 + .1, l.length - STEP / 2, STEP):
                h = l.heading(s); n = right(h) * side; p = l.at(s, edge(l, s, side) + side * .50); ends = [p + h * k for k in (-1.9, 1.9)]      # n points away from the road
                if not all(free(PR, q, .22) for q in (p, *ends)): continue
                if side < 0 and not any(rows[i] is not l and LineString(rows[i].p).distance(Point(p)) < 24 and rows[i].heading(rows[i].length / 2) @ h < 0 for i in tree.query(Point(p).buffer(24))): continue
                M.append((a, p, -n, h, side, l))
    if not M: return
    P = np.array([m[1] for m in M]); T = cKDTree(P); H = np.array([m[3] for m in M])
    for i, (a, p, d, h, side, l) in enumerate(M):
        rng = PR.rng(l.id, "rail", i); item(PR, a, p, d, rng, float(PR.G.H(p[None])[0]) + .01); claim(PR, p, .3); near = [j for j in T.query_ball_point(p, STEP * 1.6) if j != i and M[j][2] @ d > .9]
        if not any((P[j] - p) @ h < -1.5 for j in near):       # the traffic meets the rail here
            e = p - h * STEP / 2; tip = e - h * 3.6
            if all(free(PR, q, .1, 1.) for q in (e, (e + tip) / 2, tip)): item(PR, a + ("_end_a" if side < 0 else "_end_b"), e, d, rng)
    # one long piece for every four, shown only by the far levels of a tile
    done = np.zeros(len(M), bool)
    for i, (a, p, d, h, side, l) in enumerate(M):
        if done[i]: continue
        run = [j for j in T.query_ball_point(p + h * STEP * 1.5, STEP * 1.8) if not done[j] and M[j][2] @ d > .95 and abs((P[j] - p) @ d) < .8 and -.5 < (P[j] - p) @ h < STEP * 3.3]; done[run] = True; done[i] = True
        if len(run) >= 2: item(PR, "wbeam_far", P[run].mean(0), d, PR.rng(l.id, "far", i), scale=1.)

def median(PR, Q, L):
    """Concrete between the carriageways where the gap is paved or too narrow for grass and rails."""
    names = Q.get("median_barrier", []); rows = [l for l in L if l.name in names and not l.bridge and l.oneway]; ln = [LineString(l.p) for l in rows]; tree = STRtree(ln) if rows else None; lane = lambda l, s: min(((-u if rev else u) - w / 2 for a, b, p, rev in l.prof if a - .1 <= s <= b + .1 for u, w, d in p["lanes"]), default=float(np.interp(s, l.s, l.ul)) + .6); M = []
    for i, l in enumerate(rows):
        s, last = 3.05 - 6.1, None
        while True:
            s += 6.1 if last is None else 6.1 * 6.1 / max(5., math.hypot(*(l.at(s + 6.1, last[1]) - last[0])))      # in a bend the middle is longer or shorter than the road's own line
            if s > l.length - 3: break
            h = l.heading(s); q = l.at(s, float(np.interp(s, l.s, l.ul))); best = None
            for j in tree.query(Point(q).buffer(9)):
                m = rows[j]
                if j <= i or m.heading(m.length / 2) @ h > -.8: continue
                t = ln[j].project(Point(q))
                if not 3 < t < m.length - 3: continue
                g = float(np.interp(t, m.s, m.ul)) - float((q - m.at(t)) @ right(m.heading(t))); best = min(best, (g, j, t)) if best else (g, j, t)
            if not best or not -.6 < best[0] < 2.6: last = None; continue
            g, j, t = best; u = float(np.interp(s, l.s, l.ul)) - g / 2; room = lane(l, s) - u; other = lane(rows[j], t) - (float(np.interp(t, rows[j].s, rows[j].ul)) - g / 2)
            if min(room, other) < .62 or deck(PR, Point(l.at(s, u))) < 3.2 or any(math.hypot(*(l.at(s, u) - x[0])) < 3 for x in M[-3:]): last = None; continue
            M.append((l.at(s, u), h, l)); last = (M[-1][0], u)
    if not M: return
    P = np.array([m[0] for m in M]); T = cKDTree(P)
    for i, (p, h, l) in enumerate(M):
        rng = PR.rng(l.id, "median", i); item(PR, "barrier_median", p, right(h), rng, lean=0.); claim(PR, p, .4); near = [j for j in T.query_ball_point(p, 9) if j != i]
        for k in (1, -1):
            if not any((P[j] - p) @ h * k > 3 for j in near): e = p + h * k * 3.3; item(PR, "sand_barrels", e, -right(h) * k, rng)      # +x of the row leads away from the wall
        if i % 4 == 0 and len(near): item(PR, "barrier_median_far", p, right(h), rng)

def lamps(PR, L):
    """One arm, far apart, behind the barrier or the rail; on a bridge they rise out of the parapet."""
    for l in L:
        if l.kind.endswith("_link") or l.length < 40: continue
        rng = PR.rng(l.id, "lamps")
        for s in np.arange(rng.uniform(10, 40), l.length - 5, 52.):
            h = l.heading(s); rt = right(h)
            if l.bridge:
                p = l.at(s, float(np.interp(s, l.s, l.ur)) + .21)
                if deck(PR, Point(p)) < .1 or deck(PR, Point(p + rt * .9)) < .5 or PR.car.distance(Point(p + rt * .9)) < .5: continue      # another deck joins here: no parapet to stand on
                item(PR, "lamp_causeway", p, -rt, rng, z=float(np.interp(s, l.s, l.z)) + .05, lean=.2); continue
            for back in ((1.15, 1.9, 2.8) if hasattr(l, "wall") else (1.35, 2., 2.8)):
                p = l.at(s, edge(l, s, 1) + back)
                if PR.ok(p, .25, .5, .7): PR.put("lamp_causeway", p, -rt, rng, .3, lean=.25); break

def place_at(PR, km, L):
    """Link, position and heading under a kilometre of the set drive."""
    import wg_common as C
    line = C.path_line(PR.G.D)
    if line is None: return None
    p = np.array(line.interpolate(km * 1000).coords[0][:2]); q = np.array(line.interpolate(km * 1000 + 5).coords[0][:2]); way = (q - p) / max(1e-6, np.hypot(*(q - p))); best = None
    for l in L:
        g = LineString(l.p); d = g.distance(Point(p))
        if d < 12 and l.oneway and not l.bridge:
            s = g.project(Point(p))
            if l.heading(s) @ way > .8 and (best is None or d < best[0]): best = (d, l, s)
    return best and best[1:]

def guides(PR, Q, L):
    """Big green signs: over the whole carriageway where both posts find ground, else on one post. "km" is measured along the set drive; "other" puts it over the opposite carriageway, whose back we see."""
    for q in Q.get("guides", []):
        for off in (0, 12, -12, 25, -25, 45, -45, 70, -70):
            f = place_at(PR, q["km"] + off / 1000, L)
            if not f: continue
            l, s = f; h = l.heading(s); rng = PR.rng("guide", q["km"]); done = False
            if q.get("other"):
                c = [m for m in L if m.oneway and not m.bridge and m.name == l.name and m.heading(m.length / 2) @ h < -.8 and LineString(m.p).distance(Point(l.at(s))) < 45]
                if not c: continue
                l = min(c, key=lambda m: LineString(m.p).distance(Point(l.at(s)))); s = LineString(l.p).project(Point(f[0].at(s))); h = l.heading(s)
                if not 5 < s < l.length - 5: continue
            rt = right(h)
            for back in (1.3, 1.9, 2.6, 3.4):
                p = l.at(s, edge(l, s, 1) + back)
                if not (free(PR, p, .75, 4) and PR.house(p) > 1.): continue
                for a in q["assets"]:
                    if a.startswith("gantry"):
                        w = float(a.rsplit("_", 1)[1]); e = p - rt * w
                        if not free(PR, e, .75, 4) or abs(float(PR.G.H(e[None])[0] - PR.G.H(p[None])[0])) > .7: continue
                        claim(PR, e, 1.)
                    item(PR, a, p, -h, rng); claim(PR, p, 1.); done = True; break
                if done: break
            if done: break

def small_signs(PR, Q, L):
    """Speed limits, distance posts and the like behind the barrier, reading toward the traffic."""
    for l in L:
        if l.bridge or not l.oneway or l.kind.endswith("_link"): continue
        for q in Q.get("signs", []):
            if l.name not in q["on"]: continue
            rng = PR.rng(l.id, q["asset"])
            for s in np.arange(rng.uniform(.2, .8) * q["every"], l.length - 6, q["every"]):
                h = l.heading(s)
                for back in (.95, 1.5, 2.2):
                    p = l.at(s, edge(l, s, 1) + back)
                    if PR.ok(p, .15, .5, .5): PR.put(q["asset"], p, -h, rng, .2, lean=.9); break

def lines(PR, Q):
    """Poles on the same side of a street from end to end, and the wires between them. Streets by name: {"side": [x, y] direction in which the pole side lies, "step": m, "poles": [assets]}"""
    from shapely.geometry import Point as Pt
    G, N = PR.G, []
    for l in G.links:
        W = Q.get("lines", {}).get(l.name)
        if not W or l.bridge or l.kind == "service" or l.kind.endswith("_link"): continue
        side = np.array(W["side"], float); n = max(1, round(l.length / W["step"])); rng = PR.rng(l.id, "line")
        for k in range(n):
            s0 = (k + .5) * l.length / n
            for t in (0, 1.5, -1.5, 3, -3, 5, -5, 8, -8):
                s = s0 + t
                if not 1 < s < l.length - 1: continue
                h = l.heading(s); rt = right(h); sd = 1 if rt @ side > 0 else -1; p = l.at(s, (float(np.interp(s, l.s, l.ur if sd > 0 else l.ul))) + sd * .55); d = -rt * sd
                if PR.jt.geometries[PR.jt.nearest(Pt(p))].distance(Pt(p)) < 2.5 or not PR.ok(p, .2, .35, .2, .9): continue
                a = W["poles"][int(rng.integers(len(W["poles"])))]; z = float(G.H(p[None])[0] + G.kerb_h(p[None])[0]); item(PR, a, p, d, rng, z, lean=.35); claim(PR, p, .3); N.append((p, d, z, l.name)); break
    if len(N) < 2: return
    P = np.array([q[0] for q in N]); T = cKDTree(P)
    for i, (p, d, z, name) in enumerate(N):
        x = np.array([d[1], -d[0]]); best = None                   # local +x of the pole: along the street
        for j in T.query_ball_point(p, 58):
            v = P[j] - p; w = float(v @ x)
            if j == i or w < 8 or abs(float(v @ d)) > .16 * w or N[j][1] @ d < .9: continue
            if best is None or w < best[0]: best = (w, j)
        if not best: continue
        v = P[best[1]] - p; n = float(np.hypot(*v)); y = np.array([-v[1], v[0]]) / n; dz = N[best[1]][2] - z; item(PR, "wire_span", p, y, PR.rng(name, "wire", i), z, scale=math.hypot(n, dz), tilt=math.atan2(dz, n), wear=.5)
