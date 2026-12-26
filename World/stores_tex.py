"""Printed matter for World/stores.py: packaging, covers, price cards, signs, posters. System Python with Pillow; no Blender.

python3 World/stores_tex.py      writes cache/stores/{pack,sign}.png and sign.json (about 20 s); stores.py runs it by itself when they are missing.
All designs, names and texts are original. Fonts are SIL OFL / Apache files from the Google Fonts repository, only ever used as pixels.
Own pictures: see "Local override" in STORES_API.md.
"""
import hashlib
import json
import math
import os
import random
import urllib.request

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "..", "cache", "stores")
VERSION = 9
URL = "https://raw.githubusercontent.com/google/fonts/main/"
FONTS = {   # short name: (path in the font repository, variable weight or None, first 16 digits of the sha256)
    "script": ("ofl/pacifico/Pacifico-Regular.ttf", None), "tall": ("ofl/bebasneue/BebasNeue-Regular.ttf", None),
    "didone": ("ofl/dmserifdisplay/DMSerifDisplay-Regular.ttf", None), "cond": ("ofl/oswald/Oswald%5Bwght%5D.ttf", 600),
    "dela": ("ofl/delagothicone/DelaGothicOne-Regular.ttf", None), "brush": ("ofl/yujiboku/YujiBoku-Regular.ttf", None),
    "chalk": ("ofl/caveatbrush/CaveatBrush-Regular.ttf", None), "sans": ("ofl/notosansjp/NotoSansJP%5Bwght%5D.ttf", 800),
    "light": ("ofl/notosansjp/NotoSansJP%5Bwght%5D.ttf", 400), "deco": ("ofl/limelight/Limelight-Regular.ttf", None),
    "tube": ("ofl/monoton/Monoton-Regular.ttf", None), "black": ("ofl/unifrakturcook/UnifrakturCook-Bold.ttf", None),
    "arab": ("ofl/reemkufi/ReemKufi%5Bwght%5D.ttf", 600), "geo": ("ofl/josefinsans/JosefinSans%5Bwght%5D.ttf", 500),
    "swash": ("apache/yellowtail/Yellowtail-Regular.ttf", None), "lob": ("ofl/lobster/Lobster-Regular.ttf", None)}
_F = {}


def font(k, px):
    px = max(6, int(px))
    if (k, px) not in _F:
        path, w = FONTS[k]
        p = os.path.join(CACHE, "font", os.path.basename(path).replace("%5Bwght%5D", ""))
        if not os.path.exists(p):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            data = urllib.request.urlopen(urllib.request.Request(URL + path, headers={"User-Agent": "asset-fetch/1.0"}), timeout=90).read()
            open(p, "wb").write(data)
        f = ImageFont.truetype(p, px)
        if w:
            f.set_variation_by_axes([w])
        _F[k, px] = f
    return _F[k, px]


def text(im, box, s, k, fill, align="c", vert=False, sw=0, stroke=None, track=0.0, fit=1.0):
    """Fit one line (or a vertical column) into a box given in pixels."""
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = box
    W, H = x1 - x0, y1 - y0
    if vert:
        n = len(s)
        c = min(W, H / n)
        f = font(k, c * .94)
        for i, ch in enumerate(s):
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 + (i - (n - 1) / 2) * min(H / n, c * 1.12)
            if ch in "ー-～〜（）()":
                t = Image.new("L", (int(c * 1.5),) * 2, 0)
                ImageDraw.Draw(t).text((c * .75, c * .75), ch, font=f, fill=255, anchor="mm")
                t = t.rotate(-90)
                im.paste(fill, (int(cx - c * .75), int(cy - c * .75)), t)
            else:
                d.text((cx, cy), ch, font=f, fill=fill, anchor="mm", stroke_width=sw, stroke_fill=stroke)
        return
    px = H * 1.25 * fit
    for _ in range(12):
        f = font(k, px)
        a = d.textbbox((0, 0), s, font=f, stroke_width=sw)
        tw, th = a[2] - a[0] + track * px * (len(s) - 1), a[3] - a[1]
        if tw <= W and th <= H:
            break
        px *= max(.5, min(W / max(tw, 1), H / max(th, 1), .98))
    x = x0 if align == "l" else x1 - tw if align == "r" else (x0 + x1 - tw) / 2
    y = (y0 + y1 - th) / 2 - a[1]
    if track:
        for ch in s:
            d.text((x, y), ch, font=f, fill=fill, stroke_width=sw, stroke_fill=stroke)
            x += d.textlength(ch, font=f) + track * px
    else:
        d.text((x - a[0], y), s, font=f, fill=fill, stroke_width=sw, stroke_fill=stroke)


