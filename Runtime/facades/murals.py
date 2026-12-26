"""Original murals for the Miami km 17-19.6 walls. Nine are painted by mural_hands.py, fifteen are stored paintings in mural_src/ (the script cannot invent those again).
Wide pieces, 2048 px on the long side, plus about forty tags, paste-ups, shutters and doors.
Run: python3 Runtime/facades/murals.py   (under five minutes, two threads).
The atlas goes to cache/ (gitignored). The table is murals.json.
"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "2")          # the machine is shared: this job stays on two cores
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "2")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "2")

import importlib.util
import json
import time

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
CACHE = os.path.join(ROOT, "cache", "facades", "murals")
TEX = os.path.join(ROOT, "cache", "worldgen", "miami", "tex")
HAND = os.path.join(ROOT, "Handoff", "renders", "facades")
JSON_PATH = os.path.join(HERE, "murals.json")
SRC = os.path.join(HERE, "mural_src")


def _load(name):
    spec = importlib.util.spec_from_file_location("p992_" + name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


spray, hands = _load("spray"), _load("mural_hands")
SEED = 992
LONG = 2048
# one atlas, BC7 is 1 byte a pixel and mipmaps add a third: stay under 60 MB for the whole set
ATLAS_W = 4128

# id, metres wide, metres tall, wall kinds, light at night in cd/m2 (places/miami/shaders/mural.gdshader makes lamp fans of it), painter: hand: mural_hands.py, src: a stored painting
CATALOG = [
    ("flow_warm", 20, 7.0, ["blank", "warehouse"], 5.0, "hand:flow_warm"),
    ("flow_cool", 24, 7.0, ["blank", "warehouse"], 0.0, "hand:flow_cool"),
    ("flow_ink", 18, 7.0, ["blank", "warehouse"], 4.0, "hand:flow_ink"),
    ("orbs", 22, 8.0, ["blank", "warehouse"], 6.0, "hand:orbs"),
    ("leaves", 20, 8.0, ["blank", "warehouse"], 5.0, "hand:leaves"),
    ("fields", 24, 7.0, ["blank", "warehouse"], 0.0, "hand:fields"),
    ("halftone", 18, 8.0, ["blank", "warehouse"], 3.0, "hand:halftone"),
    ("word_a", 22, 6.0, ["blank", "warehouse"], 7.0, "hand:block_a"),
    ("word_b", 22, 6.0, ["blank", "warehouse"], 0.0, "hand:block_b"),
    ("warm_face", 16, 8.0, ["blank", "warehouse"], 7.0, "src:face_warm"),
    ("elder_face", 20, 8.0, ["blank", "warehouse"], 4.5, "src:face_elder"),
    ("style_face", 18, 8.0, ["blank", "warehouse"], 6.0, "src:face_style"),
    ("mango_boat", 22, 8.0, ["blank", "warehouse"], 0.0, "src:surreal_boat"),
    ("jaguar", 20, 8.0, ["blank", "warehouse"], 5.0, "src:jaguar"),
    ("green_iguana", 18, 7.0, ["blank", "warehouse"], 0.0, "src:iguana"),
    ("hibiscus", 18, 7.0, ["blank", "warehouse"], 3.5, "src:hibiscus"),
    ("reef_wall", 22, 7.0, ["blank", "warehouse"], 2.5, "src:reef"),
    ("cadmium_field", 28, 6.0, ["blank", "warehouse"], 0.0, "src:geo_field"),
    ("macaw", 16, 8.0, ["blank", "warehouse"], 0.0, "src:macaw"),
    ("koi_turn", 20, 7.0, ["blank", "warehouse"], 4.0, "src:koi"),
    ("dancer", 22, 8.0, ["blank", "warehouse"], 6.0, "src:dancer"),
    ("market_crab", 22, 7.0, ["blank", "warehouse"], 0.0, "src:market"),
    ("humming", 16, 8.0, ["blank", "warehouse"], 0.0, "src:humming"),
    ("octopus", 20, 8.0, ["blank", "warehouse"], 3.0, "src:octopus"),
]
TAGS = ["KOS", "VELA", "NUB", "REXA", "SOLA", "MIK", "OND", "ZEA", "BRU", "LOK", "TIVA", "QUAY"]
PASTE_WORDS = ["NOCHE", "OLA", "SAL", "LUMEN", "NUBLA", "RAYA", "VESPER", "CAEL", "MIRA", "SUR"]


def rng(*key):
    """Same key, same picture, same wall: a rebuild does not move the paint."""
    import hashlib
    n = int.from_bytes(hashlib.sha256(repr((SEED,) + key).encode()).digest()[:8], "little")
    return np.random.Generator(np.random.PCG64(n))


def px_of(mw, mh):
    if mw >= mh:
        return LONG, max(64, int(round(LONG * mh / mw)))
    return max(64, int(round(LONG * mw / mh))), LONG


def fbm(g, h, w, cells):
    acc = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for c in cells:
        gh, gw = max(2, int(h / c)), max(2, int(w / c))
        n = g.random((gh, gw), dtype=np.float32)
        im = Image.fromarray((n * 255).astype(np.uint8), "L").resize((w, h), Image.BILINEAR)
        acc += np.asarray(im, np.float32) * amp
        tot += 255.0 * amp
        amp *= 0.55
    return acc / tot


def load_src(name, w, h):
    """Cover-crop a stored painting. Do not stretch it."""
    im = Image.open(os.path.join(SRC, name + ".jpg")).convert("RGB")
    sw, sh = im.size
    scale = max(w / float(sw), h / float(sh))
    im = im.resize((max(w, int(round(sw * scale))), max(h, int(round(sh * scale)))), Image.LANCZOS)
    left = max(0, (im.width - w) // 2)
    top = max(0, (im.height - h) // 2)
    im = im.crop((left, top, left + w, top + h))
    if im.size != (w, h):
        im = im.resize((w, h), Image.LANCZOS)
    return im, Image.new("L", (w, h), 255)


def wear(im, a, g, mw, mh):
    """What the painter left: uneven rolling, a few runs. Sun, dirt, chips and the relief of the wall belong to mural.gdshader, which knows the real wall."""
    w, h = im.size
    rgb = np.asarray(im, np.float32).copy()
    n = fbm(g, h, w, (max(8, h // 5), max(4, h // 18), 4))
    rgb *= (0.94 + 0.12 * n)[..., None]
    ppm = w / mw
    for _ in range(18):                                                    # runs
        x, y = int(g.uniform(0.01, 0.98) * w), int(g.uniform(0.25, 0.9) * h)
        L, t = int(g.uniform(0.1, 0.7) * ppm), max(1, int(g.uniform(0.008, 0.02) * ppm))
        rgb[y:y + L, x:x + t] = rgb[y, x] * 0.96
    return np.dstack([np.clip(rgb, 0, 255), np.asarray(a, np.float32)]).astype(np.uint8)


def render_one(spec):
    i, mw, mh, kinds, night, hand = spec
    w, h = px_of(mw, mh)
    g = rng("mural", i)
    kind, name = hand.split(":", 1)
    im, a = load_src(name, w, h) if kind == "src" else hands.HANDS[name](w, h, g)
    return wear(im, a, g, mw, mh)


# ---------------------------------------------------------------- small sheet
def tag_piece(word, g):
    """Thin spray, pressure from the speed of the hand. Not a font."""
    return spray.tag_array(word, g, 420, 200)


_PASTE_SRC = ["face_warm", "hibiscus", "reef", "macaw", "koi", "market", "jaguar", "dancer", "humming", "octopus"]


def paste_piece(word, g, k):
    """A torn crop of a real painting. The word is sprayed, same model as the tags."""
    w, h = 220, 300
    im, _ = load_src(_PASTE_SRC[k % len(_PASTE_SRC)], w + 48, h + 48)
    arr = np.asarray(im)
    y0, x0 = int(g.integers(0, 48)), int(g.integers(0, 48))
    base = arr[y0:y0 + h, x0:x0 + w].astype(np.float32)
    tag = spray.tag_array(word, g, w=w, h=64).astype(np.float32)
    a = tag[..., 3:4] / 255.0
    y1 = h - 90
    base[y1:y1 + 64] = base[y1:y1 + 64] * (1 - a) + tag[..., :3] * a
    base[:9] = base[-9:] = 226
    base[:, :9] = base[:, -9:] = 226
    out = np.zeros((h, w, 4), np.uint8)
    yy, xx = np.mgrid[0:h, 0:w]
    out[..., :3] = np.clip(base * (0.94 + 0.06 * np.sin(xx / 23.0 + 2 * np.sin(yy / 41.0)))[..., None], 0, 255).astype(np.uint8)      # glue bubbles
    n = fbm(g, h, w, (28, 9, 3))
    torn = (xx * float(g.choice([-1, 1])) + yy * float(g.choice([-1, 1])))
    torn = (torn - torn.min()) / np.ptp(torn)
    out[..., 3] = np.where(torn + 0.18 * n > float(g.uniform(0.12, 0.34)), 255, 0)
    return out


def shutter_piece(g, k):
    """A painted roller. Ribs match the metal shader (one slat every 0.11 m) so the picture and the mesh agree."""
    mw, mh = 3.2, 3.0
    ppm = 110
    w, h = int(mw * ppm), int(mh * ppm)
    im, _ = load_src("shutter_%d" % k, w, h)
    rgb = np.asarray(im, np.float32)
    al = np.full((h, w), 255, np.uint8)
    return np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), al])


def door_piece(g, k):
    """A painted leaf. The handle is the only thing added, so it still reads as a door."""
    mw, mh = 1.05, 2.2
    ppm = 150
    w, h = int(round(mw * ppm)), int(round(mh * ppm))
    im, _ = load_src("door_%d" % k, w, h)
    arr = np.array(im.convert("RGBA"))
    sc = np.linspace(1, 0.62, h) ** 1.4
    arr[:, :, :3] = np.clip(arr[:, :, :3] * (0.90 + 0.10 * sc)[:, None, None], 0, 255)
    return arr


def build_small(g):
    pieces = []
    for i, word in enumerate(TAGS):
        pieces.append(("tag_%s" % word.lower(), "tag", (2.1, 0.95), 0.0, tag_piece(word, rng("tag", word))))
    for i, word in enumerate(PASTE_WORDS):
        pieces.append(("paste_%s" % word.lower(), "paste", (0.75, 1.05), 0.0, paste_piece(word, rng("paste", word), i)))
    for i in range(8):
        pieces.append(("shutter_%d" % i, "shutter", (3.2, 3.0), 1.5 if i % 2 == 0 else 0.0, shutter_piece(rng("shutter", i), i)))
    for i in range(10):
        pieces.append(("door_%d" % i, "door", (1.05, 2.2), 0.0, door_piece(rng("door", i), i)))
    return pieces


# ---------------------------------------------------------------- atlas
def extrude(arr, pad=8):
    """Edge colour repeated into the gutter so a mipmap does not pick up the neighbour."""
    return np.pad(arr, ((pad, pad), (pad, pad), (0, 0)), mode="edge")


def pack(images):
    """Wide murals in height order, two to a row. Small pieces fill the gap beside a short mural and the rows under them.

    An empty half-row would push BC7 plus mipmaps over 60 MB. UV is top-left origin, v down, as the sign sheet.
    Stored as u0, v_top, u1, v_bottom with v_top < v_bottom.
    """
    pad = 8
    W = ATLAS_W
    big, little = [], []
    for meta, rgba in images:
        (big if rgba.shape[1] >= 1000 else little).append((meta, rgba))
    big.sort(key=lambda t: (-t[1].shape[0], t[0]["id"]))
    little.sort(key=lambda t: (-t[1].shape[0], t[0]["id"]))
    placed, free = [], []
    y, i = 0, 0
    while i < len(big):
        x, row = 0, []
        while i < len(big):
            meta, rgba = big[i]
            pw, ph = rgba.shape[1] + 2 * pad, rgba.shape[0] + 2 * pad
            if x and x + pw > W:
                break
            row.append((meta, rgba, x, pw, ph))
            x += pw
            i += 1
        rh = max(t[4] for t in row)
        for meta, rgba, px, pw, ph in row:
            placed.append((meta, rgba, px, y))
            if rh - ph >= 24:
                free.append([px, y + ph, pw, rh - ph])
        if W - x >= 24:
            free.append([x, y, W - x, rh])
        y += rh

    def take(pw, ph):
        for r in free:
            if r[2] >= pw and r[3] >= ph:
                px, py, rw, rh = r
                r[:] = [px + pw, py, rw - pw, rh]          # beside the piece, full leftover height
                if rh - ph >= 8:
                    free.append([px, py + ph, pw, rh - ph])
                return px, py
        return None

    for meta, rgba in little:
        pw, ph = rgba.shape[1] + 2 * pad, rgba.shape[0] + 2 * pad
        hit = take(pw, ph)
        if hit is None:
            placed.append((meta, rgba, 0, y))
            if W - pw >= 24:
                free.append([pw, y, W - pw, ph])
            y += ph
        else:
            placed.append((meta, rgba, hit[0], hit[1]))
    H2 = (max(y, 4) + 3) // 4 * 4                         # BC7 blocks
    atlas = np.zeros((H2, W, 4), np.uint8)
    out = []
    for meta, rgba, px, py in placed:
        sp = extrude(rgba, pad)
        ph, pw = sp.shape[0], sp.shape[1]
        atlas[py:py + ph, px:px + pw] = sp
        out.append({**meta, "uv": [round((px + pad) / W, 6), round((py + pad) / H2, 6),
                                    round((px + pw - pad) / W, 6), round((py + ph - pad) / H2, 6)]})
    return atlas, out


def memory_mb(shape):
    return shape[0] * shape[1] * (4 / 3) / 1048576


# ---------------------------------------------------------------- placement
def jpg(path, rgb, quality=80):
    im = Image.fromarray(rgb if rgb.shape[2] == 3 else rgb[..., :3], "RGB")
    im.save(path, "JPEG", quality=quality, optimize=True)
    n = os.path.getsize(path)
    if n > 1_500_000:
        im.save(path, "JPEG", quality=60, optimize=True)
        n = os.path.getsize(path)
    if n > 1_500_000:
        im.resize((im.width * 3 // 4, im.height * 3 // 4), Image.LANCZOS).save(path, "JPEG", quality=58, optimize=True)
        n = os.path.getsize(path)
    return n


def contact(paths_rgba, cols, path, labels):
    """Sheet on a plaster ground so a stencil hole reads as wall, not as a missing file."""
    cell_w = 620
    thumbs = []
    for rgba, lab in zip(paths_rgba, labels):
        h, w = rgba.shape[:2]
        sc = cell_w / w
        nh = max(1, int(h * sc))
        im = Image.fromarray(rgba, "RGBA").resize((cell_w, nh), Image.LANCZOS)
        bg = Image.new("RGBA", (cell_w, nh + 28), (168, 156, 140, 255))
        bg.paste(im, (0, 0), im)
        ImageDraw.Draw(bg).text((8, nh + 4), lab, fill=(30, 26, 22))
        thumbs.append(bg)
    rows = []
    for i in range(0, len(thumbs), cols):
        row = thumbs[i:i + cols]
        hh = max(t.height for t in row)
        ww = sum(t.width for t in row) + 8 * (len(row) - 1)
        plate = Image.new("RGB", (ww, hh), (90, 84, 76))
        x = 0
        for t in row:
            plate.paste(t.convert("RGB"), (x, 0))
            x += t.width + 8
        rows.append(plate)
    W = max(r.width for r in rows)
    H = sum(r.height for r in rows) + 8 * (len(rows) - 1)
    sheet = Image.new("RGB", (W, H), (70, 66, 60))
    y = 0
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.height + 8
    return jpg(path, np.asarray(sheet), 78)


def generate():
    t0 = time.time()
    os.makedirs(CACHE, exist_ok=True)
    os.makedirs(TEX, exist_ok=True)
    os.makedirs(HAND, exist_ok=True)
    images = []
    records = []
    for spec in CATALOG:
        rgba = render_one(spec)
        i, mw, mh, kinds, night, hand = spec
        images.append(({"id": i, "m": [mw, mh], "kinds": kinds, "night": night, "piece": None}, rgba))
        records.append(rgba)
        print(i, rgba.shape[1], "x", rgba.shape[0], flush=True)
    small = build_small(rng("small-build"))
    for i, piece, metres, night, rgba in small:
        images.append(({"id": i, "m": list(metres), "kinds": [piece], "night": night, "piece": piece}, rgba))
    atlas, meta = pack(images)
    mb = memory_mb(atlas.shape)
    print("atlas", atlas.shape[1], "x", atlas.shape[0], "BC7+mips %.1f MB" % mb, flush=True)
    if mb >= 60:
        raise SystemExit("mural sheet is %.1f MB, over the 60 MB budget" % mb)
    Image.fromarray(atlas, "RGBA").save(os.path.join(CACHE, "murals_a.png"))
    tex = os.environ.get("P992_MURAL_TEX", TEX)
    os.makedirs(tex, exist_ok=True)
    d = os.path.join(tex, "murals_a.png")
    if os.path.exists(d):
        os.remove(d)
    os.link(os.path.join(CACHE, "murals_a.png"), d) if os.stat(tex).st_dev == os.stat(CACHE).st_dev else Image.fromarray(atlas, "RGBA").save(d)
    murals = [m for m in meta if not m.get("piece")]
    smalls = [m for m in meta if m.get("piece")]
    doc = {"schema": "p992.murals/1", "seed": SEED, "atlas": "murals_a.png",
           "atlas_px": [int(atlas.shape[1]), int(atlas.shape[0])], "memory_bc7_mip_mb": round(mb, 2),
           "murals": [{"id": m["id"], "m": m["m"], "kinds": m["kinds"], "night": m["night"], "uv": m["uv"]} for m in murals],
           "small": [{"id": m["id"], "m": m["m"], "kinds": m["kinds"], "night": m["night"], "uv": m["uv"]} for m in smalls]}
    json.dump(doc, open(JSON_PATH, "w"), indent=1)
    # contact sheets, plaster behind the holes
    by_id = {m["id"]: im for (m, im) in images}
    ids = [s[0] for s in CATALOG]
    for n, chunk in enumerate((ids[:9], ids[9:17], ids[17:])):
        contact([by_id[i] for i in chunk], 3, os.path.join(HAND, "murals_%d.jpg" % (n + 1)), chunk)
    contact([by_id[m["id"]] for m in smalls], 8, os.path.join(HAND, "murals_small.jpg"), [m["id"] for m in smalls])
    print("wrote %d murals, %d small, %.1f s" % (len(murals), len(smalls), time.time() - t0))
    return doc


if __name__ == "__main__":
    generate()
