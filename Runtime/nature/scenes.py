"""Fixed test scenes compared with photographs: python3 Runtime/nature/scenes.py name out_dir -> shots json."""
import json, os, sys, numpy as np
import cover_mask as cm
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def park(o):   # Lummus Park side of Ocean Drive, looking along the pavement: compare with cache/refs/miami/street_day_53242bb8.jpg
    g = np.random.default_rng(5); R = lambda x0, z0, x1, z1: [[x0, z0], [x1, z0], [x1, z1], [x0, z1]]; T = []; it = {}
    def put(sp, x, z, v=None, s=None, dry=None): it.setdefault(sp, []).append([x, 0, z, g.uniform(0, 6.28), s or g.uniform(.82, 1.15), int(g.integers(0, 4)) if v is None else v, g.random(), dry if dry is not None else max(0, g.normal(.05, .12))]); T.append((x, z, 4.5))
    for z in np.arange(6, 236, 8.5): put("palm_coconut", 91 + g.normal(0, 1.6), z + g.normal(0, 2.2))
    for z in np.arange(12, 230, 26): put("liveoak", 80 + g.normal(0, 3), z + g.normal(0, 5), s=g.uniform(.6, .85))
    for z in np.arange(3, 236, 9.5): put("palm_coconut" if g.random() < .8 else "palm_sabal", 122.5 + g.normal(0, .5), z + g.normal(0, 2))
    for i in range(26): put("palm_coconut" if g.random() < .7 else "palm_sabal", g.uniform(28, 84), g.uniform(0, 230))
    for z in np.arange(0, 200, 1.0):
        if g.random() < .93: it.setdefault("hedge", []).append([66, 0, z, np.pi / 2, 1.0, int(g.integers(0, 4)), g.random(), 0]); 
    for z in np.arange(4, 200, 5): it.setdefault("seagrape", []).append([58 + g.normal(0, 2), 0, z, g.uniform(0, 6), g.uniform(.7, 1.1), int(g.integers(0, 4)), g.random(), 0])
    cm.save(f"{o}/park_mask.png", cm.mask(256, 2048, lawn=[R(0, 0, 94, 256)], hard=[R(94, 0, 256, 256)], trees=T)); C = f"{ROOT}/cache/nature/src"
    box = [dict(p=[96.5, .03, 128], s=[5, .10, 256], c="#d9bfae", t=f"{C}/ph/coral_gravel/coral_gravel_Color.jpg", ts=.0) if False else dict(p=[96.5, .03, 128], s=[5, .10, 256], c="#b99b8a"), dict(p=[99.15, .03, 128], s=[.3, .14, 256], c="#a9a69e"), dict(p=[109, -.03, 128], s=[19.4, .08, 256], c="#77756f"), dict(p=[122, .03, 128], s=[6, .12, 256], c="#b3a498")]
    for k, z in enumerate(np.arange(0, 230, 16)): h = 9 + 5 * (k % 3); box.append(dict(p=[134, h / 2, z], s=[16, h, 14.6], c=["#e8e2d2", "#dcd6cc", "#e6cfa8", "#cfd8d6"][k % 4]))
    return dict(size=[1200, 750], frames=7, sky_rot=105, sun_e=2.6, sky_e=.42, exposure=1.15, ground=dict(mask=f"{o}/park_mask.png", size=256, litter=.10, wear=.5), boxes=box, groups=[dict(sp=k, items=v) for k, v in it.items()],
        shots=[dict(name="park_walk", eye=[92.6, 1.65, 214], at=[95.2, 1.75, 190], fov=48), dict(name="park_chase", eye=[104, 1.9, 200], at=[97, 1.6, 172], fov=42), dict(name="park_lawn", eye=[90, 1.2, 210], at=[84, .1, 203], fov=45)])
if __name__ == "__main__": o = os.path.abspath(sys.argv[2]); os.makedirs(o, exist_ok=True); json.dump(globals()[sys.argv[1]](o), open(f"{o}/{sys.argv[1]}.json", "w"), default=float); print(f"{o}/{sys.argv[1]}.json")
