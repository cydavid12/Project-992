#!/usr/bin/env python3
"""Small test street without the built city: houses of the south end of Ocean Drive on their real upper outlines (laser scan, Runtime/data/lidar), with the ground outline guessed from
them, plus fronts of the hotel kit. Writes cache/bench/deco (a Godot project of its own); pictures: Tools/draw --path cache/bench/deco -s shot.gd -- name eye_x,y,z at_x,y,z hour ...
  python3 Runtime/facades/bench/bench.py [--old]      --old: worldgen without places/miami/beach.py. Plain drawn textures stand in for the plaster scans, so judge shapes and colours here, not grain."""
import glob as gl, json, os, re, shutil, sys, types
import numpy as np
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union
HERE = os.path.dirname(os.path.abspath(__file__)); RT = os.path.normpath(os.path.join(HERE, "..", "..")); ROOT = os.path.dirname(RT); WG = os.path.join(RT, "worldgen"); sys.path[:0] = [WG, os.path.join(RT, "facades")]
import wg_common as C
import wg_buildings as WB
OUT = os.path.join(ROOT, "cache/bench/deco")
SCAN = ["1c0d36c2", "3298db7b", "bb4388f7", "1abaf8df", "8f5e9cb8", "da853491", "fe26a5f1", "1abf6a62", "c6e5e760", "080c8eaa", "da2fdbac"]
BOX = {"f4d6e61a": (3032, -289, 3066, -221), "7fc7c58e": (3009, -390, 3037, -334), "1f90b0fa": (3000, -452, 3032, -392), "5d59b23a": (2828, -858, 2848, -826), "e4e524ca": (3008, -331, 3030, -300)}


def path(a, b):
    p = json.load(open(os.path.join(RT, "director/paths/miami.json"))); return np.array([(q[0], -q[2]) for q in p["line"][int(a / 5):int(b / 5) + 1]], float)


class Link:
    def __init__(self, name, p): self.name, self.kind, self.p = name, "secondary", p; self.length = LineString(p).length
    def at(self, s, u=0.0): return np.array(LineString(self.p).interpolate(s).coords[0])


def ground():
    D = C.district("miami"); g = types.SimpleNamespace(D=D); R = C.measured("miami")[1]; full = {k[:8]: k for k in R}; B = []
    for k in SCAN + list(BOX):
        r = R[full[k]]; p = unary_union([Polygon(v["poly"]).buffer(0) for v in r.get("vol", [])[1:]]).buffer(1.6, join_style=2).convex_hull.simplify(.3) if k in SCAN else box(*BOX[k])
        if k == "1c0d36c2": p = unary_union([Polygon(v["poly"]).buffer(0) for v in r["vol"][1:]] + [box(2867, -994, 2882, -964)]).buffer(14, quad_segs=8).buffer(-12.4, quad_segs=6).simplify(.05)
        B.append(dict(id=full[k], rings=[list(p.exterior.coords)], height=r["roof"], kind="building", height_from="height", has_parts=False, floors=None, ground=[1.9] * len(p.exterior.coords)))
    g.links = [Link("Ocean Drive", path(1565, 2260)), Link("South Pointe Drive", path(2270, 2600)), Link("Ocean Drive", path(0, 1250))]
    g.P = types.SimpleNamespace(buildings=B); g.car = unary_union([LineString(l.p).buffer(6.5) for l in g.links]); g.bridge_poly = Polygon(); g.urban = C.region(D["urban"]); g.paved = Polygon(); g.H = lambda q: np.full(np.shape(q)[:-1], 1.75); g.kerb_h = lambda q: np.zeros(len(q))
    return g


def shader(n):
    f = os.path.join(WG, "godot/shaders", n + ".gdshader"); s = open(f if os.path.exists(f) else os.path.join(RT, "places/miami/shaders", n + ".gdshader")).read()
    for i in ("common", "wallfn", "roomfn", "bounce"): s = s.replace("#include " + i, open(os.path.join(WG, "godot/shaders", i + ".inc")).read())
    return s


