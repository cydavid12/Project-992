"""Swiss Alps for the render pipeline (Tools/SCENE_API.md): a morning lap on a cleared pass road above a reservoir."""
import json, math, os, sys
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
for _p in (HERE, *(os.path.join(ROOT, d) for d in ("World", "Motion", "Vehicle", "Effects"))):
    if _p not in sys.path: sys.path.append(_p)

SCENE = {"api": 1, "weather": ["sun_snowbanks"], "light": ["day"], "interpolate": True,
         "movers_note": "cable cabins, one car and one coach; the world itself stands still",
         # Patch events: re-render only `rect` (x0, y0, x1, y1 as fractions of the frame, y down) of loop frames `frames` with
         # build(clip, track_dir, quality, events=(id,)). The gondola is part of the base loop and is listed for the catalogue only.
         "events": [{"id": "gondola", "form": "base", "rarity": "common", "frames": [0, 1799], "rect": [0.0, 0.0, 1.0, 0.6]},
                    {"id": "wingsuit", "form": "patch", "rarity": "rare", "frames": [780, 1229], "rect": [0.0, 0.0, 1.0, 0.5], "source": "World/heroes wingsuit"}]}
OFFSET = {"loop": 0, "departure": 0, "arrival": 360}      # loop frame shown at clip frame 0
LENGTH = {"loop": 1800, "departure": 360, "arrival": 360}
DAY = .75                                                  # stops above the sky library's snow exposure
TUNNEL = .3                                                # exposure the themed tunnel lamps were set for
_S = {}


def prepare(track_dir):
    import place as P, track
    os.makedirs(track_dir, exist_ok=True); clips, meta = track.build(P.spec(P.surface()), HERE); track.export(clips, meta, track_dir)


