"""Background people for Blender (w28): loop-closing crowd plans and posed, clothed figures. See LIFE_API.md.
Import does not need bpy; add_actors does."""
import math
import numpy as np
import people_body as body
import people_core as K
import people_motion as motion
from people_body import variant
from people_motion import clear_time, make_actor, idle_actor, offset_path, plan_crosswalk, plan_hikers, plan_idle, plan_sidewalk

T = motion.LOOP
BLEND = .7                                      # seconds to settle from the arrival stance into the crossing stance


def lod_for(d):
    return 0 if d < 16 else 1 if d < 45 else 2


# ------------------------------------------------------------------------------------------------ loop plans
def loop_walkers(points, width=3., per_100m=6., seed=0, season="autumn", umbrella=0., both_ways=True):
    """Through-walkers whose arrivals repeat every 60 s. They appear at the path ends, so put both ends out of sight."""
    r = np.random.default_rng([seed, 31]); gap = 1.12 if umbrella else .8
    lanes = max(1, int(width // gap)); out = []
    for k in range(lanes):
        back = both_ways and k >= (lanes + 1) // 2
        P = offset_path(points, (k - (lanes - 1) / 2) * gap); P = P[::-1] if back else P
        v = float(np.clip(r.normal(1.3, .13), .95, 1.6))
        want = per_100m / 100 / lanes * v * T; n = int(want) + int(r.random() < want % 1)
        if not n:
            continue
        slack = T - n * 1.7 / v
        if slack < 0:
            raise ValueError("too many walkers for this width")
        cut = np.sort(r.uniform(0, slack, n)); ts = (cut + np.arange(n) * 1.7 / v + r.uniform(0, T)) % T
        for t0 in ts:
            a = make_actor(variant(int(r.integers(1 << 30)), season, umbrella=bool(r.random() < umbrella)), P, v, float(t0), phase0=r.random(),
                           pose=str(r.choice(["walk", "pockets", "phone"], p=[.78, .15, .07])))
            a["visible"] = (t0, t0 + a["length"] / v); out.append(a)
    return out


def _bend(pts, r=1.0):
    """Round the corners of a polyline."""
    P = [np.asarray(p, float) for p in pts]; out = [P[0]]
    for a, b, c in zip(P[:-2], P[1:-1], P[2:]):
        q = min(r, np.linalg.norm(b - a) * .45, np.linalg.norm(c - b) * .45)
        s, e = b + (a - b) / np.linalg.norm(a - b) * q, b + (c - b) / np.linalg.norm(c - b) * q
        u = np.linspace(0, 1, 9)[:, None]; out += list((1 - u) ** 2 * s + 2 * u * (1 - u) * b + u * u * e)
    return np.array(out + [P[-1]])


def loop_crosswalk(a, b, width=4., n=8, t_green=20., t_clear=32., seed=0, season="autumn", umbrella=0., approach=14.):
    """People walk up to both kerbs, wait, cross on green and leave, every 60 s. `approach` is how far along the pavement
    they come from and go to; those ends must be out of sight. Raises ValueError if they cannot clear the road in time."""
    r = np.random.default_rng([seed, 32])
    base = plan_crosswalk(a, b, width, n, t_green, t_clear, seed, season, umbrella)
    out = []
    for c in base:
        p = c["path"][1]; q0, d = p[0], K.unit((p[-1] - p[0]) * [1, 1, 0]); side = np.array([d[1], -d[0], 0]); z = np.array([0, 0, 1.])
        L = c["clear"]
        s_in, s_out = r.choice([-1., 1.], 2); lane = r.uniform(.2, 1.4)
        come = _bend([q0 + side * s_in * approach - d * (3.4 + lane), q0 - d * (3.4 + lane), q0], 1.2)
        across = q0 + d * (np.linalg.norm((np.asarray(b, float) - np.asarray(a, float))[:2]) + 1.7 + np.linalg.norm((q0 - np.asarray(a, float)) @ d) * 0)
        far = p[np.argmin(np.abs(np.linalg.norm((p - across)[:, :2], axis=1)))]
        go = _bend([q0, far + d * lane, far + d * lane + side * s_out * approach], 1.2)
        # copy the kerb-to-kerb height change of the original path
        s0 = np.linalg.norm((p - q0)[:, :2], axis=1); go[:, 2] = np.interp((go - q0) @ d, s0, p[:, 2])
        B = make_actor(c["variant"], go, c["speed"], c["t_start"], ramp_in=c["ramp_in"], pose=c["pose"]); B["clear"] = L
        v = float(r.uniform(1.15, 1.4))
        A = make_actor(c["variant"], come, v, 0., ramp_out=.9, phase0=r.random(), pose=c["pose"])
        dur = motion.duration(A); ready = c["t_start"] - r.uniform(2.5, 14.); A["t_start"] = float(ready - dur)
        out.append(dict(variant=c["variant"], chain=(A, B), switch=c["t_start"], clear=L, visible=(A["t_start"], c["t_start"] + motion.duration(B))))
    return out


def _jr(act, t):
    """Joint positions and rotations at one instant (short window for the temporal smoothing inside evaluate)."""
    w = t + np.arange(-8, 9) / 60.
    E = motion.evaluate(act, w)
    return {k: v[8] for k, v in E["J"].items()}, {k: v[8] for k, v in E["R"].items()}


def posed(actor, t, M, U=None):
    """World vertices at actor time t: body, then umbrella."""
    if "chain" in actor:
        A, B = actor["chain"]; w = float(np.clip((t - actor["switch"] + BLEND) / BLEND, 0, 1)); w = w * w * (3 - 2 * w)
        todo = [(A, 1 - w), (B, w)]
    else:
        todo = [(actor, 1.)]
    out = 0.
    for act, w in todo:
        if w <= 0:
            continue
        J, R = _jr(act, t); S = act["variant"]["_skel"]; V = body.deform(M, R, J, S)
        if U is not None:
            V = np.vstack([V, U["v"] @ np.asarray(R["prop"]).T + J["prop"]])
        out = out + w * V
    return out


# ------------------------------------------------------------------------------------------------ Blender
# roughness, sheen, bump scale (1/m), bump distance, specular
SURF = {"Skin": (.48, 0, 240, .0004, .45), "Hair": (.52, .15, 160, .0025, .35), "Cloth": (.86, .18, 30, .010, .2), "Shoe": (.42, 0, 60, .0008, .4), "Bag": (.55, 0, 70, .001, .35), "Umbrella": (.42, .1, 14, .002, .4),
        "Metal": (.3, 0, 0, 0, .5), "Eye": (.12, 0, 0, 0, .5)}


def material(name):
    import bpy
    kind = name if name in SURF or name == "Clear" else "Metal" if name == "Grip" else "Cloth"
    m = bpy.data.materials.get("Life_" + kind)
    if m:
        return m
    m = bpy.data.materials.new("Life_" + kind); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    if kind == "Clear":
        nt.nodes.clear(); n = nt.nodes.new
        o, x, t, g, f = n("ShaderNodeOutputMaterial"), n("ShaderNodeMixShader"), n("ShaderNodeBsdfTransparent"), n("ShaderNodeBsdfGlossy"), n("ShaderNodeLayerWeight")
        t.inputs[0].default_value = (.86, .88, .89, 1); g.inputs["Roughness"].default_value = .08; f.inputs[0].default_value = .35
        nt.links.new(f.outputs["Fresnel"], x.inputs[0]); nt.links.new(t.outputs[0], x.inputs[1]); nt.links.new(g.outputs[0], x.inputs[2]); nt.links.new(x.outputs[0], o.inputs[0])
        return m
    rough, sheen, sc, dist, spec = SURF[kind]
    n = lambda k: nt.nodes.new("ShaderNode" + k)
    c = n("Attribute"); c.attribute_name = "col"
    w = n("Attribute"); w.attribute_type, w.attribute_name = "OBJECT", "wet"
    dark = n("MapRange"); nt.links.new(w.outputs["Fac"], dark.inputs[0]); dark.inputs[3].default_value, dark.inputs[4].default_value = 1., .62 if kind in ("Cloth", "Hair") else .9
    mul = n("VectorMath"); mul.operation = "SCALE"; nt.links.new(c.outputs["Color"], mul.inputs[0]); nt.links.new(dark.outputs[0], mul.inputs["Scale"])
    nt.links.new(mul.outputs[0], b.inputs["Base Color"])
    rr = n("MapRange"); nt.links.new(w.outputs["Fac"], rr.inputs[0]); rr.inputs[3].default_value, rr.inputs[4].default_value = rough, rough * (.75 if kind == "Cloth" else .4); nt.links.new(rr.outputs[0], b.inputs["Roughness"])
    b.inputs["Specular IOR Level"].default_value = spec
    if sheen:
        b.inputs["Sheen Weight"].default_value = sheen; b.inputs["Sheen Roughness"].default_value = .5
    if kind == "Skin":
        b.inputs["Subsurface Weight"].default_value = .12; b.inputs["Subsurface Radius"].default_value = (.012, .005, .003); b.inputs["Subsurface Scale"].default_value = .6
    if sc:                                     # folds sit in rest space, so they travel with the cloth
        rest = n("Attribute"); rest.attribute_name = "rest"; x = n("TexNoise"); x.inputs["Detail"].default_value = 5.; st = n("Mapping")
        st.inputs["Scale"].default_value = (1., 1., .38) if kind == "Cloth" else (1., 1., .2) if kind == "Hair" else (1, 1, 1)
        nt.links.new(rest.outputs["Vector"], st.inputs[0]); nt.links.new(st.outputs[0], x.inputs["Vector"]); x.inputs["Scale"].default_value = sc
        bp = n("Bump"); bp.inputs["Strength"].default_value = .55; bp.inputs["Distance"].default_value = dist
        h = x.outputs["Fac"]
        if kind == "Cloth":                    # broad drape folds under the fine ones
            y = n("TexNoise"); y.inputs["Scale"].default_value = 9.; y.inputs["Distortion"].default_value = .7; nt.links.new(st.outputs[0], y.inputs["Vector"])
            s = n("Math"); s.operation = "MULTIPLY_ADD"; nt.links.new(y.outputs["Fac"], s.inputs[0]); s.inputs[1].default_value = 3.; nt.links.new(h, s.inputs[2]); h = s.outputs[0]
        nt.links.new(h, bp.inputs["Height"]); nt.links.new(bp.outputs[0], b.inputs["Normal"])
    return m


_REST = {}


def _rest(v, lod):
    k = (body.shape_key(v), lod)
    if k not in _REST:
        _REST[k] = body.build(v, lod)
    return _REST[k]


class Crowd:
    """Posed people. Call pose(frame) before rendering each frame; there are no keyframes to store."""

    def __init__(self, actors, collection, camera=None, lod="auto", wet=0., only_visible=True):
        self.col, self.items = collection, []
        for i, a in enumerate(actors):
            t0, t1 = a.get("visible", (0., T))
            if t1 - t0 >= T and not (a.get("chain") or a.get("speed")):
                copies = [(0, True)]
            else:
                if not math.isfinite(t0):
                    raise ValueError("plan_crosswalk actors start waiting at minus infinity; use loop_crosswalk for loops")
                copies = [(k, False) for k in range(math.floor((t0 - T) / T), math.ceil(t1 / T) + 1) if t0 - k * T < T and t1 - k * T > 0]
            for k, idle in copies:
                d = 1e9
                if camera is not None and lod == "auto":
                    for t in np.arange(0, T, .5):
                        if idle or t0 <= t + k * T <= t1:
                            cp = camera(t) if callable(camera) else camera
                            d = min(d, float(np.linalg.norm(np.asarray(cp, float) - self._where(a, t + k * T))))
                l = lod if lod != "auto" else lod_for(d) if camera is not None else 1
                self.items.append(self._figure(f"Life_{i:03d}_{k}", a, k, idle, l, wet))

    @staticmethod
    def _where(a, t):
        if "chain" in a:
            a = a["chain"][0] if t < a["switch"] else a["chain"][1]
        return motion.path_at(a, motion.travel(a, np.array([t]))[0])[0][0]

    def _figure(self, name, a, k, idle, lod, wet):
        import bpy
        v = a["variant"]; M = _rest(v, lod); c = v["colours"]; U = body.umbrella(lod) if v["umbrella"] else None
        mute = lambda q, s: [float(x * s + (1 - s) * np.mean(q)) * .8 for x in q]
        pal = dict(Skin=c["skin"], Hair=c["hair"], Bottom=c["bottom"], Shoe=c["shoe"], Bag=c["bag"], Top=c["top"], Outer=c["outer"], Knit=mute(c["accent"], .55), Umbrella=c["umb"], Eye=(.75, .73, .70),
                   Metal=(.35, .35, .36), Grip=(.015, .015, .015), Accent=(.024, .022, .026), Accent2=(.020, .019, .021))
        F, mats, idx, cols, off = [], [], [], [], 0
        for P in [M] + ([U] if U else []):
            n = len(P["v"]); vc = np.ones((n, 3)) * .4; f = np.asarray(P["f"])
            for j, mn in enumerate(P["mats"]):
                s = np.asarray(P["mat"]) == j; q = "Clear" if mn == "Umbrella" and v["clear_umbrella"] else mn
                me_ = material(q)
                if me_ not in mats:
                    mats.append(me_)
                vc[np.unique(f[s])] = pal.get(mn, c["bottom"])
                idx.append((s, mats.index(me_), len(F)))
            cols.append(vc * P.get("tint", np.ones((n, 3)))); F.append(f + off); off += n
        mi = np.concatenate([sum(((s * m) for s, m, g in idx if g == j)) for j in range(len(F))]).astype(np.int32)
        F = np.vstack(F).astype(np.int32); rest = np.vstack([M["v"]] + ([U["v"]] if U else [])).astype(np.float32)
        me = bpy.data.meshes.new(name)
        me.vertices.add(off); me.vertices.foreach_set("co", rest.ravel()); me.loops.add(4 * len(F)); me.loops.foreach_set("vertex_index", F.ravel())
        me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, 4 * len(F), 4, dtype=np.int32))
        for q in mats:
            me.materials.append(q)
        me.polygons.foreach_set("material_index", mi); me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
        x = me.color_attributes.new("col", "FLOAT_COLOR", "POINT"); x.data.foreach_set("color", np.hstack([np.vstack(cols), np.ones((off, 1))]).astype(np.float32).ravel())
        me.attributes.new("rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", (rest + np.float32(v["seed"] % 97)).ravel())
        me.update(calc_edges=True)
        o = bpy.data.objects.new(name, me); o["wet"] = float(wet); self.col.objects.link(o)
        return dict(o=o, a=a, k=k, idle=idle, M=M, U=U, lod=lod)

    def pose(self, frame, fps=30, frame0=1):
        """Pose everyone for this frame; the picture at frame0 + 60 s equals the picture at frame0."""
        t = (frame - frame0) / fps
        for q in self.items:
            tau = t if q["idle"] else t + q["k"] * T
            a, o = q["a"], q["o"]; vis = a.get("visible", (0., T)); on = q["idle"] or vis[0] <= tau < vis[1]
            o.hide_render = o.hide_viewport = not on
            if not on:
                continue
            V = posed(a, tau, q["M"], q["U"]); c = V.min(0) * [1, 1, 0] + V.max(0) * [0, 0, 0]     # keep coordinates small for float32
            o.location = c; o.data.vertices.foreach_set("co", (V - c).astype(np.float32).ravel()); o.data.update()

    def remove(self):
        import bpy
        for q in self.items:
            bpy.data.meshes.remove(q["o"].data)
        self.items = []


