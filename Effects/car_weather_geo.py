"""Things with thickness on the car: beads, running water and packed snow. Chosen once in the car's rest pose, then only grown or shrunk."""
import math
import numpy as np
import bpy
from mathutils import Vector, noise as mnoise
from nodes import object_for, set_mesh, fresh_material, xyz, noise, S
from state import FXState
import surface, beads, streams

OUTSIDE = ("P992_Body_", "P992_Aero_", "P992_Lights_", "P992_Details_", "P992_Plate", "P992_Wheels_Tyre", "P992_Wheels_Rim")
HOLDS = (surface.WETTABLE | {"P992_DiffuserSatin", "UnderbodyBlack"}) - {"ExhaustTip", "Chrome"}
WHEEL_Y = (0.0, 2.457)
PIPES = ((-.0605, .280), (.0605, .280))
_cache = {}


def car_surface(body):
    k = body.as_pointer()
    if k not in _cache:
        obs = [o for o in body.children_recursive if o.type == "MESH" and o.name.startswith(OUTSIDE)]
        _cache.clear(); _cache[k] = _own_frame(surface.Surface(obs, HOLDS), body)
    return _cache[k]


def _own_frame(surf, body):
    """The same surface in P992_Body's space, so that the layers come out alike wherever the car stands and however it is turned."""
    R, t = surface.anchor_transform(body)
    if not (np.allclose(R, np.eye(3), atol=1e-7) and np.allclose(t, 0, atol=1e-7)):
        surf.v = surf.v @ R.T + t; surf.n = surf.n @ np.linalg.inv(R); surf.n /= np.maximum(np.linalg.norm(surf.n, axis=1), 1e-12)[:, None]
        surf.bvh = surface.BVHTree.FromPolygons(surf.v.tolist(), surf.t.tolist(), all_triangles=True)
    return surf


