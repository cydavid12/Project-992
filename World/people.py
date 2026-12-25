"""Background people for Blender: loop-closing crowd plans and posed, clothed figures, riders, hikers, a street vendor. See LIFE_API.md.
Import does not need bpy; add_actors does."""
import math
import numpy as np
import people_body as body
import people_core as K
import people_motion as motion
import people_props as props
import people_ride as ride
from people_body import variant
from people_motion import clear_time, make_actor, idle_actor, offset_path, plan_crosswalk, plan_hikers, plan_idle, plan_sidewalk

T = motion.LOOP
BLEND = .7                                      # seconds to settle from the arrival stance into the crossing stance


def lod_for(d):
    return 0 if d < 12 else 1 if d < 40 else 2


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
                           pose=_pose(r))
            a["visible"] = (t0, t0 + a["length"] / v); out.append(a)
    return out


def _pose(r):
    return str(r.choice(["walk", "strap", "pockets", "phone", "coffee"], p=[.60, .13, .13, .08, .06]))


def _through(a):
    a["visible"] = (a["t_start"], a["t_start"] + motion.duration(a)); return a


def loop_groups(points, n=3, seed=0, season="autumn", umbrella=0., speed=None, sizes=(2, 2, 2, 3), side=0., child=.15):
    """n groups of friends, couples and families who walk abreast and talk, every 60 s. `side` shifts them off the path."""
    r = np.random.default_rng([seed, 33]); out = []; v = float(speed or r.uniform(1.0, 1.2))
    t = np.sort(r.uniform(0, max(T - n * 6., 1.), n)) + np.arange(n) * 6. + r.uniform(0, T)
    for g in range(n):
        m = int(r.choice(sizes)); gap = 1.05 if umbrella else .66; back = bool(g % 2); talk = int(r.integers(1 << 20))
        for i in range(m):
            o = (i - (m - 1) / 2) * gap; P = offset_path(points, (o if not back else -o) + side * (1 if g % 2 else -1)); P = P[::-1] if back else P
            kid = m == 3 and i == 1 and r.random() < child * 2
            a = make_actor(variant(int(r.integers(1 << 30)), season, kind="child" if kid else None, umbrella=bool(r.random() < umbrella)), P, v, float(t[g] % T + (.22 if m == 3 and i == 1 else r.uniform(0, .10))), phase0=r.random(), pose="walk" if kid else str(r.choice(["talk", "talk", "pockets", "strap"])))
            a.update(mate=1. if i == 0 else -1. if i == m - 1 else float(r.choice([-1., 1.])), talk=talk, first=i == g % m); a["speed"] = a["length"] / motion.arclen(points) * v; out.append(_through(a))
    return out


def chat_groups(spots, seed=0, season="autumn", umbrella=0.):
    """Standing groups that talk: spots = [(x, y, z, heading, people)]."""
    r = np.random.default_rng([seed, 34]); out = []
    for x, y, z, h, m in spots:
        rad = .52 if m == 2 else .50 + .09 * m; talk = int(r.integers(1 << 20))
        for i in range(m):
            q = h + 2 * np.pi * i / m + r.uniform(-.15, .15); face = q + np.pi / 2 + (0 if m > 2 else r.choice([-.5, .5])) + r.uniform(-.2, .2)
            a = motion.idle_actor(variant(int(r.integers(1 << 30)), season, umbrella=bool(r.random() < umbrella)), (x + rad * np.cos(q), y + rad * np.sin(q), z), face, str(r.choice(["chat", "chat", "crossed", "coffee", "hips", "pockets"])), r.random())
            d = (q + np.pi / 2 - face + np.pi) % (2 * np.pi) - np.pi; a.update(mate=float(np.clip(-d / .8, -1, 1)), talk=talk, first=i == 0, visible=(0., T)); out.append(a)
    return out


