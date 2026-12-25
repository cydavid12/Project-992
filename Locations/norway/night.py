"""The night sky over the lap: stars as points of many sizes, and aurora curtains as real sheets hanging 100 km up (drawn at 1:5), so that folds, overlaps and the fall towards the horizon come from geometry."""
import math
import numpy as np
import bpy

K = .2                                                   # scale of the aurora: 100 km of air becomes 20 km
MAGN = np.array([.54, -.84]) * math.tan(math.radians(12))    # field lines lean south; magnetic north is 33 degrees left of +Y
# path on the map in km (x right, y ahead), strength, hem height km, fold size, seed. Behind the car too: the water and the car's flanks mirror it.
CURTAINS = [
    ([(560, 560), (330, 420), (150, 372), (40, 330), (-40, 402), (-112, 330), (-176, 236), (-250, 262), (-350, 300), (-470, 205), (-600, 160)], 1.0, 104, 1.0, 1),
    ([(-20, 640), (-84, 520), (-60, 440), (-128, 402), (-196, 452), (-262, 420), (-330, 470), (-440, 430), (-620, 420)], .52, 107, .8, 2),
    ([(700, 900), (380, 820), (120, 850), (-140, 780), (-420, 830), (-760, 700)], .42, 110, .7, 3),
    ([(420, 60), (230, 10), (90, -60), (-70, -40), (-180, -130), (-360, -120), (-520, -220)], .55, 105, 1.0, 4)]
SHEETS = ((-6., .11), (-3., .23), (0., .32), (3., .23), (6., .11))      # offset km, weight
Z = np.r_[93., 97, 99.5, 101.5, 103, 104.5, 106, 108, 110.5, 113.5, 117, 121, 126, 132, 139, 147, 157, 170, 186, 206, 232, 262, 300]


def _spline(p, step):
    p = np.asarray(p, float); p = np.r_[[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]]; out = []
    for i in range(1, len(p) - 2):
        t = np.linspace(0, 1, 40, endpoint=False)[:, None]; a, b, c, d = p[i - 1:i + 3]; out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    q = np.concatenate(out); s = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]; u = np.arange(0, s[-1], step); return np.c_[np.interp(u, s, q[:, 0]), np.interp(u, s, q[:, 1])], u


class _Waves:
    """A sum of sines along the curtain; every one drifts a whole number of turns per loop, so the minute closes."""

    def __init__(self, seed, lo, hi, n, slope=0., turns=1):
        r = np.random.default_rng(seed); lam = np.geomspace(lo, hi, n) * r.uniform(.93, 1.07, n); self.k, self.p, self.m = 2 * np.pi / lam, r.uniform(0, 2 * np.pi, n), r.integers(-turns, turns + 1, n); a = lam ** slope; self.a = a / np.sqrt(.5 * np.sum(a * a))

    def __call__(self, u, x):
        return (self.a * np.sin(u[:, None] * self.k + self.p + 2 * np.pi * x * self.m)).sum(1)


