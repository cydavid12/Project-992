#!/usr/bin/env python3
"""Do the known towers stand at their real place and height in the far skyline?   python3 Runtime/skyline/check_known.py
Place: the middle of the shaft's box in the map or the scan (known.json, towers.json.gz), 12 m. Height: the scan where it reached the roof, else the map or the published figure, 3 %.
WANT holds the figures by hand, not read from known.py, so a slip there shows here. Masts, cranes and lamps do not count."""
import json, os, struct, sys, zlib
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
# number on the map: east, north, height, where the height is from
WANT = {1459955388: (-2706, 85, 319.7, "published, topped out 16 Dec 2026"), 812641422: (-3230, -1838, 290, "published"), 676817045: (-2870, -1503, 265, "map"), 1363671549: (-3178, 504, 272, "published; top not confirmed"), 300491451: (-2933, -789, 258.5, "published"),
        995059087: (-2653, -671, 249, "map; scan 243 at the last closed floor"), 51806483: (-3000, -1960, 240, "map"), 398246359: (-2600, -500, 233, "map"), 954745204: (-3125, -1405, 224, "published; scan 207 under the glass crown"), 995060605: (-3076, -1186, 220, "map; scan 218"),
        9396621: (-2831, 830, 216, "map"), 483326775: (-2829, 942, 212.4, "scan"), 992535952: (-3014, 636, 210, "map"), 319427738: (-2845, 742, 200, "map"), 300232867: (-2985, -485, 191, "map"), 919062007: (-2780, -598, 197, "map"), 319427739: (-2840, 633, 187, "map"), 237435619: (-2845, 876, 178.3, "map"),
        952486637: (-2750, 229, 183.8, "scan"), 463472271: (-2962, 395, 170.4, "scan"), 1198194479: (-3080, 548, 176.5, "published; scan 167 while building"), 587693106: (-2638, -207, 168.9, "map"), 444351430: (-2775, 1323, 188, "56 floors"), 435740069: (-2401, 1493, 102.4, "map"),
        255191962: (-2395, 2545, 198, "published"), 435730634: (-2394, 2614, 198, "published"), 954741754: (-2416, 2474, 198, "published"), 1099368834: (-2402, 2807, 198, "published"), 468023495: (-2601, 2223, 168.5, "map"), 296968438: (-2687, -848, 186.2, "scan"), 300510112: (-2998, -1773, 148, "between scan 141 and map 154"),
        25312625: (-2623, 517, 41.3, "scan"), 314061996: (-2823, 1213, 36.3, "scan"), 290629021: (-2800, 399, 78, "map, closed part"), 294683600: (-3345, -233, 103.8, "map"), 995419556: (-3500, -121, 155, "published 155, map 160"),
        1180320017: (2067, -148, 157, "scan"), 117915459: (2691, -994, 151.2, "map"), 301906634: (2901, -1091, 149.1, "map"), 301920897: (2906, -976, 130, "map"), 258423134: (2078, -320, 129, "map"), 117915438: (2142, -430, 127, "map"), 237435613: (2429, -903, 119.2, "scan"), 117915448: (2554, -971, 86.1, "map"), 263002505: (2774, -1046, 95.3, "map")}


CRANE = {1459955388}      # its white bars are a crane, not the house


def far():
    """(east, north, top of what is solid) of every known tower, out of the finished pack."""
    f = open(os.path.join(HERE, "pack.bin"), "rb").read(); n = struct.unpack("<IIIiiiiI", f[4:36]); b = zlib.decompress(f[36:]); at = 0; P, C = [], []
    for _ in range(n[0]):
        nv, ni = struct.unpack("<II", b[at:at + 8]); at += 8; P.append(np.frombuffer(b[at:at + nv * 12], "<f4").reshape(-1, 3)); at += nv * 32; C.append(np.frombuffer(b[at:at + nv * 16], "<f4").reshape(-1, 4)); at += nv * 28 + ni * 4
    P, C = np.concatenate(P), np.concatenate(C); solid = C[:, 0] < 13.5; P, C = P[solid], C[solid]; own = json.load(open(os.path.join(HERE, "meta.json")))["seeds"]; out = {}
    for i, seed in own.items():
        w = WANT.get(int(i))
        if not w: continue
        q = P[(C[:, 1] == seed) & (np.hypot(P[:, 0] - w[0], P[:, 2] + w[1]) < 130)]
        if int(i) in CRANE: q = P[(C[:, 1] == seed) & (C[:, 0] != 10)]
        k = q[(q[:, 1] > .25 * w[2]) & (q[:, 1] < .65 * w[2])]; k = k if len(k) else q      # the shaft, not the garage
        if len(q): out[int(i)] = ((k[:, 0].min() + k[:, 0].max()) / 2, -(k[:, 2].min() + k[:, 2].max()) / 2, float(q[:, 1].max()) - 1.4)
    return out


