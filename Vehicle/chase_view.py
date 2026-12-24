"""Finds which triangles of the finished car a chase camera can see, and which are open to the outside at all, by rendering triangle numbers.

Every pixel of an unfiltered one-sample Cycles picture holds (object number, triangle number). Clear and tinted materials are rendered twice:
as solid surfaces and as nothing, so that what lies behind them counts too."""
import math, os, tempfile, time
import bpy
import numpy as np
from mathutils import Vector

AIM = Vector((0, 1.0, .62))
# azimuth 0 = straight behind; 3 to 5 degrees more than the promised 45 on both sides
CHASE = [(az, z, d) for d, z, azs in ((5.8, .75, (-48, -24, 0, 24, 48)), (7.0, 1.45, (-49, -36, -12, 0, 12, 36, 49)), (8.5, 2.7, (-40, 0, 40))) for az in azs]
ROUND = [(az, z, 9.0) for z in (.10, 1.6, 5.5) for az in range(75, 300, 45)] + [(az, .10, 9.0) for az in (0, 30, 330)]
UNDER = [(az, -3.5, 5.0) for az in (0, 90, 180, 270)]


def _material():
    m = bpy.data.materials.new("CHASE_ID"); m.use_nodes = True
    t = m.node_tree; t.nodes.clear(); N, L = t.nodes.new, t.links.new
    out, em, tr, mx = N("ShaderNodeOutputMaterial"), N("ShaderNodeEmission"), N("ShaderNodeBsdfTransparent"), N("ShaderNodeMixShader")
    c, oi, f, cl, mu = N("ShaderNodeCombineColor"), N("ShaderNodeObjectInfo"), N("ShaderNodeAttribute"), N("ShaderNodeAttribute"), N("ShaderNodeMath")
    f.attribute_name, cl.attribute_name = "chase_id", "chase_clear"
    k = N("ShaderNodeValue"); k.name = "K"; mu.operation = "MULTIPLY"
    L(oi.outputs["Object Index"], c.inputs[0]); L(f.outputs["Fac"], c.inputs[1]); L(c.outputs[0], em.inputs[0])
    L(cl.outputs["Fac"], mu.inputs[0]); L(k.outputs[0], mu.inputs[1]); L(mu.outputs[0], mx.inputs[0])
    L(em.outputs[0], mx.inputs[1]); L(tr.outputs[0], mx.inputs[2]); L(mx.outputs[0], out.inputs[0])
    return m, k


class Views:
    """items: [(object, vertices, triangles, clear flag per triangle)] in the objects' own space."""

    def __init__(self, items, pose):
        self.pose = pose                                     # pose(i): puts wheels and wing in another position for view i
        self.sc = sc = bpy.data.scenes.new("CHASE_VIEW")
        self.mat, self.k = _material(); self.items, self.obs = items, []
        made = {}                                            # objects that share their arrays share one mesh here too
        for i, (o, V, T, clear) in enumerate(items):
            me = made.get(id(T))
            if me:
                v = bpy.data.objects.new("CHASE_V", me); v.pass_index = i + 1; sc.collection.objects.link(v); self.obs.append(v); continue
            me = made[id(T)] = bpy.data.meshes.new("CHASE_V"); me.vertices.add(len(V)); me.loops.add(len(T) * 3); me.polygons.add(len(T))
            me.vertices.foreach_set("co", V.astype(np.float32).ravel()); me.loops.foreach_set("vertex_index", T.astype(np.int32).ravel())
            me.polygons.foreach_set("loop_start", np.arange(0, len(T) * 3, 3, dtype=np.int32)); me.update()
            me.attributes.new("chase_id", "FLOAT", "FACE").data.foreach_set("value", np.arange(1, len(T) + 1, dtype=np.float32))
            me.attributes.new("chase_clear", "FLOAT", "FACE").data.foreach_set("value", clear.astype(np.float32))
            me.materials.append(self.mat)
            v = bpy.data.objects.new("CHASE_V", me); v.pass_index = i + 1; sc.collection.objects.link(v); self.obs.append(v)
        cam = bpy.data.objects.new("CHASE_C", bpy.data.cameras.new("CHASE_C")); sc.collection.objects.link(cam); sc.camera = cam; self.cam = cam
        cam.data.clip_start = .01
        r = sc.render; r.engine = "CYCLES"; r.use_persistent_data = True; sc.cycles.debug_bvh_type = "DYNAMIC_BVH"; r.use_motion_blur = r.use_compositing = r.use_sequencer = False
        c = sc.cycles; c.samples = 1; c.use_adaptive_sampling = c.use_denoising = False; c.pixel_filter_type = "BOX"; r.filter_size = .01
        c.max_bounces, c.transparent_max_bounces = 0, 128; c.sample_clamp_direct = c.sample_clamp_indirect = 0
        s = r.image_settings; s.file_format = "OPEN_EXR"; s.color_mode, s.color_depth, s.exr_codec = "RGB", "32", "ZIP"
        self.tmp = tempfile.mkdtemp(prefix="p992_chase_")

    def shoot(self, az, z, dist, solid, i, width):
        self.sc.render.resolution_x, self.sc.render.resolution_y = width, width * 35 // 64
        self.pose(i)
        for v, (o, *_) in zip(self.obs, self.items):
            v.matrix_world = o.matrix_world
        a = math.radians(az); at = Vector((AIM.x + dist * math.sin(a), AIM.y - dist * math.cos(a), z))
        self.cam.location, self.cam.rotation_euler = at, (AIM - at).to_track_quat("-Z", "Y").to_euler()
        self.cam.data.angle = 2 * math.atan((1.15 + 1.35 * abs(math.sin(a))) / (dist - 1.0))
        self.k.outputs[0].default_value = 0.0 if solid else 1.0
        p = os.path.join(self.tmp, "v.exr"); self.sc.render.filepath = p
        t = time.time()
        bpy.ops.render.render(write_still=True, scene=self.sc.name)
        print("CHASE_VIEW", az, z, "solid" if solid else "clear", round(time.time() - t, 1), "s", flush=True)
        im = bpy.data.images.load(p); im.colorspace_settings.name = "Non-Color"
        x = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(x); bpy.data.images.remove(im); os.remove(p)
        x = np.rint(x.reshape(-1, 4)[:, :2]).astype(np.int64); x = x[x[:, 0] > 0]
        return np.unique(x[:, 0] << 32 | x[:, 1])

    def collect(self, views, solid, width):
        """[boolean per triangle] for each item: seen from any of the views."""
        ids = np.unique(np.concatenate([self.shoot(*v, s, i, width) for s in solid for i, v in enumerate(views[::2 if s else 1])]))
        ob, tri = (ids >> 32) - 1, (ids & 0xffffffff) - 1; out = []
        for i, (_, _, T, _) in enumerate(self.items):
            h = np.zeros(len(T), bool); q = tri[ob == i]; h[q[(q >= 0) & (q < len(T))]] = True; out.append(h)
        return out

    def close(self):
        ms = {v.data for v in self.obs}
        for v in self.obs:
            bpy.data.objects.remove(v)
        for me in ms:
            bpy.data.meshes.remove(me)
        bpy.data.objects.remove(self.cam); bpy.data.scenes.remove(self.sc); bpy.data.materials.remove(self.mat); os.rmdir(self.tmp)
