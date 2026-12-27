"""Does a crown keep its inside at every level? python3 Runtime/nature/cover_test.py [kinds] [--table]
Draws every plant at every level on the processor as the shaders do (triangles, cut-out pictures with their mips and the bias, the far picture's two nearest views and its cut), at the Mac's smallest render size, at the distances where
that level is on for every preset, step and leaf cut, and compares the covered pixels with level 0 at the same place: all of the crown and its inner part. Fails below LEAST. No engine, about a minute."""
import json, os, re, sys
import numpy as np
from numba import njit
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); C = f"{ROOT}/cache/nature"; I = json.load(open(f"{C}/built/species.json"))
THIN = float(re.search(r'thin \* ([\d.]+)', open(f"{ROOT}/Runtime/nature/godot/shaders/impostor_body.gdshaderinc").read())[1])          # how far the cut of thin crowns goes down between 50 and 250 m
LEAST, WIDTH, FOV, EYE = .85, 1705, 60., 1.9          # share of level 0; pixels across at render size .58; degrees; metres
P = open(f"{ROOT}/Runtime/app/core/presets.gd").read(); LEAVES = sorted({float(q) for q in re.findall(r'"leaves": ([\d.]+), "sun"', P)}); QS = sorted({q * c for q in LEAVES for c in (1., .75)})
F = WIDTH / 2 / np.tan(np.radians(FOV / 2))
tx = {}
def tex(n):
    if n not in tx:
        b = np.fromfile(f"{C}/tex/{n}.rgba", np.uint8); w, h, k = np.frombuffer(b[:12].tobytes(), "<i4"); at, L = 12, []
        for i in range(k): a, c = max(w >> i, 1), max(h >> i, 1); L.append(b[at:at + a * c * 4].reshape(c, a, 4)[..., 3].astype(np.float32) / 255); at += a * c * 4
        tx[n] = L
    return tx[n]
def load(k, v, l):
    b = open(f"{C}/mesh/{k}_{v}_{l}.bin", "rb").read(); n = int.from_bytes(b[:4], "little"); H = json.loads(b[4:4 + n]); at = 4 + n; out = []
    for p in H["parts"]:
        nv, ni = p["nv"], p["ni"]; g = lambda t, s, w: np.frombuffer(b, t, s * w, at).reshape(s, w)
        V = g("<f4", nv, 3); at += nv * 24; U = g("<f4", nv, 2); at += nv * 32; X = np.frombuffer(b, "<i4", ni, at).reshape(-1, 3); at += ni * 4 + (4 * nv if p["side"] else 0) + (4 * nv if p.get("open") else 0); out.append((p["mat"], V, U, X))
    return out
