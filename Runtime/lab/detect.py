"""Finds faults in one lab capture (see capture.gd). Geometry is ray traced from the dump, so each fault has an object name and world coordinates.

    python3 Runtime/lab/detect.py cache/lab/<run>          # writes <run>/defects.json and <run>/crops/*.jpg
Every check here is proved on the planted faults of selftest/ (python3 Runtime/lab/lab.py selftest)."""
import json, os, re, sys
import numpy as np
np.seterr(invalid="ignore", divide="ignore")
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

UP = np.array([0, 1, 0.])
JAG = .21            # px; measured: 4x multisampling on textured walls 0.17, one sample per pixel 0.29


class Scene:
    """Triangles of one geometry dump, with an instance and a material number each."""
    def __init__(s, run, geo, near=None, shown_only=True):
        idx = json.load(open(f"{run}/meshes.json")); raw = np.memmap(f"{run}/meshes.bin", np.uint8, "r") if os.path.getsize(f"{run}/meshes.bin") else np.zeros(0, np.uint8); s.inst = json.load(open(f"{run}/{geo}")); s.mats = []
        P, U, I, M, C = [], [], [], [], []; cache = {}
        def surf(e):
            k = e["vo"]
            if k not in cache:
                v = np.frombuffer(raw[e["vo"]:e["vo"] + e["v"] * 12].tobytes(), np.float32).reshape(-1, 3); i = np.frombuffer(raw[e["io"]:e["io"] + e["i"] * 4].tobytes(), np.int32) if "i" in e else np.arange(len(v))
                u = np.frombuffer(raw[e["uo"]:e["uo"] + e["v"] * 8].tobytes(), np.float32).reshape(-1, 2) if "uo" in e else np.full((len(v), 2), np.nan, np.float32); i = i[:len(i) // 3 * 3].reshape(-1, 3)
                _, w = np.unique(np.round(v, 4), axis=0, return_inverse=True); w = w.ravel()[i]; n = w.max() + 1 if len(w) else 0
                c = connected_components(coo_matrix((np.ones(2 * len(w)), (np.r_[w[:, 0], w[:, 0]], np.r_[w[:, 1], w[:, 2]])), shape=(n, n)), False)[1][w[:, 0]] if len(w) else np.zeros(0, int); cache[k] = v[i], u[i], c
            return cache[k]
        comp = 0
        for j, g in enumerate(s.inst):
            if g["mesh"] < 0 or (shown_only and not g.get("shown", True)): continue
            base = []; k0 = 0
            for q, e in enumerate(idx[g["mesh"]]["surfaces"]):
                if not e or not e["v"]: continue
                v, u, c = surf(e); s.mats.append(dict(g["mats"][q] if q < len(g["mats"]) else {"type": "none"}, inst=j)); base.append((v, u, c + k0, len(s.mats) - 1)); k0 += int(c.max()) + 1 if len(c) else 0
            for x in g["xf"]:
                x = np.array(x, float).reshape(3, 4)
                for v, u, c, m in base:
                    p = v @ x[:, :3].T + x[:, 3]
                    if near is not None and len(p):
                        lo, hi = p.min(1), p.max(1); d = np.linalg.norm(np.clip(near[0], lo, hi) - near[0], axis=1); k = d < near[1]; p, u2, c2 = p[k], u[k], c[k]
                    else: u2, c2 = u, c
                    # a mirrored transform turns the winding round
                    if np.linalg.det(x[:, :3]) < 0: p, u2 = p[:, ::-1], u2[:, ::-1]
                    P.append(p); U.append(u2); I.append(np.full(len(p), j)); M.append(np.full(len(p), m)); C.append(c2 + comp)
                comp += k0
        ag = {}
        for j, g in enumerate(s.inst):
            if g.get("agent"): ag[j] = g["agent"]
        cat = lambda a, d: np.concatenate(a) if a else np.zeros(d)
        s.P, s.U, s.I, s.M, s.C = cat(P, (0, 3, 3)), cat(U, (0, 3, 2)), cat(I, 0).astype(int), cat(M, 0).astype(int), cat(C, 0).astype(int)
        for k, a in enumerate(sorted(set(ag.values()))): s.C[np.isin(s.I, [j for j in ag if ag[j] == a])] = comp + k          # a vehicle is one piece
        n = np.cross(s.P[:, 2] - s.P[:, 0], s.P[:, 1] - s.P[:, 0]); s.area = np.linalg.norm(n, axis=1) / 2; s.N = n / np.maximum(2 * s.area, 1e-12)[:, None]        # the engine's front faces wind clockwise
        s.double = np.array([m.get("cull", 0) == 2 or m.get("alpha", 0) > 0 for m in s.mats] or [False])
        from embreex import rtcore_scene; from embreex.mesh_construction import TriangleMesh
        s.o = near[0] if near is not None else np.zeros(3); s.rt = rtcore_scene.EmbreeScene()
        if len(s.P): TriangleMesh(s.rt, (s.P - s.o + s.N[:, None] * (s.I * .61803 % 1 * 5e-4)[:, None, None]).astype(np.float32))        # objects are pushed out by under 0.5 mm each, so that surfaces in one plane do not tie

    def ray(s, o, d):
        """distance (inf = nothing), triangle, barycentric uv"""
        o, d = np.broadcast_arrays(np.asarray(o, float), np.asarray(d, float)); r = s.rt.run((o - s.o).astype(np.float32), d.astype(np.float32), output=True); k = r["primID"]; t = np.where(k >= 0, r["tfar"], np.inf); return t, k, np.stack([r["u"], r["v"]], -1)

    def name(s, i): return re.sub(r"@(\w+?)(3D)?@(\d+)", r"\1", s.inst[i]["path"].removeprefix("/root/"))


def cam_rays(f, w=640):
    W, H = f["size"]; h = round(w * H / W); x = np.array(f["camera"]).reshape(3, 4); t = np.tan(np.radians(f["fov"]) / 2); k = t / (W / 2 if f["keep_width"] else H / 2)
    px, py = (np.arange(w) + .5) * W / w, (np.arange(h) + .5) * H / h; X, Y = np.meshgrid((px - W / 2) * k, (H / 2 - py) * k); d = np.stack([X, Y, -np.ones_like(X)], -1); d /= np.linalg.norm(d, axis=-1, keepdims=True); return x[:, 3], d @ x[:, :3].T


def project(f, p):
    W, H = f["size"]; x = np.array(f["camera"]).reshape(3, 4); q = (p - x[:, 3]) @ x[:, :3]; k = np.tan(np.radians(f["fov"]) / 2) / (W / 2 if f["keep_width"] else H / 2); z = -q[..., 2]; z = np.where(z > .01, z, np.nan); return np.stack([W / 2 + q[..., 0] / z / k, H / 2 - q[..., 1] / z / k], -1), z


def by_design(kind, a, text):
    """Parts that belong together are no fault: trunk and crown or two detail levels of plants, far and near part of one house front, parts of one parked car. Loose plant and car parts cannot be judged by touch alone, so floating is not reported for them."""
    m = re.search(r"(?:is inside|and) (\S+)", text); b = m[1] if m else ""; top = lambda n: "plants" if n.startswith("NatureField") else re.sub(r"(/Node)*/MeshInstance$", "", n) if "/Cast/" in n else n.rsplit("/", 1)[0] if "/fx_" in n else n
    if kind == "floating": return a.startswith("NatureField") or "/Cast/" in a
    return kind in ("intersect", "zfight") and bool(b) and top(a) == top(b) and (a.startswith("NatureField") or "/Cast/" in a or "/fx_" in a)


def owner(kind, name=""):
    n = name.lower()
    if n.startswith("naturefield"): return "nature"
    if "/cast/" in n: return "cast"
    if "/fx_" in n: return "facades"
    if "/f_" in n: return "streets"
    if any(k in n for k in ("ocean", "water", "sea", "wave", "foam")): return "ocean"
    if any(k in n for k in ("porsche", "hero", "vehicle", "wheel", "hero_car", "car_", "traffic_")): return "vehicle"
    if any(k in n for k in ("traffic", "agent", "director")): return "director"
    return {"collision": "director", "stuck": "director", "teleport": "director", "crushed": "runtime", "blown": "runtime", "banding": "runtime", "flicker": "runtime", "pop": "runtime", "jagged": "runtime", "stairs": "runtime", "edge shimmer": "runtime", "camera": "runtime", "tone": "runtime"}.get(kind, "worldgen")


class Report:
    def __init__(s, run, meta): s.run, s.meta, s.rows, s.origin, s.numbers = run, meta, [], np.zeros(3), {}; os.makedirs(run + "/crops", exist_ok=True)
    def add(s, shot, kind, text, sev, pos=None, box=None, obj="", img=None, value=None):
        r = dict(shot=shot, kind=kind, severity=round(float(min(10, sev)), 1), text=text, object=obj, pos=[round(float(v), 2) for v in np.asarray(pos) + s.origin] if pos is not None else None, box=[int(v) for v in box] if box is not None else None, value=value, owner=owner(kind, obj))
        if img is not None:
            a = Image.open(f"{s.run}/{img}").convert("RGB"); f = f"crops/{shot}_{kind}_{len(s.rows):03d}.jpg"
            if box is not None:
                x0, y0, x1, y1 = box; m = max(60, .5 * max(x1 - x0, y1 - y0)); d = ImageDraw.Draw(a); d.rectangle((x0 - 2, y0 - 2, x1 + 2, y1 + 2), outline=(255, 40, 40), width=2); a = a.crop((int(max(0, x0 - m)), int(max(0, y0 - m)), int(min(a.width, x1 + m)), int(min(a.height, y1 + m))))
            a.thumbnail((900, 900)); a.save(f"{s.run}/{f}", quality=88); r["crop"] = f; r["frame"] = img
        s.rows.append(r)


def blobs(mask, least):
    l, n = ndi.label(mask, np.ones((3, 3))); a = np.bincount(l.ravel(), minlength=n + 1)
    return [(l == k, sl, a[k]) for k, sl in enumerate(ndi.find_objects(l), 1) if a[k] >= least]


def boxof(sl, sc): return sl[1].start * sc, sl[0].start * sc, sl[1].stop * sc, sl[0].stop * sc


def geometry(R, sh, S, f, img):
    """Checks that need the scene: materials, holes, clipping, z-fighting, stretching, repetition, floating, intersecting, road steps, flat areas."""
    sid = sh["id"]; w = 640; sc = f["size"][0] / w; o, D = cam_rays(f, w); h = D.shape[0]; d = D.reshape(-1, 3); t, k, bc = S.ray(np.broadcast_to(o, d.shape), d); hit = k >= 0; T = t.reshape(h, w); K = k.reshape(h, w); H = K >= 0
    I = np.where(H, S.I[K], -1) if len(S.I) else np.full((h, w), -1); P = o + D * np.where(H, T, 0)[..., None]; N = S.N[K] * H[..., None] if len(S.I) else np.zeros((h, w, 3)); face = (N * D).sum(-1)
    back = H & (face > 0) & ~S.double[S.M[K]]; pic = np.asarray(Image.open(f"{R.run}/{img}").convert("RGB"), np.float32); Y = pic @ np.array([.2126, .7152, .0722], np.float32)
    # camera inside or against something
    g = np.random.default_rng(1).normal(size=(600, 3)); g /= np.linalg.norm(g, axis=1, keepdims=True); tt, kk, _ = S.ray(np.broadcast_to(o, g.shape), g); q = tt < .25
    inside = (kk >= 0) & ((S.N[kk] * g).sum(-1) > 0) & ~S.double[S.M[kk]] if len(S.I) else q
    if q.any(): j = np.argmin(tt); R.add(sid, "camera", f"camera {tt[j] * 100:.0f} cm from {S.name(S.I[kk[j]])}", 8, o, obj=S.name(S.I[kk[j]]), img=img)
    elif inside.mean() > .6: j = np.bincount(S.I[kk[inside]]).argmax(); R.add(sid, "camera", f"camera is inside {S.name(j)}", 10, o, obj=S.name(j), img=img)
    # sky or inner faces where ground must be
    radius = .8 * sh.get("radius", 600); gy = S.ray(o[None], -UP[None])[0][0]; low = (D[..., 1] < -.004) & ((gy if np.isfinite(gy) else 2.) / np.maximum(-D[..., 1], 1e-6) < radius)
    for m, sl, a in blobs((low & ~H), 6)[:12]:
        y, x = np.argwhere(m).mean(0).astype(int); p = o + D[y, x] * (gy if np.isfinite(gy) else 2.) / max(-D[y, x, 1], 1e-3); R.add(sid, "hole", f"nothing under the horizon: {a * sc * sc:.0f} px of background where ground should be", 5 + a / 400, p, boxof(sl, sc), img=img, value=float(a))
    for m, sl, a in blobs(back, 40)[:12]:
        j = np.bincount(I[m]).argmax(); y, x = np.argwhere(m)[len(np.argwhere(m)) // 2]; R.add(sid, "hole", f"seen from behind: {a * sc * sc:.0f} px of {S.name(j)} are back faces and are not drawn", 4 + a / 1500, P[y, x], boxof(sl, sc), S.name(j), img, float(a))
    if not len(S.I): return P, H, I
    # materials: none, missing shader, or one flat colour on a large area
    MI = np.where(H, S.M[K], -1)
    for mi, a in zip(*np.unique(MI[H], return_counts=True)):
        m = S.mats[mi]; j = m["inst"]; share = a / H.size; sel = MI == mi; sl = ndi.find_objects(sel.astype(int))[0]; p = np.median(P[sel], 0)
        missing = m["type"] == "none" or m.get("shader") == "MISSING" or (m["type"] == "PlaceholderMaterial"); tx = [v for v in m.get("textures", {}).values()]; flat = (m["type"].endswith("Material3D") and not m.get("tex")) or (tx and not any(tx))
        if missing and a > 8: R.add(sid, "material", f"{S.name(j)}: no material (engine default)", 7 + 60 * share, p, boxof(sl, sc), S.name(j), img, float(share))
        elif flat and share > .004 and not m.get("emission"): R.add(sid, "material", f"{S.name(j)}: one flat colour without any texture on {100 * share:.1f} % of the picture", 3 + 25 * share, p, boxof(sl, sc), S.name(j), img, float(share))
    # z-fighting: a second, nearly parallel surface right behind the first
    eps = np.maximum(.0014, 2e-5 * T) / np.maximum(np.abs(face), .03); oo = o + d * (np.where(hit, t, 0) - .002)[:, None]; t2 = np.full(len(d), np.inf); k2 = np.full(len(d), -1); cur = np.where(hit, t, 0) + 2e-5
    for _ in range(3):
        tn, kn, _ = S.ray(o + d * cur[:, None], d); ab = cur + tn; new = hit & (kn >= 0) & (kn != k) & (k2 < 0) & (S.I[kn] != S.I[k]); t2[new], k2[new] = ab[new], kn[new]; cur = np.where(np.isfinite(ab), ab + 2e-5, cur)
    z = (k2 >= 0) & (k2 >= 0) & (np.nan_to_num(np.abs(t2 - np.where(hit, t, 0)), posinf=9) < eps.ravel()) & (np.abs((S.N[k2] * S.N[k]).sum(-1)) > .999) & (np.abs(face.ravel()) > .03) & (T.ravel() < 250); z = z.reshape(h, w); K2 = k2.reshape(h, w)
    for m, sl, a in blobs(z, 25)[:12]:
        i1, i2 = np.bincount(I[m]).argmax(), np.bincount(S.I[K2[m]]).argmax(); R.add(sid, "zfight", f"{S.name(i1)} and {S.name(i2)} lie in the same plane (under {1000 * np.median(np.abs(t2 - t).reshape(h, w)[m]) + .1:.1f} mm apart)", 5 + a / 800, np.median(P[m], 0), boxof(sl, sc), S.name(i1), img, float(a))
    # texture stretching: ratio of the two texture scales on the surface, and texels per metre near by
    e1, e2 = S.P[:, 1] - S.P[:, 0], S.P[:, 2] - S.P[:, 0]; u1, u2 = S.U[:, 1] - S.U[:, 0], S.U[:, 2] - S.U[:, 0]; l1 = np.linalg.norm(e1, axis=1); a1 = e1 / np.maximum(l1, 1e-9)[:, None]; x2 = (e2 * a1).sum(1); y2 = np.linalg.norm(e2 - x2[:, None] * a1, axis=1); y2 = np.maximum(y2, 1e-9)
    J = np.stack([np.stack([u1[:, 0] / np.maximum(l1, 1e-9), u1[:, 1] / np.maximum(l1, 1e-9)], -1), np.stack([(u2[:, 0] - u1[:, 0] * x2 / np.maximum(l1, 1e-9)) / y2, (u2[:, 1] - u1[:, 1] * x2 / np.maximum(l1, 1e-9)) / y2], -1)], -1)      # d uv / d metre
    textured = np.array([bool(m.get("tex")) and not m.get("triplanar") for m in S.mats]); us = np.array([m.get("uv_scale", [1, 1]) for m in S.mats], float); J = J * us[S.M][:, :, None]; q = (J ** 2).sum((1, 2)); de = np.abs(np.linalg.det(np.nan_to_num(J))); r = np.sqrt(np.maximum(q * q / 4 - de * de, 0)); s1, s2 = np.sqrt(q / 2 + r), np.sqrt(np.maximum(q / 2 - r, 0)); ratio = np.where(np.isfinite(q), s1 / np.maximum(s2, 1e-9), 0)
    RA = np.where(H & textured[S.M[K]], ratio[K], 0)
    for j in np.unique(I[RA > 5]):
        m = (I == j) & (RA > 5); a = m.sum()
        if a > 60: R.add(sid, "stretch", f"{S.name(j)}: texture stretched {np.median(np.minimum(RA[m], 999)):.0f} times more in one direction", 4 + a / 1500, np.median(P[m], 0), boxof(ndi.find_objects(m.astype(int))[0], sc), S.name(j), img, float(np.median(RA[m])))
    # texels per metre near the camera
    tw = np.array([m.get("tex", {}).get("w", 0) if isinstance(m.get("tex"), dict) else 0 for m in S.mats], float); dens = np.where(H & textured[S.M[K]], np.nan_to_num(s2[K]) * tw[S.M[K]], np.inf); need = f["size"][0] / 2 / np.tan(np.radians(f["fov"] / 2)) / np.maximum(T, .5)        # picture pixels per metre
    blur = H & (dens * 4 < need) & (RA <= 5)
    for j in np.unique(I[blur]):
        m = blur & (I == j); a = m.sum()
        if a > 1200: R.add(sid, "blurry", f"{S.name(j)}: {np.median(dens[m]):.0f} texels per metre where the picture has {np.median(need[m]):.0f} pixels per metre", 3 + a / 8000, np.median(P[m], 0), boxof(ndi.find_objects(m.astype(int))[0], sc), S.name(j), img, float(np.median(dens[m])))
    # visible repetition: how much of the fine tone is explained by the place inside the texture tile, over many tiles
    pix = np.asarray(Image.fromarray(Y).resize((w, h), Image.BOX)); hp = pix - ndi.gaussian_filter(pix, 6); b = bc.reshape(h, w, 2); uvh = S.U[K, 0] * (1 - b.sum(-1))[..., None] + S.U[K, 1] * b[..., :1] + S.U[K, 2] * b[..., 1:]; uvh = uvh * us[S.M[K]]
    for mi in np.unique(MI[H & textured[S.M[K]]]):
        # tile must be several pixels large in the picture, otherwise nobody can see the repeat
        m = (MI == mi) & H & (np.nan_to_num(s1[K]) * 1.0 > 0) & (need / sc / np.maximum(s1[K], 1e-6) > 24)
        if m.sum() < 3000: continue
        uv = uvh[m]; tile = np.floor(uv).astype(int); nt = len(np.unique(tile, axis=0))
        if nt < 6: continue
        fr = ((uv - tile) * 24).astype(int).clip(0, 23); b_ = fr[:, 0] * 24 + fr[:, 1]; v = hp[m]; cnt = np.bincount(b_, minlength=576); mean = np.bincount(b_, v, 576) / np.maximum(cnt, 1); ok = cnt[b_] >= 6
        if ok.sum() < 2000: continue
        vv = v[ok]; res = vv - mean[b_[ok]]; tot = ((vv - vv.mean()) ** 2).sum(); r2 = 1 - (res ** 2).sum() / max(tot, 1e-6); adj = 1 - (1 - r2) * (len(vv) - 1) / max(len(vv) - (cnt >= 6).sum() - 1, 1)
        if adj > .3 and vv.std() > 1.2: j = S.mats[mi]["inst"]; R.add(sid, "repeat", f"{S.name(j)}: the same texture tile shows {nt} times ({100 * adj:.0f} % of the fine pattern repeats exactly)", 3 + 4 * adj + min(nt, 60) / 30, np.median(P[m], 0), boxof(ndi.find_objects(m.astype(int))[0], sc), S.name(j), img, float(adj))
    # flat areas: no texture at all in the picture over more than 2 % of it (not the sky)
    n = 8; hh, ww = Y.shape[0] // n, Y.shape[1] // n; tl = Y[:hh * n, :ww * n].reshape(hh, n, ww, n).std((1, 3)); Hs = np.asarray(Image.fromarray(H).resize((ww, hh), Image.NEAREST)); Is = np.asarray(Image.fromarray(I.astype(np.int32)).resize((ww, hh), Image.NEAREST)); lum = Y[:hh * n, :ww * n].reshape(hh, n, ww, n).mean((1, 3))
    for m, sl, a in blobs((tl < .7) & Hs & (lum > 8), .02 * hh * ww)[:8]:
        j = np.bincount(Is[m]).argmax(); y, x = np.argwhere(m)[len(np.argwhere(m)) // 2]; yy, xx = min(h - 1, int((y + .5) * h / hh)), min(w - 1, int((x + .5) * w / ww)); R.add(sid, "flat", f"{100 * a / hh / ww:.1f} % of the picture on {S.name(j)} has no visible detail at all", 3 + 40 * a / hh / ww, P[yy, xx], boxof(sl, n), S.name(j), img, float(a / hh / ww))
    return P, H, I


def objects(R, sh, S, f, img, reach=90):
    """Floating and intersecting pieces: every connected piece of mesh up to 12 m, near the camera."""
    sid = sh["id"]; o = np.array(f["camera"]).reshape(3, 4)[:, 3]
    if not len(S.I): return
    n = S.C.max() + 1; lo, hi = np.full((n, 3), np.inf), np.full((n, 3), -np.inf); np.minimum.at(lo, S.C, S.P.min(1)); np.maximum.at(hi, S.C, S.P.max(1)); size = hi - lo; ctr = (lo + hi) / 2; ok = np.isfinite(lo[:, 0]) & (size.max(1) < 12) & (size.max(1) > .15) & (np.linalg.norm(ctr - o, axis=1) < reach)
    order = np.argsort(S.C, kind="stable"); start = np.searchsorted(S.C[order], np.arange(n + 1)); g = np.random.default_rng(3); ids = np.flatnonzero(ok); g.shuffle(ids); ids = ids[:20000]
    PT, NR, CI = [], [], []
    for c in ids:                                        # points on each piece: corners pulled slightly in, and centres
        tr = order[start[c]:start[c + 1]]; tr = tr[g.permutation(len(tr))[:24]] if len(tr) > 24 else tr; b = np.r_[g.dirichlet([.35] * 3, len(tr)), np.full((len(tr), 3), 1 / 3)]; tr = np.r_[tr, tr]; PT.append((S.P[tr] * b[..., None]).sum(1)); NR.append(S.N[tr]); CI.append(np.full(len(tr), c))
    if not PT: return
    PT, NR, CI = map(np.concatenate, (PT, NR, CI)); touch = np.zeros(n, bool); gap = np.full(n, np.inf)
    # parts of one merged mesh (a tile of houses): the maker sets panes back and lets parts run into each other, so they only float when nothing of the mesh is within 0.6 m, and overlaps inside it do not count
    ilo, ihi = np.full((len(S.inst), 3), np.inf), np.full((len(S.inst), 3), -np.inf); np.minimum.at(ilo, S.I, S.P.min(1)); np.maximum.at(ihi, S.I, S.P.max(1)); merged = (ihi - ilo).max(1) > 30; ci = np.zeros(n, int); ci[S.C] = S.I; near_ = np.where(merged[ci[CI]], .6, .06)
    def other(o_, d_, reach_):
        """nearest hit on another piece, starting 1 cm inside so that exact contact counts"""
        d_ = np.broadcast_to(d_, o_.shape); cur = np.full(len(o_), -.01); best = np.full(len(o_), np.inf); open_ = np.ones(len(o_), bool)
        for _ in range(4):
            t, k, _b = S.ray(o_ + d_ * cur[:, None], d_); ab = cur + t; new = open_ & (k >= 0) & (S.C[k] != CI); best[new] = ab[new]; open_ &= (k >= 0) & ~new; cur = np.where(open_, ab + 2e-5, cur)
            if not open_.any(): break
        return best
    for sgn in (1, -1): np.logical_or.at(touch, CI, other(PT, NR * sgn, .6) < near_)       # something else within 6 cm along the surface normal, either way
    for d in (-UP, UP, *np.eye(3)[[0, 2]], *-np.eye(3)[[0, 2]]):
        t = other(PT, d, .6); np.logical_or.at(touch, CI, t < near_)
        if d[1] < 0: np.minimum.at(gap, CI, np.where(t > .06, t, 0))
    bury = np.zeros((n, 2))                              # share of points inside another closed piece (sideways rays, so the ground does not count)
    ins = np.zeros(len(PT), int); who = np.full(len(PT), -1)
    for d in (*np.eye(3)[[0, 2]], *-np.eye(3)[[0, 2]]):
        cur = PT - NR * 1e-3; t, k, _ = S.ray(cur, np.broadcast_to(d, cur.shape))
        for _ in range(2):
            same = (k >= 0) & (S.C[k] == CI); tn, kn, _ = S.ray(cur + d * (np.where(same, t, 0) + 1e-3)[:, None], np.broadcast_to(d, cur.shape)); k = np.where(same, kn, k); t = np.where(same, t + tn + 1e-3, t)
        b = (k >= 0) & (S.C[k] != CI) & ~((S.I[k] == ci[CI]) & merged[ci[CI]]) & ((S.N[k] @ d) > .05) & ~S.double[S.M[k]]; ins += b; who = np.where(b, S.C[k], who)
    inside = ins >= 3; np.add.at(bury[:, 0], CI, inside); np.add.at(bury[:, 1], CI, 1)
    first = {}
    for c in ids:
        j = S.I[order[start[c]]]; nm = S.name(j); s_ = size[c].max(); pp, z = project(f, np.array([[x, y, q] for x in (lo[c, 0], hi[c, 0]) for y in (lo[c, 1], hi[c, 1]) for q in (lo[c, 2], hi[c, 2])])); W, H_ = f["size"]
        vis = np.isfinite(pp).all() and pp[:, 0].min() < W and pp[:, 0].max() > 0 and pp[:, 1].min() < H_ and pp[:, 1].max() > 0
        if vis: q = ctr[c] - o; L = np.linalg.norm(q); vis = S.ray(o[None], q[None] / L)[0][0] > L - s_
        bx = np.r_[pp.min(0).clip(0), np.minimum(pp.max(0), (W, H_))] if vis else None
        share = bury[c, 0] / max(bury[c, 1], 1)
        if merged[j] and 'ground' in nm.lower(): continue                       # sheets of ground are the ground
        if merged[j] and not touch[c] and ((lo < hi[c] + .06) & (hi > lo[c] - .06)).all(1).sum() > 1: continue       # thin rails and posts that the probes miss
        if not touch[c] and gap[c] > .06: first.setdefault(("floating", nm), []).append((s_, c, bx, f"{nm}: touches nothing, " + (f"{gap[c]:.2f} m above what is below it" if np.isfinite(gap[c]) else "nothing at all below it")))
        elif .15 < share < .97 and size[c].min() > .1: first.setdefault(("intersect", nm), []).append((s_, c, bx, f"{nm}: {100 * share:.0f} % of its surface is inside {S.name(S.I[order[start[np.bincount(who[(CI == c) & inside]).argmax()]]])}"))
    for (kind, nm), L in first.items():
        L.sort(key=lambda r: (r[2] is None, -r[0])); s_, c, bx, tx = L[0]; more = f" (and {len(L) - 1} more pieces of the same object)" if len(L) > 1 else ""; R.add(sid, kind, tx + more, (4 if kind == "floating" else 3) + min(s_, 3) + (1 if bx is not None else 0) + min(2, np.log10(len(L))), ctr[c], bx, nm, img if bx is not None else None, len(L))


def road(R, sh, S, f, img):
    """Steps and gaps along the driving line: the route from the runtime if it gives one, else straight ahead of the camera."""
    sid = sh["id"]; path = sh.get("path"); o, D = cam_rays(f, 64)
    if path: q = np.array(path)[:, :3]; s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; ss = np.arange(0, s[-1], .1); c = np.stack([np.interp(ss, s, q[:, i]) for i in range(3)], -1); t = np.gradient(c, axis=0)
    else: x = np.array(f["camera"]).reshape(3, 4); d = -x[:, 2] * [1, 0, 1]; d /= max(np.linalg.norm(d), 1e-6); c = o + d * np.arange(0, 60, .1)[:, None]; t = np.broadcast_to(d, c.shape)
    side = np.cross(t, UP); side /= np.maximum(np.linalg.norm(side, axis=1), 1e-9)[:, None]; bad = {}
    for u in (-.8, 0, .8):
        p = c + side * u; y0 = p[:, 1] + (1.0 if path else 0); q = p.copy(); q[:, 1] = y0; tt, kk, _ = S.ray(q, np.broadcast_to(-UP, q.shape)); agent = np.array([bool(S.inst[i].get("agent")) for i in S.I[kk]]) & (kk >= 0) if len(S.I) else np.zeros(len(tt), bool); y = np.where(agent, np.nan, y0 - tt); dy = np.diff(y)
        if not path:                                      # stop at the first wall
            e = np.flatnonzero(dy > 1.); y = y[:e[0] + 1] if len(e) else y; dy = np.diff(y)
        base = y[np.isfinite(y)]
        if not len(base): continue
        gapm = ~np.isfinite(np.where(agent[:len(y)], 0, y)) | (np.nan_to_num(y, nan=base[0]) < np.median(base) - 1.5 if not path else False); l, n = ndi.label(gapm)
        for sl in ndi.find_objects(l): i = sl[0].start; bad.setdefault(("hole", int(i / 20)), []).append((u, i, (sl[0].stop - i) * .1))
        for i in np.flatnonzero((np.abs(dy) > .025) & (np.abs(dy) < 1.)): bad.setdefault(("roadstep", int(i / 5)), []).append((u, i, dy[i]))
    for (kind, _), L in bad.items():
        if len(L) < 2: continue
        i = L[0][1]; v = max((l[2] for l in L), key=abs); p = c[i].copy(); p[1] -= S.ray(p[None], -UP[None])[0][0] if np.isfinite(S.ray(p[None], -UP[None])[0][0]) else 0; uv, z = project(f, p); W, H = f["size"]; bx = (uv[0] - 60, uv[1] - 25, uv[0] + 60, uv[1] + 25) if np.isfinite(uv).all() and 0 < uv[0] < W and 0 < uv[1] < H else None
        R.add(sid, kind, f"road surface missing for {v:.1f} m on the driving line" if kind == "hole" else f"step of {100 * v:.0f} cm on the driving line", 9 if kind == "hole" else 4 + min(4, abs(v) * 30), p, bx, img=img if bx else None, value=float(v))


def warp_checks(R, sh, S, F, kind, run):
    """Frames of a frozen world. Same camera: any change is flicker. Moving camera: what is left after moving the picture by the known geometry is a pop, flicker or shimmer."""
    sid = sh["id"]
    if len(F) < 3: return
    w = 640; A = [ndi.gaussian_filter(np.asarray(Image.open(f"{run}/{f['file']}").convert("L"), np.float32), .7) for f in F]; W, H = F[0]["size"]; h = round(w * H / W); sc = W / w; E = []; acc = []
    for a, b, fa, fb in zip(A[:-1], A[1:], F[:-1], F[1:]):
        o, D = cam_rays(fb, w); t, k, _ = S.ray(np.broadcast_to(o, D.shape).reshape(-1, 3), D.reshape(-1, 3)); t = np.where(np.isfinite(t), t, 5e4).reshape(h, w); p = o + D * t[..., None]; uv, z = project(fa, p); oa = np.array(fa["camera"]).reshape(3, 4)[:, 3]; dd = p - oa; L = np.linalg.norm(dd, axis=-1); ta, _, _ = S.ray(np.broadcast_to(oa, dd.shape).reshape(-1, 3), (dd / L[..., None]).reshape(-1, 3)); vis = (np.minimum(ta.reshape(h, w), 5e4) > L * .99 - .05)
        y, x = np.mgrid[0:h, 0:w]; yb, xb = (y + .5) * H / h - .5, (x + .5) * sc - .5; cur = ndi.map_coordinates(b, [yb, xb], order=1); lo = hi = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                v = ndi.map_coordinates(a, [np.nan_to_num(uv[..., 1], nan=-99) - .5 + dy, np.nan_to_num(uv[..., 0], nan=-99) - .5 + dx], order=1, cval=np.nan); lo = v if lo is None else np.fmin(lo, v); hi = v if hi is None else np.fmax(hi, v)
        e = np.where(vis, np.maximum(cur - hi, 0) + np.maximum(lo - cur, 0), 0); e = np.nan_to_num(e); jump = ndi.binary_dilation(np.abs(ndi.maximum_filter(t, 3) / np.maximum(ndi.minimum_filter(t, 3), .1)) > 1.1, iterations=1); E.append(np.where(jump, 0, e)); acc.append((t, k.reshape(h, w)))
    E = np.stack(E); big = E > 9; count = big.sum(0); seen = np.zeros((h, w), bool)
    for m, sl, a in sorted(blobs(ndi.binary_closing(count >= 1, iterations=1), 45), key=lambda r: -r[2])[:14]:
        fr = np.flatnonzero([(E[i][m] > 9).mean() > .2 for i in range(len(E))]); amp = np.percentile(E[:, m].max(0), 80); solid = (ndi.uniform_filter(big.any(0).astype(float), 5)[m] > .7).mean()
        if solid < .25 or not len(fr): continue
        t, k = acc[int(fr[0])]; q = k[m]; q = q[q >= 0]; o, D = cam_rays(F[int(fr[0]) + 1], w); j = np.bincount(S.I[q]).argmax() if len(q) else -1; nm = S.name(j) if j >= 0 else "sky"; y, x = np.argwhere(m)[len(np.argwhere(m)) // 2]; p = o + D[y, x] * min(t[y, x], 5000); kd = "pop" if len(fr) == 1 and kind == "drive" else "flicker"
        R.add(sid, kd, (f"something at {nm} changes in one frame ({fr[0]} to {fr[0] + 1}) by {amp:.0f} levels" if kd == "pop" else f"something at {nm} flickers by {amp:.0f} levels in {len(fr)} of {len(E)} steps") + (" while the camera and the world stand still" if kind == "still" else " while only the camera moves"), 4 + min(3, a / 1500) + min(3, amp / 30), p, boxof(sl, sc), nm, F[int(fr[0]) + 1]["file"], float(amp)); seen |= m
    fine = float((E[:, (E.max(0) > 0)] > 4).mean()) if (E > 0).any() else 0.; share = float((np.where(seen, 0, E) > 4).mean())
    if share > .01:
        m = np.where(seen, 0, (E > 4).mean(0)); y, x = np.unravel_index(np.argmax(ndi.uniform_filter(m, 41)), m.shape); t, k = acc[0]; j = S.I[k[y, x]] if k[y, x] >= 0 else -1; o, D = cam_rays(F[1], w)
        R.add(sid, "shimmer", f"{100 * share:.1f} % of the picture sparkles by more than 4 levels per frame, worst at {S.name(j) if j >= 0 else 'sky'}", 2 + min(5, 60 * share), o + D[y, x] * min(t[y, x], 5000), ((x - 60) * sc, (y - 60) * sc, (x + 60) * sc, (y + 60) * sc), S.name(j) if j >= 0 else "", F[1]["file"], share)
    return share


def jagged(Y, on=None, n=36):
    """Fine wobble of long straight slanted edges around their own line, in pixels (median), and how many edges were found. `on`: only where the model itself has an edge, which is exactly straight, so all wobble is the renderer's."""
    out = []
    for A, B in ((Y, on), (Y.T, on.T if on is not None else None)):
        A = np.pad(A, ((0, 0), (8, 8)), "edge"); d = np.diff(A, axis=1); m = np.abs(d); pk = (m[:, 1:-1] > 12) & (m[:, 1:-1] >= m[:, :-2]) & (m[:, 1:-1] >= m[:, 2:])
        for r in range(0, A.shape[0] - n, 6):
            x = np.flatnonzero(pk[r, 6:-6]) + 7; x = x[(np.abs(A[r, np.minimum(x + 4, A.shape[1] - 1)] - A[r, x - 3]) > 35)].astype(float)
            if not len(x): continue
            sg = np.sign(d[r, x.astype(int)]); pos = np.empty((n, len(x))); ok = np.ones(len(x), bool); pr = x.copy()
            for q in range(n):                              # centre of the brightness step near the last place, row by row
                c = np.clip(np.round(pr).astype(int), 5, d.shape[1] - 6); off = np.arange(-4, 5); w = np.maximum(d[r + q][c[:, None] + off] * sg[:, None], 0); t = w.sum(1); new = c + (w * off).sum(1) / np.maximum(t, 1e-6); ok &= (t > 30) & (np.abs(new - pr) < 1.6); pos[q] = new; pr = np.where(ok, new, pr)
                if B is not None: ok &= B[r + q, np.clip(c - 8, 0, B.shape[1] - 1)]
            if not ok.any(): continue
            P = pos[:, ok]; t = np.arange(n) - (n - 1) / 2; P0 = P - P.mean(0); k = (t[:, None] * P0).sum(0) / (t ** 2).sum(); res = P0 - k * t[:, None]; lowp = ndi.uniform_filter1d(res, 9, axis=0)
            g = (np.abs(k) > .06) & (np.abs(k) < .95) & (lowp.std(0) < .25) & (np.abs(res).max(0) < 1.6); out += (res - lowp)[:, g].std(0).tolist()
    return (float(np.median(out)), len(out)) if len(out) >= 25 else (0., len(out))


# ---- "No pixels, ever": stair steps and shimmer, per kind of thing, at full size
KINDS = [("wing", r"WingHinge", ""), ("car lamps", r"Porsche|hero_car", r"^lamp"), ("car", r"Porsche|hero_car", ""), ("street lamps", r"f_lamp", ""), ("railings", r"rail|fence|balus", ""), ("railings", "", r"rail"), ("palms and leaves", r"NatureField", ""), ("lane paint", r"ground", r"^paint"), ("signs", r"f_sign|f_street_names|f_signal", ""), ("traffic", r"traffic_", ""), ("buildings", r"houses", "")]
HARD, SHIMMER = .55, .01      # share of edges that jump within one pixel; one-frame jumps as a share of the local contrast. Both lie between the drawn-with and drawn-without-smoothing cases of the self-test


def classes(S):
    """Number into KINDS for every material entry of the scene (-1: none)."""
    out = []
    for m in S.mats:
        n = S.name(m["inst"]) + " " + str(S.inst[m["inst"]].get("agent", "")); q = m.get("name") or os.path.basename(m.get("path") or "") or os.path.basename(m.get("shader") or "")
        out.append(next((i for i, (_, a, b) in enumerate(KINDS) if re.search(a, n) and re.search(b, q)), -1))
    return np.array(out or [-1])


def hard(Y, on):
    """Share of strong brightness edges that jump within a single pixel (1 = no smoothing), and how many were found."""
    n = k = 0
    for A, B in ((Y, on), (Y.T, on.T)):
        d = np.abs(np.diff(A, axis=1)); full = ndi.maximum_filter1d(A, 6, axis=1)[:, 1:] - ndi.minimum_filter1d(A, 6, axis=1)[:, 1:]; e = B[:, 1:] & (d >= ndi.maximum_filter1d(d, 5, axis=1)) & (full > 45); n += int(e.sum()); k += int((d[e] > .88 * full[e]).sum())
    return k / max(n, 1), n


def spike(a, b, c):
    """What is in one frame only: b lies outside both neighbours, by how many levels."""
    u, v = b - a, b - c; return np.where(u * v > 0, np.minimum(np.abs(u), np.abs(v)), 0)


def soft(Y): return ndi.spline_filter(ndi.gaussian_filter(Y, .8), 3, output=np.float32)
def at(C, x, y): return ndi.map_coordinates(C, [y, x], order=3, prefilter=False, mode="nearest")


def edges(R, sh, S, F, run, most=40000):
    """Stair steps on the last frame, shimmer over all frames of the slow travel, for each kind of thing on its own."""
    if len(F) < 3: return
    sid = sh["id"]; K = classes(S); rg = np.random.default_rng(0); W, H = F[0]["size"]; lum = lambda f: np.asarray(Image.open(f"{run}/{f['file']}").convert("RGB"), np.float32) @ np.array([.2126, .7152, .0722], np.float32); Ys = [lum(f) for f in F[:2]]; Cs = [soft(y) for y in Ys]; sums = {}; heat = {}
    for i in range(1, len(F) - 1):
        Ys.append(lum(F[i + 1])); Cs.append(soft(Ys[-1])); f = F[i]; w = W // 2; o, D = cam_rays(f, w); t, k, _ = S.ray(np.broadcast_to(o, D.shape).reshape(-1, 3), D.reshape(-1, 3)); h = D.shape[0]; t = np.where(np.isfinite(t), t, 5e4).reshape(h, w); kind = np.where(k >= 0, K[S.M[k]], -1).reshape(h, w)
        Y = Ys[1]; con = (ndi.maximum_filter(Y, 5) - ndi.minimum_filter(Y, 5))[::2, ::2][:h, :w]
        for c in np.unique(kind[kind >= 0]):
            m = ndi.binary_dilation(kind == c) & (con > 30); m[:4] = m[-4:] = False; m[:, :4] = m[:, -4:] = False; ys, xs = np.nonzero(m)
            if len(ys) < 150: continue
            q = rg.permutation(len(ys))[:most]; ys, xs = ys[q], xs[q]; p = o + D[ys, xs] * t[ys, xs][:, None]; b = at(Cs[1], xs * W / w + (W / w - 1) / 2, ys * H / h + (H / h - 1) / 2); n = []
            for g, C in ((F[i - 1], Cs[0]), (F[i + 1], Cs[2])): uv, _ = project(g, p); n.append(at(C, np.nan_to_num(uv[:, 0], nan=0) - .5, np.nan_to_num(uv[:, 1], nan=0) - .5))
            e = spike(n[0], b, n[1]); nm = KINDS[c][0]; sums.setdefault(nm, []).append(float(e.mean() / con[ys, xs].mean())); j = int(np.argmax(e))
            if e[j] > heat.get(nm, (0,))[0]: heat[nm] = (float(e[j]), i, xs[j] * W // w, ys[j] * H // h, p[j])
        Ys.pop(0); Cs.pop(0)
    f = F[-1]; Y = lum(f); o, D = cam_rays(f, W); t, k, _ = S.ray(np.broadcast_to(o, D.shape).reshape(-1, 3), D.reshape(-1, 3)); h, w = Y.shape; k = k.reshape(D.shape[:2])[:h]; kind = np.where(k >= 0, K[S.M[k]], -1); q = np.where(k >= 0, S.M[k] * 64 + (np.abs(S.N[k]) * [3, 3, 3]).round().astype(int) @ [16, 4, 1], -1); line = np.zeros((h, w), bool); line[:, 1:] |= q[:, 1:] != q[:, :-1]; line[1:] |= q[1:] != q[:-1]; out = {}
    for nm in dict.fromkeys(n for n, *_ in KINDS):
        m = ndi.binary_dilation(np.isin(kind, [i for i, r in enumerate(KINDS) if r[0] == nm]), iterations=2)
        if m.sum() < 400: continue
        hd, cn = hard(Y, m); wob, wn = jagged(Y, ndi.binary_dilation(line, iterations=2) & m); sm = float(np.mean(sums[nm])) if nm in sums else None; out[nm] = {"one_pixel_edges": round(hd, 3), "edges": cn, "wobble_px": round(wob, 3) if wn >= 25 else None, "straight_edges": wn, "shimmer": round(sm, 4) if sm is not None else None, "frames": len(sums.get(nm, []))}
        bad = (cn >= 200 and hd > HARD) or (wn >= 25 and wob > JAG)
        if bad: ys, xs = np.nonzero(m); y, x = int(np.median(ys)), int(np.median(xs)); r = min(((xs - x) ** 2 + (ys - y) ** 2).argmin(), len(xs) - 1); x, y = int(xs[r]), int(ys[r]); R.add(sid, "stairs", f"stair steps on {nm}: {100 * hd:.0f} % of its edges jump within one pixel" + (f", straight edges wobble by {wob:.2f} px" if wn >= 25 else "") + f" ({w}x{h})", 5 + min(4, 8 * max(0, hd - HARD) + 15 * max(0, (wob if wn >= 25 else 0) - JAG)), box=(x - 160, y - 100, x + 160, y + 100), obj=nm, img=f["file"], value=hd)
        if sm is not None and sm > SHIMMER: v, i, x, y, p = heat[nm]; R.add(sid, "edge shimmer", f"{nm} shimmer: edges jump for single frames by {100 * sm:.1f} % of their contrast on average (no smoothing at all 2 %, 4 samples 0.5 %), {v:.0f} levels at the worst place, over {len(sums[nm]) + 2} frames of slow travel ({w}x{h})", 4 + min(5, (sm - SHIMMER) * 250), p, (x - 60, y - 60, x + 60, y + 60), nm, F[i]["file"], sm)
    R.numbers.setdefault(sid, {})["kinds"] = out


def picture(R, sh, f, img, S, light):
    """Exposure and banding."""
    sid = sh["id"]; a = np.asarray(Image.open(f"{R.run}/{img}").convert("RGB"), np.float32); Y = a @ np.array([.2126, .7152, .0722], np.float32); h, w = Y.shape
    white, black = (a.max(-1) >= 252).mean(), (Y <= 5).mean(); lim_w, lim_b = (.06, .03) if light != "night" else (.015, .04)
    if white > lim_w: m = a.max(-1) >= 252; R.add(sid, "blown", f"{100 * white:.1f} % of the picture is burnt out to white", 3 + 20 * (white - lim_w), box=boxof(ndi.find_objects(m.astype(int))[0], 1), img=img, value=float(white))
    if black > lim_b: m = Y <= 5; R.add(sid, "crushed", f"{100 * black:.1f} % of the picture is black without detail", 3 + 12 * (black - lim_b), box=boxof(ndi.find_objects(m.astype(int))[0], 1), img=img, value=float(black))
    j = cnt = 0
    if S is not None and len(S.I):
        o, D = cam_rays(f, w); t, k, _ = S.ray(np.broadcast_to(o, D.shape).reshape(-1, 3), D.reshape(-1, 3)); k = k.reshape(h, w); q = np.where(k >= 0, S.M[k] * 64 + (np.abs(S.N[k]) * [3, 3, 3]).round().astype(int) @ [16, 4, 1], -1); on = np.zeros((h, w), bool); on[:, 1:] |= q[:, 1:] != q[:, :-1]; on[1:] |= q[1:] != q[:-1]; on = ndi.binary_dilation(on, iterations=2)
        j, cnt = jagged(Y, on); R.numbers.setdefault(sid, {}).update(edge_wobble=round(j, 3), edges=cnt)
    if j > JAG: R.add(sid, "jagged", f"jagged edges: long straight lines wobble by {j:.2f} px along the model's exactly straight edges (4x multisampling 0.17, no smoothing at all 0.29); {cnt} edges measured", 4 + min(5, 20 * (j - JAG)), img=img, value=float(j))
    # banding: wide steps of constant tone with sharp borders, across a smooth area
    for ax in (0, 1):
        d = np.diff(Y, axis=ax); z = np.abs(d) < .05; run = ndi.uniform_filter1d(z.astype(float), 15, axis=ax) > .86; step = (np.abs(d) >= .6) & (np.abs(d) < 14) & (ndi.uniform_filter1d(z.astype(float), 15, axis=ax) > .8); area = ndi.uniform_filter((run | step).astype(float), 41) > .85; s = area.mean()
        smooth = area & (ndi.uniform_filter(step.astype(float), 41) > .004); amp = np.median(np.abs(d)[step & smooth]) if (step & smooth).any() else 0
        if smooth.mean() > .04 and amp >= 1.6:
            sl = ndi.find_objects(smooth.astype(int))[0]; R.add(sid, "banding", f"tone steps of {amp:.1f} levels in smooth areas over {100 * smooth.mean():.0f} % of the picture", 3 + min(4, amp / 2) + 3 * smooth.mean(), box=boxof(sl, 1), img=img, value=float(amp)); break


def simulation(R, sh):
    """Traffic log: overlapping boxes, vehicles that want to move but do not, jumps."""
    sid = sh["id"]; L = [s for s in sh.get("sim", []) if s and s.get("agents") is not None]
    if len(L) < 2: return
    tm = np.array([s["time"] for s in L]); hits = {}; still = {}; last = {}
    def box(a): c, s = np.cos(np.radians(a.get("yaw", 0))), np.sin(np.radians(a.get("yaw", 0))); f = np.array([s, -c]); r = np.array([c, s]); hx, _, hz = a["half"]; return np.array([a["pos"][0], a["pos"][2]]), r, f, hx, hz
    for s, now in zip(L, tm):
        A = s["agents"]; X = np.array([a["pos"] for a in A]).reshape(-1, 3)
        for i, a in enumerate(A):
            if a.get("wants", a["speed"]) > 1 and a["speed"] < .2 and not a.get("waiting"): still.setdefault(a["id"], [now, now, a]); still[a["id"]][1] = now
            else: still.pop(a["id"], None)
            if a["id"] in last:
                p, tp, v = last[a["id"]]; dt = max(now - tp, 1e-3); jump = np.linalg.norm(X[i] - p)
                if jump > 3 * max(v, a["speed"], 1) * dt + .5: R.add(sid, "teleport", f"{a['kind']} {a['id']} jumps {jump:.1f} m in {dt:.2f} s", 6, X[i], obj=f"agent {a['id']}", value=float(jump))
            last[a["id"]] = X[i], now, a["speed"]
            for j in np.flatnonzero(np.linalg.norm(X[i + 1:] - X[i], axis=1) < 14) + i + 1:
                b = A[j]; p, r, f, hx, hz = box(a); q, r2, f2, kx, kz = box(b); d = q - p
                if abs(X[i, 1] - X[j, 1]) < a["half"][1] + b["half"][1] and all(abs(d @ n) < hx * abs(r @ n) + hz * abs(f @ n) + kx * abs(r2 @ n) + kz * abs(f2 @ n) - .05 for n in (r, f, r2, f2)): hits.setdefault((a["id"], b["id"]), (now, X[i], a, b))
    for (i, j), (now, p, a, b) in hits.items(): R.add(sid, "collision", f"{a['kind']} {i} and {b['kind']} {j} drive into each other at {now:.1f} s", 8, p, obj=f"agents {i} and {j}")
    for i, (t0, t1, a) in still.items():
        if t1 - t0 >= min(20, .9 * (tm[-1] - tm[0])) and t1 - t0 > 1: R.add(sid, "stuck", f"{a['kind']} {i} wants to drive but stands for {t1 - t0:.0f} s", 5, a["pos"], obj=f"agent {i}", value=float(t1 - t0))


def analyse(run):
    meta = json.load(open(run + "/run.json")); R = Report(run, meta); lights = {s["id"]: s.get("light", "day") for s in meta["job"]["shots"]}
    for s in meta["job"]["shots"]:
        sh = next((x for x in meta["shots"] if x["id"] == s["id"]), None)
        if not sh or sh.get("skipped"): continue
        R.origin = np.array(sh.get("origin", [0, 0, 0]), float); sh = {**s, **sh}; F = sh["frames"]["still"]; f = F[0]; img = f["file"]; o = np.array(f["camera"]).reshape(3, 4)[:, 3]; S = Scene(run, sh["geometry"], (o, sh.get("radius", 600)))
        if not len(S.I): R.add(s["id"], "hole", "the scene around this camera is empty: nothing was loaded here", 10, o, img=img); continue
        P, H, I = geometry(R, sh, S, f, img); objects(R, sh, S, f, img)
        if not s.get("no_road"): road(R, sh, S, f, img)
        warp_checks(R, sh, S, F, "still", run); warp_checks(R, sh, S, sh["frames"].get("drive", []), "drive", run); T = sh["frames"].get("track", []); warp_checks(R, sh, S, T[-13:], "drive", run); edges(R, sh, S, T, run); picture(R, sh, f, img, S, lights[s["id"]]); R.origin = np.zeros(3); simulation(R, sh)
    # stand-ins announced by the runtime are not faults of anybody
    for r in R.rows:
        st = next(((F[0].get("state") or {}).get("standins", []) for x in meta["shots"] if x["id"] == r["shot"] for F in [x["frames"]["still"]]), []); o = r["object"]
        r["standin"] = bool(("hero_car" in o and "car" in st) or ("traffic_" in o and "traffic cars" in st) or ("ocean" in o and "ocean" in st) or ("agent" in o and "director" in st) or ("world" in st and o and "hero_car" not in o and "traffic_" not in o and "ocean" not in o and "agent" not in o and r["kind"] not in ("flicker", "pop", "shimmer")) or ("world" in st and r["kind"] in ("hole", "roadstep")))
    R.rows = [r for r in R.rows if not by_design(r["kind"], r["object"], r["text"])]; R.rows.sort(key=lambda r: -r["severity"]); json.dump(R.rows, open(run + "/defects.json", "w"), indent=1); json.dump(R.numbers, open(run + "/numbers.json", "w")); return R.rows


if __name__ == "__main__":
    for r in analyse(sys.argv[1].rstrip("/")): print(f"{r['severity']:4.1f} {r['owner']:9s} {r['shot']:12s} {r['kind']:10s} {r['pos']} {r['text']}")