def loop_riders(points, kind="bicycle", n=2, seed=0, season="autumn", speed=None, both_ways=False):
    """Cyclists (about 4.6 m/s) or scooter riders (about 8 m/s) who pass every 60 s. Path ends must be out of sight."""
    if kind not in ("bicycle", "scooter"):
        raise ValueError(f"unknown ride {kind!r}")
    r = np.random.default_rng([seed, 35]); out = []; v = float(speed or (4.6 if kind == "bicycle" else 8.)); t = r.uniform(0, T) + np.arange(n) * T / n + r.uniform(-.3, .3, n) * T / max(n, 1) * .8
    for i in range(n):
        P = np.asarray(points, float); P = P[::-1] if both_ways and i % 2 else P; hat = "moto" if kind == "scooter" else str(r.choice(["helmet", "none", "beanie" if season == "winter" else "cap"], p=[.55, .30, .15]))
        w = variant(int(r.integers(1 << 30)), season, kind="adult", hat=hat, bottom="shorts" if season == "summer" and r.random() < .4 else "trousers", scarf=False, bag=str(r.choice(["backpack", "none"])), glasses=0)
        if w["outer"] in ("coat", "longcoat", "raincoat"):
            w = variant(w["seed"], season, kind="adult", hat=hat, bottom="trousers", outer="jacket", scarf=False, bag=w["bag"], glasses=0)
        a = make_actor(w, P, v, float(t[i] % T), pose="ride", ride=kind); out.append(_through(a))
    return out


def loop_hikers(points, n=2, seed=0, season="autumn", speed=.95, t0=0., poles=.7):
    """Hikers in file with packs and poles, once every 60 s; the trail must start and end out of sight."""
    r = np.random.default_rng([seed, 36]); out = []
    for i in range(n):
        out.append(_through(make_actor(variant(int(r.integers(1 << 30)), season, kind="hiker"), points, speed, float(t0 + i * 2.3 / speed + r.uniform(0, .4)), phase0=r.random(), pose="poles" if r.random() < poles else "strap")))
    return out


def vendor(x, y, z, heading, seed=0, season="autumn", customers=2):
    """A street vendor behind a fruit cart (2 x 1.6 m, customers on the +Y side) and people choosing. add_actors builds the cart."""
    r = np.random.default_rng([seed, 37]); c, s = math.cos(heading), math.sin(heading); at = lambda a, b: (x + c * a - s * b, y + s * a + c * b, z)
    v = variant(int(r.integers(1 << 30)), season, kind="adult", bag="none", outer="none" if season == "summer" else "jacket", bottom="trousers", scarf=False, hat=str(r.choice(["cap", "beanie" if season != "summer" else "none"])))
    out = [motion.idle_actor(v, at(0, -.02), heading, "vendor")]; out[0].update(stall=(at(0, 0), heading, int(seed)), visible=(0., T))
    for i in range(customers):
        a = motion.idle_actor(variant(int(r.integers(1 << 30)), season), at((i - (customers - 1) / 2) * .75 + r.uniform(-.08, .08), 1.75 + r.uniform(0, .15)), heading + math.pi + r.uniform(-.35, .35), str(r.choice(["chat", "strap", "hips", "wait"])), r.random()); a["visible"] = (0., T); out.append(a)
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
    w = t + np.arange(-18, 19) / 60.
    E = motion.evaluate(act, w)
    return {k: v[18] for k, v in E["J"].items()}, {k: v[18] for k, v in E["R"].items()}


def _props(v, a, lod):
    """Rigid things this actor carries or rides: [(mesh, part name)]."""
    out = [(body.umbrella(lod), "prop")] if v["umbrella"] else []; p = a["chain"][1]["pose"] if "chain" in a else a["pose"]
    if a.get("ride"):
        W = props.bicycle(ride.saddle(v), lod) if a["ride"] == "bicycle" else props.scooter(lod); out += [(m, k) for k, m in W.items()]
    elif lod < 2:
        out += {"phone": [(props.phone(), "phone")], "coffee": [(props.cup(), "cup")], "cane": [(props.cane(), "cane")]}.get(p, [])
    if p == "poles":
        out += [(props.pole(), "pole_R"), (props.pole(), "pole_L")]
    return out


