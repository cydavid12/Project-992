"""Old lava close to the road: angular blocks almost buried under thick rounded cushions of grey-green moss, and still pools in the hollows."""
import math

import bpy
import numpy as np

import air
import terrain as T
from terrain_core import facets, fbm, smooth, worley


def mound(seed, half=4.2, cell=.085):
    """One hummock: rock slabs tilted this way and that, cushions of moss swelling over them, open clefts between."""
    n = int(2 * half / cell) + 1; g = np.linspace(-half, half, n); X, Y = np.meshgrid(g, g, indexing="ij"); rr = np.hypot(X, Y) / half + .28 * fbm(X / 1.6, Y / 1.6, 3, seed=seed + 1); body = smooth(1.0, .30, rr)
    rock = .50 * body * (1 + 1.0 * fbm(X / 1.9, Y / 1.9, 3, seed=seed + 2)) + .55 * body * facets(X / 1.5, Y / 1.5, seed + 3, .9) + .24 * body * facets(X / .6, Y / .6, seed + 6, .9) + .07 * facets(X / .25, Y / .25, seed + 4, .8) * body
    sm = rock.copy()
    for _ in range(22):                                       # moss bridges the gaps: a heavily smoothed skin over the rock
        sm = np.maximum(.25 * (np.roll(sm, 1, 0) + np.roll(sm, -1, 0) + np.roll(sm, 1, 1) + np.roll(sm, -1, 1)), rock - .16)
    dome = 0
    for w, h, k in ((1.25, .30, 5), (.60, .16, 6), (.27, .05, 7)):
        f1 = worley(X / w + .3 * fbm(X, Y, 2, seed=seed + k), Y / w, seed + k)[0]; dome = dome + h * np.sqrt(np.clip(1 - (f1 / .78) ** 2, 0, 1))
    moss = sm - .05 + dome * smooth(1.05, .7, rr) - .42 * smooth(.22, .50, fbm(X / 1.1 + 5, Y / 1.1, 3, seed=seed + 9) + .25)
    z = np.maximum(rock, moss); m = smooth(-.02, .05, moss - rock); z = z - .55 * smooth(.72, 1.08, rr) - .10
    i, j = np.meshgrid(np.arange(n - 1), np.arange(n - 1), indexing="ij"); q = (i * n + j).ravel(); F = np.c_[q, q + n, q + n + 1, q + 1]; F = F[(rr < 1.12).ravel()[F].any(1)]
    hue = fbm(X / 1.3, Y / 1.3, 3, seed=seed + 11); u, inv = np.unique(F, return_inverse=True); V = np.c_[X.ravel(), Y.ravel(), z.ravel()][u]
    return T.MeshData(V, [inv.reshape(-1, 4)], dict(moss=(m * (1 - .4 * smooth(.1, .4, hue))).ravel()[u], grass=(m * .4 * smooth(.1, .4, hue)).ravel()[u], rock=(1 - m).ravel()[u]))


def material():
    """Woolly fringe-moss, grey-green and dry on the crowns, darker and wetter in the clefts, over black rock with pale lichen."""
    m = bpy.data.materials.new("P992_Ice_Moss"); m.use_nodes = True; t = m.node_tree; N = air.Nodes(t); b = t.nodes["Principled BSDF"]; geo = N.new("NewGeometry", 0); obj = N.new("TexCoord", 3); mix = lambda f, a, c: N.new("MixRGB", 0, i0=f, i1=a, i2=c); A = lambda k: N.new("Attribute", 2, props=dict(attribute_name=k))
    big = N.new("TexNoise", 0, Vector=obj, Scale=.8, Detail=4.0); f = N.new("TexNoise", 0, Vector=obj, Scale=16.0, Detail=6.0, Roughness=.7); w = N.new("TexNoise", 0, Vector=obj, Scale=70.0, Detail=3.0); pt = N.new("NewGeometry", 7)
    c = mix(N.step(.36, .62, big), (.215, .225, .085, 1), (.315, .305, .160, 1)); c = mix(A("grass"), c, (.155, .125, .050, 1)); c = mix(N.m("MULTIPLY", N.step(.52, .40, pt), .75), c, (.060, .068, .024, 1)); c = mix(N.step(.62, .38, f), c, mix(.45, c, (.09, .10, .035, 1)))
    r = mix(N.step(.60, .67, N.m("ADD", N.m("MULTIPLY", big, .4), N.m("MULTIPLY", f, .6))), (.030, .030, .032, 1), (.22, .22, .19, 1)); k = N.m("ADD", A("moss"), A("grass"), clamp=True); k = N.step(.30, .62, N.m("ADD", N.m("MULTIPLY", k, .8), N.m("MULTIPLY", f, .2)))
    t.links.new(mix(k, r, c), b.inputs["Base Color"]); t.links.new(N.m("ADD", .55, N.m("MULTIPLY", k, .42)), b.inputs["Roughness"]); t.links.new(N.m("MULTIPLY", k, .35), b.inputs["Sheen Weight"]); b.inputs["Specular IOR Level"].default_value = .3
    t.links.new(N.new("Bump", 0, Height=N.m("ADD", f, N.m("MULTIPLY", w, .4)), Distance=.05, Strength=.9), b.inputs["Normal"]); return m


