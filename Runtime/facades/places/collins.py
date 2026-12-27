"""41st Street, Indian Creek Drive and Collins Avenue (km 25.4 to 29.7 of the set path): which houses are made by hand rules (fx/coast.py), and how each one looks.
Outline, height and upper volumes come from the map and the laser scan, the sides the camera sees from Runtime/worldgen/seen_miami.json. Style, colours, tenants are drawn
from the house's id, so they never change between builds. Every name is invented; no shop name appears twice."""
import json, math, os, random, zlib
import numpy as np
from fx.coast import coast
from fx.mesh import lin, Mesh
from fx.parts import dark
from fx.neon import lights
from . import tower as T, downtown as D

STREETS = ("41st Street", "Indian Creek Drive", "Collins Avenue")
KM = (25.35, 29.72); SEEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "worldgen", "seen_miami.json")

# ---- tenants: (trade, kind of window 0 clothes .. 0.5 goods .. 0.9 office, words, letters)
WHO = ("Halpern Corvo Lindqvist Amaya Bellweather Okonjo Tresk Marchetti Dunmore Salcedo Pinder Voss Quintero Ashdown Rialdi Kemper Obrador Fenwick Castellan Ibarra Thorne Matsuda Delacourt Prewitt "
       "Zamora Holloway Benhaim Carrow Estevez Lachlan Moreau Sorrel Winthrop Yarborough Abreu Colquitt Danziger Elkin Farrow Gilroy Hazan Jessup Kirsch Lomax").split()
WHAT = ("Blue Heron|Dry Dock|Low Tide|Little Conch|Sea Grape|Marlin & Oak|Palm Row|Second Wave|White Pier|Coral Key|Banyan|Sandbar|Lantern|Tin Roof|Orange Crate|Green Flash|Salt Line|Papaya Moon|Driftwood|Silver Tarpon|"
        "North Jetty|Half Shell|Calle Sol|Mango Tree|Boardwalk|Pelican Post|Night Heron|Mirador|Lagoon|Windward|Harbor Light|Leeward|Causeway|Anhinga|Cayo Verde|Royal Tern|Isla Mora|Long Reef|Trade Wind|Sunny Side").split("|")
TRADES = [("Optical", 0.55), ("Pharmacy", 0.6), ("Dry Cleaners", 0.9), ("Bakery", 0.62), ("Jewelers", 0.7), ("Realty", 0.92), ("Dental", 0.95), ("Hardware", 0.58), ("Books", 0.52), ("Shoes", 0.5), ("Tailor", 0.2), ("Boutique", 0.1), ("Menswear", 0.15), ("Kids", 0.3),
          ("Deli", 0.6), ("Pizza", 0.62), ("Cafe", 0.66), ("Juice Bar", 0.68), ("Travel", 0.93), ("Law Offices", 0.97), ("Florist", 0.54), ("Hair Studio", 0.88), ("Nails", 0.86), ("Pet Supply", 0.57), ("Wine & Spirits", 0.56), ("Lamps", 0.5), ("Linens", 0.5), ("Barber", 0.87), ("Market", 0.6)]
BEACH = [("Surf Shop", 0.2), ("Swimwear", 0.1), ("Bikes", 0.55), ("Ice Cream", 0.66), ("Sundries", 0.56), ("Souvenirs", 0.5), ("Sunglasses", 0.7), ("Tacos", 0.62), ("Cafe", 0.66), ("Empanadas", 0.64), ("Liquor", 0.56), ("Pharmacy", 0.6), ("Beachwear", 0.15), ("Cigars", 0.6), ("Market", 0.58), ("Tattoo", 0.8), ("Scooters", 0.55), ("Pizza", 0.62)]
FONTS = [("BebasNeue-Regular", None, True), ("Oswald", 500, True), ("Oswald", 300, True), ("JosefinSans", 600, True), ("JosefinSans", 400, False), ("DMSerifDisplay-Regular", None, False), ("Lobster-Regular", None, False), ("Pacifico-Regular", None, False), ("Yellowtail-Regular", None, False), ("Limelight-Regular", None, False)]
INK = ["#f4f2ec"] * 4 + ["#1b1c1e"] * 3 + ["#8f1f1c", "#1f3f6b", "#1d5140", "#6b4a1f"]


