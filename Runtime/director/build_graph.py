"""Step 2: lane network -> one compact binary per place for Runtime/app/director (format: API.md).  python3 build_graph.py miami new-york"""
import collections, hashlib, json, math, os, re, struct, sys
import xml.etree.ElementTree as ET
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
from osm_prep import OUT, PLACES, prep, net, proj
from elevation import Terrain, solve
from worldgen_lanes import Built
CLASS = ["motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link", "secondary", "secondary_link", "tertiary", "tertiary_link", "unclassified", "residential", "living_street"]
F = {k: 1 << i for i, k in enumerate(["bridge", "tunnel", "portal_out", "portal_in", "waterfront", "park", "downtown", "highway", "residential", "beach", "roundabout", "signal_end", "scenic"])}
CATS = ["waterfront", "downtown", "bridge", "scenic", "highway", "residential"]
pts = lambda s: np.array([[float(v) for v in p.split(",")[:2]] for p in s.split()])
def clen(p):
    d = p[1:] - p[:-1]; r = np.empty(len(p)); r[0] = 0.0; np.cumsum(np.sqrt(d[:, 0] * d[:, 0] + d[:, 1] * d[:, 1]), out=r[1:]); return r


PORTAL_LEN = 180.0


def resample(p, step):
    d = clen(p); n = max(int(round(d[-1] / step)), 1); s = np.arange(n + 1) * (d[-1] / n); q = np.empty((n + 1, 2)); q[:, 0] = np.interp(s, d, p[:, 0]); q[:, 1] = np.interp(s, d, p[:, 1])
    return q


def smooth(p, step=3.0, sigma=6.0):
    """Rounds map corners; ends stay where they are."""
    from scipy.ndimage import gaussian_filter1d
    q = resample(p, step)
    if len(q) < 4: return q
    m = min(len(q) - 1, 12)
    ext = np.r_[2 * q[0] - q[m:0:-1], q, 2 * q[-1] - q[-2:-m - 2:-1]]
    g = gaussian_filter1d(ext, sigma / step, axis=0)[m:m + len(q)]
    return g


def bezier(a, ta, b, tb):
    ch = float(np.hypot(*(b - a)))
    if ch < 0.3: return np.stack([a, b])
    den = ta[0] * tb[1] - ta[1] * tb[0]; ha = hb = 0.36 * ch
    if abs(den) > 0.25:
        d = b - a; u = (d[0] * tb[1] - d[1] * tb[0]) / den
        w = (ta[0] * d[1] - ta[1] * d[0]) / den
        if 0 < u < 2 * ch and 0 < w < 2 * ch: ha, hb = 0.56 * u, 0.56 * w
    t = np.linspace(0, 1, 33)[:, None]
    c = (1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * (a + ta * ha) + 3 * (1 - t) * t ** 2 * (b - tb * hb) + t ** 3 * b
    L = clen(c)[-1]
    return resample(c, 1.2 if abs(ta @ tb) < 0.97 else 3.0) if L > 1 else np.stack([a, b])


def tangent(p, end):
    d = clen(p); L = d[-1]; r = min(3.0, L)
    q = [np.interp(L - r if end else r, d, p[:, i]) for i in (0, 1)]
    v = p[-1] - q if end else q - p[0]
    return v / max(np.hypot(*v), 1e-9)


def kappa(p):
    if len(p) < 3: return np.zeros(len(p))
    a, b = p[1:-1] - p[:-2], p[2:] - p[1:-1]
    ang = np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(1)); k = ang / np.maximum((np.hypot(*a.T) + np.hypot(*b.T)) / 2, 0.3)
    return np.r_[k[0], k, k[-1]]


def comfort(s, k, alat=2.2, b=1.3):
    """Speed for alat m/s2 sideways at every point, lowered ahead of a bend so that b m/s2 of braking is enough."""
    n = len(s)
    if n < 2: return np.full(n, 60.0)
    st = max(s[-1] / (n - 1), 0.3); w = max(1, int(round(4.0 / st))); w1 = np.ones(2 * w + 1) / (2 * w + 1); q = np.convolve(np.pad(np.abs(k), w, mode="edge"), w1, "valid") if s[-1] < 40 else np.abs(np.convolve(np.pad(k, w, mode="edge"), w1, "valid"))
    v2 = np.minimum(alat / np.maximum(q, 6e-4), 3600.0)
    for i in range(n - 2, -1, -1): v2[i] = min(v2[i], v2[i + 1] + 2 * b * (s[i + 1] - s[i]))
    return np.sqrt(v2)


def scc(n, out):
    idx, low, on, st, comp, c, i = [-1] * n, [0] * n, [False] * n, [], [-1] * n, 0, 0
    for r in range(n):
        if idx[r] >= 0: continue
        work = [(r, 0)]
        while work:
            v, k = work.pop()
            if k == 0: idx[v] = low[v] = i; i += 1; st.append(v); on[v] = True
            for j in range(k, len(out[v])):
                w = out[v][j]
                if idx[w] < 0: work += [(v, j + 1), (w, 0)]; break
                if on[w]: low[v] = min(low[v], idx[w])
            else:
                if low[v] == idx[v]:
                    while True:
                        w = st.pop(); on[w] = False; comp[w] = c
                        if w == v: break
                    c += 1
                if work: low[work[-1][0]] = min(low[work[-1][0]], low[v])
    return comp


