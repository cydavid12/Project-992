"""Who a background person is: build, age, clothes, colours, habits. All fictional, drawn from seeds. Pure numpy."""
import numpy as np

SHAPES = 40                       # distinct bodies and outfits per season and kind; colours vary per person
KINDS = ("adult", "senior", "child", "hiker")
SEASONS = ("spring", "summer", "autumn", "winter")


def lin(hexs):
    c = np.array([int(hexs[i:i+2], 16) for i in (0, 2, 4)])/255
    return tuple(float(x) for x in np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4))


SKIN = [lin(c) for c in ("E3B898", "D6A383", "C48E69", "AC7853", "8F6144", "724A33", "5B3A29", "E8C4AA")]
HAIR = [lin(c) for c in ("1C1613", "2A1F18", "3D2B1F", "5A422D", "86694A", "63382A", "8D8A86", "BDB9B3")]
# worn colours: most people in a street wear black, navy, grey, denim, beige; a few wear something bright
OUTER = (("1E1F22", 4), ("272D37", 4), ("3D4045", 4), ("5C5D5E", 3), ("957C5E", 3), ("4A4E40", 3), ("5A4838", 2), ("B8AC97", 3), ("5A2A2C", 1), ("2F4A5C", 1), ("8A8D8E", 1))
SPORT = (("A3382C", 2), ("C17A22", 2), ("2C6A74", 2), ("2F4C80", 3), ("6E7A3A", 2), ("1D2430", 3), ("3A3C40", 2), ("7D3350", 1))
TOP = (("DCDAD4", 5), ("8F9296", 3), ("24272C", 4), ("2D3A52", 3), ("A9A08E", 2), ("6F7D74", 2), ("7A3A36", 1), ("B8866B", 1), ("9DB0C0", 2), ("C9B25E", 1), ("55606B", 2))
SUMMER = (("E6E3DC", 5), ("BFCBD4", 3), ("2A2F38", 3), ("C98F86", 2), ("7F9A8E", 2), ("D9C79B", 2), ("37507A", 2), ("9A3F38", 1), ("B7B3AA", 2), ("5D6B4E", 1))
CHINO = (("1B1C1F", 6), ("26292F", 4), ("3D3F42", 3), ("23293A", 3), ("7E6E57", 2), ("5A5345", 2), ("8D8674", 1))
DENIM = (("2D3440", 4), ("475160", 3), ("21252E", 3), ("737D89", 1))
SHOE = (("17161A", 5), ("3B2A20", 3), ("D9D6CF", 3), ("50535A", 2), ("7A5F46", 1))
BAG = (("1B1B1E", 5), ("4A3426", 3), ("2A3446", 2), ("7C6A52", 2), ("55584F", 1))
ACCENT = (("7A2E2A", 2), ("6F6A62", 3), ("2E4A5A", 2), ("B08A45", 1), ("3A3F48", 3), ("8E8A83", 2), ("4C5A40", 1))
UMB = ("16181C", "16181C", "16181C", "1D2A3D", "3B1F26", "2F4A44", "7E2D28", "B7AA88", "4A5560")

E_OUT = dict(jacket=.016, blazer=.014, coat=.019, longcoat=.020, puffer=.028, raincoat=.022)
FABRIC = dict(jacket="Shell", blazer="Wool", coat="Wool", longcoat="Wool", puffer="Shell", raincoat="Shell")