def build(clip, track_dir, quality, parts=("banks", "forest", "cable", "traffic", "lake", "car"), events=()):
    import place as P, dress as D, leads, looks, road_build, tunnel_build, water as W, vegetation as veg, sky, sky_blender, terrain_mat
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; off, n = OFFSET[clip], LENGTH[clip]; D._yaw.clear(); _S.clear()
    sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"
    surf = P.surface(); L = surf.length; col = bpy.data.collections.new("P992_Alps"); sc.collection.children.link(col)
    d = np.load(os.path.join(track_dir, clip + ".npz")); cam_path = np.stack([d["cam_x"], d["cam_y"], d["cam_z"]], 1)[::20]
    lead = info = None
    if clip != "loop": lead, info = leads.lead(surf, track_dir, clip)
    # --- car and camera first: the car-weather library measures the body, which must stand in the open
    if "car" in parts:
        import common
        _, _, err = common.build_car(quality); assert not err, err
        import apply, car_weather, car_weather_drive
        fr = d["frame"]; k = np.argsort(fr)                                # CarWeather before Motion: it fails on a body that stands turned (arrival)
        on = (lead or surf).project(d["x"][k], d["y"][k])[0]; m0 = info["mouth"][0 if clip == "departure" else 1] if lead else P.MOUTH
        hit = np.flatnonzero((np.diff(np.sign(on - m0)) != 0) & (fr[k][1:] >= 0)); mouth_f = int(fr[k][hit[0]]) if len(hit) else 180
        _S["cw"] = car_weather.CarWeather(bpy.data.objects["P992_Body"], car_weather_drive.Drive.from_track(track_dir, clip), "swiss-alps", mouth=mouth_f, quality=quality)
        cam = apply.apply(track_dir, clip, frame0=1, running=.35)["camera"]
    else:
        cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.angle = math.radians(55)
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
    try: obs = tunnel_build.build_link(surf, collection=col, quality=quality, s_range=(0, L))
    finally: rm.chunks = plain
    if clip == "departure": _drop(obs, surf, info["cut"] - .5, P.EXIT + 30)
    if clip == "arrival": _drop(obs, surf, P.MOUTH + 12, info["cut"] - .5)
    if lead:
        tunnel_build.build_link(lead, collection=col, quality=quality)
    road_build.set_state(wet=.25, snow=.30)
    snow = D.snow_material()
    if "banks" in parts:
        s0 = info["cut"] if clip == "arrival" else None; D.banks(surf, g, col, snow, quality, s0=s0, ends=(clip != "arrival", 1))
        if clip == "arrival":
            a, b = info["mouth"]; D.banks(lead, g, col, snow, quality, s0=b + 4, s1=lead.length - .02, name="P992_AlpsLeadBank", shift=info["cut"] - lead.length, lap=L, ends=(1, 0))
    # --- life
    movers = []
    wind = veg.Wind(speed=3.0, heading=1.9, t0=off / 30, loop=60)
    if "forest" in parts: D.forest(surf, g, quality, wind, cam_path, col, keep=[(x, y, 13) for x, y, _ in hs] + ([(*lead.point(s, 0)[:2], 12) for s in np.arange(0, lead.length - 30, 8)] if lead else []))
    if "hamlet" in parts and hs: D.hamlet(g, col, hs)
    if "cable" in parts: movers += D.cable_car(g, col, n, off / 30)
    if "traffic" in parts: movers += D.traffic(surf, col, n, off / 30, hide=[(info["cut"] if clip == "departure" else 60, P.EXIT + 30 if clip == "departure" else info["cut"] + 10)] if lead else None)
    mouths = [(surf, surf.seg.tunnels[0], P.MOUTH, -1), (surf, surf.seg.tunnels[0], P.EXIT, 1)]
    if clip == "departure": mouths = [(lead, lead.seg.tunnels[0], info["mouth"][0], -1)]
    if clip == "arrival": mouths = [mouths[0], (lead, lead.seg.tunnels[0], info["mouth"][1], 1)]
    for i, (sf, t, s, dr) in enumerate(mouths): D.portal_surround(sf, t, s, dr, col, snow, f"P992_AlpsPortal{i}")
    looks.apply([tuple(float(v) for v in sf.point(float(s), 0.0)) for sf, t, s, dr in mouths])
    st = sky.sky_state("swiss-alps", P.WHEN, P.WEATHER, seed=P.SEED, north_deg=0.0); st["fog"]["density_per_m"] *= 2.2     # thin valley haze for depth
    sky_blender.apply(sc, st, frames=1800, frame0=1 - off, width=4096, camera=cam); sky_blender.apply_haze([m for m in bpy.data.materials if not _car_material(m)])
    sc.cycles.max_bounces, sc.cycles.diffuse_bounces, sc.cycles.glossy_bounces, sc.cycles.transmission_bounces, sc.cycles.transparent_max_bounces = 6, 2, 3, 4, 32
    sc.cycles.volume_bounces = 2                                          # car_weather: powder would render as dark smoke otherwise
    if "wingsuit" in events: _S["events"] = [D.wingsuit(col, 26.0 - off / 30)]
    sc.cycles.sample_clamp_indirect = 6; sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False
    fr = d["frame"]; k = np.argsort(fr); f_ego = fr[k]; on = (lead or surf).project(d["x"][k], d["y"][k])[0]
    if clip == "loop": dark = P.smooth(P.MOUTH - 12, P.MOUTH + 40, on) * P.smooth(P.EXIT + 25, P.EXIT - 30, on)
    elif clip == "departure": dark = P.smooth(info["mouth"][0] - 12, info["mouth"][0] + 40, on) * (d["y"][k] > 40)
    else: dark = P.smooth(info["mouth"][1] + 25, info["mouth"][1] - 30, on) * (f_ego < 330)

    def exposure(f):
        """Eyes adapting: the day setting outside, the tunnel library's own setting (0.3) under the roof, eased over some 50 m."""
        return DAY + (TUNNEL - DAY) * float(np.interp(f, f_ego, dark))

    def frame(f):
        sc.frame_set(int(f) + 1)
        if "lake" in _S: _S["lake"][0].update(_S["lake"][1], ((off + f) / 30) % 60)
        if "cw" in _S: _S["cw"].set(int(f))
        sc.view_settings.exposure = exposure(f)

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