class Aurora:
    def __init__(self, col, gain, quality="draft"):
        self.gain, self.c = gain, []; V = F = 0; faces = []; step = .8 if quality == "final" else 1.1
        for path, amp, hem, fold, seed in CURTAINS:
            p, u = _spline(path, step); t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); n = len(p); w = _Waves
            self.c.append(dict(p=p, u=u, n=np.c_[-t[:, 1], t[:, 0]], t=t, amp=amp, hem=hem, big=w(seed, 90, 260, 7, .6), mid=w(seed + 20, 24, 80, 9, .7), small=w(seed + 40, 8, 22, 9, .8), rays=w(seed + 60, 7, 70, 30, .45, 2), fine=w(seed + 80, 3.5, 9, 16, .3, 2), patch=w(seed + 100, 70, 420, 7, .4), low=w(seed + 120, 20, 120, 8, .5), fold=fold))
            for off, wt in SHEETS:                    # a curtain is a few kilometres thick: five thin sheets give it soft edges
                m = len(Z); i, j = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing="ij"); a = (i * m + j).ravel() + V; faces.append(np.c_[a, a + m, a + m + 1, a + 1]); V += n * m
        f = np.concatenate(faces); me = bpy.data.meshes.new("NOR_Aurora"); me.vertices.add(V); me.loops.add(f.size); me.polygons.add(len(f)); me.loops.foreach_set("vertex_index", f.ravel().astype(np.int32)); me.polygons.foreach_set("loop_start", np.arange(0, f.size, 4, dtype=np.int32)); me.polygons.foreach_set("use_smooth", np.ones(len(f), bool)); me.attributes.new("glow", "FLOAT_COLOR", "POINT")
        m = bpy.data.materials.new("NOR_Aurora"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); N = t.nodes.new; at = N("ShaderNodeAttribute"); at.attribute_name = "glow"; g = N("ShaderNodeNewGeometry"); d = N("ShaderNodeVectorMath"); d.operation = "DOT_PRODUCT"
        ab, mx, dv = (N("ShaderNodeMath") for _ in range(3)); ab.operation, mx.operation, dv.operation = "ABSOLUTE", "MAXIMUM", "DIVIDE"; mx.inputs[1].default_value = .75; dv.inputs[0].default_value = .78
        e, tr, ad, o = N("ShaderNodeEmission"), N("ShaderNodeBsdfTransparent"), N("ShaderNodeAddShader"), N("ShaderNodeOutputMaterial"); L = t.links.new     # seen along the sheet there is more glowing air in the line of sight
        for a, b in ((g.outputs["Normal"], d.inputs[0]), (g.outputs["Incoming"], d.inputs[1]), (d.outputs["Value"], ab.inputs[0]), (ab.outputs[0], mx.inputs[0]), (mx.outputs[0], dv.inputs[1]), (at.outputs["Color"], e.inputs[0]), (dv.outputs[0], e.inputs[1]), (e.outputs[0], ad.inputs[0]), (tr.outputs[0], ad.inputs[1]), (ad.outputs[0], o.inputs[0])):
            L(a, b)
        m.cycles.emission_sampling = "NONE"; me.materials.append(m); self.ob = bpy.data.objects.new("NOR_Aurora", me); col.objects.link(self.ob); self.ob.visible_diffuse = self.ob.visible_shadow = False; self.set(0.)

    def set(self, x, surge=0.):
        """x: place in the loop, 0..1. surge 0..1: the rare brightening."""
        P, C = [], []
        for c in self.c:
            u = c["u"]; s1 = c["mid"](u, x); q = c["p"] + c["n"] * (c["fold"] * (15 * c["big"](u, x) + 7.5 * s1 + 1.0 * c["small"](u, x)))[:, None] + c["t"] * (7. * c["mid"](u + 31, x))[:, None]
            patch = np.clip(.70 + .48 * c["patch"](u, x), 0, 1.6) ** 1.6 * np.sin(np.pi * np.clip(u / u[-1], 0, 1)) ** .5; hem = c["hem"] + 2.6 * c["low"](u, x); ray = np.exp(.30 * c["rays"](u, x) + .07 * c["fine"](u, x)) * .92; I = c["amp"] * patch * ray * (1 + 1.6 * surge)
            h = Z[None] - hem[:, None]; tall = (22 + 20 * np.clip(ray, .3, 2.4))[:, None]                # a tall ray stands where the hem is bright
            g = np.where(h < 0, np.exp(-(h / 3.6) ** 2), .62 * np.exp(-np.abs(h) / 11.) + .38 * np.exp(-np.abs(h) / tall)) * np.clip((300 - Z) / 60, 0, 1); green = g * I[:, None]
            pink = np.exp(-((h + 2.6) / 2.2) ** 2) * (np.clip(I - .75, 0, None) ** 1.3)[:, None] * .30; red = np.exp(-((Z[None] - 215) / 48) ** 2) * (I ** .7)[:, None] * .055
            rgb = np.stack([.085 * green + .80 * pink + red, green + .16 * pink + .05 * red, .30 * green + .62 * pink + .16 * red], -1)
            for off, wt in SHEETS:
                xy = (q + c["n"] * off)[:, None] + MAGN * (Z[:, None] - 100); r = np.hypot(xy[..., 0], xy[..., 1]); z = np.broadcast_to(Z, r.shape) - r * r / 12742; el = z / np.maximum(np.hypot(r, z), 1); air = np.exp(-.13 / np.maximum(el, .02)) * np.clip((el - .015) / .05, 0, 1)
                P.append(np.concatenate([xy, z[..., None]], -1).reshape(-1, 3)); C.append((rgb * (wt * air * self.gain)[..., None]).reshape(-1, 3))
        P, C = np.concatenate(P) * (K * 1000), np.concatenate(C); me = self.ob.data; me.vertices.foreach_set("co", P.astype(np.float32).ravel()); me.attributes["glow"].data.foreach_set("color", np.c_[C, np.ones(len(C))].astype(np.float32).ravel()); me.update()


