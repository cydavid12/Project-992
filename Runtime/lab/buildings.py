"""Building inspector: checks every building near a captured camera against its real footprint, from outside, with rays. It never asks the builder's code.

    python3 Runtime/lab/buildings.py cache/lab/<run> <geo slug>     # adds to <run>/buildings.json and defects.json; needs cache/geo/<slug>
    python3 Runtime/lab/buildings.py --selftest
Rejects (Runtime/CONTRACT.md): floating or missing foundation, wrong proportions or floor heights, misplaced windows, stretched or repeated facades, missing material, bad glass, wrong place relative to the street."""
import json, os, sys
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [HERE, ROOT + "/World"]
import detect
UP = np.array([0, 1, 0.]); GLASS = ("glass", "window", "pane", "glazing")


def is_glass(m):
    n = " ".join(str(m.get(k, "")) for k in ("name", "path", "shader")).lower(); return any(g in n for g in GLASS)


def walls(ring):
    """Sides of a footprint (n, 2: x, z) as start, unit direction, outward normal, length."""
    a = np.asarray(ring, float); a = a[:-1] if np.allclose(a[0], a[-1]) else a; b = np.roll(a, -1, 0); x, z = a.T; s = np.sign((x * np.roll(z, -1) - np.roll(x, -1) * z).sum()); d = b - a; L = np.linalg.norm(d, axis=1); d = d / np.maximum(L, 1e-9)[:, None]; return [(p, u, s * np.array([u[1], -u[0]]), l) for p, u, l in zip(a, d, L) if l > 2.5]


def inside(ring, q):
    a = np.asarray(ring, float); b = np.roll(a, -1, 0); q = q[:, None]; c = (a[:, 1] > q[..., 1]) != (b[:, 1] > q[..., 1]); x = a[:, 0] + (q[..., 1] - a[:, 1]) * (b[:, 0] - a[:, 0]) / np.where(b[:, 1] == a[:, 1], 1e-9, b[:, 1] - a[:, 1]); return (c & (q[..., 0] < x)).sum(1) % 2 == 1