def near():
    """The same out of the street versions (Runtime/facades/places/known_near.py; the four models of Runtime/venue/miami by their own list), on bare ground."""
    root = os.path.normpath(os.path.join(HERE, "..", "..")); sys.path[:0] = [os.path.join(root, "Runtime/facades"), os.path.join(root, "Runtime/venue/miami")]
    from places import known_near as N
    B = {"x": dict(id="x", footprint=[[9e4, 9e4], [9e4 + 9, 9e4], [9e4, 9e4 + 9]], base=1.4, top=5.0)}; out = {}
    for P in N.auto(B).values():
        w = WANT.get(P["num"])
        if not w: continue
        S = N.Site(B["known-%d" % P["num"]], None, P, None); P["make"](S, P); v = np.concatenate([q[2] for q in S.m.parts if q[1][0] <= 1 and q[0] in ("tower_face", "tower_solid") and np.ptp(q[2][:, 0]) + np.ptp(q[2][:, 2]) > 3.5]); q = np.concatenate([q[2] for q in S.m.parts if q[0] == "tower_face"])
        k = q[q[:, 1] > .5 * w[2]]; top = float((q if P["num"] in CRANE else v)[:, 1].max()); out[P["num"]] = (S.origin[0] + (k[:, 0].min() + k[:, 0].max()) / 2, -S.origin[2] - (k[:, 2].min() + k[:, 2].max()) / 2, top)
    import importlib.util as U; q = U.spec_from_file_location("p992_venue", os.path.join(root, "Runtime/venue/miami/build.py")); M = U.module_from_spec(q); q.loader.exec_module(M)
    L = {q["kind"]: q for q in M.PLACE["landmarks"]}
    for i, kinds in {9396621: ["exo_tower"], 25312625: ["arena"], 290629021: ["campanile"], 314061996: ["opera_house"]}.items():
        V = []
        for kind in kinds:
            v = np.concatenate([np.asarray(q, float).reshape(-1, 3) for q in M.KINDS[kind](2).a["v"]]); l = L[kind]; c, s = np.cos(l["yaw"]), np.sin(l["yaw"]); V.append(np.c_[v[:, 0] * c + v[:, 2] * s + l["at"][0], v[:, 1], -v[:, 0] * s + v[:, 2] * c + l["at"][1]])
        v = np.concatenate(V); k = v[v[:, 1] > (30 if i == 9396621 else 2)]; top = max(q["top"] for q in M.PLAN["opera_house"]) - .95 if kinds == ["opera_house"] else float(v[:, 1].max())      # the halls: roof, without the machines
        out[i] = ((k[:, 0].min() + k[:, 0].max()) / 2, -(k[:, 2].min() + k[:, 2].max()) / 2, top)
    return out


def compare(got, name):
    bad = 0; W = {i: w for i, w in WANT.items() if name == "far" or i in got}
    for i, (x, y, h, why) in W.items():
        g = got.get(i); ok = g is not None and np.hypot(g[0] - x, g[1] - y) < 12 and abs(g[2] / h - 1) < .03; bad += not ok
        if not ok: print("FAIL", i, "want", (x, y, h), "got", g and tuple(round(float(v), 1) for v in g), why)
    print("known towers, %s: %d of %d at the right place (12 m) and height (3 %%)" % (name, len(W) - bad, len(W))); return bad


def main():
    bad = compare(far(), "far")
    if "--near" in sys.argv: bad += compare(near(), "near")      # a minute
    return bad


if __name__ == "__main__": sys.exit(bool(main()))
