"""Detail levels and baked textures -> glTF for Godot: python3 pack.py DIR OUT
OUT/car_L<level>.glb   node tree of the rig (Godot axes, origin on the ground between the axles, front to -Z), one mesh per rig node, one surface per material class
OUT/car_L<level>_<atlas>_{color,orm,normal}.png, OUT/car.json (materials, lamps, wheels, budgets)
Vertex colour: R material number / 255, G porosity, B dirt a used car always has, A height above the road at rest / 1.4 m (for dust)."""
import ast, json, os, struct, sys
import numpy as np
from atlas import SIZE, group
from gloss import Truth, refine
from mesh import LEVELS
WB = 2.457
SHIFT = dict(paint=.008, carbon=.016, glass=.012)          # metres a mirrored edge may stand beside its place; a pixel of the chase camera is two to three millimetres


def chased(P, N, eye=(0., -5.4, 1.75)):
    """Points the chase camera can see, with room for its swings to the side: what looks away from it keeps its corners."""
    v = np.array(eye) - P; return (v * N).sum(1) > -.25 * np.linalg.norm(v, axis=1)


LIFT = (.0006, .0014, .004, .008)          # graphics are laid this far above the paint (metres), or the two reduced surfaces cut through each other
C = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]], float)       # Blender (right, forward, up) -> Godot (right, up, back)


def tangents(P, N, U, I):
    a, b, c = (P[I[:, i]] for i in range(3)); u, v, w = (U[I[:, i]] for i in range(3)); d1, d2, e1, e2 = b - a, c - a, v - u, w - u
    r = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]; r = np.where(np.abs(r) < 1e-14, 1, 1 / np.where(r == 0, 1, r))[:, None]
    t, s = (d1 * e2[:, 1:] - d2 * e1[:, 1:]) * r, (d2 * e1[:, :1] - d1 * e2[:, :1]) * r; T, B = np.zeros_like(P), np.zeros_like(P)
    for i in range(3):
        np.add.at(T, I[:, i], t); np.add.at(B, I[:, i], s)
    T -= N * (T * N).sum(1, keepdims=True); L = np.linalg.norm(T, axis=1, keepdims=True); alt = np.cross(N, np.where(np.abs(N[:, :1]) < .9, [[1., 0, 0]], [[0, 1., 0]])); T = np.where(L < 1e-9, alt / np.maximum(np.linalg.norm(alt, axis=1, keepdims=True), 1e-9), T / np.maximum(L, 1e-9))
    return np.concatenate([T, np.where((np.cross(N, T) * B).sum(1, keepdims=True) < 0, -1., 1.)], 1)


def calm(P, N, near=28, reach=.05, turn=4.0):
    """Takes the grain out of the normals of mirroring surfaces. Reduction leaves each point's normal some 0.3 degrees wrong, and on an almost flat panel that moves the
    edge of a mirrored house or horizon by centimetres: a ragged border. Each normal becomes the value of a plane fitted to the normals round it, so a bend stays a bend;
    neighbours that lean away (creases, more than about `turn` degrees) do not count."""
    from scipy.spatial import cKDTree
    k = min(near, len(P)); d, j = cKDTree(P).query(P, k=k, workers=-1); out = N.copy()
    for s in range(0, len(P), 4096):
        q = slice(s, s + 4096); n = N[q]; D = P[j[q]] - P[q][:, None]; H = N[j[q]]; w = np.exp(-(d[q] / reach) ** 2 - (np.arccos(np.clip((H * n[:, None]).sum(2), -1, 1)) / np.radians(turn)) ** 2)
        a = np.cross(n, np.where(np.abs(n[:, :1]) < .9, [[1., 0, 0]], [[0, 1., 0]])); a /= np.linalg.norm(a, axis=1)[:, None]; b = np.cross(n, a)
        X = np.stack([np.ones(w.shape), (D * a[:, None]).sum(2) / reach, (D * b[:, None]).sum(2) / reach], 2); W = X * w[..., None]
        c = np.linalg.solve(W.transpose(0, 2, 1) @ X + np.diag([1e-6, .02, .02]), W.transpose(0, 2, 1) @ H); out[q] = c[:, 0] / np.linalg.norm(c[:, 0], axis=1)[:, None]
    return out


