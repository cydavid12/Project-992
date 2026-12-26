"""Proves that the licence check notices what it must: python3 Runtime/tech/test_assets.py"""
import os, sys, tempfile
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import assets, check_assets as C
bad = 0


def ok(v, what):
    global bad; print("ok   " if v else "FAIL ", what); bad += not v


R = lambda lic, attr="", author="A", **k: dict(name="x", source="https://x.org", author=author, licence=lic, attribution=attr, track="t", line=1, changes="") | k
D = "produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved."
for lic, attr, want in (("CC0-1.0", "", "ok"), ("CC-BY-4.0", "", "bad"), ("CC-BY-4.0", "\"X\" by A", "ok"), ("CC-BY-SA-4.0", "x", "bad"), ("CC-BY-NC-4.0", "x", "bad"), ("CC BY-ND 4.0", "x", "bad"), ("", "x", "bad"), ("free for permitted use", "x", "bad"),
                        ("Copernicus DEM licence", D, "bad"), ("Copernicus DEM licence", D + " The organisations do not incur any liability for any use.", "ok"), ("Copernicus Sentinel data terms", "Copernicus", "bad"), ("Copernicus Sentinel data terms", "Contains modified Copernicus Sentinel data 2025", "ok"),
                        ("swisstopo free geodata", "swiss", "bad"), ("swisstopo free geodata", "©swisstopo", "ok"), ("MIT", "", "ok"), ("own work", "", "ok")):
    ok(C.kind(R(lic, attr))[0] == want, f"{lic or 'empty'} with '{attr[:30]}' is {want}")
ok(bool(C.own_files(R("own work", source="Runtime/nowhere/x.py"))), "own work that names a missing file is noticed")
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "a.csv"); a = dict(asset="a", source="s", creator="c", licence="CC0-1.0")
    assets.put("one", [a, dict(a, asset="b", size="8 MB")], p); assets.put("two", [a], p); assets.put("one", [dict(a, id="c", asset="c")], p); T = assets.read(p)
    ok([(r["asset"], r["track"]) for r in T] == [("c", "one"), ("a", "two")], "a track replaces only its own rows and keeps its place")
    for rows, what in (([a, a], "a name twice"), ([dict(a, colour=1)], "an unknown column"), ([dict(a, asset="")], "a row without a name")):
        try: assets.put("one", rows, p); ok(False, what + " is refused")
        except ValueError: ok(assets.read(p) == T, what + " is refused and the table stays whole")
    open(p, "a").close(); open(p, "w").write("id,track,licence\n")
    try: assets.put("one", [a], p); ok(False, "a table with another header is refused")
    except ValueError: ok(True, "a table with another header is refused")
ok(C.HOTEL.search("Fontainebleau") and C.HOUSE.fullmatch("ROYAL PALM") and not C.HOUSE.fullmatch("GRAY PELICAN") and C.BRAND.search("Coca-Cola"), "real names are known")
ok(C.label_names({"miami": {"landmarks": [[1, 2, "L"]], "title": "T"}}) == ["L", "T"], "labels are found in both layouts")
print("ASSETS CHECK", "FAILED" if bad else "PASSED"); sys.exit(bool(bad))
