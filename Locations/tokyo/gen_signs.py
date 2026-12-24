"""Rasterise original sign faces, road stencils and product graphics into cache/tokyo/gen/.

System python + Pillow. Short, real Japanese words only; no brand names, phone numbers or logos.
Outputs signs.png + signs.json {name: [u0,v0,u1,v1,aspect]}, stencil.png, goods.png.
"""
import json, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
C = os.path.join(HERE, "..", "..", "cache", "tokyo")
OUT = os.path.join(C, "gen")
os.makedirs(OUT, exist_ok=True)
rnd = random.Random(992)
FN = {"dela": "DelaGothicOne-Regular.ttf", "brush": "YujiBoku-Regular.ttf",
      "sans": "NotoSansJP.ttf", "mincho": "ShipporiMincho-ExtraBold.ttf"}


def font(k, s):
    f = ImageFont.truetype(os.path.join(C, "font", FN[k]), int(s))
    if k == "sans":
        f.set_variation_by_axes([800])
    return f


def put(d, box, text, k, fill, vert=False, pad=.08, stroke=None, sw=0):
    """Fit text in box, one glyph at a time so spacing matches hand-set signage."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    n = len(text)
    cell = min(w * (1 - 2 * pad), h * (1 - pad) / n) if vert else min(h * (1 - 2 * pad), w * (1 - pad) / n)
    f = font(k, cell * .96)
    pitch = min(cell * 1.18, (h * (1 - pad) if vert else w * (1 - pad)) / n)
    for i, ch in enumerate(text):
        o = (i - (n - 1) / 2) * pitch
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if vert:
            cy += o
        else:
            cx += o
        if vert and ch == "ー":  # long-vowel mark runs vertically in vertical setting
            t = Image.new("L", (int(cell * 1.4),) * 2, 0)
            ImageDraw.Draw(t).text((cell * .7, cell * .7), ch, font=f, fill=255, anchor="mm")
            t = t.rotate(-90).transpose(Image.FLIP_LEFT_RIGHT)
            d._image.paste(fill, (int(cx - cell * .7), int(cy - cell * .7)), t)
        else:
            d.text((cx, cy), ch, font=f, fill=fill, anchor="mm", stroke_width=sw, stroke_fill=stroke)


R, K, W, N, G, Y, T = (196, 22, 26), (22, 20, 20), (250, 247, 236), (18, 44, 104), (12, 104, 70), (250, 206, 60), (16, 150, 160)
CREAM = (252, 232, 190)
V = [  # vertical blades: main, sub, font, background, ink, accent
    ("居酒屋", "地下一階", "brush", R, W, K), ("ラーメン", "", "dela", Y, R, R), ("薬", "", "dela", W, G, G),
    ("焼鳥", "炭火", "brush", W, K, R), ("喫茶", "2F", "mincho", (60, 30, 20), CREAM, CREAM), ("歯科", "3F", "sans", W, N, T),
    ("寿司", "", "brush", N, W, W), ("駐車場", "", "sans", N, W, Y), ("質", "", "mincho", W, R, R),
    ("麻雀", "4F", "dela", G, W, Y), ("旅館", "", "mincho", W, K, K), ("美容室", "2F", "sans", (240, 190, 200), K, R),
    ("酒場", "", "brush", CREAM, K, R), ("整体", "5F", "sans", W, G, G), ("中華料理", "", "dela", R, Y, Y),
    ("カラオケ", "", "dela", (120, 20, 90), W, Y), ("おでん", "", "brush", CREAM, R, K), ("囲碁", "3F", "mincho", W, K, G),
    ("古書", "", "mincho", CREAM, G, G), ("定食", "", "dela", W, R, N)]
H = [("居酒屋", "大衆酒場", "brush", R, W, K), ("ラーメン", "中華そば", "dela", R, W, Y), ("薬", "くすり", "dela", W, G, G),
     ("焼鳥", "炭火やきとり", "brush", K, CREAM, R), ("喫茶店", "珈琲", "mincho", (70, 38, 24), CREAM, CREAM),
     ("寿司", "江戸前", "brush", W, N, R), ("古書店", "", "mincho", G, CREAM, CREAM), ("中華料理", "餃子", "dela", Y, R, R),
     ("駐車場", "空", "sans", N, W, G), ("定食", "お食事処", "dela", CREAM, K, R), ("花屋", "", "mincho", W, G, R),
     ("酒", "地酒", "brush", N, W, W), ("うどん", "手打ち", "brush", W, K, N), ("立呑", "", "dela", R, CREAM, CREAM),
     ("八百屋", "", "dela", G, W, Y), ("時計", "修理", "mincho", K, W, W)]
FL = ["歯科", "整体", "囲碁", "喫茶", "美容室", "麻雀", "事務所", "英会話", "酒場", "編集室", "写真館"]


def lightbox(im, tubes=2):
    """Uneven fluorescent backlight, dirty edges and faint stains, so faces are not flat fills."""
    a = np.asarray(im.convert("RGB")).astype(np.float32) / 255
    h, w = a.shape[:2]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    s, l = (x / w, y / h) if h > w else (y / h, x / w)
    b = .72 + .28 * np.clip(sum(np.exp(-((s - (i + .5) / tubes) / .22) ** 2) for i in range(tubes)), 0, 1)
    edge = np.minimum.reduce([x, y, w - x, h - y]) / min(w, h)
    b *= .55 + .45 * np.clip(edge / .10, 0, 1) ** .6
    b *= .82 + .18 * np.sin(l * 3.14159)
    n = np.random.default_rng(rnd.randrange(1 << 30)).random((max(3, h // 48), max(3, w // 48))).astype(np.float32)
    n = np.asarray(Image.fromarray((n * 255).astype("uint8")).resize((w, h), Image.BICUBIC)) / 255.
    b *= .86 + .14 * n
    return Image.fromarray((np.clip(a * b[..., None], 0, 1) * 255).astype("uint8"))


faces = {}


def frame(d, w, h, ink, m):
    d.rectangle([m, m, w - m, h - m], outline=ink, width=max(2, m // 3))


for i, (t, s, k, bg, ink, ac) in enumerate(V):
    n = len(t) + (1 if s else 0)
    w, h = 240, int(240 * max(1.6, n * 1.04 + .3))
    im = Image.new("RGB", (w, h), bg); d = ImageDraw.Draw(im); d._image = im
    top = 0
    if i % 3 == 0:
        frame(d, w, h, ac, 12)
    if s:
        top = int(w * .52)
        d.rectangle([14, 14, w - 14, top], fill=ac)
        put(d, (18, 14, w - 18, top), s, "sans", bg if ac != bg else W)
    put(d, (0, top, w, h), t, k, ink, vert=True)
    faces["v%02d" % i] = lightbox(im, 2)
for i, (t, s, k, bg, ink, ac) in enumerate(H):
    w, h = 1000, 200
    im = Image.new("RGB", (w, h), bg); d = ImageDraw.Draw(im); d._image = im
    if i % 2:
        d.rectangle([0, h - 22, w, h], fill=ac)
    if s:
        side = 60 if i % 2 else 690
        put(d, (side, 40, side + 250, h - 40), s, "sans", ac if ac != bg else ink)
        put(d, (320, 0, 960, h - 18) if i % 2 else (40, 0, 660, h), t, k, ink)
    else:
        put(d, (100, 0, w - 100, h), t, k, ink)
    faces["h%02d" % i] = lightbox(im, 2)
for i in range(4):  # tenant directory
    n = 5 + i % 3
    w, h = 260, 110 * n
    im = Image.new("RGB", (w, h), (235, 235, 228)); d = ImageDraw.Draw(im); d._image = im
    names = rnd.sample(FL, n)                      # no tenant twice in one building
    for j in range(n):
        bg, ink = rnd.choice([(W, N), (W, K), (N, W), (R, W), (CREAM, K), (G, W), ((40, 40, 44), W)])
        d.rectangle([5, j * 110 + 4, w - 5, j * 110 + 105], fill=bg)
        put(d, (8, j * 110 + 26, 76, j * 110 + 84), f"{n - j}F", "sans", ink)
        put(d, (80, j * 110 + 10, w - 10, j * 110 + 100), names[j], rnd.choice(["sans", "mincho", "dela"]), ink)
    faces["d%d" % i] = lightbox(im, 3)
for i, (c0, c1) in enumerate([(R, W), (T, W), (N, Y), ((230, 90, 40), W)]):  # abstract original graphics
    w, h = 640, 420
    im = Image.new("RGB", (w, h), c0); d = ImageDraw.Draw(im)
    for j in range(7):
        r = 40 + j * 46
        d.arc([w * .3 - r, h * .55 - r, w * .3 + r, h * .55 + r], 180 + i * 20, 350, fill=c1, width=18 - j * 2)
    d.polygon([(w * .62, h), (w * .8, h * .3), (w, h)], fill=tuple(int(v * .45) for v in c0))
    d.ellipse([w * .72, h * .1, w * .86, h * .1 + w * .14], fill=c1)
    faces["g%d" % i] = lightbox(im, 4)
for i, t in enumerate(["酒", "焼鳥", "祭", "麺"]):  # paper lantern wraps
    im = Image.new("RGB", (720, 300), (205, 40, 26) if i != 2 else (244, 222, 180)); d = ImageDraw.Draw(im); d._image = im
    for q in range(2):
        put(d, (q * 360 + 90, 20, q * 360 + 270, 280), t, "brush", K if i != 1 else W, vert=True)
    for y in range(0, 300, 20):
        d.line([0, y, 720, y], fill=(120, 20, 14), width=2)
    faces["l%d" % i] = im
for i, (t, bg, ink) in enumerate([("らーめん", R, W), ("酒処", N, W), ("焼鳥", (60, 36, 28), CREAM), ("うどん", W, N)]):
    im = Image.new("RGB", (900, 330), bg); d = ImageDraw.Draw(im); d._image = im
    n = len(t)
    for j, ch in enumerate(t):
        put(d, (900 / n * j, 30, 900 / n * (j + 1), 310), ch, "brush", ink)
    faces["n%d" % i] = im
for i in range(10):  # menus and posters
    w, h = 280, 400
    bg = rnd.choice([W, CREAM, Y, (240, 240, 240), (30, 30, 34), R])
    dark = sum(bg) < 300
    ink = W if dark else K
    im = Image.new("RGB", (w, h), bg); d = ImageDraw.Draw(im); d._image = im
    put(d, (20, 14, w - 20, 96), rnd.choice(["本日", "営業中", "お品書", "限定", "展覧会", "祭"]), rnd.choice(["dela", "brush"]), R if not dark and bg != R else ink)
    if i % 2:
        for j in range(6):
            y = 112 + j * 45
            put(d, (18, y, 170, y + 36), rnd.choice(["餃子", "焼魚", "天丼", "冷奴", "枝豆", "煮込", "刺身", "玉子"]), "mincho", ink)
            put(d, (185, y + 4, 265, y + 34), rnd.choice(["四八〇", "六五〇", "三二〇", "九〇〇"]), "sans", ink)
    else:
        for j in range(5):
            r = 120 - 22 * j
            P = [(R, CREAM, N), (N, W, T), (G, CREAM, Y), (K, W, R)][i // 2 % 4]  # restrained three-ink prints
            if i % 4 == 0:
                d.pieslice([140 - r + (j - 2) * 34, 390 - r * 2, 140 + r + (j - 2) * 34, 390 + r * 2], 180, 360, fill=P[j % 3])
                if j == 4:
                    d.ellipse([196, 120, 236, 160], fill=P[1])
            else:
                d.polygon([(20 + j * 26, 385), (60 + j * 40, 130 + j * 34), (250 - j * 8, 385)], fill=P[j % 3])
    faces["p%d" % i] = im
for i in range(3):  # street signs
    pass
im = Image.new("RGB", (400, 400), W); d = ImageDraw.Draw(im); d._image = im
d.polygon([(4, 20), (396, 20), (200, 370)], fill=R); put(d, (90, 40, 310, 160), "止まれ", "sans", W); faces["tomare"] = im
im = Image.new("RGB", (640, 220), (14, 60, 150)); d = ImageDraw.Draw(im); d._image = im
frame(d, 640, 220, W, 12); put(d, (24, 24, 330, 196), "高架下", "sans", W); d.text((480, 108), "4.7m", font=font("sans", 118), fill=W, anchor="mm"); faces["clear"] = im
im = Image.new("RGB", (900, 180), (10, 88, 66)); d = ImageDraw.Draw(im); d._image = im
frame(d, 900, 180, W, 10); put(d, (40, 10, 860, 170), "環状地下道", "sans", W); faces["tunnel"] = im

A = 4096
at = Image.new("RGB", (A, A), (0, 0, 0)); rects = {}
x = y = row = 0
for k, im in sorted(faces.items(), key=lambda t: -t[1].size[1]):
    w, h = im.size
    if x + w + 8 > A:
        x, y, row = 0, y + row + 8, 0
    assert y + h < A, "atlas full"
    at.paste(im, (x, y))
    rects[k] = [x / A, 1 - (y + h) / A, (x + w) / A, 1 - y / A, w / h]
    x += w + 8; row = max(row, h)
at = at.crop((0, 0, A, A)); at.save(os.path.join(OUT, "signs.png"))
json.dump(rects, open(os.path.join(OUT, "signs.json"), "w"))

# Road stencils (white = paint): elongated 止まれ, 40, straight arrow. 1024x2048 cells.
S = Image.new("L", (3072, 2048), 0)
for i, t in enumerate(["止まれ", "40"]):
    c = Image.new("L", (1024, 1024), 0); d = ImageDraw.Draw(c); d._image = c
    if i == 0:
        put(d, (180, 0, 844, 1024), t, "sans", 255, vert=True, pad=.02)
    else:
        put(d, (40, 200, 984, 820), t, "sans", 255)
    b = c.getbbox(); S.paste(c.crop(b).resize((900, 1960)), (i * 1024 + 60, 40))
d = ImageDraw.Draw(S)
d.rectangle([2048 + 462, 700, 2048 + 562, 2000], fill=255); d.polygon([(2048 + 512, 40), (2048 + 760, 800), (2048 + 264, 800)], fill=255)
S.filter(ImageFilter.GaussianBlur(1.2)).save(os.path.join(OUT, "stencil.png"))

# Goods: 16x8 cells of original packaging labels, plus muted colours for shop shelves.
g = Image.new("RGB", (2048, 1024))
d = ImageDraw.Draw(g); d._image = g
for i in range(16):
    for j in range(8):
        x, y = i * 128, j * 128
        a = rnd.choice([R, N, G, Y, T, W, CREAM, K, (230, 110, 30), (150, 180, 60), (240, 240, 245), (90, 40, 30)])
        b = rnd.choice([W, K, Y, R, N, CREAM, G])
        d.rectangle([x, y, x + 128, y + 128], fill=a)
        q = rnd.randrange(4)
        if q == 0: d.rectangle([x, y + 44, x + 128, y + 90], fill=b)
        if q == 1: d.ellipse([x + 26, y + 26, x + 102, y + 102], fill=b)
        if q == 2: d.polygon([(x, y + 100), (x + 128, y + 30), (x + 128, y + 70), (x, y + 128)], fill=b)
        put(d, (x + 14, y + 40, x + 114, y + 92), rnd.choice(["茶", "水", "珈琲", "麦", "果実", "緑茶", "塩", "米", "菓子", "酒"]), rnd.choice(["dela", "mincho", "sans"]), K if sum(b) > 400 else W)
g.save(os.path.join(OUT, "goods.png"))
print("ok", y + row)
