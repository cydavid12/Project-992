"""Plan a long, legal, continuous drive over OpenStreetMap roads: one-way streets, access rules and turn bans are obeyed.
Used by geo_tours.py. Not checked: temporary closures, time-dependent rules (listed as notes), traffic lights in the timing."""
import heapq
import math
import os
import subprocess

import numpy as np

import geo_fetch as G

KIND = {"motorway": 1.0, "trunk": 1.0, "primary": 1.0, "secondary": 1.05, "tertiary": 1.15, "unclassified": 1.35, "residential": 1.6, "living_street": 3.0,
        "motorway_link": 1.1, "trunk_link": 1.1, "primary_link": 1.1, "secondary_link": 1.15, "tertiary_link": 1.2, "service": 6.0}
SPEED = {"motorway": 90, "trunk": 60, "primary": 50, "secondary": 50, "tertiary": 40, "unclassified": 40, "residential": 30, "living_street": 10, "service": 15}
NO = {"no", "private", "agricultural", "forestry", "delivery", "destination", "customers", "permit"}


class Net:
    def __init__(self, extract, box):
        """box: lon0, lat0, lon1, lat1"""
        import osmium
        if extract == "overture":
            return self.from_overture(box)
        out = f"{extract}.net{'_'.join(f'{v:.3f}' for v in box)}.osm.pbf"
        if not os.path.exists(out):
            cut = out + ".cut.osm.pbf"
            subprocess.run(["osmium", "extract", "-s", "complete_ways", "-b", ",".join(map(str, box)), extract, "-o", cut, "--overwrite", "--no-progress"], check=True)
            subprocess.run(["osmium", "tags-filter", cut, "w/highway", "r/type=restriction", "-o", out + ".t.osm.pbf", "--overwrite", "--no-progress"], check=True)
            os.replace(out + ".t.osm.pbf", out)
            os.remove(cut)
        self.pos, self.adj, self.way, self.timed = {}, {}, {}, set()
        rel = []
        for o in osmium.FileProcessor(out).with_locations():
            if o.is_way():
                t = dict(o.tags)
                k = t.get("highway")
                mv = t.get("motorcar") or t.get("motor_vehicle") or t.get("vehicle") or t.get("access")
                if k not in KIND or t.get("area") == "yes" or mv in NO:
                    continue
                if k == "service" and t.get("service") in ("parking_aisle", "driveway", "drive-through", "emergency_access"):
                    continue
                if any(c.endswith(":conditional") and c.split(":")[0] in ("access", "motor_vehicle", "motorcar", "vehicle", "oneway") for c in t):
                    self.timed.add(o.id)
                ns = [(n.ref, n.lon, n.lat) for n in o.nodes if n.location.valid()]
                ow = {"yes": 1, "1": 1, "true": 1, "-1": -1}.get(t.get("oneway"), 1 if k.startswith("motorway") or t.get("junction") in ("roundabout", "circular") else 0)
                self.way[o.id] = {"kind": k, "name": t.get("name:en") or t.get("name"), "local": t.get("name"), "ref": t.get("ref"), "lanes": t.get("lanes"),
                                  "speed": self.speed(t.get("maxspeed"), k), "tunnel": t.get("tunnel") not in (None, "no"), "bridge": t.get("bridge") not in (None, "no"),
                                  "tags": {c: t[c] for c in t if "conditional" in c}}
                for (a, x, y), (b, u, v) in zip(ns, ns[1:]):
                    self.pos[a], self.pos[b] = (x, y), (u, v)
                    d = self.dist((x, y), (u, v))
                    if ow >= 0:
                        self.adj.setdefault(a, []).append((b, d, o.id))
                    if ow <= 0:
                        self.adj.setdefault(b, []).append((a, d, o.id))
            elif o.is_relation():
                t = dict(o.tags)
                r = t.get("restriction") or t.get("restriction:motorcar")
                if r and "motorcar" not in t.get("except", ""):
                    m = {}
                    for x in o.members:
                        m.setdefault(x.role, []).append((x.type, x.ref))
                    if m.get("via") and m["via"][0][0] == "n":
                        rel += [(r, f[1], m["via"][0][1], q[1]) for f in m.get("from", []) for q in m.get("to", [])]
        self.ban, self.only = set(), {}
        for r, f, v, q in rel:
            if r.startswith("no_"):
                self.ban.add((f, v, q))
            elif r.startswith("only_"):
                self.only.setdefault((f, v), set()).add(q)
        self.ids = np.array(list(self.pos))
        self.xy = np.array([self.pos[i] for i in self.ids])

    def from_overture(self, box):
        """Same network from Overture (Iceland). Overture turn bans are not read."""
        import geo_places as P
        fr = G.Frame((box[1] + box[3]) / 2, (box[0] + box[2]) / 2)
        x0, y0 = fr.xy(box[0], box[1]); x1, y1 = fr.xy(box[2], box[3])
        self.pos, self.adj, self.way, self.ban, self.only = {}, {}, {}, set(), {}
        num = {}
        for i, r in enumerate(P.overture_roads(fr, (x0, y0, x1, y1))):
            if r["kind"] not in KIND:
                continue
            self.way[i] = {"kind": r["kind"], "name": r["name"], "local": r["name"], "ref": r["ref"], "lanes": None, "speed": self.speed(r["maxspeed"], r["kind"]),
                           "tunnel": r["tunnel"], "bridge": r["bridge"], "tags": {}}
            ll = fr.lonlat(r["xy"])
            ks = [num.setdefault((round(x, 1), round(y, 1)), len(num)) for x, y in r["xy"]]
            for a, b, p, q in zip(ks, ks[1:], ll, ll[1:]):
                self.pos[a], self.pos[b] = tuple(p), tuple(q)
                d = self.dist(p, q)
                if r["oneway"] >= 0:
                    self.adj.setdefault(a, []).append((b, d, i))
                if r["oneway"] <= 0:
                    self.adj.setdefault(b, []).append((a, d, i))
        self.ids = np.array(list(self.pos))
        self.xy = np.array([self.pos[i] for i in self.ids])

    @staticmethod
    def speed(s, k):
        v = G.num(s)
        if v and "mph" in str(s):
            v *= 1.609
        return v or SPEED.get(k.replace("_link", ""), 40)

    @staticmethod
    def dist(a, b):
        return math.hypot((a[0] - b[0]) * 111320 * math.cos(math.radians((a[1] + b[1]) / 2)), (a[1] - b[1]) * 110950)

    def near(self, lat, lon, r=60, name=None):
        d = np.hypot((self.xy[:, 0] - lon) * 111320 * math.cos(math.radians(lat)), (self.xy[:, 1] - lat) * 110950)
        k = np.argsort(d)[:4000]
        out = {}
        for i in k:
            n = int(self.ids[i])
            if d[i] <= r and n in self.adj:
                if not name or any(name[1:] in str(self.way[w]["ref"]).replace(" ", "").split(";") if name[0] == "=" else name.lower() in f"{self.way[w]['name']} {self.way[w]['local']} {self.way[w]['ref']}".lower() for _, _, w in self.adj[n]):
                    out[n] = float(d[i])
        if not out:
            raise RuntimeError(f"no road {name or ''} within {r} m of {lat}, {lon}; nearest {d[k[0]]:.0f} m")
        return out

    def path(self, pts, uturn=False):
        """pts: [(lat, lon[, radius[, street name]])]. Returns edges [(from, to, metres, way)] and the node reached at each point."""
        start = self.near(*pts[0])
        states = {(None, n, None): (3 * d, None) for n, d in start.items()}     # (previous node, node, way) -> cost, chain
        marks = []
        chain = None
        for p in pts[1:]:
            goal = self.near(*p)
            tx, ty = p[1], p[0]
            h = lambda n: max(0.0, self.dist(self.pos[n], (tx, ty)) - (p[2] if len(p) > 2 else 60))
            best = {s: c for s, (c, _) in states.items()}
            back = {s: b for s, (_, b) in states.items()}
            q = [(c + h(s[1]), i, s) for i, (s, c) in enumerate(best.items())]
            heapq.heapify(q)
            cnt, done, found = len(q), set(), {}
            limit = 1e18
            while q:
                f, _, s = heapq.heappop(q)
                if s in done:
                    continue
                if f > limit:
                    break
                done.add(s)
                u, n, w = s
                if n in goal and s not in found:
                    found[s] = best[s] + 3 * goal[n]
                    limit = min(limit, f + 150)
                    if len(found) > 12:
                        break
                must = self.only.get((w, n))
                for m, d, w2 in self.adj.get(n, []):
                    if m == u and not (uturn and len(self.adj.get(n, [])) == 1):
                        continue
                    if (w, n, w2) in self.ban or (must and w2 not in must):
                        continue
                    turn = 0.0
                    if u is not None:
                        a, b, c = self.pos[u], self.pos[n], self.pos[m]
                        k = math.cos(math.radians(b[1]))
                        x1, y1, x2, y2 = (b[0] - a[0]) * k, b[1] - a[1], (c[0] - b[0]) * k, c[1] - b[1]
                        ang = abs(math.degrees(math.atan2(x1 * y2 - y1 * x2, x1 * x2 + y1 * y2)))
                        turn = 400 if ang > 160 else 25 if ang > 60 and w2 != w else 0
                    t = (n, m, w2)
                    c = best[s] + d * KIND[self.way[w2]["kind"]] + turn
                    if c < best.get(t, 1e18):
                        best[t], back[t] = c, (s, d)
                        cnt += 1
                        heapq.heappush(q, (c + h(m), cnt, t))
            if not found:
                raise RuntimeError(f"no legal way to {p}")
            # unroll the best arrival; the next leg starts from exactly that state
            e = min(found, key=found.get)
            leg, s = [], e
            while isinstance(back.get(s), tuple):
                prev, d = back[s]
                leg.append((prev[1], s[1], d, s[2]))
                s = prev
            chain = (chain or []) + leg[::-1]
            marks.append(len(chain))
            states = {e: (0.0, None)}
        return chain, marks
