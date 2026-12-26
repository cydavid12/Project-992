"""Every file the app ships, or that a build copies in, needs source, author, licence and a link.

python3 Runtime/tech/check_assets.py [--write] [--credits] [--online]
--write makes Runtime/app/CREDITS.txt again from the table (the app carries it, the package shows it beside the app).
--credits prints that text. --online re-opens model pages (slow).
Rows are read and written by assets.py. validate.py runs this check, so a build with a fault here stops.
Allowed: CC0, CC BY with the attribution text, public domain, ODbL for map data,
permissive code and font licences (MIT, BSD, Apache, OFL), own work, and the free map licences of
Copernicus, swisstopo and Japan (PDL), each only with its full notice in the attribution cell.
Not allowed: non-commercial, no-derivatives, share-alike, unknown, editorial, game rips.
"""
import csv, json, os, re, subprocess, sys
from collections import defaultdict
sys.path.append(os.path.dirname(os.path.abspath(__file__))); import assets

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.abspath(__file__)
CREDITS = os.path.join(ROOT, "Runtime", "app", "CREDITS.txt")
MEDIA = {".png", ".jpg", ".jpeg", ".webp", ".glb", ".gltf", ".bin", ".ogg", ".wav", ".ttf", ".otf"}
PLACERS = ("Runtime/streets/scans_use.json", "Runtime/facades/places/", "Runtime/facades/fx/")  # the parts that name scans; packers take only what these name
IDLE = "no build step uses it yet"
SKIP_DIR = {".git", "cache", "__pycache__", ".venv", "node_modules"}
# These files hold the word lists, or they are the note this check writes.
SKIP_TEXT = ("Runtime/tech/check_assets.py", "Runtime/tech/LICENCES.md", "Tools/validate_repo.py")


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
                         "author": d.get("creator") or d.get("author") or "", "licence": d.get("licence", ""), "changes": d.get("changes", ""),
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
    if re.search(r"\b(mit|bsd|apache|ofl|sil open font)\b", low):
        if not author or author.lower().startswith("see "):
            return "bad", "permissive licence still needs the author, not a file pointer"
        return "ok", "permissive"
    if "copernicus dem" in low:  # free to adapt, but both sentences of the licence have to travel with the data
        need = ("produced using Copernicus WorldDEM-30 © DLR e.V.", "© Airbus Defence and Space GmbH", "provided under COPERNICUS by the European Union and ESA; all rights reserved", "do not incur any liability")
        gone = [n for n in need if n not in attr]
        return ("bad", "Copernicus DEM needs its whole notice; missing: " + "; ".join(gone)) if gone else ("ok", "notice")
    if "copernicus sentinel" in low:
        return ("ok", "notice") if re.search(r"Contains modified Copernicus Sentinel data 20\d\d", attr) else ("bad", "Sentinel needs 'Contains modified Copernicus Sentinel data [Year]'")
    if "swisstopo" in low:
        return ("ok", "notice") if "©swisstopo" in attr else ("bad", "swisstopo needs the source ©swisstopo")
    if low.startswith("no licence stated; facts only"):
        return "info", "facts from a public catalogue; the page names no licence, the source is credited"
    if not low:
        return "bad", "licence cell is empty"
    return "bad", "licence is not in the allowed set"


def link_ok(row, how):
    src = (row["source"] or "").strip()
    if how == "own":
        return bool(src) and ("/" in src or src.endswith(".py"))
    return src.startswith("http://") or src.startswith("https://")


def own_files(row):
    """The paths an own-work row names must exist, else the row proves nothing."""
    return [p for p in re.findall(r"[A-Za-z][\w./-]*/[\w./-]*", row["source"]) if not os.path.exists(os.path.join(ROOT, p))]


