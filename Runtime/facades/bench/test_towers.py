#!/usr/bin/env python3
"""python3 Runtime/facades/bench/test_towers.py: after bench_towers.py, every wall of the tower kit finds its row of numbers again although UV2 is stored in 16 bits."""
import json, os, struct, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.normpath(os.path.join(HERE, "../../../cache/facades/bench")); n = os.path.getsize(D + "/tower_rows.bin") // 128; bad = walls = 0; top = 0
for f in sorted(os.listdir(D)):
    if not f.endswith(".glb"): continue
    b = open(os.path.join(D, f), "rb").read(); L = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + L]); B = b[28 + L:]
    def acc(i):
        a = j["accessors"][i]; v = j["bufferViews"][a["bufferView"]]; t = {5126: np.float32, 5123: np.uint16, 5121: np.uint8}[a["componentType"]]; c = {"VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        r = np.frombuffer(B, t, a["count"] * c, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, c); return r / np.iinfo(t).max if a.get("normalized") else r
    for m in j.get("meshes", []):
        for p in m["primitives"]:
            if j["materials"][p["material"]]["name"] != "tower_face": continue
            x = acc(p["attributes"]["TEXCOORD_1"])[:, 0].astype(float); hi = np.round(acc(p["attributes"]["COLOR_0"])[:, 3] * 255); s = max(np.abs(acc(p["attributes"]["TEXCOORD_1"])).max(), 1e-6)
            q = (np.round((x / s * .5 + .5) * 65535) / 65535 - .5) * 2 * s; k = np.floor(q + .12); walls += len(x); bad += int((k != np.floor(x + 1e-4)).sum()) + int(((q + .12) % 1 >= .25).astype(int).__ne__((x % 1 >= .25).astype(int)).sum()); r = k + 256 * hi; bad += int((r >= n).sum()); top = max(top, r.max())
print("%s  %d corners of walls, highest row %d of %d, %d wrong" % ("ok" if not bad and walls else "FAIL", walls, top, n, bad)); sys.exit(bool(bad) or not walls)
