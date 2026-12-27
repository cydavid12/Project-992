"""Carriageways of the driven roads with 1.5 m beside them, filled by build.py: no podium, step, canopy post or terrace of any kit may stand on them."""
import numpy as np
GROUND = []       # the district's ground (fx/ground.py: Ground), filled by build.py; empty without a state.pkl
HOUSES = []       # outlines of the whole district: [STRtree, ids], filled by build.py
ROADS = []        # lanes and 1.5 m: [polygons, their STRtree]
WIDE = []         # the same from the built carriageway (parking lanes, mouths of junctions), where there is a state.pkl


def near(p):
    import shapely
    q = WIDE or ROADS; k = q[1].query(p, predicate="intersects") if q else []
    return shapely.union_all([q[0][i] for i in k]) if len(k) else None


def clear(p, more=0.4):
    """The outline p without the part that lies on a road (and `more` metres for what stands out of the wall). Plans of the known towers come from another map than the roads: a podium reached 8 m into Flagler Street."""
    r = near(p.buffer(more))
    if r is None or p.intersection(r).area < 0.5: return p
    q = p.difference(r.buffer(more, quad_segs=3)).buffer(-1.0, join_style=2).buffer(1.0, join_style=2); q = max(q.geoms, key=lambda g: g.area) if hasattr(q, "geoms") and len(q.geoms) else q
    return p if q.is_empty else type(p)(q.exterior).simplify(0.25)


def room(points, out, most):
    """Free metres in front of the points (x east, y north) in the direction out, up to `most`."""
    if not (WIDE or ROADS): return most
    import shapely
    P = np.asarray(points, float); r = near(shapely.MultiPoint(P).buffer(most + 0.5))
    if r is None: return most
    d = np.arange(0.0, most + 0.24, 0.25); hit = shapely.contains_xy(r, *(P[:, None] + np.asarray(out, float) * d[None, :, None]).transpose(2, 0, 1)).any(0)
    return float(d[max(int(np.argmax(hit)) - 1, 0)]) if hit.any() else most
