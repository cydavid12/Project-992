"""Original films for the street screens of Tokyo (system Python with Pillow): eight backgrounds and eight moving layers of 1024 px.

Writes cache/tokyo/gen/screens_bg.png, screens_fg.png (4 x 2 tiles) and screens.json (mean linear colour of each film).
No real brand, product, title or person. Layers of films 0-3 fall, those of 4-7 rise; every layer repeats top to bottom.
"""
import json, math, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.append(os.path.join(ROOT, "World"))
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import stores_tex as X

OUT = os.path.join(ROOT, "cache", "tokyo", "gen")
P = 1024
FILMS = (("夜桜列車", "NIGHT BLOSSOM TRAIN"), ("波の音", "SOUND OF WAVES"), ("雪あかり", "SNOW LIGHT FESTIVAL"), ("紅葉の宿", "MAPLE VALLEY INN"),
         ("ゆずソーダ", "YUZU SODA"), ("真夜中ラジオ", "MIDNIGHT RADIO 24:00"), ("金魚まつり", "GOLDFISH FAIR"), ("灯籠の夜", "NIGHT OF LANTERNS"))


def field(cols, seed, size=3, warp=0.):
    """Smooth colour field from a coarse random grid of the given colours."""
    r = random.Random(seed)
    im = Image.new("RGB", (size + 1, size + 1)); im.putdata([r.choice(cols) for _ in range((size + 1) ** 2)])
    return im.resize((P, P), Image.BICUBIC)


def glow(im, x, y, r, c, a=200):
    g = Image.new("L", im.size, 0); ImageDraw.Draw(g).ellipse((x - r, y - r, x + r, y + r), fill=a)
    im.paste(Image.new("RGB", im.size, c), (0, 0), g.filter(ImageFilter.GaussianBlur(r * .5)))


def ridge(d, y, amp, seed, col, f=1.):
    r = random.Random(seed); q = [(r.uniform(1, 6) * f, r.uniform(0, 6.3), r.uniform(.3, 1.)) for _ in range(5)]
    d.polygon([(0, P)] + [(x, y + amp * sum(c * math.sin(a * x / P * 3 + b) for a, b, c in q) / 2.4) for x in range(0, P + 8, 8)] + [(P, P)], fill=col)


