"""Second pass over a finished building (owner buildings2): wear, clutter and roof plant. No Blender import.

It uses its own random stream (b.var), so adding things here never moves a window or changes a style another scene relies on.
"""
import math

# style: chances per window of (split air conditioner, washing), cable runs per storey, roof plant pieces, pavement pool, default wear
R = dict
DRESS = {
    "amalfi": R(ac=.07, wash=.10, cable=.55, roof=0, kerb=["planter", "scooter", "tables", None, None], wear=.95, plants=.75),
    "amalfi_church": R(wear=.8, cable=.3), "deco_hotel": R(ac=.10, cable=.25, roof=4, wear=.75), "condo": R(wear=.55, roof=7),
    "canal_house": R(ac=.12, cable=.2, roof=1, kerb=["planter", "bins", None], wear=.6),
    "tenement": R(ac=.05, cable=.45, roof=5, kerb=["bags", "bins", "standpipe", "bags", None], wear=.65), "rowhouse": R(cable=.2, roof=3, kerb=[None, "bins", None], wear=.55),
    "prewar": R(cable=.12, roof=8, kerb=["standpipe", "planter", None], wear=.5), "deco_tower": R(roof=0, kerb=["standpipe"], wear=.5),
    "warehouse": R(cable=.5, roof=6, kerb=["bins", "bags"], wear=.85), "theatre": R(roof=6, kerb=["standpipe"], wear=.6),
    "glass_tower": R(wear=.4), "super_tower": R(wear=.3), "granite_block": R(cable=.2, roof=6, kerb=["standpipe", None], wear=.75), "press_building": R(cable=.2, roof=5, kerb=["bins", None], wear=.75),
    "gothic": R(cable=.2, roof=3, kerb=["standpipe", None], wear=.85), "gothic_tower": R(wear=.8), "courthouse": R(wear=.8), "station": R(wear=.8), "clock_tower": R(wear=.7),
    "chalet": R(cable=.15, kerb=["wood", "wood", "planter"], wear=1.0), "alpine_hotel": R(cable=.3, kerb=["planter", "tables", "wood"], wear=1.0),
    "rorbu": R(cable=.3, wear=.7), "farmhouse": R(cable=.3, wear=.8), "barn": R(wear=1.0), "shed": R(wear=1.0)}
SWING = [((3, 5), 5), ((4, 34), 2), ((58, 9), 2), ((6, 88), 1), ((172, 172), 2.2), ((172, 24), 1), ((12, 168), 1), ((40, 62), 1), ((140, 150), 1)]
KERB_BY_TRADE = {"grocer": ["crates"], "deli": ["crates", "board", None], "florist": ["flowers"], "cafe": ["tables", "board", "tables"], "eat": ["tables", "board", None],
                 "bakery": ["board", "tables", None], "wine": ["board", None], "books": ["board", None], "barber": ["board", None]}


def swing(b, kw):
    """Shutter angles for one window, a few common poses so that pieces still share meshes."""
    if b.style in ("chalet", "alpine_hotel"):
        return b.var.choice(((3, 5), (3, 5), (3, 5), (4, 20), (172, 172)))
    return b.var.choices([s for s, _ in SWING], [w for _, w in SWING])[0]


