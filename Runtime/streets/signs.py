"""Original sign faces drawn from the public shapes and colours of each country's rules, with invented names. -> pack/signs.png + signs.json
Atlas alpha = retroreflective sheet mask (255) for night light. Fonts: Overpass (SIL OFL 1.1), DejaVu for other scripts."""
import json, math, os
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); P = os.path.join(ROOT, "cache", "streets", "pack"); F = os.path.join(ROOT, "cache", "streets", "fonts")
SS = 2; W_, K, R, Y, G, B, O, BR = (236, 236, 230), (16, 16, 16), (176, 20, 26), (244, 186, 20), (0, 106, 72), (0, 74, 150), (240, 110, 16), (90, 52, 26)
def font(z, w=700, f=None): return ImageFont.truetype(f or os.path.join(F, f"Overpass-{w}.ttf"), int(z))
class C:
    def __init__(s, w, h, bg): s.w, s.h = w * SS, h * SS; s.im = Image.new("RGBA", (s.w, s.h), bg + (255,)); s.d = ImageDraw.Draw(s.im); s.k = s.w
    def rr(s, m, r, c, fill=None, lw=.02): s.d.rounded_rectangle([m * s.k, m * s.k, s.w - m * s.k, s.h - m * s.k], r * s.k, outline=c, fill=fill, width=int(lw * s.k))
    def text(s, t, x, y, h, c, w=700, maxw=.86, f=None):
        z = h * s.k * 1.38; ft = font(z, w, f); b = s.d.textbbox((0, 0), t, font=ft)
        if b[2] - b[0] > maxw * s.k: ft = font(z * maxw * s.k / (b[2] - b[0]), w, f); b = s.d.textbbox((0, 0), t, font=ft)
        s.d.text((x * s.k - (b[0] + b[2]) / 2, y * s.k - (b[1] + b[3]) / 2), t, font=ft, fill=c)
    def poly(s, p, c): s.d.polygon([(x * s.k, y * s.k) for x, y in p], fill=c)
    def circ(s, x, y, r, fill=None, c=None, lw=0): s.d.ellipse([(x - r) * s.k, (y - r) * s.k, (x + r) * s.k, (y + r) * s.k], fill=fill, outline=c, width=int(lw * s.k))
    def line(s, p, c, lw): s.d.line([(x * s.k, y * s.k) for x, y in p], fill=c, width=int(lw * s.k), joint="curve"); [s.circ(x, y, lw / 2, c) for x, y in p]
    def arrow(s, x0, y0, x1, y1, c, lw, hd=2.4):
        a = math.atan2(y1 - y0, x1 - x0); q = hd * lw; s.d.line([x0 * s.k, y0 * s.k, (x1 - math.cos(a) * q) * s.k, (y1 - math.sin(a) * q) * s.k], fill=c, width=int(lw * s.k))
        s.poly([(x1, y1)] + [(x1 - math.cos(a + t) * q * 1.3, y1 - math.sin(a + t) * q * 1.3) for t in (.62, -.62)], c)
def walker(c, x, y, k, col, legs=1):
    q = lambda *p: [(x + a * k, y + b * k) for a, b in p]; c.circ(x + .02 * k, y - .40 * k, .085 * k, col)
    c.line(q((0, -.27), (-.02, .05)), col, .15 * k); c.line(q((-.02, .05), (.16, .24), (.20, .48)), col, .085 * k); c.line(q((-.03, .05), (-.10, .27), (-.25, .46)), col, .085 * k)
    c.line(q((.02, -.27), (.20, -.10), (.30, -.02)), col, .06 * k); c.line(q((-.02, -.27), (-.19, -.12), (-.19, .06)), col, .06 * k)
S = {}
np_range = lambda a, b, d: [a + d * i for i in range(int((b - a) / d))]
def sign(n, w, h, m, bg, shape="rect"):
    def deco(f): c = C(w, h, bg); f(c); S[n] = (c.im.resize((w, h), Image.LANCZOS), m, shape); return f
    return deco
def simple(n, w, h, m, bg, fg, rows, border=.02, shape="rect"):
    c = C(w, h, bg); c.rr(.025, .05, fg, lw=border) if border else 0
    for t, y, z in rows: c.text(t, .5, y, z, fg)
    S[n] = (c.im.resize((w, h), Image.LANCZOS), m, shape)
