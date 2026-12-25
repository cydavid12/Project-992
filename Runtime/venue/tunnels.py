#!/usr/bin/env python3
"""World/tunnel*.py -> cache/venue/build/tunnels: per place a mouth with its land, an own bore and a half that leads to the shared dark join.
Frame of every piece (Godot axes): origin on the road in the mouth plane of the BORE, tunnel towards -Z, open road towards +Z, Y up.
    +40 .. 0      open cut with the place's walls, slopes or buildings
    0 .. -50      `outer`  the place's own lining (d = 140 .. 90 m from the join)
    -50 .. -140   `near`   the place's lining, then the neutral dark section, the same in all places (d = 90 .. 0)
A drive A to B uses outer(A) + near(B) turned round + near(B) + outer(B), as TUNNEL_API.md lays it out. Usage: tunnels.py [place ...]"""
import json, math, os, sys
import bpyless
import numpy as np
import road, tunnel_sign, tunnel as tn, tunnel_build as tb, tunnel_mouth as tm, tunnel_theme as tt
from bpyless import OUT, ROOT

SLUG = dict(alps="swiss-alps", newyork="new-york")
BORE, OPEN, CUT = 140.0, 40.0, 90.0
LANES, LW, SH = 3, 3.3, .75
NORM = {}
PX = tb.PX


def scan(name, tint, sat=1.0, gamma=1.0):
    """tunnel_build.p_scan without Blender."""
    import cv2
    def px(p, raw=False):
        a = cv2.imread(p, cv2.IMREAD_UNCHANGED)
        if a is None:
            raise FileNotFoundError(p + ": run Tools/fetch_polyhaven.py and World/terrain_fetch_assets.py")
        a = a.astype(np.float32) / (65535 if a.dtype == np.uint16 else 255)
        a = a[..., None].repeat(3, 2) if a.ndim == 2 else a[..., 2::-1]
        return cv2.resize(a, (PX, PX), interpolation=cv2.INTER_AREA)[::-1]
    d = os.path.join(ROOT, "cache", "polyhaven", "textures", name)
    A = tb.to_lin(px(d + "_d.jpg")); g = A.mean(-1, keepdims=True)
    A = np.clip(g + (A - g) * sat, 0, 1); A = (A / A.mean()) ** gamma * np.asarray(tint, np.float32)
    hp = os.path.join(ROOT, "cache", "terrain", name + "_h_1k.png")
    H = px(hp)[..., 0] if os.path.exists(hp) else np.clip(.5 + .16 * (np.log(g[..., 0] + .01) - np.log(g + .01).mean()), 0, 1)
    return A, px(d + "_r.jpg")[..., 0], (H - H.mean()) / max(np.ptp(H), 1e-3) + .5


tb.p_scan = scan
tb.SURF["TO_Turf"][1]["tint"] = 1.5
tb.SETS["turf"] = (lambda: scan("aerial_grass_rock", (.050, .092, .032), 1.0, .95), 7, 7)       # the film tint was mustard under a high sun


def surface(place):
    t = dict(id="t", role="internal", s0=0.0, s1=BORE, style="themed", **{"from": place, "to": place})
    L = BORE + OPEN + 1
    surf = road.Surface(road.Segment(dict(id=place, location=place, control_points=[[0, y, 0] for y in np.linspace(0, L, 9)], shoulder=SH,
        lanes=[dict(id=f"L{i}", width=LW, dir=1) for i in range(LANES)], ego_lane="L1", tunnels=[t])))
    t = surf.seg.tunnels[0]
    t["role"] = "link_in"                                     # built as an ordinary tunnel (no taper to one lane), dressed as a link
    s = np.asarray(surf.c.s if hasattr(surf.c, "s") else np.linspace(0, L, len(surf.link)))
    surf.link = 1 - tt.smooth((s - 45) / 40)                    # the height of the shared section; the width is the app's business
    return surf, t


def lamp_light(P, N, items, amb=.30):
    """Light on points with normals from area lamps [(pos, dir, rgb, watts)]: no occlusion, a flat share for bounced light."""
    E = np.zeros((len(P), 3), np.float32)
    for p, d, rgb, w in items:
        k = np.flatnonzero(np.abs(P[:, 1] - p[1]) < 26)
        r = p - P[k]; q = np.maximum((r * r).sum(1), .06); r = r / np.sqrt(q)[:, None]
        c = np.maximum((r * N[k]).sum(1), 0) * np.maximum(-(r @ d), 0) ** .7
        E[k] += (c / (q + .15) * w)[:, None] * np.asarray(rgb, np.float32)
        E[k] += (amb * w * .035 / (1 + (P[k, 1] - p[1]) ** 2 / 60))[:, None] * np.asarray(rgb, np.float32)
    return E


