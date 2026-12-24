"""Cooks the sky for a sky_state: a small lighting dome plus shared high-resolution cloud and star detail from CC0 photographs. numpy only.

Two layers, because light and detail move differently:
  low     512 x 136, one per state. Absolute colour and brightness, pre-exposed (1.0 = display white). Alpha = how strongly cloud detail shows.
  detail  up to 8192 px wide, one per photograph, shared by every state. Photo divided by its own blur, so it only carries cloud structure.
The renderer shows low * detail, with detail drifting on the wind (sky_blender)."""
import hashlib
import json
import math
import os
import struct
import zlib

import numpy as np

import sky_atmosphere as atm
from season import profile, smooth

HERE = os.path.dirname(os.path.abspath(__file__))
PH = os.path.join(HERE, "..", "cache", "polyhaven")
OUT = os.path.join(HERE, "..", "cache", "sky")
LUM = np.array([.2126, .7152, .0722])
VERSION = 9
# h0: treeline of the photograph in degrees, stretched out of view.
PHOTO = {"approaching_storm": dict(h0=15), "belfast_sunset_puresky": dict(h0=.4), "kloofendal_overcast_puresky": dict(h0=.6), "qwantani_sunset_puresky": dict(h0=.4),
         "snow_field_2_puresky": dict(h0=7), "rogland_clear_night": dict(h0=15)}


# ---------------------------------------------------------------- files

def read_hdr(path):
    b = open(path, "rb").read()
    i = b.index(b"\n\n") + 2; j = b.index(b"\n", i); s = b[i:j].split()
    h, w, k = int(s[1]), int(s[3]), j + 1
    rows = np.empty((h, 4, w), np.uint8)
    for y in range(h):
        k += 4
        for c in range(4):
            x, row = 0, bytearray(w)
            while x < w:
                n = b[k]
                if n > 128:
                    n -= 128; row[x:x + n] = b[k + 1:k + 2] * n; k += 2
                else:
                    row[x:x + n] = b[k + 1:k + 1 + n]; k += 1 + n
                x += n
            rows[y, c] = np.frombuffer(row, np.uint8)
    out = np.empty((h, w, 3), np.float32)
    for c in range(3):
        out[..., c] = np.ldexp(rows[:, c].astype(np.float32), rows[:, 3].astype(np.int32) - 136)
    return out


def write_exr(path, img):
    """Half-float ZIP scanline EXR. img row 0 is the bottom."""
    img = np.asarray(img)[::-1]
    h, w, c = img.shape
    order = {3: [("B", 2), ("G", 1), ("R", 0)], 4: [("A", 3), ("B", 2), ("G", 1), ("R", 0)]}[c]
    at = lambda n, t, d: n.encode() + b"\0" + t.encode() + b"\0" + struct.pack("<i", len(d)) + d
    ch = b"".join(n.encode() + b"\0" + struct.pack("<iB3xii", 1, 0, 1, 1) for n, _ in order) + b"\0"
    box = struct.pack("<4i", 0, 0, w - 1, h - 1)
    head = struct.pack("<ii", 20000630, 2) + at("channels", "chlist", ch) + at("compression", "compression", b"\3") + at("dataWindow", "box2i", box) \
        + at("displayWindow", "box2i", box) + at("lineOrder", "lineOrder", b"\0") + at("pixelAspectRatio", "float", struct.pack("<f", 1)) \
        + at("screenWindowCenter", "v2f", struct.pack("<2f", 0, 0)) + at("screenWindowWidth", "float", struct.pack("<f", 1)) + b"\0"
    chunks = []
    for y in range(0, h, 16):
        blk = np.minimum(img[y:y + 16], 60000).astype("<f2")
        raw = np.frombuffer(np.stack([blk[..., i] for _, i in order], 1).tobytes(), np.uint8)
        p = np.concatenate([raw[::2], raw[1::2]]).astype(np.int16)
        p[1:] = (p[1:] - p[:-1] + 128) & 255
        raw, z = raw.tobytes(), zlib.compress(p.astype(np.uint8).tobytes(), 4)
        chunks.append(struct.pack("<ii", y, min(len(z), len(raw))) + (z if len(z) < len(raw) else raw))
    pos = len(head) + 8 * len(chunks); off = []
    for q in chunks:
        off.append(pos); pos += len(q)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.part"
    with open(tmp, "wb") as f:
        f.write(head + struct.pack(f"<{len(off)}Q", *off)); f.writelines(chunks)
    os.replace(tmp, path)


# ---------------------------------------------------------------- photographs