class Tenants:
    """Gives every shop of a street its own name, window, letters, colours. No pair of name and trade comes twice; the same word not within a street's length of forty shops."""
    def __init__(self, seed, trades): self.r = random.Random(zlib.crc32(seed.encode())); self.trades = trades; self.used = set(); self.last = []
    def __call__(self, wall_light=True):
        r = self.r
        while True:
            t, w = r.choice(self.trades); who = r.choice(WHO) if r.random() < 0.45 else r.choice(WHAT)
            if who in self.last or t in self.last[-6:] or (who, t) in self.used: continue
            break
        self.used.add((who, t)); self.last = (self.last + [who, t])[-60:]; q = r.random(); txt = who if q < 0.34 else who + " " + t if q < 0.8 and len(who + t) < 20 else t if q < 0.86 else who + "'s" if who in WHO else who
        f, weight, caps = r.choice(FONTS); txt = txt.upper() if caps else txt; k = r.random(); kind = "lit" if k < 0.42 else "box" if k < 0.60 else "plain"
        if kind == "lit": ink = r.choice(["#fff4e0", "#fff4e0", "#fff4e0", "#ffd7c0", "#cfe6ff", "#ffb9a8"])
        else: ink = r.choice(INK[4:] if wall_light else INK[:4])
        plate = r.choice(["#efeee8", "#efeee8", "#f2ead2", "#20262c", "#17324f", "#5a1c1c", "#1f3d30"]); dark_plate = plate[1] in "0123456"
        if kind == "box": ink = "#f3f1ea" if dark_plate else r.choice(["#1b1c1e", "#8f1f1c", "#1f3f6b", "#1d5140"])
        return dict(name=txt, trade=w, font=f, cap=r.uniform(0.34, 0.56), ink=lin(ink), kind=kind, plate=lin(plate), blade=kind != "plain" and r.random() < 0.4, mid=r.random() < 0.75,
                    foot=lin(r.choice(["#5f5c56", "#8a8479", "#33322f", "#a39a8a", "#6d5a4a", "#4d5a5a", "#c9c4b8"])), awning=lin(r.choice(["#24382e", "#1f2c44", "#5b1f22", "#23211f", "#8d8577", "#d8d2c2", "#3b5f66", "#a4632f"])), stripes=r.choice([0.0, 0.0, 0.0, 1.6]),
                    band=lin(r.choice(["#d9d3c5", "#c9c2b2", "#e4e0d6", "#b8ad9a", "#3c3f41", "#9aa7a5"])))


HOTELS = ("ATOLLA CARAVELA DELPHINE FLAMINGA GALAXIA HORIZONTE ISLANDIA JETSTREAM LAGOMAR MONACA NOVAMAR ORBITA PARASOL SATURNIA TROPICA ULTRAMAR VISTAMAR AQUALUNA BELMARA COSTANERA DUNAMAR ELDORADA MARAZUL SOLARIS SKYLARK SUNLINER TRADEMAR "
          "PLAYAMAR COPAMAR CORALMAR PALMAIRE LUMARA VERAMONT OCEANELLE SERAPHINA CALADORA MIRASOL ESTORIA ALBARADA").split()
FLATS = ("Sanderling Court|Lanai Arms|Corvina House|Sea Lark|Key Lime Court|The Oleanders|Creekside Arms|Palm Lodge|Casa Corvina|Ibis Court|Mango Manor|The Tamarind|Beachcomb Inn|Lido Lodge|Coral Row|Creek House|Pompano Court|Terrace Isle|"
         "Hibiscus Hall|Sun Dial Apts|Snapper Inn|La Brisa Court|Windrift|The Moorings|Hacienda Mar|Buena Playa").split("|")
