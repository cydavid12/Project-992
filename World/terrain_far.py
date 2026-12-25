"""Middle and far mountains: any macro Field is eroded again at the scale the eye resolves (about 6 m), snow, scree and plants are laid on the
result, and it is stored as a view-dependent mesh plus three image maps. numpy only, except material() and build(). See TERRAIN_API.md, section 5."""
import hashlib, os, struct, zlib
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from terrain_core import TAU, Drainage, rand2, relax, smooth, upsample
from terrain_mesh import Frame, MeshData, adaptive_grid

VERSION = 1
F = np.float32
THREADS = int(os.environ.get("P992_TERRAIN_THREADS", min(4, os.cpu_count() or 1)))
# cut: strength of new side valleys. gully: relief of ribs and couloirs per metre of their width. crag: metres of broken rock. beds: (thickness, share, dip).
# steep: general slope of the walls (rise/run). table: height quantile above which summits are planed flat. layer: how plainly thin beds show.
# rock: slope (rise/run) where bare rock starts and is complete. hold: slope that still holds snow. veg: (upper limit m, band m, density). fan: talus at the foot of walls.
_R = dict(cut=.30, gully=.17, crag=25., bend=.55, beds=((74, .55, .10), (24, .45, .10)), rock=(.72, 1.02), hold=1.28, veg=(900, 350, .7), fan=.7, dust=.58, tone=.22, wls=(190, 96, 48, 26, 13), steep=1.12, table=None, layer=.8, horn=22.)
REGIONS = {
    "alpine": dict(_R),
    "norway": dict(_R, gully=.19, crag=30., beds=((150, .55, .05), (46, .30, .16)), rock=(.66, .95), hold=1.30, veg=(330, 200, .7), tone=.12, steep=1.22, layer=.15),
    "granite": dict(_R, gully=.13, crag=28., beds=((230, .6, .03),), rock=(.7, 1.05), hold=.85, veg=(1500, 500, .8), tone=.10, steep=1.5, layer=.1),
    "iceland": dict(_R, cut=.26, gully=.15, crag=17., bend=.12, beds=((58, 1.1, .02), (19, .75, .02)), rock=(.60, .85), hold=.85, veg=(420, 260, .95), fan=1., dust=.15, tone=.34, steep=.95, table=.8, layer=1., horn=6.),
    "limestone": dict(_R, cut=.24, gully=.14, crag=18., bend=.3, beds=((62, .85, .06), (19, .6, .06)), rock=(.70, .98), hold=.8, veg=(1150, 400, 1.5), tone=.20, steep=1.15, layer=.7),
    "desert": dict(_R, cut=.42, gully=.24, crag=11., bend=.35, beds=((38, .55, .22), (13, .4, .22)), rock=(.38, .75), hold=.7, veg=(0, 1, 0.), fan=.8, tone=.38, steep=.78, layer=1., horn=10.),
}
REGION_OF = {"alpine": "alpine", "norway": "norway", "iceland": "iceland", "lava": "iceland", "limestone": "limestone", "desert": "desert", "snow": "alpine",
             "tropical": "limestone", "floating": "limestone", "urban": "alpine"}


def sea_level(field, style, sea="auto"):
    """Coastal styles whose field goes well below zero stand in the sea; everything else is dry land."""
    return sea if sea != "auto" else 0. if style in ("norway", "iceland", "lava", "limestone", "tropical") and float(np.min(field.z)) < -15 else None


def cache_dir():
    d = os.environ.get("P992_TERRAIN_CACHE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cache", "terrain_far")
    os.makedirs(d, exist_ok=True); return os.path.abspath(d)


