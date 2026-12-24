"""Checks: every event named in Shared/EVENTS.md is either built (a data entry in the place plus a media slot in its pack manifest)
or stands in the not-built list of Handoff/FINAL-CHECKLIST.md; every manifest matches Shared/schema and the pipeline's own rules.

How an entry is found: an item in Locations/<slug>/events.json (any list of objects with an "id") or an `event` segment of a pack
manifest. The certain link is `"spec": "<key>"` in the entry, where the key is printed by `python3 Tools/validate_events.py`.
Without it the words are compared (two shared words, or one when the event has three or fewer), and the match is printed to be read.
"""
import json
import os
import re

import validate as V

EVENTS = "Shared/EVENTS.md"
LEDGER = "Handoff/FINAL-CHECKLIST.md"
BEGIN, END = "<!-- not-built:begin (written by Tools/validate.py --write-not-built) -->", "<!-- not-built:end -->"
STOP = set("""the and for with from that their they them this then than past over down into onto behind beyond between after before far off
one two three original giant huge distant own its his her are was were has have had out way few some all same later next other another
seen side beside along across around near close under above during while where when which whose not but few per via lit light lights""".split())


def slug(text, words=7):
    return "-".join(re.findall(r"[a-z0-9]+", text.lower())[:words])


def tokens(text):
    out = []
    for w in re.findall(r"[a-z]+", text.lower()):
        w = w[:-1] if w.endswith("s") and len(w) > 3 else w
        if len(w) >= 3 and w not in STOP and w not in out:
            out.append(w)
    return out


def clean(text):
    text = re.sub(r"\*\*|`", "", text)
    return re.sub(r"\s+", " ", re.sub(r"\([^)]*\)", "", text)).strip(" .")


def spec_items():
    """[(place, group, text)] from Shared/EVENTS.md. place is a slug or 'shared'."""
    import pack_common as pc
    items, section = [], ""

    def add(place, group, text):
        text = clean(text)
        if len(text) > 2 and (place, text) not in [(a, c) for a, _, c in items]:
            items.append((place, group, text))

    def split(cell, commas):
        cell = re.sub(r"\([^)]*\)", lambda m: m.group(0).replace(",", "\x00").replace(";", "\x01"), cell)
        parts = re.split(r"[;,]" if commas else r";", cell)
        return [p.replace("\x00", ",").replace("\x01", ";") for p in parts]

    for line in V.read(EVENTS).splitlines():
        if line.startswith("#"):
            section = line.strip("# ").split("(")[0].strip()
            continue
        cells = [x.strip() for x in line.strip().strip("|").split("|")] if line.startswith("|") else []
        if cells and (cells[0] in pc.LOCATIONS or cells[0].startswith("all ")):
            place = cells[0] if cells[0] in pc.LOCATIONS else "shared"
            for i, cell in enumerate(cells[1:]):
                group = ("common or uncommon", "rare or legendary")[i] if len(cells) == 3 else "second wave"
                if ": " in cell and place == "shared":          # "supercars ...: wedge, GT, roadster, hypercar"
                    head, cell = cell.split(": ", 1)
                    for part in split(cell, True):
                        add(place, group, "supercar: " + part if "supercar" in head else part)
                    continue
                for part in split(cell, commas=(len(cells) == 3 and i == 0)):
                    add(place, group, part)
            continue
        m = re.match(r"\*\*([^*]+):\*\*\s*(.+)", line)
        if m and "Second wave" in section:
            body = m.group(2)
            if m.group(1) == "Chains":
                body = body.split(": ", 1)[-1].split(". Stored")[0]
            for part in split(body, commas=";" not in body):
                add("shared", m.group(1).lower(), part)
            continue
        if line.startswith("- ") and section.startswith("Crashes"):
            body = line[2:]
            if body.startswith("Place-specific:"):
                for part in body.split(":", 1)[1].split(";"):
                    where = re.findall(r"\(([^)]*)\)", part)
                    for p in re.findall(r"[a-z-]+", where[-1] if where else ""):
                        if p in pc.LOCATIONS:
                            add(p, "crash", "crash: " + part)
            else:
                add("shared", "crash", "crash: " + body.split(".")[0].split(":")[0])
    return items


def key(place, text):
    return f"{place}:{slug(text)}"


def entries():
    """{slug: [(id, spec, words)]} from every place's events.json."""
    import pack_common as pc
    out = {}
    for place in pc.LOCATIONS:
        rows, data = [], V.load(f"Locations/{place}/events.json")
        for group, value in (data or {}).items() if isinstance(data, dict) else ():
            for e in value if isinstance(value, list) else ():
                if isinstance(e, dict) and isinstance(e.get("id"), str):
                    words = " ".join(str(e.get(k, "")) for k in ("id", "kind", "name", "label", "title", "description", "note", "what"))
                    rows.append((e["id"], e.get("spec"), tokens(words)))
        out[place] = rows
    return out