def _shrink(a, w, h):
    H, W = a.shape[:2]
    ys, xs = np.linspace(0, H, h + 1).astype(int), np.linspace(0, W, w + 1).astype(int)
    b = np.add.reduceat(np.add.reduceat(a, ys[:-1], 0, dtype=np.float64), xs[:-1], 1)
    return b / (np.diff(ys)[:, None, None] * np.diff(xs)[None, :, None])


def _blur(a, deg):
    """Gaussian blur on the sphere for a dome-layout image."""
    h, w = a.shape[:2]
    _, el = atm.dome_dirs(w, h)
    f = np.fft.rfftfreq(w)[None, :, None]
    sx = np.minimum(deg / 360 * w / np.maximum(np.cos(el), .03), w / 4)[:, None, None]
    a = np.fft.irfft(np.fft.rfft(a, axis=1) * np.exp(-2 * (math.pi * f * sx) ** 2), w, axis=1)
    sy = deg / (atm.EL1 - atm.EL0) * h
    n = int(3 * sy) + 1
    k = np.exp(-.5 * (np.arange(-n, n + 1) / sy) ** 2); k /= k.sum()
    p = np.pad(a, ((n, n), (0, 0), (0, 0)), mode="edge")
    return sum(k[i] * p[i:i + h] for i in range(2 * n + 1))


def _grow(a, w, rows):
    """Bilinear upsample of selected output rows (rows as fraction of height)."""
    h0, w0 = a.shape[:2]
    y = np.clip(rows * h0 - .5, 0, h0 - 1); i = np.minimum(y.astype(int), h0 - 2); f = (y - i)[:, None, None]
    r = a[i] * (1 - f) + a[i + 1] * f
    x = (np.arange(w) + .5) / w * w0 - .5; j = np.floor(x).astype(int); g = (x - j)[None, :, None]
    return r[:, j % w0] * (1 - g) + r[:, (j + 1) % w0] * g


def photo(pid, width=8192):
    """(detail exr path, low array, meta). Slow once, then cached."""
    base = os.path.join(OUT, f"{pid}_{width}_v{VERSION}")
    if os.path.exists(base + ".json"):
        return base + ".exr", np.load(base + ".npy"), json.load(open(base + ".json"))
    hi = os.path.join(PH, "hdris_hi", pid + ".hdr")
    lo = os.path.join(PH, "hdris", pid + ".hdr"); has = os.path.exists
    if not has(hi) and not has(lo):
        raise FileNotFoundError(f"sky photograph {pid} is missing: run python3 World/sky_fetch.py")
    img = read_hdr(hi if has(hi) and (width > 2048 or not has(lo)) else lo)[::-1]   # row 0 = nadir
    H, W = img.shape[:2]
    w = min(width, W); h = int(round(w * (atm.EL1 - atm.EL0) / 360))
    # Resample rows so the horizon of the dome is the top of the photograph's treeline.
    _, el = atm.dome_dirs(w, h); eld = np.degrees(el); h0 = PHOTO[pid]["h0"]
    src = h0 + np.maximum(eld, 0) * (90 - h0) / 90
    y = np.clip((src + 90) / 180 * H - .5, 0, H - 1.001); i = y.astype(int); f = (y - i)[:, None, None].astype(np.float32)
    if w < W:
        k = W // w; img = img[:, :w * k].reshape(H, w, k, 3).mean(2)
    out = np.empty((h, w, 3), np.float32)
    for a in range(0, h, 256):
        s = slice(a, a + 256); out[s] = img[i[s]] * (1 - f[s]) + img[i[s] + 1] * f[s]
    del img
    small = _shrink(out, 512, 136); L = small @ LUM
    night = pid == "rogland_clear_night"
    u0, e0 = .5, 40.0
    if not night:
        m = L * (np.arange(136)[:, None] > 8)
        yy, xx = np.unravel_index(m.argmax(), m.shape); u0, e0 = (xx + .5) / 512, float(atm.EL0 + (yy + .5) / 136 * 96)
    cap = np.percentile(L, 99.0)
    small *= np.minimum(1, cap / np.maximum(L, 1e-9))[..., None]     # the disc itself is the lamp's job
    low = np.maximum(_blur(small, 6.0), 1e-5)
    floor = low[20:].min(1, keepdims=True) if night else None
    for a in range(0, h, 256):
        s = slice(a, a + 256); r = (np.arange(h)[s] + .5) / h
        B = _grow(low, w, r).astype(np.float32)
        if night:
            # Stars and Milky Way: everything above a smooth floor, light pollution removed, thinning towards the horizon.
            d = out[s] / np.maximum(B @ LUM, 1e-6)[..., None]
            lum = d @ LUM
            fine = .3 * np.clip(lum - 1.1, 0, 1.5) + np.maximum(lum - 2.6, 0)
            tint = d / np.maximum(lum, 1e-3)[..., None]; tint = 1 + (tint / np.maximum(tint.max(-1, keepdims=True), 1e-3) - 1) * .5
            fade = np.clip(np.sin(np.radians(np.maximum(eld[s], 0))) * 2.2, 0, 1)[:, None, None] ** .7
            out[s] = np.minimum(fine[..., None] * tint, 60) * fade
        else:
            d = out[s] / B
            az = ((np.arange(w) + .5) / w - u0) * 360; az = (az + 180) % 360 - 180
            sep = np.hypot(az[None] * np.cos(np.radians(eld[s]))[:, None], eld[s][:, None] - e0)
            keep = np.clip((sep - 3) / 9, 0, 1)[..., None] ** 1.5       # no second sun glare inside the detail
            out[s] = 1 + (np.clip(d, .2, 3.2) - 1) * keep
    write_exr(base + ".exr", out)
    if night:
        band = np.maximum(low @ LUM / np.maximum(np.median(low[20:] @ LUM), 1e-6) - 1.05, 0)
        low = np.repeat(band[..., None], 3, 2)
    np.save(base + ".npy", low.astype(np.float32))
    meta = {"u0": float(u0), "e0": float(e0), "w": w, "h": h}
    json.dump(meta, open(base + ".json", "w"))
    return base + ".exr", low, meta


