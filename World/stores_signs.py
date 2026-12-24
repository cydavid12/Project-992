"""Lettering of every shop: SIGNS[name] = (width m, height m, draw(W, H) -> RGBA image). Original names; checked for sense per language.
Transparent background = the material shows only the letters (neon, stickers, cut-out letters)."""
import random

from PIL import Image, ImageDraw, ImageFilter

from stores_tex import blob, grad, img, portrait, text

SIGNS, PPM = {}, {}
W0, K0, R0, Y0, CR = (252, 250, 244), (24, 22, 22), (200, 26, 34), (250, 208, 50), (246, 234, 206)
CLEAR = (0, 0, 0, 0)


def sign(name, w, h, ppm=None):
    def reg(fn):
        SIGNS[name] = (w, h, fn)
        if ppm:
            PPM[name] = ppm
        return fn
    return reg


def plate(name, w, h, bg, rows, frame=None, ppm=None, extra=None, shade=.86):
    """Simple board: rows of (text, font, (x0, y0, x1, y1) as fractions, colour[, options])."""
    def draw(W, H):
        im = img(W, H, bg) if len(bg) == 4 else grad(W, H, bg, tuple(int(c * shade) for c in bg))
        d = ImageDraw.Draw(im)
        if extra:
            extra(im, d, W, H)
        if frame:
            t = max(2, int(min(W, H) * .02))
            d.rectangle((t * 1.5, t * 1.5, W - t * 1.5, H - t * 1.5), outline=frame, width=t)
        for s, f, b, c, *o in rows:
            text(im, (b[0] * W, b[1] * H, b[2] * W, b[3] * H), s, f, c, **(o[0] if o else {}))
        return im
    sign(name, w, h, ppm)(draw)


def neon(name, w, h, rows, ppm=None, box=None):
    """Glass tube lettering: bright core in a coloured halo, on nothing."""
    def draw(W, H):
        halo, core = img(W, H, CLEAR), img(W, H, CLEAR)
        for s, f, b, c, *o in rows:
            B = (b[0] * W, b[1] * H, b[2] * W, b[3] * H)
            text(halo, B, s, f, (*c, 255), sw=max(2, int(H * .012)), stroke=(*c, 255), **(o[0] if o else {}))
            text(core, B, s, f, (*[min(255, int(v * .8 + 70)) for v in c], 255), sw=0, **(o[0] if o else {}))
        if box:
            for im, k in ((halo, 3), (core, 1)):
                ImageDraw.Draw(im).rounded_rectangle((W * .02, H * .03, W * .98, H * .97), H * .12, outline=(*(box if im is halo else [min(255, int(v * .8 + 70)) for v in box]), 255), width=max(2, int(H * .012 * k)))
        return Image.alpha_composite(halo, core)
    sign(name, w, h, ppm)(draw)


def poster(name, rows, bg, pic=None, w=.52, h=.74, ppm=None, frame=None, seed=1):
    """Portrait poster; pic = ('food'|'face'|'sky'|'dish', (x0, y0, x1, y1))."""
    def extra(im, d, W, H):
        if not pic:
            return
        kind, b = pic
        rng = random.Random(name + str(seed))
        a, c = int((b[2] - b[0]) * W), int((b[3] - b[1]) * H)
        if kind == "face":
            p = portrait(rng, a, c)
        elif kind == "sky":
            p = grad(a, c, (250, 170, 90), (40, 80, 150))
            q = ImageDraw.Draw(p)
            q.ellipse((a * .55, c * .3, a * .8, c * .3 + a * .25), fill=(255, 240, 190))
            pts = [(0, c)] + [(a * i / 9, c * rng.uniform(.55, .85)) for i in range(10)] + [(a, c)]
            q.polygon(pts, fill=(24, 40, 60))
        elif kind == "dish":                                               # round bowl seen from above
            p = grad(a, c, (110, 60, 30), (60, 30, 18))
            q = ImageDraw.Draw(p)
            r = min(a, c) * .46
            x, y = a / 2, c / 2
            q.ellipse((x - r, y - r, x + r, y + r), fill=(236, 230, 220))
            q.ellipse((x - r * .88, y - r * .88, x + r * .88, y + r * .88), fill=(168, 96, 36))
            for i in range(60):
                t, s = rng.uniform(0, 6.28), rng.uniform(0, r * .7)
                import math
                X, Y = x + s * math.cos(t), y + s * math.sin(t)
                q.arc((X - r * .3, Y - r * .3, X + r * .3, Y + r * .3), rng.randint(0, 360), rng.randint(0, 360) + 90, fill=(244, 214, 130), width=max(2, int(r * .03)))
            for X, Y, s, col in ((-.35, -.3, .3, (214, 150, 120)), (-.05, -.42, .3, (206, 138, 106)), (.38, .1, .24, (250, 246, 236)), (-.3, .35, .22, (30, 60, 30))):
                q.ellipse((x + (X - s) * r, y + (Y - s) * r, x + (X + s) * r, y + (Y + s) * r), fill=col, outline=tuple(int(v * .7) for v in col), width=2)
            q.ellipse((x + .30 * r, y + .02 * r, x + .46 * r, y + .18 * r), fill=(240, 150, 30))
        else:
            p = blob(rng, a, c, [(226, 170, 90), (190, 110, 50), (246, 220, 150), (200, 60, 40), (90, 140, 50)], 60, .012)
        im.paste(p, (int(b[0] * W), int(b[1] * H)))
    plate(name, w, h, bg, rows, frame, ppm, extra, .94)


