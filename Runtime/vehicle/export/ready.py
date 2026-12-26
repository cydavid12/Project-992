"""Ready-made cars with a free licence, brought into the form vehicles.py wants: source(kind) -> parts, sheet; seams(kind) -> distance fields of the panel gaps.
concept: "Car Concept" by Eric Chadwick, Darmstadt Graphics Group GmbH, CC BY 4.0, after a CC0 model by Unity Fan (row in Runtime/ASSETS.csv). Its pictures are not used: they carry logos.
The file is fetched once into cache/vehicle_ready and must have the known checksum."""
import hashlib, json, os, struct, urllib.request
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")); KEEP = os.path.join(ROOT, "cache", "vehicle_ready")
READY = {"concept": dict(url="https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/CarConcept/glTF-Binary/CarConcept.glb", sha="c272098089d78c5cd9fd9f24ff50ee8acf8d932c55f2d55fc10adb6c8998966b")}
LOOK = {"Paint 1 Carmine": "S:Paint", "Paint 2 Carmine": "S:Paint2", "Glass": "S:GlassDeep", "Rim1": "S:Rim", "Rim2": "S:RimDark", "Tireside": "S:Tyre", "Tiretread": "S:Tyre", "Brake": "S:Caliper", "Disc": "S:Disc", "Headlight": "S:HeadEmit", "Brakelight": "S:TailLens",
        "Mechanical": "S:Underbody", "Mirror": "S:Chrome", "Hardware": "S:Grille", "Panel Sides": "S:Interior", "Interior 1": "S:Interior", "Interior 2": "S:Seat", "Interior 3 Carmine": "S:Seat", "Floormat": "S:Interior", "Dashboard": "S:Screen", "License": "S:Plate"}
WIDE, WHEEL = .90, .96                                           # the original is 2.2 m wide


def fetch(kind):
    q = READY[kind]; p = os.path.join(KEEP, kind + ".glb"); ok = lambda b: hashlib.sha256(b).hexdigest() == q["sha"]
    if os.path.exists(p) and ok(open(p, "rb").read()):
        return p
    b = urllib.request.urlopen(q["url"], timeout=120).read()
    if not ok(b):
        raise SystemExit(f"{kind}: the file at {q['url']} is not the one that was checked")
    os.makedirs(KEEP, exist_ok=True); open(p + ".new", "wb").write(b); os.replace(p + ".new", p); return p