def manifests(options):
    """{path: manifest or None} for every manifest of schema 2 in git, beside a place, in cache/render or under --packs."""
    import pack_common as pc
    found = {}
    for rel in V.tracked():
        if rel.endswith(".json") and "manifest" in os.path.basename(rel) and '"schemaVersion"' in V.read(rel) and "/schema/" not in rel:
            found[rel] = V.load(rel)
    roots = [os.path.join(V.ROOT, "Locations", "{}", "manifest.json"), os.path.join(V.ROOT, "cache", "render", "{}", "pack", "manifest.json")]
    if options.get("packs"):
        roots.append(os.path.join(options["packs"], "{}", "manifest.json"))
    for pattern in roots:
        for place in pc.LOCATIONS:
            path = pattern.format(place)
            if os.path.isfile(path):
                try:
                    with open(path, encoding="utf-8") as f:
                        found[os.path.relpath(path, V.ROOT)] = json.load(f)
                except ValueError:
                    found[os.path.relpath(path, V.ROOT)] = None
    return found


def slots(options):
    """{slug: [(segment id, spec, words)]}: `event` segments with a media entry."""
    out = {}
    for path, m in manifests(options).items():
        if "/Fixtures/" in path or not isinstance(m, dict):
            continue
        for s in m.get("segments") or []:
            if isinstance(s, dict) and s.get("kind") == "event" and isinstance(s.get("media"), dict):
                e = s.get("event") or {}
                out.setdefault(m.get("locationID"), []).append(
                    (s.get("id"), e.get("spec"), tokens(f"{s.get('id')} {' '.join(map(str, e.get('tags') or []))}")))
    return out


def match(place, text, rows):
    want, k = tokens(text.replace("crash:", "").replace("supercar:", "")), key(place, text)
    best = None
    for ident, spec, words in rows:
        if spec == k:
            return ident
        hits = sum(1 for w in want if w in words)
        if hits >= 2 or (hits == 1 and len(want) <= 3):
            if best is None or hits > best[0]:
                best = (hits, ident)
    return best[1] if best else None


def ledger_rows():
    text = V.read(LEDGER)
    if BEGIN not in text or END not in text:
        return None
    rows = []
    for line in text.split(BEGIN, 1)[1].split(END, 1)[0].splitlines():
        cells = [x.strip() for x in line.lstrip("- ").split("|")]
        if line.startswith("- ") and len(cells) >= 2:
            rows.append((cells[0], cells[1]))
    return rows


def state(options):
    """[(place, group, text, entry id or None, slot id or None)]"""
    ent, slot = entries(), slots(options)
    everything = [r for rows in ent.values() for r in rows]
    every_slot = [r for rows in slot.values() for r in rows]
    return [(place, group, text, match(place, text, ent.get(place, []) if place != "shared" else everything),
             match(place, text, slot.get(place, []) if place != "shared" else every_slot)) for place, group, text in spec_items()]


