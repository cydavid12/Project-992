"""Old lava close to the road: angular blocks almost buried under thick rounded cushions of grey-green moss, and still pools in the hollows."""
import math

import bpy
import numpy as np

import air
import terrain as T
from terrain_core import facets, fbm, smooth, worley


def mound(seed, half=2.6, cell=.062):
    """One hummock: rock slabs tilted this way and that, cushions of moss swelling over them, open clefts between."""
    n = int(2 * half / cell) + 1; g = np.linspace(-half, half, n); X, Y = np.meshgrid(g, g, indexing="ij"); rr = np.hypot(X, Y) / half + .28 * fbm(X / 1.6, Y / 1.6, 3, seed=seed + 1); body = smooth(1.0, .30, rr)
    rock = .78 * body * (1 + .55 * fbm(X / 1.4, Y / 1.4, 3, seed=seed + 2)) + .46 * body * facets(X / .85, Y / .85, seed + 3, .9) + .12 * facets(X / .3, Y / .3, seed + 4, .8) * body
    sm = rock.copy()
    for _ in range(26):                                       # moss bridges the gaps: a heavily smoothed skin over the rock
        sm = np.maximum(.25 * (np.roll(sm, 1, 0) + np.roll(sm, -1, 0) + np.roll(sm, 1, 1) + np.roll(sm, -1, 1)), rock - .16)
    dome = 0
    for w, h, k in ((.95, .24, 5), (.42, .11, 6), (.19, .035, 7)):
        f1 = worley(X / w + .3 * fbm(X, Y, 2, seed=seed + k), Y / w, seed + k)[0]; dome = dome + h * np.sqrt(np.clip(1 - (f1 / .78) ** 2, 0, 1))
    moss = sm - .05 + dome * smooth(1.05, .7, rr) - .34 * smooth(.30, .62, fbm(X / 1.1 + 5, Y / 1.1, 3, seed=seed + 9) + .25)
    z = np.maximum(rock, moss); m = smooth(-.02, .05, moss - rock); z = z - .55 * smooth(.72, 1.08, rr) - .10
    i, j = np.meshgrid(np.arange(n - 1), np.arange(n - 1), indexing="ij"); q = (i * n + j).ravel(); F = np.c_[q, q + n, q + n + 1, q + 1]; F = F[(rr < 1.12).ravel()[F].any(1)]
    hue = fbm(X / 1.3, Y / 1.3, 3, seed=seed + 11); u, inv = np.unique(F, return_inverse=True); V = np.c_[X.ravel(), Y.ravel(), z.ravel()][u]
    return T.MeshData(V, [inv.reshape(-1, 4)], dict(moss=(m * (1 - .4 * smooth(.1, .4, hue))).ravel()[u], grass=(m * .4 * smooth(.1, .4, hue)).ravel()[u], rock=(1 - m).ravel()[u]))


def build(col, near, at, length, seed=12):
    r = np.random.default_rng(seed); n = 2600; s = r.uniform(0, length, n); side = np.where(r.uniform(0, 1, n) < .72, -1, 1); u = side * (8.2 + 78 * r.uniform(0, 1, n) ** 1.7)
    # flows, not an even sprinkle: thick in some stretches, open moss and sand in others
    p = at(s, u); dens = fbm(p[:, 0] / 38, p[:, 1] / 38, 3, seed=seed + 1); k = dens + .30 * r.uniform(-1, 1, n) > -.10; m = near.masks(p[:, 0], p[:, 1]); k &= (m["sand"] < .25) & (near.slope_deg(p[:, 0], p[:, 1]) < 34); k &= ~((s > 40) & (s < 236) & (np.abs(u) < 60))
    p, s, u, d = p[k], s[k], u[k], dens[k]; p[:, 2] = near.height(p[:, 0], p[:, 1]); nm = near.normal(p[:, 0], p[:, 1]); size = np.clip(r.uniform(.35, 1.05, len(p)) * (.75 + 1.2 * np.clip(d + .1, 0, .6)), .22, 1.6)
    size = np.minimum(size, (np.abs(u) - 6.9) / 2.7); src = [mound(seed + 20 * i).build(col, f"P992_Ice_Mound{i}", T.material("lava")) for i in range(8)]; out = []
    from mathutils import Quaternion, Vector
    for i, (q, v, k) in enumerate(zip(p, nm, size)):
        o = bpy.data.objects.new("P992_Ice_Moss", src[r.integers(8)].data); o.location = q - [0, 0, .06]; o.rotation_mode = "QUATERNION"; o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(Vector(v.tolist())) @ Quaternion((0, 0, 1), r.uniform(0, 6.283)); o.scale = (k, k, k * r.uniform(.75, 1.2)); col.objects.link(o); out.append(o)
    for o in src:
        bpy.data.objects.remove(o)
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
