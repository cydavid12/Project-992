#!/usr/bin/env python3
"""World/stores*.py -> cache/venue/build/stores: every shop as a room and its goods, light of its lamps baked per vertex, and the catalogue.
Frame (Godot axes): middle of the shop front at pavement level, street towards +Z, room towards -Z, X to the right seen from the street.
UV: metres on the surface, or place on the print sheet. UV2: kind of surface, own light. CUSTOM0: colour (root) and roughness. COLOR: lamp light (root of E / 8), metal.
Usage: stores.py [kind ...]"""
import json, math, os, shutil, sys
import bpyless
import numpy as np
import stores, stores_fit, stores_places, stores_shops
from buildings_mesh import Mesh
from bpyless import OUT, ROOT

KINDS = ["solid", "wood", "woodz", "tile", "tile10", "checker", "terrazzo", "fabric", "brick", "out", "icol", "bake", "leaf", "gel", "imetal"]
LOOK = dict(icol=(.42, 0), bake=(.62, 0), leaf=(.5, 0), gel=(.12, 0), imetal=(.22, 1.0))
# light on goods and counters by trade, lux; the rest 450
LUX = dict(konbini=900, drugstore=850, pharmacy=750, nightpharmacy=700, electronics=700, jewellery=800, showroom=700, sneaker=650, grocery=600, fuel=600, arcade=300, ramen=260, bar=220, dcafe=260, hotel=200, theatre=280, pawnshop=260,
           bookshop=280, courier=350, harbourcafe=260, gelateria=420, diner=350, icecream=420)
PLACE = dict(tokyo=["konbini", "ramen", "arcade", "drugstore"], **{"new-york": ["deli", "diner", "pizza", "sneaker", "electronics", "pharmacy", "theatre", "newsstand"]}, miami=["hotel", "surf", "icecream", "ventanita"],
             dubai=["showroom", "jewellery", "dcafe", "metro"], amalfi=["ceramics", "lemons", "gelateria", "bar", "tabacchi"], nocturne=["bookshop", "pawnshop", "courier", "nightpharmacy"],
             **{"swiss-alps": ["bakery", "ski"]}, norway=["grocery", "harbourcafe", "fuel"])
FREE = {"newsstand", "metro", "fuel"}                         # stand by themselves, never in a house
REACH = dict(hotel=3.6, bar=3.3, dcafe=3.6, theatre=2.3, metro=1.9)


def corner_normals(v, T, angle=.6):
    """One normal per triangle corner: faces round the vertex that lie within `angle` of this one count."""
    fn = np.cross(v[T[:, 1]] - v[T[:, 0]], v[T[:, 2]] - v[T[:, 0]]); u = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    c = T.ravel(); face = np.repeat(np.arange(len(T)), 3); o = np.argsort(c, kind="stable"); cs, fs = c[o], face[o]
    start = np.r_[0, np.flatnonzero(np.diff(cs)) + 1]; cnt = np.diff(np.r_[start, len(cs)]); grp = np.repeat(np.arange(len(cnt)), cnt); pos = np.arange(len(cs)) - start[grp]
    N = np.zeros((len(cs), 3)); lim = math.cos(angle)
    for k in range(int(min(cnt.max(), 40))):                    # k-th neighbour of every corner
        j = start[grp] + (pos + k) % cnt[grp]; on = k < cnt[grp]
        w = (np.einsum("ij,ij->i", u[fs], u[fs[j]]) > lim) & on
        N += fn[fs[j]] * w[:, None]
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12); out = np.empty_like(N); out[o] = N
    return out.reshape(-1, 3, 3)


