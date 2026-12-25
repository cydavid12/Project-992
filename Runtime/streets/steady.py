"""Keep the centre line of a street where it is when the map changes the lane count. rt/worldgen centres every profile on the map line, so an added turn lane pushed
all lines sideways by half a lane. Call hold(l.prof, name=l.name, oneway=l.oneway, slug=slug) in wg_net.build() after l.prof is made and before ul, ur. Changes lanes, ul and ur together, so kerbs, paint, wear, traffic and furniture agree."""
import json, os
_M = {}
def measured(prof, name, oneway, slug, ways=None):
    """Kerbs and lanes of streets measured on aerial photographs: measured_<slug>.json. Streets that are not listed stay as they are. ways: map way of every piece, for streets measured way by way ("pieces")."""
    if slug not in _M: f = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"measured_{slug}.json"); _M[slug] = json.load(open(f)) if os.path.exists(f) else {}
    m = _M[slug].get(name)
    if not isinstance(m, dict) or bool(m.get("oneway")) != bool(oneway): return prof
    out = []
    for i, (a, b, p, r) in enumerate(prof):
        if "pieces" in m:
            q = _piece(m, ways, i)
            if q: d = p["lanes"][0][2]; w = q["w"]; p = {**p, "lanes": [((-u if r else u), w, d) for u in q["u"]], "n": len(q["u"]), "w": w, "ul": q["ul"], "ur": q["ur"], "pl": 0., "pr": 0.}
        elif ways and str(ways[i]).split("/")[0] in m.get("not", ()): pass
        elif "lanes" in m: p = {**p, "lanes": [((-u if r else u), w, (-d if r else d)) for u, w, d in m["lanes"]], "n": len(m["lanes"]), "w": m["lanes"][0][1], **{k: m[k] for k in ("ul", "ur", "pl", "pr", "lines", "bands", "humps") if k in m}}
        elif "edges" in m: p = {**p, "ul": m["edges"][0], "ur": m["edges"][1]} if len(p["lanes"]) == m["only_lanes"] else p   # paved shoulders
        elif m.get("no_parking"): p = {**p, "ul": p["ul"] + p["pl"], "ur": p["ur"] - p["pr"], "pl": 0., "pr": 0.}
        elif len(p["lanes"]) < m.get("min_lanes", 0):
            n, w, d = m["min_lanes"], m["w"], p["lanes"][0][2]; g = n * w / 2 - (max(u + v / 2 for u, v, _ in p["lanes"]) - min(u - v / 2 for u, v, _ in p["lanes"])) / 2; p = {**p, "lanes": [((i + .5) * w - n * w / 2, w, d) for i in range(n)], "n": n, "w": w, "ul": p["ul"] - g, "ur": p["ur"] + g}
        out.append((a, b, p, r))
    return out
def flag(slug, l, key):
    """True when the measured list says so for this street, for example edge_lines or concrete."""
    if slug not in _M: measured([], None, 0, slug)
    m = _M.get(slug, {}).get(l.name); return isinstance(m, dict) and bool(m.get("oneway")) == bool(l.oneway) and bool(m.get(key))
def _piece(m, ways, i): return next((q for q in m.get("pieces", ()) if ways and str(ways[i]).split("/")[0] in q["ways"]), None)
def fixed_line(p, rev):
    """Offset that must not move, in the link's own frame: border between the two directions; on one-way streets the left lane edge."""
    L = sorted((-u if rev else u, w, -d if rev else d) for u, w, d in p["lanes"]); c = [u + w / 2 for (u, w, d), (_, _, e) in zip(L, L[1:]) if d == -e and d]
    if c: return c[0]
    m = [u for u, w, d in L if d == 0]                    # shared turning lane: its middle
    return m[0] if m and len(L) > 1 else L[0][0] - L[0][1] / 2 if len({d for *_, d in L}) == 1 else 0.
def hold(prof, room=.35, name=None, oneway=0, slug=None, ways=None):
    """room: how far a kerb may go beyond the widest piece of the same street, so that no pavement is eaten."""
    if slug: prof = measured(prof, name, oneway, slug, ways)
    if slug and isinstance(_M[slug].get(name), dict) and any(_piece(_M[slug][name], ways, i) for i in range(len(prof))): return prof   # every offset is measured: nothing to guess
    if len(prof) < 2: return prof
    F = [fixed_line(p, r) for _, _, p, r in prof]; lo, hi = min(p["ul"] for _, _, p, _ in prof) - room, max(p["ur"] for _, _, p, _ in prof) + room
    lim = [(lo - p["ul"], hi - p["ur"]) for _, _, p, _ in prof]; best = None
    for c0 in sorted({f + e for f in F for e in (-.7, 0., .7)} | set(F)):          # the anchor that leaves the least sideways movement, then the least shift
        sh = [min(max(c0 - f, a), b) if a <= b else 0. for f, (a, b) in zip(F, lim)]; pos = [f + x for f, x in zip(F, sh)]
        cost = sum(abs(x - y) for x, y in zip(pos, pos[1:])) + .05 * sum(abs(x) for x in sh)
        if best is None or cost < best[0] - 1e-9: best = (cost, sh)
    return [(a, b, {**p, "lanes": [(u + (-s if r else s), w, d) for u, w, d in p["lanes"]], "ul": p["ul"] + s, "ur": p["ur"] + s}, r) for (a, b, p, r), s in zip(prof, best[1])]
def pad(prof, i):
    """Metres left free of paint on each side of the border between piece i and i + 1: short where the centre line stays, a taper where it must move."""
    (a, m, p, r), (_, b, q, t) = prof[i], prof[i + 1]; return 1.5 if abs(fixed_line(p, r) - fixed_line(q, t)) < .4 else max(1.5, min(12., .42 * min(m - a, b - m)))
