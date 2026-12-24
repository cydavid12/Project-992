"""High-resolution copies of the shared CC0 Poly Haven skies, for cloud detail that survives a 2560 px frame.

python3 World/sky_fetch.py [--res 8k]      -> cache/polyhaven/hdris_hi/ID.hdr, md5 checked, credits in World/sky_sources.json
Without them sky_dome falls back to the shared 2k files (soft clouds)."""
import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "Tools"))
# every place needs all of these, whatever World/assets.json lists for it; the clear sky of all places is the first
IDS = ["qwantani_sunset_puresky", "approaching_storm", "belfast_sunset_puresky", "kloofendal_overcast_puresky", "rogland_clear_night", "snow_field_2_puresky"]
OUT = os.path.join(HERE, "..", "cache", "polyhaven", "hdris_hi")


def main():
    from fetch_polyhaven import HOSTS, get
    ap = argparse.ArgumentParser(); ap.add_argument("--res", default="8k"); res = ap.parse_args().res
    os.makedirs(OUT, exist_ok=True)
    src = os.path.join(HERE, "sky_sources.json")
    rows = json.load(open(src)) if os.path.exists(src) else {}
    allowed = json.load(open(os.path.join(HERE, "assets.json")))["hdris"]
    def one(i):
        assert i in allowed, i
        f = json.loads(get(HOSTS[0] + "files/" + i))["hdri"][res]["hdr"]
        p = os.path.join(OUT, i + ".hdr")
        if not (os.path.exists(p) and hashlib.md5(open(p, "rb").read()).hexdigest() == f["md5"]):
            data = get(f["url"])
            if hashlib.md5(data).hexdigest() != f["md5"]:
                raise ValueError("md5 mismatch: " + i)
            open(p + ".part", "wb").write(data); os.replace(p + ".part", p)
        author = ", ".join(json.loads(get(HOSTS[0] + "info/" + i))["authors"])
        rows[i] = dict(author=author, page="https://polyhaven.com/a/" + i, licence="CC0-1.0", res=res, md5=f["md5"], bytes=f["size"])
        print(i, res, f["size"] // 10**6, "MB")
        json.dump(rows, open(src, "w"), indent=1)
    bad = []
    for i in IDS:                                      # one failed download must not cost the skies after it
        try:
            one(i)
        except Exception as e:
            bad.append(i); print(i, "FAILED:", e)
    print("sky photographs ready" if not bad else "MISSING sky photographs: " + " ".join(bad))
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
