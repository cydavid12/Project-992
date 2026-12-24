"""Swiss Alps for the render pipeline (Tools/SCENE_API.md): a morning lap on a cleared pass road above a reservoir."""
import json, math, os, sys
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
for _p in (HERE, *(os.path.join(ROOT, d) for d in ("World", "Motion", "Vehicle", "Effects"))):
    if _p not in sys.path: sys.path.append(_p)

SCENE = {"api": 1, "weather": ["sun_snowbanks"], "light": ["day"], "interpolate": True,
         "movers_note": "cable cabins, one car and one coach; the world itself stands still"}
OFFSET = {"loop": 0, "departure": 0, "arrival": 360}      # loop frame shown at clip frame 0
LENGTH = {"loop": 1800, "departure": 360, "arrival": 360}
DAY = .75                                                  # stops above the sky library's snow exposure
_S = {}


def prepare(track_dir):
    import place as P, track
    os.makedirs(track_dir, exist_ok=True); clips, meta = track.build(P.spec(P.surface()), HERE); track.export(clips, meta, track_dir)


def build(clip, track_dir, quality, parts=("banks", "forest", "cable", "traffic", "lake", "car")):
    import place as P, dress as D, leads, looks, road_build, water as W, vegetation as veg, sky, sky_blender, terrain_mat
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; off, n = OFFSET[clip], LENGTH[clip]; D._yaw.clear(); _S.clear()
    sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"
    surf = P.surface(); L = surf.length; col = bpy.data.collections.new("P992_Alps"); sc.collection.children.link(col)
    d = np.load(os.path.join(track_dir, clip + ".npz")); cam_path = np.stack([d["cam_x"], d["cam_y"], d["cam_z"]], 1)[::20]
    lead = info = None
    if clip != "loop": lead, info = leads.lead(surf, track_dir, clip)
    # --- land
    import terrain as T
    g = P.land(surf, quality, extra=lead); hs = D.hamlet_sites(g)
    for x, y, z in hs: g.pad(x, y, z, 9, 14)
    g.build(col, "P992_AlpsLand", quality=quality, extent=(-5400, -4800, 4900, 5300) if quality == "draft" else None)
    if "lake" in parts:
        lk = W.lake(g, P.LAKE_Z, (-500, 100), radius=2700, wind=3, kind="glacial", quality=quality); _S["lake"] = (lk, lk.build(col, "P992_AlpsLake"))
    # --- road
    rm = road_build.rm; plain = rm.chunks; edges = leads.chunk_edges(surf, [info["cut"]] if lead else [])
    rm.chunks = lambda sf, *a, **k: edges if sf is surf else plain(sf, *a, **k)
    try: obs = road_build.build_road(surf, quality, (0, L), collection=col)
    finally: rm.chunks = plain
    if clip == "departure": _drop(obs, surf, info["cut"] - .5, P.EXIT + 30)
    if clip == "arrival": _drop(obs, surf, P.MOUTH + 12, info["cut"] - .5)
    if lead:
        road_build.build_road(lead, quality, None, collection=col)
        e = lead.frame(lead.length if clip == "departure" else 0.0); t = np.asarray(e["tangent"]) * (1 if clip == "departure" else -1); r = np.asarray(e["right"]); c = np.asarray(e["pos"]) + .3 * t
        me = bpy.data.meshes.new("P992_AlpsVoid"); me.from_pydata([(c + r * a + np.array([0, 0, h])).tolist() for a, h in ((-13, -3), (13, -3), (13, 13), (-13, 13))], [], [(0, 1, 2, 3)])
        me.materials.append(D._mat("P992_AlpsVoid", (0, 0, 0), 1.0, Specular_IOR_Level=0.0)); col.objects.link(bpy.data.objects.new("P992_AlpsVoid", me))
    road_build.set_state(wet=.25, snow=.30)
    snow = D.snow_material()
    if "banks" in parts:
        s0 = info["cut"] if clip == "arrival" else None; D.banks(surf, g, col, snow, quality, s0=s0, ends=(clip != "arrival", 1))
        if clip == "arrival":
            a, b = info["mouth"]; D.banks(lead, g, col, snow, quality, s0=b + 4, s1=lead.length - .02, name="P992_AlpsLeadBank", shift=info["cut"] - lead.length, lap=L, ends=(1, 0))
    # --- life
    movers = []
    wind = veg.Wind(speed=3.0, heading=1.9, t0=off / 30, loop=60)
    if "forest" in parts: D.forest(surf, g, quality, wind, cam_path, col, keep=[(x, y, 13) for x, y, _ in hs] + ([(*lead.point(s, 0)[:2], 12) for s in np.arange(0, lead.length, 8)] if lead else []))
    if "hamlet" in parts and hs: D.hamlet(g, col, hs)
    if "cable" in parts: movers += D.cable_car(g, col, n, off / 30)
    if "traffic" in parts: movers += D.traffic(surf, col, n, off / 30, hide=[(info["cut"] if clip == "departure" else 60, P.EXIT + 30 if clip == "departure" else info["cut"] + 10)] if lead else None)
    # --- car, camera, sky
    if "car" in parts:
        import common
        _, _, err = common.build_car(quality); assert not err, err
        bpy.context.view_layer.update(); D.car_snow(bpy.data.objects["P992_Body"])
        import apply
        cam = apply.apply(track_dir, clip, frame0=1, running=.35)["camera"]
    else:
        cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.angle = math.radians(55)
    mouths = [(surf, surf.seg.tunnels[0], P.MOUTH, -1), (surf, surf.seg.tunnels[0], P.EXIT, 1)]
    if clip == "departure": mouths = [(lead, lead.seg.tunnels[0], info["mouth"][0], -1)]
    if clip == "arrival": mouths = [mouths[0], (lead, lead.seg.tunnels[0], info["mouth"][1], 1)]
    for i, (sf, t, s, dr) in enumerate(mouths): D.portal_surround(sf, t, s, dr, col, snow, f"P992_AlpsPortal{i}")
    looks.apply([tuple(float(v) for v in sf.point(float(s), 0.0)) for sf, t, s, dr in mouths])
    st = sky.sky_state("swiss-alps", P.WHEN, P.WEATHER, seed=P.SEED, north_deg=0.0); st["fog"]["density_per_m"] *= 2.2     # thin valley haze for depth
    sky_blender.apply(sc, st, frames=1800, frame0=1 - off, width=8192 if quality == "final" else 4096, camera=cam); sky_blender.apply_haze([m for m in bpy.data.materials if not _car_material(m)])
    sc.cycles.max_bounces, sc.cycles.diffuse_bounces, sc.cycles.glossy_bounces, sc.cycles.transmission_bounces, sc.cycles.transparent_max_bounces = 8, 3, 3, 6, 12
    sc.cycles.sample_clamp_indirect = 6; sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False
    s_ego = d["s"][np.argsort(d["frame"])]; f_ego = np.sort(d["frame"]); mouth = json.load(open(os.path.join(track_dir, "track.json")))["mouth_from_join"]

    def exposure(f):
        """The camera opens up in the tunnel. Both leads reach the shared dark middle at the plain daylight setting."""
        s = float(np.interp(f, f_ego, s_ego)) - float(np.interp(0, f_ego, s_ego)) - 5
        if clip == "loop": return 1.7 * float(P.smooth(P.MOUTH - 12, P.MOUTH + 45, s) * P.smooth(P.EXIT + 22, P.EXIT - 28, s))
        if clip == "departure": return 1.7 * float(P.smooth(P.MOUTH - 12, P.MOUTH + 45, s) * P.smooth(360, 290, f))
        back = mouth["arrival"] - (float(np.interp(360, f_ego, s_ego)) - float(np.interp(f, f_ego, s_ego)) + 5); return 1.7 * float(P.smooth(0, 70, f) * P.smooth(22, -28, back))

    def frame(f):
        sc.frame_set(int(f) + 1)
        if "lake" in _S: _S["lake"][0].update(_S["lake"][1], ((off + f) / 30) % 60)
        sc.view_settings.exposure = DAY + exposure(f)

    class Scene:                                                          # the pipeline asks for attributes on the returned object
        pass
    r = Scene(); r.frame, r.movers, r.scene = frame, (lambda: movers), sc; frame(0); return r


def _car_material(m):
    return any(o.name.startswith("P992_") and not o.name.startswith("P992_Alps") and any(q.material == m for q in o.material_slots) for o in bpy.data.objects if o.type == "MESH") or m.name.startswith(("P992_Lamp_", "P992_AlpsPacked"))


def _drop(obs, surf, a, b):
    """Removes loop road pieces between two stations, where a lead takes their place."""
    for o in list(obs.values()):
        from mathutils import Vector
        c = np.mean([o.matrix_world @ Vector(q) for q in o.bound_box], axis=0)
        s = float(surf.project(np.array([c[0]]), np.array([c[1]]))[0][0]) % surf.length
        if a < s < b: bpy.data.objects.remove(o)