def judge_rows(parts):
    bad, info = [], []
    if len(parts) != 1:
        bad.append("ASSETS.csv has %d tables (headers at %s); one schema is required. Do not delete rows." % (len(parts), ", ".join(str(s) for s, _, _ in parts)))
    dup_lines, shifted = [], []
    faults = defaultdict(list)
    for start, header, rows in parts:
        keys = [(r["name"], r["track"]) for r in rows]
        for n in {x for x in keys if keys.count(x) > 1}:
            dup_lines.append("%s (track %s)" % n)
        if parts[0][0] != 1 or ",".join(header) != ",".join(assets.HEAD):
            bad.append("ASSETS.csv: the header at line %d is not the one of assets.py" % start)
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
            elif why == "own" and own_files(r):
                faults[(r["name"], "own work, but the file it names is not there: " + ", ".join(own_files(r)))].append(r["line"])
            elif why == "permissive" and "as stated" in r["licence"].lower():
                info.append("ASSETS.csv:%d %s: licence says %r; the package text was not opened, and the tools are not shipped" % (r["line"], r["name"][:40], r["licence"]))
    if shifted:
        bad.append("ASSETS.csv: %d aerial names are stored in the scans column order (first at line %d, and the same rows again later). The licence cell is a credit sentence and the source is not a link, so Sentinel, USGS, swisstopo and GSI do not count until those rows are rewritten." % (len({r["name"] for r in shifted}), min(r["line"] for r in shifted)))
    if dup_lines:
        bad.append("same name twice in one track: " + "; ".join(dup_lines[:6]))
    same = defaultdict(list)
    for _, _, rows in parts:
        for r in rows:
            same[r["name"]].append(r)
    for n, rs in same.items():  # two tracks may use one free texture; then it has to be the same texture
        if len({(r["source"], r["licence"], r["author"]) for r in rs}) > 1:
            bad.append("ASSETS.csv: %s has rows that disagree about source, author or licence" % n)
    for (name, why), lines in faults.items():
        bad.append("ASSETS.csv:%s %s: %s" % (",".join(map(str, lines[:4])), name[:70], why))
    return bad, info


def tracked():
    """What git keeps plus what is new and not ignored: the installed copies of other parts in Runtime/app are ignored files and are judged at their origin."""
    r = subprocess.run(["git", "-C", ROOT, "ls-files", "-co", "--exclude-standard", "-z"], capture_output=True, text=True)
    return sorted({p for p in r.stdout.split("\0") if p and os.path.isfile(os.path.join(ROOT, p))})


def missing_files(rows):
    """A row covers a file only when it names that file or its folder. The OSM row does not cover a generated texture."""
    bad, info = [], []
    blob = "\n".join("%s %s" % (r["name"], r["source"]) for r in rows)
    # A row that covers a folder says how many files it speaks for, so a file added later is noticed.
    folder = {m.group(2).rstrip("/"): int(m.group(1)) for r in rows for m in [re.search(r"(\d+) (?:files|pictures) \((Runtime/[\w/]+)\)", r["name"])] if m}
    media = [p for p in tracked() if p.startswith("Runtime/") and os.path.splitext(p)[1].lower() in MEDIA and "/." not in p]
    for d, n in folder.items():
        have = [p for p in media if os.path.dirname(p) == d]
        if len(have) != n:
            bad.append("%s: the row speaks for %d files, there are %d" % (d, n, len(have)))
    for p in media:
        if os.path.dirname(p) in folder or p in blob or (os.path.dirname(p) + " ") in blob.replace(")", " "):
            continue
        bad.append("%s: media file with no row" % p)
    waiting = [r["name"] for r in rows if IDLE in r["changes"]]
    if waiting:
        users = [p for p in tracked() if p.endswith((".py", ".gd", ".sh")) and not p.startswith(("Runtime/recon/", "Runtime/tech/")) and "cache/aerial" in open(os.path.join(ROOT, p), encoding="utf-8", errors="ignore").read()]
        if users:
            bad.append("the aerial rows say no step uses them, but %s does: correct the rows, then --write" % ", ".join(users[:3]))
        info.append("%d aerial pictures are fetched but not used by any step, so they are not in the credits" % len(waiting))
    n = len([p for p in media if p.startswith("Runtime/app/")])
    info.append("media files in Runtime that git keeps: %d, in Runtime/app: %d" % (len(media), n))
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
    rev, notes = {}, {}
    rp = os.path.join(ROOT, "Runtime", "scans", "review.tsv")
    if os.path.isfile(rp):
        for line in open(rp):
            if line.startswith("#") or not line.strip():
                continue
            p = line.rstrip("\n").split("\t")
            rev[p[0]] = p[1] if len(p) > 1 else ""
            notes[p[0]] = p[2] if len(p) > 2 else ""
        refused = [i for i, s in rev.items() if s.strip().lower() == "no" and i in ids]
        if refused:
            bad.append("review said no, but still in the catalog: " + ", ".join(refused))
    picks = os.path.join(ROOT, "Runtime", "scans", "picks.tsv")
    held, hold = [], sorted(i for i, s in notes.items() if s.startswith("licence hold"))
    info.append("%d scans on licence hold: %s" % (len(hold), ", ".join(hold)))
    if os.path.isfile(picks):
        for line in open(picks):
            if line.startswith("#") or not line.strip():
                continue
            p = line.split("\t")
            if p[0] in ids:
                continue
            held.append(p[0])
    if held:
        for p in tracked():  # a scan that is held or was refused must not be named by any part that places scans
            if p.startswith(PLACERS):
                text = open(os.path.join(ROOT, p), encoding="utf-8", errors="ignore").read()
                used = [i for i in held if "_" in i and re.search(r"""["']%s["']""" % re.escape(i), text)]
                if used:
                    bad.append("%s places scans that are held or refused: %s" % (p, ", ".join(used)))
        info.append("%d picks are not in the catalog (do not fetch until each source page is checked; first: %s)" % (len(held), ", ".join(held[:6])))
    return bad, info


