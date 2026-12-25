#!/usr/bin/env python3
"""Photographic reference library (standard library + Pillow).
  refs_fetch.py find [slug..]    candidates from Wikimedia Commons -> cache/refs/<slug>/candidates.json + small pictures
  refs_fetch.py sheet <slug> [n] numbered contact sheets of the candidates (cache/refs/<slug>/sheet_*.jpg)
  refs_fetch.py pick <slug>      tagged choice from stdin -> refs_manifest.csv
  refs_fetch.py get [slug..]     download the pictures listed in refs_manifest.csv (1280 px; --size 1920 for larger) -> cache/refs/<slug>/
Only CC0, public domain, CC BY and CC BY-SA files are accepted. Pictures never enter git."""
import concurrent.futures as cf, csv, hashlib, html, json, pathlib, re, sys, time, urllib.error, urllib.parse, urllib.request
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]; OUT = ROOT/"cache/refs"
UA = "photo-reference-fetcher/1.0 python-urllib"   # generic on purpose: no personal contact, so Commons allows 10 API calls a minute
SIZE = int(sys.argv[sys.argv.index("--size") + 1]) if "--size" in sys.argv else 1280   # 1280 is served quickly, 1920 only very slowly
PACE = 6.5; _last = [0.0]
API = "https://commons.wikimedia.org/w/api.php"
OK = re.compile(r"^(cc0|public domain|pd|cc[ -]by([ -]sa)?[ -]\d)", re.I)

def http(url, tries=5):   # waits as long as the server asks
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503): raise
            time.sleep(float(e.headers.get("Retry-After") or 5 * (i + 1)))
        except (urllib.error.URLError, TimeoutError): time.sleep(3 * (i + 1))
    raise SystemExit("gave up: " + url[:120])

def text(v): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(v or "")))).strip()

def api(tries=8, **p):
    """One paced Commons call; errors inside a 200 answer count as errors. Answers are cached, so a stopped run resumes."""
    u = API + "?" + urllib.parse.urlencode(dict(action="query", format="json", formatversion=2, **p))
    c = OUT/"_api"/(hashlib.sha1(u.encode()).hexdigest() + ".json"); c.parent.mkdir(parents=True, exist_ok=True)
    if c.exists(): return json.loads(c.read_text())
    for i in range(tries):
        time.sleep(max(0, _last[0] + PACE - time.time())); _last[0] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=60) as r: d = json.loads(r.read())
            if "error" not in d: c.write_text(json.dumps(d)); return d
            why, wait = d["error"].get("code"), 8
        except urllib.error.HTTPError as e: why, wait = e.code, float(e.headers.get("Retry-After") or 20)
        except (urllib.error.URLError, TimeoutError, ValueError) as e: why, wait = repr(e), 8
        print("  retry", why, wait, flush=True); time.sleep(min(wait, 60))
    print("  GAVE UP", str(p)[:150], flush=True); return {}

def query(**gen):
    d = api(prop="imageinfo|coordinates", iiprop="url|size|mime|extmetadata|metadata", iiurlwidth=330, colimit="max",
            iiextmetadatafilter="LicenseShortName|LicenseUrl|Artist|DateTimeOriginal|ImageDescription", **gen)
    return d.get("query", {}).get("pages", [])

def find(slug, cfg):
    d = OUT/slug/"thumb"; d.mkdir(parents=True, exist_ok=True); seen = {}
    jobs = [(dict(generator="categorymembers", gcmtype="file", gcmlimit=50, gcmtitle="Category:" + c.split("|")[0]), c.split("|")[1]) for c in cfg["category"]]
    if "--search" in sys.argv:
        jobs += [(dict(generator="search", gsrnamespace=6, gsrlimit=40, gsrsearch=q.split("|")[0] + " filetype:bitmap filew:>1600"), q.split("|")[1]) for q in cfg["search"]]
        for n in cfg["near"]:
            la, lo, r = n.split(","); jobs.append((dict(generator="geosearch", ggscoord=f"{la}|{lo}", ggsradius=r, ggsnamespace=6, ggslimit=50), "near"))
    for gen, topic in jobs:
        got = query(**gen); print(" ", slug, gen.get("gcmtitle") or gen["generator"], len(got), flush=True)
        for p in sorted(got, key=lambda q: q.get("index", 0)):
            ii = (p.get("imageinfo") or [None])[0]
            if not ii or p["title"] in seen or ii["mime"] != "image/jpeg" or ii["width"] < 1600: continue
            m = {k: text(v.get("value")) for k, v in (ii.get("extmetadata") or {}).items()}
            if not OK.match(m.get("LicenseShortName", "")): continue
            ex = {e["name"]: e["value"] for e in ii.get("metadata") or [] if e["name"] in ("GPSImgDirection", "FocalLengthIn35mmFilm")}
            c = (p.get("coordinates") or [{}])[0]
            seen[p["title"]] = dict(title=p["title"], page=ii["descriptionurl"], thumb=ii["thumburl"], w=ii["width"], h=ii["height"], topic=topic,
                licence=m["LicenseShortName"], licence_url=m.get("LicenseUrl", ""), author=m.get("Artist", "")[:120], date=m.get("DateTimeOriginal", "")[:19],
                desc=m.get("ImageDescription", "")[:200], lat=c.get("lat"), lon=c.get("lon"), heading=ex.get("GPSImgDirection"), focal35=ex.get("FocalLengthIn35mmFilm"))
    rows = list(seen.values())
    def pic(r):
        f = d/(hashlib.sha1(r["title"].encode()).hexdigest()[:12] + ".jpg"); r["small"] = f.name
        if not f.exists():
            try: f.write_bytes(http(r["thumb"]))
            except (urllib.error.HTTPError, SystemExit) as e: print("  no picture", r["title"], e, flush=True)
    for i, r in enumerate(rows): r["n"] = i
    with cf.ThreadPoolExecutor(3) as ex: list(ex.map(pic, rows))
    (OUT/slug/"candidates.json").write_text(json.dumps(rows, ensure_ascii=False, indent=0)); print(slug, len(rows), flush=True)