def faces(P, N, I):
    """Normals from the triangles round each corner, by their size."""
    f = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]).astype(float); s = np.zeros((len(P), 3)); L = np.linalg.norm(f, axis=1)
    for i in range(3):
        np.add.at(s, I[:, i], f * L[:, None])
    k = np.linalg.norm(s, axis=1); return np.where(k[:, None] > 1e-14, s / np.maximum(k, 1e-14)[:, None], N).astype(N.dtype)


def lean(P, N, T, I, block, rays=96, reach=.6):
    """Which way the free half of each corner's sky lies: mean direction of the rays that get away, as its two parts along tangent and binormal (0 0: free all round, or shut alike on every side).
    A reflection that points the other way meets the car's own body, not the horizon: without this the walls of the number plate's recess shone in the colour of the evening sky behind the car."""
    from cull import G, init
    init(block.astype(np.float32)); c = P[I].mean(1); near, k = np.zeros_like(P), np.zeros(len(P))
    for i in range(3):
        np.add.at(near, I[:, i], c); np.add.at(k, I[:, i], 1)
    d = near / np.maximum(k, 1)[:, None] - P; o = (P + d * np.minimum(.25, .006 / np.maximum(np.linalg.norm(d, axis=1), 1e-9))[:, None] + N * .002).astype(np.float32)          # a little inside its triangles: a corner lies on the very fold it is asked about
    t = T[:, :3]; b = np.cross(N, t) * T[:, 3:]; got = np.zeros((len(P), 3)); far = np.full(len(P), reach, np.float32); rot = np.random.default_rng(5).random((2, len(P)))
    for j in range(rays):
        u, v = (rot[0] + (j + .5) / rays) % 1, (rot[1] + j * .61803398875) % 1; s = np.sqrt(u); q = np.stack([s * np.cos(6.28318 * v), s * np.sin(6.28318 * v), np.sqrt(1 - u)], 1)
        free = G["s"].run(o, (t * q[:, :1] + b * q[:, 1:2] + N * q[:, 2:]).astype(np.float32), dists=far, query="OCCLUDED") < 0; got += q * free[:, None]
    L = np.linalg.norm(got, axis=1); return np.where(L[:, None] > 1.5, got[:, :2] / np.maximum(L, 1e-9)[:, None], 0.)


def paint_colour(d, Q):
    """The paint is one colour, so the shader gets it as a number: small pieces of texture would bring in their neighbours at panel edges."""
    c = np.load(os.path.join(d, "B0_body_color.npy")); n = len(c); U = Q["P992_Body|paint|U"]; return np.median(c[((1 - U[:, 1]) * n).astype(int).clip(0, n - 1), (U[:, 0] * n).astype(int).clip(0, n - 1)].astype(float), 0).round(4).tolist()


class Glb:
    def __init__(self):
        self.b, self.j = bytearray(), dict(asset=dict(version="2.0", generator="project-992"), scene=0, scenes=[dict(nodes=[0])], nodes=[], meshes=[], materials=[], accessors=[], bufferViews=[])

    def acc(self, a, kind, target, norm=False):
        t = {np.dtype("float32"): 5126, np.dtype("uint32"): 5125, np.dtype("uint8"): 5121}[a.dtype]
        while len(self.b) % 4:
            self.b.append(0)
        d = dict(bufferView=len(self.j["bufferViews"]), componentType=t, count=len(a), type=kind)
        if kind == "VEC3":
            d.update(min=a.min(0).tolist(), max=a.max(0).tolist())
        if norm:
            d["normalized"] = True
        self.j["bufferViews"].append(dict(buffer=0, byteOffset=len(self.b), byteLength=a.nbytes, target=target)); self.b += a.tobytes(); self.j["accessors"].append(d); return len(self.j["accessors"]) - 1

    def material(self, name):
        for i, m in enumerate(self.j["materials"]):
            if m["name"] == name:
                return i
        self.j["materials"].append(dict(name=name)); return len(self.j["materials"]) - 1

    def node(self, name, M=None, parent=None, mesh=None):
        d = dict(name=name)
        if M is not None and not np.allclose(M, np.eye(4)):
            d["matrix"] = np.asarray(M, float).T.ravel().tolist()
        if mesh is not None:
            d["mesh"] = mesh
        self.j["nodes"].append(d); i = len(self.j["nodes"]) - 1
        if parent is not None:
            self.j["nodes"][parent].setdefault("children", []).append(i)
        return i

    def save(self, p):
        self.j["buffers"] = [dict(byteLength=len(self.b))]; js = json.dumps(self.j, separators=(",", ":")).encode(); js += b" " * (-len(js) % 4); b = bytes(self.b) + b"\0" * (-len(self.b) % 4)
        with open(p, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(b)) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(b), 0x4E4942) + b)


