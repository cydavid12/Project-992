#!/usr/bin/env python3
"""Textures of the avatar library -> one sheet per person: folk_skin.py <raw avatars folder> <out folder>. Sheet 1536 x 2304: clothes on top, head lower left, hair cards lower right (768 each).
<name>_c.png colour (hair with its alpha), <name>_n.png half as large: normal x, y, gloss."""
import glob, os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image
B, H = 1536, 768


def read(d, k, size, mode="RGB"):
    f = glob.glob(os.path.join(d, "Textures", f"*{k}.tga"))
    if not f: return None
    im = Image.open(f[0]).convert(mode)
    if mode == "RGBA":                                                  # colour of the cards spreads under their clear parts: no dark or light rims
        a = np.asarray(im, np.float32) / 255; w = a[..., 3:] + 1e-4; out = None; c = a[..., :3] * w; s = im.width
        lv = []
        while s >= size // 64 and s >= 4: lv.append((c, w)); c, w = (x[::2, ::2] + x[1::2, ::2] + x[::2, 1::2] + x[1::2, 1::2] for x in (c, w)); s //= 2
        out = lv[-1][0] / lv[-1][1]
        for c, w in lv[-2::-1]: up = out.repeat(2, 0).repeat(2, 1); g = np.clip(w / 1.0, 0, 1); out = up * (1 - g) + c / w * g
        im = Image.fromarray((np.concatenate([np.clip(out, 0, 1), a[..., 3:]], 2) * 255).astype(np.uint8), "RGBA"); r, g, b, a = im.split(); return Image.merge("RGBA", [x.resize((size, size), Image.BOX if im.width > size else Image.BICUBIC) for x in (r, g, b, a)])
    return im.resize((size, size), Image.LANCZOS)


def one(a):
    d, out = a; n = os.path.basename(d.rstrip("/")); c = Image.new("RGBA", (B, B + H), (0, 0, 0, 255)); g = Image.new("RGB", (B // 2, (B + H) // 2), (128, 128, 0))
    c.paste(read(d, "body_color", B), (0, 0)); c.paste(read(d, "head_color", H), (0, B)); o = read(d, "opacity_color", H, "RGBA")
    if o: c.paste(o, (H, B))
    for k, s, at in (("body", B // 2, (0, 0)), ("head", H // 2, (0, B // 2))):
        N = np.asarray(read(d, k + "_normal", s), np.float32); S = read(d, k + "_specular", s); S = np.full((s, s), 12.) if S is None else np.asarray(S, np.float32).max(2); g.paste(Image.fromarray(np.dstack([N[..., 0], N[..., 1], S]).astype(np.uint8)), at)
        # the head's gloss is not fetched: one value for skin and hair
    if o: g.paste((128, 128, 70), (H // 2, B // 2, B // 2, (B + H) // 2))
    c.save(os.path.join(out, n + "_c.png"), compress_level=2); g.save(os.path.join(out, n + "_n.png"), compress_level=2); return n


if __name__ == "__main__":
    os.makedirs(sys.argv[2], exist_ok=True); L = [d for d in sorted(glob.glob(os.path.join(sys.argv[1], "*", "*"))) if glob.glob(d + "/Textures/*body_color.tga") and not os.path.exists(os.path.join(sys.argv[2], os.path.basename(d) + "_n.png"))]
    with ProcessPoolExecutor(2) as ex:
        for n in ex.map(one, [(d, sys.argv[2]) for d in L]): print("SKIN", n, flush=True)
