"""Where the season's lights hang (Runtime/app/core/holiday.gd reads the result): trunk shapes of the palms, and on the hotel fronts of the drive the line of the roof edge,
garlands on porch and balcony edges, places for a tree and wreaths beside the door. Everything is measured on the finished fronts by looking at them straight from the street
(a depth picture of 4 cm), so a light always has a wall, a rail or a floor behind it.
  python3 Runtime/facades/holiday.py <cache of the build> [rings.json]      -> Runtime/app/core/holiday.json      again after a new facade build; nothing else is built anew
rings.json, only after new palm models: rings of the finest trunk meshes, written by Runtime/facades/godot/holiday_rings.gd."""
import glob, json, math, os, struct, sys
import numba
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "../app/core/holiday.json"); PX = .04; LINCOLN = (3190., -1576.)      # where Lincoln Road meets Collins Avenue, from its latitude 25.7906
CT = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}; NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def glb(path):
    b = open(path, "rb").read(); n = struct.unpack_from("<I", b, 12)[0]; j = json.loads(b[20:20 + n]); body = b[28 + n:]; tris = []
    def acc(i):
        a = j["accessors"][i]; v = j["bufferViews"][a["bufferView"]]; d = np.dtype(CT[a["componentType"]]); c = NC[a["type"]]; o = v.get("byteOffset", 0) + a.get("byteOffset", 0); st = v.get("byteStride", 0) or d.itemsize * c
        r = np.ndarray((a["count"], c), d, body, o, (st, d.itemsize)).astype(np.float64)
        return r
    names = [m.get("name", "") for m in j.get("materials", [])]
    for nd in j.get("nodes", []):
        if "mesh" not in nd: continue
        t = np.array(nd.get("translation", [0, 0, 0]), float)
        for p in j["meshes"][nd["mesh"]]["primitives"]:
            if names[p["material"]] in ("glow", "bulb", "shade", "leaf"): continue      # no body
            v = acc(p["attributes"]["POSITION"]) + t; i = acc(p["indices"]).astype(int).reshape(-1, 3) if "indices" in p else np.arange(len(v)).reshape(-1, 3); tris.append(v[i])
    return np.concatenate(tris) if tris else np.zeros((0, 3, 3))


@numba.njit(cache=False)
def raster(T, D):
    nv, nu = D.shape
    for t in range(len(T)):
        a0, b0, z0 = T[t, 0]; a1, b1, z1 = T[t, 1]; a2, b2, z2 = T[t, 2]; den = (b1 - b2) * (a0 - a2) + (a2 - a1) * (b0 - b2)
        if abs(den) < 1e-9: continue
        for y in range(max(int(math.floor(min(b0, b1, b2))), 0), min(int(math.ceil(max(b0, b1, b2))), nv - 1) + 1):
            for x in range(max(int(math.floor(min(a0, a1, a2))), 0), min(int(math.ceil(max(a0, a1, a2))), nu - 1) + 1):
                w0 = ((b1 - b2) * (x - a2) + (a2 - a1) * (y - b2)) / den; w1 = ((b2 - b0) * (x - a2) + (a0 - a2) * (y - b2)) / den; w2 = 1 - w0 - w1
                if w0 >= -.02 and w1 >= -.02 and w2 >= -.02: D[y, x] = max(D[y, x], w0 * z0 + w1 * z1 + w2 * z2)


def look(T, u, v, d, u0, v0, nu, nv):
    """Depth picture along axis d (greatest value wins)."""
    D = np.full((nv, nu), -1e9); raster((T[:, :, (u, v, d)] - (u0, v0, 0.)) / (PX, PX, 1.), D); return D


def runs(ok, least):
    out = []; a = None
    for i, k in enumerate(list(ok) + [False]):
        if k and a is None: a = i
        if not k and a is not None:
            if i - a >= least: out.append((a, i))
            a = None
    return out


