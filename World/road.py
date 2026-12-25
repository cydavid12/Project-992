"""Road geometry core for Project 992: route parsing, centreline, surface function, sampler. numpy only.

One function, Surface.point(s, u), defines the finished road. Meshes are tessellations of it and the
collision sampler inverts it, so tyres and visible asphalt agree. Conventions: ROAD_API.md.
"""
import json, math, zlib
import numpy as np

G = 9.81
DS = 0.25                      # station spacing of the dense lookup table
KERB_X = np.array([0, .018, .022, .028, .038, .15])
KERB_Z = np.array([0, .86, .93, .975, 1.0, 1.0])
MOUNT_X = np.array([0, .06, .085, .10, .115, .15])
MOUNT_Z = np.array([0, .72, .93, .985, 1.0, 1.0])
SIDE_ZONES = ("shoulder", "gutter", "kerb", "path", "verge")
SKIRT = (0.15, 0.55)           # outward, down: hides the join with terrain
PATCH_H = 0.003
LINK = dict(dark=40.0, taper=80.0, lane=4.0, shoulder=0.75, gutter=0.3, kerb=0.15, kerb_h=0.12,
            path=0.75, wall_h=2.4, crown_h=6.0, power=2.2, speed=22.2, reflector_pitch=12.5, min_length=200.0)
TUNNEL_SIDE = dict(gutter=0.3, kerb=0.15, kerb_h=0.12, path=0.75, verge=0.0)


def smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def seed_of(*parts):
    return zlib.crc32("|".join(map(str, parts)).encode())


def first(d, *keys, default=None):
    for k in keys:
        if isinstance(d, dict) and d.get(k) is not None:
            return d[k]
    return default


def keyed(v, s, ease=True, default=0.0):
    """Number or [[s, value], ...] keyframes evaluated on array s."""
    s = np.asarray(s, float)
    if v is None:
        v = default
    if np.isscalar(v):
        return np.full(s.shape, float(v))
    k = np.asarray(v, float)
    i = np.clip(np.searchsorted(k[:, 0], s, side="right") - 1, 0, max(len(k) - 2, 0))
    if len(k) == 1:
        return np.full(s.shape, k[0, 1])
    t = np.clip((s - k[i, 0]) / np.maximum(k[i + 1, 0] - k[i, 0], 1e-9), 0, 1)
    if ease:
        t = smooth(t)
    return k[i, 1] * (1 - t) + k[i + 1, 1] * t


