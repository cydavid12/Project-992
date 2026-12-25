"""Where low plants stand (called by place.py for one tile s): beds and hedges against houses, front hedges along the pavement, planted medians, rings round trees, pots at shop doors, shed fronds.
Beds are irregular polygons in s.beds: cover_mask.py keeps the lawn out of them and the ground shader shows soil there. Few kinds per quarter: gardens of a street resemble each other, and every kind costs draws.
Seeds are own ones, so trees stay where they were."""
import math
import numpy as np, shapely
from shapely.geometry import LineString, Point
from shapely.ops import substring, unary_union
E = shapely.Polygon()
PAL = [("bed_ixora", "bed_liriope"), ("bed_croton", "bed_wedelia"), ("bed_ixora", "bed_wedelia"), ("bed_agave", "bed_muhly"), ("bed_croton", "bed_liriope"), ("bed_muhly", "bed_liriope")]          # tall and low kind that go together
NEAR = {"bed_liriope": .95, "bed_wedelia": 1.15, "bed_ixora": 1.15, "bed_croton": 1.15, "bed_agave": 1.25, "bed_muhly": .95, "bed_bromeliad": .95}          # metres from one to the next
FLAT = ("bed_liriope", "bed_wedelia", "bed_bromeliad", "fallen_frond", "potted")          # too low for the laser scan, or not a plant for it: they may stand where it saw nothing
lines = lambda g: [q for q in getattr(g, "geoms", [g]) if q.geom_type in ("LineString", "LinearRing") and q.length > 0]
class Low:
    def __init__(s, t, G, lamps, ocean, noise):
        s.t, s.G, s.lamps, s.ocean, s.g = t, G, lamps, ocean, np.random.default_rng([992, 88, t.i + 5000, t.j + 5000]); t.beds = getattr(t, "beds", []); s.noise = noise
        s.yard = unary_union([t.cl.get("lawn", E), t.cl.get("grass", E)]).buffer(-.30); shapely.prepare(s.yard); shapely.prepare(t.flat)
    def palette(s, x, y): return PAL[int(s.noise(x, y, 420, 11) * 5.99) % 6]
    def put(s, sp, x, y, yaw=None, scale=1., wide=1., raised=.10, v=None):
        if s.lamps is not None and s.lamps.query([x, y])[0] < .55 or s.G.car.distance(Point(x, y)) < .45: return False
        g = s.g; return s.t.put(sp, x, y, scale=float(scale), v=int(g.choice(4, p=[.38, .36, .20, .06] if sp == "hedge" else [.45, .35, .1, .1])) if v is None else v, yaw=float(g.uniform(0, 6.283) if yaw is None else yaw + (math.pi if g.random() < .5 else 0)), check=False, r=.45, dry=0. if g.random() < .85 else float(g.uniform(.05, .35)), raised=raised, real=sp in FLAT or sp.startswith("bed_") and scale < .6, wide=wide)
    def bed(s, pts, r=.62):          # a chain of circles of unequal size: soil with a soft, uneven rim
        if len(pts): s.t.beds.append(unary_union([Point(p).buffer(r * (.8 + .5 * s.noise(p[0], p[1], 1.7, 5)), 4) for p in pts]))
    def walk(s, line, q0, q1, step, ok):          # middle, heading of every piece of a run
        q = q0
        while q + step <= q1:
            a, b = line.interpolate(q), line.interpolate(q + step); q += step; m = ((a.x + b.x) / 2, (a.y + b.y) / 2)
            if a.distance(b) > step * .92 and ok.contains(Point(m)): yield m, math.atan2(b.y - a.y, b.x - a.x)
    def row(s, kind, line, q0, q1, ok, scale, soil=.62):
        pts = []; step = {"hedge": 1., "bougain_wall": 1.2}.get(kind) or NEAR[kind]; k = scale if kind in ("hedge", "bougain_wall") else 1.
        for m, yaw in s.walk(line, q0, q1, step * (1 if kind == "hedge" else k), ok):
            pts.append(m)
            if s.g.random() < (.97 if kind == "hedge" else .90):
                j = (0, .015) if kind == "hedge" else (.10, .07); z = scale * s.g.uniform(.97, 1.03) if kind == "hedge" else scale * s.g.uniform(.80, 1.18); s.put(kind, m[0] + s.g.normal(0, j[1]), m[1] + s.g.normal(0, j[1]), yaw + s.g.normal(0, j[0]), z, wide=round(1.0 / z, 2) if kind == "hedge" else 1.)
        s.bed(pts, soil); return pts
    def yards(s):          # planting against the walls
        for h in s.t.houses:
            r1, r2 = (LineString(h.poly.buffer(d, join_style=2).exterior.coords) for d in (.80, 1.55)); L = r1.length; c = h.poly.centroid; tall, low = s.palette(c.x, c.y); g = s.g; style = g.choice(["hedge", "colour", "bougain", "none"], p=[.30, .42, .08, .20]); q = g.uniform(0, 5); size = g.uniform(.62, 1.02)
            while q < L - 2 and style != "none":
                e = min(L, q + g.uniform(3, 13)); a = {"hedge": "hedge", "bougain": "bougain_wall"}.get(style, tall); s.row(a, r1, q, e, s.yard, size if a == "hedge" else g.uniform(.8, 1.1) if a == "bougain_wall" else 1.)
                if g.random() < .55 and s.yard.contains(r1.interpolate((q + e) / 2)): f = r2.length / L; s.row(low if g.random() < .8 else "bed_bromeliad", r2, q * f, e * f - .4, s.yard, .95, .5)
                q = e + g.uniform(1.4, 8)
    def front(s):          # clipped hedges of front gardens and of the park along the pavement (low there: the sea stays in sight)
        edge = s.yard.buffer(-.30).boundary.intersection(s.t.flat.buffer(1.35)) if not s.yard.is_empty and not s.t.flat.is_empty else E
        for l in lines(shapely.line_merge(edge) if edge.geom_type == "MultiLineString" else edge):
            if l.length < 5: continue
            m = l.interpolate(.5, True); sea = s.ocean is not None and s.ocean.contains(m); g = s.g; q = g.uniform(0, 6); size = g.uniform(.48, .58) if sea else g.uniform(.6, 1.05); urban = s.G.urban.contains(m); kind = "hedge" if sea or g.random() < .75 else s.palette(m.x, m.y)[0]
            while q < l.length - 3 and urban:
                e = min(l.length, q + g.uniform(5, 26))
                if g.random() < (.72 if sea else .42): s.row(kind, l, q, e, s.yard, size if kind == "hedge" else 1., .55)
                q = e + g.uniform(1.6, 7)
    def patches(s, area, cover, wave=13.):          # free planting: groups and gaps
        if area.is_empty: return
        shapely.prepare(area); x0, y0, x1, y1 = area.bounds; k = 1.02; X, Y = np.meshgrid(np.arange(math.floor(x0 / k), x1 / k), np.arange(math.floor(y0 / (k * .87)), y1 / (k * .87))); q = np.stack([(X.ravel() + .5 * (Y.ravel() % 2)) * k, Y.ravel() * k * .87], 1); q = q[shapely.contains_xy(area, *q.T)]
        if not len(q): return
        on = s.noise(q[:, 0], q[:, 1], wave, 21); kind = s.noise(q[:, 0], q[:, 1], 7., 33); pts = []
        for p, a, b in zip(q, on, kind):
            if a < 1 - cover: continue
            pts.append(p); tall, low = s.palette(*p); sp = tall if b > .58 and a > 1 - cover + .07 else low          # the lower kind makes the rim
            if s.g.random() < .92 * k / NEAR[sp] ** 1.6: s.put(sp, *(p + s.g.normal(0, .10, 2)), scale=s.g.uniform(.78, 1.12))
        s.bed(pts, .70)
    def trees(s, tall):          # soil and low growth round trunks in lawns; shed fronds below palms
        T = s.t; g = s.g
        for k in list(T.P):
            if k.split("|")[0] not in tall: continue
            for i in range(0, len(T.P[k]), 7):
                x, y = T.P[k][i] + T.i * 256, -(T.P[k][i + 2] + T.j * 256); p = Point(x, y)
                if not s.yard.contains(p): continue
                if g.random() < .30:
                    r = g.uniform(.55, .95); a = np.arange(g.integers(3, 7)) * 6.283 / 5 + g.uniform(0, 6); sp = ("bed_bromeliad", s.palette(x, y)[1])[int(g.random() < .6)]; pts = [(x + math.cos(b) * r * .85, y + math.sin(b) * r * .85) for b in a]; pts = [q for q in pts if s.yard.contains(Point(q))]; [s.put(sp, *q, yaw=b + 1.57, scale=g.uniform(.7, 1.)) for q, b in zip(pts, a)]; s.bed([(x, y)] + pts, .6)
                elif k.startswith(("palm_coconut", "palm_royal")) and g.random() < .16:
                    b = g.uniform(0, 6.283); q = (x + math.cos(b) * g.uniform(1.8, 2.8), y + math.sin(b) * g.uniform(1.8, 2.8))
                    if s.yard.buffer(-1.4).contains(Point(q)): s.put("fallen_frond", *q, scale=g.uniform(.8, 1.05), raised=.10)
    def pots(s, shops):          # in pairs beside doors, only on wide pavements; the terraces of Ocean Drive have their own
        for h in s.t.houses:
            if shops is None or not shops.intersects(h.poly): continue
            r = LineString(h.poly.buffer(.55, join_style=2).exterior.coords); g = s.g; q = g.uniform(1, 14); v = int(g.integers(4))
            while q < r.length - 3:
                if g.random() < .5:
                    for d in (0, g.uniform(1.9, 2.8)):
                        a, b = r.interpolate(q + d), r.interpolate(q + d + .4)
                        if s.t.flat.contains(a) and s.G.car.distance(a) > 2.7 and not (s.ocean is not None and s.ocean.contains(a)): s.put("potted", a.x, a.y, math.atan2(b.y - a.y, b.x - a.x), g.uniform(.92, 1.08), raised=float(np.ravel(s.G.kerb_h(np.array([[a.x, a.y]])))[0]) + .03, v=v)
                q += g.uniform(9, 24)
def run(t, G, lamps, ocean, noise, tall):
    s = Low(t, G, lamps, ocean, noise); s.yards(); s.front(); m = t.cl.get("median", E).buffer(-.62).intersection(G.urban) if not t.cl.get("median", E).is_empty else E; s.patches(m, .62); s.trees(tall); com = getattr(G, "commercial", None); s.pots(None if com is None or com.is_empty else com.intersection(t.B.buffer(20)))
def scanned(t, x, y, h, long, noise):
    """What the laser saw as low growth: kind by height and by how drawn-out its surroundings are. A hedge is long; a bed is broad."""
    if h > 1.35: return "bougainvillea" if noise(x, y, 60, 9) > .84 and h < 2.3 else "seagrape"
    if long: return "hedge"
    a, b = PAL[int(noise(x, y, 420, 11) * 5.99) % 6]; return a if h > .42 else b
