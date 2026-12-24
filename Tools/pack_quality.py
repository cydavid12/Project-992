"""Can the compression be seen? Used on every finished clip by pack_run.py, and to choose the bitrate in Effects/settings.json.

python3 Tools/pack_quality.py WORK_DIR [--rates 18 36 72 ...] [--clips rain ...] [--dither 1 2 4]     the measurement behind the defaults
It moves the stills in Handoff/renders like a drive (1 % growth a frame), adds new rain or snow in every picture, encodes them with the pipeline's own
encoder at the bits per pixel that a rate means at 2560x1664, and compares every picture with what went in. On Linux that is x265, not Apple's encoder.
"""
import argparse
import concurrent.futures as cf
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def _tiles(a, n):
    h, w = a.shape[0] // n, a.shape[1] // n
    return a[:h * n, :w * n].reshape(h, n, w, n).swapaxes(1, 2).reshape(h, w, n * n)


def _detail(a):
    """What a 3 x 3 average takes away: drops, grain, edges."""
    p = np.pad(a, 1, "edge")
    return a - sum(p[i:i + a.shape[0], j:j + a.shape[1]] for i in range(3) for j in range(3)) / 9


def compare(source, got):
    """Figures for one picture; both are luma in 10-bit code values, the source before dither if it is known.

    psnr    whole picture, dB          worst   the 1 % of 32 x 32 squares that came out worst, dB
    detail  share of the fine structure that is left in the busiest tenth of the squares (1 = all; smeared rain is far below)
    bands   per 1000 pairs of neighbouring 8 x 8 squares in smooth areas: steps of more than 1.5 of 1023 levels that the source does not have
    contours  the same with half a level: the outlines that 10 bits themselves leave in a slow gradient without dither
    blocks  how much larger the error's jump is across the coder's 8-pixel grid than elsewhere, in levels of 1023 (0 = no grid)
    """
    a, b = np.asarray(source, np.float32), np.asarray(got, np.float32)
    e, db = b - a, lambda v: 20 * np.log10(1023 / np.sqrt(np.maximum(v, 1e-3)))
    m = _tiles(e * e, 32).mean(-1)
    da, dn = (_tiles(_detail(x) ** 2, 32).sum(-1) for x in (a, b))
    busy = da >= max(np.quantile(da, .9), 4096)
    sa, sb = _tiles(a, 8), _tiles(b, 8)
    ma, mb, flat = sa.mean(-1), sb.mean(-1), sa.std(-1) < 2.5
    steps = fine = pairs = 0
    for ax in (0, 1):
        ok = np.logical_and(*(np.take(flat, range(k, flat.shape[ax] - 1 + k), ax) for k in (0, 1)))
        off = np.abs(np.diff(mb, axis=ax) - np.diff(ma, axis=ax))[ok]
        steps, fine = steps + int((off > 1.5).sum()), fine + int((off > .5).sum())
        pairs += int(ok.sum())
    j = np.abs(np.diff(e, axis=1)).mean(0)
    grid = np.arange(len(j)) % 8 == 7
    return dict(psnr=float(db((e * e).mean())), worst=float(db(np.quantile(m, .99))), detail=float(np.sqrt(dn[busy].sum() / da[busy].sum())) if busy.any() else 1.,
                bands=1000 * steps / pairs if pairs > 200 else 0., contours=1000 * fine / pairs if pairs > 200 else 0., blocks=float(j[grid].mean() - j[~grid].mean()))


def summary(figures):
    """Mean of the whole-picture figures, the worst picture for the others."""
    pick = dict(psnr=np.mean, worst=min, detail=min, bands=max, contours=max, blocks=max)
    return {k: round(float(f([x[k] for x in figures])), 3) for k, f in pick.items()}


def problems(s, limits):
    """Why a clip is not good enough, in words; empty when it is."""
    text = dict(psnr="differs from the rendered pictures", worst="has parts that differ visibly", detail="loses fine structure such as rain", bands="shows steps in smooth areas", blocks="shows the coder's squares")
    low = [k for k in ("psnr", "worst", "detail") if s[k] < limits[k]]
    return [f"{text[k]} ({k} {s[k]}, limit {limits[k]})" for k in low + [k for k in ("bands", "blocks") if s[k] > limits[k]]]


# ---------- the measurement ----------
W, H, COUNT = 960, 624, 45
CLIPS = {"rain": ("norway", "rain"), "city-rain": ("dubai", "rain"), "snow": ("swiss-alps", "snow"), "day": ("miami", None), "sky": ("norway", "sky"), "dusk": ("iceland", "sky"), "gradient": (None, None)}


def drops(rng, kind, w, h):
    """New streaks in every picture: in 1/30 s a drop falls farther than its own streak is long."""
    n, out = int(w * h * (.0045 if kind == "rain" else .0030)), np.zeros(w * h, np.float32)
    x, y, lean = rng.uniform(0, w, n), rng.uniform(-40, h, n), rng.normal(.12, .03, n)
    size = rng.pareto(3, n) + 1
    long, bright, wide = (size * 12, np.minimum(.035 * size, .3), .55) if kind == "rain" else (size * 2, np.minimum(.15 * size, .6), .9)
    for t in np.linspace(0, 1, 60 if kind == "rain" else 10):
        cy, cx = y + t * long, x + lean * t * long
        for d in (-1, 0, 1):
            i, j = np.floor(cx).astype(int) + d, np.floor(cy).astype(int)
            ok = (i >= 0) & (i < w) & (j >= 0) & (j < h)
            v = bright * np.exp(-((i + .5 - cx) / wide) ** 2) * np.minimum(long / (60 if kind == "rain" else 10), 1)
            np.add.at(out, (j * w + i)[ok], v[ok].astype(np.float32))
    return out.reshape(h, w, 1)


