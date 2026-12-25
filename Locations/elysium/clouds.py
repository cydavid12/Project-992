"""Elysium cloud sea, second pass: a bright core mesh with towers and valleys, wrapped within 3 km in a real volume
(soft torn tops, forward scattering toward the sun, slow drift that closes over the loop), and thin wisps at the road edge."""
import math
import bpy
import numpy as np
import world
from world import T, CLOUD, TAU, billow, fbm, image, smooth, tile_noise

R_VOL = 5200.          # the volume reaches this far from the middle of the lap
LIFT, SINK = 10., 24.  # the fuzzy top lies about this far above the nominal surface; the core this far below
H0, H1 = -260., 420.   # range of the height picture
RHO = .04              # extinction per metre inside the cloud
GLOW = .035           # light of its own per unit of density: stands in for the scatterings beyond the second


def surface(x, y, c):
    """Nominal cloud top (z) at world x, y: low and calm under the road, towers and valleys farther out."""
    rr = np.hypot(x - c[0], y - c[1]); near = smooth(210, 700, rr); h = world.cloud_height(x, y)
    big = fbm(x / 5200, y / 5200, 3, seed=91); mid = fbm(x / 1700, y / 1700, 3, seed=95)
    b1, b2, b3, b4 = billow(x / 560 + .5 * mid, y / 560, 92), billow(x / 210, y / 210 + .3 * mid, 93), billow(x / 78, y / 78, 94), billow(x / 30, y / 30, 96)
    # turrets about as tall as they are wide, each carrying smaller heads: cumulus tops, not dunes
    tower = smooth(-.10, .40, big + .6 * mid) * smooth(1100, 2800, rr) * smooth(R_VOL * 1.02, R_VOL * .8, rr) * (250 * b1 ** 1.2 + (95 * b2 + 40 * b3 + 16 * b4) * (.25 + .75 * b1)) +      # towers only where the volume can soften them: as bare mesh they read as snow peaks
            smooth(450, 1300, rr) * (22 * b2 + 12 * b3 + 6 * b4)
    valley = 85 * smooth(.05, -.45, big) * smooth(500, 2400, rr) * (1 - .5 * b2)
    z = CLOUD + h * (.42 + .58 * near) - 5 * (1 - near) + tower - valley
    top = CLOUD + 24 + 22 * smooth(300, 650, rr) + 900 * smooth(700, 2000, rr)      # only what could reach the road is held down; z = top - 9 * np.log1p(np.exp(np.clip((top - z) / 9, -60, 60)))
    return z, h, rr


def sea(col, land, quality, volume=True):
    c = land.P[:, :2].mean(0); na, nr = (840, 400) if quality == "final" else (760, 380)      # the near detail is the volume's: the mesh only has to carry the forms
    a = np.arange(na) * TAU / na; r = 30 * np.exp(np.linspace(0, np.log(26000 / 30), nr)); A, Rr = np.meshgrid(a, r)
    x, y = c[0] + (Rr * np.cos(A)).ravel(), c[1] + (Rr * np.sin(A)).ravel()
    z, h, rr = surface(x, y, c); cell = rr * TAU / na
    z = z + 6.5 * fbm(x / 24, y / 24, 4, seed=78) * smooth(9, 4, cell) + 1.8 * fbm(x / 6, y / 6, 3, seed=79) * smooth(2.5, 1.2, cell)
    if volume:
        z = z - SINK * smooth(R_VOL, R_VOL * .78, rr)
    z = z - rr ** 2 / (2 * 6.371e6)
    i = (np.arange(nr - 1)[:, None] * na + np.arange(na)[None]).ravel(); j = (np.arange(nr - 1)[:, None] * na + (np.arange(na)[None] + 1) % na).ravel()
    md = T.MeshData(np.c_[x, y, z], [np.stack([i, j, j + na, i + na], 1)]); n = md.normals()
    if n[:, 2].mean() < 0:
        md.faces = [f[:, ::-1] for f in md.faces]
    md.attrs = {"deep": smooth(-55, 40, h + .25 * (z - CLOUD)).astype("f4")}
    ob = md.build(col, "ELY_CloudSea", world.cloud_material()); b = ob.data.materials[0].node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (.66, .68, .73, 1); b.inputs["Subsurface Weight"].default_value = .7; b.inputs["Emission Strength"].default_value = .6      # grey-blue under the bright veil: this is what shows in the creases
    return ob, (shell(col, c, quality) if volume else None)


