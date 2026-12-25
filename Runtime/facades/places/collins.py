"""41st Street, Indian Creek Drive and Collins Avenue (km 25.4 to 29.7 of the set path): which houses are made by hand rules (fx/coast.py), and how each one looks.
Outline, height and upper volumes come from the map and the laser scan, the sides the camera sees from Runtime/worldgen/seen_miami.json. Style, colours, tenants are drawn
from the house's id, so they never change between builds. Every name is invented; no shop name appears twice."""
import json, math, os, random, zlib
import numpy as np
from fx.coast import coast
from fx.mesh import lin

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
    if H < 5.6 or (H < 8.6 and (street == "41st Street" or k < 0.55 and street == "Collins Avenue") and W > 7):      # shops, one or two storeys
        one = H < 6.6; s = pal(SHOPW); s.update(base="shops", shops=shops, storeys=1 if one else 2, ground=min(4.3, H - 3.3) if not one else 4.0, parapet=r.uniform(0.5, 0.95), manner=r.choice(["canopy", "canopy", "canopy", "awnings", "awnings", "flat", "tiles"]),
            face=r.choice(["ribbon", "punched", "punched", "ribbon"]), ledge=r.choice([0.0, 0.35, 0.6]), bay=r.uniform(2.9, 4.4), widths=(4.6, 8.0) if W < 30 else (5.2, 10.5), canopy=r.uniform(1.4, 2.2), fins=r.choice([0, 0, 1, 2]), ac=0.12, frame=r.choice(["#b9bdbf", "#3b322b", "#d9d7d0"]))
    elif H < 15.5 and street == "41st Street":      # offices and banks over shops
        s = pal(SHOPW); s.update(base="shops", shops=shops, storeys=n, ground=4.3, face=r.choice(["ribbon", "ribbon", "curtain", "cells"]), ledge=r.choice([0.5, 0.8]), fins=r.choice([0, 1, 1, 2]), manner=r.choice(["canopy", "canopy", "tiles"]), bay=r.uniform(2.8, 3.8), ac=0.0, frame=r.choice(["#3b322b", "#b9bdbf"]))
    elif H < 15.5:      # motels, garden flats and small hotels
        s = pal(PASTEL if r.random() < 0.6 else WHITES); f = r.choice(["gallery", "gallery", "punched", "punched", "balcony"]) if H < 11.5 else r.choice(["balcony", "punched", "ribbon", "cells"])
        s.update(base="flats", storeys=n, ground=min(3.2, H / 2), face=f, brows=r.random() < 0.7, stripe=r.random() < 0.4, jalousie=r.choice([0, 0, 4, 5]), rail=r.choice(["bars", "bars", "solid", "half"]), bay=r.uniform(3.9, 4.8), bay_side=r.uniform(3.6, 5.0), ac=0.35, dado=r.random() < 0.3, posts=r.choice([1, 2]),
                 doors=[r.choice(["#3f8f93", "#c8674a", "#e4dfd2", "#2f5570", "#d9b45c"])], name=flats.pop(r.randrange(len(flats))) if flats and W > 11 else None, neon=r.choice(["#2d4f58", "#7a2f28", "#33352f", "#f1ede2"]), script=r.choice(["Yellowtail-Regular", "Yellowtail-Regular", "Lobster-Regular", "Limelight-Regular"]), frame=r.choice(["#d9d7d0", "#b9bdbf"]))
        if street == "Collins Avenue" and r.random() < 0.35: s.update(base="shops", shops=shops, ground=4.0, manner=r.choice(["canopy", "awnings"])); s.pop("name")
    else:      # resort hotels and tall flats
        s = pal(WHITES if r.random() < 0.8 else PASTEL); tall = H > 27; hotel = names and r.random() < (0.75 if street == "Collins Avenue" else 0.4)
        s.update(base="lobby" if area > 220 else "garage", storeys=n, ground=r.uniform(4.4, 5.2), parapet=r.uniform(0.7, 1.2), face=r.choice(["balcony", "balcony", "balcony", "cells", "ribbon"] if not tall else ["balcony", "balcony", "balcony", "curtain", "ribbon"]), rail=r.choice(["bars", "bars", "glass", "solid", "panels"] if not tall else ["glass", "glass", "bars", "solid"]),
                 bay=r.uniform(3.9, 5.2), depth=r.uniform(1.25, 1.6), fins=r.choice([1, 2, 2, 3]), slab_out=r.choice([0.12, 0.25, 0.4]), pier=r.choice([0.6, 1.2, 2.2]), ac=0.0, canopy_shape=r.choice(["flat", "flat", "folded"]), wings=r.choice(["glass", "louvres", "blocks"]), stone=r.choice([None, "#b9a88c", "#8f8a80", "#a78f73"]),
                 frame=r.choice(["#3b322b", "#b9bdbf", "#2b2d2f"]), fin_paint=r.random() < 0.4, font=r.choice(["JosefinSans", "JosefinSans", "Limelight-Regular", "BebasNeue-Regular", "Yellowtail-Regular"]), neon=r.choice(NEON), canopy=r.uniform(4.0, 7.0), win_w=r.choice([1.5, 1.9]))
        if s["font"] == "JosefinSans": s["weight"] = 500
        if hotel:
            s["name"] = names.pop(r.randrange(len(names))); q = r.random()
            if q < 0.34 and s["face"] != "curtain": s.update(pylon=r.uniform(2.6, 3.8), pylon_over=r.uniform(1.6, 3.6), pylon_left=r.random() < 0.5, pier=max(s["pier"], 0.9))
            elif q < 0.62: s.update(roof_sign=True, roof_cap=min(1.5, 0.9 + H / 60))
            if r.random() < 0.5: s.update(flood_power=r.uniform(0.25, 0.6), flood=r.choice(["#ffe2ba", "#ffe2ba", "#ff9fb8", "#8fd8ff", "#ffc27a"]), flood_step=s["bay"] * 2)
    s.update(make=coast, street=street, half_road=HALF.get(street, 6.5)); return s