def corners(m, rects):
    """Mesh accumulator -> unwelded corners: dict(v, n, uv, uv2, base (rgb, rough), metal, surf) with surf 0 solid, 1 pack sheet, 2 sign sheet, 3 glass, 4 screen."""
    v, loops, sizes, mi, names, at = m.arrays(); st = np.r_[0, np.cumsum(sizes)[:-1]]
    A, F = [], []
    for k in range(1, int(sizes.max()) - 1):
        q = np.flatnonzero(sizes > k + 1); A.append(np.stack([loops[st[q]], loops[st[q] + k], loops[st[q] + k + 1]], 1)); F.append(q)
    T, F = np.concatenate(A), np.concatenate(F); area = np.linalg.norm(np.cross(v[T[:, 1]] - v[T[:, 0]], v[T[:, 2]] - v[T[:, 0]]), axis=1); ok = area > 1e-9; T, F = T[ok], F[ok]
    n = corner_normals(v, T); p = v[T]; ax = np.abs(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])).argmax(1); mat = mi[F]
    uv = np.where((ax == 0)[:, None, None], p[..., [1, 2]], np.where((ax == 1)[:, None, None], p[..., [0, 2]], p[..., [0, 1]]))
    tuv = at["tuv"][T] if "tuv" in at else np.zeros((*T.shape, 3))
    col, uv2, surf, drop = np.ones((len(T), 3, 4)) * .5, np.zeros((len(T), 3, 2)), np.zeros(len(T), int), np.zeros(len(T), bool); metal = np.zeros((len(T), 3)); tile = np.zeros((len(T), 3)); own = np.zeros(len(T), bool)
    for i, name in enumerate(names):
        s = mat == i; b = name.split(":")[0]
        if not s.any(): continue
        if ":" in name:
            q = [float(x) for x in name.split(":")[1].split(",")]; col[s] = [*q[:3], q[3]]; metal[s] = q[4]; uv2[s] = [KINDS.index(b), q[5]]
        elif b in LOOK: uv2[s] = [KINDS.index(b), 0]; col[s] = [1, 1, 1, LOOK[b][0]]; metal[s] = LOOK[b][1]; own[s] = True          # colour comes with each piece
        elif b in ("print", "pack"): surf[s] = 1; uv[s] = tuv[s][..., :2]; tile[s] = tuv[s][..., 2] if b == "print" else -1; uv2[s] = [KINDS.index("solid"), 0]
        elif b.startswith("sign@"):
            r = rects[b[5:]]; surf[s] = 2; uv[s] = np.stack([r[0] + tuv[s][..., 0] * (r[2] - r[0]), 1 - (r[1] + tuv[s][..., 1] * (r[3] - r[1]))], -1); uv2[s] = np.stack([np.zeros((s.sum(), 3)), tuv[s][..., 2]], -1); col[s] = [1, 1, 1, .34]
        elif b in ("glass", "vitrine"): surf[s] = 3; uv2[s] = [0 if b == "glass" else 1, 0]
        elif b == "screen": surf[s] = 4; uv[s] = tuv[s][..., :2]; uv2[s] = np.stack([tuv[s][..., 2], np.full((s.sum(), 3), 2.2)], -1)
        else: drop |= s                                        # steam
    k = ~drop
    return dict(v=p[k], n=n[k], uv=uv[k], uv2=uv2[k], base=col[k], metal=metal[k], tile=tile[k], own=own[k], surf=surf[k])


def sheet(uv, tile):
    a, b = np.clip(uv[..., 0], .012, .988), np.clip(uv[..., 1], .012, .988)
    return np.stack([(tile % 16 + a) / 16, 1 - (15 - np.floor(tile / 16) + b) / 16], -1)


def place_goods(proto, rows):
    q = {k: np.repeat(a[None], len(rows), 0) for k, a in proto.items() if k != "own"}; own = proto["own"]
    E = np.array([r[1] for r in rows], float); s = np.array([r[2] for r in rows], float); t = np.array([r[0] for r in rows], float); tile = np.array([r[3] for r in rows], float); c = np.array([r[4] for r in rows], float)
    cx, cy, cz, sx, sy, sz = *np.cos(E).T, *np.sin(E).T
    R = np.stack([np.stack([cy * cz, sx * sy * cz - cx * sz, cx * sy * cz + sx * sz], -1), np.stack([cy * sz, sx * sy * sz + cx * cz, cx * sy * sz - sx * cz], -1), np.stack([-sy, sx * cy, cx * cy], -1)], 1)
    q["v"] = np.einsum("nij,nabj->nabi", R, q["v"] * s[:, None, None]) + t[:, None, None]; q["n"] = np.einsum("nij,nabj->nabi", R, q["n"])
    q["base"][:, own, :, :3] = c[:, None, None]; q["tile"] = np.where(q["tile"] < 0, tile[:, None, None], q["tile"])
    return {k: a.reshape(-1, *a.shape[2:]) for k, a in q.items()}


def light(P, N, lamps):
    E = np.zeros((*P.shape[:-1], 3))
    for l in lamps:
        d = np.array(l["dir"], float); d /= np.linalg.norm(d); sz = max(l["size"]); r = np.array(l["pos"], float) - P; q = (r * r).sum(-1); r = r / np.sqrt(np.maximum(q, 1e-6))[..., None]
        face = np.maximum(-(r @ d), 0); w = l["watts"] * np.array(l["color"], float)
        if l["spread"] < 150: face = face * np.clip((face - math.cos(math.radians(l["spread"] / 2))) * 6, 0, 1)
        E += (np.maximum((r * N).sum(-1), 0) * face / (q + .12 + (sz * .45) ** 2))[..., None] * w + (.05 / (1 + q / 6))[..., None] * w
    return E


