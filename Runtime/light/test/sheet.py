"""Photograph beside engine picture for the reference conditions. python3 sheet.py REFS_DIR SIX_DIR out.jpg   (credits are written into the sheet)"""
import sys
from PIL import Image, ImageDraw, ImageFont
R, E, out = sys.argv[1:4]; W, H = 960, 540
P = [("road_day_ba6d8acf.jpg", "feb1316.png", "Miami Beach, 4 Feb 2022 13:16", "Benoit Prieur, CC0", "engine: same place, date and minute, clear"),
     ("street_day_bb81f974.jpg", "0900.png", "Ocean Drive, morning sun", "Cristo Vlahos, CC BY-SA 4.0", "engine: 25 Dec 09:00, clear"),
     ("road_day_6b45f63b.jpg", "1300.png", "Ocean Drive, December, broken cloud", "P. Hughes, CC BY 4.0", "engine: 25 Dec 13:00, broken cloud"),
     (None, "1730.png", "", "", "engine: 25 Dec 17:12, clear (no matching photograph in the library)"),
     ("weather_dusk_48892db3.jpg", "dusk.png", "Miami, I-95, blue hour", "formulanone, CC BY-SA 2.0", "engine: 25 Dec 18:03, broken cloud"),
     ("night_night_9b59bbc3.jpg", "night.png", "Ocean Drive, January night", "Dough4872, CC BY-SA 4.0", "engine: 25 Dec 20:30, clear"),
     ("wet_night_6eb15241.jpg", "afterrain.png", "South Beach, rain", "Tamanoeconomico, CC BY-SA 4.0", "engine: 25 Dec 19:30, after rain")]
f = ImageFont.load_default(19); S = Image.new("RGB", (W * 2 + 12, (H + 34) * len(P) + 40), (24, 24, 24)); d = ImageDraw.Draw(S)
def fit(p):
    a = Image.open(p).convert("RGB"); k = max(W / a.width, H / a.height); a = a.resize((round(a.width * k), round(a.height * k)), Image.LANCZOS); x, y = (a.width - W) // 2, int((a.height - H) * .6); return a.crop((x, y, x + W, y + H))
for i, (r, e, t, c, n) in enumerate(P):
    y = i * (H + 34)
    if r: S.paste(fit(f"{R}/{r}"), (0, y)); d.text((8, y + H + 5), f"photograph: {t} ({c}; Wikimedia Commons, cropped)", (220, 220, 220), f)
    S.paste(fit(f"{E}/{e}"), (W + 12, y)); d.text((W + 20, y + H + 5), n, (220, 220, 220), f)
d.text((8, S.height - 30), "Software rasteriser, plain test buildings, street by rt/streets, no cars, people or plants. Sheet: CC BY-SA 4.0 because of the photographs.", (170, 170, 170), f)
S.save(sys.argv[3], quality=86); print(S.size)