HALF = {"41st Street": 10.5, "Indian Creek Drive": 6.5, "Collins Avenue": 6.5}      # middle of the road to the kerb, metres


def rows():
    try: return json.load(open(SEEN))["houses"]
    except OSError: return None


def auto(B, street_of, taken):
    """{house id: spec} for every house beside the drive between KM[0] and KM[1] that fills at least 0.12 % of one picture from nearer than 60 m."""
    seen = rows(); out = {}; S = {n: street_of(n) for n in STREETS}; S = {n: p for n, p in S.items() if len(p) > 2}; parts = {}
    for b in B.values():
        if "#" in b["id"]: parts.setdefault(b["id"].split("#")[0], []).append(b)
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
    C.sort(key=lambda t: (STREETS.index(t[0]), t[1]["footprint"][0][0] if t[0] == "41st Street" else -t[1]["footprint"][0][1], t[1]["id"])); names, flats = list(HOTELS), list(FLATS); shops = {"41st Street": Tenants("forty-first", TRADES), "Indian Creek Drive": Tenants("creek", BEACH), "Collins Avenue": Tenants("collins", BEACH + TRADES[:12])}; last = None
    for st, b, q, dist in C:
        fp = np.array(b["footprint"], float); H = b["top"] - b["base"]; e = np.roll(fp, -1, 0) - fp; W = float(np.hypot(*e.T).max()); area = abs(float(np.sum(fp[:, 0] * np.roll(fp[:, 1], -1) - np.roll(fp[:, 0], -1) * fp[:, 1]))) / 2; up = parts.get(b["id"], [])
        if H < 2.9 or area < 45: continue
        for t in range(6):      # neighbours never share both colour and kind of front
            s = style(b, st, H, W, area, random.Random(zlib.crc32(("%s|%d" % (b["id"], t)).encode())), names, flats, shops[st]); key = (s["body"], s["face"], s.get("manner"))
            if last is None or key[0] != last[0]: break
            for k, L in (("name", names), ("name", flats)):
                if s.get(k) and (s[k] in HOTELS) == (L is names): L.append(s[k])
        last = key; s["seen"] = q; s["upper"] = [{**u, "seen": share(u)[0]} for u in up]; out[b["id"]] = s
    return out