#        body, trim, accent, second accent
WHITES = [("#eeebe3", "#f2f0ea", "#4f9aa6", "#d8dcd6"), ("#f0ede6", "#f2f0ea", "#c98a5e", "#e4d9c6"), ("#e7e4dc", "#efede7", "#5d7f8c", "#cfd3d0"), ("#efe8da", "#f3f0e8", "#8c6f52", "#ddd0b8"), ("#e9ebe9", "#f1f1ee", "#39646e", "#c7d3d3"), ("#eae3d6", "#f1eee6", "#b86f55", "#dcc9b2")]
PASTEL = [("#efd9c4", "#f3efe6", "#4d8f8d", "#f3e6d2"), ("#dbe6df", "#f2f0ea", "#c9785c", "#eef0ea"), ("#f0e2b9", "#f4f1e8", "#5a86a0", "#f3ecd6"), ("#ecd2cb", "#f3efe9", "#6f9c92", "#f3e5df"), ("#d5e1e8", "#f2f2ef", "#d08a4c", "#e9eef0"), ("#eee7da", "#f3f0e9", "#3f7f86", "#dfe4dc")]
SHOPW = [("#e6e0d3", "#efece3", "#6d6a62", "#d3cab8"), ("#eceae3", "#f0eee8", "#2f4a57", "#d6d8d3"), ("#dfd3bf", "#ece6d8", "#7a4f35", "#cbb999"), ("#e9ddcb", "#f0ebe0", "#476a62", "#d9cbb2"), ("#dcdcd6", "#ecebe6", "#3d3f41", "#c4c5c0"), ("#efe3d2", "#f2ede3", "#a5553c", "#e1cfb5"), ("#d9c9b4", "#ebe3d4", "#565049", "#c3b196")]
NEON = ["#ffeccc", "#ffeccc", "#ffd6b0", "#a8e6ff", "#ff9fb8", "#ffd27a"]