# ------------------------------------------------------------------ raster helpers (float32)
def sst(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def pool(z, f, op="mean"):
    ny, nx = (s // f * f for s in z.shape); q = z[:ny, :nx].reshape(ny // f, f, nx // f, f)
    return q.max((1, 3)) if op == "max" else q.mean((1, 3), dtype=F)


def _bilin(a, v, u):
    j = np.clip(v.astype(np.int64), 0, a.shape[0] - 2); i = np.clip(u.astype(np.int64), 0, a.shape[1] - 2); v = np.clip(v - j, 0, 1); u = np.clip(u - i, 0, 1)
    return (a[j, i] * (1 - u) + a[j, i + 1] * u) * (1 - v) + (a[j + 1, i] * (1 - u) + a[j + 1, i + 1] * u) * v


def grow(a, f, shape):
    """Cubic enlargement of a pooled raster back to `shape` (cell centres kept)."""
    ny, nx = shape; p = np.pad(a, 2, mode="edge")

    def ax(m, n):
        t = (np.arange(n) + .5) / f - .5 + 2; i = np.clip(t.astype(int), 1, m - 3); s = (t - i).astype(F)
        return i, ((1 - s) ** 3 / 6, (3 * s ** 3 - 6 * s * s + 4) / 6, (-3 * s ** 3 + 3 * s * s + 3 * s + 1) / 6, s ** 3 / 6)
    i, w = ax(p.shape[0], ny); r = sum(p[i + k - 1] * w[k][:, None] for k in range(4))
    i, w = ax(p.shape[1], nx); return sum(r[:, i + k - 1] * w[k] for k in range(4)).astype(F)


def low(z, f):
    return grow(pool(z, f), f, z.shape)


def soft(z, n=1):
    for _ in range(n):
        p = np.pad(z, 1, mode="edge"); z = (p[:-2, 1:-1] + 2 * p[1:-1, 1:-1] + p[2:, 1:-1]) * F(.25); p = np.pad(z, ((0, 0), (1, 1)), mode="edge"); z = (p[:, :-2] + 2 * p[:, 1:-1] + p[:, 2:]) * F(.25)
    return z


def slopes(z, c):
    gy, gx = np.gradient(z, F(c)); return gx, gy


def noise_tile(n, wl, seed, slope=1.9, aniso=1.0):
    """Periodic noise, unit deviation; wl = largest wavelength in cells; aniso > 1 stretches it along x."""
    r = np.random.default_rng(seed); fy = np.fft.fftfreq(n)[:, None]; fx = np.fft.rfftfreq(n)[None] * aniso; f = np.hypot(fx, fy); f[0, 0] = 1
    A = f ** -slope * (f > .7 / wl) * np.exp(-(f / .35) ** 4); A[0, 0] = 0
    z = np.fft.irfft2(np.fft.rfft2(r.standard_normal((n, n))) * A, (n, n)); return (z / z.std()).astype(F)


def facet_tile(n, k, seed, tilt=.8):
    """Periodic joint blocks, k per tile: every block has its own tilted face and height."""
    u = (np.arange(n) + .5) * k / n; X, Y = np.meshgrid(u, u); ix, iy = np.floor(X).astype(int), np.floor(Y).astype(int); X, Y = (X - ix).astype(F), (Y - iy).astype(F)
    g = np.random.default_rng(seed).random((6, k, k)).astype(F); f1 = np.full(X.shape, 9, F); f2 = f1.copy(); h = np.zeros(X.shape, F)
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            a, b = (iy + j) % k, (ix + i) % k; px, py = X - i - g[0][a, b], Y - j - g[1][a, b]; d = np.hypot(px, py)
            v = (g[2][a, b] - .5) * .7 + tilt * g[3][a, b] * (np.cos(TAU * g[4][a, b]) * px + np.sin(TAU * g[4][a, b]) * py); m = d < f1
            f2 = np.where(m, f1, np.minimum(f2, d)); f1 = np.where(m, d, f1); h = np.where(m, v, h)
    return h - F(.3) * (1 - sst(0, .12, f2 - f1))


def spread(t, shape, roll=(0, 0)):
    n = t.shape[0]; return t[np.ix_((np.arange(shape[0]) + roll[0]) % n, (np.arange(shape[1]) + roll[1]) % n)]


# ------------------------------------------------------------------ erosion
def side_valleys(z, c, sea, trunk, k, steps, seed):
    """River incision of the slopes between the main valleys. The main valleys (more than `trunk` m2 upstream) stay as the scene shaped them."""
    rng = np.random.default_rng(seed); out = z <= sea; rim = np.ones(z.shape, bool); rim[1:-1, 1:-1] = False
    out |= rim & (z <= np.quantile(z[rim], .12)); fix = out            # only the low parts of the map edge drain, or the edge would be left standing as a wall
    for s in range(steps):
        d = Drainage(z, fix, c, rng)
        if s == 0:
            fix = out | (d.area.reshape(z.shape) > trunk)
            d = Drainage(z, fix, c, rng)
        f = k * (d.area / 1e6) ** .5 / (d.dist / 1000); q = z.ravel().copy()
        for lv in d.levels:
            r = d.rec[lv]; v = (q[lv] + f[lv] * q[r]) / (1 + f[lv]); q[lv] = np.minimum(q[lv], v)
        z = q.reshape(z.shape)
    return z


def ribs(z, c, wls, amp, mask, seed, steep=1.1):
    """Ribs and couloirs that run down the fall line and branch from one octave to the next; sharp crests, sharper with every octave."""
    ny, nx = z.shape; patch = noise_tile(1024, 420 / c, seed + 90, 1.4)
    for o, wl in enumerate(wls):
        if wl < 3.2 * c:
            break
        gx, gy = slopes(low(z, max(2, int(wl / 5 / c))), c); s = np.hypot(gx, gy) + F(1e-6); act = np.minimum(s, 1.5) * sst(.26 * steep, .74 * steep, s) * mask; sx, sy = -gy / s, gx / s
        S = wl * 1.3 / c; m = int(max(ny, nx) / S) + 4; R = np.random.default_rng(seed + o).random((2, m, m)).astype(F) * F(.7) + F(.15); A = np.random.default_rng(seed + 50 + o).random((m, m)).astype(F) * F(.7) + F(.65)
        uy, ux = ((np.arange(n) / S + 1).astype(F) for n in (ny, nx)); jy, jx = uy.astype(int), ux.astype(int); wy, wx = uy - jy, ux - jx

        def work(a):
            b = slice(a, min(a + 128, ny)); C = np.zeros((b.stop - a, nx), F); Q = C.copy(); W = C + F(1e-6); H = C.copy(); SX, SY = sx[b], sy[b]
            if not act[b].any():
                return
            for j in (-1, 0, 1):
                for i in (-1, 0, 1):
                    e = np.ix_(jy[b] + j, jx + i); px = wx[None] - i - R[0][e]; py = wy[b][:, None] - j - R[1][e]
                    g = np.maximum(0, 1 - (px * px + py * py) * F(1 / 1.35)) ** 3; ph = F(TAU * 1.3) * (px * SX + py * SY); C += g * np.cos(ph); Q += g * np.sin(ph); W += g; H += g * A[e]
            C /= W; Q /= W; M = np.sqrt(C * C + Q * Q) + F(1e-6); tri = 1 - F(2 / np.pi) * np.abs(np.arctan2(Q, C))
            z[b] += F(amp * wl * (1., .85, .62, .45, .4)[min(o, 4)]) * act[b] * var[b] * (H / W) * np.minimum(M * F(1.5), 1) * (F(.6) * tri + F(.4) * C / M)
        var = (F(.72) + F(.42) * spread(patch, z.shape, (137 * o, 389 * o))).clip(.12, 1.5)
        with ThreadPoolExecutor(THREADS) as pool_:
            list(pool_.map(work, range(0, ny, 128)))
    return z


def beds(z, c, spacing, share, dip, w, warp, seed, bend=.55):
    """Hard layers stand as cliffs, soft ones lie back as ledges. Returns height and a tone per layer."""
    ny, nx = z.shape; a = seed * 1.7; t = (z + F(dip * c) * (np.arange(nx, dtype=F) * F(np.cos(a)) + np.arange(ny, dtype=F)[:, None] * F(np.sin(a))) + F(bend * spacing) * warp) / F(spacing)
    i = np.floor(t); f = t - i; k = i.astype(int); k0 = k.min(); tab = lambda s: rand2(np.arange(k.max() - k0 + 2), 0 * np.arange(k.max() - k0 + 2), seed + s).astype(F)[k - k0]
    h = F(.22) + F(.2) * tab(1); v = F(.55) + F(.25) * tab(2); g = np.where(f < h, f / h * v, v + (f - h) * (1 - v) / (1 - h))
    return z + (g - f) * F(spacing * share) * w, tab(3)


def refine(field, region="alpine", seed=0, texels=4096, sea=None):
    """Returns Z (float32 raster, metres), its cell size, and rasters fan (talus 0..1) and tone (0..1). Cell centres start at the field corner."""
    p = {**REGIONS["alpine"], **(REGIONS[region] if isinstance(region, str) else region)}; z = np.asarray(field.z, float); c = field.cell; sea = -1e6 if sea is None else sea
    ext = max(field.size); f = max(1, int(round(ext / c / 800)))
    if f > 1:
        z = z[::f, ::f]; c *= f
    if p["table"]:
        top = np.quantile(z[z > max(sea, z.min()) + 60], p["table"]); top = top + 60 * noise_tile(1024, 3000 / c, seed + 8)[:z.shape[0], :z.shape[1]]; z = np.where(z > top, top + .32 * (z - top), z)
    cap = p["steep"] * (1 + .25 * np.tanh(spread(noise_tile(1024, 1400 / c, seed + 9), z.shape))); z = relax(z, c, cap, 70)[0]; z = np.minimum(z, soft(z, 4) + F(p["horn"]))       # rock falls until the walls stand at their general slope
    z = side_valleys(z, c, sea, 2.5e6, p["cut"], 3, seed)
    for _ in range(3):                                             # single-cell notches of the flow tree
        z = z * .7 + soft(z.astype(F)) * .3
    # talus: concave feet of walls fill up to an even, gentler fan
    z = z.astype(F); wide = soft(z, 14); gx, gy = slopes(wide, c); s = np.hypot(gx, gy); fan = sst(.02, .16, (wide - z) / c) * sst(.22, .45, s) * sst(1.15, .75, s) * F(p["fan"]); z = z + fan * F(.75) * np.maximum(wide - z, 0)
    c2 = ext / texels; sh = tuple(int(round(k / c2)) + 1 for k in field.size)[::-1]; Z = upsample(z, sh).astype(F); fan = upsample(fan, sh).astype(F).clip(0, 1); land = sst(sea - 2, sea + 25, Z)
    nt = 2048 if c2 < 4 else 1024; T1 = noise_tile(nt, 300 / c2, seed + 1); T2 = noise_tile(nt, 60 / c2, seed + 2); warp = spread(T1, sh); fine = spread(T2, sh, (311, 97))
    Z += F(9) * warp * land * (1 - fan)
    Z = ribs(Z, c2, p["wls"], p["gully"], land * (1 - F(.75) * fan) * (1 + F(.22) * spread(T1, sh, (500, 211))).clip(.3, 1.7), seed + 10, p["steep"])
    tone = np.full(sh, .5, F); gx, gy = slopes(low(Z, 6), c2); s = np.hypot(gx, gy)
    for n, (sp, share, dip) in enumerate(p["beds"]):
        w = sst(.38, .7, s) * land * (1 - fan) * (F(.75) + F(.25) * spread(T1, sh, (130 + 400 * n, 640)).clip(-1.5, 1)); Z, t = beds(Z, c2, sp, share, dip, w, spread(T1, sh, (700, 77 * n)) * F(.6) + fine * F(.12), seed + 20 + n, p["bend"]); tone += (t - F(.5)) * F(.75 if n == 0 else .45)
    gx, gy = slopes(soft(Z, 3), c2); s = np.hypot(gx, gy); rough = sst(.58 * p["steep"], .98 * p["steep"], s) * land * (1 - fan)
    for n, wl in enumerate((170, 84, 42, 24, 12)):
        if wl < 3.2 * c2:
            continue
        k = max(2, int(1024 * c2 / wl)); Z += rough * F(p["crag"] * (1.9, 1., .6, .33, .17)[n]) * spread(facet_tile(1024, k, seed + 30 + n), sh, (171 * n, 455 * n))
    return Z, c2, fan, tone, fine, warp


def cover(Z, c, fan, tone, fine, warp, region, snow=None, sea=None):
    """Snow, rock and plants by slope, hollow, wind and height. Snow fills and smooths what it covers. Returns Z, masks (ny, nx, 4) uint8."""
    sea = -1e6 if sea is None else sea
    p = {**REGIONS["alpine"], **(REGIONS[region] if isinstance(region, str) else region)}
    Zs = soft(Z, 1); gx, gy = slopes(Zs, c); s1 = np.hypot(gx, gy); wide = low(Z, 5); hx, hy = slopes(wide, c); s2 = np.hypot(hx, hy); hollow = ((wide - Zs) / F(6.)).clip(-1.2, 1.2); big = ((low(Z, 20) - Z) / F(35.)).clip(-1, 1)
    s = F(.6) * s1 + F(.4) * s2; sl = F(.85) * s1 + F(.15) * s2; rock = sst(p["rock"][0], p["rock"][1], s + F(.10) * fine - F(.12) * hollow + F(.05) * warp) * (1 - F(.8) * fan)
    lim, band, dens = p["veg"]; veg = F(dens) * sst(lim + band * .5, lim - band * .5, Z + F(.28 * band) * (warp - fine) - F(.4 * band) * big) * sst(1.0, .62, sl + F(.08) * fine) * (F(.62) + F(.38) * sst(-1.1, .5, warp + F(.6) * fine + F(.8) * big)) * (1 - F(.55) * fan) * sst(sea + 1, sea + 9, Z)
    sn = np.zeros(Z.shape, F); sn_s = F(.5) * s1 + F(.5) * s2; field_ = low(noise_tile(1024, 900 / c, 77)[np.ix_(np.arange(Z.shape[0]) % 1024, np.arange(Z.shape[1]) % 1024)], 4).clip(-1.6, 1.6)          # whole faces swept bare or plastered
    if snow:
        a = snow["a"]; wind = (hx * F(np.cos(a)) + hy * F(np.sin(a))).clip(-1.2, 1.2)                # > 0: the slope faces the wind
        have = sst(-.5, .5, (Z - F(snow["line"])) / F(snow["band"]) + F(.35) * warp + F(.3) * hollow + F(.2) * fine)
        keep = F(p["hold"] + .40 * smooth(.2, 1., snow["depth"])) + F(.34) * hollow + F(.26) * big - F(.20) * wind + F(.07) * fine + F(.05) * warp + F(.20) * field_; sn = have * (F(1 - p["dust"]) * sst(.12, -.12, sn_s - keep) + F(p["dust"]) * sst(.75, -.1, sn_s - keep + F(.16) * fine)) * sst(sea + .5, sea + 4, Z)
        g = sst(.5, .95, sn) * F(.85); Z = Z * (1 - g) + soft(Z, 5) * g + sn * F(min(snow["depth"], 2.)) * (1 + F(.35) * fine)
    Z = Z.astype(F); A = (tone + F(.11) * warp + F(.09) * fine + F(-.22) * hollow).clip(0, 1)
    return Z, np.stack([(q.clip(0, 1) * 255 + .5).astype(np.uint8) for q in (rock, sn, veg, A)], -1)


# ------------------------------------------------------------------ files
def write_png(path, a):
    ny, nx = a.shape[:2]; ch = a.shape[2] if a.ndim == 3 else 1; dep = 16 if a.dtype == np.uint16 else 8
    raw = a[::-1].astype(">u2" if dep == 16 else np.uint8).tobytes(); w = nx * ch * dep // 8; bp = ch * dep // 8            # Sub filter: helps smooth data, costs little
    b = np.frombuffer(raw, np.uint8).reshape(ny, w); f = b.copy(); f[:, bp:] = b[:, bp:] - b[:, :-bp]; data = np.c_[np.full(ny, 1, np.uint8), f].tobytes()
    ck = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d)); tmp = f"{path}.{os.getpid()}"
    with open(tmp, "wb") as h:
        h.write(b"\x89PNG\r\n\x1a\n" + ck(b"IHDR", struct.pack(">IIBBBBB", nx, ny, dep, {1: 0, 3: 2, 4: 6}[ch], 0, 0, 0)) + ck(b"IDAT", zlib.compress(data, 1)) + ck(b"IEND", b""))
    os.replace(tmp, path)