def write_ledger(options):
    rows = [f"- {place} | {text} | {'data entry `' + e + '`, no media slot' if e else 'no entry'}"
            for place, group, text, e, s in state(options) if not (e and s)]
    path = os.path.join(V.ROOT, LEDGER)
    text = V.read(LEDGER)
    if BEGIN not in text or END not in text:
        raise SystemExit(f"{LEDGER} has no marked block to rewrite")
    head, rest = text.split(BEGIN, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(head + BEGIN + "\n" + "\n".join(rows) + "\n" + END + rest.split(END, 1)[1])
    V._cache.pop(("text", LEDGER), None)
    return len(rows)


def events(c, options):
    """Every event of Shared/EVENTS.md: built, or listed as not built."""
    if options.get("write_not_built"):
        c.info(LEDGER, f"not-built list rewritten with {write_ledger(options)} events")
    listed = ledger_rows()
    if listed is None:
        c.fail(LEDGER, "the not-built list is missing (markers not found)")
        listed = []
    rows = state(options)
    known, built, per_place = {(p, t) for p, _, t, _, _ in rows}, 0, {}
    for place, group, text, e, s in rows:
        per_place.setdefault(place, [0, 0, 0])[0] += 1
        if e and s:
            built += 1
            per_place[place][1] += 1
            if (place, text) in listed:
                c.info(key(place, text), f"is built ({e}, slot {s}) but still on the not-built list")
        elif (place, text) in listed:
            per_place[place][2] += bool(e)
        else:
            c.fail(key(place, text), "is neither built nor on the not-built list" + (f" (data entry {e}, no media slot)" if e else ""))
    for place, text in listed:
        if (place, text) not in known:
            c.fail(LEDGER, f"lists '{place} | {text}', which Shared/EVENTS.md no longer names")
    for place, (n, b, e) in per_place.items():
        if n - b:
            c.open(place, f"{n - b} of {n} events not built ({e} of them have a data entry but no rendered clip)")
    used = {e for _, _, _, e, _ in rows if e}
    for place, items in entries().items():
        extra = [i for i, _, _ in items if i not in used]
        if extra:
            c.info(f"Locations/{place}/events.json", f"{len(extra)} entries match no event in {EVENTS}: {', '.join(extra[:8])}")
    for place, (n, b, e) in per_place.items():
        if place != "shared" and n < 6:
            c.info(place, f"only {n} events are named in {EVENTS}; the target is 6 to 8")
    guide = r"common 60\s?%, uncommon 28\s?%, rare 10\s?%, legendary 2\s?%"
    for doc in (EVENTS, "Sources/P992Core/API.md"):
        if not re.search(guide, V.read(doc)):
            c.fail(doc, "the rarity guide (60, 28, 10, 2 per cent) is not stated the same way")
    c.info("summary", f"{len(rows)} events named, {built} built, {len(rows) - built} not built")


def schema(c, options):
    """Manifests against Shared/schema/manifest.schema.json and Tools/pack_common.validate_manifest."""
    import pack_common as pc
    try:
        import jsonschema
    except ImportError:
        jsonschema = None
        c.info("jsonschema", "this Python has no jsonschema module: only the pipeline's own rules were applied")
    validators = {}
    for name in ("manifest", "sound-track"):
        rel = f"Shared/schema/{name}.schema.json"
        s = V.load(rel)
        if s is None:
            c.fail(rel, "missing or not JSON")
        elif jsonschema:
            try:
                jsonschema.Draft202012Validator.check_schema(s)
                validators[name] = jsonschema.Draft202012Validator(s)
            except jsonschema.SchemaError as e:
                c.fail(rel, f"the schema itself is wrong: {e.message[:120]}")
    s = V.load("Shared/schema/manifest.schema.json") or {}
    text = json.dumps(s)
    for label, values in (("kind", pc.KINDS), ("rarity", pc.RARITIES), ("occasion", pc.OCCASIONS), ("codec", sorted(pc.CODECS)),
                          ("side file", pc.SIDE_FILES)):
        missing = [v for v in values if f'"{v}"' not in text]
        if missing:
            c.fail("Shared/schema/manifest.schema.json", f"{label} words of the pipeline missing from the schema: {missing}")
    found = manifests(options)
    for path, m in sorted(found.items()):
        if m is None:
            c.fail(path, "is not readable JSON")
            continue
        own = pc.validate_manifest(m)
        by_schema = sorted(validators["manifest"].iter_errors(m), key=lambda e: list(e.absolute_path)) if "manifest" in validators else []
        if "manifest" in validators and bool(own) != bool(by_schema):
            c.fail(path, "the schema and Tools/pack_common.py disagree about this manifest; one of them is wrong")
        if "/Fixtures/" in path:           # a test fixture may be wrong on purpose; say what was found and let the test decide
            c.info(path, f"test fixture: {len(own)} pipeline and {len(by_schema)} schema problems"
                   + (f", first: {own[0][0]}: {own[0][1]}" if own else ""))
            continue
        for field, problem in own[:6]:
            c.fail(path, f"pipeline rule: {field}: {problem}")
        for e in by_schema[:6]:
            c.fail(path, f"schema: {'/'.join(map(str, e.absolute_path)) or 'top'}: {e.message[:140]}")
        folder = os.path.dirname(os.path.join(V.ROOT, path))
        for seg in m.get("segments") or [] if isinstance(m, dict) else []:
            track = ((seg.get("layers") or {}).get("motionTrack") or {}) if isinstance(seg, dict) else {}
            if track.get("status") == "available" and "sound-track" in validators:
                try:
                    with open(os.path.join(folder, track["path"]), encoding="utf-8") as f:
                        for e in list(validators["sound-track"].iter_errors(json.load(f)))[:3]:
                            c.fail(f"{path} {seg.get('id')}", f"sound track: {e.message[:120]}")
                except (OSError, ValueError, KeyError) as e:
                    c.fail(f"{path} {seg.get('id')}", f"sound track not readable: {e}")
    have = {m.get("locationID") for p, m in found.items() if isinstance(m, dict) and "/Fixtures/" not in p}
    for place in pc.LOCATIONS:
        if place not in have:
            c.open(place, "no pack manifest yet (nothing rendered or generated for this place)")
    c.info("summary", f"{len(found)} manifests checked: {', '.join(sorted(found)) or 'none'}")


CHECKS = [("events", "Every event in Shared/EVENTS.md is built or listed as not built", events),
          ("schema", "Manifests match the schema and the pipeline rules", schema)]

if __name__ == "__main__":
    for place, group, text, e, s in state({}):
        print(f"{key(place, text):62} {group:20} entry={e or '-'} slot={s or '-'}")
