"""Is this still a photograph? Measures a picture against real CC0 photographs of the same light and makes blind sheets. No Blender needed.

    python3 Effects/photo_judge.py --fetch                          # once: about 90 real photographs into cache/photoref (never committed)
    python3 Effects/photo_judge.py hero.png --light day             # measured gaps, worst first
    python3 Effects/photo_judge.py hero.png --light night --sheet blind.jpg     # real and rendered crops, shuffled; the answers go to blind.key.json
Light: day coast golden overcast night snow. The real ranges are in photo_judge_real.json (rebuild: --build).
Numbers say where to look; the blind sheet decides. A still passes when someone who has not seen it picks no more than half of its crops."""
import argparse, glob, json, os, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); REF = os.path.join(ROOT, "cache", "photoref"); REAL = os.path.join(HERE, "photo_judge_real.json")
CAR = (.34, .53, .66, .87)                                 # our car in every chase picture (x0, y0, x1, y1): left out of the texture numbers
SETS = dict(day="chapmans_drive red_hill_curve red_hill_straight crosswalk wide_street_01 wide_street_02 derelict_highway_noon sunny_country_road nowhere_road zwartkops_curve_afternoon versveldpas san_giuseppe_bridge colosseum",
            coast="simons_town_harbour white_cliff_top secluded_beach poolbeg simons_town_rocks blue_lagoon",
            golden="zwartkops_curve_sunset zwartkops_start_sunset small_rural_road_02 evening_road_01 signal_hill_sunrise pedestrian_overpass vatican_road goegap_road the_sky_is_on_fire venice_sunrise",
            overcast="autumn_road cloudy_cliffside_road vignaioli fish_hoek_beach beach_parking urban_courtyard_02 shudu_lake",
            night="cobblestone_street_night viale_giuseppe_garibaldi vignaioli_night blue_lagoon_night")
SNOW = "horn-koppe_snow passendorf_snow rural_winter_roadside snowy_field snowy_hillside_02 snowy_forest_path_01 snow_field_2 winter_lake_01"
# camera response measured on 12 raw files with the camera's own picture beside them: stops from middle grey -> 8-bit level
CAMERA = ([-7, -6, -5, -4, -3, -2, -1, 0, 1, 2, 3, 4, 5], [0, 1, 4, 10, 23, 49, 79, 118, 161, 204, 231, 245, 252])
WHAT = dict(p1="black level (1 %)", p5="deep shadow (5 %)", p50="middle brightness", p95="bright parts (95 %)", p99="highlights (99 %)", white="share near white, %", black="share near black, %",
            chroma_dark="colour strength, dark parts", chroma_mid="colour strength, mid tones", chroma_bright="colour strength, bright parts", sky_ground="upper sky over road, stops", shadow_warm="shadow colour (minus is blue)",
            far1="far zone detail, 1 px", far2="far zone detail, 2 px", far4="far zone detail, 4 px", far8="far zone detail, 8 px", road1="road detail, 1 px", road2="road detail, 2 px", road4="road detail, 4 px", road8="road detail, 8 px",
            empty="tiles without any texture, %", floor="noise in the smoothest places, levels", edge="edge width 10 to 90 %, px")


LEAST = dict(p1=4, p5=5, p50=8, p95=8, p99=8, white=1.5, black=2, empty=6, floor=.15, chroma_dark=2, chroma_mid=2, chroma_bright=2, sky_ground=.5, shadow_warm=2)     # the least spread a gap is counted in


def load(p, width=1280):
    a = Image.open(p) if isinstance(p, str) else Image.fromarray(p); a = a.convert("RGB")
    return np.asarray(a.resize((width, round(a.height * width / a.width)), Image.LANCZOS) if a.width != width else a, np.float32) / 255


def lab(r):
    l = np.where(r <= .04045, r / 12.92, ((r + .055) / 1.055) ** 2.4); q = l @ (np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]]).T / np.array([.9505, 1, 1.089])); f = np.where(q > .008856, np.cbrt(q), 7.787 * q + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1), l @ np.array([.2126, .7152, .0722])


def blur(y, s):
    n = int(3 * s + 1); k = np.exp(-.5 * (np.arange(-n, n + 1) / s) ** 2); k /= k.sum()
    for ax in (0, 1):
        q = np.pad(np.asarray(y, np.float32), [(n, n) if a == ax else (0, 0) for a in (0, 1)], "edge"); m = y.shape[ax]; y = sum(np.float32(v) * (q[i:i + m] if ax == 0 else q[:, i:i + m]) for i, v in enumerate(k))
    return y