def _sm(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def snow_zone(p):
    """0..1: how much snow the wheels throw at a body point. Zero round the hot exhausts."""
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    out = np.zeros(len(p))
    for y0, top, k, R in ((0.0, .40, 1.0, .367), (2.457, .30, .85, .350)):
        s = y0 - y
        fan = _sm(.10, .36, s) * (1 - _sm(.62, 1.35, s)) * (1 - _sm(top + .08 * np.maximum(s, 0), top + .30, z)) * _sm(.45, .72, x)
        r = np.hypot(y - y0, z - R)
        lip = (1 - _sm(.012, .060, np.abs(r - (R + .045)))) * _sm(-.10, .30, s + .25) * _sm(.12, .30, z) * _sm(.70, .85, x)
        out = np.maximum(out, k * np.maximum(fan, .85 * lip))
    tail = (1 - _sm(-.80, -.55, y)) * (1 - _sm(.40, .66, z)) * (.50 + .50 * _sm(.25, .75, x))
    sill = .45 * (1 - _sm(.14, .26, z))
    out = np.maximum(out, np.maximum(tail, sill))
    d = np.min([np.hypot(p[:, 0] - a, z - b) for a, b in PIPES], 0)
    up = np.where(z > PIPES[0][1], .8, 1.0)                       # warm gas rises, so it stays bare a little further above the pipes
    return out * np.where(y < -.7, _sm(.17, .33, d * up), 1)


# ---------------------------------------------------------------- packed snow
def snow_material(name="P992_FX_CwSnow"):
    m, t = fresh_material(name)
    tc = t.nodes.new("ShaderNodeTexCoord"); p = tc.outputs["Object"]; x, y, z = xyz(t, p)
    b = t.nodes.new("ShaderNodeBsdfPrincipled"); b.inputs["Roughness"].default_value = .72
    b.inputs["Specular IOR Level"].default_value = .35
    from car_weather_film import _rgb, SNOW
    dirt = noise(t, p, 7.0, 5, .65).smooth(.42, .75) * (1.0 - z.smooth(.15, .62) * .6)
    fleck = noise(t, p, 230.0, 2, .7).smooth(.64, .74)
    c = _rgb(t, (dirt * .55 + fleck * .30).sat(), SNOW, (.30, .27, .235))
    t.links.new(c, b.inputs["Base Color"])
    bp = t.nodes.new("ShaderNodeBump"); bp.inputs["Distance"].default_value = .004; bp.inputs["Strength"].default_value = .8
    t.links.new((noise(t, p, 110.0, 5, .7)).s, bp.inputs["Height"]); t.links.new(bp.outputs[0], b.inputs["Normal"])
    t.links.new(b.outputs[0], t.nodes.new("ShaderNodeOutputMaterial").inputs[0])
    return m


class Crust:
    """Height field of packed snow over the lower bodywork, cast from behind and from both sides, so it bridges the shut lines."""

    def __init__(self, surf, body, step=.007):
        P, N, F, base = [], [], [], 0
        g = lambda a, b: np.arange(a, b + step / 2, step)
        views = [((g(-.96, .96), g(.07, .70)), lambda u, v: (u, -1.7, v), (0, 1, 0))]
        for s in (-1, 1):
            views.append(((g(-1.0, 2.34), g(.07, .88)), lambda u, v, s=s: (s * 1.4, u, v), (-s, 0, 0)))
        for (us, vs), at, d in views:
            D = Vector(d); nu, nv = len(us), len(vs)
            hit = np.full((nu, nv, 3), np.nan); nor = np.zeros((nu, nv, 3)); ok = np.zeros((nu, nv), bool)
            for i, u in enumerate(us):
                for j, v in enumerate(vs):
                    q, n, k, _ = surf.bvh.ray_cast(Vector(at(u, v)), D, 1.6)
                    if q is not None:
                        hit[i, j] = q; n = np.array(n); nor[i, j] = n if n @ d < 0 else -n; ok[i, j] = surf.wet[k]
            ax = int(np.argmax(np.abs(d))); depth = hit[..., ax] * np.sign(sum(d))
            flat = hit.copy()
            for _ in range(6):                                   # lay the snow smoothly over gaps and small steps
                a = np.pad(flat, ((1, 1), (1, 1), (0, 0)), "edge"); nb = np.stack([a[:-2, 1:-1], a[2:, 1:-1], a[1:-1, :-2], a[1:-1, 2:]])
                near = np.abs(nb[..., ax] - flat[None, ..., ax]) < .02
                w = near.sum(0)
                mean = np.where(near[..., None], nb, 0).sum(0) / np.maximum(w, 1)[..., None]
                flat = np.where((w > 0)[..., None], .5 * flat + .5 * mean, flat)
                b = np.pad(nor, ((1, 1), (1, 1), (0, 0)), "edge")
                nor = nor + .5 * (b[:-2, 1:-1] + b[2:, 1:-1] + b[1:-1, :-2] + b[1:-1, 2:]) * ok[..., None]
                nor /= np.maximum(np.linalg.norm(nor, axis=2), 1e-9)[..., None]
            face = _sm(.22, .55, -(nor @ np.array(d, float)))
            good = ~np.isnan(depth)
            z = np.where(good, snow_zone(np.nan_to_num(flat).reshape(-1, 3)).reshape(nu, nv), 0) * face * ok
            i, j = np.meshgrid(np.arange(nu - 1), np.arange(nv - 1), indexing="ij")
            q = np.stack([i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1], -1).reshape(-1, 4)
            dq = depth.reshape(-1)[q]
            keep = good.reshape(-1)[q].all(1) & (np.nan_to_num(dq).max(1) - np.nan_to_num(dq).min(1) < .028) & (z.reshape(-1)[q].max(1) > .30)
            q = q[keep]
            if d[0] > 0 or d[1] > 0:                             # outward winding
                q = q if d[1] > 0 else q[:, ::-1]
            used, inv = np.unique(q, return_inverse=True)
            P.append(flat.reshape(-1, 3)[used]); N.append(np.column_stack([nor.reshape(-1, 3)[used], z.reshape(-1)[used]]))
            F.append(inv.reshape(-1, 4) + base); base += len(used)
        self.p, n = np.concatenate(P), np.concatenate(N); self.n, self.z = n[:, :3], n[:, 3]
        self.f = np.concatenate(F)
        lump = np.array([mnoise.fractal(Vector(q) * 7.0, 1.0, 2.1, 4) for q in self.p])
        fine = np.array([mnoise.noise(Vector(q) * 38.0) for q in self.p])
        self.lump = lump / max(np.abs(lump).max(), 1e-9); self.fine = fine
        self.body, self.last = body, None

    def update(self, amount):
        o = object_for("P992_FX_cw_snow", "snow", self.body)
        o.hide_render = o.hide_viewport = amount < .02
        a = round(float(amount), 4)
        if o.hide_render or a == self.last:
            return o
        self.last = a
        f = a * self.z * 1.18 + .46 * self.lump + .05 * self.fine - .55
        h = np.where(f > 0, .034 * np.clip(f, 0, 1.2) ** .85, -.004)
        h = np.where(f > -.03, np.maximum(h, -.004 + .004 * (f + .03) / .03), h)
        v = self.p + self.n * h[:, None]
        if len(o.data.vertices) != len(v):
            set_mesh(o.data, v, self.f)
            if not o.data.materials:
                o.data.materials.append(snow_material())
        else:
            o.data.vertices.foreach_set("co", v.astype(np.float32).ravel()); o.data.update()
        return o


# ---------------------------------------------------------------- beads
class Beads:
    def __init__(self, surf, body, speed, quality, seed=992, region=None):
        st = FXState(wetness=1, precip=8, speed=speed, seed=seed)
        self.o = o = beads.build(st, surf, None, quality, name="P992_FX_cw_beads", region=region)
        me = o.data; n = len(me.vertices); self.n, self.last = n, None
        co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co)
        o.parent = body; o.matrix_parent_inverse.identity()
        self.size = np.empty(n * 3, np.float32)
        if n:
            me.attributes["size"].data.foreach_get("vector", self.size)
        self.size = self.size.reshape(-1, 3)
        p = co.reshape(-1, 3).astype(float)                       # body space
        r = np.random.default_rng([seed, 77]); self.rank = r.random(n)
        self.near = np.maximum(snow_zone(p), .75 * snow_zone(p + [0, 0, .10]))      # melt water: on and just below the snow
        self.glass = (p[:, 1] > 1.25) & (p[:, 1] < 2.2) & (p[:, 2] > .86) & (np.abs(p[:, 0]) < .62)

    def update(self, amount, melt, wiping):
        key = (round(amount, 3), round(melt, 3), wiping)
        o = self.o; o.hide_render = o.hide_viewport = max(amount, melt) < .01 or self.n == 0
        if o.hide_render or key == self.last:
            return o
        self.last = key
        lim = np.maximum(amount * np.where(self.glass & wiping, .12, 1), melt * self.near)
        k = _sm(0, .12, lim * 1.12 - self.rank)                    # each drop grows in, or dries up, on its own
        o.data.attributes["size"].data.foreach_set("vector", (self.size * k[:, None]).astype(np.float32).ravel())
        o.data.update()
        return o


