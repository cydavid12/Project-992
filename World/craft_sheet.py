"""Preview scenes for the craft library. Tools/bl light World/craft_sheet.py -- <shot> [night] [t=5] [w=800] [s=24] [out=dir]"""
import json, math, os, resource, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Vector
import craft_core as K

A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OPT = dict(a.split("=", 1) for a in A if "=" in a); ARG = [a for a in A if "=" not in a]
SHOTS = {}


def shot(f):
    SHOTS[f.__name__] = f; return f


def scene(night, wide=800, samples=24, elev=24, az=215):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.engine = "CYCLES"; c = sc.cycles; c.samples = samples; c.use_denoising = True; c.max_bounces = 8; c.transparent_max_bounces = 24; c.volume_bounces = 2; c.sample_clamp_indirect = 6; sc.render.threads_mode = "FIXED"; sc.render.threads = int(OPT.get("threads", 1))
    sc.render.resolution_x, sc.render.resolution_y = wide, wide * 9 // 16; sc.view_settings.view_transform = "AgX"; w = bpy.data.worlds.new("w"); sc.world = w; nt = w.node_tree; s = nt.nodes.new("ShaderNodeTexSky"); s.sky_type = "MULTIPLE_SCATTERING"; s.sun_disc = False; s.sun_elevation = math.radians(elev if not night else 2); s.sun_rotation = math.radians(az)
    bg = nt.nodes["Background"]; None if night else nt.links.new(s.outputs[0], bg.inputs[0]); bg.inputs[0].default_value = (.35, .5, 1, 1); bg.inputs[1].default_value = .02 if night else .12
    if not night:
        L = bpy.data.lights.new("sun", "SUN"); L.energy = 3.6; L.angle = .009; L.color = (1, .93, .82); o = bpy.data.objects.new("sun", L); sc.collection.objects.link(o); a, e = math.radians(az), math.radians(elev); o.rotation_euler = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e))).to_track_quat("Z", "Y").to_euler()
    return sc


def camera(sc, pos, aim, fov):
    d = bpy.data.cameras.new("c"); d.angle = math.radians(fov); d.clip_end = 60000; o = bpy.data.objects.new("c", d); sc.collection.objects.link(o); o.location = pos; o.rotation_euler = (Vector(aim) - Vector(pos)).to_track_quat("-Z", "Y").to_euler(); sc.camera = o; return o


def ground(sc, size=3000, z=0, m=None):
    S = K.Shape(); S.box((-size, -size, z - 1), (size, size, z), m or K.paint((.13, .14, .085), .95, .8, 0), 0); return S.obj("ground", sc.collection)


def main():
    name = ARG[0]; night = "night" in ARG; t0 = time.time(); t = float(OPT.get("t", 5)); sc = scene(night, int(OPT.get("w", 800)), int(OPT.get("s", 24)), float(OPT.get("elev", 24)), float(OPT.get("az", 95))); things = SHOTS[name](sc, t, 1. if night else 0.); tb = time.time() - t0
    for c in things:
        c.pose(t)
    if "back" in ARG:                                                   # red = faces that point the wrong way
        m = bpy.data.materials.new("back"); m.use_nodes = True; n = m.node_tree; g = n.nodes.new("ShaderNodeNewGeometry"); e = n.nodes.new("ShaderNodeEmission"); r = n.nodes.new("ShaderNodeMix"); r.data_type = "RGBA"; r.inputs[6].default_value = (.2, .2, .2, 1); r.inputs[7].default_value = (1, 0, 0, 1); n.links.new(g.outputs["Backfacing"], r.inputs[0]); n.links.new(r.outputs[2], e.inputs[0]); n.links.new(e.outputs[0], n.nodes["Material Output"].inputs[0]); sc.view_layers[0].material_override = m; sc.cycles.samples = 4; sc.cycles.use_denoising = False
    out = OPT.get("out", os.path.join(K.CACHE, "sheet")); os.makedirs(out, exist_ok=True); f = os.path.join(out, f"{name}{'_night' if night else ''}{'_back' if 'back' in ARG else ''}{OPT.get('tag', '')}.png"); sc.render.filepath = f; t1 = time.time(); bpy.ops.render.render(write_still=True)
    tris = sum(len(p.vertices) - 2 for m in bpy.data.meshes if "Craft" in m.name for p in m.polygons); mb = sum(len(m.vertices) * 24 + len(m.loops) * 20 + len(m.polygons) * 12 for m in bpy.data.meshes if "Craft" in m.name) / 1e6
    print("SHOT", json.dumps(dict(shot=name, night=night, build_s=round(tb, 1), render_s=round(time.time() - t1, 1), tris=tris, craft_mesh_mb=round(mb, 1), peak_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024, file=f)))


# ------------------------------------------------------------------ rail
def _rail(make, cam, aim, fov, start, **way):
    def f(sc, t, lv):
        import craft_rail as R
        P = K.Path([(0, -400, 0), (0, 0, 0), (0, 300, 0)]); ground(sc, z=-.005 if way.get('groove') else -.66); R.track(sc.collection, P, 200, 620, **way); c = make(R, sc.collection, P, start).set_lights(lv); camera(sc, cam, aim, fov); return [c]
    return f


SHOTS["commuter"] = _rail(lambda R, c, P, s: R.commuter(c, P, 17, s), (30, 34, 3), (0, 6, 2), 44, 335, wires=True)
SHOTS["freight"] = _rail(lambda R, c, P, s: R.freight(c, P, 14, s, seed=2), (32, 36, 4), (0, 2, 2), 48, 350)
SHOTS["steam"] = _rail(lambda R, c, P, s: R.steam(c, P, 9, s), (22, 26, 3), (0, 4, 2.6), 46, 368, gauge=1.0)
SHOTS["tram"] = _rail(lambda R, c, P, s: R.tram(c, P, 7, s), (15, 17, 2.4), (0, 0, 2), 36, 370, groove=True, ballast=False)
SHOTS["tram_ghost"] = _rail(lambda R, c, P, s: R.tram(c, P, 7, s, ghost=True), (15, 17, 2.4), (0, 0, 2), 36, 370, groove=True, ballast=False)


@shot
def metro(sc, t, lv):
    import craft_rail as R
    P = K.Path([(0, -400, 9), (0, 0, 9), (10, 150, 9), (60, 400, 9)]); ground(sc); R.viaduct(sc.collection, P, 250, 640); R.track(sc.collection, P, 250, 640, slab=True); c = R.metro(sc.collection, P, 16, 340).set_lights(lv); camera(sc, (34, 40, 6), (0, 4, 9), 46); return [c]


@shot
def steam_viaduct(sc, t, lv):
    import craft_rail as R
    P = K.Path([(-160, -200, 26), (0, 0, 26), (30, 160, 27), (0, 330, 28)]); ground(sc); R.viaduct(sc.collection, P, 120, 560, kind="stone"); R.track(sc.collection, P, 120, 560, gauge=1.0); c = R.steam(sc.collection, P, 9, 255, wind=(3, 1, 0)).set_lights(lv); camera(sc, (170, 60, 20), (0, 20, 24), 40); return [c]


for m in ("craft_sheet_water", "craft_sheet_air"):
    try:
        SHOTS.update(__import__(m).shots(sys.modules[__name__]))
    except ModuleNotFoundError as e:
        if m not in str(e):
            raise
if __name__ == "__main__":
    main()
