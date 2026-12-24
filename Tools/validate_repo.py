"""Checks on what is in git: asset credits and licences, brand and character names, personal data, media and large files, plate text.

A line that must name a brand (for example a rule that forbids it) can carry the words `brand-ok` and is then skipped by `brands`.
"""
import ast
import os
import re
import subprocess

import validate as V

FREE = {"cc0", "cc0-1.0", "cc0 1.0", "ofl", "ofl-1.1", "sil ofl 1.1"}
OWN = {"original work", "project-owned", "original", "original synthesis"}
SELF = ("Tools/validate",)                       # these files hold the word lists themselves
# The car is the subject of the project: its own words are allowed in Vehicle/ and in documents, never on signs or other vehicles.
SUBJECT = ["porsche", "gt3 rs", "weissach", "carrera"]
BRANDS = """ferrari lamborghini mclaren bugatti koenigsegg pagani aston.martin bentley rolls.royce maserati mercedes bmw audi volkswagen
toyota honda nissan mazda subaru lexus tesla chevrolet corvette dodge fiat alfa.romeo volvo hyundai mitsubishi peugeot renault citroen
lancia cadillac lincoln.town yamaha ducati harley michelin pirelli goodyear bridgestone dunlop brembo coca.cola pepsi mcdonald
starbucks nike adidas sony samsung panasonic toshiba hitachi nikon amazon netflix microsoft facebook instagram tiktok
red.bull rolex gucci prada louis.vuitton uber fedex dhl 7.eleven familymart boeing airbus lufthansa hilton marriott
texaco exxon heineken budweiser marlboro visa.card mastercard ikea walmart""".split()
CASED = ["Ford", "Jaguar", "Lotus", "Mustang", "Mobil", "Suzuki", "Kawasaki", "Lawson", "Mini Cooper", "Land Rover", "Jeep", "Google", "Canon",
         "Emirates", "Chevron", "Shell Oil"]   # also ordinary words or places: only with this spelling, and never inside an address
CHARACTERS = """batman bruce.wayne gotham joker batmobile catwoman nightwing spider.?man peter.parker superman iron.man avengers marvel
dc.comics godzilla mothra king.kong akira blade.runner cyberpunk.2077 gundam evangelion pokemon pikachu super.mario zelda star.wars jedi
millennium.falcon delorean knight.rider fast.and.furious fast.&.furious initial.d need.for.speed gran.turismo forza james.bond
harry.potter hogwarts pandora na'vi smaug ghibli totoro transformers optimus.prime wonder.woman daredevil mad.max jurassic dragon.ball
naruto grand.theft.auto mirror's.edge disney pixar lightning.mcqueen tron.legacy wakanda hulk captain.america the.dark.knight
green.goblin doctor.strange ghost.rider judge.dredd robocop terminator""".split()
LETTER_FILE = re.compile(r"(?<![a-z])(signs?|gfx[a-z]*|lettering|labels?|billboards?|neon|banners?|livery|decals?|posters?)(?![a-z])", re.I)
LETTER_KEY = re.compile(r"(text|label|sign|caption|lettering|title|words|slogan|brand|name)s?$", re.I)


def _pattern(words, flags=re.I):
    return re.compile(r"(?<![A-Za-z])(" + "|".join(w.replace(".", r"[\s_-]?") for w in words) + r")(?![A-Za-z])", flags)