# ------------------------------------------------------------------ parsing
class Segment:
    """Normalised route segment. Accepts the ROAD_API.md form and the variants location packs already use."""

    def __init__(self, d, route=None, index=None):
        self.raw, route = d, route or {}
        d = self._adapt(dict(d), route)
        self.id = str(first(d, "id", default="segment"))
        self.location = first(d, "location", default=route.get("location", ""))
        cp = first(d, "control_points", "centreline", "centerline", "points")
        self.cp = np.asarray(cp, float)
        if self.cp.ndim != 2 or self.cp.shape[1] != 3 or len(self.cp) < 2 or not np.isfinite(self.cp).all():
            raise ValueError(f"{self.id}: control_points must be at least two finite [x,y,z]")
        if (np.hypot(*np.diff(self.cp[:, :2], axis=0).T) < 1e-3).any():
            raise ValueError(f"{self.id}: repeated control point")
        self.traffic = first(d, "traffic_side", default=first(route, "traffic_side", default="right"))
        self.speed = float(first(d, "speed_limit", "speed_limit_mps", default=16.7))
        self.stations = first(d, "station_m", "stations")
        if self.stations is None and d.get("station_step"):
            self.stations = [i * d["station_step"] for i in range(len(self.cp))]
            self.stations[-1] = min(self.stations[-1], d.get("length", self.stations[-1]))
        self._lanes(d)
        sh = first(d, "shoulder", "shoulder_m", "shoulders", default=0.5)
        if isinstance(sh, dict):
            sh = [first(sh, "left", "left_m", default=.5), first(sh, "right", "right_m", default=.5)]
        elif np.isscalar(sh):
            sh = [sh, sh]
        prof = first(d, "shoulder_profile_m")
        if prof is not None:
            sh = [self._profile(prof)] * 2
        self.shoulder = {"left": sh[0], "right": sh[1]}
        ed = first(d, "edges", default={})
        self.edges = {k: dict(gutter=0.0, kerb="none", path=0.0, verge=1.0, verge_slope=-0.06) | ed.get(k, {})
                      for k in ("left", "right")}
        self.bank = first(d, "bank", "bank_rad", "bank_profile", default="auto")
        text = json.dumps(first(route, "conventions", "sign_conventions", default={})).lower()
        if "raises the right" in text:                      # pack uses the opposite bank sign
            self.bank = (-np.asarray(self.bank, float)).tolist() if not isinstance(self.bank, str) else self.bank
        if isinstance(self.bank, (list, tuple, np.ndarray)) and np.ndim(self.bank) == 1:
            self.bank = self._profile(self.bank)
        self.entry, self.exit = first(d, "entry", default={}), first(d, "exit", default={})
        self.surface = first(d, "surface", default="asphalt_worn")
        if not isinstance(self.surface, str):
            self.surface = "asphalt_worn"
        self.style = first(d, "marking_style", default=first(route, "marking_style", default=self._style()))
        self.crown = float(first(d, "crown", default=0.02))
        self.roughness = float(first(d, "roughness", default=1.0))
        self.seed = int(first(d, "seed", default=seed_of(self.location, self.id)))
        self.drain_spacing = float(first(d, "drain_spacing", default=30.0))
        self.kerb_drops = first(d, "kerb_drops", default=[])
        self.patches = first(d, "patches", default={"per_km": 6})
        self.marks = first(d, "marks", default=[])
        self.wear = first(d, "wear", default=1.0)            # cracks, tar, tyre marks, litter: number or {level, tar_long, ...}
        self.studs = first(d, "studs")
        self.posts = first(d, "posts")
        self.loop = bool(first(d, "loop", default=False))
        self.barriers = [dict(b) for b in first(d, "barriers", default=[])]
        self.bridges = [dict(b) for b in first(d, "bridges", default=[])]
        self.tunnels = [dict(t) for t in first(d, "tunnels", default=[])]
        self._features(d, route, index)

    @staticmethod
    def _adapt(d, route):
        """Flatten the nested station tables and lane dictionaries some packs use."""
        for key in ("stations", "profile"):
            p = d.get(key)
            if isinstance(p, dict):
                st = first(p, "s", "s_m")
                b = first(p, "bank", "bank_rad")
                if key == "stations":
                    d.pop("stations")
                if st is not None and b is not None and len(st) == len(b) and first(d, "bank", "bank_rad") is None:
                    d["bank"] = [[x, y] for x, y in zip(st, b)]
        ln = d.get("lanes")
        if isinstance(ln, dict):
            pr = ln.get("profile") or [{}]
            d["lanes"], d["directions"] = int(ln.get("count", 2)), [1, -1][:int(ln.get("count", 2))]
            d["lane_width_profile_m"] = [[q.get("s", 0), q.get("lane_width_m", 3.5)] for q in pr]
            d["shoulder_profile_m"] = [[q.get("s", 0), q.get("shoulder_m", .5)] for q in pr]
            d.setdefault("traffic_side", ln.get("traffic_side", "right"))
        elif isinstance(ln, list):
            conv = first(route, "conventions", "sign_conventions", default={})
            neg = isinstance(conv, dict) and "positive is left" in str(conv.get("lane_offset_m", ""))
            d["lanes"] = lanes = [dict(l) for l in ln]
            for l in lanes:
                v = first(l, "dir", "direction", default=1)
                l["dir"] = v if isinstance(v, (int, float)) else (-1 if str(v)[:3] in ("opp", "onc", "rev", "bac") else 1)
                k = next((k for k in ("offset", "offset_m", "centre_offset_m", "center_offset_m") if l.get(k) is not None), None)
                if neg and k:
                    l[k] = -l[k]
                if l.get("ego") and "ego_lane" not in d:
                    d["ego_lane"] = l["id"]
        if d.get("right_shoulder_m") is not None and first(d, "shoulder", "shoulder_m") is None:
            d["shoulder"] = [d.get("left_shoulder_m", d["right_shoulder_m"]), d["right_shoulder_m"]]
        if d.get("structures") and not d.get("features"):
            d["features"] = []
            for q in d["structures"]:
                k = q.get("type", "")
                kind = "tunnel" if k in ("bore", "tunnel") else "bridge" if k.endswith("bridge") else k
                span = q.get("s") or [first(q, "s0", "from_s", default=0), first(q, "s1", "to_s")]
                if span[1] is None:
                    continue
                d["features"].append(dict(q, kind=kind, s0=span[0], s1=span[1],
                                          bridge_type="truss" if "truss" in k else "beam"))
        s = d.get("surface")
        if isinstance(s, str) and s not in ("asphalt_dark", "asphalt_worn", "asphalt_coarse", "concrete"):
            d["surface"] = "concrete" if s.startswith("concrete") else "asphalt_coarse" if "coarse" in s else \
                "asphalt_dark" if "dark" in s else "asphalt_worn"
        return d

    def _profile(self, values):
        v = np.asarray(values, float)
        if v.ndim == 2:
            return v.tolist()
        st = self.stations if self.stations is not None and len(self.stations) == len(v) else None
        if st is None:                                     # normalised; rescaled to length by Surface
            st = np.linspace(0, 1, len(v)) if len(v) != len(self.cp) else \
                np.r_[0, np.cumsum(np.hypot(*np.diff(self.cp[:, :2], axis=0).T))]
        return np.c_[st, v].tolist()

    def _style(self):
        loc = self.location.lower()
        for key, st in dict(alps="ch", swiss="ch", amalfi="it", norway="no", iceland="is", tokyo="jp", dubai="uae",
                            miami="us", york="us", nyc="us").items():
            if key in loc:
                return st
        return "eu"

    def _lanes(self, d):
        ln, prof = first(d, "lanes", default=1), first(d, "lane_width_profile_m")
        w = first(d, "lane_width", "lane_width_m", "lane_widths", default=3.5)
        out = []
        if isinstance(ln, (int, float)):
            n = int(ln)
            dirs = first(d, "directions")
            if dirs is None:                               # packs with a plain count and a centreline are two-way
                dirs = [1] * n
                if n == 2 and "centreline" in d:
                    dirs = [1, -1]
            ws = list(w) if isinstance(w, (list, tuple)) and len(w) == n else None
            if ws is None:
                ws = [w if np.isscalar(w) else [[0, w[0]], [d.get("length_m", 1e3), w[-1]]]] * n
            if prof is not None:
                ws = [self._profile(prof)] * n
            on = [i for i in range(n) if dirs[i] < 0]
            eg = [i for i in range(n) if dirs[i] >= 0]
            order = on + eg if self.traffic == "right" else eg + on
            out = [dict(id=f"L{k}", width=ws[i], dir=int(dirs[i]), use=.8, offset=None) for k, i in enumerate(order)]
        else:
            for k, l in enumerate(ln):
                use = first(l, "use", default=.8)
                tag = f"{l.get('id', '')} {use}"
                out.append(dict(id=str(first(l, "id", default=f"L{k}")),
                                width=first(l, "width", "width_m"), dir=int(first(l, "dir", "direction", default=1)),
                                use=float(use) if isinstance(use, (int, float)) else .75,
                                kind="cycle" if "cycle" in tag else "lane",
                                offset=first(l, "offset", "offset_m", "centre_offset_m", "center_offset_m")))
            if all(l["offset"] is not None for l in out):
                out.sort(key=lambda l: l["offset"])
                default = float(w) if np.isscalar(w) and first(d, "lane_width", "lane_width_m") else None
                for i, l in enumerate(out):                # infer a missing width from neighbour spacing
                    if l["width"] is None:
                        gaps = [abs(l["offset"] - o["offset"]) for j, o in enumerate(out)
                                if j != i and o["dir"] == l["dir"] and o["kind"] == l["kind"] == "lane"]
                        l["width"] = default or (min(gaps) if gaps and min(gaps) < 4.5 else 3.5)
                        if l["kind"] == "cycle":
                            l["width"] = 1.8
            else:
                for l in out:
                    l["offset"] = None
                    l["width"] = 3.5 if l["width"] is None else l["width"]
        for l in out:
            l.setdefault("kind", "lane")
        self.lanes = out
        ego = first(d, "ego_lane")
        ids = [l["id"] for l in out]
        if ego not in ids:
            ego = next((i for i in ids if i.lower().startswith("ego")), None)
        if ego is None:
            fwd = [l["id"] for l in out if l["dir"] > 0 and l["kind"] == "lane"] or ids
            ego = fwd[-1] if self.traffic == "right" else fwd[0]
        self.ego = ego

    def _features(self, d, route, index):
        """Translate the pack `features` list. Unknown kinds are left for the location recipe."""
        self.other_features = []
        fs = first(d, "features", default=[])
        for f in fs if isinstance(fs, list) else []:
            types = {str(f.get("type")), str(f.get("kind"))}
            if f.get("s0") is None or f.get("s1") is None:   # point features belong to the location recipe
                self.other_features.append(f)
                continue
            sides = ["left", "right"] if f.get("side") == "both" else [f.get("side", "right")]
            if "tunnel" in types and not self.tunnels_given(d):
                t = dict(f, lining_name=f.get("lining"))
                if "role" not in t:
                    nxt = first(d, "next_location", "outgoing_destination")
                    end = float(first(d, "length_m", "length", default=0))
                    t["role"] = "link_in" if (index == 0 or d.get("route_group") == "entry") and f["s0"] <= 1 else \
                        "link_out" if nxt and end and f["s1"] >= end - 2 else "internal"
                    if nxt:
                        t.setdefault("to", nxt)
                self.tunnels.append(t)
            elif types & {"bridge", "viaduct", "canal_bridge", "navigation_span"} and not d.get("bridges"):
                self.bridges.append(dict(f, type=f["bridge_type"] if "bridge_type" in f else "masonry" if f.get("side_arches") else
                                         "box" if types & {"viaduct", "navigation_span"} else "beam"))
            elif types & {"guardrail", "parapet"} and not d.get("barriers"):
                for sd in sides:
                    self.barriers.append(dict(type="stone" if "parapet" in types else "wbeam", side=sd,
                                              s0=f["s0"], s1=f["s1"]))
            elif "snow_poles" in types and not self.posts:
                self.posts = dict(type="snow_pole", spacing=f.get("spacing", 30), s0=f["s0"], s1=f["s1"])
            elif "reflectors" in types and not self.posts:
                self.posts = dict(type="eu", spacing=f.get("spacing_start", 50), s0=f["s0"], s1=f["s1"])
            else:
                self.other_features.append(f)

    @staticmethod
    def tunnels_given(d):
        return bool(d.get("tunnels"))


