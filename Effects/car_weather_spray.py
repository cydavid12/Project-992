"""What the tyres throw up (water, snow powder, dust) and what leaves the exhaust. Nothing exists at standstill.
Two volumes, one per axle, each with a fan behind both contact patches; the noise is cross-faded so that it closes over the loop."""
import math
import numpy as np
import bpy
from nodes import fresh_material, value, xyz, combine, noise, set_mesh, object_for, set_values, S
from state import smooth, FXState
import spray, streaks

XR, XF, CLOSE = .775, .80, 45          # m, m, frames of cross-fade at the seam
KINDS = {"water": (.93, .95, 1.0), "snow": (.985, .99, 1.0), "dust": (.86, .70, .52)}
GRIT = {"snow": (.86, .89, .93), "dust": (.38, .28, .18)}


def plume_material(name, x0, jet=False, glow=False, seam=False):
    """seam: the dearer version for the cross-fade at the end of the loop. Leaves y=0 along -Y at x=+-x0. Values: see `vals`."""
    m, t = fresh_material(name)
    tc = t.nodes.new("ShaderNodeTexCoord"); x, y, z = xyz(t, tc.outputs["Object"])
    vals = dict(amount=0, w0=.1, wg=.2, h0=.08, hg=.2, rise=0, reach=2, end=4, d1=0, d2=0, seam=0, stretch=1, freq=3, red=1, green=1, blue=1, heat=0)
    V = {k: value(t, k, v) for k, v in vals.items()}
    s = (-y).max(0.0)
    def turb(d):
        q = lambda k, o: combine(t, x * V["freq"] * k + o, (y + d) * V["freq"] * k / V["stretch"], z * V["freq"] * k)
        return noise(t, q(1.0, 3.0), 1, 3, .62), noise(t, q(.33, 11.0), 1, 1)
    n, big = turb(V["d1"])
    if seam:
        a2, b2 = turb(V["d2"]); n = n * (1.0 - V["seam"]) + a2 * V["seam"]; big = big * (1.0 - V["seam"]) + b2 * V["seam"]
    w = V["w0"] + V["wg"] * s ** .8
    h = V["h0"] + V["hg"] * s ** .75 * (.55 + .9 * big)
    qx = (x.abs() - x0 + (big - .5) * s * .30) / w
    zz = z - V["rise"] * s * s
    qz = zz / h
    core = (-(qx * qx + qz * qz) * 1.3).exp()
    puff = n.smooth(.40, .66) * .85 + n.smooth(.30, .5) * .15
    fall = (-(s / V["reach"])).exp() * V["w0"] * V["h0"] / (w * h) * (1.0 - s.smooth(V["end"] * .55, V["end"]))
    dens = V["amount"] * core * puff * fall * s.smooth(.0, .10 if not jet else .03)
    out = t.nodes.new("ShaderNodeOutputMaterial")
    c = t.nodes.new("ShaderNodeCombineColor")
    for i, k in enumerate(("red", "green", "blue")):
        t.links.new(V[k].s, c.inputs[i])
    if glow:
        e = t.nodes.new("ShaderNodeEmission"); t.links.new(c.outputs[0], e.inputs[0])
        t.links.new((dens * V["heat"]).s, e.inputs[1]); t.links.new(e.outputs[0], out.inputs["Volume"])
        return m
    vol = t.nodes.new("ShaderNodeVolumeScatter"); vol.inputs["Anisotropy"].default_value = .3
    t.links.new(c.outputs[0], vol.inputs["Color"]); t.links.new(dens.s, vol.inputs["Density"])
    t.links.new(vol.outputs[0], out.inputs["Volume"])
    return m


def _box(name, body, loc, half, length, z0, z1, x0, seam=0.0, **k):
    o = object_for(name, "spray", body)
    mn = name + ("_seam" if seam > 0 else "")
    m = bpy.data.materials.get(mn) or plume_material(mn, x0, seam=seam > 0, **k)
    v = np.array([[a, b, c] for a in (-half, half) for b in (-length, .02) for c in (z0, z1)])
    f = np.array([[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]])
    if not o.data.vertices:
        set_mesh(o.data, v, f, smooth=False)
    o.data.vertices.foreach_set("co", v.astype(np.float32).ravel()); o.data.update()      # as small as the cloud: empty volume costs time
    if not o.data.materials:
        o.data.materials.append(m)
    o.data.materials[0] = m
    o.location = loc; o.visible_shadow = o.visible_diffuse = False
    return o, m