def img(w, h, bg=(255, 255, 255)):
    return Image.new("RGBA", (int(w), int(h)), (*bg, 255) if len(bg) == 3 else bg)


def grad(w, h, a, b, horiz=False):
    g = Image.linear_gradient("L").resize((int(w), int(h))) if not horiz else Image.linear_gradient("L").rotate(90).resize((int(w), int(h)))
    return Image.composite(img(w, h, b), img(w, h, a), g)


def blob(rng, w, h, cols, n=6, soft=.12):
    """Soft photographic-looking patch, for covers and food pictures."""
    im = img(w, h, cols[0])
    d = ImageDraw.Draw(im)
    for _ in range(n):
        c, r = rng.choice(cols), rng.uniform(.12, .45) * min(w, h)
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        d.ellipse((x - r * rng.uniform(.6, 1.6), y - r, x + r * rng.uniform(.6, 1.6), y + r), fill=c)
    return im.filter(ImageFilter.GaussianBlur(soft * min(w, h)))


def portrait(rng, w, h, bg=None):
    """Head and shoulders as a soft studio picture: believable at print size, no real person."""
    skin = rng.choice([(226, 184, 156), (196, 146, 112), (142, 98, 70), (96, 64, 46), (236, 200, 176)])
    hair = rng.choice([(28, 20, 18), (62, 38, 24), (18, 16, 20), (120, 78, 40)])
    cloth = tuple(rng.randint(20, 235) for _ in range(3))
    b = bg or tuple(rng.randint(90, 235) for _ in range(3))
    im = grad(w, h, b, tuple(int(c * .7) for c in b))
    d = ImageDraw.Draw(im)
    cx, r = w * rng.uniform(.42, .58), min(w, h) * .19
    cy = h * .40
    d.ellipse((cx - r * 1.28, cy - r * 1.5, cx + r * 1.28, cy + r * rng.uniform(.9, 2.4)), fill=hair)
    d.rounded_rectangle((cx - r * 2.3, cy + r * 1.75, cx + r * 2.3, h * 1.2), r * .9, fill=cloth)
    d.rectangle((cx - r * .42, cy + r * .7, cx + r * .42, cy + r * 1.95), fill=tuple(int(c * .86) for c in skin))
    d.ellipse((cx - r * .86, cy - r * 1.12, cx + r * .86, cy + r * 1.22), fill=skin)
    d.pieslice((cx - r * .98, cy - r * 1.35, cx + r * .98, cy + r * .55), 180, 360, fill=hair)
    im = im.filter(ImageFilter.GaussianBlur(max(.6, r * .07)))
    d = ImageDraw.Draw(im)
    for s in (-1, 1):
        d.ellipse((cx + s * r * .36 - r * .13, cy - r * .08, cx + s * r * .36 + r * .13, cy + r * .08), fill=(38, 26, 24))
    d.line((cx - r * .24, cy + r * .64, cx + r * .24, cy + r * .64), fill=(150, 62, 60), width=max(1, int(r * .12)))
    return im


