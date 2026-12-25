"""What stands on a cafe terrace, as rows of numbers instead of triangles. The front kit (facades/fx/street.py) calls parasol(), table(), chair() ... with the list of the house;
finish() then puts every chair to its table and turns the list into the rows Runtime/app/cafes/houses.gd reads:
  [kind, x, y, z, yaw, width scale, height scale, colour, second colour, extra]   metres from the house's own point, world axes, y up; colours 0xRRGGBB;
  extra: parasol = stripes (0 plain, 1 every other panel, 2 and more per panel), table = 1 under a roof."""
import math, random, zlib
CHAIRS = {"chair_bistro": ["#c8372d", "#2f6b4a", "#24406e", "#e9e2cf", "#e0a530", "#2b2b2b"], "chair_tub": ["#5a4634", "#d9d2c2", "#3b3a38", "#a48a68"], "chair_slat": ["#8a5c36", "#e9e6dc", "#2f6f7a", "#b5432f"]}
NAPKIN = ["#f7f5ee", "#7c2430", "#24406e", "#e0a530", "#2f8f88"]
SCANS = {"chair_wood", "ph_cafe_set", "board_aframe"}      # scanned things of the fronts that are drawn by the terraces now
TAKEN = {"parasol": 0.33, "box": 0.62, "stand": 0.5, "board": 0.5, "pot": 0.5, "heater": 0.5}      # how near a chair may come


def rgb(c):
    """Linear RGBA or '#rrggbb' -> 0xRRGGBB."""
    if isinstance(c, str): return int(c.lstrip("#"), 16)
    v = [min(max(x, 0.0), 1.0) for x in c[:3]]; v = [12.92 * x if x < 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055 for x in v]
    r, g, b = (int(round(x * 255)) for x in v); return r << 16 | g << 8 | b


class Terrace(list):
    """Things of one house in its own frame: dicts with kind, p, yaw and what else is known. `roofs`: rectangles (x0, x1, d0, d1) with something overhead."""
    def __init__(self): super().__init__(); self.roofs = []

    def put(self, kind, p, yaw=0.0, w=1.0, h=1.0, c1=0xFFFFFF, c2=0, x=0.0): self.append(dict(kind=kind, p=[float(v) for v in p], yaw=float(yaw), w=w, h=h, c1=c1, c2=c2, x=x))

    def parasol(self, c, r, h, col, n=8, stripes=0.0, second=None, yaw=0.0):
        k = r * math.cos(math.pi / 4) / 1.42 if n == 4 else r / 1.45
        self.put("parasol_sq" if n == 4 else "parasol_oct", c, yaw, k, max(h / 2.92, 0.84), rgb(col), rgb(second or "#f3f0e6"), (1.0 if stripes < 1.8 else 2.0) if stripes > 0.01 else 0.0)

    def table(self, c, cloth=None, yaw=0.0): self.put("table", c, yaw, c1=0 if cloth is None else rgb(cloth), x=0.0 if cloth is None else 1.0)
    def chair(self, c, yaw): self.put("chair", c, yaw)

    def planter(self, c, w, yaw, col, key):
        """A trough of any length as units of about a metre."""
        n = max(1, round(w / 1.02)); r = random.Random(zlib.crc32(repr(key).encode())); kind = r.choice(["box_hedge", "box_hedge", "box_croton"]); e = (math.cos(yaw), -math.sin(yaw))
        for i in range(n):
            s = ((i + 0.5) / n - 0.5) * w; self.put(kind, (c[0] + e[0] * s, c[1], c[2] + e[1] * s), yaw + (math.pi if r.random() < 0.5 else 0), w / n / 1.0, r.uniform(0.93, 1.05), rgb(col))

    def scan(self, name, p, yaw):
        if name == "chair_wood": self.chair(p, yaw)
        elif name == "board_aframe": self.put("board", p, yaw)
        else:      # table with two chairs
            self.table(p, None, yaw)
            for s in (-1, 1): self.chair((p[0] + math.sin(yaw) * 0.6 * s, p[1], p[2] + math.cos(yaw) * 0.6 * s), yaw + (math.pi if s > 0 else 0))


