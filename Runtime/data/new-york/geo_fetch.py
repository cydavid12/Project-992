"""Raw open data for the real street, into cache/new-york/geo (never committed): python3 Locations/new-york/geo_fetch.py
Only needed to rebuild place.json with geo_place.py; the scene itself reads place.json. Prints source, size and SHA-256 of every file (kept in geo_sources.json)."""
import hashlib, io, json, os, re, struct, sys, time, urllib.parse, urllib.request, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "..", "cache", "new-york", "geo"))
S, W, N, E = 40.7525, -73.9905, 40.7635, -73.9795                       # 38th to 53rd Street, Sixth to Eighth Avenue
SODA = "https://data.cityofnewyork.us/resource/%s.json?"
TERMS = "https://opendata.cityofnewyork.us/overview/#termsofuse"
LAYERS = {"buildings": ("5zhs-2jue", "the_geom"), "curbs": ("5xvt-8cbk", "the_geom"), "sidewalks": ("52n9-sdep", "the_geom"), "plazas": ("ue2e-9jm2", "the_geom"),
          "roadbed": ("i36f-5ih7", "the_geom"), "centerline": ("inkn-q76z", "the_geom"), "trees": ("hn5i-inap", "location"), "hydrants": ("5bgh-vtsn", "the_geom"),
          "dot_plazas": ("k5k6-6jex", "the_geom"), "shelters": ("t4f2-8md7", "location1")}
GML = "https://maps.nyc.gov/download/3dmodel/DA_WISE_GML.zip"
UA = {"User-Agent": "open-geodata-fetch/1.0"}


def get(url, head=None):
    for i in range(5):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={**UA, **(head or {})}), timeout=120).read()
        except Exception:
            if i == 4:
                raise
            time.sleep(2 ** i)


class Remote(io.RawIOBase):
    """The 916 MB archive of the city model read in ranges, so that only the Midtown members travel."""
    def __init__(self, url):
        self.u, self.p = url, 0
        self.n = int(urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers=UA), timeout=60).headers["Content-Length"])
    seekable = readable = lambda s: True
    def seek(self, o, w=0):
        self.p = o if w == 0 else self.p + o if w == 1 else self.n + o
        return self.p
    def tell(self):
        return self.p
    def readinto(self, b):
        k = min(len(b), self.n - self.p)
        if k <= 0:
            return 0
        d = get(self.u, {"Range": f"bytes={self.p}-{self.p + k - 1}"}); b[:len(d)] = d; self.p += len(d)
        return len(d)


def gml(box, path):
    """Buildings of the 2014 city model inside box (feet, EPSG:2263): {bin: [surface polygons]}."""
    z = zipfile.ZipFile(io.BufferedReader(Remote(GML), 1 << 22)); d = z.read("DeliveryArea.shp"); r = z.read("DeliveryArea.dbf")
    nrec, hl, rl = struct.unpack("<IHH", r[4:12]); p, areas = 100, []
    for i in range(nrec):
        n = struct.unpack(">i", d[p + 4:p + 8])[0] * 2; bb = struct.unpack("<4d", d[p + 12:p + 44]); p += 8 + n
        areas.append((bb, r[hl + i * rl:hl + (i + 1) * rl].decode("latin1")))
    hit = [t.split() for bb, t in areas if bb[0] < box[2] and bb[2] > box[0] and bb[1] < box[3] and bb[3] > box[1]]
    print("delivery areas", hit, flush=True); out = {}
    for name in sorted({"DA" + t[0] for t in hit}):
        f = "DA_WISE_GMLs/%s_3D_Buildings_Merged.gml" % name; k = 0; buf = ""
        with z.open(f) as q:
            t = io.TextIOWrapper(q, "utf8")
            while True:
                c = t.read(1 << 22); buf += c
                parts = buf.split("</bldg:Building>"); buf = parts.pop() if c else ""
                for b in parts:
                    m = re.search(r"<gml:posList[^>]*>([^<]+)", b)
                    if not m:
                        continue
                    x, y = map(float, m.group(1).split()[:2])
                    if not (box[0] < x < box[2] and box[1] < y < box[3]):
                        continue
                    i = re.search(r'name="BIN">\s*<gen:value>(\d+)', b); sf = []
                    for kind, body in re.findall(r"<bldg:(Roof|Wall|Ground)Surface.*?>(.*?)</bldg:\1Surface>", b, re.S):
                        for pl in re.findall(r"<gml:posList[^>]*>([^<]+)", body):
                            sf.append([kind[0], [round(float(v), 2) for v in pl.split()]])
                    out.setdefault(i.group(1) if i else "x%d" % len(out), []).extend(sf); k += 1
                if not c:
                    break
        print(name, k, "buildings", flush=True)
    json.dump(out, open(path, "w"))


def main():
    os.makedirs(OUT, exist_ok=True); rec = {}
    poly = f"MULTIPOLYGON((({W} {S},{E} {S},{E} {N},{W} {N},{W} {S})))"
    for k, (i, col) in LAYERS.items():
        p = f"{OUT}/{k}.json"; url = SODA % i + urllib.parse.urlencode({"$limit": 50000, "$where": f"intersects({col},'{poly}')"})
        if not os.path.exists(p):
            open(p, "wb").write(get(url))
        rec[k] = dict(url=url, licence="NYC Open Data, free public use", terms=TERMS)
    p = f"{OUT}/osm.xml"; url = f"https://api.openstreetmap.org/api/0.6/map?bbox={W},{S},{E},{N}"
    if not os.path.exists(p):
        open(p, "wb").write(get(url))
    rec["osm"] = dict(url=url, licence="ODbL 1.0", credit="(c) OpenStreetMap contributors", terms="https://www.openstreetmap.org/copyright")
    p = f"{OUT}/model.json"
    if not os.path.exists(p):
        gml((985900, 213300, 989600, 217600), p)
    rec["model"] = dict(url=GML, licence="NYC Open Data, free public use", terms=TERMS, note="3-D Building Model tnru-abg2, Midtown members, roof, wall and ground polygons")
    for k, r in rec.items():
        f = f"{OUT}/{k}." + ("xml" if k == "osm" else "json"); b = open(f, "rb").read(); r.update(bytes=len(b), sha256=hashlib.sha256(b).hexdigest(), fetched=time.strftime("%Y-%m-%d", time.gmtime(os.path.getmtime(f))))
        print(k, len(b), len(json.loads(b)) if k != "osm" else "")
    json.dump(rec, open(HERE + "/geo_sources.json", "w"), indent=1)


if __name__ == "__main__":
    main()