# Product names that ride along on an otherwise free scan. Ordinary words (shell, apple) are not in this list.
PRODUCTS = [(re.compile(p), label) for p, label in (
    (r"Hefty", "Hefty waste basket"), (r"Ecoforms", "Ecoforms plant pot"), (r"Room_Essentials|Room Essentials", "Room Essentials mug"),
    (r"Cole_Hardware|Cole Hardware", "Cole Hardware bowl"), (r"Down_To_Earth|Down To Earth", "Down To Earth pot"),
    (r"Provence_Bath|Provence Bath", "Provence towel"), (r"\bDerbi\b", "Derbi moped"), (r"\bVespa\b", "Vespa scooter"),
    (r"Threshold_", "Threshold house brand"), (r"Target_Basket", "Target basket"))]
HOTEL = re.compile(r"\b(Hilton|Marriott|Fontainebleau|Delano|Setai|Faena|Biltmore|Waldorf|Carlyle|Kaseya|Atlantis The Palm|Burj Al Arab|Grimsel Hospiz|One Thousand Museum|CocoWalk)\b")
# Real houses on or near the route. Compared with whole sign texts, because most are ordinary words too.
HOUSE = re.compile(r"(THE |HOTEL )?(ROYAL PALM|TIDES|NATIONAL|RALEIGH|SAGAMORE|SHELBORNE|CADILLAC|CARDOZO|CARLYLE|CAVALIER|LESLIE|BREAKWATER|COLONY|AVALON|BEACON|CLEVELANDER|PARK CENTRAL|ESSEX HOUSE|IMPERIAL|MAJESTIC|EDISON|ADRIAN|CRESCENT|MCALPIN|NETHERLAND|WINTER HAVEN|BETSY|CONGRESS|VICTOR|MARLIN|WEBSTER|TIFFANY|FRANKLIN|KENT|NASH|WHITELAW|CHESTERFIELD|TROPICS|SURFCOMBER|MARSEILLES|CLAREMONT|CATALINA|RIVIERA|ALBION|PLYMOUTH|SEACREST|CARILLON|DEAUVILLE|CASABLANCA|SAXONY|SEVILLE|SHORE CLUB|VERSAILLES|SEA GULL|VAGABOND|SHALIMAR|SINBAD|NEW YORKER|DELANO|SETAI|FAENA|LOEWS|EDEN ROC)( HOTEL)?")
BRAND = re.compile(r"\b(coca.?cola|pepsi|starbucks|mcdonald|burger king|subway|7.?eleven|walgreens|cvs|publix|bacardi|corona|heineken|budweiser|nike|adidas|puma|gucci|prada|chanel|versace|rolex|apple store|samsung|sony|netflix|red bull|shell oil|chevron gas|exxon|texaco|mobil|uber|lyft|fedex|ups store|dhl|ferrari|lamborghini|bentley motors|mercedes|bmw|audi|toyota|honda|tesla|chevrolet|cadillac motor|nobu|joe'?s stone crab|news cafe|walmart|costco|home depot|best buy)\b", re.I)
SIGNS = ("Runtime/worldgen/wg_textures.py", "Runtime/worldgen/bake_shops.py", "Runtime/facades/places/miami.py", "Runtime/facades/places/deco.py", "Runtime/facades/places/mimo.py", "Runtime/facades/fx/street.py", "Runtime/facades/murals.py",
         "Runtime/venue/stores.py", "Runtime/venue/shops.py", "Runtime/venue/front_data.py", "Runtime/venue/front_art.py", "Runtime/venue/landmarks.py", "Runtime/streets/signs.py", "Runtime/cast/export/actors.py", "Runtime/vehicle/export/vehicles.py", "Runtime/vehicle/export/atlas.py", "World/stores_tex.py")
