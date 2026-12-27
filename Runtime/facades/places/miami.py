"""Ocean Drive, South Beach: the front buildings that fill the picture between about 6th and 9th Street (the block from 7th to 8th complete).
Sizes, heights and positions come from the map; storeys, massing and colour from the reference photographs (cache/refs/miami, for looking only).
All names and signs are invented."""
from fx.neon import lights
from .deco import deco_hotel
from .mimo import mimo_slab, shop_row
from . import known_near
from .downtown import auto as _downtown, rows_load, rows_save
STREET = "Ocean Drive"
REMOVE = ["598ae893"] + known_near.UNBUILT      # generated one-storey block on the pavement in front of AZALEA: the porches and terraces here take its place
def H(**k): return dict(make=deco_hotel, set_back=3.0, **k)
W = W_ = "#f7f5ee"
BUILDINGS = {
    # ---- south of 7th Street
    "dbedd132": H(name="ORIOLE", posts="square", motif="bands", porch_floor=0.42, bars=1, win_h=1.5, flood_step=2.4, storeys=3, body="#f3e4a6", trim=W, accent="#e58a4e", accent2="#f6efd2", plinth="#b9a76a", centre="plain", balcony="all", neon="#ff9a3c", flood="#32d26a",
                  font="Pacifico-Regular", menu="PAPAYA BAR", cafe=dict(awning=False, canvas="#2f6b3f", canvas2="#f0ede2", cloth="#f6f3ec")),
    "d16c383d": H(name="VESPER", motif="bands", bars=3, eyebrow=0.55, terrazzo="#b9a6b0", flood_step=4.2, neon_lines="#ffb347", storeys=5, floor=2.8, body="#ebe7f0", trim=W, accent="#8a78c8", accent2="#f0c75e", plinth="#8c88a0", centre="fin", neon="#c98cff", flood="#8a3cff",
                  menu="VESPER GRILL", cafe=dict(awning=True, canvas="#7c2430", cloth="#f4f1ea")),
    "5f8c64e1": H(name="SOLMARE", posts="square", porch_floor=0.7, win_w=2.2, bars=1, flood_step=2.8, storeys=5, floor=2.8, corners=[0, 2.2, 0, 0], body="#f3e7c6", trim=W, accent="#e0a03c", accent2="#3f6f9f", plinth="#a89870", centre="blade", fin="#3f6f9f", frieze=True,
                  neon="#ffb347", flood="#ff8a1e", font="BebasNeue-Regular", menu="SOL Y MAR", cafe=dict(awning=False, canvas="#e3a82b", canvas2="#f3f0e6", stripes=2.0)),
    # ---- 7th to 8th Street, the whole block
    "965c573c": H(name="CALYPSO", motif="bands", bars=3, win_w=2.0, storeys=2, ground=3.9, corners=[2.4, 0, 0, 0], body="#f5f3ec", trim=W, accent="#d8403a", accent2="#f2c230", plinth="#b0aca0", centre="blade", fin="#d8403a", frieze=True,
                  porch="terrace", neon="#ff4a3c", flood="#ff5a2a", font="Lobster-Regular", menu="CALYPSO", cafe=dict(awning=False, canvas="#c8322c", canvas2="#f3f0e6")),
    "8b2f629a": H(name="HALCYON", neon_lines="#ff5aa8", storeys=5, ground=3.95, floor=2.76, corners=[1.5, 1.5, 0, 0], centre_w=6.4, body="#f0ede3", trim=W, accent="#8fcabb", accent2="#e9a58f", plinth="#7fa39a",
                  neon="#35c8ff", flood="#2fe0a0", menu="CAFE LIMON", cafe=dict(awning=True, canvas="#f2efe6", cloth="#f6f3ec")),
    "d7845f03": H(name="LUMINA", posts="square", bars=1, eyebrow=0.9, flood_step=4.8, flood_power=0.8, neon_lines="#7fd0ff", storeys=3, floor=2.75, body="#eef2f4", trim=W, accent="#2e6fd0", accent2="#dfe9f5", plinth="#8090a8", centre="fin", fin="#f4f6f7", crown=1.2, fin_over=3.2,
                  neon="#3c7dff", flood="#2a5cff", font="BebasNeue-Regular", menu="BLUE HOUR", cafe=dict(awning=True, canvas="#1f4fa8", stripes=1.6, cloth="#f4f1ea")),
    "8c853fc4": H(name="TRADEWIND", motif="bands", porch_floor=0.7, win_h=1.5, flood_step=2.6, neon_lines="#ff6a3c", storeys=5, floor=2.85, body="#f6d9c2", trim=W, accent="#5bb8b0", accent2="#f7f1e3", plinth="#b89880", centre="fin", fin="#5bb8b0", centre_w=5.2, centre_cols=2,
                  neon="#ffd24a", flood="#ffa53c", menu="TRADEWIND", cafe=dict(awning=True, canvas="#2f8f88", stripes=1.4, cloth="#f6f3ec")),
    "561de5ae": H(name="AZALEA", bars=1, terrazzo="#d8b9b4", storeys=4, floor=2.9, corners=[1.2, 1.2, 0, 0], body="#f3cdd0", trim=W, accent="#f7f5ee", accent2="#7fc7c1", plinth="#b9989a", centre="blade", fin="#7fc7c1", balcony=True,
                  neon="#ff5fb4", flood="#ff3fa0", font="Pacifico-Regular", menu="AZALEA", cafe=dict(awning=False, canvas="#f3f0e8", canvas2="#f3c0c8", cloth="#f7d9dc")),
    "c3730c35": H(name="SEAGLASS", posts="square", motif="bands", bars=3, storeys=3, body="#cfe4ea", trim=W, accent="#f2a65a", accent2="#f7f5ee", plinth="#8aa3aa", centre="plain", frieze=True, balcony=True,
                  neon="#5ff0e0", flood="#22d0e0", menu="SEAGLASS", cafe=dict(awning=True, canvas="#e9b93a", cloth="#f4f1ea")),
    "faa1d5cd": H(name="NEPTUNA", bars=1, win_w=2.2, flood_step=4.0, storeys=2, ground=3.7, corners=[0, 2.2, 0, 0], body="#f4f2ea", trim=W, accent="#2f8f88", accent2="#cfe8e4", plinth="#8da39f", centre="fin", fin="#2f8f88", crown=1.0, fin_over=2.6,
                  porch="terrace", neon="#3cffb0", flood="#32d26a", font="BebasNeue-Regular", menu="NEPTUNA", cafe=dict(awning=False, canvas="#2f8f88", canvas2="#f3f0e6", stripes=2.0)),
    # ---- north of 8th Street
    "77ec44f4": H(name="CORSAIR", posts="square", eyebrow=0.5, bars=3, flood_step=2.4, storeys=2, ground=3.7, corners=[2.0, 0, 0, 0], body="#f1e9d2", trim=W, accent="#27406e", accent2="#d9c58f", plinth="#9c947c", centre="blade", fin="#27406e", frieze=True,
                  neon="#b48cff", flood="#8a3cff", menu="CORSAIR", cafe=dict(awning=True, canvas="#27406e", stripes=1.2, cloth="#f4f1ea")),
    "7c71136f": H(name="PALMETTO", motif="bands", porch_floor=0.45, win_h=1.5, storeys=3, body="#cfe8d5", trim=W, accent="#f08a6c", accent2="#f7f5ee", plinth="#8fae98", centre="fin", fin="#f08a6c", crown=1.6,
                  neon="#ff7a50", flood="#ff8a1e", font="Lobster-Regular", menu="PALMETTO", cafe=dict(awning=False, canvas="#f08a6c", canvas2="#f3f0e6")),
}


