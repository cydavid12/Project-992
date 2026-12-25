"""Every file the app ships, or that a build copies in, needs source, author, licence and a link.

Not wired into build.sh or steps.json. Do not run this file to switch the check off.
python3 Runtime/tech/check_assets.py [--credits] [--online]
--credits prints the text the app should show. --online re-opens model pages (slow).
Allowed: CC0, CC BY with the attribution text, public domain, ODbL for map data,
permissive code and font licences (MIT, BSD, Apache, OFL), own work.
Not allowed: non-commercial, no-derivatives, share-alike, unknown, editorial, game rips.
"""
import csv, json, os, re, sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.abspath(__file__)
MEDIA = {".png", ".jpg", ".jpeg", ".webp", ".glb", ".gltf", ".bin", ".ogg", ".wav", ".ttf", ".otf"}
SKIP_DIR = {".git", "cache", "__pycache__", ".venv", "node_modules"}
# These files hold the word lists, or they are the note this check writes.
SKIP_TEXT = ("Runtime/tech/check_assets.py", "Runtime/tech/LICENCES.md", "Tools/validate_repo.py")
# The owner keeps the car's own badge and this plate. They are not sign copy.
PLATE = "RXK 723"


def blocks():
    """One DictReader would keep only the first header. The file is several tables glued together."""
    out, header, rows, start = [], None, [], 0
    path = os.path.join(ROOT, "Runtime", "ASSETS.csv")
    with open(path, newline="") as f:
        for n, cells in enumerate(csv.reader(f), 1):
            if not any(c.strip() for c in cells):
                continue
            if "licence" in [c.strip() for c in cells]:
                if header:
                    out.append((start, header, rows))
                header, rows, start = [c.strip() for c in cells], [], n
                continue
            if not header:
                continue
            d = dict(zip(header, cells))
            rows.append({"name": d.get("asset") or d.get("id") or "", "source": d.get("source", ""),
                         "author": d.get("creator") or d.get("author") or "", "licence": d.get("licence", ""),
                         "attribution": d.get("attribution", ""), "track": d.get("track", ""), "line": n})
    if header:
        out.append((start, header, rows))
    return out


def kind(row):
    """Closed list. A credit sentence in the licence cell is not a licence. Own work still needs an author."""
    lic, attr, author = (row["licence"] or "").strip(), (row["attribution"] or "").strip(), (row["author"] or "").strip()
    low = lic.lower()
    if any(k in low for k in ("-nc", "noncommercial", "non-commercial", "-nd", "no-deriv", "no deriv", "editorial", "game rip", "gamerip", "unknown")):
        return "bad", "not allowed (non-commercial, no-derivatives, editorial, game rip or unknown)"
    if any(k in low for k in ("by-sa", "by sa", "share-alike", "sharealike")):
        return "bad", "share-alike is not in the allowed set"
    if "accepted by the user" in low:
        return "info", "owner already accepted this open-data row; keep the credit, it is not a named CC or ODbL licence"
    if low in ("project", "own work", "original") or low.startswith("original"):
        if not author or author.lower().startswith("see "):
            return "bad", "own work needs an author, not a file pointer"
        return "ok", "own"
    if "cc0" in low or "public domain" in low:
        return "ok", "free"
    if any(k in low for k in ("cc-by", "cc by", "attribution 4")):
        if not attr or attr.lower() in ("none", "none needed", "-", "n/a"):
            return "bad", "CC BY needs the attribution text in the attribution cell"
        return "ok", "by"
    if "odbl" in low:
        return "ok", "odbl"
    if "public data license" in low and attr:
        return "ok", "by"  # Japan PDL 1.0 says it is compatible with CC BY 4.0; the credit still has to be there
    if any(k in low for k in ("mit", "bsd", "apache", "ofl", "sil open font")):
        if not author or author.lower().startswith("see "):
            return "bad", "permissive licence still needs the author, not a file pointer"
        return "ok", "permissive"
    if "copernicus dem" in low:
        tail = ""
        if "liability" not in attr.lower():
            tail = " The opened terms also require the liability sentence, and this cell does not have it."
        return "bad", "custom Copernicus DEM licence, not CC, public domain or ODbL." + tail
    if "copernicus" in low or "swisstopo" in low or low.startswith("gsi "):
        return "bad", "custom map licence; the allowed set is CC0, CC BY, public domain, ODbL and permissive code"
    if not low:
        return "bad", "licence cell is empty"
    return "bad", "licence is not in the allowed set"


