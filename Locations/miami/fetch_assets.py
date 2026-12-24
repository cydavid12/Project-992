"""One extra CC0 sky (Poly Haven, scattered fair-weather cumulus) for Miami: python3 Locations/miami/fetch_assets.py -> cache/polyhaven/hdris_hi/."""
import hashlib, os, sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
SKY = "kloofendal_48d_partly_cloudy_puresky"               # author Greg Zaal, CC0-1.0, https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky
URL, MD5 = "https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/8k/%s_8k.hdr" % SKY, "28091ec4839b564f57f780c316d6e9fd"
PATH = os.path.join(ROOT, "cache", "polyhaven", "hdris_hi", SKY + ".hdr")


def main():
    if os.path.exists(PATH) and hashlib.md5(open(PATH, "rb").read()).hexdigest() == MD5:
        print("ready:", SKY); return
    sys.path.insert(0, os.path.join(ROOT, "Tools")); from fetch_polyhaven import get
    data = get(URL)
    if hashlib.md5(data).hexdigest() != MD5:
        raise SystemExit("md5 mismatch: " + SKY)
    os.makedirs(os.path.dirname(PATH), exist_ok=True); open(PATH + ".part", "wb").write(data); os.replace(PATH + ".part", PATH); print("fetched:", SKY, len(data) // 10**6, "MB")


if __name__ == "__main__":
    main()