def lamps(src):
    """Channel and radiance of every lamp material, read from Vehicle/lights_mats.py without Blender."""
    for n in ast.parse(open(src).read()).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "EMIT":
            return ast.literal_eval(n.value)
    raise SystemExit("EMIT not found in lights_mats.py")


def textures(d, out, lod):
    import cv2
    srgb = lambda x: np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055)
    r = np.random.default_rng(0); to8 = lambda x: np.clip(x * 255 + r.random(x.shape[:2] + (1,), np.float32)[..., :1], 0, 255).astype(np.uint8)       # dithered: dark paint and rubber use only a few steps of 8 bit
    for g in SIZE:
        L = lambda w: np.load(os.path.join(d, f"B{lod}_{g}_{w}.npy")).astype(np.float32); c = L("color"); n = c.shape[0]; ao = cv2.resize(cv2.GaussianBlur(L("ao"), (3, 3), .7), (n, n), interpolation=cv2.INTER_LINEAR)
        cv2.imwrite(os.path.join(out, f"car_L{lod}_{g}_color.png"), to8(srgb(np.clip(c, 0, 1)))[..., ::-1])
        cv2.imwrite(os.path.join(out, f"car_L{lod}_{g}_orm.png"), to8(np.stack([ao[..., 0], L("orm_r")[..., 0], L("orm_m")[..., 0]], 2))[..., ::-1])
        if g != "body":
            cv2.imwrite(os.path.join(out, f"car_L{lod}_{g}_normal.png"), np.clip(L("normal") * 255 + .5, 0, 255).astype(np.uint8)[..., ::-1])