def lamps(surf, t):
    out = []
    for q in tt.lights(surf, t):
        M = np.asarray(q["M"], float); d = M[:3, 2] / np.linalg.norm(M[:3, 2])
        out.append((M[:3, 3].copy(), d, np.array(q["rgb"], float), q["watts"], q["lamp"]))
    return out


def beyond(L):
    """The regular rows go on past the cut, so that neither piece is darker at its end."""
    return [(p, d, c, w) for p, d, c, w, n in L if n != "sign"]


def to_godot(v):
    return np.stack([-v[:, 0], v[:, 2], v[:, 1] - BORE], 1)


def finish(g, items, lo, hi, scale, inside=True):
    """Split by material, cut to the faces whose middle lies in lo..hi (source y), light, convert."""
    v, res = g["verts"], {}
    at = g["attrs"]; n0 = len(v)
    z = lambda k, d=0.0: at.get(k, np.full(n0, d))
    for m, T in bpyless.triangles(g["faces"]).items():
        y = v[T][:, :, 1].mean(1); T = T[(y >= lo) & (y < hi)]
        if not len(T):
            continue
        a = v[T]; T = T[np.linalg.norm(np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), axis=1) > 1e-10]
        use, inv = np.unique(T, return_inverse=True); T = inv.reshape(-1, 3)
        p = v[use]; n = bpyless.vertex_normals(p, T, g["normals"][use])
        E = lamp_light(p, n, items) / scale if inside else np.zeros((len(p), 3), np.float32)
        col = np.concatenate([np.sqrt(np.clip(E / 6.0, 0, 1)), np.ones((len(p), 1))], 1)
        res[tb.RENAME.get(m, m)] = dict(v=to_godot(p), n=np.stack([-n[:, 0], n[:, 2], n[:, 1]], 1), uv=np.stack([z("tu")[use], z("tv")[use]], 1),
                                       uv2=np.stack([z("hgt")[use], BORE - p[:, 1]], 1), col=col, i=T[:, ::-1].ravel())
    return res


def road_strip(surf, lo, hi, items, scale):
    """Driving surface: a flat grid between the kerbs, the lanes are painted by the shader. uv = metres across from the middle, along."""
    w = LANES * LW / 2 + SH + .30
    x = np.linspace(-w, w, 25); y = np.linspace(lo, hi, int(math.ceil((hi - lo) / .8)) + 1)
    X, Y = np.meshgrid(x, y); P = np.stack([X.ravel(), Y.ravel(), np.zeros(X.size)], 1); N = np.tile([0, 0, 1.0], (len(P), 1))
    k = np.arange(X.size).reshape(X.shape); q = np.stack([k[:-1, :-1], k[:-1, 1:], k[1:, 1:], k[1:, :-1]], -1).reshape(-1, 4)
    T = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]); G = to_godot(P)
    E = lamp_light(P, N, items) / scale
    if hi > BORE: E *= (tt.smooth((BORE + 14 - P[:, 1]) / 14))[:, None]
    return dict(v=G, n=np.tile([0, 1.0, 0], (len(P), 1)), uv=np.stack([G[:, 0], G[:, 2]], 1), uv2=np.stack([np.zeros(len(P)), BORE - P[:, 1]], 1),
                col=np.concatenate([np.sqrt(np.clip(E / 6, 0, 1)), np.ones((len(P), 1))], 1), i=T[:, ::-1].ravel())


def sides(surf, a, b):
    """Gutter, kerb and walkway beside the driving surface, from road.py's own section."""
    from road_mesh import Mesh
    m = tt.TMesh(); S = np.unique(np.r_[np.linspace(a, b, int((b - a) / 2.5) + 1)])
    w = LANES * LW / 2 + SH + .30; prof = [(0, 0), (.02, .12), (.15, .135), (.15 + .80, .15)]
    for sg in (-1, 1):
        for (u0, z0), (u1, z1) in zip(prof, prof[1:]):
            P = np.stack([np.stack([np.full(len(S), sg * (w + u)), S, np.full(len(S), zz)], -1) for u, zz in ((u0, z0), (u1, z1))], 1)
            m.grid(P, np.stack(np.broadcast_arrays(np.array([u0, u1])[None], S[:, None]), -1), "TL_Ground", dict(hgt=P[..., 2]), flip=sg < 0)
    return m.merged()