BRIGHT = [(206, 30, 38), (238, 120, 24), (246, 196, 36), (40, 140, 70), (22, 92, 170), (110, 48, 140), (226, 80, 130), (24, 160, 176), (30, 30, 34), (240, 236, 226), (120, 74, 40)]
KANA = ["緑茶", "麦茶", "ほうじ茶", "紅茶", "珈琲", "水", "炭酸水", "りんご", "みかん", "ぶどう", "豆乳", "牛乳", "微糖", "無糖", "レモン", "もも"]
SNACK = ["しお味", "のりしお", "えび", "チーズ", "うめ", "カレー", "チョコ", "きなこ", "わさび", "いちご", "SALTED", "CHEDDAR", "PAPRIKA", "CARAMEL", "SESAME", "HONEY"]
MED = ["かぜ薬", "胃腸薬", "目薬", "ビタミンC", "鼻炎", "のど飴", "絆創膏", "湿布", "化粧水", "乳液", "洗顔", "歯みがき", "VITAMIN", "COLD+FLU", "SKIN CARE", "SUN 50+"]
MAGS = ["街あるき", "週刊 時流", "暮らし", "旬の味", "旅時間", "髪とくらし", "走り屋", "囲碁通信", "METRO", "ORBIT", "FIELD", "NORTHSIDE", "HARBOR", "FORMA", "CADENCE", "STILL"]
T = 128                                                                    # tile size; 16 x 16 tiles