for v in (25, 30, 35, 45, 55): simple(f"us_speed_{v}", 320, 400, (.61, .76), W_, K, [("SPEED", .2, .17), ("LIMIT", .43, .17), (str(v), .86, .42)], .018)
simple("us_one_hour", 240, 360, (.305, .457), W_, G, [("1", .26, .36), ("HOUR", .56, .14), ("PARKING", .78, .12), ("9AM - 6PM", .98, .10), ("MON - SAT", 1.14, .10)])
simple("us_no_parking", 240, 360, (.305, .457), W_, R, [("NO", .24, .20), ("PARKING", .5, .15), ("ANY", .74, .15), ("TIME", .97, .15)]); simple("us_tow", 240, 240, (.305, .305), W_, R, [("TOW-AWAY", .32, .14), ("ZONE", .62, .18)])
simple("us_right_turn_only", 360, 360, (.76, .76), W_, K, [("RIGHT LANE", .2, .12), ("MUST", .42, .13), ("TURN RIGHT", .66, .12)])
@sign("us_stop", 400, 400, (.76, .76), R, "oct")
def _(c):
    a = [(.5 + .497 * math.cos(math.radians(22.5 + 45 * i)) / math.cos(math.radians(22.5)), .5 + .497 * math.sin(math.radians(22.5 + 45 * i)) / math.cos(math.radians(22.5))) for i in range(9)]; c.line([(.5 + (x - .5) * .95, .5 + (y - .5) * .95) for x, y in a], W_, .022); c.text("STOP", .5, .5, .335, W_, 700, .84)
@sign("us_yield", 400, 400, (.9, .9), R, "tri")
def _(c): c.poly([(.0, .1), (1, .1), (.5, .97)], R); c.poly([(.17, .2), (.83, .2), (.5, .76)], W_); c.text("YIELD", .5, .3, .1, R, 700, .4)
@sign("us_one_way", 480, 160, (.914, .305), K)
def _(c): c.poly([(.03, .10), (.80, .10), (.80, .04), (.98, .167), (.80, .295), (.80, .235), (.03, .235)], W_); c.text("ONE WAY", .42, .168, .085, K)
@sign("us_no_entry", 400, 400, (.76, .76), W_)
def _(c): c.circ(.5, .5, .48, R); c.poly([(.14, .43), (.86, .43), (.86, .57), (.14, .57)], W_); c.text("DO NOT", .5, .27, .11, W_, 700, .5); c.text("ENTER", .5, .73, .11, W_, 700, .5)
@sign("us_ped", 400, 400, (.76, .76), Y, "diamond")
def _(c): walker(c, .5, .5, .6, K)
@sign("us_signal_ahead", 400, 400, (.76, .76), Y, "diamond")
def _(c): c.d.rounded_rectangle([.41 * c.k, .24 * c.k, .59 * c.k, .76 * c.k], .03 * c.k, fill=K); [c.circ(.5, y, .065, q) for y, q in ((.335, (210, 20, 20)), (.5, (240, 170, 10)), (.665, (0, 150, 80)))]
@sign("us_merge", 400, 400, (.76, .76), Y, "diamond")
def _(c): c.arrow(.44, .82, .44, .2, K, .07); c.line([(.68, .74), (.66, .6), (.48, .45)], K, .06)
@sign("us_no_left", 360, 360, (.61, .61), W_)
def _(c): c.line([(.6, .78), (.6, .42), (.45, .42)], K, .09); c.poly([(.46, .27), (.46, .57), (.24, .42)], K); c.circ(.5, .5, .46, None, R, .085); c.d.line([.18 * c.k, .18 * c.k, .82 * c.k, .82 * c.k], fill=R, width=int(.08 * c.k))
@sign("us_work", 400, 400, (.91, .91), O, "diamond")
def _(c): c.text("ROAD", .5, .37, .14, K); c.text("WORK", .5, .54, .14, K); c.text("AHEAD", .5, .7, .13, K)
@sign("us_bus", 240, 360, (.305, .457), (0, 92, 140))
def _(c):
    c.d.rounded_rectangle([.2 * c.k, .22 * c.k, .8 * c.k, .82 * c.k], .08 * c.k, fill=W_); c.d.rounded_rectangle([.27 * c.k, .32 * c.k, .73 * c.k, .58 * c.k], .03 * c.k, fill=(0, 92, 140)); [c.circ(x, .7, .05, (0, 92, 140)) for x in (.33, .67)]; c.poly([(.25, .8), (.37, .8), (.37, .9), (.25, .9)], W_); c.poly([(.63, .8), (.75, .8), (.75, .9), (.63, .9)], W_); c.text("BUS", .5, 1.06, .17, W_); c.text("STOP  114", .5, 1.29, .11, W_)
