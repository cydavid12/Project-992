#!/usr/bin/env python3
"""Shapes and colours of a .glb in seconds, without Godot: one ray a pixel, sun with shadow, sky by one bounce, vertex colours; glass is dark with a little sky. For work on geometry only, never a review picture.
  python3 Runtime/facades/bench/preview.py out.png eye_x,y,z at_x,y,z sun_height sun_azimuth a.glb [b.glb@x,y,z,yaw ...]     Godot metres; needs embreex, trimesh"""
import json, struct, sys
import numpy as np
from PIL import Image
from embreex import rtcore_scene as S
from embreex.mesh_construction import TriangleMesh
CT = {5126: np.float32, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8}; NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
GLASS = ("pane", "window", "facade", "rail_glass", "vitrine", "tower_face"); SKIP = ("glow", "shade", "bulb", "neon")


def load(a):
    f, _, t = a.partition("@"); d = open(f, "rb").read(); n = struct.unpack("<I", d[12:16])[0]; j = json.loads(d[20:20 + n]); b = d[28 + n:]
    def acc(i):
        q = j["accessors"][i]; v = j["bufferViews"][q["bufferView"]]; o = v.get("byteOffset", 0) + q.get("byteOffset", 0); c = NC[q["type"]]; r = np.frombuffer(b, CT[q["componentType"]], q["count"] * c, o).reshape(-1, c)
        return r / np.iinfo(r.dtype).max if q.get("normalized") else r
    for m in j.get("meshes", []):
        for p in m["primitives"]:
            name = j["materials"][p["material"]]["name"]
            if name in SKIP: continue
            v = np.array(acc(p["attributes"]["POSITION"]), float); k = acc(p["indices"]).reshape(-1, 3).astype(int); c = np.array(acc(p["attributes"]["COLOR_0"]), float)[:, :3] if "COLOR_0" in p["attributes"] else np.ones((len(v), 3)) * .6
            if t:
                x, y, z, w = map(float, t.split(",")); co, si = np.cos(w), np.sin(w); v = np.c_[v[:, 0] * co + v[:, 2] * si, v[:, 1], -v[:, 0] * si + v[:, 2] * co] + [x, y, z]
            yield v, k, c, name in GLASS


def main():
    out, eye, at = sys.argv[1], *(np.array([float(x) for x in s.split(",")]) for s in sys.argv[2:4]); h, az = np.radians(float(sys.argv[4])), np.radians(float(sys.argv[5])); V, F, Cc, G, n = [], [], [], [], 0
    for a in sys.argv[6:]:
        for v, k, c, g in load(a): V.append(v); F.append(k + n); Cc.append(c[k].mean(1)); G.append(np.full(len(k), g)); n += len(v)
    g = eye[1] - (eye[1] - 1.75); q = np.array([[-900, g, -900], [900, g, -900], [900, g, 900], [-900, g, 900.]]) + [eye[0], 0, eye[2]]; V.append(q); F.append(np.array([[0, 2, 1], [0, 3, 2]]) + n); Cc.append(np.full((2, 3), .27)); G.append(np.zeros(2, bool))
    V, F, Cc, G = (np.concatenate(x) for x in (V, F, Cc, G)); o = eye.copy(); V = V - o; T = V[F].astype(np.float32); N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    sc = S.EmbreeScene(); TriangleMesh(sc, T); W, H, ss = 1600, 900, 2; f = (at - eye) / np.linalg.norm(at - eye); r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, f)
    sun = np.array([np.cos(h) * np.sin(az), np.sin(h), np.cos(h) * np.cos(az)]); img = 0; rg = np.random.default_rng(1); s = np.tan(np.radians(24))
    sky = lambda D: np.outer(1 - np.clip(D[:, 1], 0, 1) ** .5, [.75, .82, .9]) + np.outer(np.clip(D[:, 1], 0, 1) ** .5, [.16, .32, .68])
    def bounce(P, nn):
        z = rg.standard_normal(P.shape); z /= np.linalg.norm(z, axis=1, keepdims=True); z = z + nn * 1.001; z /= np.linalg.norm(z, axis=1, keepdims=True); b = sc.run(P.astype(np.float32), z.astype(np.float32))
        return np.where((b < 0)[:, None], sky(z) * [.95, .85, .75], Cc[np.maximum(b, 0)] * .5)
    for k in range(ss * ss):
        X, Y = np.meshgrid((np.arange(W) + (k % ss + .5) / ss) / H * 2 - W / H, 1 - (np.arange(H) + (k // ss + .5) / ss) / H * 2); D = (f + r * X[..., None] * s + u * Y[..., None] * s).reshape(-1, 3); D /= np.linalg.norm(D, axis=1, keepdims=True)
        run = lambda O, D: sc.run(O.astype(np.float32), D.astype(np.float32), output=True); q = run(np.zeros_like(D), D); hit = q["primID"] >= 0; c = sky(D)
        i = q["primID"][hit]; d = D[hit]; nn = N[i] * np.where((N[i] * d).sum(1) > 0, -1, 1)[:, None]; P = d * q["tfar"][hit][:, None] + nn * .004
        lit = (sc.run(P.astype(np.float32), np.tile(sun, (len(P), 1)).astype(np.float32)) < 0) * np.clip(nn @ sun, 0, 1)
        amb = 0
        for _ in range(6): amb = amb + bounce(P, nn) / 6
        a = Cc[i] * (lit[:, None] * np.array([2.3, 2.15, 1.9]) + amb * .9)
        R = d - 2 * (d * nn).sum(1)[:, None] * nn; fr = .08 + .6 * (1 - np.abs((d * nn).sum(1))) ** 4; a = np.where(G[i][:, None], .035 + sky(R) * fr[:, None], a); c[hit] = a; img = img + c
    img = img / ss ** 2 * .8; img = img * (2.51 * img + .03) / (img * (2.43 * img + .59) + .14); Image.fromarray((np.clip(img, 0, 1).reshape(H, W, 3) ** (1 / 2.2) * 255).astype(np.uint8)).save(out)


if __name__ == "__main__": main()
