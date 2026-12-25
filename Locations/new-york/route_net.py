"""Directed street network of Manhattan and downtown Brooklyn from the city centre line file (inkn-q76z), and shortest legal paths on it."""
import heapq, json, math, os, re, sys, urllib.parse
import numpy as np
from geo_fetch import OUT, SODA, get
BOX = (40.695, -74.022, 40.785, -73.945)
KX, KY = 84390., 111050.
xy = lambda lon, lat: (round((lon + 73.9855) * KX, 1), round((lat - 40.7580) * KY, 1))
ll = lambda p: [round(p[0] / KX - 73.9855, 6), round(p[1] / KY + 40.7580, 6)]


def rows():
    p = f"{OUT}/net.json"
    if not os.path.exists(p):
        os.makedirs(OUT, exist_ok=True); s, w, n, e = BOX
        q = f"intersects(the_geom,'MULTIPOLYGON((({w} {s},{e} {s},{e} {n},{w} {n},{w} {s})))')"
        open(p, "wb").write(get(SODA % "inkn-q76z" + urllib.parse.urlencode({"$limit": 50000, "$where": q})))
    return json.load(open(p))


class Net:
    def __init__(self):
        self.E, self.adj, self.names, self.no_turn = [], {}, {}, set()      # no_turn: (corner, from street, to street)
        for r in rows():
            t = r.get("trafdir"); name = re.sub(r"\s+", " ", r.get("full_street_name") or r.get("stname_label") or "").strip()
            if t not in ("FT", "TF", "TW") or r.get("rw_type") in ("5", "6", "7", "10", "12", "13", "14"):
                continue                                 # non-vehicular, paths, steps, driveways, ferries
            g = r["the_geom"]; L = g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]
            for li, l in enumerate(L):                   # a segment can come in pieces: only its two ends carry level codes
                P = [xy(*q[:2]) for q in l]
                z0 = r.get("from_level_code", "13") if li == 0 else "i%s.%d" % (r["physicalid"], li)
                z1 = r.get("to_level_code", "13") if li == len(L) - 1 else "i%s.%d" % (r["physicalid"], li + 1)
                n = sum(math.dist(a, b) for a, b in zip(P, P[1:]))
                for ok, Q, za, zb in ((t != "TF", P, z0, z1), (t != "FT", P[::-1], z1, z0)):
                    if ok:
                        k = len(self.E); a, b = (Q[0], za), (Q[-1], zb)
                        self.E.append(dict(a=a, b=b, pts=Q, n=n, name=name, id=r["physicalid"], width=float(r.get("streetwidth") or 0), mph=float(r.get("posted_speed") or 25), type=r.get("rw_type"), way=t))
                        self.adj.setdefault(a, []).append(k); self.names.setdefault(name, []).append(k)

        # the file draws one bridge segment (66945) over its successor: end it where the next one starts
        q = {e["id"]: e for e in self.E}; e, n = q.get("66945"), q.get("66946")
        if e and n:
            e["pts"], e["b"], e["n"] = [e["pts"][0], n["pts"][0]], n["a"], math.dist(e["pts"][0], n["pts"][0])
        # level codes change along ramps and bridges: a carriageway that ends in the air goes on in the one that starts there in the same direction
        S = np.array([e["a"][0] for e in self.E]); u = lambda p, q: math.atan2(q[1] - p[1], q[0] - p[0])
        for e in list(self.E):
            if not [k for k in self.adj.get(e["b"], []) if self.E[k]["id"] != e["id"]]:
                h = u(e["pts"][-2], e["pts"][-1]); d = np.hypot(*(S - e["b"][0]).T)
                same = [int(k) for k in np.nonzero(d < 8.)[0] if self.E[k]["id"] != e["id"] and abs((u(*self.E[k]["pts"][:2]) - h + math.pi) % (2 * math.pi) - math.pi) < .6 and (self.E[k]["type"] in "239" or e["type"] in "239")]
                if same:
                    self.adj.setdefault(e["b"], []).extend(same)

    def cross(self, s, t):
        """Nodes where streets s and t meet."""
        ends = lambda n: {q for k in self.names.get(n, []) for q in (self.E[k]["a"], self.E[k]["b"])}
        A, B = ends(s), ends(t); c = A & B
        return c or {a for a in A for b in B if math.dist(a[0], b[0]) < 30}

    def path(self, start, goals, prefer, ban=(), into=None):
        """Cheapest legal path of edges; streets outside `prefer` cost eight times as much. No U-turns. start = nodes, or (node, edge before)."""
        q = [(0., i, s, into, None) for i, s in enumerate(sorted(start))]; heapq.heapify(q); seen, back, c = set(), {}, len(q)
        while q:
            d, _, n, e0, prev = heapq.heappop(q); key = (n, e0)
            if key in seen:
                continue
            seen.add(key); back[key] = prev
            if n in goals and prev is not None:
                out = []
                while key and key[1] is not None and back.get(key) is not None:
                    out.append(key[1]); key = back[key]
                return out[::-1]
            for k in self.adj.get(n, []):
                e = self.E[k]
                if e["name"] in ban or e0 is not None and (n[0], self.E[e0]["name"], e["name"]) in self.no_turn or e0 is not None and e["b"] == self.E[e0]["a"] and self.E[e0]["id"] == e["id"]:
                    continue
                turn = 0. if e0 is None or self.E[e0]["name"] == e["name"] else 25.
                c += 1; heapq.heappush(q, (d + turn + e["n"] * (1. if e["name"] in prefer else 8.), c, e["b"], k, key))
        return None


if __name__ == "__main__":
    N = Net(); print(len(N.E), "edges")
    for w in sys.argv[1:]:
        print(w, "->", sorted({(k, len(v), "/".join(sorted({N.E[i]["way"] + N.E[i]["type"] for i in v}))) for k, v in N.names.items() if re.search(w, k)})[:16])
