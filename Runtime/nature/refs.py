"""Reference photographs for looking and comparing (never textures). Wikimedia Commons, free licences only.
python3 Runtime/nature/refs.py [key ...]  -> cache/nature/ref/<key>_<n>.jpg and refs.json (title, author, licence, page)."""
import html, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "cache", "nature", "ref")
UA = {"User-Agent": "reference-fetch/1.0"}
WANT = {
    "ocean_drive": "Ocean Drive Miami Beach palm trees street", "lummus": "Lummus Park Miami Beach palm lawn",
    "coconut": "Cocos nucifera Florida trees", "royal": "Roystonea regia street trees Florida", "sabal": "Sabal palmetto tree Florida",
    "seagrape": "Coccoloba uvifera shrub Florida beach", "liveoak": "Quercus virginiana tree Florida street", "lawn": "Stenotaphrum secundatum lawn",
    "dunes": "Uniola paniculata dune Florida", "macarthur": "MacArthur Causeway Miami", "nyc_tree": "Manhattan avenue street trees honey locust",
    "dubai_palm": "Dubai date palms road median", "amalfi": "Strada statale 163 Amalfitana road cypress", "grimsel": "Grimselpass road landscape",
    "iceland": "Iceland ring road lava moss landscape", "norway": "Lofoten road mountains birch", "tokyo": "Tokyo ginkgo street trees road",
    "alps_forest": "spruce forest road Switzerland", "maquis": "macchia mediterranea Costiera Amalfitana", "opuntia": "Opuntia ficus-indica Italy roadside",
}
def get(u):
    for i in range(5):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read()
        except urllib.error.HTTPError as e:
            if i == 4: raise
            time.sleep(int(e.headers.get("Retry-After") or 5) + 3 * i + 1)        # the server says how long to wait
INAT = {"coconut": "Cocos nucifera", "royal": "Roystonea regia", "sabal": "Sabal palmetto", "date": "Phoenix dactylifera", "seagrape": "Coccoloba uvifera",
        "liveoak": "Quercus virginiana", "seaoats": "Uniola paniculata", "staug": "Stenotaphrum secundatum", "locust": "Gleditsia triacanthos", "plane": "Platanus",
        "stonepine": "Pinus pinea", "cypress": "Cupressus sempervirens", "opuntia": "Opuntia ficus-indica", "birch": "Betula pubescens", "larch": "Larix decidua",
        "spruce": "Picea abies", "racomitrium": "Racomitrium lanuginosum", "ginkgo": "Ginkgo biloba"}
def species(keys):
    """iNaturalist: research-grade photographs, CC0 or CC BY."""
    path = os.path.join(OUT, "refs_inat.json"); idx = {}
    for k in keys or INAT:
        q = urllib.parse.urlencode({"taxon_name": INAT[k], "photo_license": "cc0,cc-by", "quality_grade": "research", "per_page": 8, "order_by": "votes"})
        n = 0
        for o in json.loads(get("https://api.inaturalist.org/v1/observations?" + q))["results"]:
            for ph in o["photos"][:1]:
                if ph.get("license_code") not in ("cc0", "cc-by"): continue
                name = f"sp_{k}_{n}.jpg"; open(os.path.join(OUT, name), "wb").write(get(ph["url"].replace("square", "medium")))
                idx[name] = {"title": INAT[k], "author": ph["attribution"], "licence": ph["license_code"], "page": o["uri"]}; n += 1
        time.sleep(1.1); json.dump(idx, open(path, "w"), indent=0)
        print(k, n, flush=True)
def main(keys):
    os.makedirs(OUT, exist_ok=True); path = os.path.join(OUT, "refs.json")
    idx = json.load(open(path)) if os.path.exists(path) else {}
    for k in keys or WANT:
        q = urllib.parse.urlencode({"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 14,
            "gsrsearch": WANT.get(k, k.replace("_", " ")) + " filetype:bitmap", "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 1280})
        pages = json.loads(get("https://commons.wikimedia.org/w/api.php?" + q)).get("query", {}).get("pages", {})
        n = 0
        for p in sorted(pages.values(), key=lambda p: p["index"]):
            ii = p["imageinfo"][0]; m = ii["extmetadata"]; lic = m.get("LicenseShortName", {}).get("value", "")
            if not re.match(r"(CC0|CC BY(?!-)|Public domain)", lic) or ii["width"] < 1200 or n >= 6: continue
            name = f"{k}_{n}.jpg"
            try: open(os.path.join(OUT, name), "wb").write(get(ii["thumburl"]))
            except Exception as e: print("skip", p["title"], e); continue
            idx[name] = {"title": p["title"], "author": html.unescape(re.sub("<[^>]+>", "", m.get("Artist", {}).get("value", ""))).strip()[:90], "licence": lic, "page": ii["descriptionurl"]}
            n += 1; time.sleep(.4)
        print(k, n, flush=True); json.dump(idx, open(path, "w"), indent=0)
if sys.argv[1:2] == ["species"]: species(sys.argv[2:])
else: main(sys.argv[1:])