def main(d, out):
    from concurrent.futures import ProcessPoolExecutor
    os.makedirs(out, exist_ok=True); J = json.load(open(os.path.join(d, "raw.json"))); info = dict(wheelbase=WB, triangles={}, materials=[], lights=J["lights"], nodes={})
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")); em = lamps(os.path.join(root, "Vehicle", "lights_mats.py"))
    for m in J["materials"]:
        ch, power = em.get(m["name"], ("", 0.0)); info["materials"].append(dict(name=m["name"], view=m.get("view"), channel=ch, power=power, glow=(m.get("glow") or {}).get("color"), rough=m.get("rough"), clear=m["clear"], transmission=m.get("transmission", 0)))
    film = np.array([m["name"].startswith("Decal") for m in J["materials"]]); por, dirt = (np.array([m.get(k, 0) for m in J["materials"]]) for k in ("porosity", "dirt")); Ci = np.linalg.inv(C); off = np.eye(4); off[2, 3] = WB / 2; true = {}; known = os.path.exists(os.path.join(d, "raw.npz"))
    if not known:
        print("raw.npz is not here: normals only smoothed, reflections on the paint stay ragged (export/make.py final makes it)", flush=True)
    Q = np.load(os.path.join(d, "U0.npz")); block = np.concatenate([Q[f"P992_Body|{c}|P"][Q[f"P992_Body|{c}|I"]] for c in ("paint", "carbon", "solid")]) @ C[:3, :3].T          # what shuts the body's own corners off
    with ProcessPoolExecutor(2) as ex:
        tex = [ex.submit(textures, d, out, l) for l in LEVELS]
        for lod in LEVELS:
            Q = np.load(os.path.join(d, f"U{lod}.npz")); keys = sorted({k.rsplit("|", 1)[0] for k in Q.files}); G = Glb(); at = {}; tris = 0; G.node("Car")
            meshes = {}
            for node in sorted({k.split("|")[0] for k in keys}):
                W = np.array(J["rig"][node]["world"]); prim = []
                for k in [k for k in keys if k.split("|")[0] == node]:
                    P, N, I, M, U = (Q[k + "|" + c] for c in "PNIMU"); cls = k.split("|")[1]
                    if cls in ("paint", "carbon", "glass") and len(P) > 100:
                        if lod < 3 and known:                      # the finished car's own normals; in the chase camera's level more corners where a mirrored line would break, a few in level 2, which any other camera sees
                            if (node, cls) not in true:
                                true[node, cls] = Truth(d, node, cls)
                            if lod == 2:                       # its corners melt panel and folded rim together: the big faces say where the panel looks
                                N = faces(P, N, I)
                            P, N, I, M, U = (x.astype(t) for x, t in zip(refine(P, N, I, M, U, true[node, cls], shift=SHIFT[cls] if lod < 2 else .05, rounds=(0, 5, 2)[lod], where=chased if lod < 2 else None, turn=30. if lod < 2 else 40., close=.003 if lod < 2 else .012), (P.dtype, N.dtype, I.dtype, M.dtype, U.dtype)))
                        else:
                            N = calm(P.astype(float), N.astype(float)).astype(N.dtype)
                    P = P + N * np.where(film[M], LIFT[lod], 0)[:, None]; h = (P @ W[2, :3] + W[2, 3]) / 1.4
                    if "Spin_" in node:
                        h = np.full(len(P), .15)                     # turns: the same film all round
                    p, n = (P @ C[:3, :3].T).astype(np.float32), (N @ C[:3, :3].T).astype(np.float32); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
                    col = np.clip(np.stack([M / 255, por[M], dirt[M], h], 1) * 255 + .5, 0, 255).astype(np.uint8)
                    ta = tangents(p, n, U, I).astype(np.float32); two = dict(TEXCOORD_1=G.acc(lean(p.astype(float), n.astype(float), ta.astype(float), I, block).astype(np.float32), "VEC2", 34962)) if node == "P992_Body" and lod < 3 and cls in ("paint", "carbon", "solid") else {}
                    prim.append(dict(attributes=dict(**two, POSITION=G.acc(p, "VEC3", 34962), NORMAL=G.acc(n, "VEC3", 34962), TANGENT=G.acc(ta, "VEC4", 34962), TEXCOORD_0=G.acc((U * [1, -1] + [0, 1]).astype(np.float32), "VEC2", 34962), COLOR_0=G.acc(col, "VEC4", 34962, True)),
                                     indices=G.acc(I.ravel().astype(np.uint32), "SCALAR", 34963), material=G.material(f"{cls}|{group(node)}"))); meshes.setdefault(node + "#", 0); meshes[node + "#"] += len(I)
                G.j["meshes"].append(dict(name=node, primitives=prim)); meshes[node] = len(G.j["meshes"]) - 1

            def add(node):
                if node in at:
                    return at[node]
                r = J["rig"][node]; up = add(r["parent"]) if r["parent"] else 0; M = C @ np.array(r["matrix"]) @ Ci
                at[node] = G.node(node, off @ M if not r["parent"] else M, up); src = node[:-1] + "R" if "Spin_" in node else node
                if src in meshes:
                    turn = np.diag([-1., 1, -1, 1]) if src != node else np.eye(4)          # a left wheel is the right one turned half round
                    G.node(node + "_Mesh", turn, at[node], meshes[src]); nonlocal_tris[0] += meshes[src + "#"]
                return at[node]
            nonlocal_tris = [0]
            for n in J["rig"]:
                add(n)
            G.save(os.path.join(out, f"car_L{lod}.glb")); info["triangles"][lod] = nonlocal_tris[0]; info["paint"] = info.get("paint") or paint_colour(d, Q); info["nodes"] = list(at)
            print(f"PACK L{lod}: {nonlocal_tris[0]} triangles, {os.path.getsize(os.path.join(out, f'car_L{lod}.glb')) / 1e6:.1f} MB, budget {LEVELS[lod]['budget']}", flush=True)
        [t.result() for t in tex]
    json.dump(info, open(os.path.join(out, "car.json"), "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