def load_route(path):
    with open(path) as f:
        d = json.load(f)
    segs = d["segments"]
    if isinstance(segs, dict):
        segs = [dict(v, id=v.get("id", k)) for k, v in segs.items()]
    return [Segment(s, d, i) for i, s in enumerate(segs)]


def load_segment(path, seg_id):
    for s in load_route(path):
        if s.id == seg_id:
            return s
    raise KeyError(f"segment {seg_id!r} not in {path}")


# ------------------------------------------------------------------ centreline
def _spline_moments(t, y, m0, m1):
    """Second derivatives of the C2 cubic spline with clamped end slopes (Thomas algorithm)."""
    n, h = len(t), np.diff(t)
    a, b, c = np.zeros(n), np.zeros(n), np.zeros(n)
    r, sl = np.zeros_like(y), np.diff(y, axis=0) / h[:, None]
    b[0], c[0], r[0] = 2 * h[0], h[0], 6 * (sl[0] - m0)
    a[-1], b[-1], r[-1] = h[-1], 2 * h[-1], 6 * (m1 - sl[-1])
    a[1:-1], b[1:-1], c[1:-1], r[1:-1] = h[:-1], 2 * (h[:-1] + h[1:]), h[1:], 6 * np.diff(sl, axis=0)
    for i in range(1, n):
        w = a[i] / b[i - 1]
        b[i] -= w * c[i - 1]
        r[i] = r[i] - w * r[i - 1]
    M = np.zeros_like(y)
    M[-1] = r[-1] / b[-1]
    for i in range(n - 2, -1, -1):
        M[i] = (r[i] - c[i] * M[i + 1]) / b[i]
    return M


def _end_slope(info, p, at_end):
    """Unit-plan-speed end slope from entry/exit data, else from the control points."""
    t, g = first(info, "tangent"), first(info, "grade")
    if t is None:
        h = first(info, "heading", "heading_rad")
        t = [-math.sin(h), math.cos(h)] if h is not None else None
    if t is not None:
        plan = math.hypot(t[0], t[1])
        if plan > 1e-6:
            if g is None and len(t) > 2:
                g = t[2] / plan
            out = np.array([t[0] / plan, t[1] / plan, 0.0 if g is None else g])
            if g is None:
                e = p[-1] - p[-2] if at_end else p[1] - p[0]
                out[2] = e[2] / math.hypot(e[0], e[1])
            return out
    q = p[::-1] if at_end else p
    h1 = math.hypot(*(q[1] - q[0])[:2])
    d = (q[1] - q[0]) / h1
    if len(q) > 2:                                          # three-point one-sided estimate
        h2 = math.hypot(*(q[2] - q[1])[:2])
        d = d + (d - (q[2] - q[1]) / h2) * h1 / (h1 + h2)
    d = -d if at_end else d
    return d / math.hypot(d[0], d[1])