def _seam(drive, lf, d, lap):
    """Two noise offsets and their blend: at the end of the loop the noise is already that of its start."""
    if drive.clip == "arrival":
        return d, d, 0.0
    f = lf % drive.loop_frames if drive.clip == "loop" else lf
    left = drive.loop_frames - f
    return d % lap, d % lap - lap, smooth(CLOSE, 0, left) if drive.clip == "loop" else 0.0


def grit_material(kind):
    n = f"P992_FX_cw_grit_{kind}"
    m = bpy.data.materials.get(n)
    if m:
        return m
    m, t = fresh_material(n); N, L = t.nodes, t.links.new
    a = N.new("ShaderNodeAttribute"); a.attribute_name = "cover"
    d = N.new("ShaderNodeBsdfDiffuse"); d.inputs[0].default_value = (*GRIT[kind], 1)
    tl = N.new("ShaderNodeBsdfTranslucent"); tl.inputs[0].default_value = (*GRIT[kind], 1)
    h = N.new("ShaderNodeMixShader"); h.inputs[0].default_value = .4; L(d.outputs[0], h.inputs[1]); L(tl.outputs[0], h.inputs[2])
    x = N.new("ShaderNodeMixShader"); L(a.outputs["Fac"], x.inputs[0]); L(N.new("ShaderNodeBsdfTransparent").outputs[0], x.inputs[1])
    L(h.outputs[0], x.inputs[2]); L(x.outputs[0], N.new("ShaderNodeOutputMaterial").inputs[0])
    return m


class _Track(FXState):
    """FXState whose speed and distance come from the Drive; spray._drops needs nothing else."""
    def speed_at(self, f): return self.drive.speed(f)
    def distance_at(self, f): return self.drive.distance(f)
    def birth(self, f): return (self.j0 + f) % self.drive.loop_frames + 100000


def update(drive, clip_frame, a, body, exposure=1 / 30, seed=992):
    """a: Air. Returns the amounts used."""
    v = drive.speed(clip_frame); d = drive.distance(clip_frame); lf = drive.j0 + clip_frame
    go = smooth(.4, 3.0, v)
    k = min(v / 25, 1.3)
    amt = {"water": a.road_wet * (1 - a.road_snow) * go * k ** 1.5, "snow": a.road_snow * go * k ** 1.2, "dust": a.road_dust * go * k ** 1.3}
    tot = sum(amt.values())
    d1, d2, seam = _seam(drive, lf, d * .62, drive.lap * .62)
    light = (amt["snow"] + amt["dust"]) / max(tot, 1e-9)         # powder and dust hang and spread more than water
    wg, hg, h0 = .10 + .07 * light, (.12 + .16 * light) * (.6 + .5 * k), .07 + .05 * k
    for name, y0, x0, share, end in (("rear", 0.0, XR, 1.0, 3.4 + 1.6 * min(k, 1)), ("front", 2.457, XF, .45, 2.2)):
        o, m = _box(f"P992_FX_cw_spray_{name}", body, (0, y0 - .10, .004), x0 + 1.75 * (.16 + wg * end ** .8), end, 0, 1.75 * (h0 + hg * end ** .75), x0, seam=seam)
        o.hide_render = o.hide_viewport = tot < 1e-3
        if tot < 1e-3:
            continue
        col = np.sum([np.array(KINDS[q]) * amt[q] for q in KINDS], 0) / tot
        set_values(m.node_tree, amount=share * (amt["water"] * 30 + amt["snow"] * 80 + amt["dust"] * 42), w0=.16, h0=h0, wg=wg, hg=hg, reach=(.9 + 1.0 * light) * (.6 + .6 * k), end=end, d1=d1, d2=d2, seam=seam,
                   stretch=1 + v * exposure * 2.2, freq=4.6 - 1.4 * light, red=col[0], green=col[1], blue=col[2])
    # --- drops, crumbs and grit: thin streaks over the shutter
    for kind, want, size in (("water", amt["water"], 1.0), ("snow", amt["snow"] * .30, 2.2), ("dust", amt["dust"] * .10, .9)):
        o = object_for(f"P992_FX_cw_{kind}_drops", "spray", body)
        parts = []
        if want > .01:
            st = _Track(wetness={"water": .15 + .7 * a.road_wet, "snow": .42 * a.road_snow, "dust": .33 * min(a.road_dust, 1)}[kind], seed=seed + len(kind))
            object.__setattr__(st, "drive", drive); object.__setattr__(st, "j0", drive.j0)
            parts = [p for p in (spray._drops(st, clip_frame, w) for w in spray.WHEELS) if p]
        if parts:
            c, dm, vel = (np.concatenate(q) for q in zip(*parts))
            vec = vel * exposure
            streaks.build(o, c, vec, dm * size, streaks.coverage(dm * size, np.linalg.norm(vec, axis=1), 3.0 * smooth(.3, 1.5, v)), 3)
        else:
            o.data.clear_geometry()
        streaks.finish(o, (bpy.data.materials.get("P992_FX_Streak") or streaks.water_streak_material()) if kind == "water" else grit_material(kind))
    return amt