# ---- the rest of the set path's hotel side, 15th to 5th Street (Runtime/director/paths/miami.json runs south, hotels on the right):
# sizes from the map, everything else drawn from the kit by the building's id, so it never changes between builds. Towers over seven storeys stay worldgen's.
NAMES = ("MARISOL COQUINA ALBACORE SANDPIPER LAGUNITA ZEPHYR MARIGOLD PELAGIA SIROCCO TAMARIND NAUTILA CORALINE OLEANDER SUNDIAL MIRAMONTE ESPUMA KESTREL BRISA "
         "CAYENNE DORADO ISLAVERA JACARANDA LANTANA MANGROVE NERINE ORQUIDEA PAPILLON QUETZAL RIVAGE SOLSTICE TOPAZ UMBRA VERBENA YARROW ZINNIA ALMADRA BELAMAR "
         "CIRRUS DELMARA ESTRELLA FARO GALATEA JUNO LUCERNA NIMBUS OPALINE PRIMAVERA RIALTA SERENA VELA WISTERIA ANEMONE BARCAROLE CITRINE DAMASK ELAN").split()
PAL = [  # body, accent, second accent, plinth, neon, flood. Bodies are the painted colours of the district (pink, mint, butter, sky, peach, lilac), not off-whites; every third house is white (below)
    ("#f7f4ea", "#3f8fbf", "#f2c9a0", "#8f9aa0", "#4fd0ff", "#3c8cff"), ("#f6df9c", "#d9743c", "#6fb7a8", "#b39a5c", "#ffb04a", "#ff9a3c"), ("#f3b9b2", "#4fa9a2", "#f7f5ee", "#b08480", "#ff6fb8", "#ff4fa8"),
    ("#b4dccb", "#e8876a", "#f7f5ee", "#7fa494", "#5ff0d0", "#2fd6a8"), ("#d2c5e8", "#6f5fb8", "#f1cf70", "#8a80a6", "#c79cff", "#9a5cff"), ("#f9f7f0", "#d8453c", "#f2c230", "#a9a59a", "#ff5a48", "#ff6a3a"),
    ("#f1e3a8", "#2f8f88", "#e9a85a", "#a2965c", "#48ffc0", "#35d67a"), ("#b3d3e8", "#f0a050", "#ffffff", "#7f98ac", "#7fd0ff", "#4f9cff"), ("#f6c79a", "#4f79b8", "#f7f1e3", "#b08c66", "#ffd65a", "#ffb050"),
    ("#d9e6b8", "#5f9a55", "#f3ecd0", "#8f9f74", "#9cff7a", "#5fe06a")]