def stars(world, gain, moon_dir):
    """Adds two populations of points to the camera's and the mirrors' sky. Each star is a small ball in a jittered lattice cut by the unit sphere: sizes and gaps vary by themselves."""
    import sky_blender as sb
    t = world.node_tree; bg = next(n for n in t.nodes if n.type == "BACKGROUND" and any(l.to_node.type == "MIX_SHADER" and l.to_socket == l.to_node.inputs[2] for l in n.outputs[0].links)); old = bg.inputs[0].links[0].from_socket; d = t.nodes.new("ShaderNodeTexCoord").outputs["Generated"]; _, _, z = sb._split(t, d); total = sb._v(t, "MULTIPLY", old, (.50, .60, .72))      # a clear winter night is blue, not grey
    for scale, r, power, level in ((88., .040, 6., 30.), (175., .075, 2.5, 7.), (330., .13, 1.6, 2.2), (31., .013, 1.5, 70.)):
        v = t.nodes.new("ShaderNodeTexVoronoi"); v.inputs["Scale"].default_value = scale; t.links.new(d, v.inputs["Vector"]); a, b, c = sb._split(t, v.outputs["Color"]); q = sb._N(t, v.outputs["Distance"]) / r; dot = (1 - q * q).fn("MAXIMUM", 0.) ** 1.5 * (a ** power + .03)
        tint = t.nodes.new("ShaderNodeValToRGB"); e = tint.color_ramp.elements; e[0].color, e[1].color = (1., .72, .48, 1), (.66, .80, 1., 1); k = e.new(.45); k.color = (1., .97, .92, 1); t.links.new(b.s, tint.inputs[0])
        total = sb._v(t, "ADD", total, sb._v(t, "SCALE", tint.outputs[0], scale=dot * z.step(.015, .30) * (level * gain)))
    t.links.new(total, bg.inputs[0])
    soft = next(n for n in t.nodes if n.type == "BACKGROUND" and n != bg); src = soft.inputs[0].links[0].from_socket; x, y, _ = sb._split(t, d); lobe = (x * -.35 + y * .75 + .25).fn("MAXIMUM", 0.) * z.step(.02, .35)
    t.links.new(sb._v(t, "ADD", sb._v(t, "MULTIPLY", src, (.62, .80, 1.0)), sb._v(t, "SCALE", (.10, .62, .30), scale=lobe * GREEN)), soft.inputs[0])
    band = z.step(.03, .22) * (1 - z.step(.35, .85)); t.links.new(sb._v(t, "ADD", total, sb._v(t, "SCALE", (.09, .62, .32), scale=lobe * band * (GREEN * .30))), bg.inputs[0])      # faint glow between the curtains


GREEN = .085                                             # radiance of the smooth glow that lights snow, rock and paint from the aurora's side
