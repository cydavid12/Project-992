#!/usr/bin/env python3
"""Six known buildings of downtown Miami, km 8.7 to 9.8 of the drive -> cache/venue/build/landmarks/<kind>_<level>.bin and their rows in catalogue.json.
  python3 Runtime/venue/miami/build.py [kind ...]        (after Runtime/venue/landmarks.py, which starts the catalogue again)
Plans: the scan outlines in Runtime/data/lidar/roofs_miami.json.gz and the map outlines in Runtime/skyline/pack.bin; heights: the scan, minus the ground. The rest is proportion from memory
of public photographs, no measured drawing, and says so in place.json. No names, logos or lettering on the models. Plans marked `world` are in Godot metres of the place, north = -z."""
import json, math, os, sys
import numpy as np, shapely
from shapely.geometry import Polygon, LineString, box
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..")); sys.path.insert(0, HERE)
from solid import Solid, arch, rect, rounded, ngon, geoms, triangulate, clock, edges
OUT = os.path.join(ROOT, "cache", "venue", "build", "landmarks"); PLACE = json.load(open(os.path.join(HERE, "place.json"))); PLAN = PLACE["plans"]; TAU = 2 * math.pi

def m(kind, rgb, rough=.8, metal=0.0, num=0.0): return (kind, rgb, rough, metal, num)
WHITE = m("paint", (.64, .625, .59), .55); GFRC = m("paint", (.66, .65, .62), .42, 0, 1); SLAB = m("paint", (.55, .545, .52), .6); SOFFIT = m("paint", (.42, .41, .39), .8)
DARK = m("plain", (.03, .032, .035), .4, .3); BRONZE = m("plain", (.075, .05, .03), .38, .7); STEEL = m("plain", (.55, .56, .57), .3, .9); RAIL = m("plain", (.045, .06, .062), .06, 0); GRAVEL = m("roof", (.34, .33, .31), .95); RED = m("lamp", (1, .03, .02), .3, 0, 60)

