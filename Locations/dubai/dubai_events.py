"""Rare events of the Dubai lap (render_events.json). Imported only when an event is being rendered; the base loop never opens this file.

convoy     patch   a hypercar, a wedge and a 1960s racer overtake in the free second lane and vanish over the crest of the ramp. Nothing else changes.
fireworks  patch   a show behind the tallest tower, New Year only. The sky here is still bright: colours are thin, as in real dusk shows.
dust-spin  branch  a wedge supercar overtakes, cuts in on blown sand, spins and stops against the median. The Porsche keeps its lane 6.8 m away and brakes.

Kept free for later events (loop frames): sky right of the tallest tower 600-860 (jet-wing flyer); right pavement and plaza at q 1090-1180, frames 1380-1500
(fountain show); lamp posts on the median from frame 830 on (falcon); the whole horizon while the road runs straight, 780-1700 (sandstorm wall).
"""
import json, math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SPIN = dict(axis=-3.2, t0=4.5, ahead=22.)          # event's x = 0 in lane offset u; clip second of the event's t = 0; racer's lead over the Porsche then


def table():
    with open(os.path.join(HERE, "render_events.json")) as f:
        return {e["id"]: e for e in json.load(f)}


def linear(o):
    for c in o.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
        for k in c.keyframe_points:
            k.interpolation = "LINEAR"


class Convoy:
    """Overtakes in the second lane, which is empty from the Porsche to 190 m ahead during these frames, and drops out of sight over the crest of the ramp."""
    CARS = (("hyper", "white", 5), ("wedge", "orange", 8), ("classic", "navy", 11)); SPACING, FIRST, LAST = 23., -14., 178.     # m; root of the leader against the Porsche's at both ends

    def __init__(self, s, e, col):
        import supercars
        self.s, self.e, self.rows = s, e, []
        for i, (k, c, seed) in enumerate(self.CARS):
            self.rows.append(supercars.build(k, colour=c, finish=(0., .35), lamps="day", lod=0, seed=seed, name=f"DXB_Convoy{i}", collection=col))

    def lead(self, f, i):
        k = (f - self.e["f0"]) / (self.e["f1"] - self.e["f0"]); k = .8 * k + .2 * float(self.s.L.smooth(k))
        return self.FIRST + (self.LAST - self.FIRST) * k - self.SPACING * i + .8 * math.sin(f / 47 + 2 * i)

    def pose(self, f):
        s, L, e = self.s, self.s.L, self.e; on = e["f0"] <= f < e["f1"]
        for i, (root, pose) in enumerate(self.rows):
            for o in root.children_recursive:
                o.hide_render = not on
            root.animation_data_clear()
            if not on:
                continue
            for d in (-1, 0, 1):
                q = s.ego_q(f + d) + self.lead(f + d, i); p, h, pt = s._pose(q, -L.LANE + .22 * math.sin(f / 61 + 1.7 * i), 0.)
                root.location, root.rotation_euler = p, (pt, 0, h); root.keyframe_insert("location", frame=f + 1 + d); root.keyframe_insert("rotation_euler", frame=f + 1 + d)
                pose(distance=q, frame=f + 1 + d)
            pose(head=1., tail=.8, drl=1.); linear(root)

    def movers(self):
        return [r for r, _ in self.rows]


class Show:
    """Thirteen seconds of shells around the tallest tower, all burst and burnt out inside the clip."""

    def __init__(self, s, e, col):
        import celebrations as C
        L = s.L; mid = L.at(L.START + (s.ego_q((e["f0"] + e["f1"]) / 2) - L.START), 0.); rng = np.random.default_rng(31); n = e["f1"] - e["f0"]; T = n / 30; shells = []
        kinds = ("peony", "willow", "palm", "peony", "ring", "crossette"); cols = ([1, .72, .32], [1, .22, .12], [.35, 1, .5], [.85, .9, 1], [1, .86, .62])
        look = dict(seed=7, observer=(float(mid[0]), float(mid[1]), 0.), north_deg=L.NORTH)
        for i, t in enumerate(np.linspace(1.5, T - 3.9, 17)):
            x, y = -318 + rng.uniform(-330, 420), 2500 + rng.uniform(-150, 250)
            q = dict(t=float(t), az=math.radians(L.NORTH) + math.atan2(x, y), dist_m=math.hypot(x, y), height_m=float(rng.uniform(230, 520)), radius_m=float(rng.uniform(95, 165)),
                     color=cols[i % 5], kind=kinds[i % 6], life_s=float(rng.uniform(1.8, 2.5)), boom_delay=7.5, show="new-year", placement="inland")
            x = C.Fireworks([q], **look).shells[0]; q["t"] = max(q["t"], x.rise + .3 + .12 * i)       # nothing is in the air when the clip starts
            if q["t"] + (x.end - x.t) < T - .3:                                                       # or when it ends
                shells.append(q)
        assert len(shells) >= 8, len(shells); print("fireworks: shells", len(shells))
        show = C.Fireworks(shells, **look)
        self.show = C.FireworksScene(show, s.bpy.context.scene, s.cam, cloud=None, level=0., brightness=2.6, smoke=False, t0=e["f0"] / 30)

    def pose(self, f):
        self.show.pose(f + 1)

    def movers(self):
        return []