def shops(S, spec):
    """Collins Avenue: a few small tables along the glass of cafes and hotel bars, where the pavement keeps a clear walk of 1.8 m."""
    T = S.m.cafe
    if len(T) or spec.get("street") != "Collins Avenue": return
    r = random.Random(zlib.crc32((S.key + "tables").encode())); kerb = S.gap - spec.get("half_road", 6.5); yaw = S.flat.yaw(S.W / 2)
    if kerb < 3.0: return
    nb = max(1, round(S.W / spec.get("bay", 5.4))); bw = S.W / nb; deep = kerb > 5.2
    for j in range(nb):
        mid = (j + 0.5) * bw
        if r.random() > 0.42 or (spec.get("storeys", 1) > 2 and abs(mid - S.W / 2) < 5.0): continue      # a hotel's drive and door stay free
        cloth = "#f4f1ea" if r.random() < 0.3 else None; col = r.choice(["#2f6b3f", "#c9302a", "#f2efe6", "#24406e", "#e2b22c", "#2b2b2c"])
        for s in (-0.95, 0.95):
            p = S.flat.P(mid + s, 0.0, 0.75); T.table(p, cloth, yaw)
            for q in (-1, 1): T.chair(S.flat.P(mid + s + q * 0.6, 0.0, 0.75), yaw)
        if deep and r.random() < 0.7:
            c = S.flat.P(mid, 0.0, 2.45); T.parasol(c, 1.35 / math.cos(math.pi / 4), 2.85, col, 4, r.choice([0, 0, 1]), None, yaw)
            for s in (-0.75, 0.75):
                T.table(S.flat.P(mid + s, 0.0, 2.45), cloth, yaw)
                for q in (-1, 1): T.chair(S.flat.P(mid + s, 0.0, 2.45 + q * 0.6), yaw)
        if r.random() < 0.6: T.put("board", S.flat.P(mid + bw * 0.42, 0.0, 1.0), yaw + r.uniform(-0.4, 0.4))
        for s in (-1, 1):
            if r.random() < 0.6: T.put("pot_palm", S.flat.P(mid + s * bw * 0.46, 0.0, 0.42), r.uniform(0, 6), r.uniform(0.85, 1.05), r.uniform(0.85, 1.1), rgb(r.choice(["#b5653f", "#d9d4c6", "#3b3b3a", "#8a8f8c"])))


