"""Temporal accumulation and upscaling of finished frames, offline, numpy only. Original code; no model, no service.

Reads what Tools/pack_render.py writes for each frame: a display-referred picture and an npz with depth, object index, camera and object
transforms. Every output pixel is followed through depth and exact motion into the neighbouring frames (past and future), where it gathers the
low-resolution samples that lie nearest to it. The camera is shifted by a sub-pixel amount per frame (render_cost.jitter), so the
neighbours hold detail the centre frame lacks. A neighbour counts only where it saw the same object at the same depth, and is
held inside the range of colours found around the pixel in the centre frame, so rain, reflections and moving shadows cannot smear.
"""
import os, sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Tools"))
from pack_interp import Frame, _move, _rays, _settle_wheels  # noqa: E402


def _median(im, rows=128):
    """3x3 median, strip by strip."""
    p = np.pad(im, 1, "edge"); h, w = im.shape; out = np.empty_like(im)
    def strip(a):
        b = min(h, a + rows)
        out[a:b] = np.partition(np.stack([p[a + j:b + j, i:w + i] for j in range(3) for i in range(3)]), 4, axis=0)[4]
    with ThreadPoolExecutor(4) as ex: list(ex.map(strip, range(0, h, rows)))
    return out


def _window(im, op):
    """3x3 minimum or maximum."""
    for ax in (0, 1):
        p = np.concatenate([np.take(im, [0], ax), im, np.take(im, [-1], ax)], ax)
        n = im.shape[ax]
        im = op(op(np.take(p, range(0, n), ax), np.take(p, range(1, n + 1), ax)), np.take(p, range(2, n + 2), ax))
    return im


def _mean3(im):
    for ax in (0, 1):
        p = np.concatenate([np.take(im, [0], ax), im, np.take(im, [-1], ax)], ax)
        n = im.shape[ax]
        im = (np.take(p, range(0, n), ax) + np.take(p, range(1, n + 1), ax) + np.take(p, range(2, n + 2), ax)) / 3
    return im


def _gather(im, u, v, sx, sy, sigma):
    """Samples of the 3x3 source pixels around (u, v), weighted by their distance in OUTPUT pixels. Returns colour and total weight."""
    h, w, _ = im.shape
    i, j = np.floor(u).astype(np.int32), np.floor(v).astype(np.int32)
    flat, out, tot = im.reshape(-1, 3), np.zeros(u.shape + (3,), "f4"), np.zeros(u.shape, "f4")
    gx = [np.exp(-.5 * ((i + a + .5 - u) * sx / sigma) ** 2).astype("f4") for a in (-1, 0, 1)]
    for b in (-1, 0, 1):
        gy = np.exp(-.5 * ((j + b + .5 - v) * sy / sigma) ** 2).astype("f4")
        row = np.clip(j + b, 0, h - 1) * w
        for a in (-1, 0, 1):
            g = gx[a + 1] * gy
            out += flat.take(row + np.clip(i + a, 0, w - 1), 0) * g[..., None]
            tot += g
    return out / np.maximum(tot, 1e-12)[..., None], tot


def base_projection(f, jit):
    """The frame's projection without its sub-pixel shift. jit is in source pixels, as given to the camera."""
    P = np.array(f.proj); P[0, 2] -= 2 * jit[0] / f.rgb.shape[1]; P[1, 2] -= 2 * jit[1] / f.rgb.shape[0]
    return P