CHAR = re.compile(r"(?<![A-Za-z])(batman|spider-?man|superman|mickey|pikachu|pokemon|super mario|hello kitty|spongebob|harry potter|star wars|ghibli|totoro)(?![A-Za-z])", re.I)


def label_names(d):
    """Names in a path file: landmarks as [lat, lon, name] or {"name": ...}, branches and titles."""
    out = []
    for k, v in d.items() if isinstance(d, dict) else []:
        if k in ("title", "direction") and isinstance(v, str):
            out.append(v)
        elif k in ("landmarks", "branches", "stretches") and isinstance(v, list):
            out += [x[2] if isinstance(x, list) and len(x) > 2 else x.get("name", "") if isinstance(x, dict) else "" for x in v]
        elif isinstance(v, dict):
            out += label_names(v)
    return [str(x) for x in out]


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
    for d in ("Runtime/director/paths", "Runtime/app/director/paths"):
        for f in sorted(os.listdir(os.path.join(ROOT, d))) if os.path.isdir(os.path.join(ROOT, d)) else []:
            got = sorted({n for n in label_names(json.load(open(os.path.join(ROOT, d, f), encoding="utf-8"))) if HOTEL.search(n)})
            if got:
                bad.append("%s/%s uses a hotel or sponsor name as a label: %s" % (d, f, ", ".join(got)))
    for rel in SIGNS:
        p = os.path.join(ROOT, rel)
        if not os.path.isfile(p):
            continue
        for i, line in enumerate(open(p, encoding="utf-8", errors="ignore"), 1):
            for w in re.findall(r"""["']([^"'\\]{3,60})["']""", line):
                if BRAND.search(w) or w.isupper() and any(HOUSE.fullmatch(x.strip()) for x in [w]):
                    bad.append("%s:%d a real name on a sign: %s" % (rel, i, w))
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
        info.append("no batman, mario, pokemon or similar names in text (the 34 wall paintings were looked at by eye on 25 December 2026)")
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
        elif rel.endswith("refs.py") and "CC BY|" in text.replace("CC BY(?!-)", ""):
            info.append("%s treats any string that starts with CC BY as free, so CC BY-SA gets through; do not bake those pictures" % rel)
    return info


ELSEWHERE = re.compile(r"new-york|NewYork|NYC|_NY_|NY_CMPG|tokyo|dubai|amalfi|norway|iceland|swiss|large_sandstone_blocks_01", re.I)


MIT = """Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:
The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE."""


