"""The one reader and writer of Runtime/ASSETS.csv: one table, one header. Every part that writes rows goes through put().
A row is known by its name and its track. The same free texture may be used by two tracks, but then source and licence must agree (check_assets.py)."""
import csv, os, re
P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ASSETS.csv")
HEAD = ["asset", "source", "creator", "licence", "attribution", "changes", "texture_size", "triangles", "lods", "size_mb", "track"]
ALIAS = {"id": "asset", "author": "creator", "texture size": "texture_size", "texture_px": "texture_size", "LODs": "lods", "size": "size_mb", "mb": "size_mb"}


def row(d):
    r = {ALIAS.get(k, k): "" if v is None else str(v).strip() for k, v in d.items()}; m = re.fullmatch(r"([\d.]+) MB", r.get("size_mb", ""))
    if set(r) - set(HEAD): raise ValueError(f"columns the table does not have: {sorted(set(r) - set(HEAD))}")
    if not r.get("asset") or not r.get("track"): raise ValueError(f"a row needs a name and a track: {d}")
    return {k: (m.group(1) if m and k == "size_mb" else r.get(k, "")) for k in HEAD}


def read(path=P):
    if not os.path.exists(path): return []
    with open(path, newline="", encoding="utf-8") as f:
        t = csv.DictReader(f)
        if t.fieldnames != HEAD: raise ValueError(f"{path}: the header must be {','.join(HEAD)}")
        return list(t)


def put(track, rows, path=P):
    """Replace this track's rows, keep all others. Written beside the file first, so a crash cannot leave half a table."""
    new = [row({**r, "track": track}) for r in rows]; names = [r["asset"] for r in new]; twice = {n for n in names if names.count(n) > 1}
    if twice: raise ValueError(f"track {track}: the same name twice: {sorted(twice)[:5]}")
    old = read(path); at = next((i for i, r in enumerate(old) if r["track"] == track), len(old)); keep = [r for r in old if r["track"] != track]
    k = sum(r["track"] != track for r in old[:at]); out = keep[:k] + new + keep[k:]
    with open(path + ".new", "w", newline="", encoding="utf-8") as f: w = csv.DictWriter(f, HEAD, lineterminator="\n"); w.writeheader(); w.writerows(out)
    os.replace(path + ".new", path); return len(keep), len(new)
