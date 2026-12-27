"""Step 6: all tiles of a district -> cache/worldgen/<slug>/tiles/*.glb, wear maps and instance lists, ready for the engine pack (godot/pack.gd) and for Blender.

    python3 Runtime/worldgen/wg_tiles.py miami [--only x0,y0,x1,y1 (tile numbers)] [--jobs 4]
Levels: 0 full; 1 flat walls with windows in the shader; 2 shells; 3 large shells over the coarse ground.
"""
import gzip
import hashlib
import json
import math
import os
import sys
import time

import numpy as np
import shapely

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402
import wg_grime                                                            # noqa: E402
import wg_bridge                                                           # noqa: E402
import wg_rail                                                             # noqa: E402
import wg_state                                                            # noqa: E402
from shapely.geometry import LineString, Point, Polygon, box                        # noqa: E402

T = 256
WORN = ("Biscayne Boulevard", "Southeast 2nd Street", "Southeast 2nd Avenue", "Northeast 13th Street")        # rt/streets: downtown streets that photographs show patched and driven dark
G = K = PR = PL = NEAR = SEEN = FINE = RAIL = None


def load_seen(slug):
    """The visibility list of wg_seen.py: ({house: sides}, {(i, j): {"ground": 16 x 16 cells, "deck": ...}} grown by one 16 m cell) or None."""
    f = os.path.join(C.HERE, "seen_%s.json" % slug)
    if not os.path.exists(f):
        return None
    J = json.load(open(f))
    at = {}
    for k, e in J["tiles"].items():
        i, j = map(int, k.split("_"))
        for n, v in e.items():
            for r in range(16):
                b = int(v["cells"][r * 4:r * 4 + 4], 16)
                for c in range(16):
                    if b >> (15 - c) & 1:
                        for a in (-1, 0, 1):
                            for d in (-1, 0, 1):
                                x, y = i * 16 + c + a, j * 16 + r + d
                                at.setdefault((x // 16, y // 16), {}).setdefault(n, np.zeros((16, 16), bool))[y % 16, x % 16] = True
    return J["houses"], at


def under_fronts(slug, K, SEEN):
    """A hand-finished front seldom fills the outline of its house, which hid the ground there from the list: those cells count as seen."""
    try:
        skip = set(json.load(open(os.path.join(C.HERE, "..", "facades", "replace_%s.json" % slug)))["skip"])
    except OSError:
        skip = set()
    for h in K.houses:                                                 # a hand-finished front seldom fills the outline of its house, which hid the ground there from the list
        if h.id in skip and h.id in SEEN[0]:
            g = h.poly.buffer(18)
            x0, y0, x1, y1 = (math.floor(v / 16) for v in g.bounds)
            for x in range(x0, x1 + 1):
                for y in range(y0, y1 + 1):
                    if g.intersects(box(x * 16, y * 16, x * 16 + 16, y * 16 + 16)):
                        r = -y - 1
                        SEEN[1].setdefault((x // 16, r // 16), {}).setdefault("ground", np.zeros((16, 16), bool))[r % 16, x % 16] = True


SURFACE = {"asphalt", "road_concrete", "asphalt_lot", "pavement", "plaza", "concrete_lot", "grass", "pitch", "dune", "sand", "pool", "ballast"}


def known_towers():
    """True when Runtime/facades builds the towers that are younger than the map: then the far skyline may let go of them near the drive."""
    try: return bool(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "facades", "replace_%s.json" % G.D["slug"]))).get("known"))
    except OSError: return False


def far_towers(slug, _keep={}):
    """Outlines of the towers that Runtime/skyline draws in this place, by tile: the two far levels leave them out, or two different towers would stand in one spot."""
    if slug not in _keep:
        f = os.path.join(C.HERE, "..", "skyline", "towers.json.gz"); _keep[slug] = {}
        if slug == "miami" and os.path.exists(f):
            for t in json.load(gzip.open(f, "rt"))["towers"] + json.load(open(os.path.join(os.path.dirname(f), "known.json")))["towers"]:
                _keep[slug].setdefault((math.floor(t["c"][0] / T), math.floor(-t["c"][1] / T)), []).extend(Polygon(b["ring"]).buffer(1.0) for b in t["body"])
    return _keep[slug]


def cull(m, i, j, only, over=None):
    """Keeps the triangles of a mesh that touch a cell of this tile that can be seen. over: cells of decks, whose lines and rails belong to the ground mesh."""
    o = C.Mesh()
    for mat, l in m.parts.items():
        cells = only if over is None or mat in SURFACE else over if only is None else only | over
        if cells is None:
            continue
        for v, f, *q in l:
            p = np.concatenate([v[f], v[f].mean(1, keepdims=True)], 1)
            t = v[f].mean(1, keepdims=True)
            p[:, :3] += (t - p[:, :3]) * 1e-3                              # a corner on the line between two cells belongs to its triangle's side
            x, y = np.floor(p[..., 0] / 16).astype(int) - i * 16, np.floor(-p[..., 1] / 16).astype(int) - j * 16
            k = cells[y.clip(0, 15), x.clip(0, 15)].any(1)
            if k.any():
                u, w = np.unique(f[k], return_inverse=True)
                o.parts.setdefault(mat, []).append((v[u], w.reshape(-1, 3), *[a[u] for a in q]))
    return o


_FAR = None
BASE = .55                                                                 # metres the bed lies under the lowest ground round it


def bed(i, j, lod):
    """Coarse land under everything, never culled: whatever a level, a trimmed cell or a house that is not built leaves open shows earth there, not the sea or the sky under the houses. 32 m squares, under the lowest ground nearby."""
    g = 32.0
    B = box(i * T, -(j + 1) * T, (i + 1) * T, -j * T)
    land = shapely.intersection(G.shore.buffer(0) if not G.shore.is_valid else G.shore, B)
    land = land.buffer(-1.0).intersection(B.buffer(-1e-6)) if not land.contains(B) else land      # not to the very edge: sea walls and beaches end the land themselves
    o = C.Mesh()
    out = B.difference(box(*G.shore.bounds))                                # beyond the map of the ground: land is where houses stand, or they would stand in the open sea
    if out.area > 1:
        k = [q for q in K.tree.query(B.buffer(60)) if not K.houses[q].z_min]
        land = land.union(shapely.union_all([box(*K.houses[q].poly.bounds).buffer(45, quad_segs=1) for q in k]).intersection(out))
    if land.is_empty:
        return o
    X, Y = np.meshgrid(np.arange(9) * g + i * T, np.arange(9) * g - (j + 1) * T)
    a, b = np.meshgrid(np.arange(-g, g + 1, 8.0), np.arange(-g, g + 1, 8.0))
    near = np.stack([X[..., None] + a.ravel(), Y[..., None] + b.ravel()], -1)
    z = G.H(near).min(-1) - BASE
    if out.area > 1:
        global _FAR
        if _FAR is None:
            from scipy.spatial import cKDTree
            h = [q for q in K.houses if not q.z_min]
            _FAR = cKDTree(np.array([q.c for q in h])), np.array([float(np.min(q.zg)) for q in h])
        q = np.stack([X, Y], -1)
        b = G.shore.bounds
        k = (X < b[0]) | (X > b[2]) | (Y < b[1]) | (Y > b[3])
        z[k] = _FAR[1][_FAR[0].query(q[k], k=4)[1]].min(-1) - BASE
    if G.deck and G.low.intersects(B.buffer(g)):                           # there the ground was pushed down by 35 cm, or as far as the deck wants
        k = shapely.dwithin(G.low, shapely.points(np.stack([X, Y], -1)), g * 1.5)
        z[k] -= 1.2
    cells = shapely.box(X[:-1, :-1], Y[:-1, :-1], X[1:, 1:], Y[1:, 1:])
    V, F, n = [], [], 0
    from wg_ground import ear, polys
    shapely.prepare(land)
    full = shapely.contains(land, cells)
    for r, c in np.argwhere(shapely.intersects(land, cells)):
        if full[r, c]:
            q = [(np.array([[X[r, c], Y[r, c]], [X[r, c + 1], Y[r, c]], [X[r + 1, c + 1], Y[r + 1, c + 1]], [X[r, c], Y[r + 1, c]]]), np.array([[0, 1, 2], [0, 2, 3]]))]
        else:
            q = [ear(p) for p in polys(shapely.intersection(land, cells[r, c]).simplify(1.0)) if p.area > 1]
        for v, f in q:
            if len(f):
                u, w = (v[:, 0] - X[r, c]) / g, (v[:, 1] - Y[r, c]) / g
                h = (z[r, c] * (1 - u) + z[r, c + 1] * u) * (1 - w) + (z[r + 1, c] * (1 - u) + z[r + 1, c + 1] * u) * w
                V.append(np.c_[v, h]); F.append(f + n); n += len(v)
    if n:
        V, F = np.concatenate(V), np.concatenate(F)
        o.add("concrete_lot", V, F, n=np.tile([[0, 0, 1.]], (n, 1)), uv=V[:, :2])
    return o


def families(K, lod_of=None):
    """Upper volumes belong to the house they stand on: all are seen, and shown at a level, when one is, or a tower would hang in the air over a podium that was left out. A raised volume with nothing under it goes down to the ground."""
    fam = {}
    for h in K.houses:
        fam.setdefault(h.part_of if "#" in h.id else h.id, []).append(h)
    for l in fam.values():
        reach, big = max(h.reach for h in l), any(h.H >= 14 or h.area >= 900 for h in l)
        for h in l:
            h.reach, h.big, h.home = reach, big, l[0].c if "#" not in l[0].id else h.c
            h.shade = h.shade or (reach > 0 and h.id not in SEEN[0]) if SEEN is not None else h.shade
    n = 0
    for h in K.houses:
        if not h.z_min or h.style == "canopy":
            continue
        under = [o.poly for o in (K.houses[k] for k in K.tree.query(h.poly, predicate="intersects")) if o is not h and o.foot < h.base - .1 and o.roof_z + max(o.par, 0) >= h.base - .2]
        if shapely.union_all(under).intersection(h.poly).area < .5 * h.poly.area if under else True:
            h.foot = float(np.min(h.zg)) - .6; n += 1
    return n


CELL = 64                                                                  # metres; a whole house belongs to the cell of its centre
NO_SHADE = {"sign", "rail_glass", "pool", "steam", "jp_sign", "jp_lantern"}      # lie on a wall that throws the shadow, or are glass
INSET = .25                                                                # deeper than the panes of level 0 (.17 to .22 m): a flat body never shades the glass in front of it


def body(m, h, flat):
    """What throws a house's shadow: positions only, no window frames. flat: made from level 1, whose window fields lie in the plane of the wall and are drawn back behind the glass."""
    far = {"facade", h.st.get("far", "facade")}
    inside = h.poly.buffer(.06)
    V, F, k = [], [], 0
    for mat, l in m.parts.items():
        if mat in NO_SHADE:
            continue
        for v, f, n, *_ in l:
            if mat in ("trim", "wyn_bits"):                                              # frames and bars stand in the opening, rails, tables and fins in front of the house
                c = v[f].mean(1)
                f = f[~shapely.contains_xy(inside, c[:, 0], c[:, 1])]
                if not len(f):
                    continue
            if flat and mat in far:
                q = v.reshape(-1, 4, 3)
                u = q[:, 1] - q[:, 0]
                u /= np.maximum(np.linalg.norm(u, axis=1, keepdims=True), 1e-9)
                e = 0 if h.style == "glass" else .2                        # wider than the field: no light through the gap at its edge. Glass fronts reach the corner
                s = np.array([[-e, -e], [e, -e], [e, e], [-e, e]])
                v = (q - INSET * n.reshape(-1, 4, 3) + s[None, :, :1] * u[:, None] + s[None, :, 1:] * [0, 0, 1]).reshape(-1, 3)
            V.append(v)
            F.append(f + k)
            k += len(v)
    o = C.Mesh()
    if V:
        o.add("shade", np.concatenate(V), np.concatenate(F), n=np.array([[0, 0, 1.]]))
    return o


def houses(hs, lod, i, j):
    """Nodes of the houses of one tile. Level 0: per cell of 64 m `houses_<c>` near and `houses_<c>_far` (level 1) beyond, so the engine leaves out what is behind or beside the camera and draws
    real openings only where they can be told from drawn ones; `houses_<c>_body` and `houses_<c>_plain` throw the shadow, near and beyond. Farther levels: `houses` and its `houses_plain`."""
    N, far = {}, far_towers(G.D["slug"])
    put = lambda n, m: N.setdefault(n, C.Mesh()).merge(m)
    for h in hs:
        if lod == 3 and not getattr(h, "big", h.H >= 14 or h.area >= 900):
            continue
        if lod > 1 and any(p.contains(Point(c)) for p in far.get((i, j), ()) for c in (h.c, getattr(h, "home", h.c))):      # Runtime/skyline draws this tower out there
            continue
        seen = [SEEN is None or not l or h.reach >= (0, 165, 600, 1450)[l] or l == 1 and h.shade for l in range(4)]      # False: never seen from where this level is shown
        if lod == 0:
            c = "houses_%d" % (min(3, max(0, int((h.c[0] - i * T) // CELL))) + 4 * min(3, max(0, int((-h.c[1] - j * T) // CELL))))
            a, b = K.build(h, 0), K.build(h, 1)
            put(c, a)
            put(c + "_body", body(a, h, False))
            put(c + "_plain", body(b, h, True))
            if seen[1]:
                put(c + "_far", b)
        elif seen[lod]:
            a = K.build(h, lod)
            put("houses", a)
            put("houses_plain", body(a, h, True))
    return N


def wear(i, j, n=512):
    """Road wear of one tile, 256 / n metres per pixel (0.5; 0.25 within 15 m of the set path): R wheel paths, G oil line of each lane, B distance to the kerb (0 at the kerb, 1 from 1.6 m), A patches of newer asphalt."""
    from PIL import Image, ImageDraw, ImageFilter
    from scipy import ndimage
    k = 2                                                                  # drawn at twice the size
    N = n * k
    q4 = n // 512                                                          # blur and noise keep their size in metres
    pad = 32 * q4
    W = N + 2 * pad
    s = N / T
    px = lambda q: [((x - i * T) * s + pad, (-y - j * T) * s + pad) for x, y in q]
    B = box(i * T, -(j + 1) * T, (i + 1) * T, -j * T).buffer(pad / s)
    im = [Image.new("L", (W, W)) for _ in range(4)]
    d = [ImageDraw.Draw(x) for x in im]
    road = G.car.intersection(B)
    from wg_ground import polys
    if road.is_empty:
        return None
    for p in polys(road):
        d[2].polygon(px(p.exterior.coords), fill=255)
        for h in p.interiors:
            d[2].polygon(px(h.coords), fill=0)
    for l in G.links:
        if not l.poly.intersects(B):
            continue
        for a, b, p, rev in l.prof:
            q = np.linspace(a, b, max(2, int((b - a) / 3)))
            for u, w, dr in p["lanes"]:
                u = -u if rev else u
                if l.kind != "service":
                    for o in (-.86, .86):
                        d[0].line(px(l.at(q, u + o)), fill=210, width=int(.62 * s))
                    d[1].line(px(l.at(q, u)), fill=95, width=int(.7 * s))
        if l.kind == "service":
            continue
        r = C.rng(G.seed, l.id, "patch")                                   # trenches and repairs
        for _ in range(r.poisson(l.length / (30 if l.name in WORN else 55))):
            s0 = r.uniform(0, l.length)
            u0, u1 = float(np.interp(s0, l.s, l.ul)), float(np.interp(s0, l.s, l.ur))
            if r.random() < .4:                                            # across the road
                g = l.strip(u0, u1, s0, min(l.length, s0 + r.uniform(.6, 1.4)))
            else:
                c = r.uniform(u0 + 1, u1 - 1)
                hw = r.uniform(.35, 1.4)
                g = l.strip(max(u0, c - hw), min(u1, c + hw), s0, min(l.length, s0 + r.uniform(1.5, 14)))
            for q in polys(g):
                d[3].polygon(px(q.exterior.coords), fill=int(r.uniform(60, 250)))
    for jn in G.juncs:                                                     # oil builds up where cars wait
        for a in jn["arms"]:
            l = G.link(a["link"])
            if a["incoming"] and a["control"] != "none" and l.poly.intersects(B):
                sg = -1 if a["end"] else 1
                pf = l.prof[-1 if a["end"] else 0]
                q = np.clip(a["s_edge"] + sg * np.array([5.5, 24]), 0, l.length)
                for u, w, dr in pf[2]["lanes"]:
                    d[1].line(px(l.at(q, -u if pf[3] else u)), fill=230, width=int(.75 * s))
    a = [np.asarray(x.filter(ImageFilter.GaussianBlur(f)), float) for x, f in zip(im, (1.6 * q4, 2.2 * q4, 0, .6))]
    a[0] *= np.interp(ndimage.gaussian_filter(np.random.Generator(np.random.PCG64(abs(i * 971 + j) + 3)).standard_normal((W // q4, W // q4)), 14).repeat(q4, 0).repeat(q4, 1), [-.03, .03], [.55, 1])
    dist = ndimage.distance_transform_edt(a[2] > 127) / s
    a[2] = np.clip(dist / 1.6, 0, 1) * 255
    m = np.dstack(a)[pad:-pad, pad:-pad]
    m = m.clip(0, 255).astype(np.uint8)                                   # one channel at a time: a resized RGBA picture is multiplied by its alpha, which erased all wear
    return Image.merge("RGBA", [Image.fromarray(m[..., c].copy()).resize((n, n), Image.BOX) for c in range(4)])


def causeway_lamps():
    """Single-arm lamps behind the barrier of roads outside the town, far apart."""
    for l in G.links:
        if l.urban or l.bridge or l.kind not in ("trunk", "motorway") or l.length < 40:
            continue
        r = C.rng(G.seed, l.id, "lamps")
        for s in np.arange(r.uniform(10, 40), l.length - 5, 52.0):
            h = l.heading(s)
            rt = np.array([h[1], -h[0]])
            p = l.at(s, float(np.interp(s, l.s, l.wall)) + 1.0 if hasattr(l, "wall") else float(np.interp(s, l.s, l.ur)) + 1.5)      # behind the barrier
            if PR.ok(p, .25, .5, .9):
                PR.put("lamp_cobra", p, -rt, r, .3, lean=.25)
                PR.by.setdefault((math.floor(p[0] / T), math.floor(-p[1] / T)), []).append(PR.items[-1])


def bridge_lamps():
    """Lamps on the parapets of the long bridges, on the right of each carriageway."""
    for n, (p, z, d) in enumerate(wg_bridge.lamp_rows(G)):
        r = C.rng(G.seed, "bridge lamp", n)
        PR.items.append(("lamp_cobra", (float(p[0]), float(p[1]), z - .03), math.atan2(-d[0], d[1]), [.75, round(float(r.random()), 3), 0, round(float(r.beta(2, 3)), 3), 0, 0]))
        PR.by.setdefault((math.floor(p[0] / T), math.floor(-p[1] / T)), []).append(PR.items[-1])


def hand_made():
    """Houses that make room for hand-made landmarks: ids and rings (x east, y north). Only where the model has been built, so that no gap can appear."""
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
    try:
        L = json.load(open(os.path.join(root, "Runtime/venue", G.D["slug"], "place.json")))["landmarks"]
    except OSError:
        return set(), []
    L = [q for q in L if os.path.exists(os.path.join(root, "cache/venue/build/landmarks", q["kind"] + "_0.bin"))]
    return {i for q in L for i in q["skip"]}, [Polygon([(x, -z) for x, z in q["clear"]]) for q in L if q["clear"]]


def tile(ij):
    i, j = ij
    t = time.time()
    B = box(i * T, -(j + 1) * T, (i + 1) * T, -j * T)
    detail = B.intersection(box(*G.D["detail_box"])).area > 1
    hs = [K.houses[k] for k in K.tree.query(B)]
    hs = [h for h in hs if i * T <= h.c[0] < (i + 1) * T and -(j + 1) * T <= h.c[1] < -j * T]
    try: skip = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "facades", "replace_%s.json" % G.D["slug"]))); keep, skip = set(skip.get("keep", [])), set(skip["skip"])
    except OSError: skip = keep = set()
    gone, rings = hand_made(); skip |= gone                                           # known buildings that stand there as models (Runtime/venue/<slug>/place.json)
    hs = [h for h in hs if h.id in keep or h.id not in skip and h.id.split("#")[0] not in skip]      # a front may stand in for one upper volume only
    if RAIL and RAIL.skip: hs = [h for h in hs if h.id not in RAIL.skip]      # halls of the elevated railway: wg_rail.py builds them open, with the track through them
    for h in hs:                                                  # tower or set-back floors behind a hand-finished front: down into its roof, which is not at the scan's height to the centimetre
        if h.id in keep: h.foot = h.base - 2.5
    hs = [h for h in hs if not any(r.contains(Point(h.c[0], h.c[1])) for r in rings)]
    cells = {"ground": np.ones((16, 16), bool), "deck": np.ones((16, 16), bool)} if SEEN is None else SEEN[1].get((i, j), {})
    if SEEN is not None:
        hs = [h for h in hs if h.id in SEEN[0] or h.shade]
    far = far_towers(G.D["slug"])
    o = (i * T, -j * T, 0)
    rec = {"x": i, "y": j, "houses": len(hs), "lods": []}
    for lod in range(4):
        if not detail and lod < 2 or lod == 0 and NEAR is not None and ij not in NEAR:      # full detail only beside the set path
            continue
        nodes = {}
        if detail and cells:
            g = G.tile_mesh(i, j, T, min(lod, 1))
            if lod == 0:
                wg_grime.edges(g, C.rng(G.seed, i, j, "kerb grime"), g)
                wg_grime.edges(G.bridge_mesh, C.rng(G.seed, i, j, "deck grime"), G.bridge_mesh)
            if SEEN is not None:
                g, G.bridge_mesh = cull(g, i, j, cells.get("ground"), cells.get("deck")), cull(G.bridge_mesh, i, j, cells.get("deck"))
            if g.parts:
                nodes["ground"] = g
            if G.bridge_mesh.parts:
                nodes["bridges"] = G.bridge_mesh
            if G.verge_mesh.parts and SEEN is not None:
                G.verge_mesh = cull(G.verge_mesh, i, j, cells.get("ground"))
            if G.verge_mesh.parts:                                         # turf edges beside the set path (rt/streets); a node of its own: it throws no shadow
                nodes["verge"] = G.verge_mesh
            wg_bridge.finish(G, nodes, B, min(lod, 1))                     # bascule leaves as nodes of their own, what stands beside them
        m = bed(i, j, lod)
        if m.parts:
            nodes["bed"] = m                                                # a node of its own: no check, wheel or sea measures it as ground
        if RAIL and detail:
            RAIL.tile(nodes, B, min(lod, 1))                               # guideways, their columns and stations: in the node of the bridges, whose materials they share
        nodes.update(houses(hs, lod, i, j))
        b = C.Mesh()
        from wg_buildings import own
        style = own(G.D["slug"])
        if style and hasattr(style, "tile"):
            style.tile(K, b, i, j, lod)
        if b.parts:
            nodes["houses_own"] = b                                         # what the place adds, throws its own shadow
        b = nodes.get("houses") or C.Mesh()                                 # the houses themselves: the node of the additions once took their place, and at level 1 every house of such a tile was gone
        inst = PR.tile(i, j, lod) if PR and detail else {}
        if SEEN is not None:
            both = cells.get("ground", np.zeros((16, 16), bool)) | cells.get("deck", False)
            inst = {k: [r for r in v if both[min(15, max(0, int(r[2] // 16))), min(15, max(0, int(r[0] // 16)))]] for k, v in inst.items()}
            inst = {k: v for k, v in inst.items() if v}
        if lod == 0 and inst:
            wg_grime.posts(G, inst, i, j, C.rng(G.seed, i, j, "post grime"), b, PR.car)
        for n in ("ground", "bridges"):                            # one draw call: all decals of a tile live with its houses
            if n in nodes and "grime" in nodes[n].parts:
                b.parts.setdefault("grime", []).extend(nodes[n].parts.pop("grime"))
        if b.parts:
            nodes["houses"] = b
        if PL and detail and lod < 3 and PL.tile(i, j):
            inst["plants"] = PL.tile(i, j)
        if not nodes and not inst:
            continue
        f = f"tile_{i}_{j}_lod{lod}"
        nodes = {k: m for k, m in nodes.items() if m.parts}
        C.write_glb(C.out(G.D["slug"], "tiles", f + ".glb"), nodes, o)
        n = sum(m.tris() for k, m in nodes.items() if not k.endswith(C.EXTRA))
        json.dump(inst, open(C.out(G.D["slug"], "tiles", f + ".json"), "w"))
        rec["lods"].append({"file": f, "level": lod, **({"far_towers": True} if lod > 1 and far.get((i, j)) else {}), **({"known_towers": True} if lod < 2 and known_towers() else {}), "triangles": n, "instances": {k: len(v) for k, v in inst.items() if k != "plants"}})
    if detail and cells.get("ground") is not None:
        w = wear(i, j, 1024 if (i, j) in FINE else 512)
        if w is not None:
            w.save(C.out(G.D["slug"], "tiles", f"wear_{i}_{j}.png"))
            rec["wear"] = True
            if any(l.name in WORN and l.poly.intersects(B) for l in G.links):
                rec["tone"] = .46                                          # how much darker the driven width is than the rest; 0.3 elsewhere
    rec["seconds"] = round(time.time() - t, 1)
    json.dump(rec, open(C.out(G.D["slug"], "tiles", f"rec_{i}_{j}.json"), "w"))            # finished: --resume can skip it
    return rec


def main():
    global G, K, PR, PL, NEAR, SEEN, FINE, RAIL
    import argparse
    import multiprocessing as mp
    p = argparse.ArgumentParser()
    p.add_argument("slug")
    p.add_argument("--only")
    p.add_argument("--shops", action="store_true", help="only tiles with shop fronts (Runtime/venue/rebuild_fronts.sh)")
    p.add_argument("--resume", action="store_true", help="keep tiles finished since the district was last prepared (after an interrupted run)")
    p.add_argument("--jobs", type=int, default=4)
    a = p.parse_args()
    t = time.time()
    G, K = wg_state.load(a.slug)
    sys.path.append(os.path.join(C.ROOT, "Runtime", "streets"))
    import wg_props                                                        # rt/streets: furniture, signals, lamps
    PR = wg_props.Props(G, K)
    from wg_buildings import own
    if hasattr(own(a.slug), "props"):                                      # furniture that only this place has
        own(a.slug).props(G, K, PR)
    RAIL = wg_rail.Rail(a.slug, G)
    from scipy.spatial import cKDTree
    causeway_lamps()
    bridge_lamps()
    RAIL.clear(PR)
    K.furniture = cKDTree(np.array([it[1][:2] for it in PR.items if not it[0].startswith(("stud", "hump"))]))
    if hasattr(own(a.slug), "plants"):                                     # a place with its own trees; elsewhere rt/nature plants (wg_nature.py)
        import wg_plants
        PL = wg_plants.Plants(G, K, PR)
    print("furniture", len(PR.items))
    D = G.D
    NEAR = C.path_tiles(D)
    line = C.path_line(D)
    way = line.buffer(15) if line is not None else None
    FINE = {(i, j) for i, j in NEAR or () if way.intersects(box(i * T, -(j + 1) * T, (i + 1) * T, -j * T))}
    SEEN = load_seen(a.slug)
    if SEEN is None:
        print("no visibility list (wg_seen.py): everything is built")
    else:
        K.seen = SEEN[0]
        for h in K.houses:
            e = SEEN[0].get(h.id, {})
            r = [v for k, v in e.items() if k != "top"]
            h.reach = max([v[3] for v in r] + ([2500] if "top" in e else [0]))
            d = line.distance(h.poly) if line is not None and h.near else 1e9
            h.shade = d < 400 and h.roof_z + h.par > .25 * d and not e      # unseen, but its shadow falls on the drive when the sun stands 14 degrees high
        under_fronts(a.slug, K, SEEN)
        print(families(K), "raised volumes stood on nothing and go down to the ground now")
        print(sum(h.id in SEEN[0] for h in K.houses), "of", len(K.houses), "houses can be seen;", sum(h.shade for h in K.houses), "more stand as plain blocks for their shadow", flush=True)
    b = D["box"]
    todo = set()
    d = D["detail_box"]
    for i in range(math.floor(d[0] / T), math.ceil(d[2] / T)):
        for j in range(math.floor(-d[3] / T), math.ceil(-d[1] / T)):
            todo.add((i, j))
    for h in K.houses:
        if SEEN is not None and h.id not in SEEN[0] and not h.shade:
            continue
        todo.add((math.floor(h.c[0] / T), math.floor(-h.c[1] / T)))
    if a.only:
        x0, y0, x1, y1 = map(int, a.only.split(","))
        todo = {q for q in todo if x0 <= q[0] <= x1 and y0 <= q[1] <= y1}
    if a.shops:
        todo &= {(math.floor(h.c[0] / T), math.floor(-h.c[1] / T)) for h in K.houses if h.near for w in K.walls(h) if w.shop and (r := K.grid(h, w)) and r[0][0] == 0 and r[0][6] == "shopfront"}
    print(len(todo), "tiles, prepared in", round(time.time() - t, 1), "s", flush=True)
    kept = []
    if a.resume:
        since = os.path.getmtime(C.out(a.slug, "state.pkl"))
        for q in sorted(todo):
            r = C.out(a.slug, "tiles", "rec_%d_%d.json" % q)
            if os.path.exists(r) and os.path.getmtime(r) > since:
                kept.append(json.load(open(r)))
                todo.discard(q)
        print("resuming:", len(kept), "tiles kept,", len(todo), "to do", flush=True)
    with mp.get_context("fork").Pool(a.jobs) as pool:
        R = [r for r in pool.imap_unordered(tile, sorted(todo, key=lambda q: abs(q[0]) + abs(q[1])), chunksize=1) if r["lods"]] + [r for r in kept if r["lods"]]
    import wg_net
    net = json.dumps(wg_net.network_json(G.links, G.juncs)).encode()       # first the network, then the tiles that name it
    with open(C.out(a.slug, "network.json"), "wb") as fh:
        fh.write(net)
    md5 = hashlib.md5(net).hexdigest()
    f = C.out(a.slug, "tiles.json")
    if (a.only or a.shops) and os.path.exists(f):
        J = json.load(open(f))
        if J.get("network_md5") != md5 and any((r["x"], r["y"]) not in {(q["x"], q["y"]) for q in R} for r in J["tiles"]):
            md5 = "mixed"
        k = {(r["x"], r["y"]) for r in R}
        R += [r for r in json.load(open(f))["tiles"] if (r["x"], r["y"]) not in k]
    R.sort(key=lambda r: (r["x"], r["y"]))
    json.dump({"slug": a.slug, "tile": T, "origin": D["origin"], "utc": D.get("utc", -5), "credits": G.P.credits, "network_md5": md5, "tiles": R}, open(f, "w"), indent=0)
    json.dump({"schema": "p992.buildings/1", "frame": "x east, y north, metres; Godot = (x, z, -y)", "buildings": [
        {"id": h.id, "footprint": np.asarray(h.poly.exterior.coords)[:, :2].round(2).tolist(), "base": round(h.base, 2), "roof": round(h.roof_z, 2), "top": round(h.roof_z + h.par, 2), "storeys": h.n + (h.gh > 0),
         "ground_storey": round(h.gh, 2), "storey": round(h.fh, 2), "style": h.style, "height_from": h.src, **({"part_of": h.part_of} if "#" in h.id else {}), "tile": [math.floor(h.c[0] / T), math.floor(-h.c[1] / T)]} for h in K.houses if h.near]}, open(C.out(a.slug, "buildings.json"), "w"))
    json.dump({"frame": "x east, y north, metres; yaw about +Y in radians, 0 = north", "length": 6.7, "bays": G.bays}, open(C.out(a.slug, "bays.json"), "w"))   # painted parking bays, for the director
    print(len(R), "tiles written,", round(time.time() - t, 1), "s; most triangles", sorted(((l["triangles"], l["file"]) for r in R for l in r["lods"]), reverse=True)[:4])


if __name__ == "__main__":
    main()