@njit(cache=True)
def flat(img, A, aw, ah, S, U, X, cut, off):          # S: x, y, 1/z on the picture; A: one mip after the other; cut < 0: solid
    H, W = img.shape
    for t in range(len(X)):
        a, b, c = X[t]; ax, ay, bx, by, cx, cy = S[a, 0], S[a, 1], S[b, 0], S[b, 1], S[c, 0], S[c, 1]; ar = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(ar) < 1e-9 or S[a, 2] <= 0 or S[b, 2] <= 0 or S[c, 2] <= 0: continue
        m = 0
        if cut >= 0:
            uv = abs((U[b, 0] - U[a, 0]) * (U[c, 1] - U[a, 1]) - (U[c, 0] - U[a, 0]) * (U[b, 1] - U[a, 1])) * aw[0] * ah[0]; m = int(min(max(np.floor(.5 * np.log2(max(uv / abs(ar), 1e-9)) - .5 + .5), 0), len(aw) - 1))
        for y in range(max(0, int(np.ceil(min(ay, by, cy) - .5))), min(H, int(np.floor(max(ay, by, cy) - .5)) + 1)):
            for x in range(max(0, int(np.ceil(min(ax, bx, cx) - .5))), min(W, int(np.floor(max(ax, bx, cx) - .5)) + 1)):
                if img[y, x]: continue
                px, py = x + .5, y + .5; k1 = ((px - ax) * (cy - ay) - (cx - ax) * (py - ay)) / ar; k2 = ((bx - ax) * (py - ay) - (px - ax) * (by - ay)) / ar; k0 = 1 - k1 - k2
                if k0 < 0 or k1 < 0 or k2 < 0: continue
                if cut >= 0:
                    z = k0 * S[a, 2] + k1 * S[b, 2] + k2 * S[c, 2]; u = (k0 * U[a, 0] * S[a, 2] + k1 * U[b, 0] * S[b, 2] + k2 * U[c, 0] * S[c, 2]) / z; w = (k0 * U[a, 1] * S[a, 2] + k1 * U[b, 1] * S[b, 2] + k2 * U[c, 1] * S[c, 2]) / z
                    fx, fy = u * aw[m] - .5, w * ah[m] - .5; i, j = int(np.floor(fx)), int(np.floor(fy)); fx -= i; fy -= j; s = 0.
                    for q in range(4): s += A[off[m] + min(max(j + (q >> 1), 0), ah[m] - 1) * aw[m] + min(max(i + (q & 1), 0), aw[m] - 1)] * (fx if q & 1 else 1 - fx) * (fy if q >> 1 else 1 - fy)
                    if s < cut: continue
                img[y, x] = 1
def pack(L): return np.concatenate([a.ravel() for a in L]), np.array([a.shape[1] for a in L]), np.array([a.shape[0] for a in L]), np.r_[0, np.cumsum([a.size for a in L])]
pk = {}
kept = {}
def base(k, v, d, az, foc):
    q = (k, v, round(d, 3), az); kept[q] = kept[q] if q in kept else view(k, v, 0, d, az, foc); return kept[q]
def view(k, v, l, d, az, foc=None):
    """Mask of the plant from d metres; the frame is the same for every level."""
    foc = foc or F; h, r = I[k]["var"][v]; r = r * .75 + .3; y0, y1 = EYE / d, -(h * 1.1 - EYE) / d; W = int(2 * r / d * foc) + 6; H = int((y0 - y1) * foc) + 6; img = np.zeros((H, W), np.uint8); sx, sy = W / 2, -y1 * foc + 3
    if l == "card":
        J = I[k]["imp"][v]; A = tex(f"imp_{k}_{v}_a"); n = J["w"]; px = W; el = np.arctan2(EYE - J["y"], d); a = az / np.pi * 8 + 16; a0 = int(a); fa = a - a0; t = .3 if J["rows"] == 4 else .12; fa = np.clip((fa - .5 + t) / (2 * t), 0, 1); fa = fa * fa * (3 - 2 * fa); rows = int(J["rows"])
        X, Y = np.meshgrid((np.arange(W) + .5 - sx) / foc * d / n + .5, ((np.arange(H) + .5 - sy) / foc * d + J["y"] - EYE) / n + .5); tw = A[0].shape[1] / 16; m = int(np.clip(np.floor(np.log2(max(tw / (n / d * foc) * .8, 1e-6)) + .5), 0, len(A) - 1)); T = A[m]; q = np.zeros((H, W)); s = T.shape[1] / 16; import cv2
        for o, w in ((a0 % 16, 1 - fa), ((a0 + 1) % 16, fa)):
            if w > .01: q += w * cv2.remap(T, ((o + X.clip(.012, .988)) * s - .5).astype("f4"), (Y.clip(.012, .988) * T.shape[0] / rows - .5).astype("f4"), cv2.INTER_LINEAR)
        return ((q >= (.5 - .14 * (1 - abs(2 * fa - 1))) * (1 - THIN * (k[:4] == 'palm') * np.clip((d - 50) / 200, 0, 1))) & (abs(X - .5) < .5) & (abs(Y - .5) < .5)).astype(np.uint8)
    ca, sa = np.cos(az), np.sin(az)
    for mat, V, U, X in load(k, v, l):
        x, z = V[:, 0] * ca - V[:, 2] * sa, V[:, 0] * sa + V[:, 2] * ca; w = 1 / np.maximum(d - z, 1e-3); S = np.stack([sx + x * w * foc, sy - (V[:, 1] - EYE) * w * foc, np.where(d - z > .15, w, -1)], 1)
        if mat.startswith("twig."): pk.setdefault(mat, pack(tex(f"twig_{mat[5:]}_a"))); A, aw, ah, off = pk[mat]; flat(img, A, aw, ah, S, U.astype("f8"), X, .5, off)
        else: flat(img, np.zeros(1, "f4"), np.array([1]), np.array([1]), S, U.astype("f8"), X, -1., np.array([0]))
    return img
