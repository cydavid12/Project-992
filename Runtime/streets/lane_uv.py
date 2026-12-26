"""Road coordinates for road and paint meshes, so that road_wg and paint_wg can lay seams, joints, repairs, tyre paths and tar where a paver and traffic leave them. Called by rt/worldgen (wg_ground.py, wg_decks.py).
UV  = (metres along the road, metres across it, stretched so that every lane border lies on a multiple of LANE). Along: links are stretched to whole slabs (170 m: 1.2 %, more on very short links), so the joints of one link go on in the next.
UV2 = direction of the lane in engine axes, its length 1 + trust. Trust is 1 on the open road and falls to 0 at junctions, driveways and link ends: there the shader leaves out all that hangs on a lane."""
import math, zlib
import numpy as np, shapely
from shapely.geometry import LineString
from shapely.strtree import STRtree
LANE, SLAB = 3.6, 6.0          # the shader (driven.gdshaderinc) uses the same two numbers

def borders(prof):
    """Lane borders of one profile in metres right of the link, left to right, and the number of the one nearest the middle: it stays number 0 when lanes join or leave."""
    q = sorted((-u if prof[3] else u, w) for u, w, *_ in prof[2]["lanes"])
    if not q: return np.array([-LANE, 0., LANE]), 1
    b = np.array([q[0][0] - q[0][1] / 2, *[(a[0] + a[1] / 2 + c[0] - c[1] / 2) / 2 for a, c in zip(q, q[1:])], q[-1][0] + q[-1][1] / 2])
    return b, int(np.argmin(np.abs(b)))
def across(l, s, u):
    """Offset u in stretched metres; s says which profile holds."""
    s, u = np.asarray(s, float), np.asarray(u, float); r = u.copy(); ends = [p[1] for p in l.prof]
    for k in np.unique(i := np.clip(np.searchsorted(ends, s), 0, len(ends) - 1)):
        b, o = borders(l.prof[k]); m = i == k; v = u[m]; n = (np.arange(len(b)) - o) * LANE
        r[m] = np.where(v < b[0], n[0] + v - b[0], np.where(v > b[-1], n[-1] + v - b[-1], np.interp(v, b, n)))
    return r
def ends(G):
    """Where the lanes of every link begin and end: {link: [(from, over how many metres)] * 2}. A bend in the map without a crossing only blends the odd metre."""
    if not hasattr(G, "_lane_ends"):
        G._lane_ends = {}
        for j in G.juncs:
            for a in j["arms"]: G._lane_ends.setdefault(a["link"], {})[a["end"]] = (a["s_edge"], 3.) if len(j["arms"]) > 2 else None
    return G._lane_ends
def locate(l, xy):
    """Metres along and to the right, going on straight beyond both ends."""
    s = shapely.line_locate_point(LineString(l.p), shapely.points(xy)); t = np.stack([np.interp(s, l.s, l.t[:, i]) for i in (0, 1)], 1); d = xy - l.at(s)
    a = np.where((s < .01) | (s > l.length - .01), (d * t).sum(1), 0.); return s + a, d[:, 0] * t[:, 1] - d[:, 1] * t[:, 0]
def on_link(G, l, xy):
    """UV and trust of points that belong to link l. xy: triangles or quads (n, corners, 2); each of them uses one profile."""
    xy = np.asarray(xy, float); n, c = xy.shape[:2]; s, u = locate(l, xy.reshape(-1, 2)); mid = np.repeat(s.reshape(n, c).mean(1), c); E = ends(G).get(l.id, {})
    k = np.ones(len(s)) * (l.kind != "service")
    for e in (0, 1):
        at = E.get(e) or ((l.length if e else 0.), 1.2); k *= np.clip(((at[0] - s) if e else (s - at[0])) / at[1], 0, 1)
    m = max(1, round(l.length / SLAB)); s = s * m * SLAB / max(l.length, .1) + SLAB / 2 + SLAB * (zlib.crc32(str(l.id).encode()) % 500)
    return np.stack([s, across(l, mid, u)], 1).reshape(n, c, 2), (k * k * (3 - 2 * k)).reshape(n, c)
def ground(G, xy):
    """UV and UV2 for a triangle soup (3 n, 2) of road or paint on the ground: every triangle takes the nearest road whole, a driveway only where no street is near."""
    t = np.asarray(xy, float).reshape(-1, 3, 2); c = shapely.points(t.mean(1)); uv, k = t.copy(), np.zeros(t.shape[:2]); far = np.full(len(t), 1e9)
    if not hasattr(G, "_lane_trees"):
        q = [l for l in G.links if not l.bridge]; q = [l for l in q if l.kind != "service"], [l for l in q if l.kind == "service"]; G._lane_trees = [(q, STRtree([LineString(l.p) for l in q])) for q in q if q]
    for L, tree in G._lane_trees:
        (a, b), r = tree.query_nearest(c, return_distance=True, all_matches=False); half = np.array([max(np.abs(L[i].ul).max(), np.abs(L[i].ur).max()) for i in b]); use = (far[a] > 0) & (r - half < far[a] - 1)
        for i in np.unique(b[use]): m = a[use & (b == i)]; uv[m], k[m] = on_link(G, L[i], t[m])
        far[a[use]] = np.maximum(r[use] - half[use], 0)
    return uv.reshape(-1, 2), G.lane_dir(np.asarray(xy, float).reshape(-1, 2)) * (1 + k.reshape(-1, 1))