def moving(name):
    """Display values 0..1, one picture after the other."""
    from PIL import Image, ImageFilter
    still, extra = CLIPS[name]
    rng = np.random.default_rng(992)
    if still is None:                                     # night to dusk: 3 to 14 % brightness over the whole height, the hardest case for banding
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        for f in range(COUNT):
            g = .03 + .11 * ((y + .15 * x + 1.3 * f) / (H + .15 * W + 60)) ** 1.5
            yield np.stack([g * .8, g * .9, g * 1.25], -1)
        return
    im = np.asarray(Image.open(os.path.join(HERE, "..", "Handoff", "renders", still, "hero.jpg")).convert("RGB"), np.float32) / 255
    if name == "city-rain":
        im = im ** 1.7 * .6                               # the same street after dark
    h, w, _ = im.shape
    planes = [Image.fromarray(im[..., c]) for c in range(3)]
    if extra == "sky":                                    # the still is an 8-bit JPEG with steps of its own: keep only its broad light
        planes = [Image.fromarray(np.asarray(p)[:h * 3 // 10]).resize((w // 40, 8), Image.BOX).resize((w, h), Image.BICUBIC) for p in planes]
    for f in range(COUNT):
        s = 1 + .0075 * f                                 # source pixels per picture pixel: never enlarged, so it stays sharp
        at = (s, 0, (w - W * s) * .5, 0, s, (h - H * s) * .45)
        rgb = np.stack([np.asarray(p.transform((W, H), Image.AFFINE, at, Image.BICUBIC)) for p in planes], -1)
        if extra in ("rain", "snow"):
            rgb = rgb + drops(rng, extra, W, H) * (.35 + .65 * rgb.mean(-1, keepdims=True))
        yield np.clip(rgb, 0, 1)


def trial(job):
    """One clip at one rate: figures and the rate that came out."""
    import subprocess
    import pack_encode as enc
    name, rate, dither, work = job
    s, tools = enc.settings(), enc.find_tools(work)
    bpp = rate * 1e6 / (2560 * 1664 * 30)
    mbps = bpp * W * H * 30 / 1e6
    s["encode"].update(bitrate_mbps=mbps, maxrate_mbps=mbps * 4 / 3, bufsize_mbit=mbps * 2)
    path = os.path.join(work, f"{name}-{rate:g}-{dither:g}")
    lumas = []
    with open(path + ".log", "w") as log, open(path + ".yuv", "wb") as raw:
        e = enc.Encoder(tools, s, 30, W, H, path + ".mp4", log)
        for f, rgb in enumerate(moving(name)):
            data = enc.p010(rgb, f, dither)
            lumas.append(enc.luma(rgb))
            raw.write(data)
            e.write(data)
        e.finish()
    got = [compare(a, y) for a, (y, _) in zip(lumas, enc.decode(tools, path + ".mp4", 0, COUNT, W, H))]
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", path + ".mp4", "-f", "rawvideo", "-pix_fmt", "p010le", "-s", f"{W}x{H}", "-r", "30", "-i", path + ".yuv", "-lavfi",
                        "[0:v]format=yuv420p10le,settb=1/30,setpts=N[a];[1:v]format=yuv420p10le,settb=1/30,setpts=N[b];[a][b]ssim", "-f", "null", "-"], capture_output=True, text=True).stderr
    out = os.path.getsize(path + ".mp4") * 8 / (COUNT * W * H) * 2560 * 1664 * 30 / 1e6
    os.remove(path + ".yuv")
    return dict(clip=name, rate=rate, dither=dither, real=round(out, 1), ssim=float(r.split("SSIM Y:")[1].split()[0]) if "SSIM Y:" in r else None, **summary(got))


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("work")
    a.add_argument("--rates", type=float, nargs="+", default=[36, 60, 120, 180])
    a.add_argument("--clips", nargs="+", choices=CLIPS, default=list(CLIPS))
    a.add_argument("--dither", type=float, nargs="+", default=[1])
    a.add_argument("--jobs", type=int, default=2)
    a = a.parse_args()
    os.makedirs(a.work, exist_ok=True)
    with cf.ProcessPoolExecutor(a.jobs) as pool:
        for r in pool.map(trial, [(c, r, d, os.path.abspath(a.work)) for c in a.clips for d in a.dither for r in a.rates]):
            print("{clip:10} {rate:5g} Mb/s at 2560x1664 (came out {real:6.1f}) dither {dither:g}  PSNR {psnr:5.2f}  worst {worst:5.2f}  SSIM {ssim}  detail {detail:.3f}  bands {bands:6.2f}  contours {contours:6.2f}  blocks {blocks:.3f}".format(**r), flush=True)


if __name__ == "__main__":
    sys.exit(main())