def menu(name, w, h, bg, title, items, ink, tf="chalk", bf="chalk", cols=1, tcol=None, ppm=None, frame=None):
    rows = [(title, tf, (.08, .03, .92, .15), tcol or ink)] if title else []
    top = .19 if title else .05
    n = -(-len(items) // cols)
    step = (.95 - top) / n
    for i, (a, b) in enumerate(items):
        c, r = i // n, i % n
        x0, x1 = .06 + c * .92 / cols, .06 + (c + 1) * .92 / cols - .06
        y = top + r * step
        cut = x1 - (x1 - x0) * .28
        rows += [(a, bf, (x0, y + step * .14, cut - .01, y + step * .82), ink, {"align": "l", "fit": .8})]
        if b:
            rows += [(b, bf, (cut, y + step * .14, x1, y + step * .82), tcol or ink, {"align": "r", "fit": .8})]
    plate(name, w, h, bg, rows, frame, ppm)


# ---------------------------------------------------------------- Tokyo
def _stripe(cols, y0=.72):
    def f(im, d, W, H):
        k = (1 - y0) / len(cols)
        for i, c in enumerate(cols):
            d.rectangle((0, (y0 + i * k) * H, W, (y0 + (i + 1) * k) * H), fill=c)
    return f


PLUM, APR = (112, 34, 84), (246, 150, 60)
plate("konbini", 6.0, .78, W0, [("ほしまち", "dela", (.05, .10, .34, .66), PLUM), ("HOSHIMACHI STORE", "geo", (.37, .24, .72, .56), PLUM), ("24時間", "sans", (.80, .18, .95, .58), APR)], ppm=230, extra=_stripe([APR, PLUM]), shade=.97)
plate("konbini_blade", .9, .9, W0, [("ほし\u200b".strip("\u200b"), "dela", (.12, .10, .88, .44), PLUM), ("まち", "dela", (.12, .42, .88, .72), PLUM)], extra=_stripe([APR, PLUM], .78), shade=.97)
plate("k_services", 1.5, .24, W0, [("酒 ・ たばこ", "sans", (.03, .15, .40, .85), K0), ("ATM", "sans", (.44, .15, .62, .85), (20, 90, 170)), ("宅配便", "sans", (.68, .15, .97, .85), (30, 120, 60))])
poster("k_onigiri", [("おにぎり", "dela", (.06, .04, .94, .20), W0), ("全品", "sans", (.06, .72, .36, .82), W0), ("30円引き", "dela", (.06, .80, .94, .97), Y0)], (196, 40, 40), ("food", (.08, .23, .92, .70)))
poster("k_coffee", [("淹れたて", "brush", (.08, .05, .92, .17), (70, 40, 24)), ("珈琲", "brush", (.18, .17, .82, .38), (70, 40, 24)), ("Rサイズ 120円", "sans", (.08, .85, .92, .96), R0)], CR, ("dish", (.18, .42, .82, .82)))
poster("k_job", [("アルバイト", "sans", (.06, .05, .94, .20), K0), ("募集中", "dela", (.06, .22, .94, .46), R0), ("深夜 時給 1,650円〜", "sans", (.06, .54, .94, .64), K0), ("お気軽にお声がけ下さい", "light", (.06, .70, .94, .78), K0)], (250, 230, 90))
poster("k_nenga", [("年賀状", "brush", (.10, .05, .90, .30), R0), ("印刷 受付中", "sans", (.10, .33, .90, .45), K0), ("早割 20%", "dela", (.10, .80, .90, .95), R0)], W0, ("sky", (.10, .48, .90, .78)))
poster("k_nikuman", [("あつあつ", "brush", (.08, .05, .92, .20), W0), ("肉まん", "dela", (.06, .20, .94, .44), Y0), ("150円", "dela", (.30, .82, .94, .97), W0)], (150, 40, 24), ("food", (.12, .47, .88, .80)))
plate("k_push", .30, .12, W0, [("自動ドア", "sans", (.06, .12, .94, .88), (20, 90, 170))])
plate("k_camera", .30, .20, (250, 220, 40), [("防犯カメラ", "sans", (.06, .08, .94, .48), K0), ("作動中", "sans", (.06, .50, .94, .94), R0)])
plate("k_tray", .9, .14, (30, 120, 70), [("お弁当 ・ おにぎり", "sans", (.04, .14, .96, .86), W0)])
plate("k_drink", .9, .14, (20, 90, 170), [("お飲みもの", "sans", (.04, .14, .96, .86), W0)])
plate("k_hot", .9, .14, (200, 60, 30), [("揚げもの ・ 中華まん", "sans", (.04, .14, .96, .86), W0)])
plate("k_trash", .9, .16, W0, [("もえるゴミ", "sans", (.03, .16, .30, .84), R0), ("ビン・カン", "sans", (.36, .16, .64, .84), (20, 90, 170)), ("ペット", "sans", (.72, .16, .96, .84), (30, 120, 60))])
plate("ramen", 4.0, .85, (58, 30, 18), [("麺処", "brush", (.05, .22, .19, .78), CR), ("灯火", "brush", (.24, .08, .62, .92), CR), ("醤油 ・ 味噌 ・ 塩", "brush", (.67, .32, .95, .68), Y0)], ppm=220, shade=.7)
plate("noren", 2.2, .62, (150, 26, 24), [(c, "brush", (.02 + i * .25, .14, .23 + i * .25, .86), W0) for i, c in enumerate("らーめん")], ppm=300)
menu("r_menu", .75, 1.1, W0, "お品書き", [("醤油ラーメン", "850円"), ("味噌ラーメン", "900円"), ("塩ラーメン", "850円"), ("チャーシュー麺", "1,150円"), ("餃子 六個", "400円"), ("味玉", "120円"), ("ライス", "150円"), ("生ビール", "550円")], K0, "brush", "brush", tcol=R0, frame=(120, 60, 30))
poster("r_photo", [("特製", "brush", (.04, .02, .34, .16), Y0), ("味噌", "brush", (.36, .02, .96, .20), W0), ("1,100円", "dela", (.20, .84, .96, .98), Y0)], (80, 16, 12), ("dish", (.05, .22, .95, .82)), w=.6, h=.8)
plate("r_open", .32, .62, (186, 30, 24), [("営業中", "brush", (.14, .05, .86, .95), W0, {"vert": True})])
plate("r_ticket", .5, .13, (20, 60, 130), [("食券をお求め下さい", "sans", (.04, .16, .96, .84), W0)])
plate("r_lantern", .5, .8, (206, 40, 24), [("らーめん", "brush", (.28, .06, .72, .94), K0, {"vert": True})], shade=.96)
for i, s in enumerate(["醤油", "味噌", "塩", "餃子", "焼豚", "冷酒", "味玉", "海苔"]):
    plate(f"r_slip{i}", .11, .42, CR, [(s, "brush", (.10, .06, .90, .66), K0, {"vert": True}), (["850", "900", "850", "400", "350", "600", "120", "100"][i], "sans", (.10, .74, .90, .88), R0)])
plate("arcade", 6.6, 1.1, (28, 22, 90), [("ゲームパーク", "dela", (.04, .12, .52, .60), Y0, {"sw": 6, "stroke": (200, 30, 90)}), ("ピコラ", "dela", (.56, .06, .96, .92), W0, {"sw": 8, "stroke": (20, 150, 200)}), ("CRANE GAMES  ・  MEDALS  ・  PHOTO", "sans", (.05, .68, .52, .86), W0)], ppm=190, shade=1.0)
plate("a_ufo", 2.2, .38, (230, 40, 110), [("クレーンゲーム 1プレイ 100円", "dela", (.03, .16, .97, .84), W0)], shade=1.0)
plate("a_floors", .7, 1.4, (250, 250, 250), [("3F", "tall", (.06, .05, .28, .22), R0), ("音楽ゲーム", "sans", (.32, .07, .95, .20), K0), ("2F", "tall", (.06, .28, .28, .45), R0), ("メダルゲーム", "sans", (.32, .30, .95, .43), K0), ("1F", "tall", (.06, .51, .28, .68), R0), ("クレーンゲーム", "sans", (.32, .53, .95, .66), K0), ("B1", "tall", (.06, .74, .28, .91), R0), ("プリント写真", "sans", (.32, .76, .95, .89), K0)])
poster("a_new", [("新登場", "dela", (.06, .03, .94, .20), Y0), ("ふわふわ", "dela", (.06, .74, .94, .86), W0), ("くじら便", "dela", (.06, .85, .94, .97), W0)], (20, 90, 180), ("sky", (.06, .22, .94, .72)))
GRN = (12, 128, 80)
plate("drug", 6.2, .85, Y0, [("薬", "dela", (.02, .08, .12, .92), R0), ("七草堂", "dela", (.15, .10, .46, .90), GRN), ("くすり ・ 化粧品 ・ 日用品", "sans", (.50, .26, .84, .74), K0), ("免税", "dela", (.87, .20, .98, .80), R0)], ppm=220, shade=.96)
plate("d_rx", 1.3, .28, GRN, [("処方せん受付", "sans", (.05, .14, .95, .86), W0)])
plate("d_sale", 1.6, .30, R0, [("本日限り ポイント5倍", "dela", (.03, .14, .97, .86), Y0)], shade=1.0)
plate("d_tax", 1.2, .28, W0, [("免税 TAX FREE", "sans", (.05, .14, .95, .86), R0)])
for i, (a, b) in enumerate([("マスク", "298円"), ("のど飴", "128円"), ("洗剤", "198円"), ("目薬", "498円"), ("化粧水", "798円"), ("カイロ", "248円")]):
    plate(f"d_pop{i}", .42, .30, [(250, 230, 40), (250, 250, 250), (255, 150, 170)][i % 3], [(a, "dela", (.05, .05, .95, .42), K0), (b, "dela", (.05, .42, .95, .96), R0)], shade=1.0)

# ---------------------------------------------------------------- New York
AWN = (18, 84, 52)
plate("deli", 6.6, .62, AWN, [("CORNER ROSE DELI", "tall", (.22, .08, .78, .62), W0, {"track": .04}), ("FLOWERS  •  SANDWICHES  •  FRESH FRUIT  •  COLD BEER  •  OPEN 24 HOURS", "cond", (.10, .68, .90, .92), Y0)], ppm=230)
plate("deli_side", 1.6, .42, AWN, [("CORNER ROSE", "tall", (.06, .10, .94, .56), W0), ("DELI & GROCERY", "cond", (.12, .62, .88, .90), Y0)])
neon("n_open", .62, .30, [("OPEN", "geo", (.12, .22, .88, .80), (255, 40, 40))], box=(40, 110, 255), ppm=420)
neon("n_beer", .70, .34, [("COLD BEER", "swash", (.06, .16, .94, .86), (60, 220, 255))], ppm=420)
neon("n_deli", .9, .34, [("Sandwiches", "lob", (.05, .10, .95, .90), (255, 150, 30))], ppm=420)
menu("d_board", 1.15, .72, (20, 22, 24), "BREAKFAST ALL DAY", [("BACON EGG & CHEESE", "5.50"), ("SAUSAGE EGG & CHEESE", "5.75"), ("BAGEL W/ CREAM CHEESE", "3.50"), ("HOT PASTRAMI", "11.95"), ("TURKEY & SWISS", "9.95"), ("CHOPPED CHEESE", "8.50"), ("TUNA MELT", "9.50"), ("COFFEE  SM / LG", "1.75 / 2.50")], W0, "tall", "cond", 2, Y0)
plate("d_atm", .42, .42, (20, 60, 160), [("ATM", "tall", (.08, .10, .92, .62), W0), ("INSIDE", "cond", (.14, .66, .86, .90), Y0)])
plate("d_ice", .8, .2, W0, [("ICE  •  $3.99 BAG", "tall", (.05, .14, .95, .86), (20, 80, 180))])
plate("d_flower", .55, .32, W0, [("ROSES", "tall", (.06, .06, .94, .48), R0), ("DOZEN $14.99", "tall", (.06, .50, .94, .94), K0)])
plate("d_fruit", .55, .32, (250, 224, 50), [("BANANAS", "tall", (.06, .06, .94, .48), K0), ("4 FOR $1", "tall", (.06, .50, .94, .94), R0)])
plate("d_push", .16, .07, K0, [("PULL", "cond", (.1, .1, .9, .9), W0)])
plate("diner", 5.8, .95, (150, 156, 160), [("MARLOW", "deco", (.04, .12, .50, .88), (190, 24, 30)), ("DINER", "deco", (.56, .12, .96, .88), (20, 50, 110))], ppm=200, shade=.7)
neon("n_diner", 3.0, .7, [("Marlow Diner", "swash", (.03, .05, .97, .95), (255, 60, 50))], ppm=300)
neon("n_eat", .55, .9, [("EAT", "tall", (.14, .08, .86, .92), (60, 230, 200), {"vert": True})], box=(255, 60, 90), ppm=360)
menu("di_menu", 1.6, .55, (16, 40, 70), None, [("TWO EGGS ANY STYLE", "9.50"), ("SHORT STACK", "8.95"), ("PATTY MELT", "14.50"), ("MEATLOAF PLATTER", "17.95"), ("MATZO BALL SOUP", "7.50"), ("CHERRY PIE", "6.50"), ("BLACK & WHITE SHAKE", "8.00"), ("BOTTOMLESS COFFEE", "3.25")], W0, "tall", "cond", 2, Y0)
plate("pizza", 4.4, .8, (180, 28, 26), [("OVEN 29", "tall", (.04, .10, .46, .90), W0), ("PIZZA", "lob", (.50, .02, .96, .98), Y0)], ppm=220)
neon("n_pizza", 1.0, .42, [("Hot Slices", "lob", (.04, .06, .96, .94), (255, 70, 40))], ppm=360)
menu("pz_menu", 1.8, .62, W0, None, [("PLAIN SLICE", "3.50"), ("PEPPERONI", "4.75"), ("GRANDMA SQUARE", "5.25"), ("WHITE SLICE", "5.00"), ("GARLIC KNOTS (4)", "3.00"), ("CALZONE", "9.00"), ('18" PIE', "24.00"), ("FOUNTAIN SODA", "2.50")], (150, 20, 20), "tall", "tall", 2, K0)
plate("news", 3.0, .34, (20, 40, 90), [("NEWSPAPERS   MAGAZINES   CANDY   COLD DRINKS", "cond", (.03, .16, .97, .84), W0)], ppm=280)
plate("sneaker", 5.0, .8, (18, 18, 20), [("HALFCOURT", "tall", (.06, .10, .70, .90), W0, {"track": .06}), ("SNEAKERS & GEAR", "cond", (.73, .34, .96, .66), (255, 90, 30))], ppm=200, shade=1.0)
poster("sn_drop", [("DROP 12", "tall", (.06, .03, .94, .24), W0), ("SATURDAY 10 AM", "cond", (.06, .88, .94, .96), W0)], (240, 80, 30), ("face", (.06, .27, .94, .85)), w=.9, h=1.3)
plate("elec", 4.6, .75, (250, 210, 30), [("VOLT & WIRE", "tall", (.04, .08, .58, .92), (190, 20, 26)), ("PHONES • CAMERAS • REPAIR", "cond", (.61, .30, .97, .70), K0)], ppm=200, shade=1.0)
plate("el_unlock", 1.4, .3, (190, 20, 26), [("WE FIX CRACKED SCREENS", "tall", (.04, .14, .96, .86), Y0)], shade=1.0)
plate("pharm", 5.4, .72, (20, 60, 110), [("HARGROVE", "didone", (.05, .12, .50, .88), W0), ("PHARMACY", "geo", (.54, .26, .95, .76), W0)], ppm=200)
neon("n_rx", .5, .5, [("Rx", "didone", (.14, .14, .86, .86), (60, 255, 150))], box=(60, 255, 150), ppm=420)
poster("ph_flu", [("FLU SHOTS", "tall", (.06, .05, .94, .22), W0), ("NO APPOINTMENT", "cond", (.06, .82, .94, .90), W0), ("WALK IN TODAY", "cond", (.06, .90, .94, .97), Y0)], (20, 110, 160), ("face", (.10, .25, .90, .78)))
plate("theatre", 5.4, .7, (110, 14, 22), [("THE ALDERMERE", "deco", (.06, .14, .94, .86), (252, 214, 120))], ppm=200)
poster("th_play", [("THE LAST", "deco", (.08, .04, .92, .16), CR), ("FERRY HOME", "deco", (.06, .16, .94, .28), CR), ("A NEW PLAY", "geo", (.24, .88, .76, .93), CR)], (24, 34, 60), ("sky", (.08, .32, .92, .85)), w=.95, h=1.45, frame=(200, 160, 80))
poster("th_music", [("SIX NIGHTS", "deco", (.06, .04, .94, .18), Y0), ("IN MARCH", "deco", (.14, .18, .86, .30), Y0), ("EVENINGS AT 8 — MATINEE SUNDAY", "geo", (.06, .90, .94, .95), W0)], (110, 16, 40), ("face", (.12, .33, .88, .87)), w=.95, h=1.45, frame=(200, 160, 80))
plate("th_box", 1.1, .22, (20, 16, 14), [("BOX OFFICE", "deco", (.06, .16, .94, .84), (252, 214, 120))])

# ---------------------------------------------------------------- Miami
neon("hotel", 4.2, .8, [("Hotel Coravel", "script", (.03, .02, .97, .98), (255, 90, 160))], ppm=260)
menu("h_menu", .55, .8, (250, 246, 238), "CORAVEL TERRACE", [("STONE CRAB", "42"), ("CEVICHE", "19"), ("GROUPER SANDWICH", "24"), ("KEY LIME PIE", "12"), ("MOJITO", "16"), ("COLD BREW", "6")], (30, 80, 90), "deco", "geo", tcol=(220, 80, 100), frame=(30, 140, 150))
plate("surf", 5.0, .85, (250, 246, 236), [("SALTLINE", "tall", (.05, .10, .50, .90), (14, 110, 130), {"track": .06}), ("Surf Shop", "swash", (.55, .06, .95, .94), (240, 100, 60))], ppm=200, shade=.95)
plate("su_rent", .6, .9, (14, 110, 130), [("BOARD", "tall", (.08, .05, .92, .24), W0), ("RENTALS", "tall", (.08, .25, .92, .44), W0), ("2 HR  $25", "cond", (.10, .52, .90, .66), Y0), ("ALL DAY  $45", "cond", (.10, .70, .90, .84), Y0)])
plate("helado", 4.6, .85, (250, 150, 170), [("Dos Palmas", "script", (.03, .02, .60, .98), W0), ("HELADOS & PALETAS", "geo", (.64, .34, .97, .68), (120, 30, 60))], ppm=200, shade=.95)
menu("he_menu", 1.5, .7, (255, 246, 240), "SABORES", [("Mamey", "5.50"), ("Coco", "5.50"), ("Guayaba", "5.50"), ("Mango", "5.50"), ("Dulce de leche", "6.00"), ("Café", "5.50"), ("Fresa", "5.50"), ("Paleta de lima", "4.00")], (120, 30, 60), "script", "geo", 2)
plate("ventanita", 4.2, .75, (250, 244, 226), [("La Colmena", "lob", (.04, .04, .54, .96), (180, 30, 30)), ("CAFÉ CUBANO • PASTELITOS • SÁNDWICHES", "cond", (.57, .34, .97, .66), (20, 60, 120))], ppm=220, shade=.95)
menu("ve_menu", 1.5, .8, (20, 60, 120), "VENTANITA", [("Cafecito", "1.75"), ("Cortadito", "2.50"), ("Colada", "3.25"), ("Café con leche", "4.00"), ("Pastelito de guayaba", "2.75"), ("Croqueta de jamón", "1.75"), ("Tostada", "3.00"), ("Sándwich cubano", "11.00")], W0, "tall", "cond", 2, Y0)

# ---------------------------------------------------------------- Dubai
plate("cars", 9.0, .9, CLEAR, [("AL NAJM MOTORS", "geo", (.02, .16, .58, .84), (*W0, 255), {"track": .10}), ("النجم للسيارات", "arab", (.64, .06, .98, .94), (*W0, 255))], ppm=110)
plate("jewel", 3.8, .62, CLEAR, [("DURRA", "didone", (.03, .06, .42, .94), (255, 224, 160, 255), {"track": .14}), ("مجوهرات درّة", "arab", (.50, .02, .98, .98), (255, 224, 160, 255))], ppm=240)
plate("dcafe", 4.4, .6, CLEAR, [("DALLA CAFÉ", "geo", (.02, .14, .52, .86), (*W0, 255), {"track": .06}), ("مقهى الدلّة", "arab", (.60, .02, .98, .98), (*W0, 255))], ppm=220)
plate("metro", 5.0, .62, (20, 44, 92), [("Metro", "geo", (.12, .14, .34, .88), W0), ("المترو", "arab", (.38, .06, .58, .96), W0), ("Palm Gardens", "geo", (.63, .16, .96, .50), (150, 210, 250)), ("حدائق النخيل", "arab", (.66, .52, .96, .96), (150, 210, 250))], ppm=210, shade=1.0,
      extra=lambda im, d, W, H: (d.ellipse((H * .16, H * .16, H * .84, H * .84), fill=(240, 90, 40)), d.polygon([(H * .5, H * .26), (H * .70, H * .6), (H * .30, H * .6)], fill=W0)))
menu("dc_menu", .5, .75, (34, 30, 28), "DALLA", [("Karak chai", "12"), ("Arabic coffee", "18"), ("Flat white", "24"), ("Date cake", "32"), ("Manakish", "28"), ("Mint lemonade", "26")], (240, 220, 180), "didone", "geo")

# ---------------------------------------------------------------- Amalfi
plate("ceramica", 3.4, .62, (250, 246, 234), [("Ceramiche Bellomare", "didone", (.06, .10, .94, .64), (24, 60, 140)), ("DIPINTE A MANO", "geo", (.30, .70, .70, .88), (24, 60, 140))], frame=(230, 180, 40), ppm=260, shade=.95)
plate("limoni", 3.4, .62, (250, 214, 60), [("Limoni & Sole", "lob", (.06, .06, .94, .68), (30, 100, 50)), ("FRUTTA E VERDURA  •  LIMONCELLO ARTIGIANALE", "geo", (.12, .72, .88, .90), (30, 100, 50))], ppm=260, shade=.95)
menu("li_board", .6, .85, (34, 38, 36), "Oggi", [("Limoni", "€ 3,50/kg"), ("Pomodorini", "€ 4,00/kg"), ("Arance", "€ 2,50/kg"), ("Fichi", "€ 6,00/kg"), ("Granita al limone", "€ 4,00"), ("Spremuta", "€ 4,50")], W0, tcol=Y0, frame=(120, 80, 50))
plate("gelato", 3.4, .62, (244, 232, 214), [("Gelateria del Molo", "script", (.05, .02, .95, .74), (160, 60, 70)), ("PRODUZIONE PROPRIA", "geo", (.30, .76, .70, .93), (90, 60, 40))], ppm=260, shade=.95)
menu("ge_menu", .7, .95, (250, 244, 232), "Gelato", [("Cono piccolo", "€ 3,00"), ("Cono medio", "€ 4,00"), ("Cono grande", "€ 5,00"), ("Coppetta", "€ 3,50"), ("Brioche", "€ 5,50"), ("Panna", "€ 0,80")], (110, 50, 50), "script", "geo", frame=(200, 150, 110))
for i, s in enumerate(["Limone", "Pistacchio", "Nocciola", "Fragola", "Stracciatella", "Cioccolato", "Fior di latte", "Amarena", "Caffè", "Melone"]):
    plate(f"ge_f{i}", .15, .055, W0, [(s, "lob", (.05, .08, .95, .92), (90, 40, 40))], ppm=700)
plate("bar", 3.0, .55, (30, 70, 80), [("Bar La Terrazza", "lob", (.06, .06, .94, .72), W0), ("CAFFÈ  •  APERITIVI  •  PANINI", "geo", (.16, .74, .84, .92), CR)], ppm=260)
menu("ba_menu", .6, .85, (34, 38, 36), "Aperitivo", [("Spritz", "€ 7,00"), ("Birra alla spina", "€ 5,00"), ("Limonata", "€ 4,50"), ("Bruschetta", "€ 6,00"), ("Caprese", "€ 9,00"), ("Caffè", "€ 1,50")], W0, tcol=Y0, frame=(120, 80, 50))
plate("tabacchi", 2.9, .52, (24, 34, 72), [("TABACCHI", "geo", (.04, .12, .62, .72), W0, {"track": .08}), ("Rivendita N. 4", "geo", (.66, .28, .96, .62), W0), ("CARTOLINE  •  BIGLIETTI AUTOBUS  •  VALORI BOLLATI", "geo", (.05, .78, .95, .93), Y0)], ppm=260)
plate("tb_T", .5, .75, (24, 34, 72), [("T", "didone", (.14, .10, .86, .78), W0), ("TABACCHI", "geo", (.12, .82, .88, .92), W0)], frame=W0)
for i in range(8):
    poster(f"postcard{i}", [(["Saluti dal mare", "La Costa", "Estate", "Saluti", "Il Golfo", "Baci", "Tramonto", "La Marina"][i], "script", (.06, .74, .94, .97), W0)], [(20, 110, 170), (240, 150, 60), (30, 130, 120), (230, 90, 80)][i % 4], ("sky", (0, 0, 1, .72)), w=.15, h=.105, ppm=600, seed=i)

# ---------------------------------------------------------------- Nocturne
plate("books", 4.6, .62, (20, 44, 36), [("CORVIN & DAUGHTER", "didone", (.05, .10, .95, .64), (226, 190, 110), {"track": .05}), ("OLD & RARE BOOKS BOUGHT AND SOLD", "geo", (.24, .72, .76, .88), (226, 190, 110))], ppm=230)
plate("pawn", 4.4, .72, (26, 22, 20), [("MERCER LOAN CO.", "tall", (.14, .10, .86, .66), Y0, {"track": .04}), ("WATCHES  •  INSTRUMENTS  •  TOOLS  •  JEWELRY", "cond", (.16, .72, .84, .92), W0)], ppm=230)
neon("n_loans", 1.0, .40, [("LOANS", "geo", (.05, .14, .95, .86), (255, 60, 40))], ppm=360)
neon("n_gold", 1.2, .34, [("WE BUY GOLD", "geo", (.04, .14, .96, .86), (255, 190, 40))], ppm=360)
plate("courier", 6.0, .70, (22, 22, 26), [("The Night Courier", "black", (.08, .04, .92, .96), (236, 226, 200))], ppm=200)
neon("n_press", 1.1, .32, [("LATE EDITION", "cond", (.04, .10, .96, .90), (255, 60, 40))], ppm=360)
plate("nightrx", 4.8, .70, (14, 60, 52), [("ALL-NIGHT PHARMACY", "geo", (.06, .20, .94, .80), W0, {"track": .05})], ppm=210)

# ---------------------------------------------------------------- Alps and Norway
plate("baecker", 3.6, .60, (112, 66, 34), [("Bäckerei Steinmatt", "didone", (.05, .08, .95, .66), (252, 232, 190)), ("HOLZOFENBROT  •  KONDITOREI  •  SEIT 1928", "geo", (.14, .72, .86, .90), (252, 232, 190))], ppm=260)
menu("bk_board", .6, .85, (34, 38, 36), "Heute frisch", [("Bauernbrot", "6.80"), ("Nusszopf", "4.50"), ("Gipfeli", "1.60"), ("Apfelstrudel", "5.50"), ("Kaffee", "4.80"), ("Tagessuppe", "9.50")], W0, tcol=Y0, frame=(120, 80, 50))
plate("ski", 4.6, .70, (196, 30, 36), [("SKIVERLEIH HANGWIND", "tall", (.04, .10, .96, .66), W0, {"track": .04}), ("VERLEIH  •  SERVICE  •  SKI  •  SCHUHE  •  SCHLITTEN", "cond", (.14, .73, .86, .92), W0)], ppm=230)
menu("sk_board", .7, .95, W0, "Verleih pro Tag", [("Ski Allround", "CHF 38"), ("Ski Premium", "CHF 54"), ("Skischuhe", "CHF 19"), ("Snowboard", "CHF 42"), ("Schlitten", "CHF 15"), ("Helm", "CHF 8")], (30, 40, 60), "tall", "cond", tcol=R0)
plate("grocer_no", 4.6, .66, (20, 70, 110), [("Bryggehandelen", "lob", (.05, .06, .62, .94), W0), ("DAGLIGVARER  •  POST  •  AGN", "cond", (.66, .32, .96, .68), Y0)], ppm=230)
plate("havn", 3.4, .55, (240, 236, 224), [("Havnekafeen", "lob", (.06, .06, .94, .94), (130, 30, 30))], ppm=260, shade=.95)
menu("ha_board", .6, .85, (34, 38, 36), "Dagens", [("Fiskesuppe", "189,-"), ("Vaffel m/ syltetøy", "65,-"), ("Kanelbolle", "49,-"), ("Reker", "175,-"), ("Kaffe", "39,-"), ("Kakao m/ krem", "55,-")], W0, tcol=Y0, frame=(120, 80, 50))
plate("fuel", 7.0, .80, (240, 244, 246), [("HAVBRIS", "geo", (.07, .16, .40, .88), (10, 90, 120), {"track": .10}), ("DØGNÅPENT", "cond", (.76, .32, .94, .70), (10, 90, 120))], ppm=160, extra=lambda im, d, W, H: d.rectangle((0, H * .86, W, H), fill=(240, 120, 40)), shade=1.0)
plate("fu_price", 1.5, 3.2, (10, 90, 120), [("HAVBRIS", "geo", (.10, .03, .90, .16), W0), ("95", "tall", (.08, .22, .30, .38), W0), ("20,94", "tall", (.36, .22, .94, .38), (255, 190, 60)), ("98", "tall", (.08, .42, .30, .58), W0), ("22,86", "tall", (.36, .42, .94, .58), (255, 190, 60)), ("Diesel", "cond", (.06, .64, .34, .76), W0), ("19,72", "tall", (.36, .62, .94, .78), (255, 190, 60)), ("DØGNÅPENT", "cond", (.12, .86, .88, .95), W0)], ppm=230, shade=1.0)
for i, s in enumerate(["1", "2", "3", "4"]):
    plate(f"fu_{i + 1}", .4, .4, W0, [(s, "tall", (.2, .08, .8, .92), (10, 90, 120))])
plate("fu_shop", 2.6, .4, (240, 120, 40), [("KAFFE  •  POLSER  •  BOLLER", "cond", (.05, .18, .95, .82), W0)], ppm=240)


# ---------------------------------------------------------------- shared small print
@sign("receipts", .3, .4)
def _notes(W, H):
    rng, im = random.Random(3), img(W, H, CLEAR)
    d = ImageDraw.Draw(im)
    for i in range(7):
        x, y, w, h = rng.uniform(0, .6) * W, rng.uniform(0, .7) * H, W * .34, H * .24
        d.rectangle((x, y, x + w, y + h), fill=(*rng.choice([(250, 248, 240), (250, 236, 130), (200, 226, 240)]), 255))
        for j in range(5):
            d.line((x + 5, y + 8 + j * h / 6, x + w * rng.uniform(.5, .9), y + 8 + j * h / 6), fill=(80, 80, 90, 255), width=2)
    return im


@sign("payment", .24, .16)
def _pay(W, H):
    rng, im = random.Random(5), img(W, H, CLEAR)
    d = ImageDraw.Draw(im)
    for i in range(6):
        x, y = (i % 3) * W / 3 + 3, (i // 3) * H / 2 + 3
        c = [(20, 60, 140), (214, 60, 40), (30, 130, 90), (240, 236, 230), (40, 40, 46), (240, 170, 40)][i]
        d.rounded_rectangle((x, y, x + W / 3 - 6, y + H / 2 - 6), 6, fill=(*c, 255))
        d.rectangle((x + 6, y + 10, x + W / 3 - 14, y + 16), fill=(255, 255, 255, 200))
        d.ellipse((x + W / 3 - 26, y + H / 2 - 26, x + W / 3 - 12, y + H / 2 - 12), fill=(255, 255, 255, 160))
    return im


for _i in range(4):                                                        # what the television wall shows
    def _tv(W, H, i=_i):
        import math
        rng = random.Random(40 + i)
        im = grad(W, H, [(20, 90, 190), (240, 130, 60), (30, 60, 90), (90, 170, 220)][i], [(150, 210, 240), (90, 30, 80), (10, 14, 30), (240, 246, 250)][i])
        d = ImageDraw.Draw(im)
        for k in range(3):
            c = [(16, 70, 60), (40, 20, 50), (230, 170, 60), (40, 110, 60)][i]
            pts = [(0, H)] + [(W * j / 24, H * (.45 + .17 * k + .10 * math.sin(j * (.5 + .2 * k) + i + k) + rng.uniform(-.02, .02))) for j in range(25)] + [(W, H)]
            d.polygon(pts, fill=tuple(int(v * (1.3 - .35 * k)) for v in c))
        return im
    sign(f"tv{_i}", 1.0, .58, 260)(_tv)