def style(b, street, H, W, area, r, names, flats, shops):
    """The family of one house from its size and street: what stands there along the real street."""
    k = r.random(); n = b["storeys"]; s = {}
    def pal(T): c = r.choice(T); return dict(zip(("body", "trim", "accent", "accent2"), c))
    if H < 5.6 or (H < 8.6 and (street == "41st Street" or (k < 0.55 or W > 32) and street == "Collins Avenue") and W > 7):      # shops, one or two storeys
        one = H < 6.6; s = pal(SHOPW); s.update(base="shops", shops=shops, storeys=1 if one else 2, ground=min(4.3, H - 3.3) if not one else 4.0, parapet=r.uniform(0.5, 0.95), manner=r.choice(["canopy", "canopy", "canopy", "awnings", "awnings", "flat", "tiles"]),
            face=r.choice(["ribbon", "framed", "framed", "screen", "screen", "blades", "punched"]), crest=r.choice([None, "step", "step", "tower", "tower", "band"]), tower_h=r.uniform(1.2, 2.6), ledge=r.choice([0.0, 0.35, 0.6]), bay=r.uniform(2.9, 4.4), widths=(4.6, 8.0) if W < 30 else (5.2, 10.5), canopy=r.uniform(1.4, 2.2), fins=r.choice([0, 0, 1, 2]), ac=0.12, frame=r.choice(["#b9bdbf", "#3b322b", "#d9d7d0"]))
    elif H < 15.5 and street == "41st Street":      # offices and banks over shops
        s = pal(SHOPW); s.update(base="shops", shops=shops, storeys=n, ground=4.3, face=r.choice(["ribbon", "framed", "screen", "blades", "cells"]), crest=r.choice([None, "band", "tower"]), tower_h=r.uniform(1.0, 2.2), ledge=r.choice([0.5, 0.8]), fins=r.choice([0, 1, 1, 2]), manner=r.choice(["canopy", "canopy", "tiles"]), bay=r.uniform(2.8, 3.8), ac=0.0, frame=r.choice(["#3b322b", "#b9bdbf"]))
    elif H < 15.5:      # motels, garden flats and small hotels
        s = pal(PASTEL if r.random() < 0.6 else WHITES); f = r.choice(["gallery", "gallery", "punched", "punched", "balcony"]) if H < 11.5 else r.choice(["balcony", "punched", "ribbon", "cells"])
        s.update(base="flats", storeys=n, ground=min(3.2, H / 2), face=f, brows=r.choice(["ring", "ring", "each", "each", None]), crest=r.choice([None, "step", "tower", "fin", "fin"]) if W > 9 else None, tower_h=r.uniform(0.9, 1.8), stripe=r.random() < 0.4, jalousie=r.choice([0, 0, 4, 5]), rail=r.choice(["bars", "bars", "solid", "half"]), bay=r.uniform(3.9, 4.8), bay_side=r.uniform(3.6, 5.0), ac=0.35, dado=r.random() < 0.3, posts=r.choice([1, 2]),
                 doors=[r.choice(["#3f8f93", "#c8674a", "#e4dfd2", "#2f5570", "#d9b45c"])], name=flats.pop(r.randrange(len(flats))) if flats and W > 11 else None, neon=r.choice(["#2d4f58", "#7a2f28", "#33352f", "#f1ede2"]), script=r.choice(["Yellowtail-Regular", "Yellowtail-Regular", "Lobster-Regular", "Limelight-Regular"]), frame=r.choice(["#d9d7d0", "#b9bdbf"]))
        if street == "Collins Avenue" and r.random() < 0.35: s.update(base="shops", shops=shops, ground=4.0, manner=r.choice(["canopy", "awnings"])); s.pop("name")
    else:      # resort hotels and tall flats
        s = pal(WHITES if r.random() < 0.8 else PASTEL); tall = H > 27; hotel = names and r.random() < (0.75 if street == "Collins Avenue" else 0.4)
        s.update(base="lobby" if area > 220 else "garage", storeys=n, ground=r.uniform(4.4, 5.2), parapet=r.uniform(0.7, 1.2), face=r.choice(["balcony", "balcony", "balcony", "cells", "ribbon"] if not tall else ["balcony", "balcony", "ribbon", "ribbon", "cells"]), rail=r.choice(["bars", "bars", "glass", "solid", "panels"] if not tall else ["glass", "glass", "bars", "solid"]),
                 bay=r.uniform(3.9, 5.2), depth=r.uniform(1.25, 1.6), fins=r.choice([1, 2, 2, 3]), slab_out=r.choice([0.12, 0.25, 0.4]), pier=r.choice([0.6, 1.2, 2.2]), ac=0.0, canopy_shape=r.choice(["flat", "flat", "folded"]), wings=r.choice(["glass", "louvres", "blocks"]), stone=r.choice([None, "#b9a88c", "#8f8a80", "#a78f73"]),
                 frame=r.choice(["#3b322b", "#b9bdbf", "#2b2d2f"]), fin_paint=r.random() < 0.4, font=r.choice(["JosefinSans", "JosefinSans", "Limelight-Regular", "BebasNeue-Regular", "Yellowtail-Regular"]), neon=r.choice(NEON), canopy=r.uniform(4.0, 7.0), win_w=r.choice([1.5, 1.9]))
        if s["font"] == "JosefinSans": s["weight"] = 500
        if hotel:
            s["name"] = names.pop(r.randrange(len(names))); q = r.random()
            if q < 0.34 and s["face"] != "curtain": s.update(pylon=r.uniform(2.6, 3.8), pylon_over=r.uniform(1.6, 3.6), pylon_left=r.random() < 0.5, pier=max(s["pier"], 0.9))
            elif q < 0.62: s.update(roof_sign=True, roof_cap=min(1.5, 0.9 + H / 60))
            if r.random() < 0.5: s.update(flood_power=r.uniform(0.25, 0.6), flood=r.choice(["#ffe2ba", "#ffe2ba", "#ff9fb8", "#8fd8ff", "#ffc27a"]), flood_step=s["bay"] * 2)
    q = random.Random(zlib.crc32((b["id"] + "mimo").encode()))      # a stream of its own: what was drawn above stays as it was
    if s["base"] in ("lobby", "garage"):
        s["canopy_shape"] = q.choice(["flat", "folded", "arch", "arch", "wing", "wing"])
        if H > 24 and q.random() < 0.42:      # the glass condominiums since 2000 between the old hotels
            s.update(face="balcony", glassy=True, rail="glass", bay=q.uniform(4.4, 5.6), pier=0.0, fins=q.choice([2, 3, 4]), slab_out=q.uniform(0.35, 0.6), depth=1.5, frame=q.choice(["#2b2d2f", "#3b4146"]), stone=q.choice(["#b9a88c", "#8f8a80", "#d8d2c4"]), wings="glass", **dict(zip(("body", "trim", "accent", "accent2"), ("#f1f1ee", "#f5f5f2", "#6d7a80", "#d9dcda")))); s.pop("pylon", None)
        elif s["face"] in ("balcony", "cells", "ribbon") and q.random() < 0.6: s.update(stair=q.choice(["plain", "paint"]), pier=3.3)
    elif s["base"] == "flats" or s["face"] == "punched": u = q.random(); s.update(tie=u < 0.42, course=0.42 <= u < 0.85, win_w=q.choice([1.7, 2.0, 2.4]), bay_side=q.uniform(3.4, 4.3))
    if s.get("crest") == "tower" and H > 6.5: s["tower_name"] = r.choice(["DRUGS", "SHOES", "CAFE", "MODAS", "BOOKS", "OPTICA", "LOUNGE", "BAKERY", "HOTEL", "CIGARS", "DELI", "FLORIST"]) if s["base"] == "shops" else r.choice(["APTS", "MOTEL", "INN", "ROOMS", "COURT"])
    s.update(make=coast, street=street, half_road=HALF.get(street, 6.5)); return s