def exhaust(drive, clip_frame, a, body):
    """Vapour that condenses in cold damp air, breathing at idle, and the short flash of a sharp lift."""
    v = drive.speed(clip_frame); lf = drive.j0 + clip_frame; t = lf / 30; T = drive.loop_frames / 30
    vis = (1 - smooth(2.0, 17.0, a.temp)) * smooth(.3, .85, a.humidity)
    k = min(v / 12, 1)
    pull = min(max(drive._at(drive.a, clip_frame), 0) / 1.5, 1)
    breath = 1 + .38 * (1 - k) * math.sin(2 * math.pi * round(T / 2.6) * t / T) + .5 * pull
    p = bpy.data.objects.get("P992_Exhaust_R")
    loc = (0, -1.045, .28) if p is None else (0, p.location.y - .012, p.location.z)
    d1, d2, seam = _seam(drive, lf, t * 1.5 + drive.distance(clip_frame) * .7, T * 1.5 + drive.lap * .7)
    o, m = _box("P992_FX_cw_vapour", body, loc, .85, 2.9, -.27, 1.15, .0605, seam=seam, jet=True)
    o.hide_render = o.hide_viewport = vis < .02
    set_values(m.node_tree, amount=45 * vis * breath * (1 - .62 * k), w0=.042, h0=.042, wg=.15 + .06 * k, hg=.17, rise=.15 * (1 - k), reach=.75 + .3 * k,
               end=2.6, d1=d1, d2=d2, seam=seam, stretch=1.2 + 2 * k, freq=7.0, red=.95, green=.97, blue=1)
    f = drive.flash(clip_frame)
    o, m = _box("P992_FX_cw_flash", body, loc, .16, .50, -.10, .13, .0605, jet=True, glow=True)
    o.hide_render = o.hide_viewport = f <= 0
    r = np.random.default_rng([992, int(lf)]).random(3)
    set_values(m.node_tree, amount=60 * f, heat=7 * (.35 + .65 * a.night), w0=.030, h0=.030, wg=.045, hg=.05, reach=.07 + .05 * r[0], end=.32, d1=r[1] * 20, d2=0, seam=0,
               stretch=2.6, freq=16, red=1.0, green=.42 + .1 * r[2], blue=.16)
    L = bpy.data.objects.get("P992_FX_cw_flashlight")
    if L is None:
        L = bpy.data.objects.new("P992_FX_cw_flashlight", bpy.data.lights.new("P992_FX_cw_flashlight", "POINT")); o.users_collection[0].objects.link(L)
        L.data.color = (1, .45, .16); L.data.shadow_soft_size = .05; L.parent = body
    L.location = (0, loc[1] - .13, loc[2]); L.data.energy = 3 * f * (.35 + .65 * a.night); L.hide_render = f <= 0
    return {"vapour": round(vis, 2), "flash": round(f, 2)}
