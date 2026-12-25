"""Sign atlas of Tokyo: invented shop names in correct Japanese, no brands. -> cache/worldgen/shared/tex/jp_signs_a.png (8192 square, alpha unused).

Fonts (SIL OFL) come from Locations/tokyo/fetch_assets.py. Cells, in pixels from the top left, see ATLAS; style.py takes its UVs from there.
"""
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
FONTS = os.path.join(ROOT, "cache", "tokyo", "font")
S = 4096                                                         # units of ATLAS
Z = 2                                                            # drawn at 8192: letters stay sharp on a sign a few metres from the car
#         x, y of the block, cell width, height, columns, count
ATLAS = {"blade": (0, 0, 128, 640, 32, 32), "floor": (0, 640, 256, 192, 16, 64), "fascia": (0, 1408, 512, 128, 8, 32), "board": (0, 1920, 1024, 512, 4, 8), "film": (0, 2944, 256, 128, 16, 32),
         "poster": (0, 3200, 256, 384, 16, 16), "screen": (0, 3584, 512, 512, 8, 8)}
FN = {"dela": "DelaGothicOne-Regular.ttf", "brush": "YujiBoku-Regular.ttf", "sans": "NotoSansJP.ttf", "mincho": "ShipporiMincho-ExtraBold.ttf"}
W, K, R, Y, G, N, B, C, P, O = (247, 246, 240), (24, 23, 24), (200, 26, 30), (250, 205, 40), (14, 112, 72), (20, 44, 108), (24, 104, 190), (252, 236, 200), (206, 40, 110), (238, 112, 24)
BLADE = [("居酒屋", "ほたる", "brush", R, W), ("カラオケ", "音の森", "dela", Y, R), ("焼鳥", "とり福", "brush", W, K), ("歯科", "あおば", "sans", W, B), ("麻雀", "東風荘", "dela", G, W), ("寿司", "松風", "brush", N, W),
         ("個室酒場", "月の小舟", "mincho", K, C), ("ラーメン", "白波軒", "dela", R, Y), ("漫画喫茶", "ひだまり", "sans", Y, K), ("炭火焼肉", "牛すだれ", "dela", K, R), ("整体", "ほぐし庵", "sans", W, G), ("質", "みなと屋", "mincho", W, R),
         ("喫茶", "ことり", "mincho", (84, 46, 28), C), ("薬", "わかば薬局", "sans", W, G), ("占い", "星見堂", "mincho", (70, 30, 110), Y), ("ビリヤード", "青い玉", "sans", B, W), ("中華料理", "龍眠", "dela", Y, R), ("美容室", "はなうた", "sans", W, P),
         ("酒場", "あかり", "brush", C, K), ("英会話", "みんと", "sans", B, W), ("もつ鍋", "ひげ小路", "brush", K, W), ("時計修理", "刻堂", "mincho", W, N), ("定食", "日なた亭", "dela", W, O), ("眼鏡", "めがね坂", "sans", W, R),
         ("旅館", "松葉", "mincho", W, K), ("ダーツ", "赤い矢", "sans", R, W), ("そば", "三日月庵", "brush", W, N), ("お好み焼", "鉄板丸", "dela", O, W), ("駐車場", "空あり", "sans", B, W), ("囲碁", "石の音", "mincho", W, G), ("天ぷら", "ころも", "brush", C, R), ("立呑", "ちょい坂", "dela", R, W)]
FLOOR = ["麻雀 東風荘", "BAR 灯", "スナック ゆかり", "歯科 あおば", "整体 ほぐし庵", "占い 星見堂", "英会話 みんと", "ネイル つきか", "焼肉 牛すだれ", "居酒屋 ほたる", "鍋 ひげ小路", "ダーツ 赤い矢", "個室 月の小舟", "鉄板 じゅう坊", "漫画喫茶 ひだまり", "美容室 はなうた",
         "寿司 松風", "カフェ ことり", "串揚げ くし丸", "ワイン 葡萄棚", "法律相談 みなと", "まつげ るる", "音楽教室 鈴", "碁会所 石の音", "眼科 ひかり", "おでん まる", "沖縄料理 うみ風", "韓国料理 はる", "珈琲 三番館", "うなぎ 川ぞい", "占いの館 月", "貸会議室 欅",
         "Bar 雨やどり", "ギョーザ 三日月", "写真館 あさひ", "古着 くるみ", "印章 刻堂", "旅行 かもめ", "将棋 桂", "皮膚科 しらかば"]
FASC = ["居酒屋 ほたる", "ラーメン 白波軒", "カラオケ 音の森", "炭火焼鳥 とり福", "わかば薬局", "喫茶 ことり", "牛すだれ", "定食 日なた亭", "三日月庵", "めがね坂", "花 はなみずき", "回転寿司 松風", "ドラッグ わかば", "雑貨 くるみ", "中華 龍眠", "串揚げ くし丸",
        "旅行 かもめ", "チケット みなと", "靴 あしあと", "書店 青い栞", "豆の木 珈琲", "立呑 ちょい坂", "パン 麦ぼうし", "果物 みつや坂", "お好み焼 鉄板丸", "名刺 印刷 刻堂", "カメラ 光画堂", "うどん つるみ", "酒 地酒 山の井", "カレー 香辛亭", "たい焼 ふくふく", "携帯修理 なおし屋"]