def variant(seed, season="autumn", kind=None, umbrella=False, **force):
    """Deterministic person. Shape and outfit come from a shared pool, colours from the full seed.
    force: any key of the result, applied before colours (for example hat="helmet", bottom="trousers", bag="none")."""
    if season not in SEASONS:
        raise ValueError(f"unknown season {season!r}")
    seed = int(seed); c = np.random.default_rng([seed, 1])
    if kind is None:
        kind = c.choice(["adult", "senior", "child"], p=[.84, .12, .04])
    if kind not in KINDS:
        raise ValueError(f"unknown kind {kind!r}")
    if umbrella and kind == "child":
        kind = "adult"
    b = seed % SHAPES; r = np.random.default_rng([b, SEASONS.index(season), KINDS.index(kind), 6])
    fem = b % 2; f = float(np.clip((.88 if fem else .1)+r.normal(0, .09), 0, 1)); child, old, hike = kind == "child", kind == "senior", kind == "hiker"
    H = {"adult": 1.775-.13*fem, "senior": 1.71-.125*fem, "hiker": 1.76-.115*fem, "child": 1.24}[kind]
    H *= float(1+np.clip(r.normal(0, .04), -.085, .085)) if not child else r.uniform(.86, 1.16)
    ch = lambda items, p: str(r.choice(items, p=np.array(p)/sum(p)))
    outer, top, bottom, hat = "none", "tee", "trousers", "none"
    if season == "winter":
        outer = ch(["coat", "longcoat", "puffer", "jacket"], [.30, .22, .34, .14]); top = ch(["sweater", "shirt"], [.7, .3]); hat = ch(["beanie", "none", "hood"], [.40, .48, .12])
    elif season == "summer":
        top = ch(["tee", "shirt", "sleeveless"], [.5, .32, .18] if fem else [.62, .38, 0]); bottom = ch(["trousers", "shorts", "skirt"], [.46, .20, .34] if fem else [.58, .42, 0])
        hat = ch(["none", "cap", "sunhat"], [.80, .10, .10] if fem else [.80, .18, .02])
    else:
        outer = ch(["coat", "jacket", "blazer", "raincoat", "none", "longcoat"], [.20, .28, .17, .09, .18, .08]); top = ch(["sweater", "shirt", "hoodie"], [.42, .34, .24])
        bottom = ch(["trousers", "skirt"], [.84, .16] if fem else [1, 0]); hat = ch(["none", "beanie", "cap"], [.84, .08, .08])
        if outer != "none" and top == "hoodie" and outer != "jacket":
            top = "sweater"
    if hike:
        outer = "none" if season == "summer" else "jacket"; top = "tee" if season == "summer" else "sweater"; bottom = ch(["trousers", "shorts"], [.5, .5] if season == "summer" else [1, 0]); hat = ch(["beanie", "cap", "none", "sunhat"], [0 if season == "summer" else .4, .35, .15, .2])
    if child:
        outer = {"winter": "puffer", "summer": "none"}.get(season, "jacket"); top = "tee" if season == "summer" else "sweater"; bottom = "shorts" if season == "summer" else "trousers"
        hat = "beanie" if season == "winter" else ch(["none", "cap"], [.8, .2])
    hair = ch(["bob", "long", "bun", "pony", "short", "curly"], [.20, .32, .13, .17, .08, .10]) if fem else ch(["short", "crop", "wavy", "bald", "curly"], [.42, .24, .20, .16 if old else .06, .08])
    if old:
        hair = ch(["short", "bob", "bun", "curly"], [.4, .3, .1, .2]) if fem else ch(["short", "crop", "bald"], [.5, .2, .3])
    v = dict(seed=seed, shape=b, season=season, kind=str(kind), height=float(H), fem=f, weight=float(np.clip(r.normal(.45 if old else .28, .42), -.3, 1.5))*(.3 if child else 1),
             shoulder=1.04-.10*f+.025*float(np.clip(r.normal(), -1.5, 1.5)), outer=outer, top=top, bottom=bottom, hat=hat, hair=hair,
             bag="backpack" if hike else ch(["none", "cross", "tote", "backpack"], [.50, .19, .16 if fem else .06, .17]), scarf=bool(season == "winter" and r.random() < .55 or season != "summer" and r.random() < .10),
             fit=float(ch(["0.1", "0.45", "1"], [.34, .46, .20])), front=ch(["closed", "vee", "open"], [.40, .28, .32]), face=[float(x) for x in np.clip(r.normal(0, 1, 6), -1.6, 1.6)],
             beard=0 if f > .5 or child else int(r.choice([0, 1, 2], p=[.55, .27, .18])), glasses=(int(r.random() < .45)*2 if season == "summer" else int(r.random() < (.45 if old else .2))) if not child else 0,
             umbrella=bool(umbrella), clear_umbrella=bool(umbrella and c.random() < .22), hold=1.0 if c.random() < .8 else -1.0)
    v.update(force)
    if v["outer"] == "blazer" and v["front"] == "closed":
        v["front"] = "vee"
    if v["outer"] in ("puffer", "raincoat") and v["front"] == "vee" or v["hat"] == "hood":
        v["front"] = "closed"
    if v["hat"] == "hood" and v["outer"] == "none":
        v["hat"] = "none"
    outer = v["outer"]
    v["bulk"] = {"puffer": 1., "coat": .4, "longcoat": .4, "jacket": .3, "raincoat": .4}.get(outer, 0.); v["sleeves"] = "short" if season == "summer" and outer == "none" else "long"
    pick = lambda g: lin(str(c.choice([x for x, _ in g], p=np.array([q for _, q in g])/sum(q for _, q in g))))
    jeans = v["bottom"] != "skirt" and not hike and c.random() < .45
    dress = v["bottom"] == "skirt" and season == "summer" and b % 4 == 1
    col = dict(skin=SKIN[c.integers(len(SKIN))], hair=HAIR[c.choice([6, 7])] if old else HAIR[c.integers(6)], top=pick(SUMMER if season == "summer" else TOP), bottom=pick(DENIM if jeans else CHINO),
               outer=pick(SPORT if hike or child or (outer in ("puffer", "jacket", "raincoat") and c.random() < .22) else OUTER), shoe=pick(SHOE), accent=pick(ACCENT), bag=pick(SPORT if hike else BAG), umb=lin(str(c.choice(UMB))))
    if v["bottom"] == "skirt" and season == "summer":
        col["bottom"] = col["top"] if dress else pick(SUMMER)
    if v["bottom"] == "shorts":
        col["bottom"] = pick(CHINO[1:]+DENIM)
    if max(col["skin"]) < .32 and not old:                 # dark complexions keep dark hair
        col["hair"] = HAIR[seed % 2]
    for q in ("top", "bottom", "outer", "bag", "accent"):              # washed and worn, never pure
        g = float(np.dot(col[q], (.30, .55, .15))); col[q] = tuple(.70*x+.30*g for x in col[q])
    v["colours"] = col
    v["fabric"] = dict(Outer=FABRIC.get(outer, "Cotton"), Bottom="Denim" if jeans else "Cotton", Knit="Knit",
                       Top={"sweater": "Knit", "hoodie": "Cotton"}.get(v["top"], ["Cotton", "Cotton", "Cotton", "Stripe", "Check"][int(c.integers(5))] if v["top"] in ("shirt", "tee") else "Cotton"))
    v["sole"] = lin("CFCBC2") if max(col["shoe"]) > .25 or c.random() < .4 else lin("1C1A19")
    return v


def shape_key(v):
    return "_".join(str(v.get(k)) for k in ("kind", "season", "shape", "outer", "top", "bottom", "hat", "hair", "bag", "scarf", "front"))