def build(slug, ban=frozenset(), turn_ban=frozenset(), depth=0):
    from pyproj import Transformer
    from scipy.spatial import cKDTree
    from shapely.geometry import Polygon, Point
    P = PLACES[slug]; folder = os.path.join(OUT, slug)
    if not depth and os.path.exists(f"{HERE}/paths/{slug}.blocked.json"):     # what tests/through.py found: ways beside the drive that lead through houses, parapets or posts of the city as it is built
        B_ = json.load(open(f"{HERE}/paths/{slug}.blocked.json")); ban, turn_ban = ban | set(B_["roads"]), turn_ban | {tuple(t) for t in B_["turns"]}
    if not os.path.exists(f"{folder}/net.xml"): prep(slug); net(slug)
    left = -1 if P.get("left") else 1
    R = ET.parse(f"{folder}/net.xml").getroot(); fe = json.load(open(f"{folder}/features.json"))
    fw, inv = Transformer.from_crs(4326, proj(slug), always_xy=True), Transformer.from_crs(proj(slug), 4326, always_xy=True)
    poly = Polygon(np.stack(fw.transform(*np.array(P["poly"], float).T), -1))
    E, EI, inter = [], {}, {}
    for e in R.findall("edge"):
        if e.get("function") == "internal":
            for l in e.findall("lane"): inter[l.get("id")] = l
            continue
        ln = []
        for l in e.findall("lane"):
            al, di = l.get("allow"), l.get("disallow") or ""
            if ("passenger" in al.split()) if al else ("passenger" not in di.split()): ln.append(l)
        if not ln or e.get("id") in ban: continue
        pr = {q.get("key"): q.get("value") for q in e.findall("param")}
        lp = [smooth(pts(l.get("shape"))) for l in ln]
        cen = pts(e.get("shape")) if e.get("shape") else pts(ln[len(ln) // 2].get("shape"))
        ids = re.findall(r"\d+", pr.get("p992way", "0")); EI[e.get("id")] = len(E)
        E.append(dict(id=e.get("id"), a=e.get("from"), b=e.get("to"), name=e.get("name") or pr.get("ref") or "", kind=e.get("type", "").split(".")[-1].split("|")[0], xy=np.mean([resample(q, clen(q)[-1] / 8) if 0 else np.stack([np.interp(np.linspace(0, 1, 9 + int(clen(lp[0])[-1] / 6)), clen(q) / clen(q)[-1], q[:, i]) for i in (0, 1)], -1) for q in lp], 0),
                      bridge=pr.get("bridge", "no") not in ("no", ""), tunnel=pr.get("tunnel", "no") not in ("no", "", "building_passage"), layer=int(float((re.findall(r"-?\d+", pr.get("layer", "0")) or [0])[0])),
                      speed=float(ln[0].get("speed")), lanes=lp, width=[float(l.get("width", 3.3)) for l in ln], raw={int(l.get("index")): i for i, l in enumerate(ln)}, ways={int(x) for x in ids}, way=int(ids[0]) if ids else 0, flags=0))
    conn_in = {}
    for c in R.findall("connection"):
        if c.get("from")[0] == ":": conn_in[f"{c.get('from')}_{c.get('fromLane')}"] = c.get("via")
    req, jtype = {}, {}
    for j in R.findall("junction"):
        jtype[j.get("id")] = j.get("type")
        for il, q in zip((j.get("intLanes") or "").split(), j.findall("request")):
            req[il] = (int(q.get("index")), q.get("response")[::-1])
    C = []
    for c in R.findall("connection"):
        if c.get("from")[0] == ":" or c.get("from") not in EI or c.get("to") not in EI: continue
        a, b = EI[c.get("from")], EI[c.get("to")]; la, lb = E[a]["raw"].get(int(c.get("fromLane"))), E[b]["raw"].get(int(c.get("toLane")))
        if la is None or lb is None or c.get("dir") in ("t", "T") or (c.get("from"), c.get("to")) in turn_ban: continue
        via, rq = c.get("via"), None
        while via:
            rq = req.get(via, rq); via = conn_in.get(via)
        C.append(dict(a=a, la=la, b=b, lb=lb, dir="s l r L R t".split().index(c.get("dir")), state=c.get("state"), tls=c.get("tl"), link=int(c.get("linkIndex", -1)), req=rq, j=E[a]["b"], jump=0))
    PT = json.load(open(f"{HERE}/paths/points.json")).get(P.get("base", slug), {})
    for wa, wb, lb in PT.get("extra_turns", []):              # a turn drivers make into the further lane, because the lane they need next begins right there
        for c in sorted((c for c in C if (E[c["a"]]["way"], E[c["b"]]["way"]) == (wa, wb)), key=lambda c: abs(c["lb"] - lb))[:1]:
            if lb < len(E[c["b"]]["lanes"]) and not any((o["a"], o["b"], o["lb"]) == (c["a"], c["b"], lb) for o in C): C.append(dict(c, lb=lb))
    # right turns the law allows and the map does not forbid, lost by netconvert where the kerb lane carries no arrow ("left|none|none"): [road, next road] as OpenStreetMap ways. They run with the straight traffic of the same lane
    for wa, wb in PT.get("right_turns", []):
        L = [(a, b) for a, e in enumerate(E) if e["way"] == wa for b, o in enumerate(E) if o["way"] == wb and e["b"] == o["a"]]; got = 0
        for a, b in L:
            t, u = tangent(E[a]["lanes"][0], 1), tangent(E[b]["lanes"][0], 0)
            if (t[0] * u[1] - t[1] * u[0]) * left > -0.5 or any((c["a"], c["b"]) == (a, b) for c in C): continue      # a right turn, and a new one
            m = [c for c in C if c["a"] == a and c["la"] == 0 and c["dir"] == 0]
            if m: C.append(dict(m[0], b=b, lb=0, dir=2)); got += 1
        assert got == 1, ("right_turns", wa, wb, got)
    # ---- portals: through roads cut at the edge of the place continue in a tunnel
    into, outof = collections.Counter(c["b"] for c in C), collections.Counter(c["a"] for c in C)
    rank = lambda e: CLASS.index(e["kind"]) if e["kind"] in CLASS else 99
    near = lambda q: poly.boundary.distance(Point(*q)) < 60 or not poly.contains(Point(*q))
    ex = [i for i, e in enumerate(E) if not outof[i] and near(e["lanes"][0][-1]) and rank(e) < (8 if P["urban"] else 10)]
    en = [i for i, e in enumerate(E) if not into[i] and near(e["lanes"][0][0]) and rank(e) < (8 if P["urban"] else 10)]
    key = lambda i: (not E[i]["tunnel"], rank(E[i]), -len(E[i]["lanes"]))
    def pick(S, end):
        r = []
        for i in sorted(S, key=key):
            q = E[i]["lanes"][0][-1 if end else 0]
            if len(r) < 8 and all(np.hypot(*(q - E[k]["lanes"][0][-1 if end else 0])) > 120 for k in r): r.append(i)
        return r
    ex, en = pick(ex, 1), pick(en, 0); portals = []
    def stub(i, end):
        e = E[i]; ln = []
        for q in e["lanes"]:
            t = tangent(q, end); a = q[-1] + t * 0.5 if end else q[0] - t * (PORTAL_LEN + 0.5); ln.append(resample(np.stack([a, a + t * PORTAL_LEN]), 6.0))
        k = len(E); jn = f"portal{k}"
        E.append(dict(id=jn, a=e["b"] if end else jn, b=jn if end else e["a"], name=e["name"], kind=e["kind"], xy=np.mean(ln, 0), bridge=False, tunnel=True, layer=0, speed=min(e["speed"], 22.2), lanes=ln, width=e["width"][:], raw={}, way=0, flags=F["portal_out" if end else "portal_in"]))
        for l in range(len(ln)):
            C.append(dict(a=i if end else k, la=l, b=k if end else i, lb=l, dir=0, state="M", tls=None, link=-1, req=None, j=E[i]["b"] if end else E[i]["a"], jump=0))
        return k
    exs, ens = [stub(i, 1) for i in ex], [stub(i, 0) for i in en]
    for q, i in enumerate(exs):
        far = sorted(range(len(ens)), key=lambda k: ((k - q) * 7919 + q * 31) % 97)
        same = [k for k in range(len(ens)) if E[ens[k]]["name"] == E[i]["name"]]
        for k in dict.fromkeys(same[:1] + far[:2]):
            na, nb = len(E[i]["lanes"]), len(E[ens[k]]["lanes"])
            for l in range(na): C.append(dict(a=i, la=l, b=ens[k], lb=min(l, nb - 1), dir=0, state="M", tls=None, link=-1, req=None, j=E[i]["b"], jump=1))
    out = [[] for _ in E]
    for c in C: out[c["a"]].append(c["b"])
    comp = scc(len(E), out); big = collections.Counter(comp).most_common(1)[0][0]; keep = [i for i in range(len(E)) if comp[i] == big]
    stats = dict(edges_all=len(E), edges_kept=len(keep), km_all=round(sum(clen(e["lanes"][0])[-1] for e in E) / 1000, 1), km_kept=round(sum(clen(E[i]["lanes"][0])[-1] for i in keep) / 1000, 1),
                 portal_out=sum(bool(E[i]["flags"] & F["portal_out"]) for i in keep), portal_in=sum(bool(E[i]["flags"] & F["portal_in"]) for i in keep))
    # lanes no legal turn leaves from: a lane that ends. Its cars must merge; the runtime treats the end as a wall and changes lane before it.
    new = {o: n for n, o in enumerate(keep)}; E = [E[i] for i in keep]; C = [dict(c, a=new[c["a"]], b=new[c["b"]]) for c in C if c["a"] in new and c["b"] in new]
    # ---- a lane no legal turn leaves from is dropped; turns into it use the nearest lane that goes on
    gone = 0; wall = json.load(open(f"{HERE}/paths/{slug}.blocked.json"))["lanes"] if os.path.exists(f"{HERE}/paths/{slug}.blocked.json") else []; wall = {tuple(x) for x in wall}
    for again_ in (0, 1):
        if again_: C = [c for c in C if (E[c["a"]]["id"], c["la"]) not in wall or len({o["la"] for o in C if o["a"] == c["a"]}) < 2]     # a lane that something of the built city stands in ends as well
        while True:
            live = {(c["a"], c["la"]) for c in C}; m = 0
            for i, e in enumerate(E):
                ok = [l for l in range(len(e["lanes"])) if (i, l) in live]
                if len(ok) == len(e["lanes"]) or not ok: continue
                m += len(e["lanes"]) - len(ok); to = {l: min(range(len(ok)), key=lambda k: abs(ok[k] - l)) for l in range(len(e["lanes"]))}
                for c in C:
                    if c["a"] == i: c["la"] = to[c["la"]]
                    if c["b"] == i: c["lb"] = to[c["lb"]]
                e["lanes"] = [e["lanes"][l] for l in ok]; e["width"] = [e["width"][l] for l in ok]
            gone += m
            if not m: break
    seen = {}
    for c in C: seen.setdefault((c["a"], c["la"], c["b"], c["lb"]), c)
    C = list(seen.values()); stats["ending_lanes_dropped"] = gone
    # ---- as many lanes go straight on as there are to take them, but two share one and another has two: each gets its own (cars stood up to 154 s on the MacArthur Causeway, km 5.8, for a needless merge)
    straight_ = collections.defaultdict(list); own = 0; keep_ = {(wa, wb) for wa, wb, _ in PT.get("extra_turns", [])}
    for c in C:
        if c["dir"] == 0 and not c["jump"]: straight_[c["a"], c["b"]].append(c)
    for (a, b), L in straight_.items():
        A_, B_ = sorted({c["la"] for c in L}), sorted({c["lb"] for c in L})
        if len(A_) != len(B_) or len(A_) < 2 or len(L) == len(A_) and len({c["lb"] for c in L}) == len(L) or (E[a]["way"], E[b]["way"]) in keep_ or len({c["lb"] for c in L if sum(o["la"] == c["la"] for o in L) == 1}) == sum(sum(o["la"] == c["la"] for o in L) == 1 for c in L): continue
        for x, y in zip(A_, B_):
            best = min((c for c in L if c["la"] == x), key=lambda c: abs(c["lb"] - y)); best["lb"] = y; best["mine"] = True
        C = [c for c in C if not (c["a"] == a and c["b"] == b and c["dir"] == 0 and not c.get("mine"))]; own += 1
    stats["lanes_go_on_each_in_its_own"] = own
    bl = Built(P.get("base", slug)); share = {}
    onpath = set()
    for f in (f"{HERE}/paths/{P.get('base', slug)}.json", f"{HERE}/paths/{slug}.json"):
        if os.path.exists(f): D = json.load(open(f)); onpath |= set(D["osm_ways"]) | {w for b in D.get("branches", []) for w in b["osm_ways"]}
          # the published drive never loses a road
    if bl.ok:
        first = [e["lanes"] for e in E]; back = set()
        for i, e in enumerate(E):
            if not e["flags"] & (F["portal_out"] | F["portal_in"]): e["lanes"], share[i] = bl.snap(e["lanes"])
        def close(V):                                         # roads whose lanes lie on each other
            X = [resample(q, 3.0) for L in V for q in L]; o = np.concatenate([np.full(len(resample(q, 3.0)), i) for i, L in enumerate(V) for q in L]); X = np.concatenate(X); a = cKDTree(X).query_pairs(2.0, output_type="ndarray"); a = o[a]; a = a[a[:, 0] != a[:, 1]]; return collections.Counter(tuple(sorted(x)) for x in a.tolist())
        was = close(first)
        for it in range(3):                                   # where the built streets squeeze two roads onto each other the lesser one keeps its own line
            n0 = len(back)
            for (i, k), n in close([e["lanes"] for e in E]).items():
                if n >= 3 and n > was[i, k] + 1: w = max((x for x in (i, k) if x not in back), key=lambda x: (E[x]["way"] not in onpath, rank(E[x])), default=None); back |= {w} - {None}
            for i in back: E[i]["lanes"] = first[i]; share[i] = 0.0
            if len(back) == n0: break
        stats["not_on_built_lanes_to_avoid_overlap"] = len(back)
    # ---- lanes of one road keep their distance: outwards, to the kerb, never towards the oncoming side
    spread = 0
    for e in E:
        for l in range(len(e["lanes"]) - 1, 0, -1):
            a, b = e["lanes"][l - 1], e["lanes"][l]; gapd, near_ = cKDTree(f_ := resample(b, 0.5)).query(a); g_ = np.gradient(f_, axis=0)[near_]; gapd = np.where(((a - f_[near_]) * np.stack([g_[:, 1], -g_[:, 0]], -1)).sum(1) * left < 0, -gapd, gapd)      # below zero: it lies on the wrong side of its neighbour
            if gapd.min() >= 2.85: continue
            h = np.gradient(a, axis=0); h /= np.maximum(np.hypot(*h.T), 1e-9)[:, None]; m = np.where(gapd < 3.0, 3.0 - gapd, 0); m = np.maximum.reduce([np.roll(m, x) for x in (-2, -1, 0, 1, 2)]); r = np.stack([h[:, 1], -h[:, 0]], -1) * left
            e["lanes"][l - 1] = a + r * m[:, None]; spread += 1
    stats["lanes_spread"] = spread
    # ---- neighbouring roads drawn closer than their lanes are wide: moved apart, the ends stay
    moved = 0; nid = {}
    for it in range(14):
        PP, H, W, lay, nam = [], [], [], [], []
        for i, e in enumerate(E):
            for l, q in enumerate(e["lanes"]):
                g = np.gradient(q, axis=0); PP.append(q); H.append(g / np.maximum(np.hypot(*g.T), 1e-6)[:, None]); W += [(i, l, k) for k in range(len(q))]; lay += [e["layer"] * 10 + e["bridge"] + 2 * e["tunnel"]] * len(q); nam += [nid.setdefault(e.get("name") or ("", i), len(nid))] * len(q)
        PP, H, W, lay = np.concatenate(PP), np.concatenate(H), np.array(W), np.array(lay); nam = np.array(nam); pr = cKDTree(PP).query_pairs(3.0, output_type="ndarray")
        k = (W[pr[:, 0], 0] != W[pr[:, 1], 0]) & ((lay[pr[:, 0]] == lay[pr[:, 1]]) | (nam[pr[:, 0]] == nam[pr[:, 1]]) & (np.abs(lay[pr[:, 0]] - lay[pr[:, 1]]) <= 11)) & (np.abs((H[pr[:, 0]] * H[pr[:, 1]]).sum(1)) > 0.94); pr = pr[k]
        if not len(pr): break
        dv = PP[pr[:, 1]] - PP[pr[:, 0]]; nrm = np.stack([-H[pr[:, 0], 1], H[pr[:, 0], 0]], -1); lat = (dv * nrm).sum(1); lon = np.abs((dv * H[pr[:, 0]]).sum(1)); need = 3.0 - np.abs(lat); need = np.where((H[pr[:, 0]] * H[pr[:, 1]]).sum(1) < 0, 3.1 - lat * left, need); k = (lon < 2.0) & (need > 0.05); pr, lat, need, nrm = pr[k], lat[k], need[k], nrm[k]
        mv = np.zeros_like(PP); cnt = np.zeros(len(PP)); sg = np.where(lat >= 0, 1, -1)[:, None]; opp = (H[pr[:, 0]] * H[pr[:, 1]]).sum(1) < 0; sg[opp] = left; need[opp] = 3.1 - lat[opp] * left      # oncoming traffic: the other lane belongs on my left (right where they drive on the left)
        for a, b in ((0, -1), (1, 1)): np.add.at(mv, pr[:, a], b * sg * nrm * need[:, None] * 0.5); np.add.at(cnt, pr[:, a], 1)
        mv /= np.maximum(cnt, 1)[:, None]; n0 = 0
        from scipy.ndimage import gaussian_filter1d
        emv = {}
        for i, e in enumerate(E):
            for l, q in enumerate(e["lanes"]):
                m = mv[n0:n0 + len(q)]; n0 += len(q)
                if np.abs(m).max() > 0.02: emv.setdefault(i, []).append((clen(q) / max(clen(q)[-1], 1), m))
        for i, L in emv.items():                              # the whole carriageway moves together
            for l, q in enumerate(E[i]["lanes"]):
                u = clen(q); t = u / max(u[-1], 1); m = np.zeros_like(q)
                for tt, mm in L:
                    x = np.stack([np.interp(t, tt, mm[:, c]) for c in (0, 1)], -1); m = np.where(np.abs(x) > np.abs(m), x, m)
                m = gaussian_filter1d(m, 3, axis=0, mode="nearest") * 1.1 * np.minimum(np.minimum(u, u[-1] - u) / 15.0, 1.0)[:, None]; E[i]["lanes"][l] = q + m; moved += it == 0
    stats["lanes_moved_apart"] = moved
    # ---- lanes of different roads that run into each other before the stop line: pull both ends back, so the shared part belongs to the junction
    ends = collections.defaultdict(list); trimmed = 0
    for i, e in enumerate(E):
        for l in range(len(e["lanes"])):
            ends[e["b"]].append((i, l, 1)); ends[e["a"]].append((i, l, 0))
    cut_of = collections.defaultdict(float)
    for j, L in ends.items():
        Q = []
        for i, l, z in L:
            q = E[i]["lanes"][l]; q = q[::-1] if z else q; n = clen(q); m = int(np.searchsorted(n, 45.0)); Q.append((i, l, z, resample(q[:m + 1], 1.0) if len(q[:m + 1]) > 1 else q[:2], n[-1]))
        T = [cKDTree(q[3]) for q in Q]
        for x, (i, l, z, q, n) in enumerate(Q):
            for y, (k, l2, z2, q2, _) in enumerate(Q):
                if i == k: continue
                lim = 2.55 if z == z2 else 2.35
                h = np.flatnonzero(T[y].query(q)[0] < lim)
                if len(h) and h[0] < 8: 
                    r = h[np.flatnonzero(np.diff(np.r_[h, 999]) > 3)[0]] + 1.5
                    cut_of[i, l, z] = max(cut_of[i, l, z], r)
    for (i, l, z), r in cut_of.items():
        q = E[i]["lanes"][l]; n = clen(q); r = min(r, max(0.0, (n[-1] - 5.0) / 2))
        if r < 0.5: continue
        t = np.linspace(0 if z else r, n[-1] - r if z else n[-1], max(int((n[-1] - r) / 3), 1) + 1); E[i]["lanes"][l] = np.stack([np.interp(t, n, q[:, k]) for k in (0, 1)], -1); trimmed += 1
    stats["lane_ends_trimmed"] = trimmed
    # ---- where lanes shift sideways between two roads, the shift gets the length that the speed asks for
    eased = 0
    for c in C:
        a, b = E[c["a"]]["lanes"][c["la"]], E[c["b"]]["lanes"][c["lb"]]
        if c["jump"]: continue
        t, u = tangent(a, 1), tangent(b, 0); v = b[0] - a[-1]; side = abs(t[0] * v[1] - t[1] * v[0]); have = float(np.hypot(*v)); want = min(E[c["a"]]["speed"], E[c["b"]]["speed"]) * math.sqrt(3.2 * side)
        if t @ u < 0.94 or side < 0.35 or want < have + 1: continue
        for i, l, z in ((c["a"], c["la"], 1), (c["b"], c["lb"], 0)):
            q = E[i]["lanes"][l]; n = clen(q); r = min((want - have) * (1.0 if c["tls"] and not z else 0.5), n[-1] * 0.35, 25.0)
            if (c["tls"] and z) or r < 0.8: continue
            w = np.linspace(0 if z else r, n[-1] - r if z else n[-1], max(int((n[-1] - r) / 3), 1) + 1); E[i]["lanes"][l] = np.stack([np.interp(w, n, q[:, k]) for k in (0, 1)], -1); eased += 1
    stats["lane_shifts_eased"] = eased
    def turn(c):
        a, b = E[c["a"]]["lanes"][c["la"]], E[c["b"]]["lanes"][c["lb"]]
        return np.stack([a[-1], a[-1] + tangent(a, 1) * 0.02]) if c["jump"] else bezier(a[-1], tangent(a, 1), b[0], tangent(b, 0))
    again = 0
    for it in range(6):                                       # a waiting car must not stand in the path of a turn either
        need = collections.defaultdict(float); lk = {j: [(i, l, z, resample(E[i]["lanes"][l], 1.0)) for i, l, z in L] for j, L in ends.items()}; lk = [(i, l, z, q, cKDTree(q)) for L in lk.values() for i, l, z, q in L]; at = cKDTree([q[0 if not z else -1] for _, _, z, q, _ in lk])
        for c in C:
            if c["jump"]: continue
            q = turn(c); size = clen(q)[-1]
            if size < 2: continue
            t = cKDTree(resample(q, 1.0))
            for i, l, z, lq, lt in (lk[x] for x in at.query_ball_point(q[len(q) // 2], size / 2 + 14)):
                if E[i]["flags"] & (F["bridge"] | F["tunnel"]) != E[c["a"]]["flags"] & (F["bridge"] | F["tunnel"]) and c["j"] not in (E[i]["a"], E[i]["b"]): continue
                if (i, l) in ((c["a"], c["la"]), (c["b"], c["lb"])): continue
                lim = 2.0 if i in (c["a"], c["b"]) and c["dir"] in (0, 5) else 2.85          # its own neighbours lie beside it, but must not lie under it
                if lt.query(q)[0].min() > lim: continue
                w = lq[::-1] if z else lq; h = np.flatnonzero(t.query(w[:30])[0] < lim)
                if len(h) and h[0] < 10: need[i, l, z] = max(need[i, l, z], h[-1] + 1.0)
        if not need: break
        for (i, l, z), r in need.items():
            q = E[i]["lanes"][l]; n = clen(q); r = min(r, max(0.0, n[-1] - 5.0) / 1.5)
            if r < 0.4: continue
            t = np.linspace(0 if z else r, n[-1] - r if z else n[-1], max(int((n[-1] - r) / 3), 1) + 1); E[i]["lanes"][l] = np.stack([np.interp(t, n, q[:, k]) for k in (0, 1)], -1); again += 1
    stats["stop_lines_pulled_back"] = again
    # ---- heights
    lo, hi = np.min([e["xy"].min(0) for e in E], 0) - 100, np.max([e["xy"].max(0) for e in E], 0) + 100
    if P.get("invented"):
        from invented import HEIGHT; ter = HEIGHT[slug]
    else: ter = Terrain(inv, *lo, *hi, z=14 if P["urban"] else 13)
    for e in E:
        if e["flags"] & (F["portal_out"] | F["portal_in"]): e["tunnel"] = False          # level with the open road; not a dip
    jz = solve(E, ter, P["peak"])
    if bl.ok:                                                 # drive on the surface that is really there
        for e in E:
            q = np.mean([np.stack([np.interp(np.linspace(0, 1, len(e["zs"])), clen(x) / clen(x)[-1], x[:, k]) for k in (0, 1)], -1) for x in e["lanes"]], 0); h = bl.height(q, bool(e["bridge"]), e.get("ways", {e["way"]})); g = np.isfinite(h)
            if g.any() and (g.mean() > 0.6 or e["way"] in onpath): e["zv"] = np.interp(np.arange(len(h)), np.flatnonzero(g), h[g]); e["built_z"] = True
        ms = np.concatenate([np.array(bl.miss(x)) for e in E for x in e["lanes"] if len(x) > 1] or [np.zeros(1)]); stats.update(on_built_roads=round(float(np.mean([v for v in share.values()])), 3), built_lane_miss_median=round(float(np.median(ms)), 2), built_lane_miss_p95=round(float(np.quantile(ms, .95)), 2))
    for e in E:
        if e["flags"] & (F["portal_out"] | F["portal_in"]): e["tunnel"] = True
    # ---- roads the map draws through each other at the same height without a junction: the lesser one is left out, then everything is built again
    LP = [(i, l, q) for i, e in enumerate(E) for l, q in enumerate(e["lanes"]) if not e["flags"] & (F["portal_out"] | F["portal_in"])]
    PX = np.concatenate([resample(q, 2.0) for _, _, q in LP]); own = np.concatenate([np.full(len(resample(q, 2.0)), i) for i, _, q in LP])
    PZ = np.concatenate([np.interp(np.linspace(0, 1, len(resample(q, 2.0))), E[i]["zs"] / E[i]["zs"][-1], E[i]["zv"]) for i, _, q in LP]); pr = cKDTree(PX).query_pairs(1.9, output_type="ndarray")
    pr = pr[(own[pr[:, 0]] != own[pr[:, 1]]) & (np.abs(PZ[pr[:, 0]] - PZ[pr[:, 1]]) < 3.6)]; bad = collections.Counter(tuple(sorted(p)) for p in own[pr].tolist()); more = set()
    for (i, k), n in bad.items():
        if max(rank(E[i]), rank(E[k])) < 6 or n < 3: continue      # main roads and their ramps stay: cars there keep apart by following and by turns
        if E[i]["way"] in onpath and E[k]["way"] in onpath: continue
        w = max((i, k), key=lambda x: (E[x]["way"] not in onpath, rank(E[x]), E[x]["layer"] == 0, clen(E[x]["lanes"][0])[-1] * -1)); more.add(E[w]["id"])
    tb = set(); lk = {j: [(i, l, cKDTree(resample(E[i]["lanes"][l], 1.0))) for i, l, z in L] for j, L in ends.items()}
    for c in C:
        if c["jump"]: continue
        q = turn(c)
        if clen(q)[-1] >= 2 and any(i not in (c["a"], c["b"]) and t.query(resample(q, 1.0))[0].min() < 1.9 for i, l, t in lk.get(c["j"], [])): tb.add((E[c["a"]]["id"], E[c["b"]]["id"]))
    cz = lambda c: (E[c["a"]]["zv"][-1] + E[c["b"]]["zv"][0]) / 2
    QA = [(i, resample(turn(c), 1.0)) for i, c in enumerate(C) if not c["jump"]]; QP = np.concatenate([q for _, q in QA]); QO = np.concatenate([np.full(len(q), i) for i, q in QA]); pr = cKDTree(QP).query_pairs(2.2, output_type="ndarray"); a, b = QO[pr[:, 0]], QO[pr[:, 1]]
    for (i, k), n in collections.Counter(zip(a.tolist(), b.tolist())).items():       # turns of two junctions lying on top of each other: the lesser one goes
        c, o = C[i], C[k]
        if c["j"] == o["j"] or c["b"] == o["a"] or o["b"] == c["a"] or n < 2 or abs(cz(c) - cz(o)) > 3.4: continue
        w = max((c, o), key=lambda x: (rank(E[x["a"]]) + rank(E[x["b"]]), x["dir"] != 0, len(turn(x)))); tb.add((E[w["a"]]["id"], E[w["b"]]["id"]))
    print("   turns left out so far: crossing another road's lane or a turn", len(tb)); dbg = set(tb)
    for c in C:                                               # tighter than a car can steer (about 4 m at the middle of the car)
        q = turn(c)
        if not c["jump"] and c["dir"] and clen(q)[-1] > 4 and abs(tangent(q, 0) @ tangent(q, 1)) < 0.98 and np.quantile(np.abs(kappa(q)), .8) > 1 / 3.6: tb.add((E[c["a"]]["id"], E[c["b"]]["id"]))
    ol = np.concatenate([np.full(len(resample(q, 2.0)), n) for n, (_, _, q) in enumerate(LP)]); TL = cKDTree(PX); over = []       # a turn that passes over any lane but its own two
    for n, c in enumerate(C):
        if c["jump"]: continue
        q = resample(turn(c), 1.0); hit = collections.Counter(int(ol[y]) for x in TL.query_ball_point(q, 1.9) for y in x if abs(PZ[y] - cz(c)) < 3.0)
        if any(k >= 2 and (LP[m][0], LP[m][1]) not in ((c["a"], c["la"]), (c["b"], c["lb"])) for m, k in hit.items()): over.append(n)
    gone_c = set(); lane_n = collections.Counter((c["a"], c["la"]) for c in C); pair_n = collections.Counter((c["a"], c["b"]) for c in C)
    for n in over:
        c = C[n]
        if lane_n[c["a"], c["la"]] > 1 and pair_n[c["a"], c["b"]] > 1: gone_c.add(n); lane_n[c["a"], c["la"]] -= 1; pair_n[c["a"], c["b"]] -= 1
        else: tb.add((E[c["a"]]["id"], E[c["b"]]["id"]))
    C = [c for n, c in enumerate(C) if n not in gone_c]; stats["turns_over_other_lanes_dropped"] = len(gone_c)
    print("   with too tight or over lanes", len(tb), "roads", len(more), [(e, next((x['name'] for x in E if x['id'] == e), '')) for e in list(more)[:4]], [(a, b) for a, b in list(dbg)[:5]])
    tb -= {(E[c["a"]]["id"], E[c["b"]]["id"]) for c in C if E[c["a"]]["way"] in onpath and E[c["b"]]["way"] in onpath}
    straight = {(E[c["a"]]["id"], E[c["b"]]["id"]) for c in C if c["dir"] == 0}; keep_t = {p for p in tb if p in straight}; tb -= keep_t; stats["straight_links_kept_though_close"] = len(keep_t)
    if (more - ban or tb - turn_ban) and len(ban) < 400 and depth < 6:
        return build(slug, ban | more, turn_ban | tb, depth + 1)
    stats.update(overlapping_roads_left_out=len(ban), impossible_turns_left_out=len(turn_ban), overlaps_left=len(bad))
    # ---- what is near each road
    line = lambda L: np.concatenate([resample(np.array(q), 15.0) for q in L if len(q) > 1]) if L else np.full((1, 2), 1e9)
    closed = [q for q in fe["water"] if clen(np.array(q))[-1] > 250]
    kd = {"waterfront": (cKDTree(line(fe["coast"] + closed)), 75), "park": (cKDTree(line([q for q in fe["parks"] if clen(np.array(q))[-1] > 300])), 40), "beach": (cKDTree(line(fe["beach"])), 260)}
    sig = np.array([s[:2] for s in fe["signals"]] or [[1e9, 1e9]]); ks = cKDTree(sig); poi = [q for q in fe["points"] if not re.search("place=(house|plot|locality)|leisure=(pitch|swimming)", q[2]) and re.search("place=|leisure=(park|stadium|marina|nature|garden)|tourism=(attraction|museum|viewpoint|aquarium|zoo|theme)|historic=(monument|castle|ruins|archae|lighthouse|church|fort|district)|natural=(beach|peak|waterfall|cape|bay)|amenity=(theatre|ferry)|railway=station", q[2])]
    kp = cKDTree(np.array([q[:2] for q in poi] or [[1e9, 1e9]])); dens = []
    for e in E:
        m = e["xy"][len(e["xy"]) // 2]; dens.append(len(ks.query_ball_point(m, 350)) + 0.5 * len(kp.query_ball_point(m, 350)))
        for k, (t, r) in kd.items():
            if np.median(t.query(e["xy"])[0]) < r: e["flags"] |= F[k]
    cut = max(np.quantile(dens, 0.72), 8)
    for e, q in zip(E, dens):
        if q >= cut and P["urban"]: e["flags"] |= F["downtown"]
        if e["bridge"]: e["flags"] |= F["bridge"]
        if e["tunnel"]: e["flags"] |= F["tunnel"]
        if e["kind"].startswith(("motorway", "trunk")) or e["speed"] > 21: e["flags"] |= F["highway"]
        if e["kind"] in ("residential", "living_street") and q < cut: e["flags"] |= F["residential"]
        z = e["zv"]
        if (e["flags"] & (F["waterfront"] | F["park"] | F["beach"]) and not e["kind"].endswith("link") and not e["tunnel"]) or (not P["urban"] and np.ptp(z) > 12): e["flags"] |= F["scenic"]
    # ---- arrays
    A = collections.OrderedDict(); px, py, pz, ps, pk, pv = [], [], [], [], [], []
    names = {"": 0}; nid = lambda s: names.setdefault(s, len(names))
    lp0, lpn, llen, ledge, lidx, lspd, lwid, el0, eln = [], [], [], [], [], [], [], [], []
    def add(p, z):
        s = clen(p)
        for _ in range(12):
            if np.abs(s - np.linspace(0, s[-1], len(p))).max() <= 0.02: break      # road_graph.gd takes the points of a lane to be evenly spaced: a short last piece shifted cars by up to 3 m and let them jump at the line
            n = max(int(np.ceil(s[-1] / 3.0)), len(p) - 1); t = np.linspace(0, s[-1], n + 1); p = np.stack([np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])], -1); z = np.interp(t, s, z); s = clen(p)      # again: a corner cut short shifts the rest a little
        lp0.append(len(ps)); lpn.append(len(p)); llen.append(s[-1]); k = kappa(p)
        px.extend(p[:, 0]); py.extend(z); pz.extend(-p[:, 1]); ps.extend(s); pk.extend(k); pv.extend(comfort(s, k))
    zend = {}
    # ---- cars stop at the line that is painted: the lane ends 0.9 m before it, the piece that is cut off belongs to the turns
    tail = {}; cuts = []
    for i, e in enumerate(E):
        e["uncut"] = list(e["lanes"])
        for l, q in enumerate(e["lanes"] if bl.ok else []):
            x = bl.stop(q); n = clen(q)
            if x is None: continue
            r = min(x + 0.9, n[-1] - 8.0); cuts.append(max(r, 0.0) - x)
            if r < 0.15: continue
            keep_ = n < n[-1] - r - 0.2; p = np.array([np.interp(n[-1] - r, n, q[:, k]) for k in (0, 1)]); e["lanes"][l] = np.vstack([q[keep_], p]); tail[i, l] = np.vstack([p, q[n > n[-1] - r + 0.2]]) if (n > n[-1] - r + 0.2).any() else np.stack([p, q[-1]])
    cuts = np.array(cuts or [0.0]); stats["painted_stop_lines"] = dict(lanes=len(cuts), pulled_back=len(tail), front_0_5_to_2_m_before=round(float(np.mean((cuts > 0.4) & (cuts < 2.0))), 3), over_the_line=int((cuts < 0).sum()), more_than_2_m_before=int((cuts >= 2.0).sum()))
    for i, e in enumerate(E):
        el0.append(len(ledge)); eln.append(len(e["lanes"]))
        for l, q in enumerate(e["uncut"]):
            s = clen(q); zl = np.interp(s / max(s[-1], 1e-6), e["zs"] / e["zs"][-1], e["zv"])
            if e.get("built_z"):                              # every point of the lane on the surface that is there, not only the road's few heights
                hz = bl.height(q, bool(e["bridge"]), e.get("ways", {e["way"]})) - zl; ok = np.isfinite(hz) & (np.abs(hz) < 1.5)
                if ok.any(): zl = zl + np.interp(s, s[ok], hz[ok])
            if (i, l) in tail: q = e["lanes"][l]; zl = np.interp(clen(q), s, zl)
            zend[i, l] = float(zl[0]), float(zl[-1]); add(q, zl); ledge.append(i); lidx.append(l); lspd.append(e["speed"]); lwid.append(e["width"][l])
    NL = len(ledge); W = []
    J = {}; jid = lambda k: J.setdefault(k, len(J))
    tls = {}; prog = {t.get("id"): t for t in R.findall("tlLogic")}
    C.sort(key=lambda c: (el0[c["a"]] + c["la"], c["dir"]))
    for c in C:
        a, b = E[c["a"]]["lanes"][c["la"]], E[c["b"]]["lanes"][c["lb"]]
        c["p"] = np.stack([a[-1], a[-1] + tangent(a, 1) * 0.02]) if c["jump"] else bezier(a[-1], tangent(a, 1), b[0], tangent(b, 0))
        if (c["a"], c["la"]) in tail and not c["jump"]: a = E[c["a"]]["uncut"][c["la"]]; c["p"] = np.vstack([tail[c["a"], c["la"]][:-1], bezier(a[-1], tangent(a, 1), b[0], tangent(b, 0))])
        za = zend[c["a"], c["la"]][1]; zb = za if c["jump"] else zend[c["b"], c["lb"]][0]; s = clen(c["p"]); u = s / max(s[-1], 1e-6); zt = za + (zb - za) * u * u * (3 - 2 * u)
        if bl.ok and not c["jump"] and s[-1] > 6 and (E[c["a"]].get("built_z") or E[c["b"]].get("built_z")):           # through a long junction as well on the surface that is there
            hz = bl.height(c["p"], bool(E[c["a"]]["bridge"] and E[c["b"]]["bridge"]), E[c["a"]].get("ways", set()) | E[c["b"]].get("ways", set())) - zt; ok = np.isfinite(hz) & (np.abs(hz) < 1.5)
            if ok.any(): k = np.flatnonzero(ok); zt = zt + np.interp(s, np.r_[-1e-6, s[k], s[-1] + 1e-6], np.r_[0.0, hz[k], 0.0])
        add(c["p"], zt)
        ledge.append(-1 - jid(c["j"])); lidx.append(0); c["len"] = s[-1]
        lspd.append(min(E[c["a"]]["speed"], E[c["b"]]["speed"])); lwid.append(3.3)
    by = collections.defaultdict(list)
    for i, c in enumerate(C): by[c["j"]].append(i)
    left_over = 0; lk = {j: [(i, l, cKDTree(resample(E[i]["lanes"][l], 1.0))) for i, l, z in L] for j, L in ends.items()}
    for c in C:
        if c["jump"] or c["len"] < 2: continue
        q = resample(c["p"], 1.0); left_over += any((i, l) not in ((c["a"], c["la"]), (c["b"], c["lb"])) and i not in (c["a"], c["b"]) and t.query(q)[0].min() < 1.9 for i, l, t in lk.get(c["j"], []))
    stats["turns_brushing_a_lane"] = left_over
    fo, fj, fa, fb, fy = [0], [], [], [], []; found = [[] for _ in C]; wide = [[] for _ in C]
    Q = [resample(c["p"], 1.0) if not c["jump"] else c["p"] for c in C]; T = [cKDTree(q) for q in Q]; mid = cKDTree([q[len(q) // 2] for q in Q]); far = max(c["len"] for c in C) / 2; across = 0
    bend = [0.0 if c["jump"] or len(q) < 3 else math.degrees(math.acos(max(-1.0, min(1.0, float(tangent(q, 0) @ tangent(q, 1)))))) for c, q in zip(C, Q)]; level = [E[c["a"]]["flags"] & (F["bridge"] | F["tunnel"]) for c in C]; zc = [(E[c["a"]]["zv"][-1] + E[c["b"]]["zv"][0]) / 2 for c in C]
    for i, qi in enumerate(Q):
        if C[i]["jump"]: continue
        for k in mid.query_ball_point(qi[len(qi) // 2], C[i]["len"] / 2 + min(far, 60.0) + 4):
            if i == k or C[k]["jump"] or (C[i]["a"], C[i]["la"]) == (C[k]["a"], C[k]["la"]): continue
            if np.hypot(*(qi[len(qi) // 2] - Q[k][len(Q[k]) // 2])) > (C[i]["len"] + C[k]["len"]) / 2 + 4.5: continue
            if C[i]["j"] != C[k]["j"] and (level[i] != level[k] or abs(zc[i] - zc[k]) > 2.5 or C[i]["b"] == C[k]["a"] or C[k]["b"] == C[i]["a"]): continue
            dd = T[k].query(qi)[0]; lim = 2.1 if C[i]["a"] == C[k]["a"] else 2.8          # side by side from one road is no conflict: it would starve one lane
            st = C[i]["len"] / max(len(qi) - 1, 1); h = np.flatnonzero(dd < lim)
            if len(h):
                y = 0; across += C[i]["j"] != C[k]["j"]
                if C[i]["j"] == C[k]["j"] and C[i]["req"] and C[k]["req"] and C[k]["req"][0] < len(C[i]["req"][1]): y = int(C[i]["req"][1][C[k]["req"][0]])
                found[i].append((k, h[0] * st, h[-1] * st, y))
            elif max(bend[i], bend[k]) > 25:                  # a bus or lorry cuts the corner here
                h = np.flatnonzero(dd < lim + 1.6)
                if len(h): wide[i].append((k, h[-1] * st))
    for i, L in enumerate(wide):                              # both ways, or neither would hold
        for k, _ in L:
            if not any(x == i for x, _ in wide[k]): wide[k].append((i, C[k]["len"]))
    stats["conflicts_between_crossings"] = across
    wo, wj, wb = [0], [], []
    for L in wide: wj += [NL + k for k, _ in L]; wb += [b for _, b in L]; wo.append(len(wj))
    # yields must not be mutual: the smaller class, then the higher index, waits
    Y = {(i, k): y for i, f in enumerate(found) for k, _, _, y in f}
    for (i, k), y in list(Y.items()):
        o = Y.get((k, i), 0)
        if y == o and i < k:
            ri, rk = (rank(E[C[i]["a"]]), C[i]["dir"] % 3 == 1, i), (rank(E[C[k]["a"]]), C[k]["dir"] % 3 == 1, k); Y[i, k], Y[k, i] = int(ri > rk), int(ri < rk)
    for i, f in enumerate(found):
        for k, a, b, _ in f: fj.append(NL + k); fa.append(a); fb.append(b); fy.append(Y[i, k])
        fo.append(len(fj))
    s0, sj, sd = [0], [], []; same = collections.defaultdict(list)     # turns that leave the same lane: how far along they are clear of each other
    for i, c in enumerate(C): same[c["a"], c["la"]].append(i)
    for i, c in enumerate(C):
        for k in same[c["a"], c["la"]]:
            if k == i or c["jump"] or C[k]["jump"]: continue
            q, t = resample(C[k]["p"], 1.0), cKDTree(resample(c["p"], 0.5)); far = np.flatnonzero(t.query(q)[0] > 2.6); sj.append(k); sd.append(float(far[0]) + 0.8 if len(far) else C[k]["len"] + 6.0)
        s0.append(len(sj))
    short = {i for i, e in enumerate(E) if clen(e["uncut"][0])[-1] < 13}; inner = moved_back = 0; sin, sout = collections.defaultdict(list), collections.defaultdict(list)     # one stop line per crossing
    for c in C: sin[c["b"]].append(c); sout[c["a"]].append(c)
    inside = {c["b"] for c in C if c["tls"] and c["b"] in short}
    while True:                                               # stubs reached from a lamp, also over further stubs
        more_in = {c["b"] for c in C if c["a"] in inside and c["b"] in short} - inside
        if not more_in: break
        inside |= more_in
    for e in inside:
        for c in sout[e]:
            if c["tls"]: c["tls"], c["link"] = None, -1; inner += 1
    for it in range(4):                                       # a lamp at the end of a stub that is entered without one belongs in front of the stub
        for e in short:
            L = [c for c in sout[e] if c["tls"]]
            if not L or any(c["tls"] or c["jump"] for c in sin[e]) or not sin[e]: continue
            m = min(L, key=lambda c: c["dir"] != 0)
            for c in sin[e]: c["tls"], c["link"] = m["tls"], m["link"]
            for c in L: c["tls"], c["link"] = None, -1
            moved_back += 1
    stats["lamps_moved_back"] = moved_back
    stats["inner_lamps_removed"] = inner
    # ---- signals: one shared cycle; the main approach's green starts travel together along its direction (green wave)
    cyc = float(P["cycle"]); to, tp, tn, toff, pdur, st = [], [], [], [], [], bytearray()
    for i, c in enumerate(C):
        if c["tls"] in prog and c["tls"] not in tls: tls[c["tls"]] = len(tls)
    ap = collections.defaultdict(list)
    for c in C:
        if c["tls"]: ap[c["tls"]].append(c)
    num = {id(c): i for i, c in enumerate(C)}; regrouped = together = 0
    def leads(i):                                             # a turn and those behind it over stubs without a lamp, where nobody can wait
        L = [i]
        for x in L:
            if C[x]["b"] in short: L += [y for y in (num[id(c)] for c in sout[C[x]["b"]] if c["lb"] is not None and c["la"] == C[x]["lb"] and not c["tls"]) if y not in L]
        return L
    reach = {num[id(c)]: leads(num[id(c)]) for t in tls for c in ap[t]}; face = {i: tangent(E[C[i]["a"]]["uncut"][C[i]["la"]], 1) for i in reach}; cross = [{k for k, *_ in f} for f in found]
    def clash(i, k):                                          # they cross or run together, and not as one that turns across the oncoming traffic
        A, B = reach[i], reach[k]
        return C[i]["a"] != C[k]["a"] and face[i] @ face[k] > -0.5 and any(b in cross[a] for a in A for b in B if a not in B and b not in A)
    for t in tls:
        ph = [(float(p.get("duration")), p.get("state")) for p in prog[t].findall("phase")]; G0 = [s for _, s in ph if "y" not in s and set(s) != {"r"}]
        ids = [num[id(c)] for c in ap[t]]; twice = any(clash(i, k) and any(s[C[i]["link"]] in "gGO" and s[C[k]["link"]] in "gGO" for s in G0) for x, i in enumerate(ids) for k in ids[x + 1:]); together += twice
        if twice or (cyc - sum(d for d, s in ph if s not in G0)) / max(len(G0), 1) < 14:           # too many short phases: roads that do not cross go together. Or green for two streams at once that cross (a lamp moved in front of a stub): then a phase for each
            by_road = collections.defaultdict(list)
            for c in ap[t]: by_road[c["a"]].append(num[id(c)])
            hard = lambda u, w: any(clash(i, k) for i in u for k in w) or any(k in w and not (C[i]["dir"] in (1, 2, 4, 5) and C[k]["dir"] in (0, 3)) and not (C[k]["dir"] in (1, 2, 4, 5) and C[i]["dir"] in (0, 3)) for i in u for k, *_ in found[i])
            groups = []
            for r in sorted(by_road, key=lambda r: (rank(E[r]), -len(by_road[r]), r)):
                L = by_road[r]; z = next((x for x in groups if not hard(L, x) and not hard(x, L)), None)
                if z is None: groups.append(list(L))
                else: z += L
            if twice or len(groups) < len(G0):
                regrouped += 1; ph = []
                for n, i in enumerate(sorted(num[id(c)] for c in ap[t])): C[i]["link"] = n
                for g in groups:
                    gs = set(g); one = lambda ch: "".join(ch(i) if i in gs else "r" for i in sorted(num[id(c)] for c in ap[t]))
                    ph += [(20.0, one(lambda i: "g" if any(k in gs and Y[i, k] for k, *_ in found[i]) else "G")), (4.0, one(lambda i: "y")), (2.0, "r" * len(ap[t]))]
        dur = np.array([x for x, _ in ph]); green = np.array(["y" not in s and set(s) != {"r"} for _, s in ph])
        clear = min(max(max(c["len"] for c in ap[t]) / 11.0 - 1.0, 2.0), 5.0)             # all red long enough to empty a large junction
        dur[[set(s) == {"r"} for _, s in ph]] = clear; room = max(cyc - dur[~green].sum(), 10.0); ng = int(green.sum()); least = min(14.0, room / ng); dur[green] = least + (room - least * ng) * dur[green] / dur[green].sum(); dur *= cyc / dur.sum()
        best = min(ap[t], key=lambda c: (rank(E[c["a"]]), -len(E[c["a"]]["lanes"]), c["dir"] != 0, c["a"])); e = E[best["a"]]; k = next((n for n, (_, s) in enumerate(ph) if s[best["link"]] in "Gg"), 0)
        h = tangent(e["lanes"][0], 1); toff.append(float((dur[:k].sum() - (e["lanes"][0][-1] @ h) / (e["speed"] * 0.85)) % cyc)); tp.append(len(pdur)); tn.append(len(ph)); to.append(len(st)); W.append(len(ph[0][1]))
        for x, (_, s) in zip(dur, ph): pdur.append(x); st += bytes({"r": 0, "y": 1, "g": 2, "G": 3, "s": 4, "u": 0, "o": 2, "O": 3}[q] for q in s)
    stats["signals_regrouped"] = regrouped
    stats["green_for_two_that_cross_cured"] = together
    for c in C:
        if c["tls"]: E[c["a"]]["flags"] |= F["signal_end"]
    # ---- destinations with a name people would recognise
    dest = []
    for ci, cat in enumerate(CATS):
        cand = [i for i, e in enumerate(E) if e["flags"] & F[cat] and not e["flags"] & (F["portal_out"] | F["portal_in"]) and clen(e["lanes"][0])[-1] > 45]; got = []
        rng = np.random.default_rng(992 + ci); cand = list(rng.permutation(cand)) if cand else []
        def poin(i):
            m = E[i]["xy"][len(E[i]["xy"]) // 2]; q = kp.query(m); return (poi[q[1]][3], q[0]) if poi and q[0] < (130 if P["urban"] else 1500) else (None, 1e9)
        nm = {i: poin(i) for i in cand}; cand.sort(key=lambda i: (nm[i][0] is None, rank(E[i]) if cat != "residential" else 0))
        seen = set()
        for i in cand:
            m = E[i]["xy"][len(E[i]["xy"]) // 2]; n = nm[i][0] or E[i]["name"]
            if len(got) < 36 and n and n not in seen and all(np.hypot(*(m - g)) > 260 for g in got):
                got.append(m); seen.add(n); dest.append(dict(cat=ci, name=n, street=E[i]["name"], edge=int(i)))
    # ---- cell table: lowest travel time between areas, for the route search
    import scipy.sparse as sp; from scipy.sparse.csgraph import dijkstra; from scipy.cluster.vq import kmeans2
    mid = np.array([e["xy"][len(e["xy"]) // 2] for e in E]); nc = min(64, max(4, len(E) // 40)); np.random.seed(992); _, cell = kmeans2(mid, nc, minit="++", seed=992); _, cell = np.unique(cell, return_inverse=True); nc = cell.max() + 1
    t = np.array([clen(e["lanes"][0])[-1] / e["speed"] for e in E]); el = {}
    for c in C: el[c["a"], c["b"]] = min(el.get((c["a"], c["b"]), 1e9), t[c["b"]] + 1e-3)
    ab = np.array(list(el)); g = sp.csr_matrix((list(el.values()), (ab[:, 0], ab[:, 1])), shape=(len(E),) * 2); tab = np.zeros((nc, nc), np.float32)
    for k in range(nc):
        dmin = dijkstra(g, indices=np.flatnonzero(cell == k), min_only=True)
        for m in range(nc): tab[k, m] = dmin[cell == m].min()
    assert np.isfinite(tab).all()
    # ---- edge neighbours, and exact travel time from every road to the places traffic heads for
    I, Fl = np.int32, np.float32; nC = len(C)
    adj = collections.defaultdict(dict)
    for c in C: adj[c["a"]][c["b"]] = min(adj[c["a"]].get(c["b"], 9), [0, 1, 2, 2, 1, 3][c["dir"]]) if not c["jump"] else 0
    ea0 = np.r_[0, np.cumsum([len(adj[i]) for i in range(len(E))])]; ea = [k for i in range(len(E)) for k in adj[i]]; et = [v for i in range(len(E)) for v in adj[i].values()]
    outs = [i for i, e in enumerate(E) if e["flags"] & F["portal_out"]]; rng = np.random.default_rng(48); goals = outs[:]; pool = rng.permutation([i for i in range(len(E)) if not E[i]["tunnel"]])
    for i in pool:
        if len(goals) < 40 and all(np.hypot(*(mid[i] - mid[g])) > 700 for g in goals): goals.append(int(i))
    flow = dijkstra(g.T.tocsr(), indices=goals).astype(np.float32); assert np.isfinite(flow).all()
    # ---- marked crossings away from signals
    cen = np.concatenate([e["xy"] for e in E]); own = np.concatenate([np.full(len(e["xy"]), i) for i, e in enumerate(E)]); tc = cKDTree(cen); xp, x0, xl, xs = [], [0], [], []; last = cKDTree(np.array([[1e9, 1e9]])); done = []
    for x, y, k in fe["crossings"]:
        if k not in ("marked", "uncontrolled", "zebra") or ks.query([x, y])[0] < 40 or any(abs(x - a) + abs(y - b) < 12 for a, b in done[-400:]): continue
        near_e = sorted(set(own[tc.query_ball_point([x, y], 14)])); hit = []
        for i in near_e:
            for l, q in enumerate(E[i]["lanes"]):
                dd = np.hypot(*(q - [x, y]).T); n = int(dd.argmin()); s = clen(q)
                if dd[n] < 9.5 and s[n] > 14 and s[-1] - s[n] > 9 and not E[i]["flags"] & (F["highway"] | F["tunnel"]): hit.append((el0[i] + l, float(s[n])))
        if hit: done.append((x, y)); xp.append((x, y)); xl += [h[0] for h in hit]; xs += [h[1] for h in hit]; x0.append(len(xl))
    xz = [py[lp0[xl[x0[i]]] + int(np.searchsorted(ps[lp0[xl[x0[i]]]:lp0[xl[x0[i]]] + lpn[xl[x0[i]]]], xs[x0[i]]))] for i in range(len(xp))]; co = np.zeros(NL + 1, int)
    for c in C: co[el0[c["a"]] + c["la"] + 1] += 1
    arr = dict(px=Fl(px), py=Fl(py), pz=Fl(pz), ps=Fl(ps), pk=Fl(pk), pv=Fl(pv), lane_p0=I(lp0), lane_pn=I(lpn), lane_len=Fl(llen), lane_edge=I(ledge), lane_idx=I(lidx), lane_speed=Fl(lspd), lane_width=Fl(lwid), lane_conn0=I(np.cumsum(co)),
               edge_lane0=I(el0), edge_lanes=I(eln), edge_len=Fl([clen(e["lanes"][0])[-1] for e in E]), edge_speed=Fl([e["speed"] for e in E]), edge_class=I([rank(e) for e in E]), edge_flags=I([e["flags"] for e in E]), edge_name=I([nid(e["name"]) for e in E]), edge_way_hi=I([e["way"] >> 24 for e in E]), edge_way_lo=I([e["way"] & 0xffffff for e in E]), edge_cell=I(cell), edge_j=I([jid(e["b"]) for e in E]),
               conn_from=I([el0[c["a"]] + c["la"] for c in C]), conn_to=I([el0[c["b"]] + c["lb"] for c in C]), conn_dir=I([c["dir"] for c in C]), conn_tls=I([tls.get(c["tls"], -1) for c in C]), wide0=I(wo), wide=I(wj), wide_b=Fl(wb), conn_link=I([c["link"] for c in C]), conn_state=I([dict(M=3, m=2, o=2, O=3, s=1, w=1).get(c["state"], 2 if c["state"] == "=" else 3) for c in C]), conn_jump=I([c["jump"] for c in C]), conn_foe0=I(fo), foe=I(fj), foe_a=Fl(fa), foe_b=Fl(fb), foe_yield=I(fy), sib0=I(s0), sib=I(sj), sib_d=Fl(sd),
               tls_state0=I(to), tls_phase0=I(tp), tls_phases=I(tn), tls_links=I(W), tls_offset=Fl(toff), phase_dur=Fl(pdur), cell_time=tab.ravel(), eadj0=I(ea0), eadj=I(ea), eadj_turn=I(et), flow_goal=I(goals), flow_time=flow.ravel(), xing_x=Fl([p[0] for p in xp]), xing_y=Fl(xz), xing_z=Fl([-p[1] for p in xp]), xing0=I(x0), xing_lane=I(xl), xing_s=Fl(xs))
    arr["tls_states"] = np.frombuffer(bytes(st) + b"\0" * (-len(st) % 4), np.uint8)
    rails = [r for r in fe["rail"] if clen(np.array(r["xy"]))[-1] > 40]
    stats.update(lanes=NL, connectors=nC, junctions=len(J), signals=len(tls), conflicts=len(fj), points=len(ps), lane_km=round(float(sum(llen[:NL])) / 1000, 1), dead_lanes=int((np.diff(np.cumsum(co)) == 0).sum()), destinations=len(dest), crossings=len(xp), traffic_goals=len(goals), restrictions="applied by netconvert", grade_p99=round(float(np.quantile(np.concatenate([np.abs(np.diff(e["zv"]) / np.maximum(np.diff(e["zs"]), 1)) for e in E]), .99)), 3), max_grade=round(float(max(np.abs(np.diff(e["zv"]) / np.maximum(np.diff(e["zs"]), 1)).max() for e in E)), 3))
    lay = []; off = 0
    for k, a in arr.items():
        lay.append([k, {"float32": "f", "int32": "i", "uint8": "b"}[a.dtype.name], len(a), off]); off += a.nbytes
    meta = dict(schema="p992.road-graph/1", place=P.get("base", slug), area=slug, origin=P["origin"], tz=P["tz"], left=bool(P.get("left")), urban=P["urban"], cycle=cyc, axes="x east, y up, z south, metres", classes=CLASS, flags=F, categories=CATS, names=list(names), destinations=dest, cells=int(nc), lanes=NL, edges=len(E), stats=stats, layout=lay,
                credit="Invented place, own road map. Lane network derived with Eclipse SUMO netconvert (EPL-2.0)." if P.get("invented") else "Road data © OpenStreetMap contributors, ODbL 1.0. Lane network derived with Eclipse SUMO netconvert (EPL-2.0). Heights: Terrain Tiles, AWS Open Data (Mapzen, USGS 3DEP, SRTM, GMTED and others).")
    if bl.ok: meta["network"] = {"md5": hashlib.md5(open(bl.file, "rb").read()).hexdigest(), "what": "cache/worldgen/<place>/network.json: the built roads this graph lies on"}
    json.dump(dict(edges=len(E), lanes=NL, ids=[e["id"] for e in E], ways=[sorted(int(w) for w in e.get("ways", {e["way"]})) for e in E]), open(f"{folder}/edge_ways.json", "w"))
    js = json.dumps(meta, separators=(",", ":"), ensure_ascii=False).encode(); js += b" " * (-len(js) % 4)
    f = f"{OUT}/{slug}.p9g"
    with open(f, "wb") as h:
        h.write(b"P9DG" + struct.pack("<II", 1, len(js)) + js)
        for a in arr.values(): h.write(a.tobytes())
    json.dump(dict(rails=rails, **{k: fe[k] for k in ("coast", "water", "beach")}), open(f"{folder}/ambient_src.json", "w"))
    print(slug, os.path.getsize(f) // 1024, "KB", json.dumps(stats)); print("  dest", collections.Counter(CATS[q["cat"]] for q in dest), [q["name"] for q in dest[:200:13]])
    return stats


if __name__ == "__main__":
    for s in sys.argv[1:]: build(s)