def nodes(path):
    """(name, material name, V, N, F, matrix of the parent) of every surface, in the file's axes: left, back, up."""
    b = open(path, "rb").read(); n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + n]); B = b[28 + n:]
    def acc(i):
        a = j["accessors"][i]; v = j["bufferViews"][a["bufferView"]]; k = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]; t = np.dtype({5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1", 5120: "i1", 5122: "<i2"}[a["componentType"]])
        o = v.get("byteOffset", 0) + a.get("byteOffset", 0); s = v.get("byteStride", 0) or t.itemsize * k; r = np.lib.stride_tricks.as_strided(np.frombuffer(B, "u1", s * (a["count"] - 1) + t.itemsize * k, o), (a["count"], t.itemsize * k), (s, 1)).copy().view(t); return r / np.iinfo(t).max if a.get("normalized") else r
    out = []
    def walk(i, M, up):
        q = j["nodes"][i]; m = np.eye(4)
        if "matrix" in q:
            m = np.array(q["matrix"], float).reshape(4, 4).T
        else:
            x, y, z, w = q.get("rotation", (0, 0, 0, 1)); m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * q.get("scale", (1, 1, 1)); m[:3, 3] = q.get("translation", (0, 0, 0))
        name = q.get("name") or ""; M2 = M @ m; wheel = name if name.startswith("Wheel") and "mesh" not in q else up
        if "mesh" in q:
            for p in j["meshes"][q["mesh"]]["primitives"]:
                V = acc(p["attributes"]["POSITION"]); N = acc(p["attributes"]["NORMAL"]); L = m if wheel else M2; out.append((name, j["materials"][p["material"]].get("name", "") if "material" in p else "", V @ L[:3, :3].T + L[:3, 3], N @ np.linalg.inv(L[:3, :3]), acc(p["indices"]).reshape(-1, 3).astype(np.int64), wheel, M2))
        for c in q.get("children", []):
            walk(c, M2, wheel)
    for r in j["scenes"][j.get("scene", 0)]["nodes"]:
        walk(r, np.array([[1., 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]]), None)
    return out


def looks(name, mat, x):
    if name == "BodyTurnsignalsRear" or mat == "Signallight":
        return np.where(x > 0, "S:TurnLensR", "S:TurnLensL")
    if mat == "" and name.startswith("Interior"):
        mat = "Interior 1"
    if name.startswith("Interior") and LOOK.get(mat) == "S:Underbody":
        mat = "Interior 1"
    return np.full(len(x), LOOK.get(mat, "S:TrimGloss" if "Taillights" in name else "S:Grille" if "Hood" in name else "S:TrimBlack"))


def concept(want_gaps=False):
    turn = np.array([-1., -1., 1.]); Q = nodes(fetch("concept")); hub = {}; sc = np.array([WIDE, 1., 1.])
    for q in Q:
        if q[5]:
            hub[q[5]] = q[6][:3, 3] if q[1] == "Tireside" else hub.get(q[5], q[6][:3, 3])
    at = {k[5] + ("L" if k.endswith("L") else "R"): p * turn * sc for k, p in hub.items()}; rear = at["RR"][1]; low = .384 * (1 - WHEEL); body, gaps = [], []; wheels = {"F": [], "R": []}
    for name, mat, V, N, F, wheel, _ in Q:
        if name in ("InteriorPedalAccel", "InteriorPedalBrake", "InteriorPedalAccelArm", "InteriorPedalBrakeArm", "InteriorFloormats", "InteriorSteeringEmblem", "Engine", "Axles", "BodyWindshieldWipers"):
            continue
        if wheel:                                               # one front and one rear wheel, the right ones: outside +x
            if not wheel.endswith("R") or "BrakePad" in name:
                continue
            P = V * turn; n = N * turn; P = P * [WIDE, WHEEL, WHEEL]; wheels[wheel[5]].append((P, n, F, looks(name, mat, P[:, 0]))); continue
        P = V * turn * sc - [0, rear, low]; n = N * turn / sc; body.append((P, n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None], F, looks(name, mat, P[F][..., 0].mean(1))))
        if want_gaps and (name.startswith("BodyDoor") and name.endswith("Color1") and "Mirror" not in name or name in ("BodyHood", "BodyRoofPanel")):
            k, idx = np.unique(np.round(P, 4), axis=0, return_inverse=True); f = idx.ravel()[F]; e = np.sort(np.r_[f[:, :2], f[:, 1:], f[:, [2, 0]]], 1); u, c = np.unique(e, axis=0, return_counts=True); u = u[c == 1]
            t = np.linspace(0, 1, 24)[:, None, None]; gaps.append((k[u[:, 0]] * (1 - t) + k[u[:, 1]] * t).reshape(-1, 3))
    if want_gaps:
        return np.concatenate(gaps)
    def one(L):
        b = np.cumsum([0] + [len(q[0]) for q in L]); return tuple(np.concatenate([q[i] + b[k] if i == 2 else q[i] for k, q in enumerate(L)]) for i in range(4))
    w = {}
    for a in "FR":
        w["wheel_" + a] = one([q[:3] + (np.resize(q[3], len(q[2])),) for q in wheels[a]])
    B = one(body); z = .384 * WHEEL; ends = B[0][:, 1]; hubs = {k: [float(p[0]), float(p[1] - rear), z] for k, p in at.items()}
    return dict(body=B, **w), dict(WB=float(at["FR"][1] - rear), RF=z, RR=z, wheels=hubs, L=float(np.ptp(ends)), W=float(np.ptp(B[0][:, 0])), H=float(B[0][:, 2].max()), heads=[.65, float(ends.max()) - .35, .66], group="super")


def source(kind):
    return {"concept": concept}[kind]()


def seams(kind):
    from scipy.spatial import cKDTree
    t = cKDTree({"concept": concept}[kind](True)); return [lambda P, N: t.query(P)[0]]