FILM = ["個室あり", "宴会", "飲み放題", "生ビール", "本日営業中", "二階席", "無料相談", "予約受付中", "初回半額", "学割", "駅前", "深夜営業", "朝まで", "全席禁煙", "空室あり", "テナント募集"]


def font(k, s):
    f = ImageFont.truetype(os.path.join(FONTS, FN[k]), max(8, int(s)))
    if k == "sans":
        f.set_variation_by_axes([800])
    return f


def put(im, box, text, k, fill, vert=False, pad=.1):
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = box
    w, h, n = x1 - x0, y1 - y0, len(text)
    if not vert:
        z = h * (1 - 2 * pad)
        f = font(k, z)
        l = f.getlength(text)
        if l > w * (1 - pad):
            f = font(k, z * w * (1 - pad) / l)
        d.text(((x0 + x1) / 2, (y0 + y1) / 2), text, font=f, fill=fill, anchor="mm")
        return
    c = min(w * (1 - 2 * pad), h * (1 - pad) / n)
    f = font(k, c)
    step = min(c * 1.16, h * (1 - pad) / n)
    for i, ch in enumerate(text):
        x, y = (x0 + x1) / 2, (y0 + y1) / 2 + (i - (n - 1) / 2) * step
        if ch in "ー":                                            # the long-vowel mark stands upright in vertical setting
            t = Image.new("L", (int(c * 1.4),) * 2, 0)
            ImageDraw.Draw(t).text((c * .7, c * .7), ch, font=f, fill=255, anchor="mm")
            t = t.rotate(-90).transpose(Image.FLIP_LEFT_RIGHT)
            im.paste(fill, (int(x - c * .7), int(y - c * .7)), t)
        elif ch in "ァィゥェォャュョッぁぃぅぇぉゃゅょっ":                 # small kana sit to the upper right
            d.text((x + c * .1, y - c * .1), ch, font=f, fill=fill, anchor="mm")
        else:
            d.text((x, y), ch, font=f, fill=fill, anchor="mm")


def tubes(im, r, n=2, keep=.8):
    """Slightly uneven light behind an acrylic face."""
    a = np.asarray(im, np.float32) / 255
    h, w = a.shape[:2]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    s = x / w if h > w else y / h
    b = keep + (1 - keep) * np.clip(sum(np.exp(-((s - (i + .5) / n) / .2) ** 2) for i in range(n)), 0, 1)
    e = np.minimum.reduce([x, y, w - 1 - x, h - 1 - y]) / min(w, h)
    b *= .7 + .3 * np.clip(e / .07, 0, 1)
    return Image.fromarray((np.clip(a * b[..., None] * r.uniform(.9, 1), 0, 1) * 255).astype(np.uint8))


def cell(kind, i):
    x, y, w, h, c, n = ATLAS[kind]
    i %= n
    return x + i % c * w, y + i // c * h, w, h


def size(kind):
    """Cell in pixels of the drawing, which is Z times finer than the units of ATLAS."""
    return ATLAS[kind][2] * Z, ATLAS[kind][3] * Z


def uv(kind, i, inset=1.5):
    x, y, w, h = cell(kind, i)
    return (x + inset) / S, (y + inset) / S, (x + w - inset) / S, (y + h - inset) / S          # left, top, right, bottom


def picture(r, w, h, k):
    """Abstract poster picture: sun, hills, waves or stripes in two or three inks."""
    pal = [(R, C, N), (N, Y, W), (G, C, O), (P, W, K), (B, W, Y), (O, C, K), (K, Y, R), ((90, 40, 120), P, Y)][k % 8]
    im = Image.new("RGB", (w, h), pal[0])
    d = ImageDraw.Draw(im)
    if k % 4 == 0:
        q = r.uniform(.2, .3) * h
        d.ellipse([w * .62 - q, h * .4 - q, w * .62 + q, h * .4 + q], fill=pal[1])
        for i in range(5):
            y = h * (.62 + .09 * i)
            d.polygon([(0, h)] + [(x, y + np.sin(x / w * 7 + i * 1.3) * h * .05) for x in range(0, w + 8, 8)] + [(w, h)], fill=pal[2] if i % 2 else pal[0])
    elif k % 4 == 1:
        for i in range(9, 0, -1):
            q = i * h * .13
            d.ellipse([w * .75 - q, h - q, w * .75 + q, h + q], fill=pal[1 + i % 2] if i % 3 else pal[0])
    elif k % 4 == 2:
        for i in range(-2, 12):
            d.polygon([(i * w * .12, h), (i * w * .12 + w * .06, h), (i * w * .12 + w * .36, 0), (i * w * .12 + w * .30, 0)], fill=pal[1 + i % 2])
    else:
        for i in range(26):
            x, y, q = r.uniform(0, w), r.uniform(0, h), r.uniform(.03, .16) * h
            d.ellipse([x - q, y - q, x + q, y + q], fill=pal[1 + int(r.integers(2))])
    return im


