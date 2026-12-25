"""One set path per place: way points (paths/points.json) -> shortest legal drive through them -> paths/<slug>.json.  python3 make_path.py miami
A way point is [lat, lon, street name part, heading in degrees or null, landmark or ""]. Weights keep it off dull roads and off roads it has already used."""
import collections, json, math, os, struct, sys
import numpy as np
from osm_prep import OUT, PLACES, proj
HERE = os.path.dirname(os.path.abspath(__file__))


class Graph:
    def __init__(s, slug):
        b = open(f"{OUT}/{slug}.p9g", "rb").read(); k = struct.unpack("<I", b[8:12])[0]; s.m = json.loads(b[12:12 + k]); o = 12 + k
        for a, t, c, f in s.m["layout"]: setattr(s, a, np.frombuffer(b, {"f": "<f4", "i": "<i4", "b": "u1"}[t], c, o + f))
        s.F = s.m["flags"]; s.ne = s.m["edges"]

    def name(s, e): return s.m["names"][s.edge_name[e]]

    def line(s, e, lane=None):
        n = s.edge_lanes[e]; l = s.edge_lane0[e] + (n // 2 if lane is None else lane); a, c = s.lane_p0[l], s.lane_pn[l]; return np.c_[s.px[a:a + c], s.py[a:a + c], s.pz[a:a + c]].astype(float)


def match(G, pt, T):
    x, y = T.transform(pt[1], pt[0]); best = (1e9, -1)
    for e in range(G.ne):
        if G.edge_flags[e] & (G.F["portal_out"] | G.F["portal_in"]) or (pt[2] and pt[2].lower() not in G.name(e).lower()): continue
        q = G.line(e); d = np.hypot(q[:, 0] - x, q[:, 2] + y); i = int(d.argmin())
        if d[i] > 400: continue
        v = q[-1] - q[0]; h = math.degrees(math.atan2(v[0], -v[2])) % 360; off = abs((h - pt[3] + 180) % 360 - 180) if pt[3] is not None else 0
        if off < 60: best = min(best, (d[i] + off * .2, e))
    return best


def build(slug, spec):
    import heapq
    from pyproj import Transformer
    G = Graph(slug); T = Transformer.from_crs(4326, proj(slug), always_xy=True); W = []
    for p in spec["points"]:
        d, e = match(G, p, T)
        if e < 0: raise SystemExit(f"{slug}: no road fits {p}")
        print(f"   {p[2]:24s} off by {d:5.0f} m -> {G.name(e)}"); W.append(e)
    sig = np.array([bool(f & G.F["signal_end"]) for f in G.edge_flags]); cls = G.edge_class; used = collections.Counter(); route = [W[0]]
    base = G.edge_len / G.edge_speed + 12.0 * sig; base = base * np.where(cls >= 10, 1.8, 1.0) * np.where(G.edge_flags & (G.F["scenic"] | G.F["waterfront"]) > 0, .75, 1.0) * np.where(np.array([bool(G.edge_flags[e] & (G.F["portal_out"] | G.F["portal_in"])) for e in range(G.ne)]), 50, 1)
    for k, (a, b) in enumerate(zip(W, W[1:] + W[:1])):
        D, P, Q, done = {a: 0.0}, {}, [(0.0, a)], set()
        while Q:
            q, e = heapq.heappop(Q)
            if e == b and e != a: break
            if e in done: continue
            done.add(e)
            for i in range(G.eadj0[e], G.eadj0[e + 1]):
                n = int(G.eadj[i]); c = q + float(base[n]) * (1 + 3 * used[n]) + [0, 3, 6, 60][G.eadj_turn[i]]
                if c < D.get(n, 1e18): D[n] = c; P[n] = e; heapq.heappush(Q, (c, n))
        if b not in P: raise SystemExit(f"no legal way {spec['points'][k][2]} -> next")
        r = [b]
        while r[-1] != a: r.append(P[r[-1]])
        r = r[::-1][1:]; route += r; used.update(r)
    route = [int(e) for e in route[:-1]]                                     # closed: the last road leads into the first
    pts, s, L = [], 0.0, []
    for e in route:
        q = G.line(e); d = np.r_[0, np.cumsum(np.hypot(*np.diff(q[:, [0, 2]], axis=0).T))]; t = np.arange(0, d[-1], 5.0); pts += [[round(float(np.interp(x, d, q[:, i])), 2) for i in range(3)] for x in t]; L.append(round(s, 1)); s += float(d[-1])
    A = np.array(pts); cum = np.r_[0, np.cumsum(np.hypot(*np.diff(A[:, [0, 2]], axis=0).T))]; st = []
    for e, z in zip(route, L):
        n = G.name(e)
        if not st or st[-1]["street"] != n: st.append({"from_m": z, "street": n})
    marks = []
    for la, lo, nm in spec.get("landmarks", []):
        x, y = T.transform(lo, la); d = np.hypot(A[:, 0] - x, A[:, 2] + y)
        for i in np.flatnonzero((d < 600) & (d == [d[max(0, j - 60):j + 60].min() for j in range(len(d))]))[:3]:
            v = A[min(i + 2, len(A) - 1)] - A[max(i - 2, 0)]; w = np.array([x, -y]) - A[i][[0, 2]]; marks.append({"name": nm, "at_m": round(float(cum[i])), "side": "right" if v[0] * w[1] - v[2] * w[0] > 0 else "left", "distance_m": round(float(d[i])), "x": round(x, 1), "z": round(-y, 1)})
    marks.sort(key=lambda m: m["at_m"]); tiles = list(dict.fromkeys((int(x // 256), int(z // 256)) for x, _, z in pts)); stops = sum(sig[e] for e in route); twice = sum(G.edge_len[e] for e, n in collections.Counter(route).items() if n > 1)
    drive = sum(float(G.edge_len[e] / G.edge_speed[e]) for e in route); mins = (drive * 1.25 + stops * 14) / 60
    r = dict(schema="p992.path/1", place=slug, closed=True, frame="Godot metres: x east, y up, z south; origin as in the road graph", direction=spec["title"], length_m=round(s), minutes_estimated=round(mins), signals=int(stops), driven_twice_m=round(float(twice)), graph={"edges": G.ne, "lanes": G.m["lanes"]}, edges=route, osm_ways=[int(G.edge_way_hi[e]) << 24 | int(G.edge_way_lo[e]) for e in route], edge_from_m=L, streets=st, landmarks=marks, tile_size=256, tiles=tiles, step_m=5, line=pts, credit=G.m["credit"])
    os.makedirs(f"{HERE}/paths", exist_ok=True); json.dump(r, open(f"{HERE}/paths/{slug}.json", "w"), separators=(",", ":"), ensure_ascii=False)
    app = os.path.join(HERE, "..", "app", "director", "paths"); os.makedirs(app, exist_ok=True); json.dump({k: r[k] for k in ("schema", "place", "graph", "edges", "length_m", "landmarks")}, open(f"{app}/{slug}.json", "w"), separators=(",", ":"), ensure_ascii=False)
    print(f"{slug}: {s / 1000:.1f} km, about {mins:.0f} min, {stops} signals, {twice / 1000:.1f} km used twice, {len(tiles)} tiles"); print("  ", " > ".join(f"{x['street'] or '-'} {x['from_m'] / 1000:.1f}" for x in st if 1)[:1800]); return r


if __name__ == "__main__":
    S = json.load(open(f"{HERE}/paths/points.json"))
    for p in sys.argv[1:]: build(p, S[p])