def posed(actor, t, M, U=None):
    """World vertices at actor time t: body, then rigid props. U: None, an umbrella mesh, or [(mesh, part)]."""
    if "chain" in actor:
        A, B = actor["chain"]; w = float(np.clip((t - actor["switch"] + BLEND) / BLEND, 0, 1)); w = w * w * (3 - 2 * w)
        todo = [(A, 1 - w), (B, w)]
    else:
        todo = [(actor, 1.)]
    U = [] if U is None else [(U, "prop")] if isinstance(U, dict) else U; out = 0.
    for act, w in todo:
        if w <= 0:
            continue
        J, R = _jr(act, t); S = act["variant"]["_skel"]
        out = out + w * np.vstack([body.deform(M, R, J, S) if act.get("ride") else body.drape(body.deform(M, R, J, S), M, R, J, S)] + [u["v"] @ np.asarray(R[p]).T + J[p] for u, p in U])
    return out


# ------------------------------------------------------------------------------------------------ Blender
# roughness, sheen, bump scale (1/m), bump distance, specular, darkening when wet, share of roughness left when wet
SURF = {"Skin": (.46, 0, 190, .0004, .42, .95, .55), "Hair": (.58, .10, 210, .0026, .24, .62, .60), "Wool": (.93, .30, 26, .006, .15, .55, .80), "Cotton": (.86, .12, 34, .006, .22, .55, .70), "Stripe": (.86, .12, 34, .006, .22, .55, .70), "Check": (.86, .12, 34, .006, .22, .55, .70),
        "Denim": (.84, .08, 40, .005, .25, .50, .70), "Knit": (.95, .35, 24, .006, .12, .55, .85), "Shell": (.52, .04, 30, .007, .38, .80, .40), "Leather": (.38, 0, 60, .0010, .45, .85, .45), "Shoe": (.42, 0, 60, .0008, .42, .8, .45), "Sole": (.7, 0, 0, 0, .3, .7, .6), "Bag": (.58, .05, 50, .002, .35, .75, .5),
        "Umbrella": (.42, .1, 14, .002, .4, .9, .4), "Metal": (.30, 0, 0, 0, .5, 1, .6), "Eye": (.10, 0, 0, 0, .5, 1, 1), "Rubber": (.62, 0, 0, 0, .3, .9, .4), "Paint": (.26, 0, 0, 0, .5, 1, .5), "Glass": (.03, 0, 0, 0, .8, 1, 1), "Paper": (.7, 0, 0, 0, .3, .8, .7), "Wood": (.7, 0, 30, .001, .3, .5, .5),
        "Awning": (.75, .1, 20, .003, .25, .6, .6), "Fruit": (.34, 0, 0, 0, .45, 1, .5), "Screen": (.2, 0, 0, 0, .5, 1, 1), "HeadLamp": (.1, 0, 0, 0, .5, 1, 1), "TailLamp": (.2, 0, 0, 0, .5, 1, 1), "Bulb": (.3, 0, 0, 0, .5, 1, 1)}
GLOW = {"Screen": ("phone", (.62, .78, 1.)), "HeadLamp": ("lamps", (1., .93, .82)), "TailLamp": ("lamps", (1., .03, .015)), "Bulb": ("lamps", (1., .66, .34))}
FIXED = dict(Eye=(.40, .38, .36), Metal=(.42, .42, .43), Grip=(.015, .015, .015), Accent=(.024, .022, .026), Accent2=(.020, .019, .021), Rubber=(.018, .018, .019), Leather=(.040, .024, .016), Screen=(.02, .02, .025), Glass=(.35, .37, .40), Paper=(.62, .58, .50), Wood=(.24, .15, .085),
             HeadLamp=(.75, .75, .72), TailLamp=(.25, .012, .010), Bulb=(.8, .7, .5), AwningA=(.62, .60, .54), AwningB=(.17, .045, .035), FruitA=(.52, .035, .020), FruitB=(.62, .20, .015), FruitC=(.20, .30, .035), FruitD=(.60, .42, .045))