FACES = 520000                                                      # mesh budget: keeps the ring near 400 MB in a render
SPAN = 5.0                                                          # stored slope range, +- rise/run


class Far:
    """Baked far land: verts, faces, map file paths and the ground rectangle they cover."""
    def __init__(self, verts, faces, maps, rect, style, region):
        self.verts, self.faces, self.maps, self.rect, self.style, self.region = verts, faces, maps, rect, style, region; self._z = None

    def height(self, x, y):
        if self._z is None:
            self._z = np.load(self.maps["z"], mmap_mode="r")
        z = self._z; x0, y0, c = self.rect[:3]
        return _bilin(z, (np.asarray(y, float) - y0) / c, (np.asarray(x, float) - x0) / c)


def view_target(Z, c, x0, y0, eyes, inner=0., vis=.0034, sky=.0016, cmin=10., cmax=128.):
    """Cell size by what the viewer sees: about 8 pixels at 2560 px on visible slopes, half of that on skylines, coarse where hidden."""
    top = {}; q = Z
    for f in (4, 8, 16, 32):
        top[f * c] = q = pool(Z, 4, "max") if f == 4 else pool(q, 2, "max")
    ks = np.array(sorted(top)); nt = 2880; th = np.arange(nt) * TAU / nt; ny, nx = Z.shape; H = []; b0 = top[ks[0]]
    for ex, ey, ez in eyes:
        far = np.hypot(max(ex - x0, x0 + nx * c - ex), max(ey - y0, y0 + ny * c - ey)); r = np.geomspace(max(inner, 200.), far, 700); X = ex + np.cos(th)[:, None] * r; Y = ey + np.sin(th)[:, None] * r
        u, v = ((X - x0) / ks[0]).astype(int), ((Y - y0) / ks[0]).astype(int); ok = (u >= 0) & (v >= 0) & (u < b0.shape[1]) & (v < b0.shape[0]); e = np.where(ok, (b0[v.clip(0, b0.shape[0] - 1), u.clip(0, b0.shape[1] - 1)] - ez) / r, -1.)
        cm = np.maximum.accumulate(e, 1); H.append((r[0], np.log(r[1] / r[0]), cm, cm[:, -1]))

    def fn(x, y, rr):
        w = np.full(np.shape(x), cmax); k = ks[min(np.searchsorted(ks, rr * 1.2), len(ks) - 1)]; a = top[k]; zt = a[((y - y0) / k).astype(int).clip(0, a.shape[0] - 1), ((x - x0) / k).astype(int).clip(0, a.shape[1] - 1)]
        for (ex, ey, ez), (r0, dl, cm, sk) in zip(eyes, H):
            d = np.maximum(np.hypot(x - ex, y - ey), 1.); e = (zt - ez) / np.maximum(d - rr * .5, 1.); i = (np.arctan2(y - ey, x - ex) / TAU * nt).astype(int) % nt; j = (np.log(np.maximum(d - 1.6 * rr, r0) / r0) / dl).astype(int).clip(0, cm.shape[1] - 1)
            seen = (e > cm[i, j] - .0015) & (e > -.02); edge = seen & (e > sk[i] - .005)
            w = np.minimum(w, np.where(edge, np.clip(sky * d, cmin * .5, 48), np.where(seen, np.clip(vis * d, cmin, 64), cmax)))
        return w
    return fn


