"""Sheet: real photograph above or beside engine capture. compare.py out.jpg "title" photo[:x0,y0,x1,y1] capture[:crop] [photo capture ...]"""
import sys
from PIL import Image, ImageDraw, ImageFont
def load(a):
    f, _, c = a.partition(":"); im = Image.open(f).convert("RGB")
    if c: x = [float(v) for v in c.split(",")]; im = im.crop((int(x[0] * im.width), int(x[1] * im.height), int(x[2] * im.width), int(x[3] * im.height)))
    return im
o, title, *f = sys.argv[1:]; W = 1000; rows = []
for a, b in zip(f[::2], f[1::2]):
    p, q = load(a), load(b); h = int(W * q.height / q.width); r = max(W / p.width, h / p.height); p = p.resize((int(p.width * r), int(p.height * r)), Image.LANCZOS); x, y = (p.width - W) // 2, p.height - h; rows.append((p.crop((x, y, x + W, y + h)), q.resize((W, h), Image.LANCZOS)))
H = sum(r[0].height + 8 for r in rows) + 34; s = Image.new("RGB", (2 * W + 8, H), "white"); d = ImageDraw.Draw(s); d.text((8, 8), title, fill="black", font=ImageFont.truetype("DejaVuSans.ttf", 16)); y = 34
for p, q in rows: s.paste(p, (0, y)); s.paste(q, (W + 8, y)); y += p.height + 8
s.save(o, quality=88)