def front(info, T):
    """Strings along the roof edge, swags, a tree and wreaths, in the front's own metres (x along it, y up, z to the street)."""
    W = info["width"]; H = info["height"]; nu = int(W / PX) + 1; nv = int((H + 1.5) / PX) + 1; D = look(T, 0, 1, 2, 0., 0., nu, nv); solid = D > -1e8; o = {"roof": [], "swag": [], "tree": None, "wreath": []}
    if not solid.any(): return o
    base = np.median(D[int(4.5 / PX):int(min(H, 8.) / PX)][solid[int(4.5 / PX):int(min(H, 8.) / PX)]]) if H > 5.5 else np.median(D[solid])
    # roof edge: for every column the highest point of what stands within .9 m of the wall's face
    top = np.full(nu, np.nan)
    for i in range(nu):
        k = np.nonzero(D[:, i] > base - .9)[0]
        if len(k): top[i] = k[-1] * PX
    for a, b in runs(~np.isnan(top), int(1. / PX)):
        s = a
        for i in range(a + 1, b + 1):      # pieces of one height; spires and thin things are too short and stay dark
            if i == b or abs(top[i] - np.median(top[s:i])) > .10:
                if (i - s) * PX >= 1.6:
                    y = float(np.median(top[s:i])); r = max(int((y - .12) / PX), 0); z = np.nanmax(np.where(D[r, s + 2:i - 2] > -1e8, D[r, s + 2:i - 2], np.nan)) if i - s > 5 else base
                    if y > 3.: o["roof"].append([round(s * PX + .05, 2), round(y - .06, 2), round(float(z) + .05, 2), round(i * PX - .05, 2)])
                s = i
    # swags: the heights at which something straight and long comes out farthest: edge of the porch roof, balcony rails, eyebrows
    best = []
    for r in range(int(2.6 / PX), min(int((H - 1.2) / PX), nv)):
        row = D[r]; ok = row > base + .25
        for a, b in runs(ok, int(2.2 / PX)):
            z = np.median(row[a:b]); fl = np.abs(row[a:b] - z) < .05
            for c, d in runs(fl, int(2.2 / PX)): best.append(((d - c) * PX, r * PX, a + c, a + d, float(z)))
    best.sort(key=lambda q: -q[0]); got = []
    for L, y, a, b, z in best:
        if any(abs(y - g[1]) < 1.5 and a < g[3] and b > g[2] for g in got): continue
        r = int(y / PX); up = r
        while up + 1 < nv and np.mean(np.abs(D[up + 1, a:b] - z) < .06) > .85: up += 1      # to the top edge of the same board
        n = max(1, round(L / 2.1)); r0 = max(int((up * PX - .5) / PX), 0); zz = float(np.max(D[r0:up + 1, a:b]))
        if zz - z > .5: continue      # an awning or a sign hangs in front of it
        got.append((L, y, a, b)); o["swag"].append([round(a * PX + .08, 2), round(up * PX - .03, 2), round(zz + .07, 2), round(b * PX - .08, 2), n])
        if len(got) >= 3: break
    # a tree: on the floor before the house where nothing else stands
    f = look(T, 0, 2, 1, 0., 0., nu, int(9. / PX)); low = look(T[T[:, :, 1].min(1) < 2.3], 0, 2, 1, 0., 0., nu, int(9. / PX)); things = [(q[1], q[3], 1.) for q in info["objects"]]; bz = float(np.median(D[int(1. / PX):int(2.2 / PX)][solid[int(1. / PX):int(2.2 / PX)]])) if solid[int(1. / PX):int(2.2 / PX)].any() else base; cand = []
    for x in np.arange(1., W - 1., .25):
        for z in np.arange(.7, 6., .25):
            i = int(x / PX); k = int(z / PX); q = low[max(k - 14, 0):k + 15, i - 14:i + 15]
            if q.size == 0 or abs(x - W / 2) < 1.5: continue      # the door is in the middle
            q = q[q > -1e8]
            if len(q) < 100 or q.max() - q.min() > .04 or q.max() > 1.: continue      # an even floor, nothing on it
            up = f[max(k - 14, 0):k + 15, i - 14:i + 15].max(); room = (3.2 if up < 1. else 2.6)
            d = min([math.hypot(x - a, z - b) for a, b, _ in things] or [9.])
            if d < 1.05: continue
            cand.append((abs(abs(x - W / 2) - 2.2) * .4 + abs(z - 1.6) * .5 - min(d, 2.) * .3, x, z, float(np.median(q)), room))
    if cand: c = min(cand); o["tree"] = [round(float(q), 2) for q in c[1:]]
    # wreaths: a plain piece of wall 1 m wide, above head height, left and right of the middle
    for s in (-1, 1):
        c = []
        for x in np.arange(1., W - 1., .2):
            if (x - W / 2) * s < .8: continue
            for y in np.arange(2.0, min(H - 1., 7.), .2):
                q = D[int((y - .5) / PX):int((y + .5) / PX), int((x - .5) / PX):int((x + .5) / PX)]
                if q.size and q.min() > base - 1.2 and q.max() - q.min() < .06: c.append((abs(y - 4.) + abs(x - W / 2) * .3, x, y, float(q.max())))
        if c: k = min(c); o["wreath"].append([round(float(q), 2) for q in k[1:]])
    return o