def sheet(slug, per=70, cols=10, w=190, h=128):
    from PIL import Image, ImageDraw, ImageOps
    rows = json.loads((OUT/slug/"candidates.json").read_text())
    for k in range(0, len(rows), per):
        s = Image.new("RGB", (cols * w, -(-per // cols) * h)); dr = ImageDraw.Draw(s)
        for j, r in enumerate(rows[k:k + per]):
            f = OUT/slug/"thumb"/r["small"]
            if not f.exists(): continue
            x, y = j % cols * w, j // cols * h
            im = ImageOps.contain(Image.open(f).convert("RGB"), (w - 2, h - 2)); s.paste(im, (x, y))
            dr.rectangle((x, y, x + 24, y + 11), fill="black"); dr.text((x + 2, y), str(r["n"]), fill="yellow")
        s.save(OUT/slug/f"sheet_{k // per}.jpg", quality=85)

COLS = "place file topic time weather view chase note title page author licence licence_url date lat lon heading focal35 width height download".split()
def pick(slug):
    """stdin: number|topic|time|weather|view|chase(0-2)|note -> rows in refs_manifest.csv (replaces the rows of this place that came from Commons)."""
    c = {r["n"]: r for r in json.loads((OUT/slug/"candidates.json").read_text())}; m = HERE/"refs_manifest.csv"
    rows = [r for r in csv.DictReader(open(m, encoding="utf-8")) if r["place"] != slug or r["download"]] if m.exists() else []
    for l in sys.stdin:
        if not l.strip(): continue
        n, topic, t, wx, view, chase, note = l.strip().split("|"); r = c[int(n)]
        rows.append(dict(place=slug, file=f"{topic}_{t}_{hashlib.sha1(r['title'].encode()).hexdigest()[:8]}.jpg", topic=topic, time=t, weather=wx, view=view, chase=chase, note=note, title=r["title"], page=r["page"],
            author=r["author"], licence=r["licence"], licence_url=r["licence_url"], date=r["date"], lat=r["lat"], lon=r["lon"], heading=r["heading"], focal35=r["focal35"], width=r["w"], height=r["h"], download=""))
    with open(m, "w", newline="", encoding="utf-8") as f: w = csv.DictWriter(f, COLS); w.writeheader(); w.writerows(rows)
    print(slug, sum(r["place"] == slug for r in rows), "of", len(rows))

def address(r):
    """File address from the title alone (Commons stores a file under the md5 of its name), so no API call is needed."""
    n = r["title"].split(":", 1)[1].replace(" ", "_"); h = hashlib.md5(n.encode()).hexdigest(); q = urllib.parse.quote(n); b = "https://upload.wikimedia.org/wikipedia/commons/"
    return f"{b}{h[0]}/{h[:2]}/{q}" if int(r["width"]) <= SIZE else f"https://thumb.wikimedia.org/wikipedia/commons/thumb/{h[0]}/{h[:2]}/{q}/{SIZE}px-" + ("thumbnail.jpg" if len(n.encode()) > 160 else q)

def get(slugs):
    def one(r):
        f = OUT/r["place"]/r["file"]
        if f.exists(): return 0
        f.parent.mkdir(parents=True, exist_ok=True)
        try: f.write_bytes(http(r["download"] or address(r), 12)); time.sleep(0.7); return 1      # large pictures are limited: one at a time
        except (urllib.error.HTTPError, SystemExit) as e: print("  missing", r["place"], r["title"], e, flush=True); return 0
    rows = [r for r in csv.DictReader(open(HERE/"refs_manifest.csv", encoding="utf-8")) if not slugs or r["place"] in slugs]
    print(sum(map(one, rows)), "new of", len(rows))

if __name__ == "__main__":
    cmd, a = sys.argv[1], [x for x in sys.argv[2:] if x[:2] != "--" and x != str(SIZE)]; P = json.loads((HERE/"refs_places.json").read_text())
    if cmd == "find": [find(s, P[s]) for s in (a or [k for k in P if k[0] != "_"])]
    elif cmd == "sheet": sheet(a[0], *map(int, a[1:]))
    elif cmd == "pick": pick(a[0])
    elif cmd == "get": get(a)