def resolve(frames, centre, size, jitters=None, box=None, sigma=.5, slack=.25, sharpen=.5, rows=64, threads=4):
    """Picture of frames[centre] at size (w, h). frames: pack_interp.Frame in time order; jitters: one (x, y) each.

    box x0,y0,x1,y1 limits the output. sigma: width of the gathering kernel in output pixels; wider is steadier and softer.
    slack: how far beyond the centre frame's local colour range a neighbour may go, as a share of that range.
    """
    W, H = size; C = frames[centre]; h, w, _ = C.rgb.shape; sx, sy = W / w, H / h
    for f in frames:                                      # Cycles takes depth from one random ray: blurred edges are speckled without this
        if not getattr(f, "calm", False): f.z, f.k, f.calm = _median(f.z), _median(f.k), True
    jitters = jitters or [(0., 0.)] * len(frames)
    P = base_projection(C, jitters[centre])
    x0, y0, x1, y1 = box or (0, 0, W, H)
    lo, hi = _window(C.rgb, np.minimum), _window(C.rgb, np.maximum)
    m = _mean3(C.rgb); sd = np.sqrt(np.maximum(_mean3(C.rgb * C.rgb) - m * m, 0))
    lo, hi = np.maximum(lo, m - 1.5 * sd), np.minimum(hi, m + 1.5 * sd)
    pad = slack * (hi - lo) + 1 / 255; lo, hi = lo - pad, hi + pad
    jobs = []
    for n, f in enumerate(frames):
        if n != centre: _settle_wheels(C, f)
        shared = sorted(set(C.mats) & set(f.mats)); num = {q: i + 1 for i, q in enumerate(shared)}
        T = np.stack([np.linalg.inv(f.cam) @ C.cam] + [np.linalg.inv(f.cam) @ f.mats[q] @ np.linalg.inv(C.mats[q]) @ C.cam for q in shared])[:, :3]
        lut = lambda g: np.array([num.get(g.ids.get(i, ""), 0) for i in range(256)], np.uint8)
        jobs.append((f, T, lut(C), lut(f)[f.k]))
    RX, RY = _rays(P, W, H)
    dx, dy = P[0, 2] - C.proj[0, 2], P[1, 2] - C.proj[1, 2]
    out = np.empty((y1 - y0, x1 - x0, 3), "f4"); seen = np.zeros((y1 - y0, x1 - x0), "f4")

    def strip(a):
        b = min(y1, a + rows); rx, ry = RX[x0:x1], RY[a:b]
        u = np.broadcast_to(((np.arange(x0, x1) + .5) / W + dx / 2) * w, (b - a, x1 - x0)).astype("f4")
        v = np.broadcast_to((((np.arange(a, b) + .5) / H - dy / 2) * h)[:, None], (b - a, x1 - x0)).astype("f4")
        ci, cj = np.clip(u.astype("i4"), 0, w - 1), np.clip(v.astype("i4"), 0, h - 1)
        z, k0 = C.z[cj, ci], C.k[cj, ci]
        L, U = lo[cj, ci], hi[cj, ci]
        acc, tot, cnt = 0., 0., 0.
        for n, (f, T, lutc, fk) in enumerate(jobs):
            if n == centre:
                c, g = _gather(f.rgb, u, v, sx, sy, max(sigma, .45 * max(sx, 1)))    # always present: fills every pixel without gaps
                q = _gather(f.rgb, u, v, sx, sy, sigma)[1] + .06
            else:
                k = lutc[k0]
                uu, vv, d = _move(rx, ry, z, k, T, f.proj, w, h)
                ok = (uu >= 0) & (uu < w) & (vv >= 0) & (vv < h)
                uu, vv = np.clip(uu, 0, w - .01).astype("f4"), np.clip(vv, 0, h - .01).astype("f4")
                i, j = uu.astype("i4"), vv.astype("i4")
                ok &= (fk[j, i] == k) & (np.abs(f.z[j, i] - d) < .03 * d + .03)
                c, g = _gather(f.rgb, uu, vv, sx, sy, sigma)
                c = np.clip(c, L, U); q = g * ok; cnt = cnt + ok
            acc, tot = acc + c * q[..., None], tot + q
        out[a - y0:b - y0] = acc / tot[..., None]; seen[a - y0:b - y0] = cnt

    with ThreadPoolExecutor(threads) as ex: list(ex.map(strip, range(y0, y1, rows)))
    if sharpen:
        soft = _mean3(out); out = np.clip(out + sharpen * (out - soft), _window(out, np.minimum), _window(out, np.maximum))
    return np.clip(out, 0, 1), seen


def steady(frames, centre, size=None, jitters=None, **k):
    """The centre frame with its flicker averaged out over its neighbours, as a new pack_interp.Frame; the inputs are not changed.

    frames: Frame objects of neighbouring RENDERED frames in time order (one on each side is enough; fewer at a clip's ends).
    A neighbour across the loop's seam is loaded with the same world shift the pipeline uses for interpolation."""
    import copy
    own = [copy.copy(f) for f in frames]
    for f in own: f.mats = dict(f.mats)
    C = own[centre]; h, w, _ = C.rgb.shape; size = size or (w, h)
    k.setdefault("sharpen", 0. if size == (w, h) else .5)
    rgb, _ = resolve(own, centre, size, jitters, **k); out = copy.copy(frames[centre]); out.rgb = rgb
    if size != (w, h):
        j, i = np.arange(size[1]) * h // size[1], np.arange(size[0]) * w // size[0]; out.z, out.k = frames[centre].z[j][:, i], frames[centre].k[j][:, i]
        out.proj = base_projection(frames[centre], (jitters or [(0., 0.)] * len(frames))[centre])
    return out