def bake(field, style="alpine", region=None, seed=0, snow=None, sea=None, eyes=None, texels=4096, inside=None, edge=None, floor=None, key="", mesh=True):
    """Erode, cover, mesh and store. inside(x, y) > 0 is far land (metres past the hole). edge(Z, X, Y) may bend the rim (called on a coarse grid; returns weight, height)."""
    region = region or REGION_OF[style]; p = REGIONS[region] if isinstance(region, str) else {**_R, **region}
    src = open(os.path.abspath(__file__), "rb").read() if VERSION else b""
    h = hashlib.sha1(repr([VERSION, zlib.crc32(src.split(b"# ------------------------------------------------------------------ Blender")[0]), style, sorted(p.items()), seed, sorted(snow.items()) if snow else None, sea, np.round(eyes, 2).tolist() if eyes is not None else None, texels, floor, key, field.x0, field.y0, field.cell, mesh]).encode() + np.asarray(field.z, F).tobytes()).hexdigest()[:20]
    b = os.path.join(cache_dir(), "far_" + h); maps = {k: f"{b}_{k}.{e}" for k, e in (("gx", "png"), ("gy", "png"), ("m", "png"), ("z", "npy"))}; done = b + ".npz"
    if not (os.path.exists(done) and all(os.path.exists(q) for q in maps.values())):
        Z, c, fan, tone, fine, warp = refine(field, p, seed, texels, sea); Z, M = cover(Z, c, fan, tone, fine, warp, p, snow, sea); ny, nx = Z.shape; x0, y0 = field.x0, field.y0
        if edge is not None:
            f = 8; X, Y = np.meshgrid(x0 + (np.arange(nx // f) + .5) * f * c, y0 + (np.arange(ny // f) + .5) * f * c); w, lo = (grow(q.astype(F), f, Z.shape) for q in edge(X, Y)); Z = Z * (1 - w) + np.minimum(Z, lo) * w - F(6)
        gx, gy = slopes(Z, c); enc = lambda g: ((g / F(2 * SPAN) + F(.5)).clip(0, 1) * 65535 + F(.5)).astype(np.uint16)
        write_png(maps["gx"], enc(gx)); write_png(maps["gy"], enc(gy)); write_png(maps["m"], M); np.save(maps["z"], Z); V = np.zeros((0, 3), F); A = [np.zeros((0, 4), int), np.zeros((0, 3), int)]
        if mesh:
            eyes = np.asarray(eyes if eyes is not None else [[x0 + nx * c / 2, y0 + ny * c / 2, float(_bilin(Z, np.array([ny / 2.]), np.array([nx / 2.]))[0]) + 3]], float); hole = inside or (lambda x, y: np.full(np.shape(x), 1e6)); tgs = lambda k: view_target(Z, c, x0, y0, eyes, 900. if inside else 200., .0034 * k, .0016 * min(k, 1.5), 10. * k); root = 128.
            fl = -1e9 if floor is None else floor; Zt = pool(Z, 16, "max"); up = lambda x, y, r: Zt[((y - y0) / (16 * c)).astype(int).clip(0, Zt.shape[0] - 1), ((x - x0) / (16 * c)).astype(int).clip(0, Zt.shape[1] - 1)] > fl
            k = 1.0
            for _ in range(3):                                      # keep to the face budget: coarser visible slopes first, skylines last
                tg = tgs(k)
                u, v, size, A = adaptive_grid(Frame(), x0, y0, root, int((nx - 1) * c // root), int((ny - 1) * c // root), lambda x, y, r: np.where(hole(x, y) > -300 - r, tg(x, y, r), root), 5, keep=lambda x, y, r: (hole(x, y) > -300 - r) & up(x, y, r))
                n = sum(map(len, A))
                if n < 1.1 * FACES:
                    break
                k *= 1.04 * (n / FACES) ** .6
            z = np.zeros(len(u)); lv = np.clip(np.round(np.log2(np.maximum(size / c, 1)) - .3), 0, 5).astype(int); q = Z
            for l in range(6):                                      # each vertex takes the mean of the ground it stands for
                k = lv == l; z[k] = _bilin(q, (v[k] - y0) / (c * 2 ** l) - .5 * (1 - .5 ** l), (u[k] - x0) / (c * 2 ** l) - .5 * (1 - .5 ** l)); q = pool(q, 2)
            V = np.c_[u, v, z].astype(F); ins = hole(u, v); A = [f[(ins[f] > -300).any(1)] for f in A]; use = np.zeros(len(V), bool)
            for f in A:
                use[f] = True
            n = np.cumsum(use) - 1; V = V[use]; A = [n[f] for f in A]
        tmp = f"{done}.{os.getpid()}.npz"; np.savez(tmp, v=V, q=A[0].astype(np.int32), t=A[1].astype(np.int32), rect=[x0, y0, c, nx, ny]); os.replace(tmp, done)
    with np.load(done) as d:
        return Far(d["v"], [d["q"], d["t"]], maps, d["rect"].tolist(), style, p)


# ------------------------------------------------------------------ Blender
def shade(nt, far, origin=(0, 0, 0)):
    """Adds the far look to a node tree (terrain_mat.NT). Returns colour, roughness and normal sockets."""
    import bpy, terrain_mat as TM
    x0, y0, c, nx, ny = far.rect; st = far.style; alb = {**TM._A, **TM.LOOK[st]}; tone, layer = far.region["tone"], far.region["layer"]; P = nt("ShaderNodeTexCoord", "Object")
    P = nt.v("ADD", P, tuple(float(q) for q in origin)); uv = nt("ShaderNodeVectorMath", 0, dict(operation="MULTIPLY_ADD"), _0=P, _1=(1 / (c * nx), 1 / (c * ny), 0), _2=(-x0 / (c * nx) + .5 / nx, -y0 / (c * ny) + .5 / ny, 0))

    def tex(k, interp="Linear"):
        im = bpy.data.images.load(far.maps[k], check_existing=True); im.colorspace_settings.name = "Non-Color"; im.alpha_mode = "CHANNEL_PACKED"
        return nt("ShaderNodeTexImage", None, dict(image=im, interpolation=interp, extension="EXTEND"), Vector=uv)
    gx, gy = (nt.mul(nt.sub(tex(k, "Cubic").outputs[0], .5), -2 * SPAN) for k in ("gx", "gy")); N = nt.v("NORMALIZE", nt("ShaderNodeCombineXYZ", 0, None, _0=gx, _1=gy, _2=1.0))
    m = tex("m"); s = nt("ShaderNodeSeparateColor", None, None, _0=m.outputs[0]); rock, snow, veg, A = *s.outputs[:3], m.outputs[1]
    dist = nt("ShaderNodeCameraData", 2); near = nt.ramp(dist, 2500, 9000, 1, .25)

    def noise(scale, det, seed, rough=.6, d=0.0):
        v = nt("ShaderNodeVectorMath", 0, dict(operation="MULTIPLY_ADD"), _0=P, _1=scale, _2=(seed * 7.3, seed * 3.1, seed * 1.7)); return nt("ShaderNodeTexNoise", 0, None, Vector=v, Scale=1.0, Detail=det, Roughness=rough, Distortion=d)
    n1 = noise((1 / 26, 1 / 26, 1 / 20), 5, 1, .7); n2 = noise((1 / 340, 1 / 340, 1 / 200), 3, 2); lay = noise((1 / 420, 1 / 420, 1 / 13), 3, 3, .65, .3); fall = noise((1 / 9, 1 / 9, 1 / 90), 3, 4, .6)
    # photographed rock at mountain scale: real fractures and ledges below the 6 m of the maps
    ra, rb = {**TM._L, **TM.SCANS.get(st, {})}["rock"]; I = {}
    for k, (q, size, turn) in enumerate(((ra, 95., .4), (rb, 330., -.5))):
        v = nt.scale(nt("ShaderNodeVectorRotate", 0, dict(rotation_type="Z_AXIS"), Vector=P, Angle=turn), 1 / size)
        I[k] = nt.sub(TM.image(nt, q, "h", v, True, True), TM.info(q + "_h.jpg")["mean"][0]), TM.grade(nt, TM.image(nt, q, "d", v, True, True), q + "_d.jpg", (1, 1, 1), .3)
    frac = nt.add(nt.mul(I[0][0], .8), I[1][0]); jit = nt.add(nt.mul(nt.sub(n1, .5), 1.2), nt.mul(frac, -1.0)); e = lambda a, w=1.0: nt.ramp(nt.add(a, nt.mul(jit, w)), .32, .68)
    # rock: beds, water streaks, weathering
    lo, hi = 1 - tone * 1.5, 1 + tone * 1.5; warm = (hi * 1.05, hi, hi * .93); cool = (lo * .97, lo, lo * 1.05)
    rk = nt.v("MULTIPLY", tuple(alb["rock"]), nt.col(A, cool, warm)); rk = nt.scale(rk, nt.mul(nt.ramp(lay, .33, .67, 1 - tone * layer, 1 + tone * layer), nt.ramp(fall, .32, .66, .74, 1.14))); rk = nt.v("MULTIPLY", nt.scale(rk, nt.ramp(n1, .3, .7, .88, 1.13)), nt.v("MULTIPLY", I[1][1], nt.col(near, (1, 1, 1), I[0][1])))
    if st in ("iceland", "lava"):
        rk = nt.col(nt.mul(nt.ramp(A, .62, .80), .45), rk, tuple(alb["rock"][i] * k for i, k in enumerate((2.5, 1.55, 1.25))))      # baked red soil between lava flows
    sc = nt.scale(tuple(alb["scree"]), nt.mul(nt.ramp(n1, .3, .7, .84, 1.16), nt.ramp(n2, .3, .7, .85, 1.12))) if False else nt.v("MULTIPLY", tuple(alb["scree"]), nt.col(n2, (.62, .63, .66), (1.36, 1.33, 1.28)))
    sc = nt.scale(sc, nt.ramp(n1, .3, .7, .84, 1.16)); col = nt.col(e(rock, .8), sc, rk)
    g = tuple(alb["grass"]); mo = tuple(alb["moss"]) if st in ("norway", "iceland", "lava") else g
    vg = nt.col(nt.ramp(nt.add(nt.mul(n2, .6), nt.mul(n1, .4)), .38, .62), tuple(k * .62 for k in g), (mo[0] * 1.2, mo[1] * .95, mo[2] * 1.1)); vf = e(veg, .9); col = nt.col(vf, col, nt.scale(vg, nt.ramp(n1, .32, .68, .62, 1.25)))
    sf = e(snow, .75); sw = nt.v("MULTIPLY", tuple(alb["snow"]), nt.col(n2, (.93, .95, .98), (1.03, 1.02, 1.0))); col = nt.col(sf, col, sw)
    # finer than the maps: joints and beds on rock, wind crust and slides on snow
    hr = nt.add(nt.add(nt.mul(nt.sub(n1, .5), 4.0), nt.add(nt.mul(I[0][0], 11.0), nt.mul(I[1][0], 34.0))), nt.add(nt.mul(lay, 2.4 * layer), nt.mul(fall, 2.2))); hs = nt.add(nt.add(nt.mul(nt.sub(n1, .5), 1.6), nt.mul(fall, .9)), nt.mul(I[1][0], 7.0)); rf = nt.mul(e(rock, .8), .75)
    H = nt.lerp(sf, nt.mul(hr, nt.add(rf, .25)), hs); B = nt("ShaderNodeBump", 0, None, Strength=nt.mul(near, .9), Distance=1.0, Height=H, Normal=N)
    return col, nt.lerp(sf, nt.lerp(vf, .88, .95), .62), B


def material(far, origin=(0, 0, 0)):
    import bpy, terrain_mat as TM
    name = f"P992_Terrain_{far.style}_far_{zlib.crc32(repr([far.maps['m'], tuple(origin)]).encode()):08x}"; old = bpy.data.materials.get(name)
    if old:
        return old
    mat = bpy.data.materials.new(name); mat.use_nodes = True; mat.node_tree.nodes.clear(); nt = TM.NT(mat.node_tree); c, r, n = shade(nt, far, origin)
    bs = nt("ShaderNodeBsdfPrincipled", 0, None, Base_Color=c, Roughness=r, Normal=n, Specular_IOR_Level=.25); nt("ShaderNodeOutputMaterial", None, None, Surface=bs); mat.displacement_method = "BUMP"; return mat


def build(collection, name, field, style="alpine", origin=(0, 0, 0), **k):
    """One standing object of far mountains around the eyes. For places whose far land does not ride with the car."""
    f = bake(field, style, **k); return MeshData(f.verts, f.faces).build(collection, name, material(f, origin), origin)


def add_haze(materials, visibility=30000., color=(.55, .66, .80), strength=1.0, height=1500.):
    """Distance haze for the far land, once only. When World/sky_blender has set up the scene's air, that haze is used and the other arguments are ignored;
    otherwise surfaces fade into `color` (scene-linear, times strength). Call it after the sky. A world with fog volume needs neither: pass nothing here."""
    import bpy, math, terrain_mat as TM
    if bpy.data.node_groups.get("P992_Sky_Haze"):
        import sky_blender
        return sky_blender.apply_haze(materials)                      # skips materials that already have it
    n = 0
    for m in materials:
        t = m.node_tree; out = t.get_output_node("ALL"); lk = out.inputs["Surface"].links
        if m.get("P992_far_haze") or not lk:
            continue
        nt = TM.NT(t); src = lk[0].from_socket; zz = nt("ShaderNodeSeparateXYZ", 2, None, _0=nt("ShaderNodeNewGeometry", 0)); thin = nt.m("EXPONENT", nt.mul(nt.m("MAXIMUM", zz, 0.), -.5 / height))
        f = nt.sub(1.0, nt.m("EXPONENT", nt.mul(nt.mul(nt("ShaderNodeCameraData", 2), thin), -math.log(50) / visibility))); f = nt.mul(f, nt("ShaderNodeLightPath", "Is Camera Ray"))
        t.links.new(nt("ShaderNodeMixShader", 0, None, _0=f, _1=src, _2=nt("ShaderNodeEmission", 0, None, Color=tuple(color), Strength=strength)), out.inputs["Surface"]); m["P992_far_haze"] = True; n += 1
    return n