def credits(c, options):
    """Every third-party asset: author, source page, checksum, licence CC0 or OFL only. Own work is named as such."""
    records = []

    def walk(node, rel, name=""):
        if isinstance(node, dict):
            if any(k in node for k in ("licence", "license")):
                records.append((rel, str(node.get("asset") or node.get("id") or name), node))
            for k, v in node.items():
                walk(v, rel, str(k))
        elif isinstance(node, list):
            for v in node:
                walk(v, rel, name)

    sources = [p for p in V.tracked() if p.endswith(".json") and re.search(r"sources?\.json$", p)]
    for rel in sources:
        data = V.load(rel)
        if data is None:
            c.fail(rel, "is not readable JSON")
        walk(data, rel)
    third, no_sum = 0, {}
    for rel, name, r in records:
        licence = str(r.get("licence", r.get("license", ""))).strip().lower()
        where = f"{rel} {name}"
        if licence in OWN or licence.startswith("original"):
            if r.get("external") or not (r.get("author") or r.get("origin")):
                c.fail(where, "own work must name its author or origin and cannot be external")
            continue
        third += 1
        if licence not in FREE:
            c.fail(where, f"licence {r.get('licence', r.get('license'))!r}: only CC0 or OFL assets are allowed")
        if not r.get("author"):
            c.fail(where, "no author")
        if not (r.get("page") or r.get("url") or r.get("source")):
            c.fail(where, "no source page or address")
        if not (r.get("sha256") or r.get("md5") or r.get("checksum")):
            no_sum[rel] = no_sum.get(rel, 0) + 1
    for rel, n in sorted(no_sum.items()):
        c.fail(rel, f"{n} third-party assets have no checksum (author, licence, checksum and changes are asked for every asset)")
    credited = {name for _, name, _ in records} | {str(r.get("asset")) for _, _, r in records}
    shared = V.load("World/assets.json") or {}
    wanted = [(group, name) for group, items in shared.items() if isinstance(items, dict) for name in items]
    missing = [f"{g}/{n}" for g, n in wanted if n not in credited]
    if missing:
        c.fail("World/assets.json", f"{len(missing)} of {len(wanted)} shared assets have no credit record in any sources file: {', '.join(missing[:10])}")
    for rel in V.tracked():                       # fonts and other binary assets in git need a record too
        if rel.lower().endswith((".ttf", ".otf", ".woff", ".woff2")) and os.path.basename(rel) not in " ".join(str(r) for _, _, r in records):
            c.fail(rel, "font file in git without a credit record")
    hosts = {}
    for rel in V.text_files():
        if rel.startswith(SELF) or "/research/" in rel:
            continue
        for h in re.findall(r"https?://([A-Za-z0-9.-]+)", V.read(rel)):
            hosts.setdefault(h.lower(), rel)
    known = ("polyhaven.com", "polyhaven.org", "blender.org", "swift.org", "claude.ai", "anthropic.com", "json-schema.org", "apple.com",
             "creativecommons.org", "github.com", "w3.org", "example.com", "openfontlicense.org", "sil.org")
    for h, rel in sorted(hosts.items()):
        if not h.endswith(known):
            c.info(rel, f"names the address {h}: confirm nothing is downloaded from it, or that it is CC0 or OFL")
    audio = V.load("Audio/manifest.json") or {}
    if "original synthesis" not in str(audio.get("origin", "")).lower():
        c.fail("Audio/manifest.json", "does not state that all sound is original synthesis")
    places = {p.split("/")[1] for p in sources if p.startswith("Locations/")}
    import pack_common as pc
    for place in pc.LOCATIONS:
        if place not in places:
            c.open(f"Locations/{place}", "no sources.json: the place has no credit list yet")
    if not os.path.isfile(os.path.join(V.ROOT, "CREDITS.md")) and not os.path.isfile(os.path.join(V.ROOT, "Handoff", "CREDITS.md")):
        c.open("credits file", "no single merged credits file exists yet (coverage row STO09); the records are spread over "
               f"{len(sources)} sources files")
    c.info("summary", f"{len(records)} credit records in {len(sources)} files, {third} third-party")


def _strings(rel):
    """(line, text) of the strings in a file that can end up as visible lettering."""
    text = V.read(rel)
    out = []
    if rel.endswith(".json"):
        def walk(node, k=""):
            if isinstance(node, dict):
                for kk, v in node.items():
                    walk(v, kk)
            elif isinstance(node, list):
                for v in node:
                    walk(v, k)
            elif isinstance(node, str) and (LETTER_KEY.search(k) or LETTER_FILE.search(os.path.basename(rel))):
                out.append((0, node))
        walk(V.load(rel))
    elif rel.endswith(".py"):
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return out
        whole = bool(LETTER_FILE.search(os.path.basename(rel)))
        for n in ast.walk(tree):
            if isinstance(n, ast.Assign) and (whole or any(LETTER_KEY.search(ast.unparse(t).split(".")[-1].split("[")[0]) for t in n.targets)):
                out += [(s.lineno, s.value) for s in ast.walk(n.value) if isinstance(s, ast.Constant) and isinstance(s.value, str)]
    return out


def brands(c, options):
    """No brand names and no copied character or film names: in lettering data anywhere, and in any text of the repository."""
    other, cased, people, subject = _pattern(BRANDS), _pattern(CASED, 0), _pattern(CHARACTERS), _pattern(SUBJECT)
    lettering = 0
    for rel in V.text_files():
        if rel.startswith(SELF):
            continue
        if rel.endswith((".py", ".json")) and rel.split("/")[0] in ("Locations", "World", "Vehicle", "Effects", "Audio", "MacApp", "Sources"):
            for line, s in _strings(rel):
                lettering += 1
                hit = other.search(s) or cased.search(s) or people.search(s) or (None if rel.startswith("Vehicle/") else subject.search(s))
                if hit:
                    c.fail(f"{rel}:{line}" if line else rel, f"lettering or label data contains '{hit.group(0)}': {s[:60]!r}")
        notes = "/research/" in rel or rel.endswith(".md") or bool(re.search(r"sources?\.json$|fetch_assets\.py$", rel))
        for i, line in enumerate(V.read(rel).splitlines(), 1):
            if "brand-ok" in line:
                continue
            line = re.sub(r"https?://\S+", "", line)             # an address is a source, not lettering
            hit = people.search(line)
            if hit:
                c.fail(f"{rel}:{i}", f"character, film or game name '{hit.group(0)}': {line.strip()[:90]}")
            hit = other.search(line) or cased.search(line)
            if hit and notes:                                    # research notes, credits and documents may name what they measured
                c.info(f"{rel}:{i}", f"names '{hit.group(0)}' in notes or credits (not lettering): {line.strip()[:70]}")
            elif hit:
                c.fail(f"{rel}:{i}", f"brand name '{hit.group(0)}' in code or data: {line.strip()[:90]}")
    c.info("summary", f"{len(V.text_files())} text files and {lettering} lettering strings read; the car's own words are allowed only in "
           "Vehicle/ and in documents")


