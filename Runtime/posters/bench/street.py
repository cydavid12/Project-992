"""A test street without geodata: the real wall code of rt/worldgen and the real rules of place.py on invented houses beside a real piece of the drive.  street.py <km> <out folder>
Writes street.glb (names of materials as in the city) and street.json (camera, posts, shelters). Needs bills.json."""
import json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..")); sys.path[:0] = [os.path.join(ROOT, "Runtime", "worldgen"), os.path.dirname(HERE)]
import wg_common as C, wg_buildings as W, place
class H: pass
class PR: pass
def build(km, out=None, first=0):
    c = W.City.__new__(W.City); c.D = {"seed": 992, "slug": "miami"}; c._mural_plan = {}; c.seen = None; c.cells = None; W.OWN["miami"] = type("S", (), {"dress": staticmethod(place.dress)})
    p, _ = place.path(); k = int(km * 200); a = p[k]; t = p[k + 24] - a; t = t / np.hypot(*t); n = np.array([t[1], -t[0]]); m = C.Mesh(); pick = [("shop", 4), ("warehouse", 0), ("shop", 1), ("shop", 0), ("deco", 2), ("warehouse", 0), ("apart", 2), ("shop", 0)]; walls = []
    ST = {**W.STYLES, "warehouse": dict(fh=3.3, gh=5.4, bay=8., w=.15, h=.3, sill=1., par=.6, frame="slider", wall=["d9d4c8", "e4d5c4", "ddd6c8"])}
    for side in (1, -1):
        s = -20.; r = np.random.default_rng(int(km * 10) + side + first)
        for i in range(8):
            st, fl = pick[(i * 3 + (side < 0) * 2 + first) % 8]; q = ST[st]; L = float(r.uniform(13, 24)); h = H(); h.id = f"t{side}{i}"; h.st = q; h.style = "masonry" if st == "warehouse" else st; h.base, h.foot, h.gh, h.fh, h.n = .15, -.45, q["gh"], q["fh"], fl; h.roof_z = h.base + h.gh + h.n * h.fh; h.par = q["par"]; h.pitched = False; h.z_min = 0.; h.seed = float(r.uniform(.3, .95)); h.age = float(r.uniform(.2, .9)); h.wall = C.srgb(q["wall"][int(r.integers(len(q["wall"])))]) * .92; h.trim = C.srgb("f0eee6"); h.accent = C.srgb("7fb0b0"); h.frame = C.srgb("3a3d40"); h.glass = 0.; h.near = True; h.r = r
            u0, u1 = s, s + L; f = 9.5 if side > 0 else 11.5; A = a + n * side * f; v0, v1 = (A + t * u0, A + t * u1) if side > 0 else (A + t * u1, A + t * u0); out_n = -n * side; d = v1 - v0
            if np.array([d[1], -d[0]]) @ out_n < 0: v0, v1 = v1, v0
            back = -out_n * 16
            for j, (x, y) in enumerate(((v0, v1), (v1, v1 + back), (v0 + back, v0))):
                w = W.Wall(x, y, h.base); w.k = j; w.hide = 0.; w.front = j == 0; w.shop = j == 0 and st == "shop"; w.sname = "NW 2nd Avenue"
                if w.L > .5: c.facade(m, h, w, 0); walls.append((h, w))
            z = h.roof_z; m.quads("roof", np.array([[[*q2, z] for q2 in (v0, v0 + back, v1 + back, v1)]]), n=np.array([[0, 0, 1.]])); s += L + (0 if r.random() < .5 else 3.5)
    pr = PR(); pr.G = type("G", (), {"D": c.D}); pr.by = {}; its = []; yaw = lambda d: math.atan2(-d[0], d[1]); rr = np.random.default_rng(5)
    def put(name, u, off, d): q = a + t * u + n * off; it = (name, (q[0], q[1], .15), yaw(d), [.75, float(rr.random()), 0., .4, float(rr.normal(0, .004)), float(rr.normal(0, .004))]); its.append(it); pr.by.setdefault((math.floor(q[0] / 256), math.floor(-q[1] / 256)), []).append(it)
    put("bus_shelter", 21, 6.9, -n); put("bus_shelter", 60, -8.9, n); [put("lamp_led", 6 + 26 * i, sg * (6. if sg > 0 else 8.), -n * sg) for i in range(5) for sg in (1, -1)]; put("news_boxes", 12, 6.2, -n); put("news_boxes", 14, 6.2, -n); put("cabinet", 16.5, 8.5, -n); put("cabinet", 31, -10.6, n); put("mailbox", 28, -8.1, n); put("billboard", 95, 17.5, -t)
    place._PR = pr; [place.tile(c, m, *ij, 0) for ij in pr.by]
    g = lambda u0, u1, w0, w1, z: np.array([[[*(a + t * u0 + n * w0), z], [*(a + t * u0 + n * w1), z], [*(a + t * u1 + n * w1), z], [*(a + t * u1 + n * w0), z]]])[:, ::1]
    m.quads("road", g(-80, 260, -8, 5.5, 0.), uv=np.array([[0, 0], [13.5, 0], [13.5, 340], [0, 340]]), n=np.array([[0, 0, 1.]])); [m.quads("walk", g(-80, 260, x, y, .15), uv=np.array([[0, 0], [y - x, 0], [y - x, 340], [0, 340]]), n=np.array([[0, 0, 1.]])) for x, y in ((5.5, 40), (-40, -8))]; m.quads("walk", np.array([[[*(a + t * -80 + n * 5.5), 0], [*(a + t * -80 + n * 5.5), .15], [*(a + t * 260 + n * 5.5), .15], [*(a + t * 260 + n * 5.5), 0]]]))
    o = (a[0], a[1], 0.)
    if out:
        os.makedirs(out, exist_ok=True); C.write_glb(os.path.join(out, "street.glb"), {"street": m}, o)
        E = lambda q, z=0.: [round(float(q[0]), 3), round(float(z), 3), round(float(-q[1]), 3)]
        json.dump(dict(along=E(t), right=E(n), items=[dict(asset=i[0], at=E(np.array(i[1][:2]) - a, .15), yaw=i[2], pitch=i[3][4], roll=i[3][5]) for i in its]), open(os.path.join(out, "street.json"), "w"))
    return m, walls, its
def stand_ins(out):
    """the city's own noise; dull rooms behind the glass"""
    from PIL import Image, ImageDraw; import wg_textures as X; X.OUT = out; X.noise(); r = np.random.default_rng(3); im = Image.new("RGB", (1024, 576)); d = ImageDraw.Draw(im)
    for i in range(12):
        x, y = i % 4 * 256, i // 4 * 192; b = r.integers(60, 120); d.rectangle((x, y, x + 255, y + 191), (int(b), int(b * .85), int(b * .65))); d.rectangle((x, y + 150, x + 255, y + 191), (int(b * .6), int(b * .5), int(b * .4))); [d.rectangle((x + (u := int(r.integers(0, 230))), y + (v := int(r.integers(60, 140))), x + u + 22, y + v + 14), tuple(int(q) for q in r.integers(40, 190, 3))) for _ in range(26)]
    im.save(os.path.join(out, "rooms.png"))
if __name__ == "__main__":
    m, w, i = build(float(sys.argv[1]), sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 0); stand_ins(sys.argv[2]); print({k: sum(len(p[1]) for p in v) for k, v in m.parts.items()})