def textures(d):
    from PIL import Image
    n = 512; r = np.random.default_rng(3)
    def f(p, ax=1, ay=1):
        k = np.hypot(np.fft.rfftfreq(n)[None] * n * ax, np.fft.fftfreq(n)[:, None] * n * ay); z = np.fft.irfft2(np.fft.rfft2(r.standard_normal((n, n))) * np.where(k >= 1, 1 / np.maximum(k, 1) ** p, 0), (n, n)); return np.argsort(np.argsort(z.ravel())).reshape(n, n) / (n * n - 1)
    sv = lambda a, x: Image.fromarray((np.dstack(a) * 255).clip(0, 255).astype(np.uint8)).save(os.path.join(d, x + ".png"))
    h = f(1.1); base = .665 + .05 * (f(1.3) - .5); sv([base, base, base, .8 + .1 * (h - .5)], "plaster_a"); gx, gy = np.gradient(h); sv([.5 + gy * 1.2, .5 + gx * 1.2, h * 0 + 1], "plaster_n")
    g = .665 + .12 * (f(1.7) - .5); sv([g, g * .985, g * .96, g * 0 + .8], "grime_a"); sv([f(1.9), f(1.6, .5, .5), f(.6), f(1.2, .18, 2.6)], "noise_a")
    x = np.indices((n, n)); s = .35 + .3 * f(1.5); sv([s, s * .9, s * .8], "shops_a"); sv([s * 0 + .5] * 3, "signs_a")


def main():
    old = "--old" in sys.argv; os.makedirs(OUT, exist_ok=True); textures(OUT)
    for d in ("shared", "miami"):      # the baked scans, where they exist (Runtime/worldgen/wg_textures.py)
        for f in gl.glob(os.path.join(ROOT, "cache/worldgen", d, "tex", "*.png")): shutil.copy(f, OUT) if not re.match("shops|signs", os.path.basename(f)) else None      # rooms and names stay drawn stand-ins
    if old: WB.OWN["miami"] = None
    city = WB.City(ground()); tri = {}
    for lod in range(3):
        m = C.Mesh()
        for h in city.houses:
            q = city.build(h, lod); m.merge(q); tri.setdefault(h.id[:8] + h.id[36:], [h.style, round(h.H - (h.z_min or 0), 1)]).append(q.tris())
        C.write_glb(os.path.join(OUT, "houses%s_%d.glb" % ("_old" if old else "", lod)), {"houses": m}); print("lod", lod, m.tris(), {k: sum(len(p[1]) for p in v) for k, v in m.parts.items()})
    print("\n".join("%s %s" % q for q in tri.items()))
    for n in ("wall", "facade", "pane", "trim", "glass", "awning", "sign", "sheet", "deck_inside", "ground", "keystone"): open(os.path.join(OUT, n + ".gdshader"), "w").write(shader(n))
    shutil.copy(os.path.join(HERE, "shot.gd"), OUT)
    names = sorted(set(re.findall(r"global uniform (\w+) (\w+)", "".join(open(os.path.join(OUT, f)).read() for f in os.listdir(OUT) if f.endswith(".gdshader")))))
    val = {"p992_lit_home": "0.5", "p992_lit_office": "0.4", "p992_lit_shop": "0.95", "p992_once": "1.0"}
    glob = "".join('%s={\n"type": "%s",\n"value": %s\n}\n' % (n, t, {"float": val.get(n, "0.0"), "vec2": "Vector2(1, 0)", "vec3": "Vector3(0, 0, 0)", "vec4": "Vector4(0, 0, 0, 0)"}.get(t, "0")) for t, n in names)
    open(OUT + "/project.godot", "w").write('config_version=5\n[application]\nconfig/name="deco bench"\n[rendering]\nrendering_device/driver.linuxbsd="vulkan"\nanti_aliasing/quality/msaa_3d=2\nlights_and_shadows/directional_shadow/size=4096\n[shader_globals]\n' + glob)
    real = os.path.join(ROOT, "cache/facades/bench_project")      # the project of bench_towers.py has the sky and light of rt/light: draw there with --path cache/facades/bench_project -s $PWD/cache/bench/deco/shot.gd
    if os.path.isdir(real):
        for f in os.listdir(OUT):
            if f.endswith((".gdshader", ".png", ".glb", ".json")) and not os.path.lexists(os.path.join(real, f)): os.symlink(os.path.join(OUT, f), os.path.join(real, f))
    json.dump(path(1565, 2600).round(2).tolist() , open(OUT + "/road.json", "w"))


if __name__ == "__main__": main()