class DustSpin:
    """World/incidents spin_dust with the library's wedge supercar and its own damage. Clip frames count from the branch exit."""

    def __init__(self, s, e, col):
        import incidents, supercars
        L, S = s.L, s.S["ego"]; self.s, self.ev, k = s, incidents.plan("spin_dust", side=-1), SPIN; self.ev.cars["car"]["damage"] = False; self.t0 = k["t0"]
        self.q0 = self.origin(s, e); w = S.point(self.q0 % L.LAP, k["axis"]) + L.STEP * math.floor(self.q0 / L.LAP); self.at, self.h = w, float(L.yaw(self.q0))
        z = lambda y, u: float(L.z_at(self.q0 + y)) - .02 * abs(u); g = lambda x, y: z(y, k["axis"] + x) - z(0., k["axis"])
        self.root, self.car = supercars.build("wedge", colour="yellow", finish=(0., .55), lamps="day", lod=0, seed=5, name="DXB_Racer", collection=col)
        self.inc = incidents.build(self.ev, at=tuple(w), heading=self.h, cars={"car": self.root}, collection=col, ground=g, furniture=False, t0=self.t0, on_lamps=supercars.on_lamps)
        self.spin = supercars.SpinOut(self.root, self.ev, place=False, t0=self.t0)
        self.ground = g

    @staticmethod
    def origin(s, e):
        """Station of the event's y = 0: the racer is at y = -62 and `ahead` metres in front of the Porsche's place in the loop at t = 0."""
        return s.ego_q(e["exitFrame"] + SPIN["t0"] * 30) + SPIN["ahead"] + 62.

    def lead_in(self, t):
        """Before t = 0: comes past in the second lane, faster, and cuts in front of nobody onto the sand. Event frame."""
        u = float(self.s.L.smooth((t + 2.4) / 2.4)); x = (-3.65 - SPIN["axis"]) * (1 - u) - 3.5 * u
        return x, -62. + 25. * t - 1.0 * t * t

    def pose(self, f):
        t = f / 30 - self.t0; self.inc.pose(f + 1); self.spin.pose(f + 1)
        if t < .02:
            o = self.root; o.animation_data_clear()
            for d in (-1, 0, 1):
                a = min(t + d / 30, 0.); (x, y), (x1, y1) = self.lead_in(a), self.lead_in(a - .05)
                o.location = (x, y, self.ground(x, y)); o.rotation_euler = (0, 0, math.atan2(-(x - x1), y - y1)); o.keyframe_insert("location", frame=f + 1 + d); o.keyframe_insert("rotation_euler", frame=f + 1 + d)
                self.car(distance=500. + y, frame=f + 1 + d)
            linear(o)

    def movers(self):
        return [self.root]


KINDS = dict(convoy=Convoy, fireworks=Show, **{"dust-spin": DustSpin})


def add(s, ids, quality):
    import bpy, sky_blender
    T = table(); col = bpy.data.collections.new("DXB_Events"); bpy.context.scene.collection.children.link(col); old = set(bpy.data.materials); out = []
    for i in ids:
        out.append(KINDS[i](s, T[i], col))
        if i != "fireworks":
            sky_blender.apply_haze([m for m in bpy.data.materials if m not in old and m.node_tree and not any(n.type == "PRINCIPLED_VOLUME" for n in m.node_tree.nodes)])
    for m in bpy.data.materials:
        if m not in old:
            m.cycles.emission_sampling = "NONE"
    return out
