"""Tracks that cross the set drive on the level, from OpenStreetMap: paths/<place>.rails.json (small, in git; read by app/director/rail.gd).
    python3 Runtime/director/rail_lines.py miami <extract.osm.pbf>
Per crossing the tracks that run through it, followed REACH metres to both sides over switches along the straightest way; metres east, metres south (Godot x, z). up: on a bridge there."""
import json, os, subprocess, sys, tempfile
import numpy as np
import osmium
from pyproj import Transformer
from shapely.geometry import LineString
HERE = os.path.dirname(os.path.abspath(__file__)); REACH = 1100.0


def main(slug, pbf):
    lat, lon = json.load(open(f"{HERE}/places.json"))[slug]["origin"]; T = Transformer.from_crs(4326, f"+proj=tmerc +lat_0={lat} +lon_0={lon} +k=1 +x_0=0 +y_0=0 +datum=WGS84 +units=m", always_xy=True); ways = {}
    with tempfile.TemporaryDirectory() as d:
        small = d + "/r.osm.pbf"; subprocess.run(["osmium", "tags-filter", pbf, "w/railway=rail", "-o", small], check=True)
        class H(osmium.SimpleHandler):
            def way(s, o):
                t = {k.k: k.v for k in o.tags}
                if t.get("service") in ("yard", "siding", "spur") or t.get("tunnel") == "yes": return
                q = [(n.ref, *T.transform(n.lon, n.lat)) for n in o.nodes if n.location.valid()]
                if len(q) > 1: ways[o.id] = (t, q)
        H().apply_file(small, locations=True)
    follow(slug, ways)


def follow(slug, ways):
    ends = {}
    for i, (_, q) in ways.items():
        for z in (0, -1): ends.setdefault(q[z][0], []).append((i, z))
        for n in q[1:-1]: ends.setdefault(n[0], [])
    L = np.array(json.load(open(f"{HERE}/paths/{slug}.json"))["line"]); drive = LineString(np.c_[L[:, 0], -L[:, 2]]); out = []
    for i, (t, q) in ways.items():
        if t.get("bridge", "no") != "no": continue
        g = LineString([p[1:] for p in q]).intersection(drive)
        for p in getattr(g, "geoms", [g]):
            if p.is_empty: continue
            side = []
            for fwd in (1, 0):                       # from the crossing outwards, way after way
                w, up = (q if fwd else q[::-1]), False; line = LineString([a[1:] for a in w]); s0 = line.project(p); acc = [(p.x, p.y, 0)]; d = [line.project(__import__("shapely").geometry.Point(a[1:])) for a in w]
                acc += [(a[1], a[2], 0) for a, s in zip(w, d) if s > s0 + .5]; used = {i}; last = w[-1][0]
                while LineString([a[:2] for a in acc]).length < REACH:
                    h = np.subtract(acc[-1][:2], acc[-2][:2]); best = None
                    for j, z in ends.get(last, []):
                        if j in used: continue
                        r = ways[j][1] if z == 0 else ways[j][1][::-1]; e = np.subtract(r[1][1:], r[0][1:]); c = h @ e / max(np.hypot(*h) * np.hypot(*e), 1e-9)
                        if c > .85 and (best is None or c > best[0]): best = (c, j, r)
                    if not best: break
                    _, j, r = best; used.add(j); b = int(ways[j][0].get("bridge", "no") != "no"); acc += [(a[1], a[2], b) for a in r[1:]]; last = r[-1][0]
                side.append(acc)
            pts = side[1][::-1] + side[0][1:]; ln = LineString([a[:2] for a in pts])
            mph = float((t.get("maxspeed") or "30").split()[0])
            out.append(dict(way=i, name=t.get("name", ""), usage=t.get("usage", ""), mps=round(mph * .44704, 1), at_m=round(drive.project(p)), s=round(ln.project(p), 1), xz=[[round(a[0], 1), round(-a[1], 1)] for a in pts], up=[a[2] for a in pts]))
    out.sort(key=lambda r: r["at_m"])
    json.dump(dict(schema="p992.rails/1", place=slug, axes="x east, z south, metres", credit="Track positions (c) OpenStreetMap contributors, ODbL 1.0", tracks=out), open(f"{HERE}/paths/{slug}.rails.json", "w"), separators=(",", ":"))
    for r in out: print("%s way %d at %d m: %.0f m of track, bridge points %d, %s m/s" % (r["name"], r["way"], r["at_m"], LineString(r["xz"]).length, sum(r["up"]), r["mps"]))


if __name__ == "__main__": main(*sys.argv[1:3])