def build(col, near, at, length, step, seed=12):
    r = np.random.default_rng(seed); n = 5200; s = r.uniform(0, length, n); side = np.where(r.uniform(0, 1, n) < .72, -1, 1); u = side * (8.2 + 88 * r.uniform(0, 1, n) ** 1.5)
    mat = material()
    # flows, not an even sprinkle: thick in some stretches, open moss and sand in others
    p = at(s, u); dens = fbm(p[:, 0] / 38, p[:, 1] / 38, 3, seed=seed + 1); k = dens + .30 * r.uniform(-1, 1, n) > -.34; m = near.masks(p[:, 0], p[:, 1]); k &= (m["sand"] < .25) & (near.slope_deg(p[:, 0], p[:, 1]) < 34); k &= ~((s > 40) & (s < 236) & (np.abs(u) < 60))
    p, s, u, d = p[k], s[k], u[k], dens[k]; p[:, 2] = near.height(p[:, 0], p[:, 1]); nm = near.normal(p[:, 0], p[:, 1]); size = np.clip(r.uniform(.45, 1.05, len(p)) * (.75 + 1.2 * np.clip(d + .1, 0, .6)), .22, 1.6)
    size = np.minimum(size, (np.abs(u) - 6.9) / 4.1); src = [mound(seed + 20 * i).build(col, f"P992_Ice_Mound{i}", mat) for i in range(8)]; out = []
    # one small quad per mound: Blender draws the mound on it (face instancing), so thousands cost no scene objects
    kind = r.integers(8, size=len(p)); a = r.uniform(0, 6.283, len(p)); x = np.c_[np.cos(a), np.sin(a), 0 * a]; x -= nm * np.sum(x * nm, 1)[:, None]; x /= np.linalg.norm(x, axis=1)[:, None]; y = np.cross(nm, x); c = p - [0, 0, .06]; st = np.array(step, float)
    for i, o in enumerate(src):
        k = kind == i; h = (size[k] / 2)[:, None]; q = np.stack([c[k] - h * x[k] - h * y[k], c[k] + h * x[k] - h * y[k], c[k] + h * x[k] + h * y[k], c[k] - h * x[k] + h * y[k]], 1)
        lap = p[k][:, :2] @ st[:2] / (st[:2] @ st[:2]) * length; q = np.concatenate([q, q[lap < 560] + st, q[lap > 860] - st]); m = bpy.data.meshes.new(f"P992_Ice_MossAt{i}"); m.from_pydata(q.reshape(-1, 3).tolist(), [], np.arange(4 * len(q)).reshape(-1, 4).tolist())
        e = bpy.data.objects.new(f"P992_Ice_MossAt{i}", m); col.objects.link(e); o.parent = e; e.instance_type = "FACES"; e.use_instance_faces_scale = True; e.instance_faces_scale = 1.0; e.show_instancer_for_render = False; out.append(e)
    return out


def pools(col, near, at, length, seed=4, want=26):
    """Dark still water in real hollows of the lava: a level sheet, the land itself makes the outline."""
    r = np.random.default_rng(seed); s = r.uniform(215, length - 20, 900); u = np.where(r.uniform(0, 1, 900) < .8, -1, .55) * r.uniform(9.5, 46, 900); p = at(s, u); a = np.linspace(0, 2 * math.pi, 13)[:-1]
    z0 = near.height(p[:, 0], p[:, 1]); ring = [near.height(p[:, 0][:, None] + q * np.cos(a), p[:, 1][:, None] + q * np.sin(a)) for q in (1.6, 3.4)]; rim = np.minimum(ring[0].min(1) + .10, ring[1].min(1)); deep = rim - z0
    V, F, used = [], [], []
    for i in np.argsort(-deep):
        if len(used) >= want or deep[i] < .05:
            break
        if near.masks(p[i, 0], p[i, 1])["sand"] > .3 or any(np.hypot(*(p[i, :2] - q)) < 9 for q in used):
            continue
        used.append(p[i, :2]); n = len(V); lv = z0[i] + min(.42, max(.16, .8 * deep[i])); k = np.arange(24) * math.tau / 24; q = 3.3 * (1 + .2 * np.sin(2 * k + i) + .12 * np.sin(5 * k + 2 * i)); V += [(p[i, 0] + b * math.cos(c), p[i, 1] + b * math.sin(c), lv) for b, c in zip(q, k)]; F.append(list(range(n, n + 24)))
    me = bpy.data.meshes.new("P992_Ice_Pools"); me.from_pydata(V, [], F); m = bpy.data.materials.new("P992_Ice_Pool"); m.use_nodes = True; t = m.node_tree; N = air.Nodes(t); b = t.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (.010, .012, .011, 1); b.inputs["Roughness"].default_value = .03; b.inputs["IOR"].default_value = 1.333; t.links.new(N.new("Bump", 0, Height=N.new("TexNoise", 0, Vector=N.new("TexCoord", 3), Scale=3.0, Detail=2.0), Distance=.006, Strength=.3), b.inputs["Normal"])
    me.materials.append(m); o = bpy.data.objects.new("P992_Ice_Pools", me); col.objects.link(o); o["count"] = len(used); return o