def link_ok(row, how):
    src = (row["source"] or "").strip()
    if how == "own":
        return bool(src) and ("/" in src or src.endswith(".py"))
    return src.startswith("http://") or src.startswith("https://")


def judge_rows(parts):
    bad, info = [], []
    if len(parts) != 1:
        bad.append("ASSETS.csv has %d tables (headers at %s); one schema is required. Do not delete rows." % (len(parts), ", ".join(str(s) for s, _, _ in parts)))
    dup_lines, shifted = [], []
    faults = defaultdict(list)
    for start, header, rows in parts:
        names = [r["name"] for r in rows]
        for n in {x for x in names if names.count(x) > 1}:
            dup_lines.append("%s (table at %d)" % (n, start))
        for r in rows:
            src, track = (r["source"] or "").strip(), (r["track"] or "").strip()
            # Aerial rows were appended with the other column order, under the scans header.
            if not src.startswith("http") and track.endswith(".py"):
                shifted.append(r)
                continue
            status, why = kind(r)
            if status == "info":
                info.append("ASSETS.csv:%d %s: %s" % (r["line"], r["name"][:60], why))
            elif status == "bad":
                faults[(r["name"], why)].append(r["line"])
            elif not link_ok(r, why):
                faults[(r["name"], "source is not a link (a script path is only enough for own work)")].append(r["line"])
            elif why == "permissive" and "as stated" in r["licence"].lower():
                info.append("ASSETS.csv:%d %s: licence says %r; the package text was not opened, and the tools are not shipped" % (r["line"], r["name"][:40], r["licence"]))
    if shifted:
        bad.append("ASSETS.csv: %d aerial names are stored in the scans column order (first at line %d, and the same rows again later). The licence cell is a credit sentence and the source is not a link, so Sentinel, USGS, swisstopo and GSI do not count until those rows are rewritten." % (len({r["name"] for r in shifted}), min(r["line"] for r in shifted)))
    if dup_lines:
        bad.append("same name twice inside one table: " + "; ".join(dup_lines[:6]))
    repeated = [n for n, c in __import__("collections").Counter(r["name"] for _, _, rows in parts for r in rows).items() if c > 1]
    if repeated:
        bad.append("ASSETS.csv: %d names are repeated across tables (first: %s)" % (len(repeated), ", ".join(repeated[:4])))
    for (name, why), lines in faults.items():
        bad.append("ASSETS.csv:%s %s: %s" % (",".join(map(str, lines[:4])), name[:70], why))
    return bad, info


def walk_media(rel):
    base = os.path.join(ROOT, rel)
    found = []
    if not os.path.isdir(base):
        return found
    for dirpath, dirs, files in os.walk(base, followlinks=False):
        dirs[:] = [d for d in dirs if d not in SKIP_DIR and not d.startswith(".")]
        for f in files:
            p = os.path.join(dirpath, f)
            if os.path.islink(p) or os.path.splitext(f)[1].lower() not in MEDIA:
                continue
            found.append(os.path.relpath(p, ROOT))
    return found


