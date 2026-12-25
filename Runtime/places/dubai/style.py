"""How Dubai builds: glass towers on podiums, beige stone grids, white balcony stacks, every tower with its own crown; cream flat-roofed villas. Used by wg_buildings.City."""
import numpy as np

STONE = ["cdbfa6", "d9cdb8", "c2b190", "e2d9c8", "b9a88c", "d6cbb9"]
CREAM = ["e6dac2", "dccbab", "efe7d8", "d2bf9c", "e9e0cf", "cdbb9a", "f1ece1"]
STYLES = {
    "mirror": dict(fam="glass", fh=3.9, gh=7.5, bay=1.55, w=1.5, h=3.2, sill=.35, wall=["7e8b93", "93a0a6", "66747d", "a9b4b8"], par=2.2, frame="fixed"),
    "stone": dict(fam="masonry", fh=3.5, gh=7.0, bay=3.2, w=1.9, h=2.0, sill=.7, wall=STONE, par=2.0, frame="fixed", mat="dxb_stone", far="dxb_stone_far", age=(.1, .5)),
    "balcony": dict(fam="condo", fh=3.3, gh=6.0, bay=3.9, w=3.1, h=2.4, sill=.05, wall=["f1efe9", "e6e2d8", "dcd3c2", "ece7dc"], par=1.6, frame="slider3", age=(.1, .45)),
    "low": dict(fam="masonry", fh=3.3, gh=4.2, bay=3.4, w=1.5, h=1.5, sill=.95, wall=CREAM, par=1.0, frame="slider", mat="dxb_stone", far="dxb_stone_far", age=(.4, 1.0)),
    "villa_dxb": dict(fam="villa", fh=3.5, gh=3.7, bay=4.2, w=1.5, h=1.7, sill=.8, wall=CREAM, par=1.0, frame="casement", pitched=.12, age=(.3, .9))}


def classify(city, h):
    if h.kind in ("roof", "shelter", "carport", "parking"):
        return None
    h.look = look(city, h)
    return STYLES[h.look]["fam"], h.look


def look(city, h):
    r, H = h.r, h.H
    if h.z_min or H > 230:
        return "mirror"
    if H > 40:
        k = r.random()
        return "mirror" if k < .5 else "stone" if k < .74 else "balcony"
    if h.kind in ("house",) or (h.area < 620 and H < 12):
        return "villa_dxb"
    if h.kind == "industrial" or h.area > 2500 and H < 11:
        return "low"
    return "low"


def dress(city, m, h, w, rows, lod, rk, wc, top):
    """Vertical fins and floor bands on glass, piers on stone: relief that the low sun can catch."""
    if getattr(h, "look", None) not in ("mirror", "stone", "low", "villa_dxb"):
        return
    up = [q for q in rows if q[0] > 0]
    if lod > 1 or w.L < 3 or w.hide > 0:
        return
    r = np.random.default_rng(int(h.seed * 1e6) if hasattr(h, "seed") else 1)
    c = np.array([*(h.trim if h.look != "mirror" else h.frame), .3])
    k = r.random()
    if h.look == "mirror" and up:
        f0 = np.array([q[7] for q in up])
        if k < .4:                                                         # floor bands
            w.box(m, "trim", 0, w.L, f0 - .12, f0 + .12, 0, .16, c, "ftb")
        if k > .3:                                                         # fins on every second or third mullion
            s = up[0][4] * (2 if k < .7 else 3)
            u = np.arange(s, w.L - .1, s)
            if len(u) and len(u) < 90:
                w.box(m, "trim", u - .05, u + .05, h.gh, top, 0, .3, c, "flr")
    elif h.look == "stone" and up:
        n, cw = up[0][3], up[0][4]
        u = w.off + cw * np.arange(0, n + 1, 2)
        w.box(m, "dxb_stone", u - .3, u + .3, h.gh, top, 0, .28, np.array([*h.wall, .3]), "flr")
        w.box(m, "dxb_stone", 0, w.L, h.gh - .5, h.gh + .1, 0, .5, np.array([*h.trim, .3]), "ftb")
    elif up or rows:
        w.box(m, "dxb_stone", 0, w.L, top - .3, top, 0, .14, np.array([*h.trim, .5]), "ftb")
        if h.look == "low" and lod == 0:
            for f, a, b, n, cw, hw, kind, v0, fh in rows:
                for i in range(n):
                    if rk.random() < .4:
                        x = w.off + cw * (i + .5)
                        w.box(m, "roof_unit", x - .42, x + .42, a - .8, a - .2, .05, .4, np.array([.72, .70, .64, .8]), "flrtb")