# ---------------------------------------------------------------- running water
class Runs(streams.Streams):
    """Rain runs over the whole car plus melt water that starts in the snow. Closes over the loop."""

    def __init__(self, surf, body, speed, seed=992, count=240, loop_frames=1800, fps=30):
        super().__init__(FXState(wetness=1, precip=8, speed=speed, seed=seed), surf, None, count=count, design_speed=speed); self.anchor = body
        self.T, self.fps = loop_frames / fps, fps
        self.near = [float(max(snow_zone(P[:1]).max(), snow_zone(P[:1] + [[0, 0, .08]]).max())) for P, *_ in self.paths]

    def update(self, flow, melt, loop_frame):
        o = object_for("P992_FX_cw_runs", "streams", self.anchor)
        t, V, F, base, live = loop_frame / self.fps, [], [], 0, 0
        for i, (P, N, arc, phase, period, width, v, delay) in enumerate(self.paths):
            level = max(flow, min(1, melt * 1.3) * self.near[i])
            gate = float(_sm(0, .12, level * 1.12 - (i * .618034) % 1))
            if gate <= 0:
                continue
            period = self.T / max(1, round(self.T / period))
            head = ((t / period + phase) % 1) * period * v - delay
            lo, hi = head - .055, min(head, arc[-1])
            sel = np.nonzero((arc >= lo) & (arc <= hi))[0]
            if len(sel) < 5:
                continue
            f = (arc[sel] - lo) / .055
            rad = gate * width * .5 * (.30 + .5 * f + .75 * np.exp(-((f - .93) / .07) ** 2))
            rad[0] *= .15; rad[-1] *= .3
            a, b = streams._bead_ribbon(P[sel], N[sel], rad)
            V.append(a); F.append(b + base); base += len(a); live += 1
        if V:
            set_mesh(o.data, np.concatenate(V) @ self.R.T + self.t, np.concatenate(F))
            if not o.data.materials:
                o.data.materials.append(bpy.data.materials.get("P992_FX_Water") or beads.water_material())
        else:
            o.data.clear_geometry()
        o.visible_shadow = o.visible_diffuse = False
        o["p992_streams"] = live
        return o