def missing_files(rows):
    """A row covers a file only when it names that file or its folder. The OSM row does not cover a generated texture."""
    bad, info = [], []
    blob = "\n".join("%s %s" % (r["name"], r["source"]) for r in rows)
    watched = ["Runtime/app", "Runtime/facades/mural_src", "Runtime/skyline"]
    for rel in watched:
        miss = [p for p in walk_media(rel) if os.path.basename(p) not in blob and p not in blob and os.path.dirname(p) not in blob]
        if rel == "Runtime/app" and not walk_media(rel):
            info.append("Runtime/app has no media files yet")
        elif miss:
            show = ", ".join(os.path.basename(p) for p in miss[:6])
            bad.append("%s: %d media file(s) with no row (%s%s)" % (rel, len(miss), show, " ..." if len(miss) > 6 else ""))
    scans = os.path.join(ROOT, "cache", "scans", "out")
    if not os.path.isdir(scans):
        info.append("cache/scans/out is absent, so built scan files were not compared; catalog rows still have to be complete")
    return bad, info


def catalog(rows):
    bad, info = [], []
    path = os.path.join(ROOT, "Runtime", "scans", "catalog.json")
    if not os.path.isfile(path):
        return ["Runtime/scans/catalog.json is missing"], info
    assets = json.load(open(path))["assets"]
    by = {r["name"]: r for r in rows}
    ids = {a["id"] for a in assets}
    for a in assets:
        r = by.get(a["id"])
        if not r:
            bad.append("catalog %s has no ASSETS.csv row" % a["id"])
            continue
        if (r["licence"] or "").strip() != (a.get("licence") or "").strip():
            bad.append("catalog %s licence %s but the csv says %s" % (a["id"], a.get("licence"), r["licence"]))
        if (a.get("author") or "") and (r["author"] or "") and a["author"] not in r["author"] and r["author"] not in a["author"]:
            bad.append("catalog %s author %r but the csv says %r" % (a["id"], a["author"], r["author"]))
        if not (a.get("source") or "").startswith("http"):
            bad.append("catalog %s source is not a link" % a["id"])
        if str(a.get("licence", "")).startswith("CC-BY") and not (a.get("attribution") or "").strip():
            bad.append("catalog %s is CC BY with no attribution" % a["id"])
    rev = {}
    rp = os.path.join(ROOT, "Runtime", "scans", "review.tsv")
    if os.path.isfile(rp):
        for line in open(rp):
            if line.startswith("#") or not line.strip():
                continue
            p = line.rstrip("\n").split("\t")
            rev[p[0]] = p[1] if len(p) > 1 else ""
        refused = [i for i, s in rev.items() if s.strip().lower() == "no" and i in ids]
        if refused:
            bad.append("review said no, but still in the catalog: " + ", ".join(refused))
    picks = os.path.join(ROOT, "Runtime", "scans", "picks.tsv")
    held = []
    if os.path.isfile(picks):
        for line in open(picks):
            if line.startswith("#") or not line.strip():
                continue
            p = line.split("\t")
            if p[0] in ids:
                continue
            held.append(p[0])
    if held:
        info.append("%d picks are not in the catalog (do not fetch until each source page is checked; first: %s)" % (len(held), ", ".join(held[:6])))
    return bad, info


# Product names that ride along on an otherwise free scan. Ordinary words (shell, apple) are not in this list.
PRODUCTS = [(re.compile(p), label) for p, label in (
    (r"Hefty", "Hefty waste basket"), (r"Ecoforms", "Ecoforms plant pot"), (r"Room_Essentials|Room Essentials", "Room Essentials mug"),
    (r"Cole_Hardware|Cole Hardware", "Cole Hardware bowl"), (r"Down_To_Earth|Down To Earth", "Down To Earth pot"),
    (r"Provence_Bath|Provence Bath", "Provence towel"), (r"\bDerbi\b", "Derbi moped"), (r"\bVespa\b", "Vespa scooter"),
    (r"Threshold_", "Threshold house brand"), (r"Target_Basket", "Target basket"))]
HOTEL = re.compile(r"\b(Hilton|Marriott|Fontainebleau|Delano|Setai|Faena|Biltmore|Waldorf)\b")
CHAR = re.compile(r"(?<![A-Za-z])(batman|spider-?man|superman|mickey|pikachu|pokemon|super mario|hello kitty|spongebob|harry potter|star wars|ghibli|totoro)(?![A-Za-z])", re.I)


