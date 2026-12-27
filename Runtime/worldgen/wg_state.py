"""Ground and houses of a district, prepared once and kept in cache/worldgen/<slug>/state.pkl (rebuilt when the sources change)."""
import hashlib
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wg_common as C                                                      # noqa: E402


def load(slug, fresh=False):
    import geo
    import wg_buildings
    import wg_ground
    h = hashlib.sha256()
    for f in ("wg_net.py", "wg_ground.py", "wg_decks.py", "wg_bridge.py", "wg_paint.py", "wg_buildings.py", os.path.join("districts", slug + ".json")):
        h.update(open(os.path.join(C.HERE, f), "rb").read())
    for f in ("style.py", "marks.py", "beach.py", "wynwood.py", "design.py"):
        if os.path.exists(C.place_file(slug, f)):
            h.update(open(C.place_file(slug, f), "rb").read())
    for f in ("steady.py", "street_paint.py", "lane_uv.py", "measured_%s.json" % slug):                       # rt/streets: lanes, kerbs and paint
        f = os.path.join(C.ROOT, "Runtime", "streets", f)
        if os.path.exists(f):
            h.update(open(f, "rb").read())
    for f in C.measured_files(slug):
        if os.path.exists(f):
            h.update(open(f, "rb").read())
    q = os.path.join(C.ROOT, "Runtime", "director", "paths", slug + ".json")             # the road gives way to the set path
    if os.path.exists(q):
        h.update(open(q, "rb").read())
    for n in ("place.json", "place.npz"):
        h.update(str(os.path.getsize(os.path.join(geo.CACHE, C.district(slug)["geo_slug"], n))).encode())
    p = C.out(slug, "state.pkl")
    if not fresh and os.path.exists(p):
        k, g, c = pickle.load(open(p, "rb"))
        if k != h.hexdigest() and os.environ.get("P992_KEEP_STATE"):        # only for changes that draw houses differently and move nothing (Runtime/venue/rebuild_fronts.sh): saves the long preparation
            pickle.dump((h.hexdigest(), g, c), open(p + ".part", "wb"))
            os.replace(p + ".part", p)
            k = h.hexdigest()
        if k == h.hexdigest():
            g.houses = c
            return g, c
    g = wg_ground.Ground(slug)
    npz, g.P._npz = g.P._npz, None
    import shapely
    from shapely.geometry import box
    g.markings(C.Mesh(), box(0, 0, 1, 1), 0)                              # plans all paint and parking bays
    c = wg_buildings.City(g)
    pickle.dump((h.hexdigest(), g, c), open(p + ".part", "wb"))
    os.replace(p + ".part", p)
    g.houses = c
    return g, c
