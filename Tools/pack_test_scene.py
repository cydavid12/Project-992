"""A deliberately plain place for testing the pipeline: road ribbon, posts, seven-spoke wheels, one moving box. Never shipped.
Follows Tools/SCENE_API.md; pack_selftest.py copies it to a temporary Locations/nocturne/scene.py."""
import json, math, os

SCENE = {"api": 1, "weather": ["clear"], "light": ["night"], "track": "track_spec.json", "samples": 8, "threshold": 0.05,
         "events": "test_events.json"}


def box(bpy, name, size, at, parent=None, mat=None, coll=None):
    x, y, z = (v / 2 for v in size)
    me = bpy.data.meshes.new(name)
    me.from_pydata([(a * x, b * y, c * z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)], [],
                   [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    o = bpy.data.objects.new(name, me)
    o.location, o.parent = at, parent
    if mat:
        me.materials.append(mat)
    (coll or bpy.context.scene.collection).objects.link(o)
    return o


def build(clip, track_dir, quality, events=()):
    import bpy
    import numpy as np
    import apply
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene

    def mat(name, rgb, scale=None, rough=.5):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        t = m.node_tree
        b = t.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (*rgb, 1), rough
        if scale:
            n, g, r = t.nodes.new("ShaderNodeTexNoise"), t.nodes.new("ShaderNodeNewGeometry"), t.nodes.new("ShaderNodeValToRGB")
            n.inputs["Scale"].default_value = scale
            r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = .4, .6
            r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = (*(v * .3 for v in rgb), 1), (*rgb, 1)
            t.links.new(g.outputs["Position"], n.inputs["Vector"])
            t.links.new(n.outputs["Fac"], r.inputs["Fac"])
            t.links.new(r.outputs["Color"], b.inputs["Base Color"])
        return m

    road, post, paint, dark = mat("road", (.2, .2, .2), 3), mat("post", (.7, .5, .3), 6), mat("paint", (.5, .6, .7), rough=.25), mat("dark", (.05, .05, .05))
    with open(os.path.join(track_dir, "track.json")) as f:
        meta = json.load(f)
    route = "line" in meta                                # a place with chapters: the road comes from the whole route, not from a loop
    for name in {"loop", clip if clip in ("departure", "arrival") else "loop"}:
        if route and name == "loop":
            q = np.array(meta["line"])
            d = dict(zip(meta["line_fields"], q.T))
        else:
            d = np.load(os.path.join(track_dir, name + ".npz"))
        step = 20 if name == "loop" and not route else 1 if route and name == "loop" else 10
        x, y, z, a = (d[k][::step] for k in ("x", "y", "z", "yaw"))
        side = np.column_stack([np.cos(a), np.sin(a), 0 * a])
        mid = np.column_stack([x, y, z - (0 if name == "loop" else .01)])
        v = np.concatenate([mid - 14 * side, mid + 14 * side])
        n = len(mid)
        me = bpy.data.meshes.new("road_" + name)
        me.from_pydata(v.tolist(), [], [(i, i + n, i + n + 1, i + 1) for i in range(n - 1)])
        me.materials.append(road)
        sc.collection.objects.link(bpy.data.objects.new("road_" + name, me))
        for i in range(0, n - 3, 3) if not route or name == "loop" else ():
            for s in (-5.5, 6.5):
                box(bpy, f"post_{name}_{i}_{s}", (.3, .3, 2.5 + i % 4), (*(mid[i] + s * side[i] + [0, 0, 1.2]),), mat=post)
    col = bpy.data.collections.new("P992")
    sc.collection.children.link(col)
    body = bpy.data.objects.new("P992_Body", None)
    col.objects.link(body)
    box(bpy, "P992_Test_Shell", (1.7, 4.3, .7), (0, 1.2, .75), body, paint, col)
    box(bpy, "P992_Test_Roof", (1.3, 1.8, .4), (0, 1.0, 1.2), body, dark, col)
    for w, at in dict(FL=(-.95, 2.457, .342), FR=(.95, 2.457, .342), RL=(-.95, 0, .359), RR=(.95, 0, .359)).items():
        hub, spin = bpy.data.objects.new("P992_Hub_" + w, None), bpy.data.objects.new("P992_Spin_" + w, None)
        for o in (hub, spin):
            col.objects.link(o)
        hub.parent, hub.location, spin.parent = body, at, hub
        for k in range(7):
            t = k * 2 * math.pi / 7
            s = box(bpy, f"P992_Test_Spoke_{w}{k}", (.2, .07, .33), (0, -.17 * math.sin(t), .17 * math.cos(t)), spin, post, col)
            s.rotation_euler.x = t
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.angle, sun.rotation_euler = 3, .1, (.7, .3, 0)
    sc.collection.objects.link(sun)
    sc.world = bpy.data.worlds.new("sky")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs["Color"].default_value = (.25, .35, .5, 1)
    apply.apply(track_dir, clip, frame0=1, lamps=False)
    show = None
    if events and clip == "loop":                         # patch events exist only when they are switched on
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_events.json")) as f:
            show = next(e for e in json.load(f) if e["id"] == events[0])
        show = dict(show, ob=box(bpy, "TestEvent", (2.5, 2.5, 3), (0, 0, 0), None, paint))
    return Scene(bpy, np, track_dir, clip, box(bpy, "TestLead", (1.8, 4, 1.4), (0, 0, 0), None, paint), show)


class Scene:
    def __init__(self, bpy, np, track_dir, clip, lead, show):
        self.bpy, self.np, self.lead, self.show = bpy, np, lead, show
        self.d, self.clip = dict(np.load(os.path.join(track_dir, clip + ".npz"))), clip
        with open(os.path.join(track_dir, "track.json")) as f:
            self.leave = json.load(f)["clips"][clip].get("exitFrame", 0)
        self.route = meta if "line" in (meta := json.load(open(os.path.join(track_dir, "track.json")))) else None
        if self.route:
            self.line = np.array(self.route["line"]).T
            c = self.route["clips"]
            join = c[clip].get("joins", "").split(" frame ")
            self.zero = c[clip]["route_frame"] if "route_frame" in c[clip] else c[join[0]]["route_frame"] + (int(join[1]) - 360 if clip == "arrival" else c[join[0]]["frames"])
        else:
            self.loop = dict(np.load(os.path.join(track_dir, "loop.npz")))

    def frame(self, f):
        """A box 9 m ahead that is only there in the loop and in the last part of the arrival."""
        self.bpy.context.scene.frame_set(f + 1)
        if self.route:                                    # the same box ahead of the car, placed by the time since the start of the route
            s = float(self.np.interp((self.zero + f) / 15, self.np.arange(self.line.shape[1]), self.line[0])) + 14
            x, y, z, a = (float(self.np.interp(s, self.line[0], self.line[k])) for k in (1, 2, 3, 4))
            self.lead.location, self.lead.rotation_euler = (x - 3.2 * math.cos(a), y - 3.2 * math.sin(a), z + .8), (0, 0, a)
            return
        t = {"loop": f, "arrival": f + 360, "departure": f}.get(self.clip, self.leave + f) % 1800
        x, y, z, a = (float(self.np.interp((t + 15) % 1800, self.loop["frame"], self.loop[k])) for k in ("x", "y", "z", "yaw"))
        self.lead.location, self.lead.rotation_euler = (x - 3.2 * math.cos(a), y - 3.2 * math.sin(a), z + .8), (0, 0, a)
        if self.show:
            n, on = (f - self.show["f0"]) % 1800, self.show["note"] == "early"
            x, y, z, a = (float(self.np.interp((self.show["f0"] + 75) % 1800, self.loop["frame"], self.loop[k])) for k in ("x", "y", "z", "yaw"))
            ob, side = self.show["ob"], .05 * n - 6.5      # on the right ahead, creeping inwards
            ob.location, ob.rotation_euler = (x - side * math.cos(a), y - side * math.sin(a), z + 1.5), (0, 0, a)
            ob.hide_render = not (on or 5 <= n < self.show["f1"] - self.show["f0"] - 5)

    def sun(self, f):
        """High on the left ahead of the camera at the start; the road turns it out of the picture and back."""
        a = .3 if self.route else float(self.loop["cam_yaw"][0]) + .3
        return -math.sin(a), math.cos(a), .12

    def movers(self):
        return [self.lead] + ([self.show["ob"]] if self.show else [])