def material(name):
    """Shared shaders; colour comes from the vertex colour, wetness and lamp strength from the object."""
    import bpy
    kind = name if name in SURF or name == "Clear" else "Rubber" if name == "Grip" else name[:-1] if name[:-1] in ("Awning", "Fruit") else "Cotton"
    m = bpy.data.materials.get("Life_" + kind)
    if m:
        return m
    m = bpy.data.materials.new("Life_" + kind); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; L = nt.links.new
    if kind == "Clear":
        nt.nodes.clear(); n = nt.nodes.new
        o, x, t, g, f = n("ShaderNodeOutputMaterial"), n("ShaderNodeMixShader"), n("ShaderNodeBsdfTransparent"), n("ShaderNodeBsdfGlossy"), n("ShaderNodeLayerWeight")
        t.inputs[0].default_value = (.86, .88, .89, 1); g.inputs["Roughness"].default_value = .08; f.inputs[0].default_value = .35
        L(f.outputs["Fresnel"], x.inputs[0]); L(t.outputs[0], x.inputs[1]); L(g.outputs[0], x.inputs[2]); L(x.outputs[0], o.inputs[0])
        return m
    rough, sheen, sc, dist, spec, wdark, wrough = SURF[kind]

    def n(k, **kw):
        q = nt.nodes.new("ShaderNode" + k)
        for a, v in kw.items():
            setattr(q, a, v)
        return q

    def math_(op, a, b_=0.):
        q = n("Math", operation=op)
        for i, v in enumerate((a, b_)):
            L(v, q.inputs[i]) if hasattr(v, "links") else setattr(q.inputs[i], "default_value", v)
        return q.outputs[0]

    def scale(col, f):
        q = n("VectorMath", operation="SCALE"); L(col, q.inputs[0]); L(f, q.inputs["Scale"]); return q.outputs[0]

    def ramp(f, a, b_, c, d):
        q = n("MapRange"); L(f, q.inputs[0])
        for i, v in enumerate((a, b_, c, d)):
            q.inputs[i + 1].default_value = v
        return q.outputs[0]
    col = n("Attribute", attribute_name="col").outputs["Color"]; wet = n("Attribute", attribute_type="OBJECT", attribute_name="wet").outputs["Fac"]
    rest = n("Attribute", attribute_name="rest").outputs["Vector"]; r_ = ramp(wet, 0, 1, rough, rough * wrough)
    if kind in ("Stripe", "Check"):                                    # woven pattern in the cloth's own space
        x = n("SeparateXYZ"); L(rest, x.inputs[0]); band = lambda o, w, d: math_("LESS_THAN", math_("FRACT", math_("DIVIDE", x.outputs[o], w)), d)
        p = band("Z", .028, .38) if kind == "Stripe" else math_("ADD", math_("MULTIPLY", band("Z", .062, .42), .5), math_("MULTIPLY", band("X", .062, .42), .5)); col = scale(col, ramp(p, 0, 1, 1.12, .42))
    if sc:                                                             # rest space: marks and folds travel with the cloth
        mp = n("Mapping"); mp.inputs["Scale"].default_value = (1, 1, .16) if kind == "Hair" else (1., 1., .55); L(rest, mp.inputs[0]); x = n("TexNoise"); x.inputs["Scale"].default_value = sc; x.inputs["Detail"].default_value = 3.; L(mp.outputs[0], x.inputs["Vector"]); h = x.outputs["Fac"]
        if kind not in ("Skin", "Hair"):
            col = scale(col, ramp(h, .3, .7, .86, 1.12)); f = n("TexNoise"); f.inputs["Scale"].default_value = {"Knit": 190., "Wool": 330., "Denim": 420.}.get(kind, 520.); f.inputs["Detail"].default_value = 1.; L(rest, f.inputs["Vector"])
            col = scale(col, ramp(f.outputs["Fac"], .3, .7, *((.70, 1.28) if kind in ("Wool", "Denim", "Knit") else (.90, 1.10)))); y = n("TexNoise"); y.inputs["Scale"].default_value = 11.; y.inputs["Distortion"].default_value = 1.2; L(rest, y.inputs["Vector"]); h = math_("ADD", h, math_("MULTIPLY", y.outputs["Fac"], 2.2))
            if kind == "Knit":                                         # ribs
                z = n("SeparateXYZ"); L(rest, z.inputs[0]); h = math_("ADD", h, math_("MULTIPLY", math_("SINE", math_("MULTIPLY", z.outputs["X"], 700.)), .10))
        elif kind == "Hair":
            col = scale(col, ramp(h, .3, .7, .55, 1.6)); r_ = math_("ADD", r_, math_("MULTIPLY", math_("SUBTRACT", h, .5), .35))
        else:
            y = n("TexNoise"); y.inputs["Scale"].default_value = 22.; L(rest, y.inputs["Vector"]); q = n("Mix", data_type="RGBA", blend_type="MULTIPLY"); L(ramp(y.outputs["Fac"], .35, .75, 0, .55), q.inputs["Factor"]); L(col, q.inputs["A"]); q.inputs["B"].default_value = (.98, .76, .70, 1); col = q.outputs["Result"]
        bp = n("Bump"); bp.inputs["Strength"].default_value = .6; bp.inputs["Distance"].default_value = dist; L(h, bp.inputs["Height"]); L(bp.outputs[0], b.inputs["Normal"])
    L(scale(col, ramp(wet, 0, 1, 1., wdark)), b.inputs["Base Color"]); L(r_, b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = spec
    if sheen:
        b.inputs["Sheen Weight"].default_value = sheen; b.inputs["Sheen Roughness"].default_value = .5
    if kind == "Skin":
        b.inputs["Subsurface Weight"].default_value = .30; b.inputs["Subsurface Radius"].default_value = (1., .35, .18); b.inputs["Subsurface Scale"].default_value = .010
    if kind in ("Metal", "Glass"):
        b.inputs["Metallic"].default_value = 1.
    if kind == "Paint":
        b.inputs["Coat Weight"].default_value = .6; b.inputs["Coat Roughness"].default_value = .06
    if kind == "Umbrella":                                             # thin fabric lets lamps through
        t = n("BsdfTranslucent"); L(col, t.inputs[0]); q = n("MixShader"); q.inputs[0].default_value = .28; o = nt.nodes["Material Output"]; L(b.outputs[0], q.inputs[1]); L(t.outputs[0], q.inputs[2]); L(q.outputs[0], o.inputs[0])
    if kind in GLOW:
        at, c = GLOW[kind]; b.inputs["Emission Color"].default_value = (*c, 1); L(math_("MULTIPLY", n("Attribute", attribute_type="OBJECT", attribute_name=at).outputs["Fac"], {"Bulb": 30., "HeadLamp": 3.}.get(kind, 1.)), b.inputs["Emission Strength"])
    return m


_REST = {}


def _rest(v, lod):
    k = (body.shape_key(v), lod)
    if k not in _REST:
        _REST[k] = body.build(v, lod)
    return _REST[k]


class Crowd:
    """Posed people. Call pose(frame) before rendering each frame; there are no keyframes to store."""

    def __init__(self, actors, collection, camera=None, lod="auto", wet=0., only_visible=True, phone=None, lamps=0., blur=False):
        phone = 3. + 1.8 * lamps if phone is None else phone
        self.col, self.items, self.extra, self.glow, self.blur = collection, [], [], dict(phone=float(phone), lamps=float(lamps)), blur
        for i, a in enumerate(actors):
            if a.get("stall"):
                self._stall(*a["stall"], wet)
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

    def _stall(self, at, heading, seed, wet):
        import bpy
        P = props.stall(seed); me, _ = self._mesh("Life_stall", [(P, None)], {}, dict(FIXED, Paint=[(.05, .12, .10), (.16, .05, .04), (.06, .08, .14)][seed % 3]), {}, seed)
        o = bpy.data.objects.new("Life_stall", me); o.location, o.rotation_euler = at, (0, 0, heading); o["wet"] = float(wet) * .6; o["lamps"] = self.glow["lamps"]; self.col.objects.link(o); self.extra.append(o)

    @staticmethod
    def _mesh(name, parts, fabric, pal, v, seed):
        """One mesh from [(mesh dict, part)] with vertex colours; returns it and the rest vertices."""
        import bpy
        F, mats, idx, cols, off = [], [], [], [], 0
        for P, _ in parts:
            n = len(P["v"]); f = np.asarray(P["f"]); pm = np.asarray(P["mat"]); vc = np.ones((n, 3)) * .4; slot = np.zeros(len(P["mats"]), np.int32)
            for j, mn in enumerate(P["mats"]):
                q = material("Clear" if mn == "Umbrella" and v.get("clear_umbrella") else fabric.get(mn, mn)); mats += [q] if q not in mats else []; slot[j] = mats.index(q); vc[np.unique(f[pm == j])] = pal.get(mn, (.2, .2, .2))
            cols.append(vc * P.get("tint", np.ones((n, 3)))); F.append(f + off); idx.append(slot[pm]); off += n
        F = np.vstack(F).astype(np.int32); rest = np.vstack([P["v"] for P, _ in parts]).astype(np.float32); me = bpy.data.meshes.new(name)
        me.vertices.add(off); me.vertices.foreach_set("co", rest.ravel()); me.loops.add(4 * len(F)); me.loops.foreach_set("vertex_index", F.ravel())
        me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, 4 * len(F), 4, dtype=np.int32))
        for q in mats:
            me.materials.append(q)
        me.polygons.foreach_set("material_index", np.concatenate(idx)); me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
        x = me.color_attributes.new("col", "BYTE_COLOR", "POINT"); x.data.foreach_set("color", np.clip(np.hstack([np.vstack(cols), np.ones((off, 1))]), 0, 1).astype(np.float32).ravel())
        me.attributes.new("rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", (rest + np.float32(seed % 97)).ravel()); me.update(calc_edges=True)
        return me, rest

    def _figure(self, name, a, k, idle, lod, wet):
        import bpy
        v = a["variant"]; M = _rest(v, lod); c = v["colours"]; U = _props(v, a, lod); mute = lambda q, s: [float(x * s + (1 - s) * np.mean(q)) for x in q]
        paint = [(.015, .016, .018), (.05, .09, .12), (.25, .035, .025), (.45, .43, .38), (.035, .07, .05), (.10, .13, .16)][v["seed"] % 6]
        pal = dict(FIXED, Skin=c["skin"], Hair=c["hair"], Bottom=c["bottom"], Shoe=c["shoe"], Sole=v.get("sole", (.03, .03, .03)), Bag=c["bag"], Top=c["top"], Outer=c["outer"], Knit=mute(c["accent"], .75), Umbrella=c["umb"], Paint=paint)
        me, _ = self._mesh(name, [(M, None)] + U, v.get("fabric", {}), pal, v, v["seed"])
        o = bpy.data.objects.new(name, me); o["wet"] = float(wet); o["phone"], o["lamps"] = self.glow["phone"], self.glow["lamps"]; self.col.objects.link(o)
        if self.blur:
            me.attributes.new("velocity", "FLOAT_VECTOR", "POINT")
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
            if self.blur:                       # metres per second; Cycles smears each vertex along it
                h = .5 / fps; o.data.attributes["velocity"].data.foreach_set("vector", ((posed(a, tau + h, q["M"], q["U"]) - posed(a, tau - h, q["M"], q["U"])) * fps).astype(np.float32).ravel())
            o.location = c; o.data.vertices.foreach_set("co", (V - c).astype(np.float32).ravel()); o.data.update()

    def remove(self):
        import bpy
        for q in self.items:
            bpy.data.meshes.remove(q["o"].data)
        for o in self.extra:
            bpy.data.meshes.remove(o.data)
        self.items, self.extra = [], []


def add_actors(actors, collection, camera=None, lod="auto", wet=0., phone=None, lamps=0., blur=False):
    """phone: glow of phone screens (default follows lamps, so they light faces at night); lamps: glow of bicycle, scooter and stall lamps (0 by day, about 12 at night); blur: motion blur of limbs and wheels."""
    return Crowd(actors, collection, camera, lod, wet, phone=phone, lamps=lamps, blur=blur)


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