HALF = {"41st Street": 10.5, "Indian Creek Drive": 6.5, "Collins Avenue": 6.5}      # middle of the road to the kerb, metres


def rows():
    try: return json.load(open(SEEN))["houses"]
    except OSError: return None


def twins(B):
    """Upper volumes that the laser scan saw on a podium although the map has them as a house of their own: they would stand inside that house."""
    from shapely.geometry import Polygon
    from shapely.strtree import STRtree
    L = [b for b in B.values() if b["footprint"][0][0] > 2560 and b["footprint"][0][1] > 1180]; own = [b for b in L if "#" not in b["id"]]; P = [Polygon(b["footprint"]).buffer(0) for b in own]; T_ = STRtree(P); out = set()
    for b in L:
        if "#" not in b["id"]: continue
        p = Polygon(b["footprint"]).buffer(0)
        for k in T_.query(p):
            if own[k]["id"] != b["id"].split("#")[0] and own[k]["top"] > b["base"] + 2 and p.intersection(P[k]).area > 0.5 * min(p.area, P[k].area): out.add(b["id"])
    return out


def auto(B, street_of, taken):
    """{house id: spec} for every house beside the drive between KM[0] and KM[1] that fills at least 0.12 % of one picture from nearer than 60 m."""
    seen = rows(); out = {}; S = {n: street_of(n) for n in STREETS}; S = {n: p for n, p in S.items() if len(p) > 2}; parts = {}
    double = twins(B)
    for b in B.values():
        if "#" in b["id"] and b["id"] not in double: parts.setdefault(b["id"].split("#")[0], []).append(b)
    def share(b):
        q = (seen or {}).get(b["id"]); fp = b["footprint"]; n = len(fp) - (fp[0] == fp[-1])
        if seen is None: return [1000] * n, True
        v = [(q or {}).get(str(k)) or [0] * 6 for k in range(n)]; near = [x for x in v if x[0] >= 120 and x[2] < 60 and x[4] < KM[1] and x[5] > KM[0]]; return [x[0] for x in v], bool(near)
    C = []
    for b in B.values():
        if "#" in b["id"] or any(b["id"].startswith(t) for t in taken) or b["style"] == "canopy": continue
        fp = np.array(b["footprint"], float); c = fp.mean(0)
        if not (2900 < c[0] < 3900 and 1180 < c[1] < 4300) and not (2560 < c[0] < 3900 and 3950 < c[1] < 4300): continue
        d = {n: float(np.min(np.linalg.norm(p[None] - fp[:, None], axis=2))) for n, p in S.items()}
        if not d: return out
        st = min(d, key=d.get); q, ok = share(b)
        if d[st] > 55 or not ok: continue
        C.append((st, b, q, d[st]))
    C.sort(key=lambda t: (STREETS.index(t[0]), t[1]["footprint"][0][0] if t[0] == "41st Street" else -t[1]["footprint"][0][1], t[1]["id"])); names, flats = list(HOTELS), list(FLATS); shops = {"41st Street": Tenants("forty-first", TRADES), "Indian Creek Drive": Tenants("creek", BEACH), "Collins Avenue": Tenants("collins", BEACH + TRADES[:12])}; last = []; lit = []
    for st, b, q, dist in C:
        fp = np.array(b["footprint"], float); H = b["top"] - b["base"]; e = np.roll(fp, -1, 0) - fp; W = float(np.hypot(*e.T).max()); area = abs(float(np.sum(fp[:, 0] * np.roll(fp[:, 1], -1) - np.roll(fp[:, 0], -1) * fp[:, 1]))) / 2; up = parts.get(b["id"], [])
        if H < 2.9 or area < 45: continue
        for t in range(24):      # neighbours never share a colour or a kind of front, nor do the next but one share the colour
            s = style(b, st, H, W, area, random.Random(zlib.crc32(("%s|%d" % (b["id"], t)).encode())), names, flats, shops[st]); key = (s["body"], s["face"], s.get("manner"))
            if all(key[0] != q_[0] for q_ in last[-2:]) and (not last or key[1:] != last[-1][1:] and (key[1] != last[-1][1] or t > 12)) or t == 23: break
            for k, L in (("name", names), ("name", flats)):
                if s.get(k) and (s[k] in HOTELS) == (L is names): L.append(s[k])
        if s.get("name") and s["base"] != "shops":      # hotels and motels carry tubes and a wash, no two neighbours alike; the tall flats between them stay quiet
            lit.append(lights(random.Random(zlib.crc32((b["id"] + "light").encode())), lit)); T_ = lit[-1]
            if s["name"] in HOTELS: s.update(lights=T_, neon=T_["sign"]); s.update(flood=T_["flood"], flood_power=T_["power"] * 0.7, flood_step=s["bay"] * 2) if T_["mode"] in ("both", "wash") else None
            elif T_["mode"] != "dark": s.update(lights=T_, neon=T_["sign"], lit_name=True)
        last.append(key); s["absorbed"] = [i for i in B if i.startswith(b["id"] + "#")]; s["seen"] = q; s["upper"] = [{**u, "seen": share(u)[0]} for u in up]; out[b["id"]] = s
    return out