def _people():
    """Name and address parts of everyone who committed, read from git at run time so that none is written in this file."""
    out = subprocess.run(["git", "-C", V.ROOT, "log", "--all", "--format=%an%n%ae%n%cn%n%ce"], capture_output=True, text=True).stdout
    words, mails = set(), set()
    for line in set(out.splitlines()):
        if "@" in line:
            mails.add(line.strip().lower())
            line = line.replace("@", " ").replace(".", " ")
        for w in re.findall(r"[A-Za-z]{4,}", line):
            if w.lower() not in ("claude", "noreply", "anthropic", "github", "users", "actions", "user", "root", "mail", "gmail", "health",
                                 "code", "fable", "opus", "sonnet", "haiku", "project", "example", "local", "bot", "web", "flow"):
                words.add(w.lower())
    return words, mails


def personal(c, options):
    """No personal data in the files: names of the people who committed, mail addresses, private folders, keys."""
    words, mails = _people()
    words |= {w.strip().lower() for w in os.environ.get("P992_PRIVATE_WORDS", "").split(",") if len(w.strip()) >= 3}   # the owner's own list
    names = re.compile(r"(?<![A-Za-z])(" + "|".join(sorted(map(re.escape, words))) + r")(?![A-Za-z])", re.I) if words else None
    mail = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
    home = re.compile(r"(/Users/|/home/|C:\\Users\\)([A-Za-z0-9._-]+)")
    secret = re.compile(r"BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{20}|sk-[A-Za-z0-9_-]{20}|AKIA[0-9A-Z]{16}|xox[bap]-[A-Za-z0-9-]{10}")
    shown = lambda s: s[:1] + "*" * (len(s) - 1)
    for rel in V.text_files():
        for i, line in enumerate(V.read(rel).splitlines(), 1):
            for m in mail.finditer(line):
                if not m.group(0).lower().endswith(("@anthropic.com", "@example.com", "@users.noreply.github.com")) and "\\(" not in m.group(0):
                    c.fail(f"{rel}:{i}", f"mail address ({shown(m.group(0).split('@')[0])}@...)")
            for m in home.finditer(line):
                if m.group(2).lower() not in ("user", "you", "name", "me", "runner", "shared", "yourname", "username") and not m.group(2).startswith(("$", "<")):
                    c.fail(f"{rel}:{i}", f"private folder path {m.group(1)}{shown(m.group(2))}")
            if secret.search(line) and not rel.startswith(("Tools/checkpoint.sh",) + SELF):
                c.fail(f"{rel}:{i}", "looks like a key or token")
            if names and not rel.startswith(SELF):
                m = names.search(line)
                if m:
                    c.fail(f"{rel}:{i}", f"contains a name or address part of a person who committed ({shown(m.group(0))}): "
                           + names.sub(lambda x: shown(x.group(0)), line.strip())[:90])
    private = [m for m in mails if not m.endswith(("@anthropic.com", "noreply.github.com"))]
    if private:
        c.open("git history", f"{len(private)} personal mail address(es) are stored as commit author in this public repository; "
               "files cannot fix this, only rewriting history or accepting it can")
    c.info("summary", f"{len(V.text_files())} text files read; {len(words)} name parts taken from the git history")