def dress(b):
    d, r = DRESS.get(b.style), b.var
    if not d or b.lod > 1 or b.p.get("clutter") is False:
        return
    near = b.lod == 0
    k = float(b.p["clutter"]) if b.p.get("clutter") is not None else 1.0

    def at(pos, yaw, dx, dz, out=0.0):
        c, s = math.cos(yaw), math.sin(yaw)
        return (pos[0] + dx * c + out * s, pos[1] + dx * s - out * c, pos[2] + dz)
    wins = [(q, dict(q[2])) for q in b.places if q[0] == "window"]
    balconies = [(q, dict(q[2])) for q in b.places if q[0] == "balcony"]
    rows = {}
    for q, kw in wins:
        _, _, _, pos, yaw, _ = q
        front = abs(yaw) < .1
        rows.setdefault((round(yaw, 2), round(pos[2], 1)), []).append((pos, yaw, kw))
        if pos[2] < 2.2:
            continue
        x = r.random()
        if x < d.get("ac", 0) * k * (.7 if front else 1.6):
            s = r.choice((-1, 1))
            half = kw["w"] / 2 + (.62 if kw.get("kind") != "shuttered" else kw["w"] / 2 + .58)
            b.place("split_ac", at(pos, yaw, s * half, r.choice((-.75, -.55, .1))), yaw, seed=r.randrange(4))
        elif x > 1 - d.get("wash", 0) * k * (.6 if front else 1.6):
            b.place("laundry", at(pos, yaw, 0, -.12), yaw, seed=r.randrange(9), w=r.choice((1.8, 2.4)))
    for (_, z), row in rows.items():                               # service cables follow a floor line
        if z > 2.2 and near and r.random() < d.get("cable", 0) * k and len(row) > 1:
            xs = [math.dist(row[0][0][:2], q[0][:2]) for q in row]
            far = max(range(len(row)), key=lambda i: xs[i])
            w = round(max(xs) * 2 + 2) / 2
            mid = tuple((row[0][0][i] + row[far][0][i]) / 2 for i in range(3))
            b.place("cables", (mid[0], mid[1], mid[2] + max(q[2]["h"] for q in row) + .34), row[0][1], w=w, seed=r.randrange(6), n=r.randrange(1, 5))
    if d.get("plants"):
        for q, kw in balconies:
            _, _, _, pos, yaw, _ = q
            for s in (-1, 1):
                if r.random() < d["plants"] * k:
                    b.place("pot_plant", at(pos, yaw, s * (kw["w"] / 2 - .24), 0, .55), r.uniform(0, 6), size=r.choice((.6, .8, 1.0)), seed=r.randrange(5))
            if r.random() < .12 * k:
                b.place("laundry", at(pos, yaw, 0, 1.02, kw["d"] - .30), yaw, seed=r.randrange(9), w=1.8)
        for q in [q for q in b.places if q[0] == "door" and abs(q[4]) < .1][:1]:
            for s in (-1, 1):
                if r.random() < .5 * k:
                    b.place("pot_plant", at(q[3], q[4], s * 1.05, 0, .30), r.uniform(0, 6), size=r.choice((1.0, 1.3)), seed=r.randrange(5))
            b.place("meter_box", at(q[3], q[4], r.choice((-1.5, 1.5)), 1.0), 0, seed=r.randrange(4))
        if r.random() < .6:
            b.place("downpipe", (r.choice((-1, 1)) * (b.width / 2 - .16), 0, 0), 0, h=round(b.p["floor_h"] * b.p["floors"], 1), mat=r.choice(("metal_painted", "metal_bronze")))
        for _ in range(r.randrange(0, 3)):
            if b.p.get("roof", "terrace") == "terrace":
                b.place("satellite_dish", (r.uniform(-.8, .8) * b.width / 2, r.uniform(.3, .9) * b.depth, b.p["floor_h"] * b.p["floors"] + .2), r.uniform(-.5, .5), lod=1)
    pool = d.get("kerb")
    if pool and near:
        busy = [(q[3][0], dict(q[2]).get("w", 1.2) / 2 + .5) for q in b.places if q[0] in ("door", "shopfront", "stoop", "garage_door", "street_awning", "pavement") and q[3][2] < 1.6 and abs(q[4]) < .1]
        for _ in range(3):
            kind, w = r.choice(pool), 1.6
            x = r.uniform(-1, 1) * max(0, b.width / 2 - 1.0)
            if kind and all(abs(x - u) > h + w / 2 for u, h in busy):
                b.place("pavement", (x, 0, 0), 0, kind=kind, seed=r.randrange(8), w=w)
                busy.append((x, w / 2 + .3))
    for x0, x1, y0, y1, z, used in b.roofs:
        for _ in range(int(d.get("roof", 0) * k)):
            name, rad = r.choice((("vent", .35), ("vent", .35), ("duct", 2.1), ("hvac", 1.4), ("ac_rack", 1.2), ("antenna", .5), ("satellite_dish", .5), ("roof_pipe", 1.6), ("roof_pipe", 1.6)))
            if x1 - x0 < 2 * rad + .8 or y1 - y0 < 2 * rad + .8:
                continue
            x, y = r.uniform(x0 + rad + .4, x1 - rad - .4), r.uniform(y0 + rad + .4, y1 - rad - .4)
            if all(math.hypot(x - u, y - v) > rad + q for u, v, q in used):
                used.append((x, y, rad))
                kw = R(h=round(r.uniform(.5, 1.6), 1), kind=r.choice(("cowl", "mushroom"))) if name == "vent" else R(kind="sector", h=3.5) if name == "antenna" and r.random() < .5 else {}
                b.place(name, (x, y, z), r.choice((0, math.pi / 2, math.pi, -math.pi / 2)), **kw)
