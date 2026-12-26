#!/usr/bin/env python3
"""Signs, cards and small signs of the ordinary shop fronts, drawn by code -> Handoff/renders/shops/atlas/signs.webp (4096 x 3072, committed).
    56 signs of 1024 x 144 (4 across): colour = the whole board, alpha = letters and drawing only, so one cell serves as painted board, light box, cut letters, awning print and lettering on glass.
    32 cards of 256 x 384 from y = 2016 (menus, hours, sales, posters, stickers; alpha = paper), 16 square signs of 256 from y = 2784. No photographs, no real names. Fonts: SIL OFL (Google Fonts), only as pixels."""
import math, os, random, sys, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", "..")); sys.path[:0] = [HERE, os.path.join(ROOT, "World")]
from PIL import Image, ImageDraw, ImageFilter, ImageFont                                                                # noqa: E402
import stores_tex as X                                                                                                    # noqa: E402
from front_data import BLADES, T                                                                                          # noqa: E402
X.FONTS["black2"] = ("ofl/archivoblack/ArchivoBlack-Regular.ttf", None)
W, H, SX, SY = 4096, 3072, 1024, 144
rgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def icon(name, s, c, bg):
    """Small drawing in a square of s pixels: (picture, mask)."""
    k = 4; n = s * k; im = Image.new("RGB", (n, n), bg); m = Image.new("L", (n, n), 0); d, e = ImageDraw.Draw(im), ImageDraw.Draw(m); u = n / 100
    P = lambda pts: [(x * u, y * u) for x, y in pts]
    def poly(p, on=1): d.polygon(P(p), fill=c if on else bg); e.polygon(P(p), fill=255 * on)
    def oval(a, b, q, r, on=1): d.ellipse([a * u, b * u, q * u, r * u], fill=c if on else bg); e.ellipse([a * u, b * u, q * u, r * u], fill=255 * on)
    def line(p, w, on=1): d.line(P(p), fill=c if on else bg, width=int(w * u), joint="curve"); e.line(P(p), fill=255 * on, width=int(w * u), joint="curve")
    def arc(a, b, q, r, s0, s1, w): d.arc([a * u, b * u, q * u, r * u], s0, s1, fill=c, width=int(w * u)); e.arc([a * u, b * u, q * u, r * u], s0, s1, fill=255, width=int(w * u))
    if name == "cup": poly([(22, 45), (72, 45), (66, 78), (28, 78)]); arc(62, 48, 88, 72, -110, 110, 6); oval(14, 80, 80, 88); [line([(x, 36), (x + 4, 28), (x - 2, 20), (x + 3, 12)], 4) for x in (36, 48, 60)]
    elif name == "slice": poly([(50, 90), (18, 24), (82, 24)]); oval(12, 12, 88, 34); [oval(*b, on=0) for b in ((36, 34, 48, 46), (54, 40, 66, 52), (44, 58, 54, 68))]
    elif name == "fish": oval(14, 32, 76, 68); poly([(70, 50), (92, 30), (92, 70)]); oval(26, 42, 33, 49, 0); arc(28, 34, 48, 66, -60, 60, 3)
    elif name == "palm":
        line([(46, 90), (50, 60), (54, 36)], 6)
        for a in range(0, 360, 45):
            t = math.radians(a); x, y = 54 + 32 * math.cos(t), 34 + 20 * math.sin(t); line([(54, 34), ((54 + x) / 2, (34 + y) / 2 - 8), (x, y + 6)], 6)
    elif name == "loaf": oval(10, 34, 90, 80); [line([(x, 42), (x + 9, 60)], 4, 0) for x in (26, 42, 58)]
    elif name == "cone": poly([(30, 46), (70, 46), (50, 94)]); oval(26, 14, 74, 54); line([(34, 52), (58, 78)], 2.5, 0); line([(66, 52), (42, 78)], 2.5, 0)
    elif name == "leaf": poly([(20, 80), (24, 40), (56, 18), (84, 16), (82, 46), (60, 76)]); line([(16, 86), (74, 26)], 3.5, 0)
    elif name == "wave":
        for y in (34, 54, 74): line([(8 + i * 4, y + 9 * math.sin(i * .6)) for i in range(22)], 7)
    elif name == "cross": poly([(38, 14), (62, 14), (62, 38), (86, 38), (86, 62), (62, 62), (62, 86), (38, 86), (38, 62), (14, 62), (14, 38), (38, 38)])
    elif name == "scissor": line([(24, 14), (64, 66)], 7); line([(76, 14), (36, 66)], 7); oval(18, 62, 46, 90); oval(54, 62, 82, 90); oval(26, 70, 38, 82, 0); oval(62, 70, 74, 82, 0)
    elif name == "book": poly([(8, 26), (48, 34), (48, 82), (8, 74)]); poly([(92, 26), (52, 34), (52, 82), (92, 74)])
    elif name == "ring": oval(20, 34, 80, 94); oval(30, 44, 70, 84, 0); poly([(36, 14), (64, 14), (74, 26), (50, 44), (26, 26)])
    elif name == "bottle": poly([(40, 8), (60, 8), (60, 34), (70, 46), (70, 92), (30, 92), (30, 46), (40, 34)]); poly([(30, 58), (70, 58), (70, 76), (30, 76)], 0)
    elif name == "bike": [arc(*b, 0, 360, 5) for b in ((6, 46, 42, 82), (58, 46, 94, 82))]; line([(24, 64), (42, 36), (66, 36), (76, 64)], 5); line([(24, 64), (50, 64), (66, 36), (62, 24), (74, 24)], 5); line([(50, 64), (40, 30), (32, 30), (48, 30)], 5)
    elif name == "star": poly([(50 + (42 if i % 2 == 0 else 17) * math.sin(i * math.pi / 5), 50 - (42 if i % 2 == 0 else 17) * math.cos(i * math.pi / 5)) for i in range(10)])
    elif name == "eye": oval(6, 28, 94, 74); oval(16, 34, 84, 68, 0); oval(36, 36, 64, 66)
    return im.resize((s, s), Image.LANCZOS), m.resize((s, s), Image.LANCZOS)