# ---------------------------------------------------------------- the rows behind: whole houses of the tower kit (places/tower.py), windows worked out in the shader, ledges and balconies real
def _skirt(H, col):
    """Foot of a house whose ground floor has the same windows as the others: the wall goes into the ground, a darker painted plinth."""
    H.K.m.lod = (0, 3)
    if H.z0 > 0.5: return
    for c in H.ch: H.K.sheet(c, "tower_solid", 0, c.L, -1.6, H.z0, 0.0, T.kind(dark(col, 0.8), T.PAINT))


def court(H, r, P):
    """Flats and small hotels of 1938 to 1958, two to five storeys: sun-bleached paint, wide windows under eyebrows that run round the corners, a stack of balconies, one tall coloured fin."""
    body, trim, acc, acc2 = (lin(c) for c in r.choice(PASTEL + PASTEL + WHITES)); F = [0.05, 0.068, 0.072]; fh = H.fh; g0 = H.z0 + H.g; bay0 = r.uniform(2.9, 3.9); w = r.uniform(0.5, 0.72); fr = lin(r.choice(["#e8e6df", "#b9bdbf", "#8d9296", "#d9d7d0"])); hi = min(0.9 + r.uniform(1.2, 1.5), fh - 0.35)
    brow = r.choice(["ring", "ring", "each", "none"]); band = r.random() < 0.45; zs = g0 + fh * np.arange(H.n); rail = r.choice([2, 3, 3]); long_ = max((c for c in H.ch if H.level(c) is not None), key=lambda c: c.L, default=None); _skirt(H, body)
    for c in H.ch:
        lv = H.level(c)
        if lv is None: H.closed(c, g0, H.top, body); continue
        nb, bw = H.grid(c, bay0); u = lambda s, bw=bw: s / bw; rP = T.row(bw, fh, a=0.5, b=0.5, lo=1, hi=1, streak=0.0)
        if c.L < 2.4: H.wall(c, 0, c.L, g0, H.top, rP, body, u); continue
        q = T.row(bw, fh, a=0.5 - w / 2, b=0.5 + w / 2, lo=0.9, hi=hi, rec=0.18, n=3 if bw * w > 2.1 else 2, cross=r.choice([0.0, 0.0, 0.33]), mull=0.05, F=F, rough=0.07, frame=fr, use=0, streak=0.85, speck=0.10, second=acc2, mode=0.5 if band else 0.0, ledge={"ring": 0.5, "each": 0.4}.get(brow, 0.0))
        k = nb // 2 if c is long_ and nb >= 3 else -1; m = 2 if nb >= 6 else 1; spans = [(0, nb * bw)] if k < 0 else [(0, k * bw), ((k + m) * bw, nb * bw)]
        for a, b in spans:
            if b - a > 0.1: H.wall(c, a, b, g0, H.roof, q, body, u)
        if k >= 0:      # the stack of balconies in the middle, glass from floor to ceiling behind it
            G = dict(rec=0.12, lo=0.0, hi=fh - 0.4, a=0.12, b=0.88, n=3, mull=0.05, F=F, rough=0.06, frame=fr, slab=0.2, streak=0.5); a, b = k * bw, (k + m) * bw
            H.wall(c, a, b, g0, H.roof, T.row(bw, fh, D=1.2, rail=0, **G), body, u, far=T.row(bw, fh, D=1.2, rail=rail, **G)); H.balconies(c, a + 0.1, b - 0.1, zs[1:] if g0 < 0.5 else zs, 1.25, trim, rail, body if rail == 2 else lin("#e6e6e2")[:3])
        H.wall(c, 0, c.L, H.roof, H.top, rP, body, u)
        if lv == 2: continue
        H.K.m.lod = T.NEAR; near = min(H.near[i] for i in c.ids) < 260
        if brow == "each" and near:
            for i in range(nb):
                if not k <= i < k + m or k < 0: H.K.block(c, (i + 0.5 - w / 2) * bw - 0.18, (i + 0.5 + w / 2) * bw + 0.18, zs + hi + 0.06, zs + hi + 0.14, 0.0, 0.5, T.kind(trim, T.PAINT), "ftbe", soffit=T.kind(dark(trim, 0.9), T.SOFFIT))
        if near and brow != "none": H.K.block(c, 0, c.L, zs + 0.82, zs + 0.88, 0.0, 0.06, T.kind(trim, T.PAINT), "ft", True)
        if c is long_ and c.L > 11 and r.random() < 0.6: x = r.choice([1.0, c.L - 1.0, k * bw - 0.35 if k > 0 else 1.0]); H.K.m.lod = (0, 2); H.K.block(c, x - 0.3, x + 0.3, 0.3, H.top + r.uniform(0.7, 1.8), -0.05, 0.42, T.kind(acc, T.PAINT), "fte")
    if brow == "ring": H.ledge(zs + hi + 0.08, zs + hi + 0.17, 0.5, trim, lod=T.NEAR)
    H.ledge(H.top - 0.28, H.top - 0.12, 0.08, acc); H.ledge(H.top - 0.12, H.top + 0.05, 0.16, trim); return body