NAMES = ["Palma Ct", "Coral Way N", "Marlin Ave", "14 Street", "Lagoon Rd", "Sunrise Bl", "Pelican Dr", "Harbor St", "9 Street", "Flamin Row", "W 41 St", "Carver Av", "E 17 St", "Linden St", "Hudspeth St", "Grand Way"]
for i, n in enumerate(NAMES):
    bg = G; c = C(512, 128, bg); c.rr(.008, .03, W_, lw=.007); c.text(n, .5, .125, .115, W_, 600, .88); S[f"blade_{i:02d}"] = (c.im.resize((512, 128), Image.LANCZOS), (1.6, .4), "rect")
def gantry(n, bg, rows, arrow=True):
    c = C(1024, 512, bg); c.rr(.012, .035, W_, lw=.007)
    for t, y, z in rows: c.text(t, .5, y, z, W_, 600)
    if arrow: [c.arrow(x, .39, x, .475, W_, .02) for x in (.27, .73)]
    S[n] = (c.im.resize((1024, 512), Image.LANCZOS), (4.9, 2.45), "rect")
gantry("us_gantry_a", G, [("EAST", .065, .05), ("Coral Beach", .175, .095), ("Harbor Isle", .295, .095)]); gantry("us_gantry_b", G, [("Marina Exit", .10, .09), ("Port Tunnel", .22, .09), ("1 MILE", .36, .07)], False)
# Guide signs of the two causeways: public place names, FDOT layout (left aligned lines, exit tab, yellow "exit only" foot), shields drawn as plain shapes.
def shield(c, x, y, h, n):
    """Red, white and blue route shield, centre x, y, height h in widths of the sign."""
    P = lambda k: [(x + a * h * k, y + b * h * k) for a, b in ((-.30, -.50), (0, -.43), (.30, -.50), (.47, -.24), (.46, .06), (.30, .32), (0, .5), (-.30, .32), (-.46, .06), (-.47, -.24))]
    c.poly(P(1), W_); c.poly(P(.93), (0, 63, 135)); top = [(px, min(py, y - .20 * h)) for px, py in P(.93)]; c.poly(top, R); c.d.line([(x - .44 * h) * c.k, (y - .20 * h) * c.k, (x + .44 * h) * c.k, (y - .20 * h) * c.k], fill=W_, width=int(.03 * h * c.k)); c.text(n, x, y + .06 * h, h * .40, W_, 700, h * .8)
def guide(n, w, h, m, rows, route=None, arrows=(), only=None):
    """rows [text, height] stacked and centred; only = text of the yellow foot."""
    c = C(w, h, G); H = h / w; foot = .085 if only else 0; c.rr(.010, .030, W_, lw=.007); y = .035
    if only: c.d.rounded_rectangle([.017 * c.k, (H - foot - .017) * c.k, (1 - .017) * c.k, (H - .017) * c.k], .02 * c.k, fill=Y); c.text(only[0], .28 if len(only) > 1 else .5, H - .017 - foot / 2, .046, K, 700, .34); [c.text(only[1], .74, H - .017 - foot / 2, .046, K, 700, .3) for _ in only[1:]]; c.arrow(.5, H - .017 - foot * .88, .5, H - .017 - foot * .1, K, .017) if len(only) > 1 else 0
    if route: shield(c, .40, y + .085, .15, route[0]); c.text(route[1], .60, y + .09, .06, W_, 600, .3); y += .18
    left = H - foot - y - (.10 if arrows else .02); tot = sum(z for _, z in rows); gap = max(.0, (left - tot) / (len(rows) + 1)); y += gap
    for t, z in rows: c.text(t, .5, y + z / 2, z, W_, 600, .90); y += z + gap
    [c.arrow(x, H - .115, x, H - .03, W_, .020) for x in arrows]; S[n] = (c.im.resize((w, h), Image.LANCZOS), m, "rect")
