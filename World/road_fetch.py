"""Fetch two photographed road surfaces from ambientCG (CC0, no credit needed) and combine them. python3 World/road_fetch.py
Result: cache/ambientcg/road_detail.png (R, G = brightness of the two scans, B = relief; slow variation removed so that no tile shows).
Checksums are pinned in World/road_sources.json. Without the file the road falls back to procedural stones."""
import hashlib, io, json, os, sys, time, urllib.request, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT, SRC = os.path.join(ROOT, "cache", "ambientcg"), os.path.join(ROOT, "World", "road_sources.json")
SETS = {"Asphalt015": "2K-JPG", "Asphalt031": "2K-JPG"}
KEEP = ("Color", "Displacement")


def main(sets=SETS):
    known = json.load(open(SRC)) if os.path.exists(SRC) else {}
    os.makedirs(OUT, exist_ok=True)
    for a, res in sets.items():
        name = f"{a}_{res}"
        rec = known.get(name)
        if rec and all(os.path.exists(os.path.join(OUT, f)) for f in rec["files"]):
            continue
        url = f"https://ambientcg.com/get?file={name}.zip"
        data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "asset-fetch/1.0"}), timeout=180).read()
        sha = hashlib.sha256(data).hexdigest()
        if rec and rec["sha256"] != sha:
            sys.exit(f"{name}: checksum changed, not installed")
        z, files = zipfile.ZipFile(io.BytesIO(data)), []
        for i in z.namelist():
            b = os.path.basename(i)                         # flat names only: nothing in the archive can choose a folder
            if b.endswith(".jpg") and b.rsplit("_", 1)[-1][:-4] in KEEP:
                open(os.path.join(OUT, b), "wb").write(z.read(i))
                files.append(b)
        known[name] = dict(source=f"https://ambientcg.com/view?id={a}", licence="CC0-1.0", sha256=sha, bytes=len(data), files=sorted(files))
        json.dump(known, open(SRC, "w"), indent=1, sort_keys=True)
        print(name, len(data) // 1000, "kB")
        time.sleep(1)


def combine():
    import numpy as np
    from PIL import Image
    f = lambda a, k: np.asarray(Image.open(os.path.join(OUT, f"{a}_2K-JPG_{k}.jpg")).convert("L" if k == "Color" else "I"), np.float32)
    x = np.fft.fftfreq(2048)
    keep = 1 - np.exp(-(x[:, None] ** 2 + x[None] ** 2) / (2 * (5 / 2048) ** 2))      # nothing slower than a fifth of the tile
    flat = lambda q: np.real(np.fft.ifft2(np.fft.fft2(q) * keep))
    out = []
    for q in (f("Asphalt015", "Color"), f("Asphalt031", "Color"), f("Asphalt015", "Displacement")):
        q = flat(q)
        out.append(np.clip(.5 + q / q.std() * .13, 0, 1))
    Image.fromarray((np.stack(out, -1) * 255 + .5).astype("uint8")).save(os.path.join(OUT, "road_detail.png"))


if __name__ == "__main__":
    main()
    combine()
