"""Atlas of 84 invented shop names for lit fascias -> cache/new-york/ads/signs.png"""
import random
from PIL import Image, ImageDraw
from ny_ads import OUT, fit
N = """BAGEL HARBOR|LUCKY STAR DELI|GIFTS & LUGGAGE|I HEART THE CITY|SLICE OF NIGHT|MAMA ROSA PIZZA|HERALD SHOES|TEN CENT TACOS|VELVET NAILS|PHONE FIX|SOUVENIR KINGDOM|CORNER PHARMACY|THE SCRIPT SHOP|STAGE DOOR BAR|NOODLE EXPRESS|OLIVE & RYE
BROADWAY LOANS|KEBAB PALACE|ZIPPY MART|CAMERA WORLD|MOON DINER|EVERGREEN JUICE|PERFUME OUTLET|BURGER ALLEY|CLOVER PUB|CANDY PLANET|SNEAKER ROW|COFFEE FOUNDRY|HAT CITY|T-SHIRTS 3 FOR 20|TICKET CENTER|MAGIC & JOKES""".replace("\n", "|").split("|")
C = [((200, 16, 30), (255, 255, 255)), ((250, 250, 245), (190, 20, 30)), ((12, 60, 150), (255, 255, 255)), ((255, 205, 20), (20, 20, 20)), ((8, 95, 55), (255, 240, 200)), ((15, 15, 18), (255, 200, 90)), ((240, 90, 20), (255, 255, 255)), ((250, 250, 250), (20, 20, 25)), ((120, 20, 110), (255, 255, 255)), ((15, 15, 18), (255, 70, 110)), ((15, 15, 18), (120, 230, 255))]
r = random.Random(3); im = Image.new("RGB", (6 * 512, 14 * 104)); k = 0
for j in range(14):
    for i in range(6):
        bg, fg = C[r.randrange(len(C))]; c = Image.new("RGB", (512, 104), bg); d = ImageDraw.Draw(c); f = r.choice(["os", "bu", "be", "se", "jo", "de", "be", "os"])
        fit(d, N[k % len(N)], f, (24, 16, 488, 88), fg)
        if r.random() < .4: d.rectangle((5, 5, 506, 98), outline=fg, width=3)
        im.paste(c, (i * 512, j * 104)); k += 1
im.save(OUT + "/signs.png")