def marks():
    """Names in files that can become the city. Research notes are listed, not treated as a texture."""
    bad, info = [], []
    cat = os.path.join(ROOT, "Runtime", "scans", "catalog.json")
    text = open(cat).read() if os.path.isfile(cat) else ""
    picks = os.path.join(ROOT, "Runtime", "scans", "picks.tsv")
    extra = open(picks).read() if os.path.isfile(picks) else ""
    ids = set()
    if text:
        ids = {a["id"] for a in json.loads(text)["assets"]}
    for rx, label in PRODUCTS:
        in_cat = rx.search(text or "")
        in_picks = rx.search(extra or "")
        if in_cat:
            bad.append("scan catalog carries a product name (%s); paint over or replace, do not delete the row" % label)
        elif in_picks:
            info.append("picks name %s but that model is not in the catalog; do not fetch it" % label)
    for rel in ("Runtime/director/paths/points.json", "Runtime/app/director/paths/points.json"):
        p = os.path.join(ROOT, rel)
        if os.path.isfile(p) and "Fontainebleau" in open(p).read():
            bad.append("%s uses the hotel name Fontainebleau as a route label; rename the label, do not delete the route" % rel)
    geo = os.path.join(ROOT, "World", "geo_sources.json")
    if os.path.isfile(geo):
        names = sorted(set(HOTEL.findall(open(geo, errors="ignore").read())))
        if names:
            info.append("World/geo_sources.json records hotel names (%s); do not letter them onto signs" % ", ".join(names))
    hits = []
    for dirpath, dirs, files in os.walk(ROOT, followlinks=False):
        dirs[:] = [d for d in dirs if d not in SKIP_DIR and not d.startswith(".")]
        for f in files:
            if os.path.splitext(f)[1].lower() not in (".py", ".gd", ".json", ".csv", ".tsv", ".txt", ".md"):
                continue
            p = os.path.join(dirpath, f)
            rel = os.path.relpath(p, ROOT)
            if rel in SKIP_TEXT or os.path.islink(p):
                continue
            try:
                if os.path.getsize(p) > 2_000_000:
                    continue
                body = open(p, errors="ignore").read()
            except OSError:
                continue
            for i, line in enumerate(body.splitlines(), 1):
                line = re.sub(r"https?://\S+", "", line)
                m = CHAR.search(line)
                if m:
                    hits.append("%s:%d %s" % (rel, i, m.group(0)))
                    if len(hits) > 12:
                        break
        if len(hits) > 12:
            break
    if hits:
        info.append("character or film names: " + "; ".join(hits[:8]))
    else:
        info.append("no batman, mario, pokemon or similar names in text (mural pictures were not all opened)")
    return bad, info


def private():
    """Report the place and the kind. Never print the address, the name or the token."""
    mail = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z][A-Za-z0-9._%+-]*@[A-Za-z0-9-]+\.[A-Za-z]{2,}")
    home = re.compile(r"(?<![A-Za-z0-9_])((?:/Users/|/home/|C:\\Users\\))([A-Za-z0-9._-]+)")
    token = re.compile(r"BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|xox[bap]-[A-Za-z0-9-]{10,}")
    ok_end = ("@anthropic.com", "@example.com", "noreply.github.com")
    ok_who = {"user", "you", "name", "me", "runner", "shared", "yourname", "username"}
    info = []
    binary = {".png", ".jpg", ".jpeg", ".webp", ".glb", ".bin", ".gz", ".zip", ".npz", ".npy", ".pck", ".ogg", ".wav", ".woff", ".ttf", ".otf"}
    for dirpath, dirs, files in os.walk(ROOT, followlinks=False):
        dirs[:] = [d for d in dirs if d not in SKIP_DIR and not d.startswith(".")]
        for f in files:
            p = os.path.join(dirpath, f)
            if os.path.islink(p) or os.path.splitext(f)[1].lower() in binary:
                continue
            rel = os.path.relpath(p, ROOT)
            if rel in SKIP_TEXT:
                continue
            try:
                if os.path.getsize(p) > 2_000_000:
                    continue
                raw = open(p, "rb").read()
            except OSError:
                continue
            if b"\x00" in raw[:800]:
                continue
            for i, line in enumerate(raw.decode("utf-8", "ignore").splitlines(), 1):
                for m in mail.finditer(line):
                    if any(m.group(0).lower().endswith(s) for s in ok_end):
                        continue
                    info.append("%s:%d mail address" % (rel, i))
                bare = re.sub(r"https?://\S+", "", line)
                for m in home.finditer(bare):
                    if m.group(2).lower() in ok_who:
                        continue
                    info.append("%s:%d home path" % (rel, i))
                if token.search(line) and "checkpoint.sh" not in rel:
                    info.append("%s:%d token-like string" % (rel, i))
                if len(info) > 30:
                    return info
    git = os.path.join(ROOT, ".git")
    if os.path.isfile(git) and home.search(re.sub(r"https?://\S+", "", open(git, errors="ignore").read())):
        info.append(".git:1 home path (worktree pointer; do not copy .git into the app)")
    return info