def draw(out):
    if not os.path.exists(os.path.join(FONTS, FN["sans"])):
        subprocess.run([sys.executable, os.path.join(ROOT, "Locations", "tokyo", "fetch_assets.py")], check=True, stdout=subprocess.DEVNULL)
    r = np.random.default_rng(992)
    A = Image.new("RGB", (S * Z, S * Z), (60, 60, 60))

    def lay(kind, i, im):
        x, y, w, h = cell(kind, i)
        A.paste(im, (x * Z, y * Z))
    for i, (big, name, f, bg, fg) in enumerate(BLADE):
        w, h = size("blade")
        im = Image.new("RGB", (w, h), bg)
        d = ImageDraw.Draw(im)
        cut = int(h * (.60 if len(name) > 3 else .66))
        if i % 3 == 0:
            d.rectangle([0, cut, w, h], fill=fg)
        put(im, (4, 8, w - 4, cut - 6), big, f, fg, True, .07)
        put(im, (w * .16, cut + 4, w * .84, h - 10), name, "sans" if f == "dela" else f, bg if i % 3 == 0 else fg, True, .05)
        lay("blade", i, tubes(im, r))
    for i in range(64):
        w, h = size("floor")
        t = FLOOR[i % len(FLOOR)].split(" ")
        bg, fg = [(W, K), (W, R), (W, N), (Y, K), (R, W), (K, W), (W, G), (C, (90, 40, 20)), (B, W), (W, P), (G, W), (N, C), (W, O), (O, W), (W, K), (K, Y)][(i * 7 + i // 16) % 16]
        im = Image.new("RGB", (w, h), bg)
        d = ImageDraw.Draw(im)
        fl = 2 + (i * 5 + i // 7) % 8
        put(im, (4, 4, w * .27, h * .30), f"{fl}F", "sans", fg)
        put(im, (w * .28, 6, w - 6, h * .36), t[0], "sans", fg)
        put(im, (6, h * .36, w - 6, h - 8), t[1], ("dela", "brush", "mincho", "sans")[(i * 3 + i // 4) % 4], fg, pad=.08)
        if i % 5 == 0:
            d.rectangle([3, 3, w - 4, h - 4], outline=fg, width=3)
        lay("floor", i, tubes(im, r, 2, .85))
    for i, t in enumerate(FASC):
        w, h = size("fascia")
        bg, fg = [(R, W), (W, K), (Y, R), (K, C), (W, G), ((84, 46, 28), C), (N, W), (W, O), (C, R), (W, B), (O, W), (G, W)][(i * 5 + i // 12) % 12]
        im = Image.new("RGB", (w, h), bg)
        put(im, (12, 6, w - 12, h - 6), t, ("dela", "brush", "sans", "mincho")[(i * 3 + i // 4) % 4], fg, pad=.12)
        lay("fascia", i, tubes(im, r, 1, .85))
    big = ["音の森", "牛すだれ", "松風", "白波軒", "青い栞", "ひだまり", "光画堂", "月の小舟"]
    sub = ["カラオケ 駅前すぐ", "炭火焼肉 二階三階", "江戸前寿司", "ラーメン 深夜営業", "本と雑貨", "漫画喫茶 朝まで", "カメラ 買取", "個室酒場 七階"]
    for i in range(8):
        w, h = size("board")
        im = picture(r, w, h, i)
        x0 = 0 if i % 2 else int(w * .44)
        q = Image.new("RGB", (int(w * .56), h), [W, K, C, Y, W, R, N, K][i])
        fg = [R, Y, N, R, B, W, Y, C][i]
        put(q, (16, h * .10, q.width - 16, h * .66), big[i], ("dela", "brush", "brush", "dela", "mincho", "dela", "sans", "mincho")[i], fg)
        put(q, (16, h * .68, q.width - 16, h * .90), sub[i], "sans", fg)
        im.paste(q, (x0, 0))
        lay("board", i, tubes(im, r, 4, .9))
        w, h = size("screen")
        im = picture(r, w, h, i + 3)
        put(im, (20, h * .1 if i % 2 else h * .55, w - 20, h * .42 if i % 2 else h * .9), big[(i + 3) % 8], "dela", W)
        lay("screen", i, im)
    for i in range(32):
        w, h = size("film")
        bg, fg = [(R, W), (W, R), (Y, K), (W, K), (N, W), (W, B), (G, W), (O, W)][(i * 3 + i // 8) % 8]
        im = Image.new("RGB", (w, h), bg)
        put(im, (6, 6, w - 6, h - 6), FILM[i % 16], ("dela", "sans")[i % 2], fg)
        lay("film", i, im)
    for i in range(16):
        w, h = size("poster")
        im = picture(r, w, h, i)
        put(im, (10, h * .68, w - 10, h * .94), FILM[(i * 5) % 16], ("mincho", "dela")[i % 2], W)
        lay("poster", i, im)
    A.save(os.path.join(out, "jp_signs_a.png"))


if __name__ == "__main__":
    draw(sys.argv[1])