def frame_ring(place):
    """Square cast frame at the change of lining (d = 90): hides that two places meet with different vaults."""
    u = np.linspace(0, math.pi, 41); W = LANES * LW / 2 + SH + .3 + .95
    ins = lambda k: np.stack([np.sign(np.cos(u)) * np.abs(np.cos(u)) ** (2 / 3.4) * (W - .16 + k), .0 + np.abs(np.sin(u)) ** (2 / 3.4) * (5.55 + k)], 1)
    m = tt.TMesh(); y0 = CUT
    for (k0, h0), (k1, h1) in (((0, -.45), (0, .45)), ((0, .45), (1.8, .45)), ((1.8, -.45), (0, -.45))):
        A, B = ins(k0), ins(k1)
        P = np.stack([np.stack([A[:, 0], np.full(41, y0 + h0), A[:, 1]], 1), np.stack([B[:, 0], np.full(41, y0 + h1), B[:, 1]], 1)], 0)
        m.grid(P, np.stack(np.broadcast_arrays(np.linspace(0, 18, 41)[None], np.array([h0 + k0, h1 + k1 + .9])[:, None]), -1), "TL_Rib", dict(hgt=P[..., 2]))
    return m.merged()


def skirt(k):
    """The kit ends 30 m beside the road and 34 m behind the mouth: from there its land runs down to the ground, both faces drawn."""
    m = tt.TMesh(); O = np.linspace(k.reach, -k.back, 30); W = k.width
    el, er = float(k.edge("left", 0.0)), float(k.edge("right", 0.0))
    left = np.stack([np.full(30, -el - W), BORE + O, np.asarray(k.land("left", O, np.full(30, W)), float)], 1)
    right = np.stack([np.full(30, er + W), BORE + O, np.asarray(k.land("right", O, np.full(30, W)), float)], 1)
    U = np.linspace(-el - W, er + W, 42); o = np.full(42, -k.back)
    zz = np.where(U < 0, k.land("left", o, np.maximum(-U - el, 0)), k.land("right", o, np.maximum(U - er, 0)))
    zz = np.where((U > -el) & (U < er), np.maximum(zz, k.top + .9), zz)
    back = np.stack([U, BORE + o, zz], 1)
    front = lambda p: np.stack([p[0] + np.array([0, 0, 0]), p[0]], 0)
    line = np.concatenate([left, back[1:-1], right[::-1]]); n = len(line)
    d = np.zeros((n, 2)); d[:30] = [-1, 0]; d[30:n - 30] = [0, -1]; d[n - 30:] = [1, 0]
    for q in range(-6, 7):                                       # fan out round the two back corners
        for c, w0, w1 in ((29, [-1, 0], [0, -1]), (n - 30, [0, -1], [1, 0])):
            t = (q + 6) / 12; v = np.array(w0) * (1 - t) + np.array(w1) * t; d[c + q] = v / np.linalg.norm(v)
    fall = np.maximum(line[:, 2], 0) + 2.5; K = np.linspace(0, 1, 9)
    P = np.stack([np.concatenate([line[:, :2] + d * (x * (6 + fall * 1.8))[:, None], (line[:, 2] - fall * tt.smooth(x))[:, None]], 1) for x in K], 1)
    A = np.cumsum(np.linalg.norm(np.diff(P, axis=1, prepend=P[:, :1]), axis=2), 1); along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    keep = (np.abs(P[:-1, :-1, 0]) > max(el, er) + 2.6) | (P[:-1, :-1, 2] > k.top + 1.4)      # never across the bore behind the mouth
    keep &= np.abs(P[1:, 1:, 0]) > max(el, er) + 2.6
    for fl in (True, False):
        m.grid(P if fl else P - [0, 0, .03], np.stack(np.broadcast_arrays(A, along[:, None]), -1), k.P["top"], dict(hgt=np.full(A.shape, 3.0)), mask=keep, flip=fl)
    return m.merged()