def files(c, options):
    """No media, archives or large files in git, now or in its history. Review sheets are the only pictures allowed."""
    total = 0
    for rel in V.tracked():
        size = os.path.getsize(os.path.join(V.ROOT, rel))
        total += size
        ext = os.path.splitext(rel)[1].lower().lstrip(".")
        sheet = rel.startswith(("Handoff/renders/", "Shared/previews/")) and ext in ("jpg", "jpeg", "png")
        if ext in MEDIA and not sheet:
            c.fail(rel, f"media, archive or key file in git ({size // 1000} kB)")
        if sheet and size > 900_000:
            c.fail(rel, f"review sheet of {size // 1000} kB; the limit is 900 kB")
        if size > 5_000_000:
            c.fail(rel, f"{size / 1e6:.1f} MB; the limit for a file in git is 5 MB")
        if ext in ("py", "json", "md", "swift", "sh") and size > 1_500_000:
            c.info(rel, f"text file of {size / 1e6:.1f} MB: is it generated data that belongs in cache/?")
    objects = subprocess.run("git rev-list --objects --all | git cat-file --batch-check='%(objecttype) %(objectsize) %(rest)'",
                             shell=True, cwd=V.ROOT, capture_output=True, text=True).stdout
    seen = set()
    for line in objects.splitlines():
        kind, size, *name = line.split(" ", 2)
        name = name[0] if name else ""
        ext = os.path.splitext(name)[1].lower().lstrip(".")
        old_sheet = name.startswith(("Handoff/renders/", "Shared/previews/"))
        if kind == "blob" and name not in seen and (int(size) > 5_000_000 or (ext in MEDIA and not old_sheet)) and name not in V.tracked():
            seen.add(name)
            c.fail(f"history: {name}", f"{int(size) // 1000} kB media or large file is still in the git history although the file is gone")
    ignore = V.read(".gitignore")
    if not re.search(r"^/?cache/?$", ignore, re.M):
        c.fail(".gitignore", "cache/ is not ignored: rendered frames and downloads could be committed")
    c.info("summary", f"{len(V.tracked())} files, {total / 1e6:.1f} MB in the working tree of git")


MEDIA = set(V.MEDIA_EXT)


def plate(c, options):
    """One plate text everywhere: the author file, the generated outlines, the contract and every other mention."""
    author = V.read("Vehicle/details_gfx_author.py")
    m = re.search(r'^PLATE_TEXT\s*=\s*"([^"]+)"', author, re.M)
    if not m:
        c.fail("Vehicle/details_gfx_author.py", "PLATE_TEXT not found")
        return
    text = m.group(1)
    if not re.fullmatch(r"[A-Z]{2,3} \d{3,4}", text):
        c.info("Vehicle/details_gfx_author.py", f"plate text {text!r} has an unusual form")
    try:
        tree = ast.parse(V.read("Vehicle/details_gfxdata.py"))
        value = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and n.targets[0].id == "PLATE")
        glyphs = len(text.replace(" ", ""))
        if len(value) != glyphs:
            c.fail("Vehicle/details_gfxdata.py", f"PLATE holds {len(value)} outlines but {text!r} has {glyphs} characters: regenerate it")
    except (StopIteration, SyntaxError, ValueError, AttributeError) as e:
        c.fail("Vehicle/details_gfxdata.py", f"PLATE not readable: {e}")
    if text not in V.read("Shared/CONTRACT.md"):
        c.fail("Shared/CONTRACT.md", f"does not name the plate text {text}")
    like = re.compile(r"(?<![A-Za-z0-9#])[A-Z]{2,5}[ ·-]?\d{2,4}(?![A-Za-z0-9])")
    word = re.compile(r"(?<![A-Za-z0-9_])[A-Z]{4,8}(?![A-Za-z0-9_])")
    plain = set("""PLATE TEXT BLACK ORIGINAL NEVER WRONG CONFLICT BUILT DONE PARTIAL MISSING OPEN PASS FAIL READABLE NOTE ONLY MUST WHITE
    SILVER FRONT REAR BACK USER USAGE RULES CHANGE SIDE LEFT RIGHT JSON HDRI CYCLES METAL HEVC NONE TRUE FALSE TODO WAVE FINAL DRAFT""".split())
    for rel in V.text_files():
        if rel.startswith(SELF):
            continue
        for i, line in enumerate(V.read(rel).splitlines(), 1):
            for m in re.finditer(r"\bplate\b", line, re.I):
                near = line[max(0, m.start() - 70):m.end() + 70]
                if not re.search(r"text|letter|number|reads?\b|random|registration|replaces", near, re.I):
                    continue
                for found in set(like.findall(near)) | {w for w in word.findall(near) if w not in plain}:
                    if found != text and not found.startswith(("P992", "CC0", "RGB", "LED")):
                        c.fail(f"{rel}:{i}", f"another plate text beside {text}: '{found[:1]}{'*' * (len(found) - 1)}' (an old or second plate; "
                               "if it is a person's name it is also personal data in a public repository)")
                        break
                else:
                    continue
                break
    c.info("summary", f"plate text is {text}")


CHECKS = [("credits", "Asset credits and licences are complete, CC0 or OFL only", credits),
          ("brands", "No brand names or copied character names in text or lettering data", brands),
          ("personal", "No personal data in the repository", personal),
          ("files", "No media or large files in git", files),
          ("plate", "Plate text is the same everywhere", plate)]