def slab(H, r, P):
    """Resort slab of 1950 to 1965: windows in one unbroken ribbon under thin concrete ledges, or an egg-crate of ledges and fins; one closed end wall in stone or colour."""
    body, trim, acc, acc2 = (lin(c) for c in r.choice(WHITES)); F, _ = T._tint(r); F = [min(v * 0.5, 0.2) for v in F]; fh = H.fh; g0 = H.z0 + H.g; bay0 = r.uniform(3.3, 4.4); crate = r.random() < 0.4; fr = lin(r.choice(["#b9bdbf", "#3b322b", "#e2e0d8"])); hi = min(2.5, fh - 0.4); zs = g0 + fh * np.arange(H.n)
    end = lin(r.choice(["#b9a88c", "#a78f73", "#c9bda8", "#4f8f8e", "#c07a52", "#6f8f9a", "#d9b98a"])); led = 0.95 if crate else r.uniform(0.4, 0.75); vert = 1 if crate else r.choice([0, 0, 2, 3]); low = 0.0 if crate or r.random() < 0.3 else 0.95
    for c in H.ch:
        lv = H.level(c)
        if lv is None: H.closed(c, g0, H.top, body); continue
        nb, bw = H.grid(c, bay0); u = lambda s, bw=bw: s / bw; rP = T.row(bw, fh, a=0.5, b=0.5, lo=1, hi=1, streak=0.0)
        if c.L < 9: H.wall(c, 0, c.L, g0, H.top, T.row(bw, fh, a=0.5, b=0.5, lo=1, hi=1, panel=(1.2, fh / 4), streak=0.0, speck=0.12) if c.L > 3 else rP, end if c.L > 3 else body, u); continue
        q = T.row(bw, fh, D=led if crate else 0.0, a=0.0, b=1.0, lo=low, hi=hi, rec=0.14, n=3 if bw > 3.6 else 2, mull=0.05, F=F, rough=0.05, frame=fr, use=0, streak=0.5, second=acc2, mode=0.5, slab=0.16, ledge=led); H.wall(c, 0, c.L, g0, H.roof, q, body, u); H.wall(c, 0, c.L, H.roof, H.top, rP, body, u)
        if lv == 2: continue
        H.K.m.lod = T.NEAR; H.K.block(c, 0, c.L, zs + hi + 0.04, zs + hi + 0.2, 0.0, led, T.kind(trim, T.PAINT), "ftb", True, soffit=T.kind(dark(trim, 0.92), T.SOFFIT))
        if low and min(H.near[i] for i in c.ids) < 300: H.K.block(c, 0, c.L, zs + low - 0.08, zs + low, 0.0, 0.07, T.kind(trim, T.PAINT), "ft", True)
        if crate and min(H.near[i] for i in c.ids) < 300: H.balconies(c, 0.1, c.L - 0.1, zs, led - 0.05, trim, 3, lin("#e6e6e2")[:3], th=0.02)
        if vert:
            for i in range(0, nb + 1, vert): x = min(max(i * bw, 0.1), c.L - 0.1); H.K.block(c, x - 0.08, x + 0.08, g0, H.roof, 0.0, led - 0.04, T.kind(trim, T.PAINT), "fe")
        x = r.choice([0.0, c.L - 3.4]) if c.L > 24 else None
        if x is not None: H.K.m.lod = (0, 2); H.K.block(c, x, x + 3.4, g0, H.top + r.uniform(0.0, 2.4), -0.05, led + 0.06, T.kind(end, T.PAINT), "fte")
    if H.z0 + H.g < 0.5: _skirt(H, body)
    H.ledge(H.top - 0.02, H.top + 0.16, max(led * 0.8, 0.3), trim); return body