def credits(rows):
    """Short enough to show, complete for CC BY because that licence requires each attribution. Made from the table only."""
    rows = [r for r in rows if IDLE not in r["changes"]]
    def cell(r): return (r["attribution"] or "").strip()
    def by(track=None, how=None, miami=True): return [r for r in rows if (track is None or r["track"] in track) and (how is None or kind(r)[1] == how) and bool(ELSEWHERE.search(r["name"])) != miami]
    def once(seq): return list(dict.fromkeys(seq))
    maps = ("worldgen", "director", "ocean", "recon", "place-new-york", "places-land")
    odbl, free, notice = by(maps, "odbl"), [r for r in by(maps, "free") if "public domain" in r["licence"].lower()], by(None, "notice")
    lines = ["Project 992: credits", "", "Private wallpaper, not for sale. The parts below belong to their makers and are used under the licences named.",
             "The engine and its libraries: LICENCES.txt beside the app.", "", "MAP DATA"]
    lines += once("%s, %s. %s" % (cell(r).replace(" (ODbL 1.0)", ""), "Open Database License (ODbL) 1.0", r["source"]) for r in odbl)
    lines += ["Streets, buildings and towers were made from this data. ODbL: https://opendatacommons.org/licenses/odbl/1-0/"]
    lines += ["US public domain: " + "; ".join(once(cell(r).rstrip(".") for r in free)) + "."]
    lines += once(cell(r).rstrip(".") + "." for r in notice)
    lines += ["", "WEATHER AND STARS"] + once(cell(r).rstrip(".") + "." for r in rows if r["track"] in ("director", "light") and kind(r)[0] != "bad" and kind(r)[1] in ("by",) or r["name"].startswith("Yale"))
    lines += ["", "3-D SCANS AND SURFACES UNDER CC BY 4.0", "Licence: https://creativecommons.org/licenses/by/4.0/ . Every model was simplified, rescaled and re-textured. The app uses these or some of these:"]
    lines += once(re.sub(r"\s+", " ", re.sub(r", licensed under CC BY 4\.0 \(\S+\); simplified, rescaled and re-textured$", "", cell(r))) for r in sorted(by(("scans", "vehicle"), "by"), key=lambda r: cell(r).lower().lstrip('"([')))
    cc0 = sorted({a.strip() for r in rows if kind(r)[1] == "free" and "cc0" in r["licence"].lower() for a in r["author"].split(",") if a.strip()})
    lines += ["", "TEXTURES AND MODELS UNDER CC0 (no credit required, given with thanks)", "Poly Haven https://polyhaven.com , ambientCG https://ambientcg.com and others: " + ", ".join(cc0) + "."]
    mit = [r for r in rows if r["track"] == "cast" and r["licence"] == "MIT"]
    if mit: lines += ["", "PEOPLE AND DOGS UNDER THE MIT LICENCE"] + ["%s. %s" % (cell(r).rstrip("."), r["source"]) for r in mit] + [MIT]
    lines += ["", "LETTERING (letters drawn into pictures; no font file is in the app)"] + ["%s: %s. %s. %s" % (r["name"].split(" (")[0], r["author"].rstrip("."), r["licence"], cell(r)) for r in rows if r["track"] in ("fonts", "streets") and kind(r)[1] == "permissive"]
    lines += ["", "OWN WORK, PROJECT 992", "; ".join(once(r["name"].split(" (")[0].split(",")[0] for r in rows if kind(r)[1] == "own" and r["track"] != "nature")) + "; plants (leaves and bark from the CC0 surfaces above). Shop, hotel and brand names on signs are invented."]
    lines += ["", "ONLY IN BUILDS WITH OTHER PLACES"] + once("%s (%s)" % (cell(r).rstrip("."), r["licence"].split(" (")[0]) for r in by(maps, None, False) if "cc0" not in r["licence"].lower()) + ["Terrain Tiles outside the United States: see https://github.com/tilezen/joerd/blob/master/docs/attribution.md", ""]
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
    if len(parts) == 1:
        text = credits(rows)
        if "--write" in sys.argv:
            open(CREDITS, "w", encoding="utf-8").write(text)
        if not os.path.isfile(CREDITS) or open(CREDITS, encoding="utf-8").read() != text:
            bad.append("Runtime/app/CREDITS.txt is missing or older than the table: python3 Runtime/tech/check_assets.py --write")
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