CANVAS = ["#f2efe6", "#7c2430", "#1f4fa8", "#2f6b3f", "#e3a82b", "#c8322c", "#2f8f88", "#f08a6c", "#27406e", "#f3c0c8"]


# ---- 12th Street, heading south: set from the street photograph of this spot (looked at only). White streamline fronts, the pavement under rows of red and
# yellow square umbrellas. The nine-storey block south of the corner was worldgen's generic tower; here it is a white slab hotel with a cafe.
BUILDINGS["a36c1ea1"] = dict(make=mimo_slab, name="ALCIONA", storeys=9, floor=3.05, ground=4.6, body="#f2f0e8", trim=W, accent="#dfe9e6", accent2="#d9dedc", neon="#4fd0ff", side_front=True, face="balcony", bay=5.4, pylon=4.2, pylon_left=False,
                             roof_sign=False, half_road=5.65, font="Limelight-Regular", cafe=dict(rows=2, canvas=["#e2b22c", "#e2b22c", "#c9302a"]))
OVER = {"e5edafa1": dict(style="deco", body="#f3f1ea", accent="#b9c7cc", accent2="#e9e6dc", plinth="#9aa3a3", centre="plain", posts="round", porch="porch", corners=[0, 2.4, 0, 0], stripes=False, frieze=False, bars=3, win_h=1.5,
                         eyebrow=0.7, eyebrow_th=0.09, eyebrow_stepped=False, porch_floor=0.42, cafe=dict(rows=2, canvas="#c9302a", canvas2="#c9302a")),
        "61710411": dict(cafe=dict(rows=2, canvas="#e2b22c", canvas2="#e2b22c"))}


def auto(B, street_of, taken):
    import random, zlib
    import numpy as np
    from . import collins      # 41st Street, Indian Creek Drive, Collins Avenue, km 25.3 to 29.7
    known = known_near.auto(B, taken); taken = set(taken) | set(known) | {i for s in known.values() for i in s["also"]}      # towers people know, by Runtime/skyline/known.py
    out = _ocean(B, street_of(STREET), taken, random, zlib, np); out.update(known); mid = collins.auto(B, street_of, set(taken) | set(out)); out.update(mid)
    if mid: out.update(collins.behind(B, set(taken) | set(out)))
    out.update(_collins(B, street_of("Collins Avenue"), set(taken) | set(out), random, zlib, np)); out.update(collins.grouped(_downtown(B, set(taken) | set(out)))); return out


def mass(b, parts, front, np):
    """(height, storeys, volumes the front takes in) of a house with upper volumes: one that stands flush over the pavement and covers most of the house is part of the front,
    a small flush one is dropped, all that stand back stay city houses behind it. front: metres from the street line for a list of points, larger = farther back."""
    area = lambda f: abs(float(np.dot(f[:, 0], np.roll(f[:, 1], -1)) - np.dot(f[:, 1], np.roll(f[:, 0], -1)))) / 2
    fp = np.array(b["footprint"], float)[:, :2]; f0, a0 = float(front(fp).min()), max(area(fp), 1.0); top, n, gone = b["top"], b["storeys"], []
    for q in sorted(parts, key=lambda q: q["base"]):
        g = np.array(q["footprint"], float)[:, :2]
        if float(front(g).min()) - f0 > 3.2: continue
        gone.append(q["id"])
        if area(g) > 0.45 * a0 and q["base"] < top + 1.5: top = max(top, q["top"]); n += q["storeys"]
    return top - b["base"], n, gone