T.FAMILY.update(court=court, slab=slab)
BACK_KM = (24.3, 29.72)


class Group:
    """All houses of one 256 m tile that stand behind the first row, in one mesh a material: three or four draw calls instead of hundreds. Behaves like tower.Site for build.py."""
    def __init__(self, b, street, spec, signs):
        self.id = b["id"]; self.key = b["id"][:8]; self.tile = b["tile"]; self.signs = signs; self.spec = spec; self.origin = [b["tile"][0] * 256.0 + 128, 0.0, b["tile"][1] * 256.0 + 128]; self.yaw = 0.0
        self.W, self.H, self.gap = 256.0, 0.0, 0.0; self.objects = []; self.flood = [0, 0, 0, 0]; self.flood_geo = [3.6, 3.2, 5.0, 0]; self.m = Mesh()


def grouped(out):
    """Specs of the tower kit -> one spec a tile."""
    G = {}
    for i in sorted(out): G.setdefault(tuple(out[i]["b"]["tile"]), []).append(i)
    return {v[0]: dict(make=row_of_houses, site=Group, name="", members=[out[i] for i in v], also=v[1:], street="behind", face="%d" % len(v)) for v in G.values()}


def row_of_houses(S, P):
    for s in P["members"]:
        t = T.Site(s["b"], None, s, S.signs); T.tower(t, s); o = np.array(t.origin) - np.array(S.origin); close = min(min(v) for v in s["near"].values()) < 70; S.H = max(S.H, t.H)
        for mat, (lo, hi), V, *rest in t.m.parts:
            if hi or close: S.m.parts.append((mat, (lo, hi or 0.5), np.asarray(V) + o, *rest))


def behind(B, taken, seen=None):
    """{id: spec of the tower kit} for every other house on the island that a driver between BACK_KM sees and that fills more than a few pixels. Small houses with tiled roofs stay the city's."""
    keep = D.KM; D.KM = BACK_KM; double = twins(B)
    try: S = D.auto({k: b for k, b in B.items() if k not in double}, taken, seen)
    finally: D.KM = keep
    out = {}
    for i, s in S.items():
        b = s["b"]; c = np.mean(b["footprint"], 0); H = max(e["top"] for e in [b] + s["parts"]) - b["base"]; a = np.array(b["footprint"], float); area = abs(float(np.dot(a[:, 0], np.roll(a[:, 1], -1)) - np.dot(a[:, 1], np.roll(a[:, 0], -1)))) / 2; r = random.Random(zlib.crc32((i + "back").encode()))
        if c[0] < 2560 or c[1] < 1230 or (H < 8 and area < 260) or b["style"] in ("hut", "canopy", "villa"): continue
        def pick(*w): return r.choices([k for k, _ in w], [v for _, v in w])[0]
        f = pick(("condo_glass", 0.5), ("condo_white", 0.35), ("slab", 0.15)) if H > 42 else pick(("condo_white", 0.4), ("slab", 0.4), ("condo_glass", 0.2)) if H > 17 else pick(("court", 0.75), ("slab", 0.25)) if H > 11 else "court"
        if b["style"] == "garage": f = "parking"
        elif b["style"] == "shop" and H < 17: f = pick(("masonry", 0.45), ("slab", 0.3), ("court", 0.25))
        if f in ("court", "slab") and b["style"] != "shop":      # no shops at the foot of flats in the side streets: the ground floor is a floor like the others
            q = dict(b); n = max(1, round((b["roof"] - b["base"]) / 3.1)); q.update(ground_storey=0.0, storeys=n, storey=(b["roof"] - b["base"]) / n); s["b"] = q
        s["family"] = f; out[i] = s
    return grouped(out)
