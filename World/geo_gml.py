"""Read Project PLATEAU CityGML (EPSG:6697) into triangle meshes and footprints. Used by geo_fetch only (needs lxml, mapbox_earcut)."""
import numpy as np

SURF = {"RoofSurface": 1, "WallSurface": 2, "GroundSurface": 3, "OuterCeilingSurface": 4, "OuterFloorSurface": 5, "ClosureSurface": 6}


def tag(e):
    return e.tag.rsplit("}", 1)[-1] if isinstance(e.tag, str) else ""


def rings(poly):
    """[outer, hole, ...] as (n, 3) arrays of lat, lon, height without the repeated last point."""
    out = []
    for part in poly:
        k = tag(part)
        if k in ("exterior", "interior"):
            for pl in part.iter():
                if tag(pl) == "posList":
                    a = np.array(pl.text.split(), float).reshape(-1, 3)
                    if len(a) > 3:
                        out.append(a[:-1])
    return out


def triangulate(rs):
    """Triangles of a planar polygon with holes given in metres."""
    import mapbox_earcut as ec
    o = rs[0]
    n = np.zeros(3)
    for p, q in zip(o, np.roll(o, -1, 0)):
        n += np.cross(p - o[0], q - o[0])
    if np.linalg.norm(n) < 1e-6:
        return None
    ax = int(np.argmax(np.abs(n)))
    v = np.concatenate(rs)
    uv = np.delete(v, ax, 1)
    f = ec.triangulate_float64(uv, np.cumsum([len(r) for r in rs]).astype(np.uint32)).reshape(-1, 3).astype(int)
    if not len(f):
        return None
    t = v[f]
    if np.dot(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]).sum(0), n) < 0:
        f = f[:, ::-1]
    return v, f


class Mesh:
    def __init__(self):
        self.v, self.f, self.c, self.n = [], [], [], 0

    def add(self, vf, code):
        if vf is None:
            return
        v, f = vf
        self.v.append(v); self.f.append(f + self.n); self.c.append(np.full(len(f), code)); self.n += len(v)

    def arrays(self):
        if not self.v:
            return None
        return np.concatenate(self.v), np.concatenate(self.f), np.concatenate(self.c)


def to_local(rs, frame):
    return [np.c_[frame.xy(r[:, 1], r[:, 0]), r[:, 2]] for r in rs]


def text(e, name):
    for c in e:
        if tag(c) == name:
            return (c.text or "").strip()
    return None


def objects(path, kinds):
    from lxml import etree
    for _, e in etree.iterparse(path, events=("end",), huge_tree=True):
        if tag(e) == "cityObjectMember":
            for o in e:
                if tag(o) in kinds:
                    yield o
            e.clear()
            while e.getprevious() is not None:
                del e.getparent()[0]


def first_pos(o):
    for p in o.iter():
        if tag(p) == "posList":
            a = p.text.split(None, 3)
            return float(a[0]), float(a[1])


def lod_of(e):
    """Level of the nearest lodN... ancestor."""
    while e is not None:
        t = tag(e)
        if t.startswith("lod") and t[3:4].isdigit():
            return int(t[3])
        e = e.getparent()
    return -1


def surfaces(o):
    """(level, thematic surface element or None, polygon) for every polygon of an object."""
    for p in o.iter():
        if tag(p) == "Polygon":
            s, e = None, p.getparent()
            while e is not None and e is not o:
                if tag(e) in SURF or tag(e) in ("TrafficArea", "AuxiliaryTrafficArea"):
                    s = e
                    break
                e = e.getparent()
            yield lod_of(p), s, p


def buildings(path, frame, keep):
    """Yield (info, footprint rings, mesh arrays). keep(x, y, height) -> 0 skip, 1 block model, 2 best model."""
    for o in objects(path, ("Building",)):
        fp = first_pos(o)
        if not fp:
            continue
        h = text(o, "measuredHeight")
        h = float(h) if h else 0.0
        h = h if h > 0 else 0.0     # PLATEAU writes -9999 for unknown
        x, y = frame.xy(fp[1], fp[0])
        want = keep(float(x), float(y), h)
        if not want:
            continue
        by = {}
        for lod, s, p in surfaces(o):
            by.setdefault(lod, []).append((s, p))
        foot = [to_local(rings(p), frame) for _, p in by.get(0, [])]
        lod = 2 if want == 2 and 2 in by else 1 if 1 in by else max(by)
        m = Mesh()
        for s, p in by[lod]:
            rs = rings(p)
            if rs:
                m.add(triangulate(to_local(rs, frame)), SURF.get(tag(s), 0) if s is not None else 0)
        a = m.arrays()
        if a is None:
            continue
        info = {"id": o.get("{http://www.opengis.net/gml}id"), "name": text(o, "name"), "usage": text(o, "usage"), "class": text(o, "class"),
                "floors": text(o, "storeysAboveGround"), "year": text(o, "yearOfConstruction"), "height": h or None, "lod": lod,
                "z0": float(a[0][:, 2].min()), "z1": float(a[0][:, 2].max())}
        yield info, foot, a


def things(path, frame, kinds, keep, min_lod=1):
    """Yield (kind, function code, level, mesh arrays) for roads (one per traffic area), furniture, plants, bridges at their best level."""
    for o in objects(path, kinds):
        fp = first_pos(o)
        if not fp:
            continue
        by = {}
        for lod, s, p in surfaces(o):
            by.setdefault(lod, []).append((s, p))
        lod = max(by)
        if lod < min_lod:
            continue
        groups = {}
        for s, p in by[lod]:
            g = groups.setdefault((tag(s) if s is not None else tag(o), text(s if s is not None else o, "function") or text(o, "function")), Mesh())
            rs = rings(p)
            if rs:
                loc = to_local(rs, frame)
                if keep(*loc[0][0][:2]):
                    g.add(triangulate(loc), 0)
        for (k, fn), m in groups.items():
            a = m.arrays()
            if a is not None:
                yield k, fn, lod, a