def background(i):
    r = random.Random(40 + i)
    if i == 0:
        im = X.grad(P, P, (46, 18, 92), (246, 104, 158)).convert("RGB"); glow(im, 700, 260, 170, (255, 226, 214), 255)
        d = ImageDraw.Draw(im); ridge(d, 760, 50, 1, (112, 34, 104)); ridge(d, 850, 40, 2, (58, 18, 70))
        for k in range(9):                                 # lit train on an embankment
            d.rounded_rectangle((60 + k * 112, 806, 164 + k * 112, 846), 6, fill=(34, 14, 44)); [d.rectangle((70 + k * 112 + j * 23, 814, 86 + k * 112 + j * 23, 830), fill=(255, 226, 150)) for j in range(4)]
    elif i == 1:
        im = X.grad(P, P, (250, 196, 126), (240, 92, 74)).convert("RGB"); d = ImageDraw.Draw(im); d.ellipse((330, 130, 700, 500), fill=(236, 44, 44))
        for k in range(7):
            y = 520 + k * 78; c = (14 + 9 * k, 60 + 22 * k, 128 + 14 * k)
            for x in range(-120 - 60 * (k % 2), P + 120, 170):
                for q, w in ((110, c), (92, (236, 240, 232)), (80, c), (58, (236, 240, 232)), (48, c)):
                    d.ellipse((x + 85 - q, y - q * .8, x + 85 + q, y + q * 1.2), fill=w)
    elif i == 2:
        im = X.grad(P, P, (8, 26, 92), (40, 170, 226)).convert("RGB"); d = ImageDraw.Draw(im)
        ridge(d, 560, 90, 5, (30, 88, 170)); ridge(d, 700, 60, 6, (90, 170, 226)); ridge(d, 850, 36, 7, (222, 240, 255))
        for k in range(9):                                 # snow huts with a lamp inside
            x, y, s = 60 + k * 112, 830 + 60 * (k % 3), 34 + 14 * (k % 3); d.pieslice((x - s, y - s, x + s, y + s), 180, 360, fill=(240, 248, 255)); glow(im, x, y - s * .3, s * .5, (255, 176, 70), 255)
    elif i == 3:
        im = field([(236, 70, 20), (250, 140, 24), (190, 24, 24), (252, 190, 60)], 9, 4); d = ImageDraw.Draw(im); ridge(d, 780, 60, 3, (96, 16, 22)); ridge(d, 880, 30, 4, (44, 10, 18))
        d.polygon([(560, 800), (700, 700), (840, 800)], fill=(30, 12, 16)); d.rectangle((590, 800, 810, 880), fill=(56, 22, 18)); [d.rectangle((606 + j * 52, 816, 642 + j * 52, 862), fill=(255, 214, 120)) for j in range(4)]
    elif i == 4:
        im = field([(250, 226, 40), (190, 230, 40), (120, 214, 70), (255, 240, 120)], 12, 3); d = ImageDraw.Draw(im)
        for x, y, s in ((200, 240, 150), (850, 800, 190), (820, 180, 110)):      # citrus slices
            d.ellipse((x - s, y - s, x + s, y + s), fill=(250, 190, 10)); d.ellipse((x - s * .92, y - s * .92, x + s * .92, y + s * .92), fill=(255, 246, 200))
            for k in range(9):
                d.pieslice((x - s * .84, y - s * .84, x + s * .84, y + s * .84), k * 40 + 3, k * 40 + 37, fill=(255, 214, 40))
    elif i == 5:
        im = X.grad(P, P, (20, 6, 60), (90, 14, 150)).convert("RGB"); glow(im, 512, 460, 380, (240, 30, 150), 190); d = ImageDraw.Draw(im)
        for k in range(12):
            q = 120 + k * 44; d.ellipse((512 - q, 460 - q, 512 + q, 460 + q), outline=(40, 226, 240) if k % 2 else (250, 60, 170), width=5)
    elif i == 6:
        im = field([(0, 120, 150), (0, 170, 170), (10, 70, 130), (40, 210, 190)], 21, 4); g = Image.new("L", (P, P), 0); d = ImageDraw.Draw(g)
        for k in range(170):
            x, y, s = r.uniform(0, P), r.uniform(0, P), r.uniform(30, 110); d.arc((x - s, y - s * .6, x + s, y + s * .6), 0, 360, fill=150, width=5)
        im.paste(Image.new("RGB", (P, P), (170, 250, 236)), (0, 0), g.filter(ImageFilter.GaussianBlur(5)).point(lambda v: v // 2))
    else:
        im = X.grad(P, P, (10, 12, 60), (120, 40, 130)).convert("RGB"); d = ImageDraw.Draw(im); ridge(d, 700, 70, 8, (52, 24, 92)); ridge(d, 820, 40, 9, (24, 14, 58))
        for _ in range(120):
            x, y = r.uniform(0, P), r.uniform(840, P); d.line((x - 14, y, x + 14, y), fill=(255, 170, 70), width=3)
    im = im.filter(ImageFilter.GaussianBlur(1.6)).convert("RGBA")
    a, b = FILMS[i]
    dark = i in (4,)
    sh = Image.new("RGBA", (P, P), (0, 0, 0, 0))           # a soft shade behind the lettering, as print designers do
    X.text(sh, (150, 380, 874, 560), a, "dela" if i % 2 else "brush", (0, 0, 0, 255), sw=6, stroke=(0, 0, 0, 255))
    if not dark:
        im.alpha_composite(Image.composite(Image.new("RGBA", (P, P), (10, 4, 30, 170)), Image.new("RGBA", (P, P), (0, 0, 0, 0)), sh.getchannel("A").filter(ImageFilter.GaussianBlur(26))))
    X.text(im, (150, 380, 874, 560), a, "dela" if i % 2 else "brush", (24, 74, 40, 255) if dark else (255, 252, 240, 255))
    X.text(im, (250, 580, 774, 628), b, "geo", (24, 74, 40, 255) if dark else (255, 244, 214, 255), track=.06)
    return im.convert("RGB")


def layer(i):
    im = Image.new("RGBA", (P, P), (0, 0, 0, 0)); r = random.Random(60 + i)

    def each(n, lo, hi, fn):
        for _ in range(n):
            x, y, s = r.uniform(60, P - 60), r.uniform(0, P), r.uniform(lo, hi)
            S = int(s * 3) + 4; t = Image.new("RGBA", (S, S), (0, 0, 0, 0)); fn(ImageDraw.Draw(t), S / 2, s); t = t.rotate(r.uniform(0, 360) if i in (0, 3, 6) else 0)
            if s > hi * .8:
                t = t.filter(ImageFilter.GaussianBlur(s * .06))
            for dy in (-P, 0, P):                          # repeats top to bottom
                im.paste(t, (int(x - S / 2), int(y - S / 2 + dy)), t)
    petal = lambda col: lambda d, c, s: (d.ellipse((c - s * .5, c - s, c + s * .5, c + s * .8), fill=col), d.polygon([(c - s * .16, c - s * 1.02), (c, c - s * .7), (c + s * .16, c - s * 1.02)], fill=(0, 0, 0, 0)))
    if i == 0:
        each(70, 10, 34, petal((255, 206, 224, 235)))
    elif i == 1:
        each(90, 3, 12, lambda d, c, s: d.ellipse((c - s, c - s, c + s, c + s), fill=(250, 250, 244, 220)))
    elif i == 2:
        each(190, 4, 15, lambda d, c, s: d.ellipse((c - s, c - s, c + s, c + s), fill=(255, 255, 255, 215)))
    elif i == 3:
        def leaf(d, c, s):
            d.polygon([(c + s * (1. if k % 2 == 0 else .42) * math.cos(k * math.pi / 7), c + s * (1. if k % 2 == 0 else .42) * math.sin(k * math.pi / 7)) for k in range(14)], fill=r.choice(((255, 90, 20, 240), (210, 20, 20, 240), (255, 190, 40, 240))))
        each(60, 16, 44, leaf)
    elif i == 4:
        each(120, 6, 30, lambda d, c, s: (d.ellipse((c - s, c - s, c + s, c + s), fill=(255, 255, 255, 90), outline=(255, 255, 255, 230), width=3), d.ellipse((c - s * .5, c - s * .6, c - s * .1, c - s * .2), fill=(255, 255, 255, 240))))
    elif i == 5:
        d = ImageDraw.Draw(im)                              # level bars
        for x in range(20):
            for y in range(32):
                if r.random() < .5 and abs(y - 16) > 5:
                    d.rounded_rectangle((x * 51 + 8, y * 32 + 6, x * 51 + 44, y * 32 + 26), 5, fill=((40, 226, 240, 200), (250, 60, 170, 200), (255, 220, 60, 200))[(x + y // 7) % 3])
    elif i == 6:
        def fish(d, c, s):
            col = r.choice(((255, 84, 20, 250), (240, 30, 30, 250), (255, 236, 226, 250)))
            d.polygon([(c, c + s * .2), (c - s * .6, c + s * 1.2), (c, c + s * .85), (c + s * .6, c + s * 1.2)], fill=(*col[:3], 170)); d.ellipse((c - s * .34, c - s * .9, c + s * .34, c + s * .5), fill=col)
            d.polygon([(c - s * .3, c - s * .3), (c - s * .8, c + s * .1), (c - s * .25, c)], fill=(*col[:3], 170)); d.polygon([(c + s * .3, c - s * .3), (c + s * .8, c + s * .1), (c + s * .25, c)], fill=(*col[:3], 170))
        each(26, 34, 74, fish)
    else:
        def lamp(d, c, s):
            for q, a in ((1.3, 30), (1.1, 50)):
                d.ellipse((c - s * q, c - s * q, c + s * q, c + s * q), fill=(255, 150, 40, a))
            d.rounded_rectangle((c - s * .5, c - s * .75, c + s * .5, c + s * .6), int(s * .25) + 1, fill=(255, 176, 74, 250)); d.rectangle((c - s * .34, c + s * .3, c + s * .34, c + s * .55), fill=(255, 236, 170, 255))
        each(44, 14, 52, lamp)
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    if all(os.path.exists(os.path.join(OUT, n)) for n in ("screens_bg.png", "screens_fg.png", "screens.json")) and "--force" not in sys.argv:
        return
    A, F, mean = Image.new("RGB", (4 * P, 2 * P)), Image.new("RGBA", (4 * P, 2 * P)), []
    for i in range(8):
        b, f = background(i), layer(i); q = b.convert("RGBA"); q.alpha_composite(f)
        A.paste(b, (i % 4 * P, i // 4 * P)); F.paste(f, (i % 4 * P, i // 4 * P))
        mean.append([round(float(v), 4) for v in ((np.asarray(q.convert("RGB"), float) / 255) ** 2.2).reshape(-1, 3).mean(0)])
    A.save(os.path.join(OUT, "screens_bg.png")); F.save(os.path.join(OUT, "screens_fg.png")); json.dump(mean, open(os.path.join(OUT, "screens.json"), "w"))
    print("screens written", mean)


if __name__ == "__main__":
    main()