def _nodes(t):
    N, ln = t.nodes, t.links.new

    def mth(op, a, b=None, c_=None):
        q = N.new("ShaderNodeMath"); q.operation = op
        for k, s in enumerate((a, b, c_)):
            if s is None: continue
            if isinstance(s, (int, float)): q.inputs[k].default_value = s
            else: ln(s, q.inputs[k])
        return q.outputs[0]

    def rng(v, a, b, lo=0., hi=1., kind="SMOOTHSTEP"):
        q = N.new("ShaderNodeMapRange"); q.interpolation_type = kind
        for k, s in zip(("Value", "From Min", "From Max", "To Min", "To Max"), (v, a, b, lo, hi)):
            if isinstance(s, (int, float)): q.inputs[k].default_value = s
            else: ln(s, q.inputs[k])
        return q.outputs[0]

    def tex(im, u, v, cubic=True, ext="REPEAT"):
        cb = N.new("ShaderNodeCombineXYZ"); ln(u, cb.inputs[0]); ln(v, cb.inputs[1]); i = N.new("ShaderNodeTexImage"); i.image = im; i.interpolation = "Cubic" if cubic else "Linear"; i.extension = ext
        ln(cb.outputs[0], i.inputs[0]); return i.outputs[0]
    return N, ln, mth, rng, tex


def _noise_images():
    if "ELY_vn1" not in bpy.data.images:
        image("ELY_vn1", np.clip(.5 + .2 * tile_noise(512, 512, 1.7, 61, lo=1), 0, 1)); image("ELY_vn2", np.clip(.5 + .2 * tile_noise(512, 512, 1.45, 62, lo=3), 0, 1))
    return bpy.data.images["ELY_vn1"], bpy.data.images["ELY_vn2"]


def _scatter(N, ln, mth, rho, glow):
    """White droplets, strongly forward scattering; a little light of their own stands in for the many scatterings we do not trace."""
    sc = N.new("ShaderNodeVolumeScatter"); sc.inputs["Color"].default_value = (.80, .82, .86, 1); sc.inputs["Anisotropy"].default_value = .45; ln(rho, sc.inputs["Density"])
    em = N.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (.80, .87, 1., 1); ln(mth("MULTIPLY", rho, glow), em.inputs["Strength"])
    ad = N.new("ShaderNodeAddShader"); ln(sc.outputs[0], ad.inputs[0]); ln(em.outputs[0], ad.inputs[1]); o = N.new("ShaderNodeOutputMaterial"); ln(ad.outputs[0], o.inputs["Volume"])


def shell(col, c, quality):
    """The volume: a slab that hugs the nominal surface. Its density reads the surface height from a picture."""
    n = 2048 if quality == "final" else 1024; g = (np.arange(n) + .5) / n * 2 * R_VOL - R_VOL; X, Y = np.meshgrid(c[0] + g, c[1] + g)
    Hm = surface(X.ravel(), Y.ravel(), c)[0].reshape(n, n); q = (Hm - H0) / (H1 - H0) + np.random.default_rng(3).uniform(-.5, .5, Hm.shape) / 255.
    im = image("ELY_cloud_h", np.clip(q, 0, 1)); n1, n2 = _noise_images()
    # slab between the lowest and the highest surface of each 16 x 16 block and its neighbours
    b = 16; m = n // b; blk = Hm.reshape(m, b, m, b); hi, lo = blk.max((1, 3)), blk.min((1, 3))
    pad = lambda q_, f: f(np.stack([np.roll(np.roll(np.pad(q_, 1, mode="edge"), i, 0), j, 1)[1:-1, 1:-1] for i in (-1, 0, 1) for j in (-1, 0, 1)]), 0)
    hi, lo = pad(hi, np.max) + LIFT + 26., pad(lo, np.min) - SINK - 3.
    gx = (np.arange(m) + .5) / m * 2 * R_VOL - R_VOL; gx[0], gx[-1] = -R_VOL, R_VOL; GX, GY = np.meshgrid(c[0] + gx, c[1] + gx)
    top, bot = np.c_[GX.ravel(), GY.ravel(), hi.ravel()], np.c_[GX.ravel(), GY.ravel(), lo.ravel()]; V = np.r_[top, bot]; k = m * m
    i = (np.arange(m - 1)[:, None] * m + np.arange(m - 1)[None]).ravel(); F = [np.stack([i, i + 1, i + m + 1, i + m], 1), np.stack([i + m, i + m + 1, i + 1, i], 1) + k]
    rim = np.r_[np.arange(m), np.arange(1, m) * m + m - 1, (m - 1) * m + np.arange(m - 2, -1, -1), np.arange(m - 2, 0, -1) * m]; r2 = np.roll(rim, -1); F.append(np.stack([r2, rim, rim + k, r2 + k], 1))
    me = bpy.data.meshes.new("ELY_CloudVol"); me.from_pydata(V.tolist(), [], np.concatenate(F).tolist()); ob = bpy.data.objects.new("ELY_CloudVol", me); col.objects.link(ob)
    ob.visible_glossy = False
    mat = bpy.data.materials.new("ELY_CloudVol"); mat.use_nodes = True; mat["no_haze"] = 1; t = mat.node_tree; t.nodes.clear(); N, ln, mth, rng, tex = _nodes(t)
    geo = N.new("ShaderNodeNewGeometry"); sp = N.new("ShaderNodeSeparateXYZ"); ln(geo.outputs["Position"], sp.inputs[0]); x, y, z = sp.outputs
    u, v = mth("MULTIPLY_ADD", x, .5 / R_VOL, .5 - c[0] * .5 / R_VOL), mth("MULTIPLY_ADD", y, .5 / R_VOL, .5 - c[1] * .5 / R_VOL)
    H = mth("MULTIPLY_ADD", tex(im, u, v, ext="EXTEND"), H1 - H0, H0); d = mth("SUBTRACT", mth("ADD", H, LIFT), z)
    t1, t2 = N.new("ShaderNodeValue"), N.new("ShaderNodeValue")
    a1 = tex(n1, mth("ADD", mth("ADD", mth("MULTIPLY", x, 1 / 460.), mth("MULTIPLY", z, 1 / 150.)), t1.outputs[0]), mth("MULTIPLY", y, 1 / 460.))
    a2 = tex(n2, mth("SUBTRACT", mth("MULTIPLY", x, 1 / 118.), mth("MULTIPLY", z, 1 / 70.)), mth("ADD", mth("ADD", mth("MULTIPLY", y, 1 / 118.), mth("MULTIPLY", z, 1 / 55.)), t2.outputs[0]))
    lvl = mth("ADD", mth("SUBTRACT", d, 10.), mth("ADD", mth("MULTIPLY_ADD", a1, 46., -23.), mth("MULTIPLY_ADD", a2, 26., -13.)))
    rr = mth("POWER", mth("ADD", mth("POWER", mth("SUBTRACT", x, float(c[0])), 2.), mth("POWER", mth("SUBTRACT", y, float(c[1])), 2.)), .5)
    rho = mth("MULTIPLY", mth("MULTIPLY", rng(lvl, 0., 14.), RHO), rng(rr, R_VOL * .97, R_VOL * .8))
    _scatter(N, ln, mth, rho, GLOW); me.materials.append(mat)

    def at(f):
        k_ = 0. if f % 1800 == 0 else f / 1800.
        t1.outputs[0].default_value = k_; t2.outputs[0].default_value = 2 * k_
    at(0)
    return at