def painted(S, f, Y, W, ground, h):
    """Windows as the picture shows them (a shader may draw them without geometry). The picture is straightened onto the best visible wall; returns None if no wall is seen well enough,
    else (tone contrast in levels, metres between window rows or None, strength of that rhythm 0..1, middle of the wall)."""
    o = np.array(f["camera"]).reshape(3, 4)[:, 3]; best = None
    for p, u, n, l in W:
        if l < 6 or (o[[0, 2]] - p) @ n < 1: continue
        vs, ss = np.arange(1, h - .3, .2), np.arange(.5, l - .5, .2)
        if len(vs) < 30 or len(ss) < 20: continue
        q = p + u * ss[:, None]; X = np.stack([np.broadcast_to(q[:, 0], (len(vs), len(ss))), np.broadcast_to(ground + vs[:, None], (len(vs), len(ss))), np.broadcast_to(q[:, 1], (len(vs), len(ss)))], -1); uv, z = detect.project(f, X); ok = np.isfinite(uv).all(-1) & (uv[..., 0] > 1) & (uv[..., 1] > 1) & (uv[..., 0] < Y.shape[1] - 2) & (uv[..., 1] < Y.shape[0] - 2); d = X - o; L = np.linalg.norm(d, axis=-1); t, _, _ = S.ray(np.broadcast_to(o, d.shape).reshape(-1, 3), (d / L[..., None]).reshape(-1, 3)); ok &= t.reshape(L.shape) > L - 1.5
        dv = np.abs(np.gradient(np.nan_to_num(uv[..., 1]), axis=0)) / .2; du = np.linalg.norm(np.gradient(np.nan_to_num(uv), axis=1), axis=-1) / .2; ok &= (dv > 4) & (du > 1.5)          # picture pixels per metre of wall
        if ok.sum() > (best[0] if best else 1200): best = (ok.sum(), X, uv, ok, vs, (p[0] + u[0] * l / 2, ground + h / 2, p[1] + u[1] * l / 2))
    if best is None: return None
    from scipy import ndimage as ndi
    _, X, uv, ok, vs, mid = best; P = np.where(ok, ndi.map_coordinates(Y, [np.nan_to_num(uv[..., 1]) - .5, np.nan_to_num(uv[..., 0]) - .5], order=1, mode="nearest"), np.nan); lowp = ndi.gaussian_filter(np.nan_to_num(P), 12) / np.maximum(ndi.gaussian_filter(ok.astype(float), 12), 1e-3); D = np.where(ok, P - lowp, 0); con = float(D[ok].std()); a, per = [], np.arange(6, len(vs) // 2)
    for k in per: m = ok[k:] & ok[:-k]; x, y = D[k:][m], D[:-k][m]; a.append((x * y).mean() / max(np.sqrt((x ** 2).mean() * (y ** 2).mean()), 1e-6) if m.sum() > 400 else 0)
    a = np.array(a); pk = np.flatnonzero((a[1:-1] > a[:-2]) & (a[1:-1] >= a[2:])) + 1 if len(a) > 2 else []; pk = [i for i in pk if a[i] > .8 * a[pk].max()] if len(pk) else []
    return con, round(float(per[pk[0]] * .2), 2) if len(pk) else None, float(a[pk[0]]) if len(pk) else 0., mid


def inspect(S, B, eye, reach=220, limit=400, f=None, pic=None):
    """B: [{id, ring (x, z), height, source: how sure the height is}] in scene coordinates."""
    out = []; faces = {}; glass = np.array([is_glass(m) for m in S.mats]); none = np.array([m["type"] == "none" or m.get("shader") == "MISSING" for m in S.mats]); drawn = np.array([m["type"] == "ShaderMaterial" for m in S.mats])
    B = sorted((b for b in B if np.linalg.norm(np.mean(b["ring"], 0) - eye[[0, 2]]) < reach), key=lambda b: np.linalg.norm(np.mean(b["ring"], 0) - eye[[0, 2]]))[:limit]
    def bad(b, k, t, sev, p): out.append(dict(building=str(b["id"]), kind=k, text=t, severity=sev, pos=[round(float(v), 2) for v in p]))
    for b in B:
        W = walls(b["ring"]); r = np.asarray(b["ring"], float); lo, hi = r.min(0), r.max(0)
        if not W: continue
        g = np.stack(np.meshgrid(np.linspace(lo[0], hi[0], 12), np.linspace(lo[1], hi[1], 12)), -1).reshape(-1, 2); g = g[inside(r, g)]; c = r.mean(0)
        if len(g) < 4 or np.prod(hi - lo) < 40: continue                     # kiosks and lifeguard towers are furniture
        # ground just outside the walls (balconies, awnings and neighbours' roofs also stop the probes, so the low ones count), roof inside
        sp = np.concatenate([p + u * (np.linspace(.12, .88, 6) * l)[:, None] + n * e for p, u, n, l in W for e in (1.0, 3.0, 5.5)]); t, k, _ = S.ray(np.c_[sp[:, 0], np.full(len(sp), 900.), sp[:, 1]], -UP); y = 900 - t; y = y[np.isfinite(y)]
        if not len(y): continue
        ground = float(np.percentile(y, 10)); t, k, _ = S.ray(np.c_[g[:, 0], np.full(len(g), 900.), g[:, 1]], -UP); top = 900 - t; up = np.isfinite(top) & (top > ground + 2); at = (c[0], ground, c[1])
        if up.mean() < .35: bad(b, "missing", f"no building on its real footprint ({hi[0] - lo[0]:.0f} x {hi[1] - lo[1]:.0f} m; {100 * up.mean():.0f} % covered)", 6, at); continue
        h = float(np.percentile(top[up], 75)) - ground
        if b.get("height") and b.get("source") in ("measured", "height") and abs(h - b["height"]) > max(3, .25 * b["height"]): bad(b, "proportions", f"{h:.1f} m high, {b['height']:.1f} m in reality", 5 + min(3, abs(h / b["height"] - 1) * 2), (c[0], ground + h, c[1]))
        gap = tot = 0; high = []; sig = []; free = 0; best = None
        for p, u, n, l in W:
            s = np.arange(.4, l - .3, .5); s = s if len(s) else np.array([l / 2]); foot = p + u * s[:, None]; o2 = foot + n * 1.4; t, k, _ = S.ray(np.c_[o2[:, 0], np.full(len(s), ground + 2.5), o2[:, 1]], -UP); gy = ground + 2.5 - t; ok = np.isfinite(gy) & (np.abs(gy - ground) < 2.4); d = np.array([-n[0], 0, -n[1]])
            if ok.sum() < 3: continue
            # is there any wall at all above the foot, and does it reach the ground?
            above, _, _ = S.ray(np.c_[o2[:, 0], gy + 1.6, o2[:, 1]], d); base, _, _ = S.ray(np.c_[o2[:, 0], gy + .06, o2[:, 1]], d); e = ok & (above < 2.6); m = e & (base > above + 1.0); gap += m.sum(); tot += e.sum()
            if m.any(): z = np.full(m.sum(), 1.6)
            for v in (1., .7, .5, .4, .3, .2, .1) if m.any() else (): a, _, _ = S.ray(np.c_[o2[m, 0], gy[m] + v, o2[m, 1]], d); z[(a <= above[m] + 1.0) & (z > v)] = v
            if m.any(): high += z.tolist()
            if l < 5 or best is not None and l <= best[0]: continue
            # raster of the facade: what material and how deep, 0.25 m apart
            vs = np.arange(.3, max(h - .3, .8), .25); ss = np.arange(.3, l - .3, .25); q = p[None, None] + u * ss[None, :, None] + n * 3.0; X = np.broadcast_to(q[..., 0], (len(vs), len(ss))); Z = np.broadcast_to(q[..., 1], X.shape); Y = np.broadcast_to(ground + vs[:, None], X.shape); t, k, bc = S.ray(np.stack([X, Y, Z], -1).reshape(-1, 3), np.broadcast_to(d, (X.size, 3))); t = t.reshape(X.shape); k = k.reshape(X.shape); w = (k >= 0) & (t < 5.5)
            if w.mean() > .5: best = (l, p, u, n, vs, ss, t, k, w)
        if tot and gap / tot > .25: bad(b, "foundation", f"{100 * gap / tot:.0f} % of the wall foot hangs above the ground, by about {np.median(high):.1f} m", min(9, 3 + 6 * float(np.median(high)) + 2 * gap / tot), at)
        if best is None: continue
        l, p, u, n, vs, ss, t, k, w = best; M = np.where(w, S.M[k], -1); G = w & glass[M]; mid = (p[0] + u[0] * l / 2, ground + h / 2, p[1] + u[1] * l / 2)
        if (w & none[M]).mean() > .01: bad(b, "material", f"{100 * (w & none[M]).mean():.0f} % of the facade has no material", 9, mid)
        by_shader = (w & drawn[M]).mean() > .3; relief = float(np.std(np.clip(t[w] - np.median(t[w]), -1, 1)))
        if not by_shader and G.mean() < .02 and h > 4 and l > 6: bad(b, "windows", f"facade {l:.0f} m wide and {h:.0f} m high without windows on this side", 5 + min(3, h / 20), mid)
        if f is not None and G.mean() < .02 and h > 6:
            r_ = painted(S, f, pic, W, ground, h)
            if r_:
                con, step, how, m2 = r_
                if con < 3: bad(b, "windows", f"no windows visible in the picture: the wall varies by only {con:.1f} levels", 6 + min(2, h / 30), m2)
                elif step and how > .35 and not 2.4 <= step <= 5.3: bad(b, "floors", f"drawn window rows repeat every {step:.1f} m (real storeys: 2.5 to 5 m)", 5, m2)
        if relief < .012 and h > 4 and l > 6: bad(b, "flat facade", f"facade {l:.0f} x {h:.0f} m is one plane: no reveals, frames, balconies or ledges", 4 + min(3, h / 30), mid)
        if G.mean() >= .02:
            row = G.mean(1) > .5 * np.percentile(G.mean(1), 90); st = vs[1:][np.diff(row.astype(int)) == 1]; fh = np.diff(st)
            if len(fh) >= 2 and not 2.3 <= np.median(fh) <= 5.2 : bad(b, "floors", f"window rows are {np.median(fh):.1f} m apart (real storeys: 2.5 to 5 m)", 6, mid)
            v = G[(vs > h - .5)].mean() if (vs > h - .5).any() else 0
            if v > .3 and G.mean() < .6: bad(b, "windows", "windows run into the roof edge", 5, mid)
            e = max(G[:, 0].mean(), G[:, -1].mean())
            if e > .2 and G.mean() < .5: bad(b, "windows", "windows are cut by the corner of the building", 5, mid)
            gm = [S.mats[m] for m in np.unique(M[G])]
            if all(m.get("rough", 0) > .35 and not m.get("rough_tex") for m in gm if m["type"].endswith("Material3D")) and any(m["type"].endswith("Material3D") for m in gm): bad(b, "glass", "panes are matt (roughness over 0.35): they cannot mirror the street", 5, mid)
        tri = np.unique(k[w]); e1, e2, u1, u2 = S.P[tri, 1] - S.P[tri, 0], S.P[tri, 2] - S.P[tri, 0], S.U[tri, 1] - S.U[tri, 0], S.U[tri, 2] - S.U[tri, 0]; m1 = np.linalg.norm(e1, axis=1); ax = e1 / np.maximum(m1, 1e-9)[:, None]; x2 = (e2 * ax).sum(1); y2 = np.maximum(np.linalg.norm(e2 - x2[:, None] * ax, axis=1), 1e-9); j1 = u1 / np.maximum(m1, 1e-9)[:, None]; j2 = (u2 - j1 * x2[:, None]) / y2[:, None]; q_ = (j1 ** 2 + j2 ** 2).sum(1); de = np.abs(j1[:, 0] * j2[:, 1] - j1[:, 1] * j2[:, 0]); rr = np.sqrt(np.maximum(q_ ** 2 / 4 - de ** 2, 0)); ra = np.sqrt((q_ / 2 + rr) / np.maximum(q_ / 2 - rr, 1e-12)); tx = np.array([bool(m.get("tex")) and not m.get("triplanar") for m in S.mats])[S.M[tri]]; hit = np.isin(k, tri[tx & np.isfinite(ra) & (ra > 4)]) & w
        if hit.mean() > .1: bad(b, "stretched", f"facade texture stretched on {100 * hit.mean():.0f} % of the wall", 7, mid)
        # fingerprint: the same facade at the same size on another building
        cell = (t[:len(vs) // 4 * 4, :len(ss) // 4 * 4] < np.median(t[w]) - .03) | G[:len(vs) // 4 * 4, :len(ss) // 4 * 4]; tint = hash(tuple(np.round(S.mats[np.bincount(M[w]).argmax()].get("albedo", [0]), 2))); key = (round(l, 1), cell.shape, tint, np.packbits(cell).tobytes())
        if cell.any(): faces.setdefault(key, []).append((b, mid))
    for L in faces.values():
        if len(L) > 1: bad(L[0][0], "clone", f"{len(L)} buildings have exactly the same facade and colour: " + ", ".join(str(b["id"]) for b, _ in L[:5]), 4 + min(4, len(L) / 2), L[0][1])
    return sorted(out, key=lambda r: -r["severity"]), len(B)


def footprints(slug):
    import geo
    p = geo.Place(slug); out = []
    for i, b in enumerate(p.buildings):
        r = np.asarray(b["rings"][0], float)[:, :2]; out.append(dict(id=b.get("name") or i, ring=np.c_[r[:, 0], -r[:, 1]], height=b.get("height"), source=b.get("height_from")))
    return out, p


def main(run, slug):
    meta = json.load(open(run + "/run.json")); B, p = footprints(slug); seen = {}; n = 0
    for sh in meta["shots"]:
        if sh.get("skipped"): continue
        f = sh["frames"]["still"][0]
        if "world" in ((f.get("state") or {}).get("standins") or []): print(sh["id"], "world is a stand-in: not inspected"); continue
        o = np.array(f["camera"]).reshape(3, 4)[:, 3]; org = np.array(sh.get("origin", [0, 0, 0]), float); S = detect.Scene(run, sh["geometry"], (o, 400)); Y = np.asarray(Image.open(f"{run}/{f['file']}").convert("L"), np.float32); L, c = inspect(S, [dict(b, ring=b["ring"] - org[[0, 2]]) for b in B], o, f=f, pic=Y); n += c
        for r in L: r["pos"] = [round(a + b, 2) for a, b in zip(r["pos"], org)]; r["shot"] = sh["id"]; seen.setdefault((r["building"], r["kind"]), r)
    rows = sorted(seen.values(), key=lambda r: -r["severity"]); json.dump(dict(inspected=n, faults=rows), open(run + "/buildings.json", "w"), indent=1); D = [d for d in json.load(open(run + "/defects.json")) if not d["kind"].startswith("building")]
    D += [dict(shot=r["shot"], kind="building " + r["kind"], severity=round(r["severity"], 1), text=f"building {r['building']}: {r['text']}", object="building", pos=r["pos"], box=None, value=None, owner="worldgen") for r in rows]; json.dump(D, open(run + "/defects.json", "w"), indent=1); print(f"{n} buildings inspected, {len(rows)} faults"); return rows


def selftest():
    """Six houses with one planted fault each, and two good ones."""
    P, U, M = [], [], []; mats = [dict(type="StandardMaterial3D", name=n, rough=r, tex=dict(w=1), albedo=[v, 1, 1, 1], cull=0, alpha=0) for n, r, v in (("wall", .9, .5), ("glass", .05, 0), ("matt_glass", .7, 0), ("wall_b", .9, .8))] + [dict(type="none")]
    def quad(a, b, c, d, m, uv=1., st=1.):
        q = np.array([a, b, c, d], float); e = np.linalg.norm(q[1] - q[0]), np.linalg.norm(q[3] - q[0]); t = np.array([[0, 0], [e[0] * st, 0], [e[0] * st, e[1]], [0, e[1]]]) * uv
        for i in ((0, 2, 1), (0, 3, 2)): P.append(q[list(i)]); U.append(t[list(i)]); M.append(m)
    quad((-100, 0, 100), (200, 0, 100), (200, 0, -100), (-100, 0, -100), 0); B = []
    def house(i, x, w=12, d=9, h=12, y0=0., wall=0, gl=1, fh=3., st=1., win=True, real=None, build=True, shift=0.):
        B.append(dict(id=i, ring=[(x, 0), (x + w, 0), (x + w, -d), (x, -d), (x, 0)], height=real or h, source="measured"))
        if not build: return
        quad((x, y0, 0), (x + w, y0, 0), (x + w, h, 0), (x, h, 0), wall, st=st); quad((x + w, y0, 0), (x + w, y0, -d), (x + w, h, -d), (x + w, h, 0), wall, st=st); quad((x + w, y0, -d), (x, y0, -d), (x, h, -d), (x + w, h, -d), wall, st=st); quad((x, y0, -d), (x, y0, 0), (x, h, 0), (x, h, -d), wall, st=st); quad((x, h, 0), (x + w, h, 0), (x + w, h, -d), (x, h, -d), 0)
        if win:
            for f in np.arange(.9, h - 1.8, fh):
                for c in np.arange(1.2 + shift, w - 2, 3): quad((x + c, f, .05), (x + c + 1.5, f, .05), (x + c + 1.5, f + 1.3 * min(1, fh / 3), .05), (x + c, f + 1.3 * min(1, fh / 3), .05), gl)
    house("good_a", 0); house("good_b", 15, w=14, wall=3, shift=.4); [quad((14.5, 12 - q, 1.8), (29.5, 12 - q, 1.8), (29.5, 12 - q, -10.8), (14.5, 12 - q, -10.8), 3) for q in (.5,)]; house("foundation", 32, y0=.6, w=13); house("proportions", 48, real=22, w=11); house("windows", 62, win=False, w=10); house("floors", 75, fh=1.8, w=12.5); house("glass", 90, gl=2, w=13.5); house("stretched", 106, st=.05, w=11.5); house("material", 120, wall=4, w=12.2); house("missing", 135, build=False); house("clone_1", 150, w=15); house("clone_2", 168, w=15)
    S = detect.Scene.__new__(detect.Scene); S.P, S.U, S.M = np.array(P), np.array(U), np.array(M); S.I = S.M * 0; S.C = S.I; S.mats = mats; S.o = np.zeros(3); n = np.cross(S.P[:, 2] - S.P[:, 0], S.P[:, 1] - S.P[:, 0]); S.N = n / np.linalg.norm(n, axis=1)[:, None]; S.double = np.zeros(5, bool); from embreex import rtcore_scene; from embreex.mesh_construction import TriangleMesh; S.rt = rtcore_scene.EmbreeScene(); TriangleMesh(S.rt, S.P.astype(np.float32))
    L, c = inspect(S, B, np.array([80, 2, 20.])); bad = 0
    for b in B:
        got = {r["kind"] for r in L if r["building"] == b["id"]}; want = {"clone"} if b["id"] == "clone_1" else set() if b["id"].startswith(("good", "clone")) else {b["id"]}; ok = got == want or (want and want <= got and b["id"] in ("windows",)); bad += not ok; print(" ", "right" if ok else "WRONG", b["id"], got or "no fault")
    # windows that exist only in the picture: paint them on the plain house as the camera would see it
    b = next(b for b in B if b["id"] == "windows"); cam = [1, 0, 0, 67., 0, 1, 0, 5., 0, 0, 1, 14.]; f = dict(camera=cam, fov=70, keep_width=True, size=[1280, 720]); o, D = detect.cam_rays(f, 1280); t, k, _ = S.ray(np.broadcast_to(o, D.shape).reshape(-1, 3), D.reshape(-1, 3)); X = o + D * np.where(np.isfinite(t), t, 0).reshape(720, 1280, 1); rg = np.random.default_rng(0).normal(0, 1, (720, 1280))
    for nm, fh, want in (("storeys of 3 m", 3., set()), ("no windows drawn", 0, {"windows"}), ("rows every 1.8 m", 1.8, {"floors"})):
        Y = 150 + rg if not fh else np.where(((X[..., 1] - 1) % fh < fh * .45) & ((X[..., 0] - 62.6) % 3 < 1.5), 60, 150) + rg; L, _ = inspect(S, [dict(b)], o, f=f, pic=Y.astype(np.float32)); got = {(r["kind"]) for r in L if "picture" in r["text"] or "drawn" in r["text"]}; ok = got == want; bad += not ok; print(" ", "right" if ok else "WRONG", "picture:", nm, got or "no fault", painted(S, f, Y.astype(np.float32), walls(b["ring"]), 0., 12.)[:3])
    print("BUILDING SELF-TEST", "PASSED" if not bad else "FAILED"); return bad


if __name__ == "__main__": sys.exit(bool(selftest())) if sys.argv[1] == "--selftest" else main(sys.argv[1].rstrip("/"), sys.argv[2])