def share(k, v, l, d, foc=None):
    import cv2
    foc = foc or min(F, 640 * d / max(I[k]['var'][v]))          # seen from close by the whole crown in 640 pixels is enough
    a = b = ai = bi = 0; worst = 9.
    for az in (.13, 1.1, 2.3, 4.0):
        o, m = base(k, v, d, az, foc), view(k, v, l, d, az, foc); r = max(1, int(o.shape[0] * .04)); K = cv2.getStructuringElement(2, (2 * r + 1,) * 2); out = cv2.morphologyEx(np.pad(o, 4 * r), cv2.MORPH_CLOSE, K); ins = cv2.erode(out, cv2.getStructuringElement(2, (4 * r + 1,) * 2))[4 * r:-4 * r, 4 * r:-4 * r]; out = out[4 * r:-4 * r, 4 * r:-4 * r]
        a += (o & out).sum(); b += (m & out).sum(); ai += (o & ins).sum(); bi += (m & ins).sum()
        s = max(5, int(o.shape[0] * .10)); bo, bm = cv2.blur((o & out).astype("f4"), (s, s)), cv2.blur((m & out).astype("f4"), (s, s)); f = (ins > 0) & (bo > .7); worst = min(worst, float(np.percentile(bm[f] / bo[f], 2)) if f.sum() > 30 else 9)
    return b / max(a, 1), (bi / ai if ai > 60 else b / max(a, 1)), worst          # all of the crown, its inside, the emptiest place inside (a window of a tenth of the height)
def spans(k):
    """(level, nearest, farthest distance at which it is the one drawn whole) over all presets."""
    J = I[k]; r, out = J["lod"], {}; last = ["card"] if "imp" in J else []
    for q in QS:
        e = [r[0] * q, r[1] * q] + ([J["mid"] * q] if J.get("mid") else []) + [max(r[2] * q, J.get("least", 0))]; L = [0, 1, 2] + ([4] if J.get("mid") else []) + last; e += [400.] if last else []
        for i, l in enumerate(L): a, b = .95 * e[i - 1] if i else 2., e[i]; o = out.setdefault(l, [1e9, 0]); o[0], o[1] = min(o[0], a), max(o[1], b)
    if not last: out[max(out)][1] *= .8          # sinks into the ground over the last fifth, meant
    return out
if __name__ == "__main__":
    kinds = [a for a in sys.argv[1:] if a[0] != "-"] or "liveoak seagrape bougainvillea maquis hedge palm_coconut palm_royal palm_sabal".split(); bad = n = 0
    for k in kinds:
        for l, (a, b) in spans(k).items():
            if l == 0: continue
            for v in range(4):
                D = np.geomspace(max(a, 4.), max(b, 4.), 4 if l != "card" else 3); R = [share(k, v, l, d) for d in D]; w = min(min(q[:2]) for q in R); n += len(R); f = w < LEAST; bad += f
                if f or "--table" in sys.argv: print("FAIL" if f else "ok  ", k, v, "level", l, " ".join("%.0fm:%.2f/%.2f/%.2f" % (d, *q) for d, q in zip(D, R)), flush=True)
    print("coverage:", n, "views of", len(kinds), "kinds, factors", QS, "|", bad, "below", LEAST); sys.exit(bool(bad))