def tiles(a, n=16):
    h, w = a.shape[0] // n * n, a.shape[1] // n * n; return a[:h, :w].reshape(h // n, n, w // n, n).swapaxes(1, 2).reshape(h // n, w // n, -1)


def measure(rgb, car=False):
    """Numbers of one picture (float 0..1, 1280 wide). car=True leaves the car out of the texture numbers."""
    L, lin = lab(rgb); Y = rgb @ np.array([.2126, .7152, .0722], np.float32) * 255; h, w = Y.shape; C = np.hypot(L[..., 1], L[..., 2]); l = L[..., 0]; m = {}
    for q in (1, 5, 50, 95, 99): m[f"p{q}"] = np.percentile(Y, q)
    m["white"], m["black"] = 100 * (rgb.max(-1) >= 250 / 255).mean(), 100 * (Y <= 6).mean()
    for k, a, b in (("dark", 5, 30), ("mid", 30, 60), ("bright", 60, 97)):
        s = (l >= a) & (l < b); m["chroma_" + k] = np.median(C[s]) if s.mean() > .01 else np.nan
    m["sky_ground"] = np.log2((np.median(lin[:int(h * .15)]) + 1e-4) / (np.median(lin[int(h * .8):]) + 1e-4)); d = l <= np.percentile(l, 12); m["shadow_warm"] = L[d][:, 2].mean()
    B = [Y] + [blur(Y, s) for s in (.6, 1.2, 2.4, 4.8)]; keep = np.ones((h, w)); keep[int(h * CAR[1]):int(h * CAR[3]), int(w * CAR[0]):int(w * CAR[2])] = not car; T = tiles(keep).mean(-1) > .99; ty = (np.arange(T.shape[0]) + .5) * 16 / h
    fine = None
    for i, n in enumerate((1, 2, 4, 8)):
        s = tiles(B[i] - B[i + 1]).std(-1); fine = s if i == 0 else fine
        for z, a, b in (("far", .30, .56), ("road", .60, 1.)): q = (ty >= a) & (ty < b); m[f"{z}{n}"] = np.median(s[q][T[q]])
    g = ty > .56; m["empty"] = 100 * (fine[g][T[g]] < .5).mean(); m["floor"] = np.percentile(fine[T], 5)
    # edges: strongest steps along rows, width between 10 and 90 % of the step
    gx = np.abs(np.gradient(B[0], axis=1)); W = []
    for r in range(4, h, 6):
        for c in np.argsort(-gx[r, 12:-12])[:4] + 12:
            v = B[0][r, c - 10:c + 11]; v = v if v[-1] > v[0] else v[::-1]; a, b = v[:6].mean(), v[-6:].mean()
            if b - a > 50:
                t = (v - a) / (b - a); i1 = np.argmax(t > .9); i0 = i1 - np.argmax(t[:i1 + 1][::-1] < .1); W.append(max(1, i1 - i0))
    m["edge"] = np.mean(W) if len(W) > 20 else np.nan; return {k: float(v) for k, v in m.items()}


def develop(lin, light=None):
    """Scene light -> photograph with the measured camera response; the brightest percentile (without the sun) goes to level 230, where photographers keep sunlit snow."""
    top = np.percentile(lin.max(-1), 99); e = np.log2(np.maximum(lin / top * 8, 1e-6)); return np.interp(e, *CAMERA).astype(np.float32) / 255


def read_hdr(p):
    f = open(p, "rb"); b = f.read(); i = b.index(b"\n\n") + 2; j = b.index(b"\n", i); q = b[i:j].split(); h, w = int(q[1]), int(q[3]); d = np.frombuffer(b, np.uint8, offset=j + 1); out = np.empty((h, 4, w), np.uint8); k = 0
    for y in range(h):
        k += 4
        for c in range(4):
            x = 0
            while x < w:
                n = int(d[k])
                if n > 128: out[y, c, x:x + n - 128] = d[k + 1]; x += n - 128; k += 2
                else: out[y, c, x:x + n] = d[k + 1:k + 1 + n]; x += n; k += 1 + n
    s = np.ldexp(1., out[:, 3].astype(int) - 136).astype(np.float32); return out[:, :3].transpose(0, 2, 1) * s[..., None]