def add_actors(actors, collection, camera=None, lod="auto", wet=0.):
    return Crowd(actors, collection, camera, lod, wet)


def check(actors, step=1.):
    """Raise if the crowd at 60 s differs from the crowd at 0 s. Returns the worst joint error in metres."""
    def state(t):
        out = []
        for a in actors:
            t0, t1 = a.get("visible", (0., T)); idle = t1 - t0 >= T and not (a.get("chain") or a.get("speed"))
            for k in [0] if idle else range(math.floor((t0 - T) / T), math.ceil(t1 / T) + 2):
                tau = t + k * T
                if idle or t0 <= tau < t1:
                    b = a if "chain" not in a else a["chain"][0] if tau < a["switch"] else a["chain"][1]
                    J, _ = _jr(b, tau); out.append((a["variant"]["seed"], *np.concatenate([J[q] for q in ("head", "hand_R", "foot_L")])))
        return sorted(out)
    A, B = state(0.), state(T)
    if len(A) != len(B):
        raise ValueError(f"{len(A)} people at 0 s but {len(B)} at {T:.0f} s")
    e = max([float(np.abs(np.subtract(x, y)).max()) for x, y in zip(A, B)] or [0.])
    if e > .01:
        raise ValueError(f"crowd does not close: {e:.3f} m")
    return e


if __name__ == "__main__":
    import time
    A = loop_walkers([(0, 0, 0), (0, 90, 0)], per_100m=9, seed=1) + loop_crosswalk((-6, 30, .1), (6, 30, .1), n=8, seed=2) + plan_idle([(3, 3, 0, 1.)], seed=3)
    print(len(A), "actors, closure", check(A))
    M = _rest(A[0]["variant"], 0); t = time.time(); posed(A[0], 20., M); print("pose LOD0", round(time.time() - t, 3), "s")
    c = next(a for a in A if "chain" in a); M = _rest(c["variant"], 2); P = [posed(c, c["switch"] + q, M) for q in (-BLEND - 1 / 30, -BLEND, -.35, -.35 + 1 / 30, -1e-6, 1 / 30)]
    print("largest step across the hand-over", [round(float(np.abs(b - a).max()), 3) for a, b in zip(P[::2], P[1::2])])
