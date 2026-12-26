#!/usr/bin/env python3
"""Picture of what slice.py built in seconds, without Godot and without a place in the drawing queue: murals, signs, joints, sun with shadow, sky by one bounce. For composition only, never a review picture.
    [SLICE=slice2] python3 Runtime/facades/bench/slice_view.py <out prefix> k18.2 k18.2r ... [--sun height,azimuth] [--size 1280x720]"""
import json, os, struct, sys
import numpy as np
from PIL import Image
from embreex import rtcore_scene as S
from embreex.mesh_construction import TriangleMesh
Image.MAX_IMAGE_PIXELS = None
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")); O = os.path.join(ROOT, "cache", os.environ.get("SLICE", "slice"))
CT = {5126: np.float32, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8}; NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
FLAT = {"asphalt": .10, "asphalt_lot": .11, "road_concrete": .30, "pavement": .42, "kerb": .33, "gutter": .25, "grass": 0, "roof": .35, "concrete": .35, "paint": .65, "plaza": .4, "concrete_lot": .3}
GLASS = {"pane", "wyn_glass", "facade", "rail_glass"}; MAPS = {"mural": "miami/tex/murals_a.png", "sign": "shared/tex/signs_a.png"}


def load(f, near=True):
    d = open(f, "rb").read(); n = struct.unpack("<I", d[12:16])[0]; j = json.loads(d[20:20 + n]); b = d[28 + n:]
    def acc(i):
        q = j["accessors"][i]; v = j["bufferViews"][q["bufferView"]]; c = NC[q["type"]]; r = np.frombuffer(b, CT[q["componentType"]], q["count"] * c, v.get("byteOffset", 0) + q.get("byteOffset", 0)).reshape(-1, c)
        return r / np.iinfo(r.dtype).max if q.get("normalized") else r
    for nd in j["nodes"]:
        if "mesh" not in nd or nd["name"].endswith(("_far", "_body", "_plain")): continue
        t = np.array(nd.get("translation", [0, 0, 0]))
        for p in j["meshes"][nd["mesh"]]["primitives"]:
            a = p["attributes"]; g = lambda k, w: np.array(acc(a[k]), float) if k in a else np.zeros((len(v), w)); v = np.array(acc(a["POSITION"]), float) + t; m = j["materials"][p["material"]]["name"]
            if m in ("wyn_wire", "wyn_mesh", "shade"): continue
            c = g("COLOR_0", 4) if "COLOR_0" in a else np.ones((len(v), 4)) * .6
            if m in FLAT and m not in ("roof",): c[:, :3] = FLAT[m] or [.09, .12, .035]
            yield m, v, acc(p["indices"]).reshape(-1, 3).astype(int), np.c_[c[:, :4], g("TEXCOORD_0", 2), g("TEXCOORD_1", 2), g("TEXCOORD_2", 2), g("TEXCOORD_3", 2)]


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]; opt = {x.split("=")[0]: x.split("=")[1] for x in sys.argv[1:] if x.startswith("--")}
    W, H = map(int, opt.get("--size", "1280x720").split("x")); h, az = np.radians([float(x) for x in opt.get("--sun", "48,120").split(",")]); cams = json.load(open(os.path.join(O, "cams.json")))
    J = json.load(open(os.path.join(O, "miami", "tiles.json"))); names, V, F, A, M, n = [], [], [], [], [], 0
    for t in J["tiles"]:
        for m, v, f, q in load(os.path.join(O, "miami", "tiles", t["lods"][0]["file"] + ".glb")):
            if m not in names: names.append(m)
            V.append(v + [t["x"] * 256, 0, t["y"] * 256]); F.append(f + n); A.append(q); M.append(np.full(len(f), names.index(m))); n += len(v)
    V, F, A, M = (np.concatenate(x) for x in (V, F, A, M)); tex = {k: np.asarray(Image.open(os.path.join(O, p)).convert("RGBA")) for k, p in MAPS.items()}; o = V.mean(0); T = (V - o)[F].astype(np.float32)
    N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9); sc = S.EmbreeScene(); TriangleMesh(sc, T); sun = np.array([np.cos(h) * np.sin(az), np.sin(h), -np.cos(h) * np.cos(az)])
    sky = lambda D: np.outer(1 - np.clip(D[:, 1], 0, 1) ** .5, [.75, .82, .9]) + np.outer(np.clip(D[:, 1], 0, 1) ** .5, [.16, .32, .68]); rg = np.random.default_rng(1); lin = lambda c: (c / 255.) ** 2.2
    is_glass = np.array([x in GLASS for x in names]); mu = names.index("mural") if "mural" in names else -1
    def shade(P, i, D, b):
        q = np.einsum("ij,ijk->ik", b, A[F[i]]); c = q[:, :3].copy(); m = M[i]
        k = (m == mu) & (q[:, 11 - 0] > -7) if mu >= 0 else np.zeros(len(i), bool)
        if k.any():
            t = tex["mural"]; y = np.clip((q[k, 5] % 1.0001 * t.shape[0]).astype(int), 0, t.shape[0] - 1); x = np.clip((q[k, 4] * t.shape[1]).astype(int), 0, t.shape[1] - 1); p = t[y, x]; w = p[:, 3:] / 255.; c[k] = lin(p[:, :3]) * w + c[k] * (1 - w)
        s = (m == mu) & (q[:, 11] < -7)
        if s.any():      # joints
            st = q[s, 8] % 1; u, v = q[s, 6], q[s, 7]
            for lo, hi, sx, sy in ((.25, .5, .406, .203), (.55, .75, .203, .0677)):
                r = np.floor(v / sy); fx = np.abs((u / sx + .5 * (r % 2)) % 1 - .5) * sx; fy = np.abs(v / sy % 1 - .5) * sy; z = ((fx > sx / 2 - .006) | (fy > sy / 2 - .006)) & (st > lo) & (st < hi); e = c[s]; e[z] = e[z] * .75; c[s] = e
        k = m == (names.index("sign") if "sign" in names else -2)
        if k.any(): t = tex["sign"]; c[k] = lin(t[np.clip((q[k, 5] * t.shape[0]).astype(int), 0, t.shape[0] - 1), np.clip((q[k, 4] * t.shape[1]).astype(int), 0, t.shape[1] - 1), :3])
        return c
    for name in a[1:]:
        e = cams[name]; eye = np.array([e["eye"][0], e["eye"][2], -e["eye"][1]]) - o; at = np.array([e["at"][0], e["at"][2], -e["at"][1]]) - o; f = (at - eye) / np.linalg.norm(at - eye); r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, f); s = np.tan(np.radians(e["fov"] / 2)); img = 0
        for _ in range(3):
            x, y = np.meshgrid(np.arange(W), np.arange(H)); x, y = x.ravel() + rg.random(W * H), y.ravel() + rg.random(W * H); D = f + np.outer((x / W * 2 - 1) * s, r) + np.outer((1 - y / H * 2) * s * H / W, u); D /= np.linalg.norm(D, axis=1, keepdims=True)
            def hit(P, D):
                R = sc.run(P.astype(np.float32), D.astype(np.float32), output=1); i = R["primID"]; return i, R["tfar"], np.c_[1 - R["u"] - R["v"], R["u"], R["v"]]
            def light(P, nn, c, bounce=True):
                q = P + nn * .01; sh = sc.run(q.astype(np.float32), np.broadcast_to(sun, q.shape).astype(np.float32).copy()) < 0; z = rg.standard_normal(P.shape); z /= np.linalg.norm(z, axis=1, keepdims=True); z += nn * 1.001; z /= np.linalg.norm(z, axis=1, keepdims=True); amb = np.tile([.42, .5, .62], (len(P), 1))
                if bounce: j = sc.run(q.astype(np.float32), z.astype(np.float32)); amb = np.where((j < 0)[:, None], sky(z), .16)
                return c * ((sh * np.clip(nn @ sun, 0, 1))[:, None] * [2.6, 2.4, 2.1] + amb)
            i, t, b = hit(np.tile(eye, (len(D), 1)), D); out = sky(D); k = i >= 0; P = eye + D[k] * t[k, None]; nn = N[i[k]]; nn = np.where((np.einsum("ij,ij->i", nn, D[k]) > 0)[:, None], -nn, nn); c = light(P, nn, shade(P, i[k], D[k], b[k])); g = is_glass[M[i[k]]]
            if g.any():
                d = D[k][g]; n2 = nn[g]; ref = d - 2 * np.einsum("ij,ij->i", d, n2)[:, None] * n2; i2, t2, b2 = hit(P[g] + n2 * .02, ref); rc = sky(ref); q = i2 >= 0; rc[q] = light(P[g][q] + ref[q] * t2[q, None], np.where((np.einsum("ij,ij->i", N[i2[q]], ref[q]) > 0)[:, None], -N[i2[q]], N[i2[q]]), shade(None, i2[q], None, b2[q]), False); fr = .08 + .92 * (1 - np.clip(-np.einsum("ij,ij->i", d, n2), 0, 1)) ** 5; c[g] = np.outer(1 - fr, [.035, .04, .042]) + rc * fr[:, None]
            out[k] = c; img = img + out
        img = img / 3 * .62; img = (img * (2.51 * img + .03) / (img * (2.43 * img + .59) + .14)).clip(0, 1) ** (1 / 2.2); Image.fromarray((img.reshape(H, W, 3) * 255).astype(np.uint8)).save(a[0] + name + ".jpg", quality=88); print(name)


main()