def drive(rgb, speed=20., shutter=1 / 60, height=1.35, fov=58., horizon=.5, n=20):
    """The same real photograph taken from a moving car: everything below the horizon runs away from the vanishing point as flat ground does. Makes road numbers comparable."""
    h, w = rgb.shape[:2]; f = w / 2 / np.tan(np.radians(fov) / 2); y, x = np.mgrid[0:h, 0:w].astype(np.float32); cx, cy = w / 2, h * horizon; dy = np.maximum(y - cy, 0); out = np.zeros_like(rgb); lin = rgb ** 2.2
    for t in (np.arange(n) + .5) / n - .5:
        k = 1 / (1 + speed * shutter * t * dy / (f * height)); u, v = np.clip(cx + (x - cx) * k, 0, w - 1.01), np.clip(cy + (y - cy) * k, 0, h - 1.01); i, j = u.astype(int), v.astype(int); a, b = (u - i)[..., None], (v - j)[..., None]
        out += (lin[j, i] * (1 - a) + lin[j, i + 1] * a) * (1 - b) + (lin[j + 1, i] * (1 - a) + lin[j + 1, i + 1] * a) * b
    return ((out / n) ** (1 / 2.2)).astype(np.float32)


def view(pano, yaw, pitch=-2., fov=58., size=(1280, 832)):
    """Perspective picture out of a panorama, like our chase camera."""
    w, h = size; f = w / 2 / np.tan(np.radians(fov) / 2); x, y = np.meshgrid(np.arange(w) - w / 2 + .5, h / 2 - np.arange(h) - .5); p = np.radians(pitch); d = np.stack([x, y * np.cos(p) + f * np.sin(p), f * np.cos(p) - y * np.sin(p)], -1); d /= np.linalg.norm(d, axis=-1, keepdims=True)
    H, W = pano.shape[:2]; u = ((np.arctan2(d[..., 0], d[..., 2]) + np.radians(yaw)) / (2 * np.pi) % 1) * W - .5; v = np.arccos(np.clip(d[..., 1], -1, 1)) / np.pi * H - .5; i, j = np.floor(u).astype(int), np.clip(np.floor(v).astype(int), 0, H - 2); a, b = (u - i)[..., None], (v - j)[..., None]
    return (pano[j, i % W] * (1 - a) + pano[j, (i + 1) % W] * a) * (1 - b) + (pano[j + 1, i % W] * (1 - a) + pano[j + 1, (i + 1) % W] * a) * b


def fetch(lights=None):
    import concurrent.futures as cf, hashlib, io
    sys.path.insert(0, os.path.join(ROOT, "Tools")); from fetch_polyhaven import get, HOSTS
    Image.MAX_IMAGE_PIXELS = None; api = lambda i: json.loads(get(HOSTS[0] + "files/" + i))
    def data(f):
        b = get(f["url"])
        if hashlib.md5(b).hexdigest() != f["md5"]: raise ValueError("md5 mismatch: " + f["url"])
        return b
    def one(j):
        light, i = j; o = os.path.join(REF, "judge", light); os.makedirs(o, exist_ok=True)
        if len(glob.glob(f"{o}/{i}__*.png")) >= 3: return
        F = api(i)
        if light == "snow":
            t = os.path.join(o, i + ".hdr"); open(t, "wb").write(data(F["hdri"]["8k"]["hdr"])); P = read_hdr(t); os.remove(t)
            for y in (0, 120, 240): Image.fromarray((develop(view(P, y)) * 255 + .5).astype(np.uint8)).save(f"{o}/{i}__{y}.png")
            return
        b = F["backplates"]; k = sorted(b); n = 6 if light == "night" else 3
        for q in dict.fromkeys(k[int((a + .5) * len(k) / n)] for a in range(n)):
            a = Image.open(io.BytesIO(data(b[q]["jpg_pretty"]))).convert("RGB")
            if a.width < a.height: continue                # our picture is wide
            a.resize((2560, round(a.height * 2560 / a.width)), Image.LANCZOS).save(f"{o}/{i}__{q}.png", compress_level=1)
    jobs = [(l, i) for l, s in {**SETS, "snow": SNOW}.items() if not lights or l in lights for i in s.split()]
    with cf.ThreadPoolExecutor(4) as ex:
        for j, f in [(j, ex.submit(one, j)) for j in jobs]:
            e = f.exception()
            if e: print("skipped", j, repr(e)[:120])


def refs(light): return sorted(glob.glob(os.path.join(REF, "judge", light, "*.png")))


def build():
    from multiprocessing import Pool
    out = {}
    for l in (*SETS, "snow"):
        ps = refs(l)
        if not ps: continue
        with Pool() as p: M = p.map(_m, ps)
        out[l] = {"photographs": len(ps), **{k: [round(float(v), 2) for v in np.nanpercentile([m[k] for m in M], (10, 50, 90))] for k in WHAT}}
    json.dump(out, open(REAL, "w"), indent=0); return out


def _m(p):
    """Real photograph: tone, colour, far detail and noise as taken; road numbers with the motion blur of our drive added."""
    a = load(p); m, d = measure(a), measure(drive(a)); return {**m, **{k: d[k] for k in WHAT if k.startswith("road") or k == "empty"}}