def sharealike():
    info = []
    for rel in ("Runtime/reference/sequences.csv", "Runtime/light/test/sheet.py", "Runtime/nature/refs.py", "Runtime/recon/refs_fetch.py", "Runtime/streets/REPORT.md"):
        p = os.path.join(ROOT, rel)
        if not os.path.isfile(p):
            continue
        text = open(p, errors="ignore").read()
        if re.search(r"CC[- ]BY-SA", text):
            info.append("%s is a CC BY-SA reference; do not bake those pictures into the app" % rel)
        elif rel.endswith("refs.py") and "CC BY|" in text:
            info.append("%s treats any string that starts with CC BY as free, so CC BY-SA gets through; do not bake those pictures" % rel)
    return info


def credits(rows):
    """Short enough to show, complete for CC BY because that licence requires each attribution."""
    lines = ["Project 992", "",
             "Map data. © OpenStreetMap contributors, ODbL 1.0. https://www.openstreetmap.org/copyright",
             "Overture buildings, ODbL. © OpenStreetMap contributors, Overture Maps Foundation, Microsoft, Google, Esri Community Maps contributors. https://docs.overturemaps.org/guides/buildings/",
             "Elevation and orthoimagery from the U.S. Geological Survey and NOAA, U.S. public domain. https://www.usgs.gov/",
             "",
             "CC0 textures and models. Poly Haven, https://polyhaven.com/license . ambientCG (Lennart Demes), https://docs.ambientcg.com/license/ . Credit is not required.",
             "",
             "CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Each line is the attribution cell:"]
    seen = set()
    for r in rows:
        if r["name"] in seen or "cc by" not in (r["licence"] or "").lower() and "cc-by" not in (r["licence"] or "").lower():
            continue
        if not (r["source"] or "").startswith("http"):
            continue
        seen.add(r["name"])
        lines.append(r["attribution"].strip() or ("%s by %s, %s" % (r["name"], r["author"], r["source"])))
    lines += ["",
              "Fonts, used as pixels; the font files are not shipped, so the OFL copyright block is not packed.",
              "Overpass, OFL-1.1, Delve Withrington, Dave Bailey, Thomas Jockin (Red Hat). https://github.com/RedHatOfficial/Overpass",
              "Google Fonts (https://github.com/google/fonts): Pacifico, Bebas Neue, DM Serif Display, Oswald, Dela Gothic One, Yuji Boku, Caveat Brush, Noto Sans JP, Limelight, Monoton, UnifrakturCook, Reem Kufi, Josefin Sans, Lobster (OFL-1.1); Yellowtail (Apache-2.0).",
              "",
              "Own work, Project 992: the car (its badge and the plate %s stay), original sound, generated plants, street kit, sign faces and invented shop lettering." % PLATE,
              "Engine: Godot, MIT, https://github.com/godotengine/godot/blob/master/LICENSE.txt . tools/license.gd writes the engine notices only. Ship this text beside that file.",
              "",
              "Not cleared by the allowed list. Do not treat these as CC0. Keep them only with the notice, or replace them:",
              "Copernicus WorldDEM-30, modified: produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.",
              "Copernicus WorldDEM-30 liability sentence: The organisations in charge of the Copernicus programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30.",
              "Sentinel, modified: Contains modified Copernicus Sentinel data [Year].",
              "swisstopo free geodata: source must be ©swisstopo or Federal Office of Topography swisstopo.",
              "NYC Open Data: City of New York. Accepted by the user on 25 December 2026."]
    return "\n".join(lines)