# ---------------------------------------------------------------- choice of sky

def pick(state):
    """Photograph and how it is used. mode 'air': computed sky carrying photographed cirrus. mode 'photo': colours and clouds both photographed."""
    wx = state["weather"]
    alt = state["sun"]["alt_deg"] if state["sun"]["alt_deg"] > -7 else state["moon"]["alt_deg"]
    low = -7 < alt < 11
    if wx in ("clear", "haze", "dust"):
        return dict(pid="qwantani_sunset_puresky", mode="air", detail={"clear": 1.35, "haze": .7, "dust": .2}[wx], warm=low)
    if wx in ("broken", "recent_rain", "shower", "snow_shower"):
        return dict(pid="belfast_sunset_puresky" if low else "approaching_storm", mode="photo", detail=1.0)
    if wx == "cloudy":
        return dict(pid="belfast_sunset_puresky" if low else "kloofendal_overcast_puresky", mode="photo", detail=1.0)
    if wx == "storm":
        return dict(pid="kloofendal_overcast_puresky", mode="photo", detail=1.5)
    return dict(pid="kloofendal_overcast_puresky" if wx in ("overcast", "rain", "drizzle", "heavy_rain") else "snow_field_2_puresky", mode="photo",
                detail={"overcast": 1.6, "rain": 1.2, "drizzle": 1.2, "heavy_rain": .7, "snow": .55, "mist": .35}[wx])


def _lum(c):
    return float(np.asarray(c) @ LUM)