def judge(p, light, car=True):
    """[(gap, name, value, real low, median, high)], worst first. gap: distance outside the real 10-90 % range, in half ranges; 0 = inside."""
    R, m, rows = json.load(open(REAL))[light], measure(load(p), car), []
    for k in WHAT:
        lo, mid, hi = R[k]; v = m[k]; half = max((hi - lo) / 2, LEAST.get(k, .02 * abs(mid) + .1)); g = (v - hi) / half if v > hi else (v - lo) / half if v < lo else 0.; rows.append((g, k, v, lo, mid, hi))
    return sorted(rows, key=lambda r: -abs(r[0]) if r[0] == r[0] else 1)


def exposure(p, light):
    """Stops to add so that middle, bright parts and highlights sit where photographers put them (read back through the camera response). Between -0.3 and 0.3: leave it. At night the lamps do not count: signs may burn out."""
    R, Y = json.load(open(REAL))[light], load(p) @ np.array([.2126, .7152, .0722], np.float32) * 255; e = lambda v: np.interp(v, CAMERA[1], CAMERA[0]); return sum(w * (e(R[k][1]) - e(np.percentile(Y, int(k[1:])))) for k, w in ((("p50", .3), ("p95", .4), ("p99", .3)) if light != "night" else (("p50", .7), ("p95", .3))))


def crops(p, n, g, px=420, width=2560, car=False):
    a = Image.open(p).convert("RGB"); w = min(width, a.width); a = a.resize((w, round(a.height * w / a.width)), Image.LANCZOS) if a.width > w else a; out = []; tries = 0
    while len(out) < n and tries < 200:
        tries += 1; x, y = int(g.integers(0, a.width - px)), int(g.uniform(.25, .97) * (a.height - px)); cx, cy = (x + px / 2) / a.width, (y + px / 2) / a.height
        if car and CAR[0] - .05 < cx < CAR[2] + .05 and cy > .42: continue
        c = a.crop((x, y, x + px, y + px)); v = np.asarray(c.convert("L"), float)
        if v.std() > 9 or tries > 120: out.append(c)       # not an empty piece of sky
    return out


def sheet(stills, light, out, each=8, seed=1):
    """Shuffled crops, as many real as rendered, at the same pixel size. Judge them before opening the key."""
    g = np.random.default_rng(seed); R = refs(light); assert R, "run --fetch first"; w = min(Image.open(p).width for p in stills); w = 2560 if w >= 2560 else 1280; px = 420 if w == 2560 else 300
    a = [(c, "render " + "/".join(p.split(os.sep)[-2:])) for p in stills for c in crops(p, -(-each // len(stills)), g, px, w, True)][:each]; b = [(crops(R[i], 1, g, px, w)[0], "real " + os.path.basename(R[i])) for i in g.permutation(len(R))[:len(a)]]
    k = a + b; k = [k[i] for i in g.permutation(len(k))]; n = 4; S = Image.new("RGB", (n * (px + 8), -(-len(k) // n) * (px + 8)), (128, 128, 128))
    for i, (c, _) in enumerate(k): S.paste(c, (i % n * (px + 8) + 4, i // n * (px + 8) + 4))
    S.save(out, quality=93); json.dump({str(i + 1): t for i, (_, t) in enumerate(k)}, open(os.path.splitext(out)[0] + ".key.json", "w"), indent=1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("stills", nargs="*"); ap.add_argument("--light", default="day"); ap.add_argument("--sheet"); ap.add_argument("--fetch", action="store_true"); ap.add_argument("--build", action="store_true"); ap.add_argument("--no-car", action="store_true"); a = ap.parse_args()
    if a.fetch: fetch([a.light] if "--light" in sys.argv else None); print(*(f"{l}: {len(refs(l))}" for l in (*SETS, "snow")))
    if a.build: print({k: v["photographs"] for k, v in build().items()})
    for p in a.stills:
        rows = judge(p, a.light, not a.no_car); out = [r for r in rows if abs(r[0]) > .05]; print(f"\n{p} against real {a.light} photographs: {len(out)} of {len(rows)} numbers outside the real range (10 to 90 %); exposure for a typical photograph {exposure(p, a.light):+.1f} stops")
        for g, k, v, lo, mid, hi in out: print(f"  {'too high' if g > 0 else 'too low ':8s} {abs(g):5.1f}  {WHAT[k]:40s} {v:7.1f}   real {lo:.1f} .. {mid:.1f} .. {hi:.1f}")
    if a.sheet: sheet(a.stills, a.light, a.sheet); print("blind sheet", a.sheet)