def save(path, q, lamps, scale, meta):
    names = ["ST_solid", "ST_pack", "ST_sign", "ST_glass", "ST_screen"]; out = {}
    one = q["surf"] == 1; q["uv"][one] = sheet(q["uv"][one], q["tile"][one]); E = light(q["v"], q["n"], lamps) / scale
    q["base"][..., 3] = np.clip(q["base"][..., 3], 0, 1)
    for i, nm in enumerate(names):
        s = q["surf"] == i
        if not s.any(): continue
        f = lambda a: a[s].reshape(-1, a.shape[-1]); v, n = f(q["v"]), f(q["n"])
        col = np.concatenate([np.sqrt(np.clip(f(E) / 8, 0, 1)), q["metal"][s].reshape(-1, 1)], 1); base = f(q["base"]).copy(); base[:, :3] = np.sqrt(np.clip(base[:, :3], 0, 1))
        rec = np.concatenate([np.round(v, 4), np.round(n, 2), np.round(f(q["uv"]), 4), np.round(f(q["uv2"]), 2), np.round(col, 2), np.round(base, 2)], 1).astype(np.float32)
        _, first, inv = np.unique(np.ascontiguousarray(rec).view(np.dtype((np.void, rec.dtype.itemsize * rec.shape[1]))).ravel(), return_index=True, return_inverse=True)
        T = inv.reshape(-1, 3)[:, ::-1]
        out[nm] = dict(v=np.stack([v[first, 0], v[first, 2], -v[first, 1]], 1), n=np.stack([n[first, 0], n[first, 2], -n[first, 1]], 1), uv=f(q["uv"])[first], uv2=f(q["uv2"])[first], col=col[first], base=base[first], i=T.ravel())
    bpyless.write_mesh(path, out, meta); return int(sum(len(w["i"]) // 3 for w in out.values()))


def cat(L): return {k: np.concatenate([q[k] for q in L]) for k in L[0]}


def build(kind):
    pack, sign, rects = stores.textures(); st = stores.Street("live_" + kind, seed=5); f = st.add(kind, (0, 0, 0))["f"]; w, d, h = stores.SIZE[kind]
    room = corners(f.m, rects); lamps = f.lamps; protos = {}
    fl = np.stack(np.meshgrid(np.linspace(-w * .4, w * .4, 9), np.linspace(.6, d * .85, 9), [.9], indexing="ij"), -1).reshape(-1, 3)
    E = light(fl, np.tile([0, 0, 1.0], (len(fl), 1)), lamps); scale = max(float(E.mean()), 1e-6); tone = E.mean(0) / scale
    goods = []
    for p, rows in f.items.items():
        m = Mesh(); stores_fit.GOODS[p](m); goods.append(place_goods(corners(m, rects), rows))
    base = os.path.join(OUT, "build", "stores", kind); a = save(base + "_room", room, lamps, scale, {}); b = save(base + "_goods", cat(goods), lamps, scale, {}) if goods else 0
    lo, hi = f.m.arrays()[0].min(0), f.m.arrays()[0].max(0)
    return kind, dict(width=w, depth=d, height=h, top=h + 1.25, reach=round(float(-lo[1]), 2), bounds=[round(float(x), 2) for x in (lo[0], -hi[1], lo[2], hi[0], -lo[1], hi[2])], lux=LUX.get(kind, 450), tone=[round(float(x), 3) for x in tone],
                      room_tris=a, goods_tris=b, pieces=sum(map(len, f.items.values())), free=kind in FREE, places=[p for p, k in PLACE.items() if kind in k], staff=[[round(float(x), 2), round(float(z), 2), round(float(-y), 2), round(float(y4), 2), pose] for x, y, z, y4, pose, _ in f.folk])


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor
    pack, sign, _ = stores.textures(); want = sys.argv[1:] or [k for v in PLACE.values() for k in v]
    with ProcessPoolExecutor(3) as ex: res = dict(ex.map(build, want))
    d = os.path.join(OUT, "build", "tex"); os.makedirs(d, exist_ok=True); shutil.copy(pack, d + "/pack.png"); shutil.copy(sign, d + "/sign.png")
    cp = os.path.join(OUT, "build", "stores", "catalogue.json"); old = json.load(open(cp))["shops"] if sys.argv[1:] and os.path.exists(cp) else {}
    json.dump(dict(schema="p992.shops/1", kinds=KINDS, shops={**old, **res}), open(cp, "w"), indent=1)
    for k, v in res.items(): print(f"{k:14s} {v['width']:.1f}x{v['depth']:.1f} top {v['top']:.2f} reach {v['reach']} room {v['room_tris']} goods {v['goods_tris']} pieces {v['pieces']}")
