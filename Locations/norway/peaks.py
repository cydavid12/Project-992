"""The ranges across the fjord: peaks.npz (generate_peaks.py) sampled on a fan around the car, so that every part has the same size in the picture, with rock ribs and snow gullies below the grid added here."""
import math, os
import numpy as np
from terrain_core import fbm, smooth


def _grid():
    d = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "peaks.npz")); return d["z"].astype(np.float32) / 16, d["gully"].astype(np.float32) / 16, *map(float, d["grid"])


def _cubic(a, u, v):
    i, j = np.clip(np.floor(v).astype(int), 1, a.shape[0] - 3), np.clip(np.floor(u).astype(int), 1, a.shape[1] - 3); f, g = v - i, u - j; w = lambda t: (((-.5 * t + 1) * t - .5) * t, (1.5 * t - 2.5) * t * t + 1, ((-1.5 * t + 2) * t + .5) * t, (.5 * t - .5) * t * t); p, q = w(f), w(g)
    return sum(p[m] * q[n] * a[i + m - 1, j + n - 1] for m in range(4) for n in range(4))


def height(x, y, g):
    z, gul, x0, y0, c = g; u, v = (x - x0) / c - .5, (y - y0) / c - .5; h = _cubic(z, u, v); s = np.hypot(_cubic(z, u + .5, v) - _cubic(z, u - .5, v), _cubic(z, u, v + .5) - _cubic(z, u, v - .5)) / c
    k = smooth(.35, 1.1, s) * smooth(4, 60, h); h = h + k * (17 * fbm(x / 170, y / 170, 5, .55, seed=91, ridged=True) + 5 * fbm(x / 38, y / 38, 3, .55, seed=92, ridged=True)); return h, s, _cubic(gul, u, v)


def build(col, quality="draft"):
    import bpy
    g = _grid(); fine = quality == "final"; a = np.radians(np.r_[np.arange(-150, -44, .30), np.arange(-44, 44, .055 if fine else .08), np.arange(44, 80, .30)]); r = np.geomspace(1250, 15500, 760 if fine else 560); R, A = np.meshgrid(r, a, indexing="ij"); x, y = R * np.sin(A), R * np.cos(A)
    x0, y0, c = g[2:]; inside = (x > x0 + 60) & (x < x0 + 23900) & (y > y0 + 60) & (y < y0 + 23900); h = np.full(x.shape, -30.); s = np.zeros(x.shape); gu = np.zeros(x.shape); m = np.flatnonzero(inside)
    for p in np.array_split(m, 1 + len(m) // 200000):
        h.flat[p], s.flat[p], gu.flat[p] = height(x.flat[p], y.flat[p], g)
    h = np.where(x > 900, h * smooth(3500, 5200, y) - 30 * (1 - smooth(3500, 5200, y)), h)              # the road's own shore hides that side
    n, k = x.shape; i, j = np.meshgrid(np.arange(n - 1), np.arange(k - 1), indexing="ij"); q = (i * k + j).ravel(); f = np.c_[q, q + 1, q + k + 1, q + k]; f = f[(h.ravel()[f] > -3).any(1)]; used, f = np.unique(f, return_inverse=True); f = f.reshape(-1, 4)
    P = np.c_[x.ravel(), y.ravel(), (h - (R / 1000) ** 2 * .0785).ravel()][used]; dzr = np.gradient(h, axis=0) / np.gradient(R, axis=0); dza = np.gradient(h, axis=1) / (R * np.gradient(A, axis=1)); steep = np.degrees(np.arctan(np.hypot(dzr, dza))) / 90
    me = bpy.data.meshes.new("NOR_Peaks"); me.vertices.add(len(P)); me.vertices.foreach_set("co", P.astype(np.float32).ravel()); me.loops.add(f.size); me.polygons.add(len(f)); me.loops.foreach_set("vertex_index", f.ravel().astype(np.int32)); me.polygons.foreach_set("loop_start", np.arange(0, f.size, 4, dtype=np.int32)); me.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
    for name, v in (("steep", steep), ("gully", gu)):
        me.attributes.new(name, "FLOAT", "POINT").data.foreach_set("value", v.ravel()[used].astype(np.float32))
    me.update(calc_edges=True); me.materials.append(material()); o = bpy.data.objects.new("NOR_Peaks", me); col.objects.link(o); return o


def material():
    import bpy
    from terrain_mat import NT
    m = bpy.data.materials.new("NOR_PeakRock"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = NT(t); p = n("ShaderNodeTexCoord", "Object"); st, gu = n.attr("steep"), n.attr("gully"); z = n("ShaderNodeSeparateXYZ", 2, None, _0=p)

    def noise(wl, detail, sq=1., rough=.6):
        v = n("ShaderNodeVectorMath", 0, dict(operation="MULTIPLY"), _0=p, _1=(1 / wl, 1 / wl, sq / wl)); return n("ShaderNodeTexNoise", 0, None, Vector=v, Scale=1., Detail=detail, Roughness=rough)
    a, b, rib, big = noise(46, 7), noise(210, 4), noise(24, 5, .12, .65), noise(900, 2); v = n.add(st, n.add(n.mul(n.sub(a, .5), .42), n.add(n.mul(n.sub(rib, .5), .34), n.mul(n.sub(b, .5), .22)))); v = n.sub(v, n.mul(n.ramp(gu, 3.2, 7.5), .15)); v = n.add(v, n.ramp(z, 60, 4, 0., .16))
    rock = n.ramp(v, .55, .635); tide = n.ramp(n.add(z, n.mul(n.sub(a, .5), 9)), 4.2, 2.2); rock = n.m("MAXIMUM", rock, tide); dust = n.ramp(noise(11, 4), .42, .72, 0, .34)      # wind-packed snow clings to the rough of the rock
    c = n.col(n.ramp(rib, .35, .65), (.050, .053, .060), (.150, .147, .148)); c = n.scale(c, n.ramp(b, .3, .7, .75, 1.25)); c = n.col(n.mul(dust, n.sub(1., tide)), c, (.62, .67, .76)); s = n.scale((.80, .84, .90), n.ramp(b, .25, .75, .88, 1.04)); c = n.col(rock, s, c)
    h = n.add(n.mul(a, n.lerp(rock, 3.0, 17.)), n.add(n.mul(rib, n.lerp(rock, .8, 13.)), n.mul(noise(9, 3), n.lerp(rock, .25, 2.6)))); bu = n("ShaderNodeBump", 0, None, Strength=.8, Distance=1., Height=h); bs = n("ShaderNodeBsdfPrincipled", None, None, Base_Color=c, Roughness=n.lerp(rock, .6, .82), Normal=bu); bs.inputs["Specular IOR Level"].default_value = .3; n("ShaderNodeOutputMaterial", None, None, Surface=bs.outputs[0]); return m
