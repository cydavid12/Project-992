#!/usr/bin/env python3
"""End-to-end reconstruction trial from one Commons category (CPU only).
  pip install pycolmap numpy; sfm_test.py fetch <category> <dir>   then   sfm_test.py solve <dir>"""
import json, pathlib, re, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).parent)); import refs_fetch as R
def fetch(cat, d):
    out = pathlib.Path(d)/"images"; out.mkdir(parents=True, exist_ok=True); rows = []
    pages, more = [], {}
    while True:                                                  # whole category, 50 at a time
        q = R.api(prop="imageinfo", iiprop="url|size|mime|extmetadata", iiurlwidth=330, iiextmetadatafilter="LicenseShortName|Artist", generator="categorymembers", gcmtype="file", gcmlimit=50, gcmtitle="Category:" + cat, **more)
        pages += q.get("query", {}).get("pages", []); more = {k: v for k, v in q.get("continue", {}).items() if k == "gcmcontinue"}
        if not more: break
    for p in pages:
        if not p.get("imageinfo"): continue
        ii = p["imageinfo"][0]; m = {k: R.text(v["value"]) for k, v in (ii["extmetadata"] or {}).items()}
        if ii["mime"] == "image/jpeg" and ii["width"] >= 1280 and R.OK.match(m.get("LicenseShortName", "")):
            rows.append(dict(title=p["title"], page=ii["descriptionurl"], author=m.get("Artist"), licence=m["LicenseShortName"], url=re.sub(r"/\d+px-", "/1280px-", ii["thumburl"])))
    def one(k):
        f = out/f"{k:03d}.jpg"
        if not f.exists(): f.write_bytes(R.http(rows[k]["url"], 12)); time.sleep(1.5)
    for k in range(len(rows)): one(k)
    (pathlib.Path(d)/"credits.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1)); print(len(rows), "pictures")
def solve(d):
    import pycolmap as pc
    d = pathlib.Path(d); db = d/"db.db"; db.unlink(missing_ok=True); t = time.time(); pc.logging.minloglevel = 1
    o = pc.FeatureExtractionOptions(); o.max_image_size = 1280; o.sift.max_num_features = 6000
    pc.extract_features(db, d/"images", camera_mode=pc.CameraMode.PER_IMAGE, extraction_options=o); print("features", round(time.time() - t), "s", flush=True)
    pc.match_exhaustive(db); print("matching", round(time.time() - t), "s", flush=True)
    (d/"sparse").mkdir(exist_ok=True); ms = pc.incremental_mapping(db, d/"images", d/"sparse"); n = len(list((d/"images").glob("*.jpg")))
    for k, m in ms.items(): print(f"model {k}: {m.num_reg_images()} of {n} pictures, {m.num_points3D()} points, error {m.compute_mean_reprojection_error():.2f} px, track {m.compute_mean_track_length():.1f}")
    print("total", round(time.time() - t), "s")
if __name__ == "__main__": globals()[sys.argv[1]](*sys.argv[2:])