def pack():
    """Rows: 0-1 drink labels, 2-3 snack bags, 4-5 boxes, 6 ready meals, 7 jars and tins, 8-9 magazine covers, 10-11 book spines,
    12 majolica, 13 newspapers and vinyl, 14 price cards, 15 plain cloth and wrapping."""
    rng = random.Random(992)
    A = img(16 * T, 16 * T)
    Z = T * 2

    def at(r, c, im):
        A.paste(im.resize((T, T), Image.LANCZOS), (c * T, r * T))
    for i in range(32):                                                    # wraps round a bottle: the design shows twice
        a, b = rng.sample(BRIGHT, 2)
        im = grad(Z, Z, a, tuple(int(x * .75) for x in a))
        for s in (0, 1):
            h = im.crop((0, 0, Z // 2, Z))
            d = ImageDraw.Draw(h)
            k = i % 4
            if k == 0:
                d.ellipse((Z * .06, Z * .18, Z * .44, Z * .58), fill=b)
            elif k == 1:
                d.rectangle((0, Z * .62, Z, Z * .80), fill=b)
            elif k == 2:
                d.polygon([(0, Z * .75), (Z * .5, Z * .5), (Z * .5, Z), (0, Z)], fill=b)
            else:
                d.rounded_rectangle((Z * .08, Z * .1, Z * .42, Z * .9), 14, fill=(250, 248, 240))
            ink = (24, 24, 28) if k == 3 else (255, 255, 255)
            if i < 16:
                text(h, (Z * .13, Z * .12, Z * .37, Z * .88), KANA[i], "dela" if i % 3 else "brush", ink, vert=True, sw=2 if k != 3 else 0, stroke=tuple(int(x * .4) for x in a))
            else:
                text(h, (Z * .04, Z * .30, Z * .46, Z * .55), ["ROOT", "COLA", "LIME", "TONIC", "GINGER", "PEACH", "BREW", "STILL", "SODA", "MATE", "ORANGE", "PALE", "STOUT", "ICED TEA", "TOMATO", "MALT"][i - 16], "tall", ink, sw=2, stroke=tuple(int(x * .4) for x in a))
                text(h, (Z * .08, Z * .66, Z * .42, Z * .74), "330 ml", "light", ink)
            im.paste(h, (s * Z // 2, 0))
        at(i // 16, i % 16, im)
    for i in range(32):                                                    # snack bags: crimped ends, window or food picture
        a, b = rng.sample(BRIGHT[:9], 2)
        im = grad(Z, Z, tuple(min(255, int(x * 1.15)) for x in a), tuple(int(x * .7) for x in a))
        d = ImageDraw.Draw(im)
        food = blob(rng, int(Z * .8), int(Z * .42), [(222, 170, 80), (196, 120, 44), (244, 208, 130), (150, 80, 30)], 24, .015)
        mask = Image.new("L", food.size, 0)
        ImageDraw.Draw(mask).ellipse((0, 0, food.size[0], food.size[1]), fill=255)
        im.paste(food, (int(Z * .1), int(Z * .50)), mask)
        d.ellipse((Z * .12, Z * .12, Z * .88, Z * .46), fill=b)
        text(im, (Z * .18, Z * .17, Z * .82, Z * .42), SNACK[i % 16], "dela", (255, 255, 255), sw=4, stroke=(30, 20, 20))
        for y in (0, .95):
            for x in range(0, Z, 6):
                d.line((x, y * Z, x, (y + .05) * Z), fill=tuple(int(c * .55) for c in a), width=2)
        d.rectangle((Z * .7, Z * .06, Z * .94, Z * .12), fill=(250, 230, 60))
        at(2 + i // 16, i % 16, im)
    for i in range(32):                                                    # cartons for medicine, cosmetics, dry food
        a, b = rng.sample(BRIGHT[:9], 2)
        pale = i % 3 != 0
        im = img(Z, Z, (246, 246, 242) if pale else a)
        d = ImageDraw.Draw(im)
        ink = a if pale else (255, 255, 255)
        d.rectangle((0, Z * .70, Z, Z), fill=b if i % 2 else a)
        d.polygon([(0, Z * .70), (Z, Z * .55), (Z, Z * .72), (0, Z * .72)], fill=b)
        text(im, (Z * .06, Z * .10, Z * .94, Z * .46), MED[i % 16], "sans" if i % 2 else "dela", ink)
        text(im, (Z * .06, Z * .48, Z * .6, Z * .56), ["1日3回 食後", "しっとりタイプ", "120錠", "たっぷり 200mL"][i % 4] if i % 16 < 12 else "60 tablets", "light", (60, 60, 64) if pale else (255, 255, 255))
        d.ellipse((Z * .72, Z * .76, Z * .92, Z * .96), fill=(250, 214, 60))
        at(4 + i // 16, i % 16, im)
    for i in range(16):                                                    # bento, sandwiches, salads, sushi seen from above under film
        base = [(26, 24, 24), (236, 230, 214), (60, 30, 20), (230, 236, 226)][i % 4]
        im = img(Z, Z, base)
        d = ImageDraw.Draw(im)
        cells = [(.05, .06, .55, .94), (.58, .06, .95, .48), (.58, .52, .95, .94)] if i % 2 else [(.05, .06, .95, .50), (.05, .54, .48, .94), (.52, .54, .95, .94)]
        pals = [[(246, 242, 232), (250, 248, 240), (232, 224, 206)], [(214, 126, 60), (160, 80, 34), (232, 160, 80)], [(80, 140, 50), (120, 170, 70), (220, 60, 40)], [(240, 150, 110), (250, 190, 150), (226, 110, 80)], [(248, 210, 90), (236, 180, 60)]]
        for j, c in enumerate(cells):
            w, h = int((c[2] - c[0]) * Z), int((c[3] - c[1]) * Z)
            im.paste(blob(rng, w, h, pals[(i + j) % 5] if j else pals[0 if i < 8 else i % 5], 40, .02), (int(c[0] * Z), int(c[1] * Z)))
        d.rectangle((Z * .52, Z * .70, Z * .96, Z * .92), fill=(252, 250, 244))
        text(im, (Z * .54, Z * .72, Z * .94, Z * .90), ["498円", "幕の内", "430円", "のり弁", "$8.95", "350円", "カレー", "$6.50"][i % 8], "sans", (200, 24, 30))
        at(6, i, im)
    for i in range(16):                                                    # jars and tins
        a, b = rng.sample(BRIGHT[:9], 2)
        im = img(Z, Z, (244, 236, 214) if i % 2 else a)
        d = ImageDraw.Draw(im)
        for s in (0, Z // 2):
            d.ellipse((s + Z * .08, Z * .16, s + Z * .42, Z * .52), fill=[(206, 40, 30), (236, 200, 40), (80, 120, 50), (120, 60, 90)][i % 4])
            text(im, (s + Z * .04, Z * .58, s + Z * .46, Z * .78), ["PASSATA", "LIMONE", "OLIVE", "FICHI", "TOMATO", "HONIG", "BEANS", "JAM", "PEPERONI", "MIELE", "SARDINES", "PLUM", "TONNO", "SENF", "LAKS", "BLÅBÆR"][i], "cond", (60, 30, 20) if i % 2 else (255, 255, 255))
        d.rectangle((0, 0, Z, Z * .06), fill=b)
        d.rectangle((0, Z * .9, Z, Z * .94), fill=b)
        at(7, i, im)
    for i in range(32):                                                    # magazine covers
        im = portrait(rng, Z, Z) if i % 3 != 1 else blob(rng, Z, Z, [tuple(rng.randint(40, 230) for _ in range(3)) for _ in range(4)], 14, .03)
        ink = rng.choice([(255, 255, 255), (250, 226, 40), (214, 24, 40), (20, 20, 24)])
        text(im, (Z * .05, Z * .03, Z * .95, Z * .22), MAGS[(i * 5) % 16], rng.choice(["dela", "sans", "didone"]) if (i * 5) % 16 > 7 else "dela", ink)
        for j in range(4):
            y = .30 + j * .15
            left = (i + j) % 2
            words = ["特集 冬の温泉", "全国うまい店 50", "今年の手帳術", "駅前さんぽ", "SPECIAL ISSUE", "50 PLACES", "THE NEW WINTER", "HOW WE LIVE"][(i + j) % 8]
            text(im, (Z * .05, Z * y, Z * .48, Z * (y + .08)) if left else (Z * .52, Z * y, Z * .95, Z * (y + .08)), words, "sans", rng.choice([(255, 255, 255), (250, 230, 50), (255, 255, 255)]), sw=2, stroke=(20, 20, 20))
        ImageDraw.Draw(im).rectangle((Z * .78, Z * .88, Z * .95, Z * .97), fill=(255, 255, 255))
        at(8 + i // 16, i % 16, im)
    for i in range(32):                                                    # a run of book spines per tile
        im = img(Z, Z, (18, 14, 12))
        d = ImageDraw.Draw(im)
        x = 0
        old = i >= 16
        while x < Z:
            w = rng.randint(12, 34)
            c = rng.choice([(70, 24, 20), (30, 44, 34), (28, 32, 56), (96, 66, 34), (48, 36, 28), (120, 96, 62)]) if old else rng.choice(BRIGHT + [(230, 224, 208)] * 5)
            top = rng.randint(0, 46)
            d.rectangle((x, top, x + w - 2, Z), fill=c)
            d.line((x + 1, top, x + 1, Z), fill=tuple(min(255, int(v * 1.35 + 12)) for v in c), width=2)
            inkc = (206, 170, 90) if old else (250, 250, 246) if sum(c) < 380 else (30, 30, 34)
            for y in (top + 14, top + 22, Z - 30):
                d.line((x + 2, y, x + w - 4, y), fill=inkc, width=2)
            t = Image.new("L", (Z - top - 80, w - 6), 0)
            word = rng.choice(["COLLECTED LETTERS", "THE LONG WINTER", "HARBOUR LIGHTS", "ATLAS", "A HISTORY OF RAIN", "NIGHT TRAINS", "POEMS", "ON WALKING", "THE GLASS CITY", "MEMOIRS", "SALT"])
            if w > 14:
                text(t, (0, 0, t.size[0], t.size[1]), word, "didone" if old else "cond", 255)
                t = t.rotate(-90, expand=True)
                im.paste(inkc, (x + 2, top + 34), t)
            x += w
        at(10 + i // 16, i % 16, im)
    blue, yel, grn, org = (24, 60, 140), (240, 190, 40), (40, 120, 70), (214, 100, 40)
    for i in range(16):                                                    # majolica: hand-painted radial patterns and fish, lemons
        im = img(Z, Z, (248, 244, 232))
        d = ImageDraw.Draw(im)
        c, n = Z / 2, rng.choice([8, 10, 12, 16])
        ring = rng.choice([blue, grn, blue])
        d.ellipse((4, 4, Z - 4, Z - 4), outline=ring, width=16)
        d.ellipse((30, 30, Z - 30, Z - 30), outline=yel, width=6)
        for j in range(n):
            t = 2 * math.pi * j / n
            x, y = c + Z * .34 * math.cos(t), c + Z * .34 * math.sin(t)
            r = Z * .055
            if i % 3 == 0:                                                 # lemons
                d.ellipse((x - r * 1.3, y - r, x + r * 1.3, y + r), fill=yel, outline=(180, 130, 20), width=2)
                d.ellipse((x + r, y - r * 1.4, x + r * 2, y - r * .5), fill=grn)
            else:
                d.ellipse((x - r, y - r, x + r, y + r), fill=[blue, org, grn][j % 3])
                d.line((c + Z * .14 * math.cos(t), c + Z * .14 * math.sin(t), x, y), fill=ring, width=4)
        if i % 3 == 1:
            d.ellipse((c - 44, c - 18, c + 30, c + 18), fill=blue)
            d.polygon([(c + 24, c), (c + 56, c - 20), (c + 56, c + 20)], fill=blue)
        else:
            for j in range(6):
                t = math.pi / 3 * j
                d.ellipse((c + 20 * math.cos(t) - 13, c + 20 * math.sin(t) - 13, c + 20 * math.cos(t) + 13, c + 20 * math.sin(t) + 13), fill=[yel, org, blue][i % 3])
        at(12, i, im)
    heads = [("THE CITY LEDGER", "FERRY LINE TO REOPEN"), ("The Night Courier", "LIGHTS OUT ON PIER NINE"), ("EVENING POST-BELL", "SNOW DUE BY FRIDAY"), ("IL GOLFO", "Riapre la strada costiera"), ("夕刊 みなと", "初雪 都心に"), ("Kystbladet", "Godt fiske i vinter"), ("Tal-Anzeiger", "Pass wieder offen"), ("الخليج اليوم", "افتتاح الحديقة")]
    for i in range(16):
        if i < 8:
            im = img(Z, Z, (228, 224, 212))
            a, b = heads[i]
            text(im, (10, 8, Z - 10, 52), a, "black" if i in (1, 6) else "sans" if i == 4 else "arab" if i == 7 else "didone", (20, 20, 22))
            text(im, (10, 62, Z - 10, 98), b, "sans" if i == 4 else "arab" if i == 7 else "cond", (20, 20, 22))
            im.paste(blob(rng, 130, 90, [(70, 70, 70), (150, 150, 148), (200, 198, 190), (40, 40, 40)], 12, .04), (12, 108))
            d = ImageDraw.Draw(im)
            for y in range(110, Z - 6, 7):
                for x0, x1 in ((152, 196), (202, Z - 12)) + (((12, 74), (80, 142)) if y > 204 else ()):
                    d.line((x0, y, x1 - rng.randint(0, 12), y), fill=(110, 108, 104), width=3)
        else:
            im = blob(rng, Z, Z, [tuple(rng.randint(10, 230) for _ in range(3)) for _ in range(3)], 5, .02)
            text(im, (16, 16, Z - 16, 70), ["NIGHT SHIFT", "BLUE HOUR", "SIX WEST", "SPRING TIDE", "LOW SUN", "LONG WAVE", "SALT", "PLAZA"][i - 8], "tall", (250, 246, 230))
        at(13, i, im)
    cards = ["128円", "298円", "¥980", "2 FOR $5", "$1.99", "$3.50", "$12.99", "€ 4,50", "€ 12,00", "€ 2,00", "CHF 4.80", "kr 39,90", "kr 129,-", "AED 45", "1/2 PRICE", "特価"]
    for i, s in enumerate(cards):
        hot = i in (1, 3, 14, 15)
        im = img(Z, Z, (250, 226, 50) if hot else (252, 250, 244))
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, Z, Z * .22), fill=(204, 26, 34) if i % 2 or hot else (30, 60, 110))
        text(im, (Z * .06, Z * .30, Z * .94, Z * .84), s, "dela" if i in (0, 1, 15) else "sans", (204, 20, 30) if hot else (24, 24, 28))
        at(14, i, im)
    for i in range(16):
        a, b = rng.sample(BRIGHT, 2)
        im = img(Z, Z, a)
        d = ImageDraw.Draw(im)
        for j in range(0, Z * 2, 32):
            if i % 4 == 0:
                d.line((j, 0, j, Z), fill=b, width=10)
            elif i % 4 == 1:
                d.line((j - Z, 0, j, Z), fill=b, width=8)
            elif i % 4 == 2:
                for q in range(0, Z, 32):
                    d.ellipse((j, q, j + 12, q + 12), fill=b)
        at(15, i, im)
    return A.convert("RGB")


def screens():
    """Eight original films for street screens, as key pictures (4 x 2, 1024 px each). Words stay inside the middle 36 x 20 %, so every crop keeps them."""
    rng, P = random.Random(77), 1024
    A = img(4 * P, 2 * P)

    def words(im, a, b, k1, k2, c1, c2, stroke=None):
        text(im, (P * .32, P * .42, P * .68, P * .52), a, k1, c1, sw=4 if stroke else 0, stroke=stroke)
        text(im, (P * .34, P * .535, P * .66, P * .575), b, k2, c2, sw=2 if stroke else 0, stroke=stroke)

    def glow(im, x, y, r, c, a=170):
        g = Image.new("L", im.size, 0)
        ImageDraw.Draw(g).ellipse((x - r, y - r, x + r, y + r), fill=a)
        im.paste(Image.new("RGBA", im.size, (*c, 255)), (0, 0), g.filter(ImageFilter.GaussianBlur(r * .45)))
    for i in range(8):
        if i in (0, 4):                                                    # beauty: face in soft light
            im = portrait(random.Random(5 + i * 3), P, P, [(226, 120, 130), 0, 0, 0, (70, 110, 170)][i])
            glow(im, P * .2, P * .15, P * .3, (255, 226, 200), 120)
            words(im, ["LUMEA", "", "", "", "髪とひかり"][i], ["the light you keep", "", "", "", "冬の新しい香り"][i], "didone" if i == 0 else "brush", "geo" if i == 0 else "light", (255, 255, 255), (255, 255, 255), (90, 40, 50))
        elif i == 1:                                                       # drink: bottle on ice blue
            im = grad(P, P, (10, 60, 130), (120, 210, 240))
            for _ in range(130):
                x, y, r = rng.uniform(0, P), rng.uniform(0, P), rng.uniform(3, 20)
                ImageDraw.Draw(im).ellipse((x - r, y - r, x + r, y + r), outline=(220, 244, 255), width=2)
            d = ImageDraw.Draw(im)
            for x, c in ((.17, (240, 150, 40)), (.83, (120, 200, 60))):
                d.rounded_rectangle((P * (x - .07), P * .30, P * (x + .07), P * .86), 44, fill=c)
                d.rounded_rectangle((P * (x - .028), P * .14, P * (x + .028), P * .34), 16, fill=c)
                d.rectangle((P * (x - .07), P * .48, P * (x + .07), P * .70), fill=(250, 248, 240))
                d.rectangle((P * (x - .05), P * .32, P * (x - .035), P * .84), fill=(255, 255, 255))
            im = im.filter(ImageFilter.GaussianBlur(2))
            words(im, "しゅわっと", "SPARKLING CITRUS", "dela", "cond", (255, 255, 255), (250, 240, 120), (10, 50, 110))
        elif i in (2, 6):                                                  # stage show / film with a skyline
            im = grad(P, P, [(30, 12, 60), (250, 120, 60)][i == 6], [(200, 40, 110), (60, 20, 80)][i == 6])
            glow(im, P * .5, P * .30, P * .24, (255, 220, 150), 255)
            d = ImageDraw.Draw(im)
            for k in range(3):
                x = -20
                while x < P:
                    w, h = rng.randint(30, 90), rng.uniform(.10, .30) * P * (1 - .2 * k)
                    d.rectangle((x, P * (1 - .02) - h, x + w, P), fill=tuple(int(v * (.5 - .15 * k)) for v in (90, 40, 110)))
                    x += w
            words(im, ["", "", "SIX WEST", "", "", "", "NIGHT FERRY"][i], ["", "", "NOW ON STAGE", "", "", "", "IN CINEMAS FRIDAY"][i], "deco", "geo", (255, 236, 180), (255, 255, 255), (50, 10, 40))
        elif i == 3:                                                       # travel: sea and mountains
            im = grad(P, P, (250, 190, 130), (30, 90, 140))
            d = ImageDraw.Draw(im)
            for k in range(4):
                pts = [(0, P)] + [(P * j / 40, P * (.34 + .15 * k + .07 * math.sin(j * (.33 + .11 * k) + k * 2) + rng.uniform(-.012, .012))) for j in range(41)] + [(P, P)]
                d.polygon(pts, fill=(int(130 - 30 * k), int(110 - 18 * k), int(130 - 10 * k)))
            d.rectangle((0, P * .84, P, P), fill=(24, 80, 110))
            words(im, "GO NORTH", "winter fares from 89", "tall", "geo", (255, 255, 255), (255, 240, 200), (30, 40, 70))
        elif i == 5:                                                       # bold type
            im = img(P, P, (246, 210, 30))
            d = ImageDraw.Draw(im)
            for k in range(-10, 14):
                d.polygon([(k * 100, 0), (k * 100 + 50, 0), (k * 100 + 50 + 300, P), (k * 100 + 300, P)], fill=(236, 60, 50))
            d.rectangle((P * .26, P * .36, P * .74, P * .62), fill=(20, 20, 24))
            words(im, "大売出し", "WINTER SALE", "dela", "tall", (246, 210, 30), (255, 255, 255))
        else:                                                              # sport: runner's shoes as colour blocks
            im = grad(P, P, (14, 16, 22), (40, 200, 190))
            d = ImageDraw.Draw(im)
            for k in range(22):
                y = rng.uniform(.05, .95) * P
                d.line((rng.uniform(0, .5) * P, y, rng.uniform(.5, 1) * P, y - 60), fill=(*rng.choice([(255, 90, 50), (240, 240, 240), (40, 220, 200)]),), width=rng.randint(3, 16))
            im = im.filter(ImageFilter.GaussianBlur(5))
            words(im, "FASTER HOME", "HALFCOURT DROP 12", "tall", "cond", (255, 255, 255), (255, 120, 60))
        A.paste(im, (i % 4 * P, i // 4 * P))
    return A.convert("RGB").resize((2 * P, P), Image.LANCZOS)


def main(force=False):
    import stores_signs
    ver = os.path.join(CACHE, "version")
    key = f"{VERSION}.{hashlib.sha256(open(__file__, 'rb').read() + open(stores_signs.__file__, 'rb').read()).hexdigest()[:12]}"
    if not force and os.path.exists(ver) and open(ver).read() == key:
        return
    os.makedirs(CACHE, exist_ok=True)
    pack().save(os.path.join(CACHE, "pack.png"))
    screens().save(os.path.join(CACHE, "screen.png"))
    items = []
    for name, (w, h, fn) in stores_signs.SIGNS.items():
        ppm = stores_signs.PPM.get(name, min(300, 1100 / max(w, h)))
        W, H = max(8, round(w * ppm)), max(8, round(h * ppm))
        items.append((name, fn(W, H).convert("RGBA")))
    items.sort(key=lambda t: -t[1].size[1])
    S, x, y, row, rects = 4096, 0, 0, 0, {}
    A = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    for name, im in items:                                                 # shelf packing with a 4 px margin
        w, h = im.size
        if x + w + 4 > S:
            x, y, row = 0, y + row + 4, 0
        if y + h > S:
            raise SystemExit("sign atlas is full: lower PPM")
        A.paste(im, (x, y))
        rects[name] = [(x + 1) / S, 1 - (y + h - 1) / S, (x + w - 1) / S, 1 - (y + 1) / S]
        x, row = x + w + 4, max(row, h)
    H = 1
    while H < y + row:
        H *= 2
    A = A.crop((0, 0, S, H))
    k = S / H
    rects = {n: [r[0], 1 - (1 - r[1]) * k, r[2], 1 - (1 - r[3]) * k] for n, r in rects.items()}
    A.save(os.path.join(CACHE, "sign.png"))
    rects = {n: r + list(stores_signs.SIGNS[n][:2]) for n, r in rects.items()}                     # plus width and height in metres
    json.dump(rects, open(os.path.join(CACHE, "sign.json"), "w"))
    open(ver, "w").write(key)
    print("stores: textures written,", len(rects), "signs,", A.size)


if __name__ == "__main__":
    main()