def _ocean(B, street, taken, random, zlib, np):
    parts = {}
    for q in B.values():
        if "#" in q["id"]: parts.setdefault(q["id"].split("#")[0], []).append(q)
    def odx(y): return street[int(np.argmin(np.abs(street[:, 1] - y)))][0]
    C = []
    for b in B.values():
        if "#" in b["id"]: continue      # an upper volume is no house: a hotel with a cafe would stand on a roof
        fp = np.array(b["footprint"]); cy = float(fp[:, 1].mean()); gap = odx(cy) - float(fp[:, 0].max())
        if -935 < cy < 1085 and 0 < gap < 22: C.append((cy, gap, float(fp[:, 1].min()), float(fp[:, 1].max()), b))
    out = {}; names = list(NAMES); lit = []
    for cy, gap, y0, y1, b in sorted(C, key=lambda c: -c[0]):      # driving order: north to south
        hgt, floors, absorbed = mass(b, parts.get(b["id"], []), lambda f: odx(float(np.mean(f[:, 1]))) - f[:, 0], np)
        own = next((k for k in BUILDINGS if b["id"].startswith(k)), None)      # light plans run down the street through the hand-made fronts too: no two neighbours alike
        if own and BUILDINGS[own]["make"] is deco_hotel: lit.append(lights(random.Random(zlib.crc32((own + "light").encode())), lit, y1 - y0)); BUILDINGS[own]["lights"] = lit[-1]
        if any(b["id"].startswith(t) for t in taken) or floors > 7 or hgt > 25 or b["style"] == "canopy" or y1 - y0 < 11 or hgt < 5.5 or not names: continue
        if any(o[4] is not b and o[1] < gap - 6 and min(y1, o[3]) - max(y0, o[2]) > 0.5 * (y1 - y0) for o in C): continue      # stands behind another front
        r = random.Random(zlib.crc32(b["id"].encode())); n = max(2, min(floors, int((hgt - 0.9 - 3.8) / 2.75) + 1)); W = y1 - y0
        body, acc, acc2, plinth, neon, flood = r.choice(PAL)
        if r.random() < 0.2: body = "#f8f5ec"
        centre = "plain" if W < 12.5 else r.choice(["fin", "blade", "crown", "plain"] if n >= 3 else ["blade", "crown", "plain", "plain"])
        porch = r.choice(["round", "round", "square", "piers", "none", "terrace", "terrace"]); mode = r.choice(["wash", "wash", "wash", "neon", "neon", "dark"])
        c1, c2 = r.choice(CANVAS), r.choice(CANVAS)
        s = H(name=names.pop(r.randrange(len(names))), storeys=n, height=hgt, absorbed=absorbed, body=body, trim=W_, accent=acc, accent2=acc2, plinth=plinth, neon=neon, flood=flood, centre=centre, flood_mode=mode,
              posts=porch if porch != "terrace" else "round", porch="terrace" if porch == "terrace" else "porch", motif=r.choice(["rings", "bands"]), porch_floor=r.choice([0.42, 0.55, 0.7]),
              bars=r.choice([1, 2, 3]), win_h=r.choice([1.25, 1.35, 1.5]), eyebrow=r.choice([0.5, 0.7, 0.9]), eyebrow_th=r.choice([0.09, 0.09, 0.16]), eyebrow_stepped=r.random() < 0.3,
              stripes=r.random() < 0.7, frieze=r.random() < 0.4, flood_step=r.choice([2.4, 3.2, 4.2]), steps_w=3.4 if W > 13 else 2.6, font=r.choice(["Limelight-Regular", "BebasNeue-Regular", "Pacifico-Regular", "Lobster-Regular"]),
              cafe=dict(awning=r.random() < 0.5, canvas=c1, canvas2=c2 if r.random() < 0.5 else "#f3f0e6", stripes=r.choice([0.0, 0.0, 1.4, 2.0])))
        if n <= 4 and r.random() < 0.3: s["balcony"] = r.choice([True, "all"])
        if r.random() < 0.22:      # Mediterranean revival, which Ocean Drive also has
            s.update(style="med", centre="plain", posts="arches", porch="porch", body=r.choice(["#f1d9a8", "#f3c9b0", "#f4ead2", "#e9c48f"]), accent2="#f7f1e0", accent="#8a4a2c", plinth="#9a8468", flood_mode=r.choice(["dark", "wash"]), flood="#ffb36a", motif="bands", bars=3)
            s.pop("balcony", None); s.pop("neon_lines", None)
        if mode == "neon" or r.random() < 0.3: s["neon_lines"] = neon
        if "fin" in centre or centre == "blade": s["fin"] = acc
        if centre == "crown": s["crown"] = r.choice([1.6, 2.2])
        o = OVER.get(b["id"][:8])
        if o: s.update(o); [s.pop(k, None) for k in ("balcony", "neon_lines") if "body" in o]
        lit.append(lights(random.Random(zlib.crc32((b["id"] + "light").encode())), lit, W)); s["lights"] = lit[-1]
        out[b["id"]] = s
    return out