guide("us_guide_a", 768, 480, (4.3, 2.69), [("Downtown Miami", .098)], ("395", "WEST"), (.27, .73)); guide("us_guide_b", 768, 384, (3.8, 1.9), [("Biscayne Blvd", .105), ("1/2 MILE", .075)]); guide("us_guide_c", 768, 384, (3.8, 1.9), [("Watson Island", .105)], None, (), ("EXIT", "ONLY"))
guide("us_guide_d", 768, 480, (4.3, 2.69), [("Miami Beach", .108)], ("195", "EAST"), (.27, .73)); guide("us_guide_e", 768, 384, (3.8, 1.9), [("Alton Road", .110), ("1 MILE", .075)]); guide("us_guide_f", 768, 384, (3.8, 1.9), [("41 Street", .110)], None, (), ("EXIT", "ONLY"))
guide("us_guide_g", 768, 480, (4.3, 2.69), [("Star Island", .100), ("Palm Island", .100), ("NEXT SIGNAL", .068)])
simple("us_mile_5", 120, 300, (.25, .62), G, W_, [("MILE", .32, .24), ("5", 1.45, .75)], .03); simple("us_bridge", 400, 200, (1.2, .6), G, W_, [("Biscayne Bay", .25, .12)], .012); simple("us_no_stop", 240, 300, (.61, .76), W_, K, [("EMERGENCY", .28, .12), ("STOPPING", .58, .13), ("ONLY", .88, .15)], .018)
@sign("us_object", 100, 300, (.30, .90), Y)      # striped marker at the start of a rail or wall: the stripes fall toward the traffic
def _(c): [c.poly([(0, y), (1, y + 1), (1, y + 1.5), (0, y + .5)], K) for y in np_range(-1., 3., 1.)]
def disc(n, face, m=.6, w=320): # European mandatory / prohibition discs
    c = C(w, w, (120, 122, 124)); face(c); S[n] = (c.im.resize((w, w), Image.LANCZOS), (m, m), "disc")
def limit(v, f="ov"): return lambda c: (c.circ(.5, .5, .5, W_), c.circ(.5, .5, .49, None, R, .11), c.text(str(v), .5, .5, .38, K, 700, .62))
for v in (30, 50, 60, 80, 90): disc(f"eu_speed_{v}", limit(v))
disc("eu_no_entry", lambda c: (c.circ(.5, .5, .5, W_), c.circ(.5, .5, .48, R), c.poly([(.13, .42), (.87, .42), (.87, .58), (.13, .58)], W_)))
disc("eu_no_parking", lambda c: (c.circ(.5, .5, .5, W_), c.circ(.5, .5, .48, B), c.circ(.5, .5, .48, None, R, .1), c.line([(.2, .2), (.8, .8)], R, .1)))
disc("eu_keep_right", lambda c: (c.circ(.5, .5, .5, W_), c.circ(.5, .5, .48, B), c.arrow(.28, .28, .74, .74, W_, .12)))
def warn(n, f):
    c = C(400, 352, W_); c.poly([(.5, .0), (1., .87), (.0, .87)], R); c.poly([(.5, .175), (.852, .79), (.148, .79)], W_); f(c); S[n] = (c.im.resize((400, 352), Image.LANCZOS), (.9, .792), "triup")
