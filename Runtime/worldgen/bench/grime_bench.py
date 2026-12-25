"""Small test street for walls, kerbs and barriers without the built city -> cache/bench/grime, a Godot project of its own. Invented houses, but built by the real code of the factory.
    python3 Runtime/worldgen/bench/grime_bench.py [git revision for the "before" shaders]
    Tools/draw --path cache/bench/grime -s shot.gd -- <old|new|bare> <out folder> [view ...]      bare: new shaders, decals hidden
Drawn textures stand in for the plaster scans (no Poly Haven here): judge dirt and shapes, not grain."""
import json, os, re, shutil, subprocess, sys, types
import numpy as np
from shapely.geometry import LineString, Polygon, box
HERE = os.path.dirname(os.path.abspath(__file__)); WG = os.path.dirname(HERE); ROOT = os.path.normpath(os.path.join(WG, "..", "..")); sys.path.insert(0, WG)
import wg_common as C
import wg_buildings as WB
import wg_grime as GR
import grime_tex
OUT = os.path.join(ROOT, "cache/bench/grime")
#        x from, width, depth, side of the street (1 north), height, floors
HOUSES = [(0, 21, 16, 1, 10.4), (24, 13, 14, 1, 7.4), (39, 27, 15, 1, 13.5), (69, 16, 13, 1, 7.6), (88, 24, 18, 1, 34.0), (0, 17, 14, -1, 7.2), (20, 25, 15, -1, 10.6), (48, 12, 12, -1, 4.6), (63, 22, 16, -1, 13.2), (88, 19, 14, -1, 10.1)]


class Link:
    def __init__(self, name, p): self.name, self.kind, self.p = name, "secondary", np.array(p, float); self.length = LineString(p).length
    def at(self, s, u=0.0): return np.array(LineString(self.p).interpolate(s).coords[0])


def ground():
    D = {**C.district("miami"), "detail_box": [-500, -500, 500, 500], "commercial_zones": [], "commercial_streets": ["Shop Street"], "slug": "miami"}; D.pop("skyline", None); D.pop("glass_zone", None)
    g = types.SimpleNamespace(D=D, bridges=[])
    B = []
    for i, (x, w, d, s, h) in enumerate(HOUSES):
        y = (10.2, 10.2 + d) if s > 0 else (-10.2 - d, -10.2)
        B.append(dict(id="bench-%02d" % i, rings=[list(box(x, y[0], x + w, y[1]).exterior.coords)], height=h, kind="building", height_from="height", has_parts=False, floors=None, ground=[0.0] * 5))
    g.links = [Link("Quiet Street", [(-60, 0), (62, 0)]), Link("Shop Street", [(62, 0), (180, 0)])]
    g.P = types.SimpleNamespace(buildings=B); g.car = box(-80, -6, 200, 6); g.bridge_poly = Polygon(); g.urban = box(-500, -500, 500, 500); g.paved = Polygon(); g.kerbed = lambda: g.urban
    g.H = lambda q: 0.0 if np.ndim(q) == 1 else np.zeros(len(q)); g.kerb_h = lambda q: np.full(len(q), .15)
    return g


def city():
    keep, C.measured = C.measured, lambda slug: ({}, {})
    try: return WB.City(ground())
    finally: C.measured = keep


def sweep(m, mat, a, b, n, prof, h=1.0, **kw):
    """A profile [(outwards, up)] drawn along points a -> b, like wg_ground.kerbs and barriers."""
    s = np.r_[0, np.cumsum(np.hypot(*(b - a).T))]
    for (o0, h0), (o1, h1) in zip(prof, prof[1:]):
        P = lambda q, o, z: np.c_[q + n * o, np.full(len(q), z)]
        m.quads(mat, np.stack([P(b, o0, h0), P(a, o0, h0), P(a, o1, h1), P(b, o1, h1)], 1), uv=np.stack([np.c_[s[1:], 0 * s[1:] + h0], np.c_[s[:-1], 0 * s[1:] + h0], np.c_[s[:-1], 0 * s[1:] + h1], np.c_[s[1:], 0 * s[1:] + h1]], 1), **kw)


def street(m, r):
    x = np.arange(-60, 150, 3.7)
    K = [(0, 0), (.012, .0825), (.03, .129), (.06, .147), (.09, .15), (.15, .15)]
    for s in (1, -1):
        a = np.c_[x[:-1], np.full(len(x) - 1, 6.0 * s)] if s < 0 else np.c_[x[1:], np.full(len(x) - 1, 6.0)]
        b = np.c_[x[1:], np.full(len(x) - 1, 6.0 * s)] if s < 0 else np.c_[x[:-1], np.full(len(x) - 1, 6.0)]
        if s > 0: a, b = a[::-1], b[::-1]
        sweep(m, "kerb", a, b, np.array([0.0, s]), K)
    P = [(.35, -.15), (.35, .08), (.52, .33), (.58, 1.0), (.76, 1.0), (.99, .33), (1.0, -.3)]
    x = np.arange(-60, -14, 3.4); a, b = np.c_[x[1:], np.full(len(x) - 1, 5.0)][::-1], np.c_[x[:-1], np.full(len(x) - 1, 5.0)][::-1]
    sweep(m, "barrier", a, b, np.array([0.0, 1.0]), P, col=(.62, .60, .55, .8), uv2=(1.4, 0))
    GR.edges(m, r, m)