def finish(T, key, porch=None):
    """Chairs to their tables, one kind of chair and table per house, a heater for cold evenings. porch = (height of the roof or 0, depth, x0, x1)."""
    r = random.Random(zlib.crc32((key + "terrace").encode())); style = r.choice(sorted(CHAIRS)); seat = rgb(r.choice(CHAIRS[style])); bare = r.choice(["table_round", "table_wood"]); napkin = rgb(r.choice(NAPKIN)); out = []
    roofs = list(T.roofs) + ([(porch[2], porch[3], -0.5, porch[1] + 0.3)] if porch and porch[0] > 0 else [])
    tables = [t for t in T if t["kind"] == "table"]; chairs = [t for t in T if t["kind"] == "chair"]; rest = [t for t in T if t["kind"] not in ("table", "chair")]
    d = lambda a, b: math.hypot(a[0] - b[0], a[2] - b[2]); seats = []
    for t in tables:
        t["slots"] = {}
        for o in rest:      # clear of the pole
            if o["kind"].startswith("parasol") and abs(o["p"][1] - t["p"][1]) < 0.4 and d(o["p"], t["p"]) < 0.44:
                a = math.atan2(t["p"][2] - o["p"][2], t["p"][0] - o["p"][0]) if d(o["p"], t["p"]) > 0.02 else 0.0; t["p"][0] = o["p"][0] + math.cos(a) * 0.45; t["p"][2] = o["p"][2] + math.sin(a) * 0.45
    def clear(p, t, extra):
        for o in rest:
            if abs(o["p"][1] - p[1]) < 0.6 and d(o["p"], p) < TAKEN.get(o["kind"].split("_")[0], 0.4): return False
        return all(d(o["p"], p) > (0.72 if extra else 0.6) for o in tables if o is not t and abs(o["p"][1] - p[1]) < 0.3) and all(d(q["p"], p) > (0.6 if extra else 0.5) for q in seats if abs(q["p"][1] - p[1]) < 0.3)
    def seat_at(t, k, extra=False):
        if k in t["slots"]: return False
        a = t["yaw"] + k * math.pi / 2; q = 0.66 + r.uniform(-0.03, 0.09); p = [t["p"][0] + math.sin(a) * q, t["p"][1], t["p"][2] + math.cos(a) * q]
        if not clear(p, t, extra): return False
        t["slots"][k] = 1; seats.append(dict(kind=style, p=p, yaw=a + math.pi + r.uniform(-0.16, 0.16), w=1.0, h=1.0, c1=seat, c2=0, x=0.0)); return True
    for c in chairs:
        near = min(tables, key=lambda t: d(t["p"], c["p"]) + 5 * abs(t["p"][1] - c["p"][1]), default=None)
        if near is None or d(near["p"], c["p"]) > 1.3: continue      # a chair without a table is clutter
        a = math.atan2(c["p"][0] - near["p"][0], c["p"][2] - near["p"][2]) - near["yaw"]; k = round(a / (math.pi / 2)) % 4; seat_at(near, k) or seat_at(near, (k + 2) % 4)
    for t in tables:
        if t["p"][1] < 0.2 and r.random() < 0.4:      # some tables for three and four, only along the street
            for k in (1, 3): seat_at(t, k, True)
        if not t["slots"]: continue
        k = min(t["slots"]); inside = any(a <= t["p"][0] <= b and e <= t["p"][2] <= f for a, b, e, f in roofs)
        out.append(dict(kind="table_cloth" if t["x"] else bare, p=t["p"], yaw=t["yaw"] + k * math.pi / 2, w=1.0, h=1.0, c1=t["c1"] or 0xF3F0E8, c2=napkin, x=1.0 if inside else 0.0))
    out += seats + rest
    street = [t for t in tables if t["p"][1] < 0.2 and t["slots"]]
    for t in street[2::7]:      # one patio heater for about seven tables; shown on cold evenings only
        for a in (0.785, 2.36, 3.93, 5.5):
            p = [t["p"][0] + math.sin(a) * 0.95, t["p"][1], t["p"][2] + math.cos(a) * 0.95]
            if all(d(o["p"], p) > 0.5 for o in out if o["p"][1] < 0.3): out.append(dict(kind="heater", p=p, yaw=0.0, w=1.0, h=1.0, c1=0xFFFFFF, c2=0, x=0.0)); break
    return out


def rows(things, yaw=0.0):
    """House frame -> world axes."""
    c, s = math.cos(yaw), math.sin(yaw)
    return [[t["kind"], round(t["p"][0] * c + t["p"][2] * s, 3), round(t["p"][1], 3), round(-t["p"][0] * s + t["p"][2] * c, 3), round((t["yaw"] + yaw) % (2 * math.pi), 3), round(t["w"], 3), round(t["h"], 3), t["c1"], t["c2"], t["x"]] for t in things]


def simple(places, key):
    """Worldgen's own houses: one parasol with a table and four chairs at each (x, y, z, turn, colour); rows from the first place."""
    T = Terrace(); r = random.Random(zlib.crc32((key + "simple").encode()))
    if not places: return None
    o = places[0]
    for x, y, z, a, col in places:
        p = (x - o[0], y - o[1], z - o[2]); T.parasol(p, 1.42 / math.cos(math.pi / 4), 2.85, col, 4, 0.0, None, a)
        for s in (-1, 1):
            q = (p[0] + math.cos(a) * 0.72 * s, p[1], p[2] - math.sin(a) * 0.72 * s); T.table(q, "#f4f1ea" if r.random() < 0.4 else None, a)
            for k in (-1, 1): T.chair((q[0] + math.sin(a) * 0.6 * k, q[1], q[2] + math.cos(a) * 0.6 * k), a)
    return {"id": key, "at": [round(v, 3) for v in o[:3]], "items": rows(finish(T, key))}