warn("eu_curve", lambda c: (c.line([(.46, .72), (.46, .58), (.56, .5), (.56, .42)], K, .06), c.poly([(.47, .43), (.65, .43), (.56, .3)], K))); warn("eu_ped", lambda c: walker(c, .5, .56, .4, K)); warn("eu_rockfall", lambda c: (c.poly([(.24, .74), (.33, .42), (.42, .5), (.47, .62), (.55, .74)], K), [c.circ(x, y, .03, K) for x, y in ((.55, .5), (.62, .6), (.68, .7), (.5, .42))]))
@sign("eu_priority", 320, 320, (.6, .6), W_, "diamond")
def _(c): c.poly([(.5, .14), (.86, .5), (.5, .86), (.14, .5)], Y)
@sign("eu_crossing", 320, 320, (.6, .6), B)
def _(c): c.poly([(.5, .13), (.88, .82), (.12, .82)], W_); walker(c, .5, .57, .42, K); [c.poly([(x, .75), (x + .07, .75), (x + .05, .79), (x - .02, .79)], K) for x in (.25, .4, .55, .7)]
@sign("chevron", 320, 320, (.6, .6), K)
def _(c): c.poly([(.2, .06), (.52, .06), (.86, .5), (.52, .94), (.2, .94), (.54, .5)], W_)
@sign("chevron_y", 320, 400, (.61, .76), Y)
def _(c): c.poly([(.2, .1), (.5, .1), (.86, .625), (.5, 1.15), (.2, 1.15), (.55, .625)], K)
@sign("jp_stop", 400, 352, (.8, .7), R, "tri")
def _(c): c.poly([(0, 0), (1, 0), (.5, .87)], R); c.text("STOP", .5, .24, .15, W_, 700, .6)
for v in (40, 60): disc(f"jp_speed_{v}", lambda c, v=v: (c.circ(.5, .5, .5, W_), c.circ(.5, .5, .48, None, R, .1), c.text(str(v), .5, .5, .42, B, 700, .66)))
def ads(n, w, h, m, bg, fg, a, b):
    c = C(w, h, bg); d = c.d
    for i in range(c.h): t = i / c.h; d.line([0, i, c.w, i], fill=tuple(int(bg[k] * (1 - .35 * t) + fg[k] * .35 * t) for k in range(3)))
    c.circ(.74, h / w * .55, h / w * .34, tuple(int(.7 * x + 60) for x in fg)); c.circ(.70, h / w * .5, h / w * .34, bg); c.text(a, .36, h / w * .4, h / w * .24, fg, 800, .62); c.text(b, .36, h / w * .68, h / w * .09, fg, 600, .6); S[n] = (c.im.resize((w, h), Image.LANCZOS), m, "rect")
ads("ad_wide_a", 1024, 300, (14.6, 4.3), (12, 60, 110), (250, 236, 200), "SOLARA", "island radio, all night"); ads("ad_wide_b", 1024, 300, (14.6, 4.3), (190, 60, 40), (255, 240, 220), "Bento Bay", "open until late"); 
ads("ad_tall_a", 400, 600, (1.2, 1.8), (20, 92, 96), (245, 240, 225), "MAREA", "cold brew"); ads("ad_tall_b", 400, 600, (1.2, 1.8), (232, 206, 190), (60, 30, 60), "Nordlys", "a film by nobody"); simple("park_pay", 240, 360, (.3, .45), (0, 74, 150), W_, [("P", .45, .5), ("PAY HERE", 1.0, .13)], .015); simple("transit_map", 400, 600, (.8, 1.2), (226, 228, 224), (30, 60, 90), [("ROUTES", .12, .07)], .01)
if __name__ == "__main__":
    A, x, y, h, rects = Image.new("RGBA", (4096, 4096), (128, 130, 132, 255)), 4, 4, 0, {}
    for n, (im, m, sh) in sorted(S.items(), key=lambda q: -q[1][0].height):
        if x + im.width + 8 > 4096: x, y, h = 4, y + h + 8, 0
        A.paste(im, (x, y)); rects[n] = dict(uv=[x / 4096, y / 4096, im.width / 4096, im.height / 4096], size=m, shape=sh); x += im.width + 8; h = max(h, im.height)
    H = y + h; print(len(S), "faces, used height", H); H = 4096 if H > 2048 else 2048; A = A.crop((0, 0, 4096, H)); [r["uv"].__setitem__(i, r["uv"][i] * 4096 / H) for r in rects.values() for i in (1, 3)]
    A.save(os.path.join(P, "signs.png")); json.dump(rects, open(os.path.join(HERE, "signs.json"), "w")); A.convert("RGB").resize((2048, H // 2)).save(os.path.join(P, "signs_preview.jpg"))