def fit(s, f, w, h):
    z = int(h * 1.5)
    while z > 8:
        q = X.font(f, z); b = q.getbbox(s)
        if b[2] - b[0] <= w and b[3] - b[1] <= h: return q, b
        z = int(z * .96) if z > 30 else z - 1
    return q, b


def sign(i):
    name, sub, trade, f, bg, fg, pic = T[i]; k = 2; w, h = SX * k, SY * k; bg, fg = rgb(bg), rgb(fg); im = Image.new("RGB", (w, h), bg); m = Image.new("L", (w, h), 0); d, e = ImageDraw.Draw(im), ImageDraw.Draw(m)
    r = random.Random(i); style = r.choice(["line", "line", "plain", "plain", "double", "bar", "ends"]); lay = "stack" if sub and (i % 3 or len(name) > 11) else "side" if sub else "one"; ic = int(h * .72) if pic else 0; room = w * .92 - (ic + 30 if ic else 0)
    if lay == "side": q, b = fit(name, f, room * .56, h * .62); q2, b2 = fit(sub, "geo" if f != "geo" else "swash", room * .38, h * .25); tw = b[2] - b[0] + 50 + b2[2] - b2[0]
    elif lay == "stack": q, b = fit(name, f, room, h * .50); q2, b2 = fit(sub, "sans" if f in ("cond", "black2", "sans") else "geo", room * .86, h * .18); tw = max(b[2] - b[0], b2[2] - b2[0])
    else: q, b = fit(name, f, room, h * .60); tw = b[2] - b[0]
    x = (w - tw - (ic + 30 if ic else 0)) / 2; x0 = x
    if ic: a, am = icon(pic, ic, fg, bg); im.paste(a, (int(x), (h - ic) // 2)); m.paste(am, (int(x), (h - ic) // 2)); x += ic + 30
    put = lambda s, q, b, cx, cy, c: [z.text((cx - (b[0] + b[2]) / 2, cy - (b[1] + b[3]) / 2), s, font=q, fill=v) for z, v in ((d, c), (e, 255))]
    accent = fg if r.random() < .6 else tuple(int(a * .55 + b_ * .45) for a, b_ in zip(fg, bg))
    if lay == "side":
        put(name, q, b, x + (b[2] - b[0]) / 2, h / 2, fg); lx = x + b[2] - b[0] + 24
        for z, v in ((d, accent), (e, 255)): z.rectangle([lx, h * .28, lx + 4, h * .72], fill=v)
        put(sub, q2, b2, lx + 26 + (b2[2] - b2[0]) / 2, h / 2, accent)
    elif lay == "stack": put(name, q, b, x + tw / 2, h * .40, fg); put(sub, q2, b2, x + tw / 2, h * .81, accent)
    else: put(name, q, b, x + tw / 2, h / 2, fg)
    if style in ("line", "double"): d.rectangle([14, 14, w - 15, h - 15], outline=accent, width=4)
    if style == "double": d.rectangle([24, 24, w - 25, h - 25], outline=accent, width=2)
    if style == "bar": d.rectangle([0, h - 22, w, h], fill=accent)
    if style == "ends" and tw < w * .7: [d.rectangle([a, h * .46, c, h * .54], fill=accent) for a, c in ((40, x0 - 60), (w - x0 + 60, w - 40)) if c > a]
    g = random.Random(i + 900); sp = Image.effect_noise((w // 8, h // 8), 22).resize((w, h), Image.BICUBIC)                          # sun and rain: paint a little uneven
    im = Image.blend(im, Image.merge("RGB", (sp,) * 3), .05 + .04 * g.random()); im = im.resize((SX, SY), Image.LANCZOS); im.putalpha(m.resize((SX, SY), Image.LANCZOS)); return im


MENU = {0: ("CAFETERIA", "f4ead4", "5a2a1e", ["Cafecito", "Colada", "Cortadito", "Café con leche", "Tostada", "Pastelito guayaba", "Croqueta jamón", "Empanada carne", "Pan con bistec", "Media noche", "Jugo de naranja"]), 1: ("PAN & CAKES", "faf4e8", "8c4a22", ["Pan cubano", "Croissant", "Guava pastry", "Tres leches", "Key lime tart", "Flan", "Sourdough", "Almond cake", "Cookie", "Cold brew"]),
        2: ("DINNER", "20302c", "eddcae", ["Croquetas", "Yuca frita", "Tostones", "Ropa vieja", "Lechón asado", "Vaca frita", "Snapper", "Arroz con pollo", "Black beans", "Maduros", "Flan"]), 3: ("LUNCH", "f7f5ee", "9b2d22", ["Soup of the day", "Garden salad", "Caprese", "Panini", "Margherita", "Pasta al forno", "Tiramisu", "Iced tea", "House wine"]),
        4: ("HAPPY HOUR", "14161a", "ffcf5a", ["4 - 7 daily", "Mojito", "Daiquiri", "Paloma", "Spritz", "Draft beer", "Wings", "Ceviche shot", "Sliders"]), 5: ("PIZZA", "fbf3e2", "b3261e", ["Cheese", "Pepperoni", "Mushroom", "White", "Sicilian", "Veggie", "Garlic knots", "Calzone", "Soda"]),
        6: ("SABORES", "e4f3f1", "a63a55", ["Mamey", "Guava", "Mango", "Coconut", "Dulce de leche", "Pistachio", "Key lime", "Café", "Chocolate", "Passion fruit"]), 7: ("JUGOS", "f3f6e4", "3f7a35", ["Orange", "Carrot ginger", "Green", "Beet", "Pineapple mint", "Mango", "Sugar cane", "Coconut water", "Add protein"]), 26: ("SERVICES", "fbeeee", "8c2f56", ["Manicure", "Pedicure", "Gel", "Acrylic", "Haircut", "Blow dry", "Color", "Brows", "Beard trim"])}


def card(i):
    k = 2; w, h = 512, 768; r = random.Random(i * 7 + 3); im = Image.new("RGB", (w, h), (246, 243, 234)); m = Image.new("L", (w, h), 255); d = ImageDraw.Draw(im); e = ImageDraw.Draw(m)
    def t(s, f, box, c, sticker=False):
        x0, y0, x1, y1 = box; q, b = fit(s, f, x1 - x0, y1 - y0); p = ((x0 + x1) / 2 - (b[0] + b[2]) / 2, (y0 + y1) / 2 - (b[1] + b[3]) / 2); d.text(p, s, font=q, fill=c)
        if sticker: e.text(p, s, font=q, fill=255)
    if i in MENU:
        title, bg, fg, rows = MENU[i]; bg, fg = rgb(bg), rgb(fg); d.rectangle([0, 0, w, h], fill=bg); t(title, r.choice(["deco", "tall", "didone", "black2"]), (40, 30, w - 40, 110), fg); d.line([(50, 126), (w - 50, 126)], fill=fg, width=4); n = len(rows); dy = 600 / n
        for j, s in enumerate(rows):
            y = 146 + j * dy; q = X.font("geo", int(min(dy * .62, 34))); d.text((44, y), s, font=q, fill=fg); p = "%d%s" % (r.randint(*{0: (2, 7), 1: (3, 8), 2: (9, 28), 3: (8, 19), 4: (6, 11), 5: (4, 18), 6: (4, 8), 7: (6, 11), 26: (18, 60)}[i]), r.choice([".50", ".75", "", ""])); b = q.getbbox(p); d.text((w - 44 - b[2], y), p, font=q, fill=fg)
        d.rectangle([12, 12, w - 13, h - 13], outline=fg, width=3)
    elif i in (8, 9, 10, 11):                                                      # opening hours, white letters straight on the glass (alpha = letters)
        im.paste((250, 250, 246), (0, 0, w, h)); m.paste(0, (0, 0, w, h)); t(["HOURS", "HORARIO", "OPEN", "HOURS"][i - 8], "geo", (120, 60, w - 120, 120), (250, 250, 246), True)
        for j, (a, b) in enumerate([("Mon - Thu", "10 - 8"), ("Fri", "10 - 9"), ("Sat", "10 - 9"), ("Sun", "12 - 6")]): t(a, "geo", (70, 160 + j * 62, 250, 200 + j * 62), 0xffffff, True); t(b, "geo", (290, 160 + j * 62, 440, 200 + j * 62), 0xffffff, True)
        t("%d" % r.randint(210, 1690), "tall", (150, 470, w - 150, 600), 0xffffff, True); t("no shirt, no service" if i % 2 else "ring bell", "geo", (110, 640, w - 110, 672), 0xffffff, True)
    elif i in (12, 13, 14, 15, 24, 25, 27):
        q = {12: ("NEW", "SEASON", "linen, cotton, colour", "e9e2d4", "2a2c2e"), 13: ("50%", "OFF", "today only", "d92c26", "ffffff"), 14: ("RENT", "ALL DAY", "boards  bikes  umbrellas", "1c7f93", "fff2cf"), 15: ("2 FOR 1", "SPECIAL", "sunscreen & water", "ffd21f", "1d3f8f"), 24: ("SE HABLA", "ESPAÑOL", "notary  copies  fax", "ffffff", "1f4f8f"), 25: ("WE FIX", "SCREENS", "30 minutes", "101215", "4fe0a0"), 27: ("COLD", "BEER", "ice  water  sodas", "0f4d8a", "ffffff")}[i]
        bg, fg = rgb(q[3]), rgb(q[4]); d.rectangle([0, 0, w, h], fill=bg)
        if i % 2: d.polygon([(0, h * .62), (w, h * .48), (w, h), (0, h)], fill=tuple(int(c * .8) for c in bg))
        t(q[0], "black2" if i != 12 else "didone", (36, 90, w - 36, 330), fg); t(q[1], "black2" if i != 12 else "didone", (36, 350, w - 36, 520), fg); t(q[2], "geo", (50, 600, w - 50, 650), fg)
    elif i in (16, 17, 18, 19, 28, 29, 30, 31):                                    # posters for shows and music: flat shapes
        pal = [rgb(c) for c in [("f2e8d2", "d5452e", "1f3f55", "e7a92f"), ("121318", "e2417a", "35c2c9", "f3e9d2"), ("e9efe9", "2f6f5c", "e88b52", "20242a"), ("191919", "efe7d6", "b9352b", "8a8a84")][i % 4]]; d.rectangle([0, 0, w, h], fill=pal[0])
        for j in range(9):
            c = pal[1 + j % 3]; x, y, s = r.uniform(0, w), r.uniform(60, 520), r.uniform(60, 230); z = r.randint(0, 2)
            if z == 0: d.ellipse([x - s, y - s, x + s, y + s], fill=c)
            elif z == 1: d.pieslice([x - s, y - s, x + s, y + s], r.randint(0, 3) * 90, r.randint(1, 3) * 90 + 270, fill=c)
            else: d.polygon([(x, y - s), (x + s, y + s * .6), (x - s, y + s * .7)], fill=c)
        d.rectangle([0, 560, w, h], fill=pal[0]); a, b = {16: ("NORTE", "new paintings"), 17: ("NOCHE LENTA", "live every friday"), 18: ("PAPER & SALT", "reading and wine"), 19: ("FLASH DAY", "walk ins welcome"), 28: ("RUMBA", "bandshell saturday"), 29: ("OPEN STUDIO", "second saturday"), 30: ("MAREA ALTA", "film nights"), 31: ("VERANO", "street fair")}[i]
        t(a, "black2" if i % 2 else "deco", (30, 585, w - 30, 670), pal[3] if i % 4 != 2 else pal[1]); t(b, "geo", (60, 695, w - 60, 735), pal[1])
    elif i == 20: d.rectangle([0, 0, w, h], fill=(250, 250, 248)); d.rectangle([0, 0, w, 300], fill=(190, 34, 30)); t("FOR", "black2", (90, 30, w - 90, 140), (255, 255, 255)); t("LEASE", "black2", (50, 150, w - 50, 280), (255, 255, 255)); t("retail space", "sans", (60, 350, w - 60, 410), (30, 30, 30)); t("call agent", "sans", (90, 450, w - 90, 510), (30, 30, 30)); d.rectangle([60, 560, w - 60, 700], outline=(30, 30, 30), width=5)
    elif i == 21:                                                                  # lit OPEN sign: tubes
        d.rectangle([0, 0, w, h], fill=(8, 8, 10)); m.paste(0, (0, 0, w, h)); e.rounded_rectangle([14, 214, w - 14, 554], 60, fill=255); q, b = fit("OPEN", "geo", w - 150, 200); p = ((w - b[2] - b[0]) / 2, 384 - (b[1] + b[3]) / 2); g = Image.new("RGB", (w, h), (8, 8, 10)); gd = ImageDraw.Draw(g); gd.text(p, "OPEN", font=q, fill=(255, 40, 28), stroke_width=5, stroke_fill=(255, 40, 28)); gd.rounded_rectangle([44, 244, w - 44, 524], 40, outline=(50, 110, 255), width=16)
        im = Image.blend(g.filter(ImageFilter.GaussianBlur(14)), g, .5); d = ImageDraw.Draw(im); d.text(p, "OPEN", font=q, fill=(255, 176, 150)); d.rounded_rectangle([50, 250, w - 50, 518], 36, outline=(176, 205, 255), width=5)
    elif i == 22:
        d.rectangle([0, 0, w, h], fill=(20, 70, 160)); d.rectangle([0, 0, w, 250], fill=(250, 250, 250)); t("ATM", "black2", (60, 40, w - 60, 215), (20, 70, 160)); [t(s, "black2", (50, 290 + j * 110, w - 50, 370 + j * 110), (255, 225, 60) if j % 2 else (255, 255, 255)) for j, s in enumerate(["ICE", "CIGARS", "WATER", "LOTO"])]
    else: d.rectangle([0, 0, w, h], fill=(238, 232, 216)); [t(s, "chalk", (50, 60 + j * 160, w - 50, 180 + j * 160), (52, 56, 60)) for j, s in enumerate(["back", "in 10", "minutes"])]
    im = im.resize((256, 384), Image.LANCZOS); im.putalpha(m.resize((256, 384), Image.LANCZOS)); return im


def main():
    assert len(T) == 56, len(T); S = Image.new("RGBA", (W, H), (128, 128, 128, 0))
    for i in range(56): S.paste(sign(i), (i % 4 * SX, i // 4 * SY))
    for i in range(32): S.paste(card(i), (i % 16 * 256, 2016 + i // 16 * 384))
    for i, n in enumerate(BLADES):
        bg, fg = [("f4ecd8", "8a3324"), ("1d2f3a", "f2dca4"), ("e7b73a", "23262a"), ("f3f3ef", "1f6d78"), ("20222a", "e9e4d6"), ("efd0c8", "7c2c46")][i % 6]; bg, fg = rgb(bg), rgb(fg); im = Image.new("RGB", (256, 256), bg); m = Image.new("L", (256, 256), 0); a, am = icon(n, 176, fg, bg); im.paste(a, (40, 40)); m.paste(am, (40, 40))
        ImageDraw.Draw(im).ellipse([10, 10, 245, 245], outline=fg, width=5); im.putalpha(m); S.paste(im, (i * 256, 2784))
    p = os.path.join(ROOT, "Handoff", "renders", "shops", "atlas", "signs.webp"); os.makedirs(os.path.dirname(p), exist_ok=True); S.save(p, quality=82, method=6, exact=True); print("signs.webp", os.path.getsize(p) // 1024, "KB")
    if len(sys.argv) > 1: S.convert("RGB").save(sys.argv[1], quality=85)


if __name__ == "__main__": main()