def main(cache, rings):
    path = json.load(open(os.path.join(HERE, "../director/paths/miami.json"))); L = np.array(path["line"]); S = path["streets"]; out = {"schema": "p992-holiday-1", "note": "made by Runtime/facades/holiday.py", "way": [], "trunks": {}, "fronts": []}
    for m, p in enumerate(L):      # the drive where palms are dressed: x, z, metre, how far from the middle of the road (m)
        st = [q["street"] for q in S if q["from_m"] <= m * 5][-1]; reach = {"Ocean Drive": 14.5, "Collins Avenue": 14, "Brickell Avenue": 14, "15th Street": 14, "6th Street": 12}.get(st, 0)
        if math.hypot(p[0] - LINCOLN[0], p[2] - LINCOLN[1]) < 40: reach = 38      # the corner of Lincoln Road: its first palms as well
        if reach: out["way"].append([round(p[0], 1), round(p[2], 1), m * 5, reach])
    R = json.load(open(rings)) if rings else {}; K = 12
    if not R: out["trunks"] = json.load(open(OUT))["trunks"]      # the palms are the same
    for k, rows in R.items():      # 12 rings from .25 m to just below the crown; .7 of the last metre is boots and dead leaves
        a = np.array(rows)[:, :4]; a = a[a[:, 3] < 1.8 * np.median(a[:, 3])]; y = np.linspace(.25, a[-1, 0] - .35, K); out["trunks"][k] = [[round(float(np.interp(q, a[:, 0], a[:, c])), 3) if c else round(float(q), 3) for c in (1, 0, 2, 3)] for q in y]      # x, y, z, radius
    n = 0
    for f in sorted(glob.glob(os.path.join(cache, "facades/miami/*-*.json"))):
        i = json.load(open(f))
        if "origin" not in i or i["near"] <= 0 or not i.get("name"): continue
        d = np.hypot(L[:, 0] - i["origin"][0], L[:, 2] - i["origin"][2]); m = int(d.argmin()) * 5; st = [s["street"] for s in S if s["from_m"] <= m][-1]
        if d.min() > 30 or st not in ("Ocean Drive", "Collins Avenue", "6th Street", "5th Street", "15th Street"): continue
        T = np.concatenate([glb(f[:-5] + "_lod0.glb"), glb(f[:-5] + "_near.glb")]); o = front(i, T); o.update(id="fx_" + i["id"][:8], at=[round(q, 2) for q in i["origin"]], yaw=round(i["yaw"], 4), m=m); out["fronts"].append(o); n += 1
        print(i["name"], m, "roof", len(o["roof"]), "swags", [(s[1], round(s[3] - s[0], 1)) for s in o["swag"]], "tree", o["tree"], "wreaths", len(o["wreath"]), flush=True)
    json.dump(out, open(OUT, "w"), separators=(",", ":")); print(n, "fronts,", os.path.getsize(OUT), "bytes")


if __name__ == "__main__": main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "")
