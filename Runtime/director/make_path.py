"""One set path per place: way points (paths/points.json) -> shortest legal drive through them -> paths/<slug>.json.  python3 make_path.py miami
A way point is [lat, lon, street name part, heading in degrees or null, landmark or ""]. Weights keep it off dull roads and off roads it has already used."""
import collections, hashlib, html, json, math, os, struct, sys
import numpy as np
from osm_prep import OUT, PLACES, proj, tour_line
HERE = os.path.dirname(os.path.abspath(__file__))


class Graph:
    def __init__(s, slug):
        b = open(f"{OUT}/{slug}.p9g", "rb").read(); k = struct.unpack("<I", b[8:12])[0]; s.m = json.loads(b[12:12 + k]); o = 12 + k
        for a, t, c, f in s.m["layout"]: setattr(s, a, np.frombuffer(b, {"f": "<f4", "i": "<i4", "b": "u1"}[t], c, o + f))
        s.F = s.m["flags"]; s.ne = s.m["edges"]

    def name(s, e): return html.unescape(s.m["names"][s.edge_name[e]])

    def line(s, e, lane=None):
        n = s.edge_lanes[e]; l = s.edge_lane0[e] + (n // 2 if lane is None else lane); a, c = s.lane_p0[l], s.lane_pn[l]; return np.c_[s.px[a:a + c], s.py[a:a + c], s.pz[a:a + c]].astype(float)


def _open_plan(G, route):
    """The same for a stretch with a beginning and an end: (turns between its roads, places where a lane change has little room)."""
    n = len(route); need = lambda L, d: 0 if not d else d * (0.3 + 40.0 / max(L, 1)) + (200.0 if L < 25 + 32 * d else 0); val = np.zeros(int(G.edge_lanes[route[-1]])); pick = [None] * n
    for k in range(n - 2, -1, -1):
        e, nx = route[k], route[k + 1]; l0, m, L = int(G.edge_lane0[e]), int(G.edge_lanes[e]), float(G.edge_len[e]); best = []
        for l in range(l0, l0 + m):
            c = [(float(val[G.conn_to[q] - G.edge_lane0[nx]]) + (.05 if G.conn_dir[q] else 0), int(q)) for q in range(G.lane_conn0[l], G.lane_conn0[l + 1]) if G.lane_edge[G.conn_to[q]] == nx]; best.append(min(c) if c else (1e6, -1))
        pick[k] = best; val = np.array([min(best[j][0] + need(L, abs(i - j)) for j in range(m)) for i in range(m)])
    out, where, lane = [], [], None
    for k in range(n - 1):
        L = float(G.edge_len[route[k]]); m = len(pick[k]); j = min(range(m), key=lambda j: pick[k][j][0] + (0 if lane is None else need(L, abs(j - lane))))
        if lane is not None and j != lane and L < 25 + 32 * abs(j - lane): where.append(k)
        q = pick[k][j][1]; out.append(q); assert q >= 0, G.name(route[k]); lane = int(G.conn_to[q] - G.edge_lane0[route[k + 1]])
    return out, where


def lane_plan(G, route, closed=True):
    """For every road of the closed route the turn to take into the next one, so that lane changes are few and have room. Worked out backwards round the ring twice."""
    if not closed: return _open_plan(G, route)
    n = len(route); val = np.zeros(int(G.edge_lanes[route[0]])); pick = [None] * n; tight = 0
    for k in range(2 * n - 1, -1, -1):
        e, nx = route[k % n], route[(k + 1) % n]; l0, m = int(G.edge_lane0[e]), int(G.edge_lanes[e]); L = float(G.edge_len[e]); best = []
        for l in range(l0, l0 + m):
            c = [(float(val[G.conn_to[q] - G.edge_lane0[nx]]) + (.05 if G.conn_dir[q] else 0), int(q)) for q in range(G.lane_conn0[l], G.lane_conn0[l + 1]) if G.lane_edge[G.conn_to[q]] == nx]
            best.append(min(c) if c else (1e6, -1))
        need = lambda d: 0 if not d else d * (0.3 + 40.0 / max(L, 1)) + (200.0 if L < 25 + 32 * d else 0)
        val = np.array([min(best[j][0] + need(abs(i - j)) for j in range(m)) for i in range(m)]); val -= val.min() if k >= n else 0; pick[k % n] = best
    lane, out, where = None, [], []
    for r in range(2):                                        # forwards, along the lanes the car will really be in
        out = []
        for k in range(n):
            e, L = route[k], float(G.edge_len[route[k]]); m = len(pick[k]); lane = min(m - 1, m // 2) if lane is None else lane
            j = min(range(m), key=lambda j: pick[k][j][0] + (0 if j == lane else abs(j - lane) * (0.3 + 40.0 / max(L, 1)) + (200.0 if L < 25 + 32 * abs(j - lane) else 0)))
            if j != lane and L < 25 + 32 * abs(j - lane): tight += r; where += [k] * r
            q = pick[k][j][1]; assert q >= 0, G.name(e); out.append(q); lane = int(G.conn_to[q] - G.edge_lane0[route[(k + 1) % n]])
    return out, where


def match(G, pt, T, mul=None):
    x, y = T.transform(pt[1], pt[0]); best = (1e9, -1)
    for e in range(G.ne):
        if mul is not None and mul[e] > 1: continue
        if G.edge_flags[e] & (G.F["portal_out"] | G.F["portal_in"]) or (pt[2] and pt[2].lower() not in G.name(e).lower()): continue
        q = G.line(e); d = np.hypot(q[:, 0] - x, q[:, 2] + y); i = int(d.argmin())
        if d[i] > 400: continue
        v = q[-1] - q[0]; h = math.degrees(math.atan2(v[0], -v[2])) % 360; off = abs((h - pt[3] + 180) % 360 - 180) if pt[3] is not None else 0
        if off < 60: best = min(best, (d[i] + off * .2, e))
    return best


PACE = {"cruise": .8, "city": .88, "flow": 1.08, "pull": 1.3} # share of the usual speed the Porsche really covers there between two lamps (director/world_director.gd PACE, bursts and getting away included): the green wave runs with it


def lane_room(G, route):
    """For every lane along the closed drive: metres (up to 4000) one can stay in it, going straight on, before the drive needs another lane."""
    n = len(route); R = [None] * n; nxt = np.zeros(int(G.edge_lanes[route[0]]))
    for k in range(3 * n - 1, -1, -1):
        e, nx = route[k % n], route[(k + 1) % n]; l0 = int(G.edge_lane0[e]); out = []
        for l in range(l0, l0 + int(G.edge_lanes[e])):
            c = [float(nxt[int(G.conn_to[q] - G.edge_lane0[nx])]) for q in range(G.lane_conn0[l], G.lane_conn0[l + 1]) if G.lane_edge[G.conn_to[q]] == nx]; out.append(min(4000.0, float(G.lane_len[l]) + (max(c) if c else 0.0)))
        nxt = np.array(out); R[k % n] = [round(x) for x in out]
    return R


def stretches(G, spec, route, L, s):
    """How each part of the drive is driven: "cruise" slow and looking around, "city" as the traffic goes, "flow" brisk, "pull" open road with hard acceleration."""
    out = []
    for k, e in enumerate(route):
        nm = G.name(e) or (out[-1]["street"] if out else ""); style = next((st for st, names in spec.get("pace", {}).items() if any(x in nm for x in names)), "city")
        if style == "pull" and (G.edge_class[e] >= 6 or G.edge_speed[e] < 14): style = "flow"
        if not out or out[-1]["style"] != style or out[-1]["street"] != nm: out.append({"from_m": L[k], "street": nm, "style": style, "first": k})
        out[-1]["to_m"] = L[k + 1] if k + 1 < len(L) else round(s, 1)
    return out


def drive_line(G, route, turns, before=None):
    """The line really driven: road, sliding over to the lane it leaves by, then the turn through the junction. turns[k] leads out of route[k]; before = the turn that leads into the first road (else the last one: a closed drive)."""
    P, at, jumps = [], [], []; n = len(route); NL = G.m["lanes"]
    def lane_line(l): a, c = G.lane_p0[l], G.lane_pn[l]; return np.c_[G.px[a:a + c], G.py[a:a + c], G.pz[a:a + c]].astype(float)
    for k in range(n):
        a, b = int(G.conn_to[turns[k - 1] if k or before is None else before]), int(G.conn_from[turns[k]]); q = lane_line(b)
        if a != b:
            p = lane_line(a); t = np.linspace(0, 1, max(len(p), len(q))); f = lambda x: np.stack([np.interp(t, np.linspace(0, 1, len(x)), x[:, i]) for i in range(3)], -1); w = np.clip((t - .15) / .7, 0, 1); w = (w * w * (3 - 2 * w))[:, None]; q = f(p) * (1 - w) + f(q) * w
        at.append(sum(len(x) for x in P)); P += [q, lane_line(NL + turns[k])] if not G.conn_jump[turns[k]] else [q]
        if G.conn_jump[turns[k]]: jumps.append(sum(len(x) for x in P))
    P = np.concatenate(P); d = np.hypot(*np.diff(P[:, [0, 2]], axis=0).T); d[[j - 1 for j in jumps if j - 1 < len(d)]] = 0.0; cum = np.r_[0, np.cumsum(d)] + np.arange(len(P)) * 1e-6; L = [round(float(cum[i]), 1) for i in at]; s = float(cum[-1]); t = np.arange(0, s, 5.0); A = np.stack([np.interp(t, cum, P[:, i]) for i in range(3)], -1); assert d.max() < 12, ("gap", d.max())
    return A.round(2).tolist(), A, t, L, s, jumps


def branches(G, T, spec, route, turns, at, total):
    """Short other ways that leave the set drive and come back to it, one per entry of "branches": name and way points. The place to leave and to come back is looked for."""
    import heapq
    on = {e: k for k, e in reversed(list(enumerate(route)))}; back = [[] for _ in range(G.ne)]; out = []; far = np.array([bool(f & (G.F["portal_out"] | G.F["portal_in"])) for f in G.edge_flags]); cost = G.edge_len / G.edge_speed + 1.0 + np.where(G.edge_class >= 10, 4.0, 0.0); used = set()
    for e in range(G.ne):
        for i in range(G.eadj0[e], G.eadj0[e + 1]): back[int(G.eadj[i])].append((e, int(G.eadj_turn[i])))
    ahead = lambda e: [(int(G.eadj[i]), int(G.eadj_turn[i])) for i in range(G.eadj0[e], G.eadj0[e + 1])]; tc = [0, 3, 6, 400]
    def reach(start, nb, own=None):                           # over roads that are not part of the drive; ends = where it touches the drive
        D, P, Q, ends = {start: 0.0}, {}, [(0.0, start)], {}
        while Q:
            q, e = heapq.heappop(Q)
            if q > D[e] or q > 700: continue
            for x, t in nb(e):
                c = q + tc[t] + float(cost[x])
                if x in on:
                    if c < ends.get(x, (1e9,))[0]: ends[x] = (c, e)
                    continue
                if far[x] or x in used: continue
                if c < D.get(x, 1e18): D[x] = c; P[x] = e; heapq.heappush(Q, (c, x))
        return D, P, ends
    def turn_for(a, b, lane=None):                            # the turn between two roads, near a wanted lane
        c = [q for l in range(G.edge_lane0[a], G.edge_lane0[a] + G.edge_lanes[a]) for q in range(G.lane_conn0[l], G.lane_conn0[l + 1]) if G.lane_edge[G.conn_to[q]] == b]; return min(c, key=lambda q: abs(int(G.conn_from[q]) - lane) if lane is not None else 0)
    room = lambda e, a, b: a == b or float(G.edge_len[e]) >= 25 + 32 * abs(a - b)
    for br in spec.get("branches", []):
        V = [match(G, p, T)[1] for p in br["points"]]; assert min(V) >= 0, br["name"]; V = [v for i, v in enumerate(V) if not i or v != V[i - 1]]
        if any(v in on for v in V): print("   branch", br["name"], "way point on the drive itself:", [G.name(v) for v in V if v in on]); continue
        _, P0, E0 = reach(V[0], lambda e: back[e]); _, P1, E1 = reach(V[-1], ahead); mid = [V[0]]; ok = True
        for a, b in zip(V, V[1:]):
            D, P, _ = reach(a, ahead)
            if b not in P: ok = False; break
            r = [b]
            while r[-1] != a: r.append(P[r[-1]])
            mid += r[::-1][1:]
        best = None; inner = sum(float(G.edge_len[e]) for e in mid)
        for x, (c0, e0) in E0.items():
            for y, (c1, e1) in E1.items():
                i, k = on[x], on[y]
                if not ok or k <= i + 1: continue
                cut = at[k] - at[i]
                own = 10.0 * (c0 + c1) + inner; score = c0 + c1 + 0.03 * abs(cut - own)      # comes back about as far along the drive as it is long itself
                if cut > br.get("replaces_m", 9000) or best and best[0] <= score: continue
                r = [e0]
                while r[-1] != V[0]: r.append(P0[r[-1]])
                z = [e1]
                while z[-1] != V[-1]: z.append(P1[z[-1]])
                r = r + mid[1:] + z[::-1][1:]
                if len(set(r)) < len(r): continue
                ring = [route[i]] + r + [route[k]]; rest = route[k + 1:k + 5]; lp, tight = lane_plan(G, ring + rest, closed=False); lp = lp[:len(ring) - 1]
                a0, b1 = int(G.conn_to[turns[i - 1]]), int(G.conn_from[turns[k]])
                if not room(route[i], a0, int(G.conn_from[lp[0]])) or not room(route[k], int(G.conn_to[lp[-1]]), b1) or any(t < len(ring) - 1 for t in tight): continue
                best = (score, i, k, r, lp, cut)
        if best is None: print("   branch", br["name"], "finds no way out and back"); continue
        _, i, k, r, lp, cut = best; pts, A, _, _, s, _ = drive_line(G, r, lp[1:], lp[0]); used.update(r); st = []
        for e in r:
            if G.name(e) and (not st or st[-1] != G.name(e)): st.append(G.name(e))
        out.append(dict(name=br["name"], leaves=i, joins=k, leaves_m=at[i], joins_m=at[k], length_m=round(s), replaces_m=round(cut), edges=r, turns=lp, streets=st, osm_ways=[int(G.edge_way_hi[e]) << 24 | int(G.edge_way_lo[e]) for e in r], tiles=list(dict.fromkeys((int(x // 256), int(z // 256)) for x, _, z in pts)), line=pts)); print(f"   branch {br['name']}: leaves at {at[i] / 1000:.1f} km, back at {at[k] / 1000:.1f} km, {s / 1000:.1f} km instead of {cut / 1000:.1f}:", " > ".join(st)[:200])
    return out


def build(slug, spec, pen=None, tries=0):
    import heapq
    from pyproj import Transformer
    pen = pen or {}; base_slug = slug.split(".")[0]; G = Graph(base_slug); T = Transformer.from_crs(4326, proj(base_slug), always_xy=True); W = []      # "swiss-alps.winter" is a second drive on the graph of swiss-alps
    if spec.get("tour"):                                      # way points every so many metres along the long drive
        L = np.array(tour_line(slug)); c = math.cos(math.radians(L[:, 0].mean())); K = np.c_[L[:, 1] * c, L[:, 0]] * 111200; K = K[np.r_[True, np.hypot(*np.diff(K, axis=0).T) > 1]]; d = np.r_[0, np.cumsum(np.hypot(*np.diff(K, axis=0).T))]; spec["points"] = []
        for x in np.arange(60, d[-1] - 60, spec["tour"]):
            a, b, m = ([np.interp(y, d, K[:, i]) for i in (0, 1)] for y in (x - 25, x + 25, x)); spec["points"].append([m[1] / 111200, m[0] / 111200 / c, "", math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) % 360, ""])
    mul = None
    if spec.get("tour"):
        from scipy.spatial import cKDTree
        L = np.array(tour_line(slug)); K = np.stack(T.transform(L[:, 1], L[:, 0]), -1); K = K[np.r_[True, np.hypot(*np.diff(K, axis=0).T) > .5]]; d = np.r_[0, np.cumsum(np.hypot(*np.diff(K, axis=0).T))]; t = np.arange(0, d[-1], 4.0); K = np.c_[np.interp(t, d, K[:, 0]), np.interp(t, d, K[:, 1])]; H = np.gradient(K, axis=0); H /= np.maximum(np.hypot(*H.T), 1e-6)[:, None]; tr = cKDTree(K); mul = np.ones(G.ne)
        for e in range(G.ne):
            q = G.line(e)[:, [0, 2]] * [1, -1]; v = q[-1] - q[0]; v = v / max(np.hypot(*v), 1e-6); m = [q[len(q) * i // 4] for i in (1, 2, 3)]; near = tr.query_ball_point(m, 16 if G.edge_speed[e] < 17 else 24); ok = sum(any(H[y] @ v > .7 for y in x) for x in near); mul[e] = 1.0 if ok >= 2 else 3.0 if ok or G.edge_len[e] < 25 else 9.0
    far = 0; SW = []
    for p in spec["points"]:
        d, e = match(G, p, T, mul)
        if e < 0 and spec.get("tour"): continue
        if e < 0: raise SystemExit(f"{slug}: no road fits {p}")
        far += d > 25
        if not spec.get("tour") or d > 25: print(f"   {p[2] or 'tour':24s} off by {d:5.0f} m -> {G.name(e)}")
        if spec.get("tour") and d > 60: continue
        if spec.get("tour") and e in spec.get("skip", ()): continue
        if any(x in G.name(e) for x in spec.get("avoid", [])): continue
        if not W or W[-1] != e: W.append(e); SW.append(len(SW) if not spec.get("tour") else spec["points"].index(p) * spec["tour"])
    sig = np.array([bool(f & G.F["signal_end"]) for f in G.edge_flags]); cls = G.edge_class; used = collections.Counter(); route = [W[0]]
    base = G.edge_len / G.edge_speed + 12.0 * sig; base = base * np.where(cls >= 10, 1.8, 1.0) * np.where(G.edge_flags & (G.F["scenic"] | G.F["waterfront"]) > 0, .75, 1.0) * np.where(np.array([bool(G.edge_flags[e] & (G.F["portal_out"] | G.F["portal_in"])) for e in range(G.ne)]), 50, 1)
    if spec.get("tour"):                                      # stay on the drive: roads away from its line, or crossing it, cost much more
        base = G.edge_len / G.edge_speed * mul + 1.0
    base = base * np.where(np.array([bool(f & (G.F["portal_out"] | G.F["portal_in"])) for f in G.edge_flags]), 1e-3 if spec.get("tunnel") else 1e6, 1); base = base * np.where([any(x and x in G.name(e) for x in spec.get("avoid", [])) for e in range(G.ne)], 60, 1)
    if os.path.exists(f"{HERE}/paths/{slug}.json"):           # a path that is already published stays where it is: the world is built along it
        old = spec["old"] = set(json.load(open(f"{HERE}/paths/{slug}.json"))["osm_ways"]); base = base * np.array([0.35 if (int(G.edge_way_hi[e]) << 24 | int(G.edge_way_lo[e])) in old else 1.0 for e in range(G.ne)])
    queue = list(zip(W, SW))[1:] + [(W[0], 1e9)]; a, sa = W[0], SW[0]; dropped = 0; k = -1
    while queue:
        b, sb = queue.pop(0); k += 1
        if b == a: continue
        D, P, Q, done = {a: 0.0}, {}, [(0.0, a)], set()
        while Q:
            q, e = heapq.heappop(Q)
            if e == b and e != a: break
            if e in done: continue
            done.add(e)
            for i in range(G.eadj0[e], G.eadj0[e + 1]):
                n = int(G.eadj[i]); c = q + float(base[n]) * (1 + (0.5 if spec.get("tour") else 3) * used[n]) + [0, 3, 6, 60][G.eadj_turn[i]] + pen.get((e, n), 0)
                if c < D.get(n, 1e18): D[n] = c; P[n] = e; heapq.heappush(Q, (c, n))
        if b not in P:
            if spec.get("tour") and queue: dropped += 1; continue
            raise SystemExit(f"no legal way to {G.name(b)}")
        r = [b]
        while r[-1] != a: r.append(P[r[-1]])
        r = r[::-1][1:]
        if spec.get("tour") and queue and sum(float(G.edge_len[e]) for e in r) > 1.7 * (sb - sa) + 400: dropped += 1; continue
        route += r; used.update(r); a, sa = b, sb
    if dropped: print("   way points dropped:", dropped)
    route = [int(e) for e in route[:-1]]                                     # closed: the last road leads into the first
    turns, tight = lane_plan(G, route); print("   lane changes with little room:", [G.name(route[k]) for k in tight])
    km = sum(float(G.edge_len[e]) for e in route) / 1000; spec.setdefault("tried", []).append((len(tight), km, route, turns))
    if len(tight) == 1 and not tries and len(spec.get("old", ()) - {int(G.edge_way_hi[e]) << 24 | int(G.edge_way_lo[e]) for e in route}) < 2: tight = []; spec["tried"][-1] = (0, km, route, turns)      # the published way; the car waits there for its lane
    if tight and tries < 10:                                  # another way round the places where a lane change has no room
        for k in tight: pen[route[k - 1], route[k]] = pen.get((route[k - 1], route[k]), 0) + 150; pen[route[k], route[(k + 1) % len(route)]] = pen.get((route[k], route[(k + 1) % len(route)]), 0) + 100
        return build(slug, spec, pen, tries + 1)
    ok = [t for t in spec["tried"] if t[1] < 1.08 * min(x[1] for x in spec["tried"])]; nt, km, route, turns = min(ok, key=lambda t: t[:2]); print("   chosen: lane changes with little room", nt, "roads km", round(km, 1))
    n = len(route); pts, A, cum, L, s, jumps = drive_line(G, route, turns); st = []
    for e, z in zip(route, L):
        nm = G.name(e)
        if not st or st[-1]["street"] != nm: st.append({"from_m": z, "street": nm})
    wave, t0 = {}, 0.0                                        # green wave: each signal's green starts just before a car at ordinary pace gets there
    cyc = float(G.m["cycle"])
    for k, e in enumerate(route):
        t0 += (L[k + 1] - L[k] if k + 1 < len(route) else s - L[k]) / (float(G.edge_speed[e]) * PACE.get(next((st for st, names in spec.get("pace", {}).items() if any(x in G.name(e) for x in names)), "city"), .74)); c = turns[k]; j = int(G.conn_tls[c])
        if G.conn_dir[c]: t0 += 3.0
        if j < 0 or j in wave: continue
        m = int(G.tls_phases[j]); du = G.phase_dur[G.tls_phase0[j]:][:m].astype(float); stt = [int(G.tls_states[G.tls_state0[j] + x * G.tls_links[j] + G.conn_link[c]]) for x in range(m)]; g = next((x for x in range(m) if stt[x] >= 2 and stt[x - 1] < 2), 0)
        wave[j] = round(float((du[:g].sum() + min(4.0, du[g] * .3) - t0) % cyc), 2)
    joins = [round(float(cum_p), 1) for cum_p in [L[(k + 1) % n] if k + 1 < n else s for k in range(n) if G.conn_jump[turns[k]]]]
    marks = []
    for la, lo, nm in spec.get("landmarks", []):
        x, y = T.transform(lo, la); d = np.hypot(A[:, 0] - x, A[:, 2] + y)
        for i in np.flatnonzero((d < 600) & (d == [d[max(0, j - 60):j + 60].min() for j in range(len(d))]))[:3]:
            v = A[min(i + 2, len(A) - 1)] - A[max(i - 2, 0)]; w = np.array([x, -y]) - A[i][[0, 2]]; marks.append({"name": nm, "at_m": round(float(cum[i])), "side": "right" if v[0] * w[1] - v[2] * w[0] > 0 else "left", "distance_m": round(float(d[i])), "x": round(x, 1), "z": round(-y, 1)})
    marks.sort(key=lambda m: m["at_m"]); tiles = list(dict.fromkeys((int(x // 256), int(z // 256)) for x, _, z in pts)); stops = sum(sig[e] for e in route); twice = sum(G.edge_len[e] for e, n in collections.Counter(route).items() if n > 1)
    drive = sum(float(G.edge_len[e] / G.edge_speed[e]) for e in route) * s / sum(float(G.edge_len[e]) for e in route); mins = (drive * 1.25 + stops * 17) / 60
    r = dict(schema="p992.path/1", place=PLACES[base_slug].get("base", base_slug), months=spec.get("months"), closed=True, frame="Godot metres: x east, y up, z south; origin as in the road graph", direction=spec["title"], length_m=round(s), minutes_estimated=round(mins), signals=int(stops), driven_twice_m=round(float(twice)), graph={"edges": G.ne, "lanes": G.m["lanes"], "md5": hashlib.md5(open(f"{OUT}/{base_slug}.p9g", "rb").read()).hexdigest(), "network_md5": G.m.get("network", {}).get("md5", "")}, edges=route, turns=turns, tunnel_joins_m=joins, signal_offsets={str(k): v for k, v in wave.items()}, osm_ways=[int(G.edge_way_hi[e]) << 24 | int(G.edge_way_lo[e]) for e in route], edge_from_m=L, streets=st, landmarks=marks, tile_size=256, tiles=tiles, step_m=5, line=pts, branches=branches(G, T, spec, route, turns, L, s), stretches=stretches(G, spec, route, L, s), lane_room=lane_room(G, route), credit=G.m["credit"])
    os.makedirs(f"{HERE}/paths", exist_ok=True); json.dump(r, open(f"{HERE}/paths/{slug}.json", "w"), separators=(",", ":"), ensure_ascii=False); assert all(0 <= m["at_m"] <= s for m in marks)
    small = {k: r[k] for k in ("schema", "place", "months", "graph", "edges", "turns", "signal_offsets", "length_m", "landmarks", "stretches", "lane_room")}; small["branches"] = [{k: b[k] for k in ("name", "leaves", "joins", "edges", "turns", "length_m")} for b in r["branches"]]
    json.dump(small, open(f"{OUT}/{slug}.path.json", "w"), ensure_ascii=False)      # beside the graph it belongs to
    f = f"{OUT}/{base_slug}.ambient.json"                     # and inside the file that always travels with the graph, so that the two can never come apart
    if os.path.exists(f): D = json.load(open(f)); D.setdefault("drives", {})[slug[len(base_slug) + 1:]] = small; json.dump(D, open(f, "w"), separators=(",", ":"), ensure_ascii=False)
    app = os.path.join(HERE, "..", "app", "director", "paths"); os.makedirs(app, exist_ok=True); json.dump(r, open(f"{app}/{slug}.json", "w"), separators=(",", ":"), ensure_ascii=False)      # the app carries the whole file
    print(f"{slug}: {s / 1000:.1f} km, about {mins:.0f} min, {stops} signals, {twice / 1000:.1f} km used twice, {len(tiles)} tiles"); print("  ", " > ".join(f"{x['street'] or '-'} {x['from_m'] / 1000:.1f}" for x in st if 1)[:1800]); return r


if __name__ == "__main__":
    S = json.load(open(f"{HERE}/paths/points.json"))
    for p in sys.argv[1:]: build(p, S[p])