def roof(city, m, h, deck, lod):
    """Every tall tower ends differently: set-back boxes, a mast, a slanted screen or a lattice ring."""
    if h.H < 90 or lod > 2 or h.z_min or h.style == "canopy":
        return
    from wg_buildings import Wall
    from wg_ground import polys
    r = np.random.default_rng(int(h.seed * 1e6) if hasattr(h, "seed") else 1)
    k = int(r.integers(4))
    z, p = h.roof_z + h.par, h.poly
    col = np.array([*(h.frame if h.look == "mirror" else h.wall), .3])

    def ring(g, z0, z1, mat="trim"):
        q = np.asarray(g.exterior.coords)[:, :2]
        for a, b in zip(q[:-1], q[1:]):
            if np.hypot(*(b - a)) > .3:
                w = Wall(a, b, 0)
                w.box(m, mat, 0, w.L, z0, z1, -.25, 0, col, "fkt")
    big = lambda g: max(polys(g), key=lambda q: q.area, default=None)
    import shapely
    orient = shapely.geometry.polygon.orient
    s = np.sqrt(p.area)
    if k in (0, 1):
        for i in range(1, 4):
            g = big(p.buffer(-s * .09 * i, join_style=2))
            if g is None or g.area < 20:
                break
            ring(orient(g), z - 2.5, z + s * .16 * i)
        c = p.representative_point()
        if k == 1:
            t = Wall(np.array([c.x - .5, c.y]), np.array([c.x + .5, c.y]), 0)
            hh = h.H * .16
            t.box(m, "trim", .1, .9, z - 2, z + hh * .6, -.4, .4, col, "flrk")
            t.box(m, "trim", .35, .65, z + hh * .6, z + hh, -.15, .15, col, "flrkt")
    elif k == 2:
        ring(orient(p), z - .1, z + s * .28)
    else:
        q = np.asarray(orient(p).exterior.coords)[:-1, :2]
        a = q @ np.array([np.cos(h.seed * 6), np.sin(h.seed * 6)])
        t = (a - a.min()) / max(np.ptp(a), 1)
        zz = z + t * s * .55
        n = len(q)
        for i in range(n):
            j = (i + 1) % n
            f = np.array([[*q[i], z - .1], [*q[j], z - .1], [*q[j], zz[j]], [*q[i], zz[i]]])
            m.quads("trim", np.stack([f, f[[1, 0, 3, 2]]]), col=col)


def plants(P, props):
    """Date palms at the kerbs, on the medians and in the gardens; clipped shrubs by the villas."""
    import wg_common as C
    from wg_ground import polys
    seed = P.G.seed
    for q in P.G.P.points:
        if q["tags"].get("natural") == "tree":
            P.put("palm_date", q["xy"], C.rng(seed, "tree", q["id"]), near=1.6)
    for t in props.trees if props else []:
        r = C.rng(seed, "kerb", round(t[0], 1), round(t[1], 1))
        if r.random() < .6:
            P.put("palm_date", t[:2], r, near=6)
    for g in polys(P.G.median):
        q, r = P.scatter(g.buffer(-1.0), 1.0, "median") if not g.buffer(-1.0).is_empty else ([], None)
        for x in q:
            P.put("palm_date", x, r, near=6)
    for h in P.K.houses:
        if h.near and getattr(h, "look", "") in ("villa_dxb", "low"):
            r = C.rng(seed, h.id, "yard")
            e = h.poly.buffer(2.6).exterior
            for _ in range(int(min(4, e.length / 25))):
                p = e.interpolate(r.uniform(0, e.length))
                P.put("palm_date" if r.random() < .6 else "hedge", (p.x, p.y), r, near=4, wall=1.6, road=2.0)


def tile(city, m, i, j, lod):
    from shapely.geometry import box

    import wg_common as C
    C.place_module("dubai", "extra").tile(city.g, city, m, box(i * 256, -(j + 1) * 256, (i + 1) * 256, -j * 256), lod)


def props(G, K, PR):
    import wg_common as C
    C.place_module("dubai", "extra").props(G, K, PR)