# ---- Collins Avenue along the set path, as far north as the district's map data goes (about 26th Street; 41st needs a larger district from worldgen).
# Both sides. Five storeys and more: the mid-century slab; one and two: shop rows; three and four: the Ocean Drive kit. Over sixteen storeys stays worldgen's.
MIMO = ("ATOLLA CARAVELA DELPHINE FLAMINGA GALAXIA HORIZONTE ISLANDIA JETSTREAM LAGOMAR MONACA NOVAMAR ORBITA PARASOL SATURNIA TROPICA ULTRAMAR VISTAMAR AQUALUNA "
        "BELMARA COSTANERA DUNAMAR ELDORADA MARAZUL SOLARIS SKYLARK SUNLINER TRADEMAR PLAYAMAR COPAMAR CORALMAR PALMAIRE").split()
MPAL = [("#f4f2ea", "#2f9fb0", "#f0e2c0"), ("#f6efe0", "#e0703c", "#cfe4e8"), ("#eef0ee", "#d8b02a", "#f2c9c0"), ("#f3ece6", "#3f6fb8", "#f7e39a"), ("#f7f5ee", "#e0558a", "#bfe3da"), ("#efe9dc", "#4fa86a", "#f3d8a8")]


def _collins(B, street, taken, random, zlib, np):
    out = {}; lit = []; names = list(MIMO); dnames = [n for n in NAMES][::-1]
    for b in B.values():
        if "#" in b["id"]: continue
        fp = np.array(b["footprint"]); c = fp.mean(0)
        if not (1085 < c[1] < 2600) or any(b["id"].startswith(t) for t in taken): continue
        k = int(np.argmin(np.linalg.norm(street - c, axis=1))); near = street[np.linalg.norm(street - street[k], axis=1) < 70.0]
        if len(near) < 3: continue
        t = np.linalg.svd(near - near.mean(0))[2][0]; nn = np.array([t[1], -t[0]]); d = np.abs((fp - street[k]) @ nn); front = float(d.min()); Wd = float(np.ptp(fp @ t)); hgt = b["top"] - b["base"]
        if not (4.0 < front < 17.0) or Wd < 9.0 or hgt < 4.0 or b["storeys"] > 16 or b["style"] == "canopy": continue
        r = random.Random(zlib.crc32(b["id"].encode())); n = b["storeys"]
        if n >= 3 and names:
            body, acc, acc2 = r.choice(MPAL)
            out[b["id"]] = dict(make=mimo_slab, street="Collins Avenue", name=names.pop(r.randrange(len(names))), storeys=min(n, max(3, int((hgt - 5.0) / 2.95) + 1)), body=body, trim="#f7f5ee", accent=acc, accent2=acc2,
                                neon=r.choice(["#ff5aa8", "#4fd0ff", "#ffd24a", "#7dffb0", "#ff7a3c"]), face=r.choice(["ribbon", "balcony", "balcony", "grid"]), roof_sign=r.random() < 0.6,
                                font=r.choice(["BebasNeue-Regular", "Oswald", "Limelight-Regular"]), script=r.choice(["Yellowtail-Regular", "Pacifico-Regular", "Lobster-Regular"]))
            lit.append(lights(random.Random(zlib.crc32((b["id"] + "light").encode())), lit, Wd)); out[b["id"]]["lights"] = lit[-1]
        elif n <= 2: out[b["id"]] = dict(make=shop_row, street="Collins Avenue", name="", storeys=n, body=r.choice(["#efe9dc", "#f4f2ea", "#e6dccb", "#f3e6d0", "#dfe7ea"]), trim="#f7f5ee")
    return out
