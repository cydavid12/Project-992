"""Who rents the shops of Miami: 56 invented tenants, their trades, hours and looks. Read by front_art.py (draws the signs) and fronts.py (builds the fronts).
Names, sub lines and texts are made up for this project; none is meant to be a real business."""
# trade: room (front_rooms.ROOMS), window displays, hours (open, close; past 24 = after midnight), menu or notice cards, chance of an awning, usual glass covering
TRADES = {
    "cafe": dict(rooms=["ventanita", "bakery"], shows=["w_plants", "w_cakes"], hours=(6.5, 21), cards=[0, 1, 9], awning=.75, cover="none"),
    "bistro": dict(rooms=["bistro", "diner"], shows=["w_plants", "none"], hours=(11, 24.5), cards=[2, 3, 4], awning=.7, cover="none"),
    "pizza": dict(rooms=["pizza"], shows=["none"], hours=(11, 27), cards=[5, 3], awning=.4, cover="none"),
    "bar": dict(rooms=["bistro"], shows=["w_bottles", "none"], hours=(16, 28.5), cards=[4, 17], awning=.4, cover="frost"),
    "bakery": dict(rooms=["bakery"], shows=["w_cakes"], hours=(6, 19), cards=[1, 0], awning=.7, cover="none"),
    "ice": dict(rooms=["icecream"], shows=["none", "w_fruit"], hours=(11, 24.5), cards=[6], awning=.65, cover="none"),
    "juice": dict(rooms=["icecream", "ventanita"], shows=["w_fruit"], hours=(8, 20), cards=[7, 6], awning=.5, cover="none"),
    "dress": dict(rooms=["boutique"], shows=["w_dresses", "w_men"], hours=(10, 21), cards=[12, 13], awning=.35, cover="none"),
    "men": dict(rooms=["boutique"], shows=["w_men", "w_shoes"], hours=(10, 20), cards=[12], awning=.3, cover="none"),
    "surf": dict(rooms=["surf"], shows=["w_surf", "w_souvenirs"], hours=(9, 21), cards=[14, 13], awning=.5, cover="none"),
    "gifts": dict(rooms=["surf"], shows=["w_souvenirs", "w_surf"], hours=(9, 23), cards=[13, 14, 22], awning=.6, cover="posters"),
    "shoes": dict(rooms=["sneaker"], shows=["w_shoes"], hours=(10, 21), cards=[12], awning=.2, cover="none"),
    "drugs": dict(rooms=["pharmacy"], shows=["none"], hours=(8, 22), cards=[15, 22], awning=.3, cover="posters"),
    "phones": dict(rooms=["electronics"], shows=["w_phones"], hours=(10, 20), cards=[25, 13], awning=.25, cover="posters"),
    "market": dict(rooms=["deli"], shows=["w_fruit", "w_bottles"], hours=(7, 26), cards=[22, 15, 27], awning=.6, cover="posters"),
    "liquor": dict(rooms=["deli"], shows=["w_bottles"], hours=(10, 25), cards=[22, 15], awning=.35, cover="posters"),
    "hair": dict(rooms=["salon"], shows=["none", "w_plants"], hours=(10, 19.5), cards=[26, 8], awning=.4, cover="frost"),
    "jewels": dict(rooms=["boutique"], shows=["w_jewels"], hours=(10, 18.5), cards=[8], awning=.35, cover="none"),
    "art": dict(rooms=["gallery"], shows=["none"], hours=(11, 20), cards=[16, 18], awning=.1, cover="none"),
    "books": dict(rooms=["bookshop"], shows=["w_books"], hours=(10, 21), cards=[18, 8], awning=.55, cover="none"),
    "wash": dict(rooms=["laundry"], shows=["none"], hours=(0, 24), cards=[24, 8], awning=.2, cover="none"),
    "office": dict(rooms=["gallery", "salon"], shows=["w_plants", "none"], hours=(9, 17.5), cards=[24, 8], awning=.2, cover="blinds"),
    "ink": dict(rooms=["salon"], shows=["none"], hours=(12, 25), cards=[19, 17], awning=.15, cover="frost"),
    "bikes": dict(rooms=["sneaker"], shows=["none"], hours=(9, 19), cards=[14], awning=.35, cover="none"),
    "empty": dict(rooms=["gallery"], shows=["none"], hours=(0, 0), cards=[20], awning=.1, cover="paper"),
}
# name, sub line, trade, font (front_art.FONTS), board, letters, small drawing
T = [
    ("Café Guarapo", "cafecito  ·  jugos  ·  pastelitos", "cafe", "lob", "f3ead6", "7a2b22", "cup"), ("LA NENA", "ventanita cubana", "cafe", "cond", "1f5a4c", "f6ecd2", "cup"), ("Marea", "coffee & bread", "cafe", "didone", "efe9de", "26343a", ""),
    ("EL COLADO", "abierto desde temprano", "cafe", "tall", "b8402f", "fbf3e0", "cup"), ("Cuatro Vientos", "cocina cubana", "bistro", "swash", "274a5c", "f4e6c4", ""), ("NONNA PIA", "pizza al taglio", "pizza", "cond", "f6f1e6", "a32a22", "slice"),
    ("Slice Theory", "by the slice until 3 am", "pizza", "black2", "20242a", "f0c04a", "slice"), ("SAL Y LIMA", "ceviche bar", "bistro", "geo", "dfeae4", "1e5f5b", "fish"), ("Lucky Tamarind", "thai kitchen", "bistro", "chalk", "f0b63c", "5a2320", ""),
    ("KAZE", "sushi  ·  sake", "bistro", "tall", "1b1c1f", "e9e3d6", "fish"), ("The Brass Pelican", "bar & grill", "bar", "didone", "24332f", "d9b36a", ""), ("Arepa Norte", "arepas & jugos", "bistro", "lob", "f7e2ae", "8a3a1e", ""),
    ("TIKI TOMAS", "tacos  ·  cold beer", "bar", "deco", "17595e", "f7d98a", "palm"), ("BOYA AZUL", "seafood market", "bistro", "geo", "f2f0ea", "23486b", "fish"), ("Panadería Alba", "pan caliente todo el día", "bakery", "script", "f8eedb", "8c4a22", "loaf"),
    ("DULCE NUBE", "cakes made to order", "bakery", "geo", "f0c9c6", "6d2b3d", "loaf"), ("Helados Coppa", "gelato artigianale", "ice", "script", "bfe0dc", "a63a55", "cone"), ("FRIO FRIO", "ice cream & shakes", "ice", "tall", "f4f2ec", "2a7f9c", "cone"),
    ("PULP", "cold pressed juice", "juice", "cond", "f2f4e8", "3f7a35", "leaf"), ("Batido Bar", "smoothies  ·  açaí", "juice", "lob", "e98a3c", "fff5e2", "leaf"), ("MARLOWE & FINCH", "", "dress", "geo", "f4f2ee", "24262a", ""),
    ("Sol y Hilo", "resort wear", "dress", "didone", "ece4d4", "9a5b3a", ""), ("VESTRA", "", "dress", "tall", "17181a", "efeae0", ""), ("Palma Rosa", "swimwear", "dress", "swash", "eab9b0", "7a2844", "palm"),
    ("NUDO", "linen", "men", "geo", "dcd8cc", "3a3d38", ""), ("HALCYON", "menswear", "men", "cond", "26303c", "e7e2d6", ""), ("Kit & Coral", "vintage", "dress", "lob", "f3d27a", "7b3322", ""),
    ("SANDBAR", "beachwear  ·  sunglasses  ·  gifts", "gifts", "black2", "f4c22e", "14456b", "palm"), ("WOW 3 FOR 10", "t-shirts  ·  towels  ·  hats", "gifts", "black2", "d5322c", "ffffff", ""), ("Souvenirs Ola", "regalos", "gifts", "lob", "1f86a0", "fdf6dc", "palm"),
    ("WAX & WANE", "surf  ·  skate  ·  repair", "surf", "tall", "ece7da", "20505a", "wave"), ("Tidewater Boards", "rentals & lessons", "surf", "chalk", "2a6f80", "f6f1df", "wave"), ("TREAD ROOM", "sneakers", "shoes", "cond", "101114", "f3f3f0", ""),
    ("Suela", "zapatos", "shoes", "didone", "e6ddcd", "5c3524", ""), ("FARMACIA BUENAVISTA", "recetas  ·  envíos", "drugs", "sans", "f7f8f6", "1f7a4a", "cross"), ("PALMWAY DRUGS", "prescriptions  ·  sundries", "drugs", "sans", "2458a0", "ffffff", "cross"),
    ("TODO CELULAR", "phone repair  ·  accessories", "phones", "black2", "1c3fa8", "ffe14a", ""), ("Fix-A-Screen", "while you wait", "phones", "sans", "f6f6f4", "d2452c", ""), ("CAMERA & LUGGAGE", "outlet prices", "phones", "cond", "f1d33c", "1b1b1d", ""),
    ("LIBERTAD MARKET", "beer  ·  wine  ·  cigars", "market", "black2", "ba2c2a", "fff6dc", ""), ("JIMENEZ GROCERY", "carnes  ·  frutas  ·  loto", "market", "sans", "2f7a46", "fdf8e8", ""), ("ALL NITE MINI MART", "ice  ·  atm  ·  sandwiches", "market", "sans", "f7f4ea", "c22f2c", ""),
    ("PALM LIQUORS", "", "liquor", "tall", "28303a", "ffd25e", "palm"), ("FILO", "barber shop", "hair", "deco", "f0ece2", "2a2d33", ""), ("Nails by Odalys", "manicure  ·  pedicure", "hair", "swash", "f2d5d6", "8c2f56", ""),
    ("AMAPOLA", "salón de belleza", "hair", "geo", "38233a", "f0c8b4", ""), ("ORO Y PLATA", "joyería", "jewels", "didone", "1f2b3a", "dcc07c", ""), ("ROYAL PAWN", "we buy gold  ·  watches", "jewels", "black2", "f5d23a", "9b1f22", ""),
    ("GALERIA NORTE", "", "art", "geo", "f6f6f4", "17181a", ""), ("salt print editions", "", "art", "sans", "d9dcd8", "2c2f30", ""), ("Left Page Books", "new & used", "books", "didone", "20443c", "f0e6cc", ""),
    ("COIN LAUNDRY", "lavandería  ·  wash & fold", "wash", "black2", "f4f8fa", "1b62a8", ""), ("BAYFRONT TITLE", "realty  ·  notary", "office", "sans", "eef0ef", "24425c", ""), ("SEGUROS Y TAXES", "insurance  ·  income tax", "office", "sans", "f7f3e4", "a3302a", ""),
    ("ANCHOR & ASH", "tattoo", "ink", "black", "17171a", "e8e2d4", ""), ("RUEDA", "bikes  ·  scooters  ·  rentals", "bikes", "cond", "2f9c8c", "fdf6e4", ""),
]
# streets that prefer some trades: share of tenants drawn from this list first
LIKES = {
    "Washington Avenue": ["pizza", "bar", "ink", "market", "hair", "gifts", "phones", "cafe", "liquor", "wash", "bistro", "jewels"], "Collins Avenue": ["dress", "men", "gifts", "surf", "shoes", "cafe", "bistro", "ice", "drugs", "market", "bikes"],
    "Lincoln Road": ["dress", "men", "shoes", "ice", "bistro", "books", "art", "cafe"], "Ocean Drive": ["bistro", "bar", "ice", "gifts", "cafe"], "5th Street": ["drugs", "market", "phones", "liquor", "cafe", "bikes", "wash", "gifts"], "Alton Road": ["wash", "hair", "drugs", "bakery", "bikes", "office", "bistro", "books"],
    "Biscayne Boulevard": ["office", "cafe", "phones", "bistro", "market", "drugs", "hair"], "Brickell Avenue": ["cafe", "bistro", "office", "juice", "drugs", "men"], "Northwest 2nd Avenue": ["art", "cafe", "ink", "bar", "dress", "bistro", "books", "ice"],
    "41st Street": ["bakery", "jewels", "drugs", "bistro", "office", "hair", "dress", "juice"], "Arthur Godfrey Road": ["bakery", "jewels", "drugs", "bistro", "office", "hair", "dress", "juice"],
}
BLADES = ["cup", "slice", "fish", "palm", "loaf", "cone", "leaf", "wave", "cross", "scissor", "book", "ring", "bottle", "bike", "star", "eye"]
BLADE_OF = dict(cafe=0, pizza=1, bistro=2, bar=12, bakery=4, ice=5, juice=6, dress=14, men=14, surf=7, gifts=3, shoes=14, drugs=8, phones=15, market=12, liquor=12, hair=9, jewels=11, art=15, books=10, wash=7, office=14, ink=15, bikes=13, empty=14)