def shader(n, rev=None):
    d = "Runtime/worldgen/godot/shaders/"
    get = lambda f: subprocess.run(["git", "-C", ROOT, "show", rev + ":" + d + f], capture_output=True, text=True, check=True).stdout if rev else open(os.path.join(ROOT, d, f)).read()
    s = get(n + ".gdshader")
    for i in ("common", "wallfn", "roomfn", "bounce"): s = s.replace("#include " + i, get(i + ".inc"))
    return s


def textures(d):
    from PIL import Image
    n = 512; r = np.random.default_rng(3)
    def f(p, ax=1, ay=1):
        k = np.hypot(np.fft.rfftfreq(n)[None] * n * ax, np.fft.fftfreq(n)[:, None] * n * ay); z = np.fft.irfft2(np.fft.rfft2(r.standard_normal((n, n))) * np.where(k >= 1, 1 / np.maximum(k, 1) ** p, 0), (n, n)); return np.argsort(np.argsort(z.ravel())).reshape(n, n) / (n * n - 1)
    sv = lambda a, x: Image.fromarray((np.dstack(a) * 255).clip(0, 255).astype(np.uint8)).save(os.path.join(d, x + ".png"))
    h = f(1.1); base = .665 + .05 * (f(1.3) - .5); sv([base, base, base, .8 + .1 * (h - .5)], "plaster_a"); gx, gy = np.gradient(h); sv([.5 + gy * 1.2, .5 + gx * 1.2, h * 0 + 1], "plaster_n")
    g = .665 + .12 * (f(1.7) - .5); sv([g, g * .985, g * .96, g * 0 + .8], "grime_a"); sv([f(1.9), f(1.6, .35, .35), f(.6, .05, .05), f(1.2, .18, 2.6)], "noise_a")
    s = .35 + .3 * f(1.5); sv([s, s * .9, s * .8], "shops_a"); sv([s * 0 + .5] * 3, "signs_a")


def main():
    os.makedirs(OUT, exist_ok=True)
    if not os.path.exists(OUT + "/noise_a.png"): textures(OUT)
    if not os.path.exists(OUT + "/grime_decals_a.png") or os.path.getmtime(grime_tex.__file__) > os.path.getmtime(OUT + "/grime_decals_a.png"): grime_tex.write(OUT)
    K = city(); m = C.Mesh()
    for h in K.houses:
        q = K.build(h, 0); m.merge(q)
        print(h.id, h.style, "age %.2f" % h.age, "fresh" if GR.fresh(h.seed) else "", "decals", sum(len(p[1]) for p in q.parts.get("grime", [])) // 2, "triangles", q.tris())
    street(m, C.rng("bench", "edges"))
    print({k: sum(len(p[1]) for p in v) for k, v in m.parts.items()}); C.write_glb(OUT + "/street.glb", {"houses": m})
    names = ("wall", "facade", "pane", "trim", "glass", "awning", "sign", "sheet", "deck_inside", "ground"); src = ""
    for n in names + ("grime",): s = shader(n); src += s; open(f"{OUT}/new_{n}.gdshader", "w").write(s)
    for n in names: open(f"{OUT}/old_{n}.gdshader", "w").write(shader(n, sys.argv[1] if len(sys.argv) > 1 else "e9d03b0"))
    d = "Runtime/streets/godot/streets/"; inc = open(os.path.join(ROOT, d, "surface.gdshaderinc")).read()
    for k in ("new", "old"):
        s = open(os.path.join(ROOT, d, "furniture.gdshader")).read() if k == "new" else subprocess.run(["git", "-C", ROOT, "show", (sys.argv[1] if len(sys.argv) > 1 else "e9d03b0") + ":" + d + "furniture.gdshader"], capture_output=True, text=True, check=True).stdout
        s = s.replace('#include "surface.gdshaderinc"', inc); src += s; open(f"{OUT}/{k}_furniture.gdshader", "w").write(s)
    shutil.copy(HERE + "/grime_shot.gd", OUT + "/shot.gd")
    val = {"p992_lit_home": ".3", "p992_lit_office": ".4", "p992_lit_shop": ".95", "p992_once": "1.0"}
    glob = "".join('%s={\n"type": "%s",\n"value": %s\n}\n' % (n, t, {"float": val.get(n, "0.0"), "vec2": "Vector2(1, 0)", "vec3": "Vector3(0, 0, 0)"}[t]) for t, n in sorted(set(re.findall(r"global uniform (\w+) (\w+)", src))))
    open(OUT + "/project.godot", "w").write('config_version=5\n[application]\nconfig/name="grime bench"\n[rendering]\nrendering_device/driver.linuxbsd="vulkan"\nanti_aliasing/quality/msaa_3d=2\nlights_and_shadows/directional_shadow/size=4096\n[shader_globals]\n' + glob)


if __name__ == "__main__": main()