def online():
    """Re-read the live licence. A description that says CC0 is ignored when the licence field says something else."""
    import urllib.request
    cat = json.load(open(os.path.join(ROOT, "Runtime", "scans", "catalog.json")))["assets"]
    bad, note = [], [0, 0]

    def get(url):
        req = urllib.request.Request(url, headers={"User-Agent": "p992-check-assets"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode())

    from concurrent.futures import ThreadPoolExecutor, as_completed

    def one(a):
        src = a.get("source") or ""
        try:
            if "sketchfab.com" in src:
                uid = src.rsplit("-", 1)[-1]
                s = get("https://api.sketchfab.com/v3/models/" + uid)
                slug = (s.get("license") or {}).get("slug")
                want = "by" if "BY" in a.get("licence", "") else "cc0"
                who = (s.get("user") or {}).get("displayName") or ""
                if slug != want:
                    return "bad", "%s live licence slug %s, catalog says %s" % (a["id"], slug, a.get("licence"))
                if who and who != a.get("author"):
                    return "bad", "%s live author %r, catalog says %r" % (a["id"], who, a.get("author"))
                return "ok", ""
            if "polyhaven.com/a/" in src:
                slug = src.rstrip("/").rsplit("/", 1)[-1]
                s = get("https://api.polyhaven.com/info/" + slug)
                authors = s.get("authors") or {}
                live = set(authors) if isinstance(authors, dict) else {str(authors)}
                want = {x.strip() for x in (a.get("author") or "").split(",") if x.strip()}
                if want and want != live:
                    return "bad", "%s live authors %s, catalog says %s" % (a["id"], ", ".join(sorted(live)), a.get("author"))
                return "ok", ""
            if "gazebosim.org" in src or "/models/" in src and "GoogleResearch" in src:
                name = src.rstrip("/").rsplit("/", 1)[-1]
                s = get("https://fuel.gazebosim.org/1.0/GoogleResearch/models/" + name)
                if "Attribution 4.0" not in (s.get("license_name") or ""):
                    return "bad", "%s live licence %s" % (a["id"], s.get("license_name"))
                return "ok", ""
        except Exception as e:
            return "err", "%s page not opened (%s)" % (a["id"], type(e).__name__)
        return "skip", ""

    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(one, a) for a in cat]
        for fut in as_completed(futs):
            state, msg = fut.result()
            if state == "ok":
                note[0] += 1
            elif state == "bad":
                bad.append(msg)
            elif state == "err":
                note[1] += 1
    return bad, "online: %d model pages matched, %d could not be opened" % (note[0], note[1])


def main():
    parts = blocks()
    rows = [r for _, _, rs in parts for r in rs]
    row_bad, info = judge_rows(parts)
    bad = []
    for fn in (missing_files, catalog):
        b, i = fn(rows)
        bad += b
        info += i
    b, i = marks()
    bad += b
    info += i
    bad += row_bad
    info += sharealike()
    for hit in private():
        info.append("private: " + hit)
    if "--online" in sys.argv:
        b, line = online()
        bad += b
        info.append(line)
    print("rows: %d in %d tables" % (len(rows), len(parts)))
    for line in info:
        print("INFO", line)
    shown = bad[:40]
    for line in shown:
        print("BAD ", line)
    if len(bad) > 40:
        print("BAD ", "%d more" % (len(bad) - 40))
    print("check_assets:", "FAILED" if bad else "PASSED", "(%d)" % len(bad))
    if "--credits" in sys.argv:
        print()
        print(credits(rows))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