def wisp(col, name, centre, size, yaw, strength=.016, seed=0, turns=(1, 2)):
    """A box of thin torn mist that drifts along its length and closes over the loop. size = length, width, height."""
    L, W, Hh = size; me = bpy.data.meshes.new(name); v = [(sx * L / 2, sy * W / 2, sz * Hh / 2) for sz in (-1, 1) for sy in (-1, 1) for sx in (-1, 1)]
    me.from_pydata(v, [], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]); ob = bpy.data.objects.new(name, me); ob.location = centre; ob.rotation_euler.z = yaw; col.objects.link(ob)
    ob.visible_glossy = False
    n1, n2 = _noise_images(); mat = bpy.data.materials.new(name); mat.use_nodes = True; mat["no_haze"] = 1; t = mat.node_tree; t.nodes.clear(); N, ln, mth, rng, tex = _nodes(t)
    tc = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); ln(tc.outputs["Object"], sp.inputs[0]); x, y, z = sp.outputs; t1, t2 = N.new("ShaderNodeValue"), N.new("ShaderNodeValue")
    a1 = tex(n1, mth("ADD", mth("MULTIPLY_ADD", x, 1 / L, seed * .37), t1.outputs[0]), mth("MULTIPLY_ADD", y, 1 / L, mth("MULTIPLY", z, 2.2 / L)))
    a2 = tex(n2, mth("ADD", mth("MULTIPLY_ADD", x, 3 / L, seed * .61), t2.outputs[0]), mth("MULTIPLY_ADD", y, 3 / L, mth("MULTIPLY", z, -5. / L)))
    s = mth("ADD", mth("MULTIPLY", a1, .68), mth("MULTIPLY", a2, .32))
    edge = mth("MULTIPLY", mth("MULTIPLY", rng(mth("ABSOLUTE", x), L * .5, L * .28), rng(mth("ABSOLUTE", y), W * .5, W * .2)), mth("MULTIPLY", rng(z, Hh * .5, Hh * .05), rng(z, -Hh * .5, -Hh * .3)))
    rho = mth("MULTIPLY", mth("MULTIPLY", rng(s, .50, .72), edge), strength)
    _scatter(N, ln, mth, rho, GLOW); me.materials.append(mat)

    def at(f):
        k_ = 0. if f % 1800 == 0 else f / 1800.
        t1.outputs[0].default_value = turns[0] * k_; t2.outputs[0].default_value = turns[1] * k_
    at(0)
    return at