class Centreline:
    loop = False

    def __init__(self, cp, entry=None, exit=None):
        cp = np.asarray(cp, float)
        t = np.r_[0, np.cumsum(np.hypot(*np.diff(cp[:, :2], axis=0).T))]
        m0, m1 = _end_slope(entry or {}, cp, False), _end_slope(exit or {}, cp, True)
        M = _spline_moments(t, cp, m0, m1)

        def ev(q):
            i = np.clip(np.searchsorted(t, q, side="right") - 1, 0, len(t) - 2)
            h, x = (t[i + 1] - t[i])[:, None], (q - t[i])[:, None]
            c1 = (cp[i + 1] - cp[i]) / h - h * (2 * M[i] + M[i + 1]) / 6
            c3 = (M[i + 1] - M[i]) / (6 * h)
            return (cp[i] + x * (c1 + x * (M[i] / 2 + x * c3)), c1 + x * (M[i] + 3 * x * c3), M[i] + 6 * x * c3)
        # plan arc length by Simpson on a fine parameter grid, then invert
        q = np.unique(np.concatenate([np.linspace(a, b, max(2, int((b - a) / .1) + 1)) for a, b in zip(t, t[1:])]))
        sp = lambda v: np.hypot(v[:, 0], v[:, 1])
        d = sp(ev(q)[1])
        if (d < 0.2).any():
            raise ValueError("centreline spline stalls: control points too uneven")
        dm = sp(ev((q[1:] + q[:-1]) / 2)[1])
        S = np.r_[0, np.cumsum(np.diff(q) * (d[:-1] + 4 * dm + d[1:]) / 6)]
        self.length = L = float(S[-1])
        n = max(2, int(math.ceil(L / DS)) + 1)
        self.s = np.linspace(0, L, n)
        self.ds = self.s[1]
        p, v, a = ev(np.interp(self.s, S, q))
        w = sp(v)
        self.p = p
        self.t = np.c_[v[:, :2] / w[:, None], v[:, 2] / w]   # d/ds; z part is grade
        self.yaw = np.unwrap(np.arctan2(-v[:, 0], v[:, 1]))
        self.kappa = (v[:, 0] * a[:, 1] - v[:, 1] * a[:, 0]) / w ** 3
        self.grade = self.t[:, 2]
        self.vcurv = np.gradient(self.grade, self.s)
        self.d3 = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        self.cp_s = np.interp(t, q, S)

    def make_loop(self):
        """Stations wrap: s and s + length are the same place, moved by the rigid step from start to end."""
        self.loop = True
        self.turn = float(self.yaw[-1] - self.yaw[0])
        q = round(self.turn / (2 * np.pi)) * 2 * np.pi      # snap a rounding residue so tiles stay parallel
        self.turn = q if abs(self.turn - q) < 1e-6 else self.turn
        self.step = self.p[-1] - self._rot(self.p[0], 1)

    def _rot(self, v, k):
        a = np.asarray(k, float) * self.turn
        c, s = np.cos(a), np.sin(a)
        return np.stack([v[..., 0] * c - v[..., 1] * s, v[..., 0] * s + v[..., 1] * c, v[..., 2] + 0 * c], -1)

    def _tile(self, s):
        return np.floor(np.asarray(s, float) / self.length)

    def matrix(self, k):
        """4x4 that moves tile 0 of a loop to tile k."""
        M = np.eye(4)
        c, s = math.cos(self.turn), math.sin(self.turn)
        M[:2, :2], M[:3, 3] = [[c, -s], [s, c]], self.step
        return np.linalg.matrix_power(M if k >= 0 else np.linalg.inv(M), abs(int(k)))

    def _i(self, s):
        s = np.asarray(s, float)
        s = np.clip(s - self._tile(s) * self.length if self.loop else s, 0, self.length)
        i = np.minimum((s / self.ds).astype(int), len(self.s) - 2)
        return i, s / self.ds - i

    def lerp(self, table, s):
        i, x = self._i(s)
        if np.ndim(table) > 1:
            x = x[..., None]
        v = table[i] * (1 - x) + table[i + 1] * x
        if self.loop and table is self.t:
            v = self._rot(v, self._tile(s))
        elif self.loop and table is self.yaw:
            v = v + self._tile(s) * self.turn
        return v

    def pos(self, s):
        i, x = self._i(s)
        x, h = x[..., None], self.ds
        v = (self.p[i] * (1 + 2 * x) * (1 - x) ** 2 + self.t[i] * h * x * (1 - x) ** 2
             + self.p[i + 1] * x * x * (3 - 2 * x) + self.t[i + 1] * h * x * x * (x - 1))
        k = self._tile(s) if self.loop else np.zeros(1)
        if np.any(k):
            out = np.array(v)
            for n in np.unique(k):
                if n:
                    M, m = self.matrix(n), np.broadcast_to(k == n, v.shape[:-1])
                    out[m] = v[m] @ M[:3, :3].T + M[:3, 3]
            v = out
        elif not self.loop:                                 # past an end the path runs straight on with its last tangent
            s = np.asarray(s, float)
            over = s - np.clip(s, 0, self.length)
            if np.any(over):
                v = v + over[..., None] * np.where((over > 0)[..., None], self.t[-1], self.t[0])
        return v