def build(place):
    slug = SLUG.get(place, place); surf, t = surface(place)
    m = tt.chunk(surf, t, 0.0, BORE); g = m.merged(); L = lamps(surf, t); items = beyond(L)
    mid = np.stack([np.repeat(np.linspace(-3, 3, 7), 40), np.tile(np.linspace(100, 130, 40), 7), np.zeros(280)], 1)
    scale = float(lamp_light(mid, np.tile([0, 0, 1.0], (280, 1)), items).mean())
    info = dict(slug=slug, tone=(lamp_light(mid, np.tile([0, 0, 1.0], (280, 1)), items).mean(0) / scale).round(4).tolist(), lamps=[], tris={})
    for p, d, c, w, n in L:
        q = to_godot(p[None])[0]; info["lamps"].append(dict(at=q.round(3).tolist(), dir=[round(-d[0], 3), round(d[2], 3), round(d[1], 3)], rgb=c.round(3).tolist(), watts=round(float(w), 1), kind=n))
    base = os.path.join(OUT, "build", "tunnels", slug)
    side = sides(surf, 0, BORE); ring = frame_ring(place)
    # road.py's mouth land
    k = tm.Mouth(surf, t); mg = k.mesh().merged(); hooks = k.hooks()
    for piece, lo, hi in (("outer", CUT, BORE + 5), ("near", -1.0, CUT)):
        s = finish(g, items, lo, hi, scale)
        for extra in ((side, ring) if piece == "outer" else (side,)):
            for q, w in finish(extra, items, lo - (.6 if extra is ring else 0), hi, scale).items():
                if q in s:
                    b = len(s[q]["v"]); s[q] = {a: np.concatenate([s[q][a], w[a] + (b if a == "i" else 0)]) for a in w}
                else: s[q] = w
        s["ROAD"] = road_strip(surf, max(lo, 0), min(hi, BORE), items, scale)
        bpyless.write_mesh(f"{base}_{piece}", s); info["tris"][piece] = int(sum(len(w["i"]) // 3 for w in s.values()))
    s = finish(mg, [], -1e9, 1e9, 1, False)
    for q, w in finish(skirt(k), [], -1e9, 1e9, 1, False).items():
        if q in s:
            b = len(s[q]["v"]); s[q] = {a: np.concatenate([s[q][a], w[a] + (b if a == "i" else 0)]) for a in w}
        else: s[q] = w
    for q, w in finish(sides(surf, BORE, BORE + OPEN), [], -1e9, 1e9, 1, False).items(): s[q + "_OUT"] = w
    s["ROAD"] = road_strip(surf, BORE, BORE + OPEN, items, scale)
    bpyless.write_mesh(f"{base}_mouth", s); info["tris"]["mouth"] = int(sum(len(w["i"]) // 3 for w in s.values()))
    info["street_lamps"] = [to_godot(np.asarray(M)[:3, 3][None])[0].round(2).tolist() for M in hooks["lamps"]]
    info["kind"] = list(k.kind.values()); info["crest"] = round(float(hooks["crest_z"]), 2)
    pl = {w: [to_godot(q[0][::7]).round(2).tolist()] for w, q in hooks["plants"].items() if len(q[0])}; info["plants"] = pl
    mats = sorted({n for pc in ("outer", "near", "mouth") for n in [x["material"] for x in json.load(open(f"{base}_{pc}.json"))["surfaces"]]})
    json.dump(info, open(base + ".json", "w")); return mats, info["tris"]


def textures(sets):
    import cv2
    d = os.path.join(OUT, "build", "tex"); os.makedirs(d, exist_ok=True)
    for n in sorted(sets):
        if os.path.exists(f"{d}/{n}_d.png"):
            continue
        A, R, H = tb.SETS[n][0]()
        H = np.asarray(H, np.float32)
        gy, gx = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) / 2, (np.roll(H, -1, 1) - np.roll(H, 1, 1)) / 2
        ku, kv = H.shape[1] / tb.SETS[n][1], H.shape[0] / tb.SETS[n][2]       # texels per metre
        # normal of a 1 m high relief, scaled in the shader; stored compressed as slope / 40
        q = np.stack([R, H, np.clip(.5 + gx * ku / 80, 0, 1), np.clip(.5 + gy * kv / 80, 0, 1)], -1)
        cv2.imwrite(f"{d}/{n}_a.png", (tb.to_srgb(A)[::-1, :, ::-1] * 255).round().astype(np.uint8))
        cv2.imwrite(f"{d}/{n}_d.png", (np.clip(q, 0, 1)[::-1][..., [2, 1, 0, 3]] * 255).round().astype(np.uint8))
    if not os.path.exists(f"{d}/macro.png"):
        k = dict(h=512, w=2048); u = lambda v: np.clip(.5 + .2 * v, 0, 1)
        run = tb.fn(3, lo=2, slope=1.15, ax=.5, ay=7.0, **k) + .5 * tb.fn(4, lo=2, slope=1.6, **k)
        M = np.stack([u(tb.fn(1, lo=2, slope=1.5, **k)), u(run), u(tb.fn(2, lo=1.5, slope=1.4, ax=1.0, ay=1.6, **k))], -1)
        cv2.imwrite(f"{d}/macro.png", (M[::-1, :, ::-1] * 255).round().astype(np.uint8))


NAME = dict(alps="SWISS ALPS", newyork="NEW YORK")


def signs():
    """The overhead sign of every pair: the next place as the place before it would write it. Small meshes, made for all 90 pairs."""
    for a in tt.ORDER:
        for b in tt.ORDER:
            if a == b:
                continue
            own = tunnel_sign.SIGNS[a]["rows"]                  # written for the next place of the film order; others get the plain name on the same plate
            tunnel_sign.SIGNS[a]["rows"] = own if b == tt.next_of(a) else [(NAME.get(b, b.upper()), .66 if len(NAME.get(b, b)) > 8 else 1.0)]
            t = dict(id="t", role="internal", s0=OPEN, s1=OPEN + BORE, style="themed", to=b); L = OPEN + BORE + .5
            surf = road.Surface(road.Segment(dict(id=a, location=a, control_points=[[0, y, 0] for y in np.linspace(0, L, 9)], shoulder=SH,
                lanes=[dict(id=f"L{i}", width=LW, dir=1) for i in range(LANES)], ego_lane="L1", tunnels=[t])))
            t = surf.seg.tunnels[0]; t["role"], t["to"] = "link_out", b; surf.link = np.zeros_like(np.asarray(surf.link))
            c = tt.context(surf, t, OPEN, OPEN + BORE); tt.signs(c); g = c.m.merged()
            v = g["verts"]; g["verts"] = np.stack([-v[:, 0], OPEN + BORE - (v[:, 1] - OPEN) - OPEN, v[:, 2]], 1)   # same frame as the others: BORE - y is the way in
            s = finish(g, [], CUT, 1e9, 1)
            for w in s.values(): w["col"][:, :3] = math.sqrt(1.0 / 6)
            tunnel_sign.SIGNS[a]["rows"] = own
            bpyless.write_mesh(os.path.join(OUT, "build", "tunnels", f"sign_{SLUG.get(a, a)}_{SLUG.get(b, b)}"), s)


if __name__ == "__main__":
    want = [p for p in tt.ORDER if not sys.argv[1:] or SLUG.get(p, p) in sys.argv[1:]]
    if len(want) > 1:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(3) as ex: res = list(ex.map(build, want))
    else: res = [build(p) for p in want]
    mats = set()
    for p, (m, n) in zip(want, res): print(p, n); mats |= set(m)
    if not sys.argv[1:] or "signs" in sys.argv: signs()
    mats = {m.removesuffix("_OUT") for m in mats}
    textures({tb.SURF[m][0] for m in mats if m in tb.SURF} | {"road"})
    spec = {m: dict(set=tb.SURF[m][0], size=list(tb.SETS[tb.SURF[m][0]][1:]), **tb.SURF[m][1]) for m in tb.SURF}
    json.dump(dict(surfaces=spec, solids={k: list(v) for k, v in tb.SOLID.items()}, glow={k: list(v) for k, v in tb.GLOW.items()}, lens={k: dict(rgb=v["rgb"], lens=v["lens"]) for k, v in tt.LAMPS.items()},
                   bore=BORE, open=OPEN, cut=CUT, half=LANES * LW / 2 + SH + .30), open(os.path.join(OUT, "build", "tunnels", "materials.json"), "w"))
    print(sorted(m for m in mats if m not in tb.SURF and m not in tb.SOLID and m not in tb.GLOW and not m.startswith("TL_Lens")))