# --------------------------------------------------------------------------------------------- the white tower with the outer skeleton
def exo_tower(lv):
    """64 storeys, 213 m, bare white skeleton of flowing columns outside the glass. Tower plan: map (40 x 37.6 m); podium: map. Local frame: world axes, origin = middle of the tower's plan."""
    s = Solid(); H, HX, HZ, R = 212.4, 20.0, 18.8, 4.2; fh, y0 = 3.5, 12.4; floors = 55; s.light(0, .25)
    # outline unrolled to one long strip: s along the wall to the right, from the middle of the east side
    ex, nz_ = HZ - R, HX - R; arc = R * math.pi / 2; T = [(0.0, HX, 0.0, 1.0, 0.0)]; c = 0.0
    for k, (cx, cz) in enumerate(((HX - R, -(HZ - R)), (-(HX - R), -(HZ - R)), (-(HX - R), HZ - R), (HX - R, HZ - R))):
        c += ex if k == 0 else 2 * (nz_ if k % 2 else ex)
        for t in np.linspace(0, 1, 13): a = -(k + t) * math.pi / 2; T.append((c + t * arc, cx + R * math.cos(a), cz + R * math.sin(a), math.cos(a), math.sin(a)))
        c += arc
    c += ex; T.append((c, HX, 0.0, 1.0, 0.0)); T = np.array(T); PER = c
    def at(u, y, d):
        u = np.mod(u, PER); q = [np.interp(u, T[:, 0], T[:, i]) for i in range(1, 5)]; l = np.hypot(q[2], q[3]); nx, nz = q[2] / l, q[3] / l; return np.stack([q[0] + nx * d, y, q[1] + nz * d], -1), nx, nz
    he, hn = ex + arc / 2, nz_ + arc / 2; mids = np.cumsum([0, he + hn, hn + he, he + hn, hn + he]); W = [he, hn, he, hn]
    def strip(pts, w):
        q = [shapely.Point(p).buffer(r, quad_segs=5) for p, r in zip(pts, w)]; return shapely.union_all([shapely.union_all([a, b]).convex_hull for a, b in zip(q, q[1:])])
    # one side: two mirrored lines rise from the middle of the lobby, reach the corners at a third of the height, come back, cross at two thirds and open again to the crown
    key = np.array([(-.02, .36, 1.25), (.05, .33, 1.15), (.12, .40, 1.05), (.20, .60, 1.0), (.27, .82, 1.0), (.335, .955, 1.1), (.40, .92, 1.0), (.48, .68, .95), (.56, .35, .9), (.635, 0, .95), (.71, -.36, .85), (.79, -.68, .8), (.87, -.90, .85), (.935, -.965, .85), (1.0, -.86, .8)])
    from scipy.interpolate import PchipInterpolator, CubicSpline
    fu, fw = CubicSpline(key[:, 0], key[:, 1]), PchipInterpolator(key[:, 0], key[:, 2]); hh = np.linspace(-.02, 1, 90 if lv == 0 else 46 if lv == 1 else 24); parts = []
    for i in range(-3, 5):
        j = i % 4; mid = mids[j] + (i // 4) * PER; w = W[j]
        for sg in (1, -1): parts.append(strip([(mid + sg * fu(h) * w, h * H) for h in hh], [float(fw(h)) for h in hh]))
        parts.append(strip([(mid + w, h * H) for h in (-.02, .1, .3, .5, .8, 1)], (1.5, 1.2, 1.1, 1.0, .9, .85)))
    parts.append(box(-PER, H - 1.6, PER, H)); web = shapely.union_all(parts).buffer(2.6, quad_segs=6).buffer(-2.6, quad_segs=6); web = shapely.union_all([Polygon(g.exterior, [i for i in g.interiors if Polygon(i).area > 9]) for g in geoms(web)])
    web = web.simplify((.03, .10, .35)[lv]).intersection(box(-PER * .8, -1.5, PER * .8, H)); lo, hi = -PER / 2, PER / 2; rim = web.boundary; D, RR = 1.15, .72
    steps = ((0, .09, .30, .72), (0, .32), (0,))[lv]; prof = lambda d: D * np.power(np.clip(1 - (1 - np.clip(d / RR, 0, 1)) ** 2, 0, 1), .6) if lv < 2 else np.full_like(d, D * .85)
    lines = [lo] + [x for x in np.concatenate([T[:: (2 if lv == 0 else 3 if lv == 1 else 6), 0], T[:: (2 if lv == 0 else 3 if lv == 1 else 6), 0] - PER]) if lo < x < hi] + [hi]; lines = sorted(set(np.round(lines, 4))); rows = np.linspace(-1.5, H, (19, 8, 4)[lv]); cells = np.array([box(a, c0, b, c1) for a, b in zip(lines, lines[1:]) if b - a > .01 for c0, c1 in zip(rows, rows[1:])])
    rings = [web if t == 0 else web.buffer(-t, quad_segs=2) for t in steps]; Q = []
    for k, r in enumerate(rings):
        area = r if k + 1 == len(rings) else r.difference(rings[k + 1])
        for g in shapely.intersection(area, cells):
            for q in geoms(g):
                if q.area > 1e-3: v, t = triangulate(q); Q.append(v[t])
    Q = np.concatenate(Q); d = shapely.distance(rim, shapely.points(Q)); e = .04; f = lambda dx, dy: prof(shapely.distance(rim, shapely.points(Q + [dx, dy])))
    inner = d < 1e-3; gx = (f(e, 0) - f(-e, 0)) / 2 / e; gy = (f(0, e) - f(0, -e)) / 2 / e
    if lv == 2: gx = gy = np.zeros(d.shape)
    if inner.any() and lv < 2:                                                   # on the rim itself the slope is taken from just inside, towards the middle of the triangle
        c0 = Q.mean(1, keepdims=True); dirn = c0 - Q; dirn = dirn / np.maximum(np.linalg.norm(dirn, axis=-1, keepdims=True), 1e-6); P2 = Q + dirn * .06; g2 = lambda dx, dy: prof(shapely.distance(rim, shapely.points(P2 + [dx, dy])))
        gx = np.where(inner, (g2(e, 0) - g2(-e, 0)) / 2 / e, gx); gy = np.where(inner, (g2(0, e) - g2(0, -e)) / 2 / e, gy)
    base = -.65; P, nx, nz = at(Q[..., 0], Q[..., 1], base + prof(d)); l = np.sqrt(1 + gx ** 2 + gy ** 2); tx, tz = nz, -nx; N = np.stack([(nx - tx * gx) / l, -gy / l, (nz - tz * gx) / l], -1); s.tris(P, N, Q, GFRC)
    # sides of the limbs, from the skin back to the glass
    sheet = web.intersection(box(lo, -1.5, hi, H)); back = 1.5 if lv < 2 else 1.2
    for g in geoms(sheet):
        for ri, r in enumerate([g.exterior, *g.interiors]):
            q = np.asarray(r.segmentize(1.6 if lv == 0 else 5).coords) if lv < 2 else np.asarray(r.coords); q = q if r.is_ccw == (ri == 0) else q[::-1]; a, b = q[:-1], q[1:]; e2 = b - a; L = np.linalg.norm(e2, axis=1); keep = (L > 1e-4) & ~((np.abs(a[:, 0] - lo) < 1e-3) & (np.abs(b[:, 0] - lo) < 1e-3)) & ~((np.abs(a[:, 0] - hi) < 1e-3) & (np.abs(b[:, 0] - hi) < 1e-3)); a, b, e2, L = a[keep], b[keep], e2[keep], L[keep]
            o = np.c_[e2[:, 1], -e2[:, 0]] / L[:, None]; top = base + (D * .85 if lv == 2 else 0); A, ax, az = at(a[:, 0], a[:, 1], top); B, _, _ = at(b[:, 0], b[:, 1], top); A1, _, _ = at(a[:, 0], a[:, 1], base - back); B1, _, _ = at(b[:, 0], b[:, 1], base - back); n = np.stack([az * o[:, 0], o[:, 1], -ax * o[:, 0]], 1); n3 = np.stack([n] * 3, 1); u = np.cumsum(L) - L; z = 0 * L
            s.tris(np.concatenate([np.stack([A, B, B1], 1), np.stack([A, B1, A1], 1)]), np.concatenate([n3, n3]), np.concatenate([np.stack([np.c_[u, z], np.c_[u + L, z], np.c_[u + L, z + back]], 1), np.stack([np.c_[u, z], np.c_[u + L, z + back], np.c_[u, z + back]], 1)]), GFRC)
    # the glass body: corners cut off, a little deeper or shallower in groups of floors, so that the panes fold; balconies fill the corners
    def body(c, off=1.95):
        a, b = HX - off, HZ - off; return np.array([(a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c), (-a + c, -b), (a - c, -b), (a, -b + c)])
    glass = m("glass", (.02, .03, .036), .05, .2, 1); slab = rounded(0, 0, HX - 1.3, HZ - 1.3, 3.2, 3 if lv == 0 else 2); s.light(0, 0); lob = body(5.0, 3.2); s.cap(Polygon(body(5.2)), y0, SOFFIT, False); s.wall(lob, -1.5, y0, m("glass", (.025, .03, .034), .05, .1, 5), smooth=1); cut = [5.2, 6.6, 8.0, 6.6]; groups = 7; n = floors // groups + 1
    for g in range(n):
        a, b = g * groups, min((g + 1) * groups, floors); s.wall(body(cut[g % 4]), y0 + a * fh, y0 + b * fh, glass, ring1=body(cut[(g + 1) % 4]), smooth=1)
    if lv < 2:
        for k in range(floors + 1):
            y = y0 + k * fh; g = k / groups; c = np.interp(g % 4, range(5), cut + cut[:1]); s.wall(slab, y - .32, y, SLAB); p = Polygon(slab).difference(Polygon(lob if k == 0 else body(c + .3, 2.2))); s.cap(p, y - .32, SOFFIT, False)
            if lv == 0: s.cap(p, y, SLAB)
            if k < floors and (lv == 0 or k % 1 == 0):
                for sx, sz in ((1, 1), (-1, 1), (-1, -1), (1, -1)):              # glass rail where the glass stands back
                    hx, hz, r = HX - 1.45, HZ - 1.45, 3.05; q = [(hx, hz - c - 1)] + [(hx - r + r * math.cos(t), hz - r + r * math.sin(t)) for t in np.linspace(0, math.pi / 2, 4 if lv == 0 else 2)] + [(hx - c - 1, hz)]; q = [(sx * a, sz * b) for a, b in q]
                    for (a0, b0), (a1, b1) in zip(q, q[1:]):
                        nn = np.array([b1 - b0, 0, -(a1 - a0)], float); nn *= 1 if nn[0] * (a0 + a1) + nn[2] * (b0 + b1) > 0 else -1; s.quad((a0, y, b0), (a1, y, b1), (a1, y + 1.08, b1), (a0, y + 1.08, b0), nn, RAIL)
                        if lv == 0: s.quad((a0, y, b0), (a1, y, b1), (a1, y + 1.08, b1), (a0, y + 1.08, b0), -nn, RAIL)
    # crown: the skeleton stands free round the pool deck
    top = y0 + floors * fh; s.light(top, .9); s.prism(body(7, 4.5), top, top + 3.6, m("glass", (.03, .035, .04), .06, .1, 5), GRAVEL, smooth=1); s.prism(rounded(-1.5, 3, 8, 9, 2), top, H - 1.0, WHITE, GRAVEL); s.cap(Polygon(slab), top, SLAB)
    for x, z in ((-6, -2), (4, 10)): s.rod((x, H - 1, z), (x, H + 2.2, z), .07, STEEL, 5); s.box(x - .3, x + .3, H + 2.2, H + 2.7, z - .3, z + .3, RED)
    s.light(0, 0); s.cap(Polygon(rounded(0, 0, HX, HZ, 2, 2)), .04, m("stone", (.36, .335, .30), .85, 0, .8))
    # podium round the north and west side (map outline, 25 m: scan)
    s.light(0, .3); pod = np.array(PLAN["exo_podium"]); pod = pod - PLACE["landmarks"][0]["at"]; s.wall(pod, -1.5, 5.6, m("glass", (.03, .035, .04), .06, .1, 5), smooth=25); s.band(pod, 5.2, 6.4, .5, WHITE); s.wall(pod, 6.4, 23.4, m("louvre", (.60, .59, .56), .5, 0, .62), smooth=25); s.band(pod, 23.4, 25.6, .7, WHITE); s.cap(Polygon(pod), 25.6, GRAVEL)
    if lv < 2:                                                                   # white fins in long waves in front of the parking floors
        a, b, nn, *_ = edges(pod, 25); L = np.linalg.norm(b - a, axis=1); step = 2.4 if lv == 0 else 4.8
        for A, B, N, l in zip(a, b, nn, L):
            for t in np.arange(step / 2, l, step):
                p = A + (B - A) * t / l; r = (B - A) / l; w = .55 + .4 * math.sin(p[0] * .13 + p[1] * .19)
                for sg in (1, -1):
                    q0, q1 = p + r * sg * .11, p + r * sg * .11 + N * w; s.quad((q0[0], 6.4, q0[1]), (q1[0], 6.4, q1[1]), (q1[0], 23.4, q1[1]), (q0[0], 23.4, q0[1]), (r[0] * sg, 0, r[1] * sg), WHITE)
                q0, q1 = p - r * .11 + N * w, p + r * .11 + N * w; s.quad((q0[0], 6.4, q0[1]), (q1[0], 6.4, q1[1]), (q1[0], 23.4, q1[1]), (q0[0], 23.4, q0[1]), (N[0], 0, N[1]), WHITE)
    return s

# --------------------------------------------------------------------------------------------- the pale yellow tower of 1925
def campanile(lv):
    """Mediterranean Revival press tower: a broad block with arched windows, a shaft set back behind it, belfry, octagon, dome. Block 36.4 x 53 m (map), 15.2 m and 19.6 m (scan), shaft 16.2 m wide and 22 m behind the front (scan), 78 m to the top
    (published height). Local frame: middle of the front (east side), +z towards the street."""
    s = Solid(); CREAM = m("stucco", (.62, .50, .315), .85); TRIM = m("paint", (.61, .56, .455), .7); CORAL = m("stone", (.50, .44, .35), .85, 0, .75); WIN = m("glass", (.02, .024, .026), .07, 0, 3); FR = m("plain", (.075, .08, .07), .5, 0); fine = lv == 0; OPEN = m("plain", (.05, .042, .032), .9)
    X, Z, zc = 18.2, 53.0, -21.9; yb = 15.2
    def side(o, n, W, bays, door=None):
        """One side of the broad block: tall arches below, pairs of small windows above."""
        holes, small, step = [], [], W / bays
        for i in range(bays):
            c = step * (i + .5)
            if i == door: continue
            w = min(2.9, step * .52); holes.append(arch(c - w / 2, 1.5, w, 6.9, 14 if fine else 6)); small += [rect(c - w * .5, 10.9, w * .42, 2.1), rect(c + w * .08, 10.9, w * .42, 2.1)]
        f = (FR, .09, 1, 3) if fine else None; n = np.array(n, float); r = np.array([n[1], -n[0]]); s.panel(o, n, W, 1.1, 9.4, CREAM, holes, .45, WIN, f); s.panel(o, n, W, 9.4, yb - .4, CREAM, small, .3, WIN, (FR, .07, 0, 1) if fine else None)
        if lv == 2: return
        for i in range(bays):                                                    # stone frames round the arches, sills, pilasters between the bays
            if i == door: continue
            c = step * (i + .5); w = min(2.9, step * .52); a = Polygon(arch(c - w / 2, 1.5, w, 6.9, 12 if fine else 6)); ring = a.buffer(.32, join_style="mitre").difference(a).intersection(box(0, 1.5, W, 9.3)); proud(s, ring, o, n, r, .14, TRIM); proud(s, box(c - w / 2 - .4, 1.15, c + w / 2 + .4, 1.5), o, n, r, .22, TRIM); proud(s, box(c - .3, 8.2, c + .3, 9.15), o, n, r, .26, TRIM)
            proud(s, box(c - w / 2 - .15, 10.55, c + w / 2 + .15, 10.8), o, n, r, .18, TRIM)
        for i in range(bays + 1):
            c = np.clip(step * i, .55, W - .55); proud(s, box(c - .5, 1.1, c + .5, yb - .5), o, n, r, .22, CREAM if i % bays else TRIM); proud(s, box(c - .62, 8.7, c + .62, 9.3), o, n, r, .32, TRIM)
    s.light(0, .85); block = np.array([(-X, 0), (X, 0), (X, -Z), (-X, -Z)]); s.prism(np.array([(-X - .25, .25), (X + .25, .25), (X + .25, -Z - .25), (-X - .25, -Z - .25)]), -1.5, 1.1, CORAL, CORAL)
    side((-X, 0), (0, 1), 2 * X, 7, 3); side((X, 0), (1, 0), Z, 10); side((X, -Z), (0, -1), 2 * X, 7); side((-X, -Z), (-1, 0), Z, 10)
    s.band(block, 9.35, 9.8, .35, TRIM); s.band(block, yb - .55, yb - .2, .3, TRIM); s.band(block, yb - .2, yb + .15, .75, TRIM); s.cap(Polygon(block), yb, GRAVEL)
    if fine:                                                                     # little blocks under the ledge
        for o, n, W in (((-X, 0), (0, 1), 2 * X), ((X, 0), (1, 0), Z), ((-X, -Z), (-1, 0), Z)):
            r = np.array([n[1], -n[0]])
            for t in np.arange(.4, W, .8): proud(s, box(t - .17, yb - .55, t + .17, yb - .2), o, n, r, .58, TRIM)
    # the way in: a stone gate three storeys high in the middle of the front
    s.panel((-2.6, 1.15), (0, 1), 5.2, -1.5, 11.6, TRIM, [arch(.95, -1.4, 3.3, 9.0, 18 if fine else 8)], 1.1, m("glass", (.025, .025, .025), .08, 0, 3), (BRONZE, .12, 1, 4) if fine else None)
    for sx in (-1, 1): s.box(sx * 2.6 - (0 if sx > 0 else .0), sx * 2.6 + .01, -1.5, 11.6, 0, 1.15, TRIM); s.turn([(.36, 0), (.36, .4), (.27, .55), (.25, 7.6), (.36, 7.9), (.40, 8.2)], sx * 2.15, 1.55, TRIM, 12 if fine else 6); s.box(sx * 2.15 - .45, sx * 2.15 + .45, 8.2, 8.9, .8, 2.0, TRIM); urn(s, sx * 2.3, 11.6, 1.0, TRIM, 1.0, lv)
    s.box(-3.0, 3.0, 8.9, 9.5, .9, 2.1, TRIM); s.box(-2.8, 2.8, 11.3, 11.75, 0, 1.55, TRIM); s.prism(np.array([(-1.5, 1.35), (1.5, 1.35), (1.5, .4), (-1.5, .4)]), 11.75, 13.2, TRIM, TRIM, ring1=np.array([(-.5, 1.2), (.5, 1.2), (.5, .4), (-.5, .4)]))
    for i in range(4 if lv < 2 else 0): s.box(-3.4 - i * .35, 3.4 + i * .35, -1.5, .62 - i * .155, 0, 2.4 + i * .36, CORAL, "bk")
    rail(s, block, yb + .15, TRIM, lv, 5.2); s.light(yb, .8)
    # broad foot of the shaft
    mid = np.array([(-13, zc + 11), (13, zc + 11), (13, zc - 12), (-13, zc - 12)]); a, b, nn, *_ = edges(mid, 1); s.cap(Polygon(mid), 19.6, GRAVEL)
    for A, B, N in zip(a, b, nn): W = np.linalg.norm(B - A); k = int(W / 3.6); s.panel(A, N, W, yb, 19.6, CREAM, [arch(W / k * (i + .5) - .75, 16.0, 1.5, 2.6, 8 if fine else 4) for i in range(k)], .3, WIN, (FR, .07, 1, 1) if fine else None)
    s.band(mid, 19.2, 19.75, .4, TRIM); rail(s, mid, 19.75, TRIM, lv, 3.8); s.light(19.6, 1.0)
    # shaft: eleven storeys, three bays between flat piers
    w, d, top, fl = 16.2, 15.6, 55.4, 3.12; shaft = np.array([(-w / 2, zc + d / 2), (w / 2, zc + d / 2), (w / 2, zc - d / 2), (-w / 2, zc - d / 2)]); a, b, nn, *_ = edges(shaft, 1)
    for A, B, N in zip(a, b, nn):
        W = np.linalg.norm(B - A); bw = (W - 4.4) / 3; r = np.array([N[1], -N[0]]); holes = []
        for bay in range(3):
            c = 2.2 + bw * (bay + .5)
            for k in range(11): y = 20.6 + k * fl; holes += [rect(c - 1.18, y, .98, 1.85), rect(c + .2, y, .98, 1.85)] if k < 10 else [arch(c - 1.0, y - .2, 2.0, 2.9, 10 if fine else 5)]
        s.panel(A, N, W, 18, top, CREAM, holes, .28, WIN, (FR, .06, 0, 1) if fine else None)
        if lv == 2: continue
        for bay in range(4): c = 2.2 + bw * bay; proud(s, box(c - .38, 19.8, c + .38, top - 1.0), A, N, r, .30, CREAM); proud(s, box(c - .48, top - 1.9, c + .48, top - 1.2), A, N, r, .42, TRIM)
        for c in (.95, W - .95): proud(s, box(c - .95, 19.8, c + .95, top - .8), A, N, r, .42, CREAM)
        if fine:
            for bay in range(3):
                c = 2.2 + bw * (bay + .5); ar = Polygon(arch(c - 1.0, 20.4 + 10 * fl, 2.0, 2.9, 10)); proud(s, ar.buffer(.22).difference(ar), A, N, r, .12, TRIM)
                for k in range(10): proud(s, box(c - 1.3, 20.42 + k * fl, c + 1.3, 20.58 + k * fl), A, N, r, .12, TRIM)
    s.band(shaft, top - .9, top - .45, .55, TRIM); s.band(shaft, top - .45, top + .1, 1.0, TRIM); s.cap(Polygon(shaft).buffer(.9, join_style="mitre"), top + .1, GRAVEL); rail(s, np.asarray(Polygon(shaft).buffer(.75, join_style="mitre").exterior.coords)[:-1], top + .1, TRIM, lv, 4.4); s.light(top, 1.5)
    # belfry: three open arches on each side, dark inside
    e = 11.6; bel = np.array([(-e / 2, zc + e / 2), (e / 2, zc + e / 2), (e / 2, zc - e / 2), (-e / 2, zc - e / 2)]); a, b, nn, *_ = edges(bel, 1); yt = 63.6
    for A, B, N in zip(a, b, nn):
        r = np.array([N[1], -N[0]]); hs = [arch(1.55 + i * 3.05, top + .9, 2.4, 5.4, 14 if fine else 6) for i in range(3)]; s.panel(A, N, e, top, yt, CREAM, hs, .8, OPEN)
        if lv < 2:
            for i in range(4): c = 1.2 + i * 3.06; x, z = A + r * c + N * .22; s.turn([(.30, top), (.30, top + .7), (.23, top + .85), (.20, top + 4.0), (.31, top + 4.35)], x, z, TRIM, 10 if fine else 6); s.box(x - .34, x + .34, top + 4.35, top + 4.7, z - .34, z + .34, TRIM)
            for h in hs: g = Polygon(h); proud(s, g.buffer(.24).difference(g).intersection(box(0, top + 4.0, e, yt)), A, N, r, .16, TRIM)
    s.band(bel, yt - .9, yt - .5, .35, TRIM); s.band(bel, yt - .5, yt, .8, TRIM); s.cap(Polygon(bel).buffer(.7, join_style="mitre"), yt, TRIM); rail(s, np.asarray(Polygon(bel).buffer(.55, join_style="mitre").exterior.coords)[:-1], yt, TRIM, lv, 3.2); s.light(yt, 1.7)
    for sx in (-1, 1):
        for sz in (-1, 1): urn(s, sx * (w / 2 + .3), top + .1, zc + sz * (d / 2 + .3), TRIM, 2.0, lv); urn(s, sx * (e / 2 + .1), yt, zc + sz * (e / 2 + .1), TRIM, 1.5, lv)
    # octagon, drum, dome, lantern
    o8 = ngon(0, zc, 8.0); a, b, nn, *_ = edges(o8, 1); y8 = 69.6
    for A, B, N in zip(a, b, nn):
        W = np.linalg.norm(B - A); s.panel(A, N, W, yt, y8, CREAM, [arch(W / 2 - .8, yt + .9, 1.6, 3.9, 10 if fine else 5)], .5, OPEN)
        if lv < 2: s.turn([(.26, yt), (.26, yt + .6), (.18, yt + .7), (.17, y8 - 1.1), (.28, y8 - .8)], A[0] * 1.03, zc + (A[1] - zc) * 1.03, TRIM, 8 if fine else 5)
    s.band(o8, y8 - .8, y8 - .3, .5, TRIM); s.band(o8, y8 - .3, y8, .75, TRIM); s.cap(Polygon(o8).buffer(.6), y8, TRIM); s.light(y8, 1.8); seg = 28 if fine else 14 if lv == 1 else 8
    s.turn([(2.9, y8), (2.9, y8 + .5), (2.65, y8 + .6), (2.65, y8 + 1.5), (3.0, y8 + 1.7), (3.0, y8 + 1.95)], 0, zc, TRIM, seg); s.turn([(2.75 * math.cos(t), y8 + 1.95 + 2.5 * math.sin(t)) for t in np.linspace(0, 1.36, 9 if fine else 5)], 0, zc, m("tiles", (.40, .33, .21), .6), seg)
    s.turn([(.72, y8 + 4.2), (.72, y8 + 4.5), (.5, y8 + 4.6), (.5, y8 + 5.7), (.72, y8 + 5.8), (.6, y8 + 6.0), (.28, y8 + 6.7), (.10, y8 + 6.9), (.2, y8 + 7.2), (.05, y8 + 7.5), (.03, y8 + 8.6)], 0, zc, TRIM, 14 if fine else 8); return s


def proud(s, g, o, n, r, d, mat):
    """A flat shape (metres along, height) standing d in front of a wall."""
    o = np.asarray(o, float); N3 = (n[0], 0, n[1]); at = lambda q, e: np.stack([o[0] + r[0] * q[..., 0] + n[0] * e, q[..., 1], o[1] + r[1] * q[..., 0] + n[1] * e], -1)
    for p in geoms(g):
        v, t = triangulate(p); s.flat(at(v[t], d), N3, mat)
        for i, ring in enumerate([p.exterior, *p.interiors]):
            c = np.asarray(ring.coords); c = c if ring.is_ccw == (i == 0) else c[::-1]; a, b = c[:-1], c[1:]; e = b - a; L = np.linalg.norm(e, axis=1); q = np.c_[e[:, 1], -e[:, 0]] / np.maximum(L, 1e-9)[:, None]; M = np.stack([np.c_[q[:, 0] * r[0], q[:, 1], q[:, 0] * r[1]]] * 3, 1); A0, B0, A1, B1 = at(a, 0), at(b, 0), at(a, d), at(b, d); u = np.stack([np.c_[0 * L, a[:, 1]], np.c_[L, b[:, 1]], np.c_[L, b[:, 1]]], 1)
            s.tris(np.concatenate([np.stack([A0, B0, B1], 1), np.stack([A0, B1, A1], 1)]), np.concatenate([M, M]), np.concatenate([u, u]), mat)


def urn(s, x, y, z, mat, h, lv): s.turn([(q * h, y + v * h) for q, v in ((.16, 0), (.16, .22), (.08, .28), (.07, .36), (.20, .55), (.21, .66), (.12, .78), (.05, .9), (.02, 1.0))][:: 1 if lv == 0 else 2], x, z, mat, 10 if lv == 0 else 5)


def rail(s, ring, y, mat, lv, pier):
    """Stone balustrade: turned posts close up, a pierced band farther away."""
    a, b, nn, *_ = edges(ring, 1)
    for A, B, N in zip(a, b, nn):
        L = np.linalg.norm(B - A); r = (B - A) / L; k = max(1, round(L / pier)); inn = -N * .15
        def bar(t0, t1, y0, y1, w): q = [A + r * t0 + inn + N * w, A + r * t1 + inn + N * w, A + r * t1 + inn - N * w, A + r * t0 + inn - N * w]; s.prism(np.array(q), y0, y1, mat, mat, mat if y0 > y + .5 else None, smooth=1)
        if lv == 2: bar(0, L, y, y + 1.05, .1); continue
        bar(0, L, y, y + .16, .17); bar(0, L, y + .88, y + 1.05, .17)
        for i in range(k + 1): t = np.clip(i * L / k, .22, L - .22); bar(t - .22, t + .22, y, y + 1.15, .23)
        if lv: q0, q1 = A + inn, B + inn; [s.quad((q0[0], y + .16, q0[1]), (q1[0], y + .16, q1[1]), (q1[0], y + .88, q1[1]), (q0[0], y + .88, q0[1]), (N[0] * g, 0, N[1] * g), m("louvre", mat[1], .7, 0, .42)) for g in (1, -1)]
        else:
            for t in np.arange(.5, L - .3, .42): p = A + r * t + inn; s.turn([(.05, y + .16), (.10, y + .36), (.045, y + .62), (.07, y + .88)], p[0], p[1], mat, 5)

# --------------------------------------------------------------------------------------------- the white eight-sided tower of 1929
def deco_tower(lv):
    """What is left of a department store: a white octagon of seven storeys with tall window strips and a stepped top. Size and place are an estimate (the map and the scan do not carry it apart). Local frame: middle of the plan, front +z."""
    s = Solid(); PLASTER = m("stucco", (.68, .665, .625), .8); TRIM = m("paint", (.70, .69, .655), .6); GREEN = m("plain", (.055, .10, .085), .4, .2); WIN = m("glass", (.02, .026, .028), .07, 0, 3); fine = lv == 0; y1 = 26.8
    def octa(across, y0, y, strips, foot=False):
        a, b, nn, *_ = edges(ngon(0, 0, across), 1)
        for i, (A, B, N) in enumerate(zip(a, b, nn)):
            W = np.linalg.norm(B - A); r = (B - A) / W; w = W * .46; c = W / 2; hs = []
            if foot: hs = [rect(c - w * .62, .0 if i % 2 else 1.2, w * 1.24, 4.0 if i % 2 else 2.8)]
            hs += strips(c, w); s.panel(A, N, W, y0, y, PLASTER, hs, .38, WIN, (GREEN, .10, 2, 0) if fine else None)
            yield A, N, r, W, c, w
    s.light(0, 1.2); strip = lambda c, w: [rect(c - w / 2, 6.6, w, 18.6)]
    for A, N, r, W, c, w in octa(11.6, -1.5, y1, strip, True):
        if lv == 2: continue
        for k in range(6): proud(s, box(c - w / 2 - .02, 8.75 + k * 3.1, c + w / 2 + .02, 9.75 + k * 3.1), A - np.asarray(N) * .30, N, r, .16, GREEN)      # dark plates between the storeys
        for q in (c - w / 2 - .22, c + w / 2 + .22): proud(s, box(q - .2, 5.4, q + .2, 25.9), A, N, r, .24, TRIM)
        for q in (.12, W - .12): proud(s, box(q - .12, 5.9, q + .12, y1 + .4), A, N, r, .16, TRIM)
        proud(s, box(c - w / 2 - .5, 25.3, c + w / 2 + .5, 25.95), A, N, r, .32, TRIM)
        if fine:                                                                 # carved band: fans and steps
            for k in range(5): q = c + (k - 2) * w * .26; h = 1.5 - .28 * abs(k - 2); proud(s, box(q - w * .10, 25.95, q + w * .10, 25.95 + h), A, N, r, .20 - .03 * abs(k - 2), TRIM)
            for k in range(int(W / .42)): proud(s, box(.2 + k * .42, 5.0, .2 + k * .42 + .22, 5.4), A, N, r, .12, TRIM)
    for y, h, o in ((5.4, .35, .30), (5.75, .15, .45), (y1 - .1, .35, .22)): s.band(ngon(0, 0, 11.6), y, y + h, o, TRIM)
    s.cap(Polygon(ngon(0, 0, 11.6)), y1, GRAVEL); s.light(y1, 1.6)
    for A, N, r, W, c, w in octa(8.8, y1, 30.6, lambda c, w: [rect(c - w / 2, y1 + .9, w, 2.0)]):
        if lv < 2: [proud(s, box(q - .16, y1, q + .16, 30.9), A, N, r, .2, TRIM) for q in (c - w / 2 - .2, c + w / 2 + .2)]
    s.band(ngon(0, 0, 8.8), 30.4, 30.75, .22, TRIM); s.cap(Polygon(ngon(0, 0, 8.8)), 30.6, GRAVEL); s.light(30.6, 1.6); s.prism(ngon(0, 0, 6.2), 30.6, 32.9, PLASTER, GRAVEL, smooth=1); s.band(ngon(0, 0, 6.2), 32.6, 33.0, .25, TRIM); s.prism(ngon(0, 0, 3.4), 32.9, 34.2, PLASTER, GRAVEL, smooth=1); s.rod((0, 34.2, 0), (0, 41.5, 0), .09, STEEL, 6, .04)
    # flat canopy over the doors, a step
    s.prism(ngon(0, 0, 14.0), 4.25, 4.6, TRIM, TRIM, TRIM, smooth=1); s.prism(ngon(0, 0, 13.0), -1.5, .16, m("stone", (.42, .40, .37), .8, 0, .6), m("stone", (.42, .40, .37), .8, 0, .6), smooth=1); return s

# --------------------------------------------------------------------------------------------- the two granite halls
def hall(lv, which):
    """Stepped halls of pale granite with a tall folded glass front to the boulevard. Every step (outline and height) is the scan's; the glass front, the gates and the joints are from memory. Local frame: world axes, origin in place.json."""
    s = Solid(); L = next(q for q in PLACE["landmarks"] if q["kind"] == which); at = np.array(L["at"], float); tiers = PLAN[which]; west = which == "concert_hall"; g0 = tiers[0]["ground"]
    GRAN = m("stone", (.52, .50, .465), .62, 0, 1.2); GRAN2 = m("stone", (.44, .425, .40), .55, 0, .6); GLASS = m("glass", (.028, .038, .040), .05, .15, 4); CAP = m("plain", (.50, .50, .49), .35, .7); fine = lv == 0; low = None; face = np.array([-1.0, .12] if west else [1.0, .1]); face /= np.linalg.norm(face)
    for i, t in enumerate(tiers):
        p = Polygon(np.array(t["ring"]) - at).buffer(0); p = p.buffer(1.5, join_style="mitre").buffer(-1.5, join_style="mitre").simplify(.9 if lv < 2 else 2.2); p = max(geoms(p), key=lambda q: q.area); ring = np.asarray(p.exterior.coords)[:-1]; y0 = -1.5 if i == 0 else tiers[i - 1]["top"] - g0; y1 = t["top"] - g0; s.light(max(y0, 0), .55 if i else .8)
        a, b, nn, *_ = edges(ring, 1)
        for A, B, N in zip(a, b, nn):
            W = np.linalg.norm(B - A); r = (B - A) / max(W, 1e-6); toward = float(N @ face); mid = (A + B) / 2
            if toward > .1 and 0 < i < 4 and W > 2.5 and np.linalg.norm(mid + at - L["entry"]) < 17:                           # folded glass between two steps, leaning out over the entrance
                k = max(1, int(W / 5.5))
                for j in range(k):
                    P, Q = A + r * W * j / k, A + r * W * (j + 1) / k; M = (P + Q) / 2 + N * .9; out = N * 1.1 * (y1 - y0) / 9
                    for S0, S1 in ((P, M), (M, Q)):
                        q = [(S0[0], y0, S0[1]), (S1[0], y0, S1[1]), (S1[0] + out[0], y1, S1[1] + out[1]), (S0[0] + out[0], y1, S0[1] + out[1])]; n3 = np.cross(np.subtract(q[1], q[0]), np.subtract(q[3], q[0])); n3 *= 1 if n3 @ [N[0], 0, N[1]] > 0 else -1; s.quad(*q, n3, GLASS); s.quad(*q, -n3, DARK)
                        if fine:
                            for h in np.arange(0, 1.001, 1 / max(1, round((y1 - y0) / 3.2))): s.rod(np.add(np.multiply(q[0], 1 - h), np.multiply(q[3], h)), np.add(np.multiply(q[1], 1 - h), np.multiply(q[2], h)), .07, STEEL, 4)
                for e, sg in ((A, -1), (B, 1)):
                    o3 = N * 1.1 * (y1 - y0) / 9
                    for g in (1, -1): s.flat([[(e[0], y0, e[1]), (e[0] + o3[0], y1, e[1] + o3[1]), (e[0], y1, e[1])]], (r[0] * g, 0, r[1] * g), STEEL)
                s.cap(Polygon([A, B, B + N * 2.6, A + N * 2.6]), y1, CAP); s.cap(Polygon([A, B, B + N * 2.6, A + N * 2.6]), y1 - .02, SOFFIT, False); s.quad((*(A + N * 2.6)[:1], y1 - .5, (A + N * 2.6)[1]), ((B + N * 2.6)[0], y1 - .5, (B + N * 2.6)[1]), ((B + N * 2.6)[0], y1, (B + N * 2.6)[1]), ((A + N * 2.6)[0], y1, (A + N * 2.6)[1]), (N[0], 0, N[1]), CAP); continue
            if i == 0 and W > 5 and (toward > .2 or N[1] > .5) and lv < 2:       # the low stone hall: tall gates between broad piers
                k = max(1, int(W / 4.4)); st = W / k; s.panel(A, N, W, y0, y1, GRAN2, [rect(st * (j + .5) - 1.35, 0.02, 2.7, 5.0) for j in range(k)], .9, m("plain", (.03, .026, .022), .5), None)
                if fine:
                    for j in range(k):
                        c = st * (j + .5)
                        for x in np.arange(-1.2, 1.21, .24): q = A + r * (c + x) - N * .45; s.rod((q[0], 0, q[1]), (q[0], 5.0, q[1]), .025, BRONZE, 4)
                        for y in (.5, 2.4, 4.4): q0, q1 = A + r * (c - 1.35) - N * .45, A + r * (c + 1.35) - N * .45; s.rod((q0[0], y, q0[1]), (q1[0], y, q1[1]), .04, BRONZE, 4)
                else: q0, q1 = A - N * .45, B - N * .45; s.quad((q0[0], 0, q0[1]), (q1[0], 0, q1[1]), (q1[0], 5, q1[1]), (q0[0], 5, q0[1]), (N[0], 0, N[1]), m("louvre", (.075, .05, .03), .4, .5, .24))
                continue
            if W < .05: continue
            slots = []
            if W > 9 and i and y1 - y0 > 5 and lv < 2: slots = [rect(x, y0 + 1.6, .55, y1 - y0 - 3.0) for x in np.arange(3.0, W - 3, 6.0)]      # narrow slits in the long walls
            s.panel(A, N, W, y0, y1, GRAN if i % 2 else GRAN2, slots, .5, GLASS)
        if lv < 2: s.band(ring, y1 - .28, y1 + .06, .14, CAP)
        s.cap(p, y1, GRAVEL if i > 1 else GRAN2)
    s.light(0, 0); s.cap(Polygon(np.array(L["paving"]) - at), .04, m("stone", (.36, .335, .30), .85, 0, .8))                     # the city's ground is open under every house it leaves out
    if lv < 2: [s.box(x - 2.4, x + 2.4, y1, y1 + 1.9, z - 1.6, z + 1.6, m("louvre", (.36, .36, .35), .6, .3, .3)) for x, z in (np.array(L["plant"]) - at)]
    return s

# --------------------------------------------------------------------------------------------- the round arena by the water
def arena(lv):
    """White drum with a flat oval roof; long glass front with sunshades and a curved light mesh towards the boulevard, broad stairs. Outline and roof (38.4 and 40.7 m): scan. Local frame: world axes, origin = middle of the roof."""
    s = Solid(); fine = lv == 0; at = np.array(PLACE["landmarks"][1]["at"], float); raw = Polygon(np.array(PLAN["arena"]) - at); hull = raw.buffer(-13).buffer(13).simplify(.4 if fine else 1.0); ring = clock(np.asarray(hull.exterior.segmentize(6 if fine else 10).coords)); ring = np.asarray(max(geoms(Polygon(ring)), key=lambda q: q.area).exterior.coords)[:-1]
    CREAM = m("stone", (.61, .595, .56), .7, 0, 2.4); BAND = m("paint", (.66, .65, .62), .55); GL = m("glass", (.022, .034, .038), .05, .2, 5); south_west = np.array([-.93, .37]); street = lambda n: float(n @ south_west)
    ins = lambda d: np.asarray(max(geoms(Polygon(ring).buffer(d)), key=lambda q: q.area).simplify(.15).exterior.coords)[:-1]; s.light(0, .45)
    ped = np.array(PLAN["arena_foot"]) - at; foot = Polygon(ped).union(Polygon(ring).buffer(2.5)).simplify(.6); fr = np.asarray(foot.exterior.coords)[:-1]
    s.wall(fr, -1.5, 6.4, m("stone", (.50, .48, .44), .75, 0, 1.2), smooth=30, each=lambda q, n, l: GL if street(n) > .72 and l > 3 else True); s.cap(foot, 6.4, m("stone", (.42, .41, .385), .85, 0, 1.2)); s.band(fr, 6.0, 7.4, .2, BAND)
    s.light(6.4, .7); s.wall(ring, 6.4, 33.2, CREAM, smooth=30, each=lambda q, n, l: GL if street(n) > .28 else True); a, b, nn, *_ = edges(ring, 30); L = np.linalg.norm(b - a, axis=1)
    if lv < 2:
        for y in np.arange(11.2, 33, 4.4):                                       # floor bands: deep shades before the glass, a shallow joint on the closed wall
            for A, B, N, l in zip(a, b, nn, L):
                w = 1.5 if street(N) > .28 else .22; P, Q = A + N * w, B + N * w; s.quad((P[0], y, P[1]), (Q[0], y, Q[1]), (Q[0], y + .45, Q[1]), (P[0], y + .45, P[1]), (N[0], 0, N[1]), BAND)
                if w > 1 or fine: s.quad((A[0], y + .45, A[1]), (B[0], y + .45, B[1]), (Q[0], y + .45, Q[1]), (P[0], y + .45, P[1]), (0, 1, 0), BAND); s.quad((A[0], y, A[1]), (B[0], y, B[1]), (Q[0], y, Q[1]), (P[0], y, P[1]), (0, -1, 0), SOFFIT)
        for i, (A, N, l) in enumerate(zip(a, nn, L)):                            # slim white masts carry the roof's edge
            if street(N) > .28 and i % (2 if fine else 3) == 0: q = A + N * 2.6; s.rod((q[0], 6.4, q[1]), (q[0], 33.4, q[1]), .28, BAND, 10 if fine else 5)
    # curved mesh of lamps before the glass
    k = [i for i in range(len(a)) if street(nn[i]) > .80]
    for i in k: A, B, N = a[i] + nn[i] * 1.9, b[i] + nn[i] * 1.9, nn[i]; s.quad((A[0], 15.8, A[1]), (B[0], 15.8, B[1]), (B[0], 28.4, B[1]), (A[0], 28.4, A[1]), (N[0], 0, N[1]), m("mesh", (.10, .10, .105), .5, .3, 0))
    # roof: a broad white edge with a round nose, flat dish above
    s.light(33.2, .8); lipo = [(1.0, 33.2), (4.6, 34.0), (5.5, 34.7), (5.7, 35.5), (5.3, 36.3), (3.0, 37.4), (-4.0, 38.4)] if lv < 2 else [(1.0, 33.2), (5.4, 34.8), (-4.0, 38.4)]
    n2 = (lambda e: (e[3] + e[4]) / 2)(edges(ring, 60)); vn = edges(ring, 60)[3]; prev = None
    for (d0, h0), (d1, h1) in zip(lipo, lipo[1:]): s.wall(a + vn * d0, h0, h1 if h1 > h0 else h0 + .01, BAND if d1 >= -3 else m("paint", (.60, .595, .58), .7), ring1=a + vn * d1, smooth=60)
    s.cap(Polygon(a + vn * -4.0).buffer(0), 38.4, GRAVEL); s.cap(Polygon(a + vn * 1.02).buffer(0).difference(Polygon(ring).buffer(-.3)), 33.2, SOFFIT, False); inner = ins(-14); s.prism(inner, 38.4, 40.7, BAND, m("roof", (.52, .52, .50), .9), ring1=None, smooth=40)
    for i in range(0, len(a), 7 if lv else 5):
        if lv < 2: q = a[i] - vn[i] * 9; s.box(q[0] - 2, q[0] + 2, 38.4, 40.0, q[1] - 1.5, q[1] + 1.5, m("louvre", (.4, .4, .39), .6, .3, .3))
    # stair towers at the four notches of the outline
    for q in geoms(raw.difference(Polygon(ring).buffer(.3))):
        if q.area > 6: s.prism(np.asarray(q.convex_hull.simplify(.4).exterior.coords)[:-1], 0, 36.0, CREAM, GRAVEL, smooth=20)
    # stairs from the pavement to the terrace
    if lv < 2:
        a, b, nn, *_ = edges(fr, 1); L = np.linalg.norm(b - a, axis=1); STEP = m("stone", (.47, .46, .43), .85, 0, 2.0); s.light(0, .2)
        for i in np.argsort([-street(n) - l * .004 for n, l in zip(nn, L)])[:3]:
            A, B, N, l = a[i], b[i], nn[i], L[i]; r = (B - A) / l; w = min(l * .8, 24); c = (A + B) / 2; steps = 40 if fine else 10; h = 6.4 / steps; run = .34 * 40 / steps
            for j in range(steps):
                P, Q = c - r * w / 2 + N * run * j, c + r * w / 2 + N * run * j; y = 6.4 - h * j; P1, Q1 = P + N * run, Q + N * run; s.quad((P[0], y, P[1]), (Q[0], y, Q[1]), (Q1[0], y, Q1[1]), (P1[0], y, P1[1]), (0, 1, 0), STEP); s.quad((P1[0], y - h, P1[1]), (Q1[0], y - h, Q1[1]), (Q1[0], y, Q1[1]), (P1[0], y, P1[1]), (N[0], 0, N[1]), STEP)
            for sg in (-1, 1):
                e = c + r * sg * (w / 2 + .25); f = e + N * run * steps; ww = r * .25; v = [(e - ww, 7.4), (e + ww, 7.4), (f + ww, 1.0), (f - ww, 1.0)]; p3 = [(q[0], y, q[1]) for q, y in v]; s.quad(*p3, (N[0] * .4, 1, N[1] * .4), BAND)
                for g in (-1, 1): e1, f1 = e + ww * g, f + ww * g; s.quad((e1[0], -1.5, e1[1]), (f1[0], -1.5, f1[1]), (f1[0], 1.0, f1[1]), (e1[0], 7.4, e1[1]), (r[0] * g, 0, r[1] * g), BAND)
                s.quad(((f - ww)[0], -1.5, (f - ww)[1]), ((f + ww)[0], -1.5, (f + ww)[1]), ((f + ww)[0], 1, (f + ww)[1]), ((f - ww)[0], 1, (f - ww)[1]), (N[0], 0, N[1]), BAND)
    return s


KINDS = dict(exo_tower=exo_tower, arena=arena, campanile=campanile, deco_tower=deco_tower, concert_hall=lambda lv: hall(lv, "concert_hall"), opera_house=lambda lv: hall(lv, "opera_house"))
REACH = dict(exo_tower=(280, 900), arena=(230, 700), campanile=(130, 450), deco_tower=(110, 400), concert_hall=(150, 500), opera_house=(150, 500))     # metres from the middle of the building where level 1 and level 2 begin

if __name__ == "__main__":
    cp = os.path.join(OUT, "catalogue.json"); cat = json.load(open(cp)) if os.path.exists(cp) else dict(schema="p992.landmarks/1", landmarks={})
    for k in sys.argv[1:] or KINDS:
        tr = []
        for lv in range(3):
            n, v = KINDS[k](lv).write(os.path.join(OUT, f"{k}_{lv}")); tr.append(n)
            if lv == 0: b = [np.round(v.min(0), 1).tolist(), np.round(v.max(0), 1).tolist()]
        cat["landmarks"][k] = dict(places=["miami"], width=round(b[1][0] - b[0][0], 1), depth=round(b[1][2] - b[0][2], 1), height=b[1][1], bounds=b, triangles=tr, material="city_landmark", reach=REACH[k]); print(k, b, tr, flush=True)
    os.makedirs(OUT, exist_ok=True); json.dump(cat, open(cp, "w"), indent=1)