# ------------------------------------------------------------------ surface
class Surface:
    def __init__(self, seg):
        self.seg = seg
        self.c = c = Centreline(seg.cp, seg.entry, seg.exit)
        self.length = L = c.length
        S = c.s
        if seg.loop:
            c.make_loop()
        for t in seg.tunnels:
            t["s0"], t["s1"] = float(np.clip(t.get("s0", 0), 0, L)), float(np.clip(t.get("s1", L), 0, L))
            role = t.setdefault("role", "internal")
            if role == "link_out":
                t["s1"] = L
            elif role == "link_in":
                t["s0"] = 0.0
            t.setdefault("id", f"{seg.id}-t{seg.tunnels.index(t)}")
        for b in seg.bridges:
            b["s0"], b["s1"] = float(np.clip(b["s0"], 0, L)), float(np.clip(b["s1"], 0, L))
        self.link = np.zeros_like(S)                       # 0 normal .. 1 shared dark section
        self.dark = np.zeros(len(S), bool)
        for t in seg.tunnels:
            if t["role"] != "internal":
                d = L - S if t["role"] == "link_out" else S
                # a short bore compresses the taper so that nothing outside the mouth changes width
                t["taper"] = tp = float(np.clip(t["s1"] - t["s0"] - LINK["dark"] - 5, 8, LINK["taper"]))
                self.link = np.maximum(self.link, smooth((LINK["dark"] + tp - d) / tp))
                self.dark |= d <= LINK["dark"]
        self.tunnel_w = np.zeros_like(S)                   # 1 inside a bore, 12 m ease outside the mouth
        for t in seg.tunnels:
            out = np.maximum(np.maximum(t["s0"] - S, S - t["s1"]), 0)
            self.tunnel_w = np.maximum(self.tunnel_w, smooth(1 - (out - 1.0) / 12))
        self._bank(S)
        self._layout(S)
        self._sides(S)
        rng = np.random.default_rng(seg.seed)
        lam = np.geomspace(2.6, 15, 7)
        self._und = [(2 * np.pi / l, rng.uniform(-.35, .35), rng.uniform(0, 6.28), .0008 * seg.roughness * (l / 6) ** .6)
                     for l in lam]
        if seg.loop:                                        # whole waves per lap, so no fade is needed
            self._und = [(2 * np.pi * max(1, round(k * L / (2 * np.pi))) / L, q, p, a) for k, q, p, a in self._und]
        self.und_fade = (np.ones_like(S) if seg.loop else smooth(np.minimum(S, L - S) / 6)) * (1 - self.link)
        self._low_points(S)
        self._patches(rng)
        self._coarse = np.arange(0, len(S), max(1, int(2 / c.ds)))

    # -- set-up
    def _bank(self, S):
        seg, c, L = self.seg, self.c, self.length
        e0 = float(first(seg.entry, "bank", default=0.0))
        e1 = float(first(seg.exit, "bank", default=0.0))
        if isinstance(seg.bank, str):
            v = np.minimum(seg.speed, 25.0)
            b = -np.clip(v * v * c.kappa / G * 0.45, -.08, .08)
            k = max(3, int(12 / c.ds) | 1)                  # soften transitions
            ker = np.hanning(k + 2)[1:-1]
            if seg.loop:
                b[0] = b[-1] = (b[0] + b[-1]) / 2
            pad = np.r_[b[-k // 2:-1], b, b[1:k // 2 + 1]] if seg.loop else np.pad(b, k // 2, mode="edge")
            b = np.convolve(pad, ker / ker.sum(), "valid")
            if seg.loop:
                self.bank_t = b * (1 - self.link)
                return
            a0, a1 = smooth(S / 30), smooth((L - S) / 30)
            b = b * a0 * a1 + e0 * (1 - a0) + e1 * (1 - a1)
        else:
            k = seg.bank
            if not np.isscalar(k):
                k = np.asarray(k, float)
                if seg.stations is None and k[-1, 0] <= 1.0:
                    k = np.c_[k[:, 0] * L, k[:, 1]]
            b = keyed(k, S, ease=False)
        self.bank_t = b * (1 - self.link)

    def _layout(self, S):
        """Lane edge tables, left to right, with explicit median strips in gaps."""
        seg, lanes = self.seg, self.seg.lanes
        W = [np.maximum(keyed(l["width"], S), 0) for l in lanes]
        if lanes[0]["offset"] is not None:
            off = [keyed(l["offset"], S) for l in lanes]
            Ls = [o - w / 2 for o, w in zip(off, W)]
            Rs = [o + w / 2 for o, w in zip(off, W)]
        else:
            tot, x = sum(W), -sum(W) / 2
            Ls, Rs = [], []
            for w in W:
                Ls.append(x)
                x = x + w
                Rs.append(x)
        for i in range(1, len(lanes)):
            Ls[i] = np.maximum(Ls[i], Rs[i - 1])
            Rs[i] = np.maximum(Rs[i], Ls[i])
        e = [l["id"] for l in lanes].index(seg.ego)
        k = self.link
        mid = (Ls[e] + Rs[e]) / 2                           # ego keeps its own line; everything else closes on it
        el, er = Ls[e] * (1 - k) + (mid - LINK["lane"] / 2) * k, Rs[e] * (1 - k) + (mid + LINK["lane"] / 2) * k
        for i in range(len(lanes)):
            if i != e:
                t = el if i < e else er
                Ls[i], Rs[i] = Ls[i] * (1 - k) + t * k, Rs[i] * (1 - k) + t * k
        Ls[e], Rs[e] = el, er
        for i in range(1, len(lanes)):                      # remove rounding slivers
            near = np.abs(Ls[i] - Rs[i - 1]) < .02
            Ls[i] = np.where(near, Rs[i - 1], Ls[i])
        strips = []
        for i, l in enumerate(lanes):
            if i and (Ls[i] - Rs[i - 1]).max() > .02:
                strips.append(dict(id=f"median{i}", kind="median", dir=0, use=0.0, L=Rs[i - 1], R=Ls[i]))
            strips.append(dict(id=l["id"], kind=l["kind"], dir=l["dir"], use=l["use"], L=Ls[i], R=Rs[i]))
        self.strips, self.ego_i = strips, [q["id"] for q in strips].index(seg.ego)
        dirs = [q for q in strips if q["kind"] == "lane"]
        self.crown_u = (strips[0]["L"] + strips[-1]["R"]) / 2
        for a, b in zip(dirs, dirs[1:]):
            if a["dir"] * b["dir"] < 0:
                self.crown_u = (a["R"] + b["L"]) / 2
        self.crown_u = self.crown_u * (1 - k) + mid * k

    def _sides(self, S):
        seg, k, tw = self.seg, self.link, self.tunnel_w
        self.side_t = {}
        for side in ("left", "right"):
            e = seg.edges[side]
            kind = e.get("kerb") or "none"
            kh = float(first(e, "kerb_height", default={"none": 0, "flush": 0, "mountable": .08}.get(kind, .14)))
            v = dict(shoulder=keyed(seg.shoulder[side], S), gutter=keyed(e["gutter"], S),
                     kerb=np.full(len(S), 0.0 if kind == "none" else .15), kerb_h=np.full(len(S), kh),
                     path=keyed(e["path"], S), verge=keyed(e["verge"], S))
            for q in seg.kerb_drops:
                if q.get("side", side) == side:
                    inside = np.minimum(S - q["s0"], q["s1"] - S)
                    v["kerb_h"] = v["kerb_h"] * (1 - smooth((inside + .9) / .9)) + .012 * smooth((inside + .9) / .9)
            for t in seg.tunnels:                           # clear_width from the pack sets the walkway
                cw = first(t, "clear_width", "clear_width_m")
                if cw:
                    m = (S >= t["s0"] - 13) & (S <= t["s1"] + 13)
                    lanes_w = self.strips[-1]["R"] - self.strips[0]["L"]
                    tp = np.maximum((cw - lanes_w) / 2 - v["shoulder"] - .45, .3)
                    v.setdefault("_tp", np.full(len(S), TUNNEL_SIDE["path"]))
                    v["_tp"] = np.where(m, tp, v["_tp"])
            tp = v.pop("_tp", None)
            for b in seg.bridges:                           # decks carry a narrow rail strip instead of a verge
                q = smooth((np.minimum(S - b["s0"], b["s1"] - S) + 5) / 4)
                v["verge"] = v["verge"] * (1 - q) + .45 * q
            for n, x in TUNNEL_SIDE.items():
                x = tp if n == "path" and tp is not None else x
                v[n] = v[n] * (1 - tw) + x * tw
            for n in v:
                v[n] = v[n] * (1 - k) + LINK.get(n, 0.0) * k
            cum = [self.strips[0]["L"] * -1 if side == "left" else self.strips[-1]["R"]]
            for n in SIDE_ZONES:
                cum.append(cum[-1] + np.maximum(v[n], 0))
            self.side_t[side] = dict(cum=np.array(cum), kerb_h=v["kerb_h"], kind=kind,
                                     slope=float(e["verge_slope"]))

    def _low_points(self, S):
        g = self.c.grade
        sag = (g[:-1] < 0) & (g[1:] >= 0)
        self.sags = S[1:][sag]
        flat = np.exp(-(g / .012) ** 2)
        seg_loop = self.seg.loop
        near = np.zeros_like(S)
        for q in self.sags:
            d = np.abs(S - q)
            near = np.maximum(near, np.exp(-((np.minimum(d, self.length - d) if seg_loop else d) / 14) ** 2))
        dry = 1 - .85 * self.tunnel_w
        self.wet_t = np.clip(.25 + .35 * flat + .6 * near, 0, 1) * dry

    def _patches(self, rng):
        seg, L, out = self.seg, self.length, []
        if isinstance(seg.patches, dict):
            for _ in range(int(round(L / 1000 * seg.patches.get("per_km", 6)))):
                q = self.strips[int(rng.integers(len(self.strips)))]
                a, n = rng.uniform(5, max(6, L - 25)), rng.choice([1.6, 3.0, 6.5, 14.0])
                w = rng.uniform(.7, 1.6)
                f = rng.uniform(.12, .88)
                if q["kind"] != "lane" or a + n > L - 3:
                    continue
                l, r = self.c.lerp(q["L"], a), self.c.lerp(q["R"], a)
                if r - l < w + .4:
                    continue
                u0 = l + .1 + f * (r - l - w - .2)
                out.append(dict(s0=a, s1=a + n, u0=u0, u1=u0 + w, unpainted=False))
        else:
            out = [dict({"unpainted": False}, **p) for p in seg.patches]
        keep = []
        blocked = [(b["s0"] - 1, b["s1"] + 1) for b in seg.bridges]
        for p in sorted(out, key=lambda p: p["s0"]):
            m = (self.c.s >= p["s0"] - 1) & (self.c.s <= p["s1"] + 1)
            if self.link[m].any() or any(p["s0"] < b and p["s1"] > a for a, b in blocked):
                continue
            if keep and p["s0"] < keep[-1]["s1"] + .5:
                continue
            keep.append(p)
        self.patches = keep

    # -- queries by (s, u)
    def _bank_crown(self, s, u):
        b = self.c.lerp(self.bank_t, s)
        a = self.seg.crown * np.clip(1 - np.abs(b) / .04, 0, 1)
        x = u - self.c.lerp(self.crown_u, s)
        return -u * np.tan(b) - a * (np.sqrt(x * x + .36) - .6)

    def rel_height(self, s, u, patches=True):
        """Height above the centreline control curve."""
        s, u = np.broadcast_arrays(np.asarray(s, float), np.asarray(u, float))
        right = u >= 0
        lat = self.c.lerp
        z = np.zeros(s.shape)
        uc = u.copy()
        extra = np.zeros(s.shape)
        for side, sg, m in (("left", -1, ~right), ("right", 1, right)):
            t = self.side_t[side]
            d = u * sg
            lane, sh, gu, ke, pa, ve = [lat(q, s) for q in t["cum"]]
            uc = np.where(m, sg * np.minimum(d, gu), uc)
            H = lat(t["kerb_h"], s)
            gw = gu - sh
            x = np.clip((d - sh) / np.maximum(gw, 1e-6), 0, 1)
            a = np.clip(H / .05, 0, 1)
            dip = -np.minimum(.025, gw * .1) * (a * x + (1 - a) * (1 - np.abs(2 * x - 1)))
            kx, kz = (MOUNT_X, MOUNT_Z) if t["kind"] == "mountable" else (KERB_X, KERB_Z)
            kw = np.maximum(ke - gu, 1e-6)
            kerb = np.interp(np.clip((d - gu) / kw, 0, 1) * .15, kx, kz) * (H + a * np.minimum(.025, gw * .1))
            kerb = np.where(ke - gu > 1e-4, kerb, 0)
            path = .02 * np.clip(d - ke, 0, pa - ke) + t["slope"] * np.clip(d - pa, 0, ve - pa)
            extra = np.where(m, np.where(d > sh, dip, 0) + kerb + path, extra)
        z = self._bank_crown(s, uc) + extra
        und = sum(a * np.sin(k * (s + q * uc) + p) for k, q, p, a in self._und)
        z = z + und * lat(self.und_fade, s)
        z = z - .003 * self.lane_wear(s, u) * lat(self.und_fade, s)
        if patches:
            z = z + self.patch_step(s, u, .025)
        return z

    def patch_step(self, s, u, ramp=0.0):
        z = np.zeros(np.broadcast(s, u).shape)
        if self.seg.loop:
            s = s - np.floor(np.asarray(s, float) / self.length) * self.length
        for p in self.patches:
            d = np.minimum(np.minimum(s - p["s0"], p["s1"] - s), np.minimum(u - p["u0"], p["u1"] - u))
            z = np.maximum(z, (smooth((d + ramp) / (2 * ramp)) if ramp else (d >= 0)) * PATCH_H)
        return z

    def lane_wear(self, s, u):
        w = np.zeros(np.broadcast(s, u).shape)
        for q in self.strips:
            if q["kind"] == "lane":
                l, r = self.c.lerp(q["L"], s), self.c.lerp(q["R"], s)
                m, on = (l + r) / 2, np.clip((r - l) / 2.4, 0, 1) ** 2
                for o in (-.80, .80):
                    w = np.maximum(w, q["use"] * on * np.exp(-((u - m - o) / .27) ** 2))
        return w

    def attributes(self, s, u):
        """wear, oil, wet, dust, plow in 0..1."""
        s, u = np.broadcast_arrays(np.asarray(s, float), np.asarray(u, float))
        lat, wear, oil = self.c.lerp, self.lane_wear(s, u), np.zeros(s.shape)
        for q in self.strips:
            if q["kind"] == "lane":
                m = (lat(q["L"], s) + lat(q["R"], s)) / 2
                oil = np.maximum(oil, q["use"] * np.exp(-((u - m) / .38) ** 2) * (lat(q["R"], s) - lat(q["L"], s) > 2.2))
        sg = np.where(u >= 0, 1, -1)
        cum = [np.where(sg > 0, lat(self.side_t["right"]["cum"][i], s), lat(self.side_t["left"]["cum"][i], s))
               for i in range(6)]
        d = u * sg
        edge = np.exp(-((d - cum[2]) / .45) ** 2)
        low = np.clip(.5 + sg * lat(self.bank_t, s) * 12, .15, 1)
        base = lat(self.wet_t, s)
        wet = np.clip(base * (edge * low * 1.3 + .35 * wear + .12), 0, 1) * (d < cum[3])
        dust = np.clip(np.exp(-((d - cum[2]) / .7) ** 2) + .8 * (d > cum[2]) * (d < cum[3]), 0, 1)
        plow = np.clip((d - cum[1] + .5) / 1.2, 0, 1)
        return dict(wear=wear, oil=oil * .8, wet=wet, dust=dust * (1 - wear), plow=plow)

    def plan(self, s, u):
        p, y = self.c.pos(s), self.c.lerp(self.c.t, s)
        n = np.maximum(np.hypot(y[..., 0], y[..., 1]), 1e-9)
        u = np.asarray(u, float)
        return p[..., 0] + u * y[..., 1] / n, p[..., 1] - u * y[..., 0] / n, p[..., 2]

    def point(self, s, u, dz=0.0, patches=True):
        s, u = np.broadcast_arrays(np.asarray(s, float), np.asarray(u, float))
        x, y, z = self.plan(s, u)
        return np.stack([x, y, z + self.rel_height(s, u, patches) + dz], -1)

    def lim(self, s):
        """Stations that may be evaluated: clamped to the segment, or free on a loop."""
        return s if self.seg.loop else np.clip(s, 0, self.length)

    def period(self, want, a=0.0, b=None):
        """Spacing close to `want` that fits the lap a whole number of times when [a, b] is the full loop."""
        b = self.length if b is None else b
        if self.seg.loop and a <= 1e-6 and b >= self.length - 1e-6:
            return self.length / max(1, round(self.length / want))
        return want

    def normal_su(self, s, u, patches=True, es=.05, eu=.004):
        s, u = np.broadcast_arrays(np.asarray(s, float), np.asarray(u, float))
        s = self.lim(s)                                     # beyond an end the surface keeps the end's normal
        a = self.point(self.lim(s + es), u, 0, patches) - self.point(self.lim(s - es), u, 0, patches)
        b = self.point(s, u + eu, 0, patches) - self.point(s, u - eu, 0, patches)
        n = np.cross(b, a)
        return n / np.linalg.norm(n, axis=-1, keepdims=True)

    # -- queries by (x, y)
    def project(self, x, y, s_hint=None, z=None):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        shape = x.shape
        P = np.c_[x.ravel(), y.ravel()]
        if s_hint is None:
            q = self.c.p[self._coarse]
            zz = None if z is None else np.broadcast_to(np.asarray(z, float), shape).ravel()
            s = np.empty(len(P))
            for a in range(0, len(P), 2048):
                d = ((P[a:a + 2048, None] - q[None, :, :2]) ** 2).sum(-1)
                if zz is not None:
                    d = d + ((zz[a:a + 2048, None] - q[None, :, 2]) * 3) ** 2
                s[a:a + 2048] = self.c.s[self._coarse][d.argmin(1)]
        else:
            s = np.broadcast_to(np.asarray(s_hint, float), shape).ravel().copy()
        for _ in range(8):
            p, t = self.c.pos(s), self.c.lerp(self.c.t, s)
            n = np.hypot(t[:, 0], t[:, 1])
            tx, ty = t[:, 0] / n, t[:, 1] / n
            dx, dy = P[:, 0] - p[:, 0], P[:, 1] - p[:, 1]
            along, u = dx * tx + dy * ty, dx * ty - dy * tx
            step = along / np.maximum(1 + self.c.lerp(self.c.kappa, s) * u, .3)
            s = self.lim(s + np.clip(step, -4, 4))
            if np.abs(step).max() < 1e-7:
                break
        p, t = self.c.pos(s), self.c.lerp(self.c.t, s)
        n = np.hypot(t[:, 0], t[:, 1])
        dx, dy = P[:, 0] - p[:, 0], P[:, 1] - p[:, 1]
        u = (dx * t[:, 1] - dy * t[:, 0]) / n
        self._over = np.abs((dx * t[:, 0] + dy * t[:, 1]) / n).reshape(shape)    # distance past an end
        return s.reshape(shape), u.reshape(shape)

    def height(self, x, y, s_hint=None):
        s, u = self.project(x, y, s_hint)
        z = self.c.pos(s)[..., 2] + self.rel_height(s, u)
        return float(z) if np.ndim(z) == 0 else z

    def normal(self, x, y, s_hint=None):
        return self.normal_su(*self.project(x, y, s_hint))

    def sample(self, x, y, s_hint=None, z=None):
        s, u = self.project(x, y, s_hint, z)
        over = self._over
        sg = np.where(u >= 0, 1, -1)
        cum = [np.where(sg > 0, self.c.lerp(self.side_t["right"]["cum"][i], s),
                        self.c.lerp(self.side_t["left"]["cum"][i], s)) for i in range(6)]
        zone_i = sum((u * sg > c).astype(int) for c in cum)
        names = np.array(("lane",) + SIDE_ZONES + ("outside",))
        lane = np.full(s.shape, "", object)
        for q in self.strips:
            lane = np.where((u >= self.c.lerp(q["L"], s)) & (u < self.c.lerp(q["R"], s)), q["id"], lane)
        at = self.attributes(s, u)
        grip = np.array([1.0, .95, .85, .8, .85, .5, .5])[zone_i] * (1 - .06 * at["wear"]) * (1 - .1 * at["dust"])
        out = dict(z=self.c.pos(s)[..., 2] + self.rel_height(s, u), normal=self.normal_su(s, u), s=s, u=u,
                   lane=lane, zone=names[zone_i], grip=grip, wet=at["wet"], inside=(zone_i < 6) & (over < .01))
        if np.ndim(s) == 0:
            out = {k: v if k == "normal" else (v.item() if hasattr(v, "item") else v) for k, v in out.items()}
        return out

    def corridor(self, x, y):
        s, u = self.project(x, y)
        over = self._over
        lim = np.where(u >= 0, self.c.lerp(self.side_t["right"]["cum"][5], s), self.c.lerp(self.side_t["left"]["cum"][5], s))
        uc = np.clip(np.abs(u), 0, lim) * np.where(u >= 0, 1, -1)
        gap = np.abs(u) - lim
        return dict(s=s, u=u, z=self.c.pos(s)[..., 2] + self.rel_height(s, uc),
                    outside=np.where(over > .01, np.hypot(over, np.maximum(gap, 0)), gap))

    # -- convenience
    def frame(self, s):
        lat = self.c.lerp
        s = np.asarray(s, float)
        t = lat(self.c.t, s)
        t = t / np.linalg.norm(t, axis=-1, keepdims=True)
        up = self.normal_su(s, np.zeros_like(s), patches=False)
        return dict(pos=self.point(s, 0 * s), yaw=lat(self.c.yaw, s), tangent=t, right=np.cross(t, up), up=up,
                    kappa=lat(self.c.kappa, s) * (s == self.lim(s)), grade=lat(self.c.grade, s), bank=lat(self.bank_t, s))

    def dist(self, s):
        s = np.asarray(s, float)
        k = np.floor(s / self.length) if self.seg.loop else 0.0
        over = 0.0 if self.seg.loop else s - self.lim(s)    # the straight run-on past an end
        return np.interp(s - k * self.length, self.c.s, self.c.d3) + k * self.c.d3[-1] + over * np.hypot(1, self.c.lerp(self.c.grade, s))

    def s_at_dist(self, d):
        return np.interp(d, self.c.d3, self.c.s)

    def strip(self, lane_id):
        return next(q for q in self.strips if q["id"] == lane_id)

    def lane_center(self, lane_id, s):
        q = self.strip(lane_id)
        return self.c.lerp((q["L"] + q["R"]) / 2, s)

    def side(self, side, s):
        return {n: self.c.lerp(c, s) for n, c in zip(("lane",) + SIDE_ZONES, self.side_t[side]["cum"])}

    def ego_pose(self, s, lane_id=None):
        """Pose for the car origin. pitch > 0 nose up, roll > 0 right side down (Blender rotation x and y)."""
        s = np.asarray(s, float)
        q = lane_id or self.seg.ego
        u = self.lane_center(q, s)
        s0, s1 = self.lim(self.lim(s) - .5), self.lim(self.lim(s) + .5)
        du = (self.lane_center(q, s1) - self.lane_center(q, s0)) / (s1 - s0)
        k = 1 + self.c.lerp(self.c.kappa, s) * u
        yaw = self.c.lerp(self.c.yaw, s) - np.arctan2(du, k)
        n = self.normal_su(s, u)
        f = np.stack([-np.sin(yaw), np.cos(yaw), 0 * yaw], -1)
        r = np.stack([np.cos(yaw), np.sin(yaw), 0 * yaw], -1)
        nf, nr = (n * f).sum(-1), (n * r).sum(-1)
        return dict(pos=self.point(s, u), yaw=yaw, pitch=np.arctan2(-nf, n[..., 2]),
                    roll=np.arctan2(nr, np.hypot(nf, n[..., 2])), u=u)

    def bridge_mask(self, s):
        s = np.asarray(s, float)
        return np.any([(s > b["s0"]) & (s < b["s1"]) for b in self.seg.bridges] or [np.zeros(s.shape, bool)], axis=0)

    def tunnel_mask(self, s):
        s = np.asarray(s, float)
        return np.any([(s >= t["s0"]) & (s <= t["s1"]) for t in self.seg.tunnels] or [np.zeros(s.shape, bool)], axis=0)


def validate(surf):
    """Human-readable problems. 'warning:' entries are usable but should be looked at."""
    seg, c, out = surf.seg, surf.c, []
    L = surf.length
    w = np.maximum(surf.side_t["left"]["cum"][5], surf.side_t["right"]["cum"][5])
    inner = np.where(c.kappa > 0, surf.side_t["left"]["cum"][5], surf.side_t["right"]["cum"][5])
    bad = np.abs(c.kappa) * inner > .85
    if bad.any():
        i = int(np.argmax(np.abs(c.kappa) * inner))
        out.append(f"{seg.id}: inner edge folds near s={c.s[i]:.0f} (radius {1 / abs(c.kappa[i]):.1f} m, half width {inner[i]:.1f} m)")
    if np.abs(c.grade).max() > .16:
        out.append(f"warning: {seg.id}: grade reaches {np.abs(c.grade).max():.2f}")
    al = seg.speed ** 2 * np.abs(c.kappa).max() / G
    if al > .9:
        out.append(f"warning: {seg.id}: {al:.2f} g lateral if driven at the speed limit; use a lower target speed there")
    for nm, i in (("start", 0), ("end", -1)):
        if abs(c.kappa[i]) > 2e-3:
            out.append(f"warning: {seg.id}: curvature {c.kappa[i]:.4f} at segment {nm}; joins should be straight")
    for t in seg.tunnels:
        m = (c.s >= t["s0"]) & (c.s <= t["s1"])
        if t["s1"] <= t["s0"]:
            out.append(f"{seg.id}: tunnel {t['id']} has no length")
            continue
        if t["role"] != "internal":
            d = m & surf.dark
            if np.abs(c.kappa[d]).max() > 5e-4 or np.abs(c.grade[d]).max() > .005:
                out.append(f"warning: {seg.id}: shared dark section should be straight and level "
                           f"(kappa {np.abs(c.kappa[d]).max():.4f}, grade {np.abs(c.grade[d]).max():.3f})")
            if t["s1"] - t["s0"] < LINK["min_length"]:
                out.append(f"warning: {seg.id}: link tunnel is {t['s1'] - t['s0']:.0f} m, below {LINK['min_length']:.0f} m")
            i = np.searchsorted(c.s, t["s0"] if t["role"] == "link_out" else t["s1"])
            i = min(i, len(c.s) - 1)
            if any(q["dir"] < 0 and (q["R"] - q["L"])[i] > .1 for q in surf.strips):
                out.append(f"warning: {seg.id}: oncoming lane enters link tunnel {t['id']}; it closes inside the bore")
    for kind, items in (("bridge", seg.bridges), ("barrier", seg.barriers), ("mark", seg.marks)):
        for b in items:
            if b.get("s1", L) <= b.get("s0", 0):
                out.append(f"{seg.id}: {kind} {b} has no length")
    if not np.isfinite(w).all():
        out.append(f"{seg.id}: nonfinite width")
    return out + (check_loop(surf) if seg.loop else [])


def check_loop(surf):
    """Reasons why the end of a loop segment would not line up with its start."""
    c, out, sid = surf.c, [], surf.seg.id
    full = 2 * math.pi
    if abs(c.turn - round(c.turn / full) * full) > 1e-3:
        out.append(f"{sid}: loop turns {math.degrees(c.turn):.2f} deg in total; sun and sky will jump unless it is 0 or 360")
    if abs(c.step[2]) > .01 and abs(c.turn) < 1e-3:
        out.append(f"warning: {sid}: loop climbs {c.step[2]:.2f} m per lap; scenery and horizon must move with it")
    for n, t, tol in (("grade", c.grade, .001), ("curvature", c.kappa, 5e-4), ("bank", surf.bank_t, 1e-3)):
        if abs(t[-1] - t[0]) > tol:
            out.append(f"{sid}: loop {n} step {t[-1] - t[0]:.5f}")
    tabs = [q[k] for q in surf.strips for k in "LR"] + [x for q in surf.side_t.values() for x in [*q["cum"], q["kerb_h"]]]
    e = max(abs(float(t[-1] - t[0])) for t in tabs)
    if e > 1e-3:
        out.append(f"{sid}: loop cross-section step {e:.3f} m")
    if surf.link.max() > 0:
        out.append(f"{sid}: a loop cannot contain a link tunnel")
    for kind, items in (("tunnel", surf.seg.tunnels), ("bridge", surf.seg.bridges)):
        for q in items:
            if (q["s0"] < 14) != (q["s1"] > surf.length - 14):
                out.append(f"{sid}: {kind} touches one end of the loop; keep 14 m clear or cover the whole lap")
    return out


def check_join(a, b, tol=0.02):
    """Problems where Surface a ends and Surface b begins (same coordinate frame)."""
    out = []
    fa, fb = a.frame(a.length), b.frame(0.0)
    shared = a.link[-1] > .99 and b.link[0] > .99          # link tunnels meet on the ego line, whatever the lane count
    pa, pb = (a.ego_pose(a.length)["pos"], b.ego_pose(0.0)["pos"]) if shared else (a.c.p[-1], b.c.p[0])
    d = np.linalg.norm(pa - pb)
    if d > tol:
        out.append(f"position gap {d:.3f} m")
    dy = (float(fa["yaw"]) - float(fb["yaw"]) + math.pi) % (2 * math.pi) - math.pi
    if abs(dy) > .002:
        out.append(f"heading step {dy:.4f} rad")
    for k, t in (("grade", .002), ("kappa", .001), ("bank", .002)):
        if abs(float(fa[k]) - float(fb[k])) > t:
            out.append(f"{k} step {float(fa[k]) - float(fb[k]):.4f}")
    if shared:
        pass                                                # both sides are the LINK section by construction
    elif len(a.strips) == len(b.strips):
        e = max(max(abs(p[k][-1] - q[k][0]) for k in "LR") for p, q in zip(a.strips, b.strips))
        if e > tol:
            out.append(f"lane edge step {e:.3f} m")
    else:
        out.append("lane count differs")
    return [f"{a.seg.id} -> {b.seg.id}: {x}" for x in out]
