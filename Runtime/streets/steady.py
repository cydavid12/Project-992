"""Keep the centre line of a street where it is when the map changes the lane count. rt/worldgen centres every profile on the map line, so an added turn lane pushed
all lines sideways by half a lane. Call hold(l.prof) in wg_net.build() after l.prof is made and before ul, ur. Changes lanes, ul and ur together, so kerbs, paint, wear, traffic and furniture agree."""
def fixed_line(p, rev):
    """Offset that must not move, in the link's own frame: border between the two directions; on one-way streets the left lane edge."""
    L = sorted((-u if rev else u, w, -d if rev else d) for u, w, d in p["lanes"]); c = [u + w / 2 for (u, w, d), (_, _, e) in zip(L, L[1:]) if d == -e and d]
    if c: return c[0]
    m = [u for u, w, d in L if d == 0]                    # shared turning lane: its middle
    return m[0] if m and len(L) > 1 else L[0][0] - L[0][1] / 2 if len({d for *_, d in L}) == 1 else 0.
def hold(prof, room=.35):
    """room: how far a kerb may go beyond the widest piece of the same street, so that no pavement is eaten."""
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