def cook(state, width=8192):
    """Returns everything the renderer needs. Values are pre-exposed."""
    k = state["exposure"]["multiplier"]
    p, sun, moon = profile(state["slug"]), state["sun"], state["moon"]
    c = pick(state); path, plow, meta = photo(c["pid"], width)
    wb = atm.white_balance(state["white_balance_k"])
    h, w = 136, 512
    az, el = atm.dome_dirs(w, h); eld = np.degrees(el)
    use_moon = sun["alt_deg"] < -7 and moon["klux_open"] > 0
    body = moon if use_moon else sun

    # Clear air, sun and moon, in kcd/m2.
    air = np.zeros((h, w, 3))
    if sun["alt_deg"] > -14:
        air = atm.sky_dome(state, sun["dir"], w, h)
        if sun["alt_deg"] < 1:                      # twilight level from the almanac fit, colour from the march
            e = _lum(atm.irradiance(air)); f = smooth(1, -3, sun["alt_deg"])
            air *= 1 + f * (state["clear_klux"] / max(e, 1e-9) - 1)
            g = air @ LUM                           # three wavelengths leave twilight slightly magenta
            air[..., 1] = np.maximum(air[..., 1], (1 - .9 * f) * air[..., 1] + .9 * f * np.sqrt(np.maximum(air[..., 0] * air[..., 2], 0)) * .97)
            air *= (g / np.maximum(air @ LUM, 1e-12))[..., None]
    if moon["klux_open"] > 0:
        air += atm.sky_dome(state, moon["dir"], w, h) * (moon["klux_open"] / atm.SUN_KLUX) * np.array([.86, .97, 1.16])
    air *= wb
    if use_moon:
        air = .55 * air + .45 * (air @ LUM)[..., None] * np.array([.9, 1.0, 1.15])
    if c["mode"] == "air":
        low = air
    else:
        # Turn the photograph to the real azimuth and slide its glow to the real elevation.
        shift = int(round((math.atan2(body["dir"][0], body["dir"][1]) / (2 * math.pi) + .5 - meta["u0"]) * w))
        e1 = float(np.clip(body["alt_deg"], 1.5, 70)); e0 = max(1.5, meta["e0"])
        e1 = float(np.clip(e1, e0 * .45, e0 * 2.2))
        ye = np.interp(eld, [-6, 0, e1, 90], [-6, 0, e0, 90])
        yi = np.clip((ye - atm.EL0) / (atm.EL1 - atm.EL0) * h - .5, 0, h - 1.001); i = yi.astype(int); f = (yi - i)[:, None, None]
        low = np.roll(plow[i] * (1 - f) + plow[i + 1] * f, shift, 1).astype(float)
        eph, ea = atm.irradiance(low), atm.irradiance(air)
        if state["cover"] > .9:                     # closed cloud carries the colour of the light above it, mostly washed out
            low = (low @ LUM)[..., None] * (1 + .45 * (low / np.maximum(low @ LUM, 1e-9)[..., None] - 1))
            eph = atm.irradiance(low)
        tint = ea / max(_lum(ea), 1e-12); cast = eph / _lum(eph)
        blue = smooth(4, -3, sun["alt_deg"]) if not use_moon else 1.0
        low *= 1 + (.75 * blue + .1) * (tint / cast - 1)
        direct = _lum(sun["klux"]) * max(0, sun["dir"][2])
        target = max(state["ambient_klux"] - direct, .4 * state["ambient_klux"]) + moon["klux_open"] * .13
        low *= target / _lum(eph)
    low = np.maximum(low, 0) * k

    # Night light that is not the sun or moon, in display units at the place's night exposure.
    ng = 2 ** (state["exposure"]["night_ev"] - state["exposure"]["ev100"])
    dark = smooth(-3, -12, sun["alt_deg"])
    up = np.exp(-np.maximum(eld, 0) / 11)
    low += dark * ng * (.015 + .017 * np.exp(-np.maximum(eld, 0) / 18))[:, None, None] * np.array([.55, .9, 1.4])
    for q in state["glow"]:
        d = (az - q["az"] + math.pi) % (2 * math.pi) - math.pi
        low += (q["strength"] * ng) * (up * .85 + .15 * state["cover"])[:, None, None] * np.exp(-.5 * (d / q["width"]) ** 2)[None, :, None] * np.array(q["color"])

    # Distance hides cloud structure near the horizon.
    vis = state["fog"]["visibility_m"]
    base = 8500 if c["mode"] == "air" else max(400, state["clouds"][0]["base_m"])
    path_m = np.minimum(base / np.maximum(np.sin(el), .004), 160e3)
    alpha = c["detail"] * np.exp(-path_m / (vis * (3.2 if c["mode"] == "air" else 2.2)))
    if vis < 9000:                                  # fog is between us and the cloud: horizon and cloud base run together
        hz = low[eld > 1][:6].mean((0, 1)) * .5 + low.mean((0, 1)) * .5
        t = np.exp(-np.minimum(state["fog"]["height_m"] / np.maximum(np.sin(el), .01), 60e3) * 3.912 / vis * .6)[:, None, None]
        low = low * t + hz * (1 - t)
        alpha = alpha * t[:, 0, 0]
    horizon = low[(eld > .4) & (eld < 3.0)].mean(0)
    below = eld < 0
    alb = np.array(state["ground_albedo"]); g = low[~below][:3].mean(0)
    f = np.clip(-eld[below] / 5 - .3, 0, 1)[:, None, None]
    low[below] = g * (1 - f) + g * alb * 1.6 * f
    img = np.dstack([low, np.repeat(alpha[:, None], w, 1)])
    key = hashlib.sha1(json.dumps([VERSION, width, state["slug"], state["when"], state["weather"], state["seed"], state["north_deg"], state["exposure"]["ev100"]]).encode()).hexdigest()[:12]
    lowp = os.path.join(OUT, f"low_{state['slug']}_{key}.exr"); write_exr(lowp, img)
    out = {"low": lowp, "detail": path, "meta": meta, "pick": c, "body_az": math.atan2(body["dir"][0], body["dir"][1]), "wb": wb.tolist(), "horizon_mean": horizon.mean(0).tolist(),
           "irradiance": atm.irradiance(low).tolist(), "stars": None, "image": img}
    if state["stars"]["visibility"] > .01:
        out["stars"] = photo("rogland_clear_night", width)[0]
    return out
