"""Collins Avenue families, not Art Deco: the mid-century resort hotel (a tall slab of ribbon windows or stacked balconies, a blank pylon with the name,
an angular canopy on thin legs, glass shops at street level, a sign on the roof) and the low shop row (glass fronts, sign bands, awnings, stepped parapets).
One dictionary of choices per building; sizes come from the map. The same two families serve any street of hotels and shops."""
import math
import numpy as np
from fx.mesh import lin, mixc
from fx.flank import flank
from fx.parts import Front, coping, roof, railing, rnd, dark, service, CHROME
from fx import street as st, neon as nn

SHOPS = ["SUNDRIES", "BEACH MARKET", "OPTICA", "SWIMWEAR", "CIGARS", "GELATO", "PHARMACY", "BIKES", "SURF SHOP", "LIQUOR", "SOUVENIRS", "TAQUERIA", "LAUNDRY", "BARBER", "BAKERY", "SHOES"]
SHOPCOL = ["#1f3f7a", "#a52a2a", "#1f6b4a", "#222222", "#c98a1a", "#5a2d6e", "#0f7f8f", "#b84a1a"]
ALU = lin("#bfc3c6")


def _sides(F, S, P, r, n, g, fh, par, top):
    """Plain side walls: rows of simple windows, pipes."""
    e = F.plan.edges; per = F.plan.per; S.fields = []
    for (ea_, eb_), sgn in ((e[1], 1), ((e[3][0] - per, e[3][1] - per), -1)):
        if sgn > 0 and P.get("side_front"): continue
        L = eb_ - ea_; fe = ea_ if sgn > 0 else eb_; tall = n >= 5 and L > 12; k = max(2, int((L - 4.0) / (5.4 if tall else 4.2))); ww = 1.25 if tall else 0.7
        for j in range(k):
            c = fe + sgn * (3.2 + j * (L - 5.4) / max(k - 1, 1))
            for i in range(1, n): h = g + fh * (i - 1); F.win(c - ww, c + ww, h + 0.95, h + 2.25, cols=2, bars=0, sill=not tall, ac=r.random() < 0.25, simple=j > 2 or tall and (j > 0 or i > 3))
            if tall and j % 2 == 0: S.fields.append((c - ww - 0.12, c + ww + 0.12)); F.cs += [c - ww - 0.12, c + ww + 0.12]
        if tall:      # floor slabs show as thin ledges round the side
            m = F.m; keep = m.lod
            for i in range(1, n): m.lod = (0, 2); m.slab(F.plan, "stucco", ea_ + 0.05, eb_ - 0.05, g + fh * i - 0.62, g + fh * i - 0.5, 0.0, 0.34, F.trim, "ft"); m.slab(F.plan, "stucco", ea_ + 0.05, eb_ - 0.05, g + fh * i - 0.62, g + fh * i - 0.5, 0.0, 0.34, dark(F.trim, 0.6), "b"); F.drips.append((ea_, eb_, g + fh * i - 0.62))
            m.lod = keep
        F.pipe(fe + sgn * 2.0, 0.0, par - 0.2); flank(F, S, P, fe, sgn, L, n, g, fh, top, par) if L > 9 and getattr(S, "free", (False, False))[0 if sgn > 0 else 1] else service(F, *sorted((fe + sgn * 2.4, fe + sgn * (L - 0.6))), g, (S.key, sgn))
    rear(F, S, r, n, g, fh)


def rear(F, S, r, n, g, fh):
    """The back of the house, only where no neighbour stands against it."""
    if not getattr(S, "free_back", False): return
    a, b = F.plan.edges[2]; b0 = (a + b) / 2; k = max(2, 2 * int(round((b - a - 1.2) / 8.0))); bw = (b - a - 1.2) / k
    for i in range(1, n):
        for j in range(k):
            c = a + 0.6 + (j + 0.5) * bw; c -= F.plan.per if c > b0 else 0.0; F.win(c - 0.8, c + 0.8, g + fh * (i - 1) + 0.95, g + fh * (i - 1) + 2.2, cols=2, bars=0, ac=r.random() < 0.3, simple=True)
    for u, v in ((a + 0.5, b0 - 0.1), (b0 + 0.1 - F.plan.per, b - 0.5 - F.plan.per)): service(F, u, v, g, (S.key, "rear"))


def _finish(F, S, m, plan, W, g, par, top, paint, body, trim, r):
    e = plan.edges; per = plan.per; sb = (e[2][0] + e[2][1]) / 2; m.lod = (0, 3)
    F.build(sb - per, sb, 0.0, par, paint, fine=(-6.0, W + 6.0), split=g); coping(m, plan, "stucco", sb - per, sb, par, trim)
    m.strip(plan, "stucco", (sb - per, top, -0.22), (sb, top, -0.22), (sb - per, par, -0.22), (sb, par, -0.22), dark(body, 0.9), (0, 0, -1)); roof(m, plan, top + 0.02, lin("#8f8b82"))
    m.lod = (0, 2)
    for i in range(3): m.box("metal", plan.P(W * (0.25 + 0.25 * i) + r.uniform(-1, 1), top + 0.6, -5 - r.uniform(0, 8)), (1.6, 1.2, 1.2), lin("#a9a79f"), r.uniform(0, 0.3))
    m.lod = (0, 3)


def mimo_slab(S, P):
    m, plan, W = S.m, S.plan, S.W; r = rnd(S.key, "mimo"); flat = S.flat
    n = P["storeys"]; g = P.get("ground", 4.4); fh = P.get("floor", 2.95); top = g + fh * (n - 1); par = top + 0.6
    body, trim, acc, acc2 = (lin(P[k]) for k in ("body", "trim", "accent", "accent2")); T = P.get("lights") or nn.lights(rnd(S.key, "lights")); neon = lin(T["sign"]); gas = T["storeys"] and lin(T["storeys"]); gas2 = T["crown"] and lin(T["crown"]); sid = 0.03 + 0.9 * rnd(S.key, "sign").random(); face = P.get("face", "ribbon")
    F = Front(m, plan, S.key, trim=trim, frame=ALU); pw = min(P.get("pylon", 3.4), W * 0.22); left = P.get("pylon_left", r.random() < 0.5)
    px0, px1 = (0.0, pw) if left else (W - pw, W); bx0, bx1 = (pw + 0.15, W - 0.4) if left else (0.4, W - pw - 0.15)
    nb = max(2, round((bx1 - bx0) / P.get("bay", 3.6))); bw = (bx1 - bx0) / nb
    for i in range(1, n):
        h = g + fh * (i - 1)
        for j in range(nb):
            c = bx0 + (j + 0.5) * bw
            if face == "balcony": F.win(c - bw / 2 + 0.22, c + bw / 2 - 0.22, h + 0.08, h + 2.25, cols=3, bars=0, sill=False, open_=False)
            else: F.win(c - bw / 2 + (0.3 if face == "ribbon" else 0.12), c + bw / 2 - (0.3 if face == "ribbon" else 0.12), h + 0.95, h + 2.3, cols=3, bars=0, ac=r.random() < 0.2, open_=False)
        if face == "balcony":       # stacked balconies: slab, coloured and plain panels in turn, rail, fins between rooms
            m.lod = (0, 3); m.slab(plan, "stucco", bx0, bx1, h - 0.16, h, 0.0, 1.4, trim, "ftbe"); F.drips.append((bx0, bx1, h - 0.16))
            for j in range(nb):
                c = bx0 + (j + 0.5) * bw; pc = acc if (i + j) % 2 else acc2
                m.lod = (0, 2); m.slab(plan, "metal", c - bw / 2 + 0.06, c + bw / 2 - 0.06, h + 0.1, h + 0.92, 1.32, 1.36, pc, "fk")
            if gas: st.tube(m, [plan.P(bx0, h - 0.08, 1.43), plan.P(bx1, h - 0.08, 1.43)], gas, sid + 0.04 + 0.001 * i, edge=True)
            railing(m, plan, bx0, bx1, h + 0.05, 1.34, ALU, 1.0, 1); m.lod = (0, 2)
            for j in range(0, nb + 1, 2): x = bx0 + j * bw; m.slab(plan, "stucco", x - 0.05, x + 0.05, h, h + fh - 0.16, 0.0, 1.4, trim, "fe")
        elif face == "grid":        # egg-crate of fins and ledges, half a metre deep
            F.eyebrow(bx0, bx1, h + 2.45, 0.55, 0.12, ends="e")
            for j in range(nb + 1): x = bx0 + j * bw; m.lod = (0, 3); m.slab(plan, "stucco", x - 0.06, x + 0.06, h, h + fh, 0.0, 0.55, trim, "fe")
        else: F.eyebrow(bx0, bx1, h + 2.42, 0.6, 0.1, ends="e")
        if gas and face != "balcony": st.tube(m, [plan.P(bx0, h + 2.48, 0.64), plan.P(bx1, h + 2.48, 0.64)], gas, sid + 0.04 + 0.001 * i, edge=True)
    if gas: S.edges = [*gas[:3], n - 1, *((g - 0.08, fh, 1.43) if face == "balcony" else (g + 2.48, fh, 0.64)), 0.0]
    side = None
    if P.get("side_front"):      # corner building: the wall on the side street is a front as well (ribbon windows under ledges, glass shops below)
        ea_, eb_ = plan.edges[1]; sa, sb_ = ea_ + 0.7, eb_ - 0.7; ns = max(2, round((sb_ - sa) / P.get("bay", 3.6))); sw_ = (sb_ - sa) / ns; side = (sa, sb_)
        for i in range(1, n):
            h = g + fh * (i - 1)
            for j in range(ns): c = sa + (j + 0.5) * sw_; F.win(c - sw_ / 2 + 0.3, c + sw_ / 2 - 0.3, h + 0.95, h + 2.3, cols=3, bars=0, ac=r.random() < 0.15, open_=False)
            F.eyebrow(sa, sb_, h + 2.42, 0.6, 0.1, ends="e")
        for j in range(ns): c = sa + (j + 0.5) * sw_; F.win(c - sw_ / 2 + 0.25, c + sw_ / 2 - 0.25, 0.4, g - 1.25, cols=3, bars=0, kind=0.5, sill=False, open_=False)
        F.band(sa, sb_, g - 1.1, 0.65, 0.06, dark(acc, 0.8)); F.cs += [sa, sb_]
    # the pylon: blank, coloured, taller than the roof, with the name down it and a row of round openings near the top
    ptop = par + P.get("pylon_over", 2.6); m.lod = (0, 3)
    m.slab(plan, "stucco", px0, px1, par - 0.02, ptop, -0.5, 0.0, acc, "ftek", drip=ptop); m.slab(plan, "stucco", px0 - 0.05, px1 + 0.05, ptop, ptop + 0.08, -0.55, 0.3, trim, "ftbek")
    m.slab(plan, "stucco", px0, px1, g, ptop, 0.0, 0.25, acc, "fte", drip=ptop); F.drips.append((px0, px1, ptop))
    nm = P["name"]; lh = min(0.8, (top - g - 2.0) / len(nm)); m.lod = (0, 2)
    st.lettering(m, S.signs, nm, plan.P((px0 + px1) / 2, (top + g) / 2 + 0.5, 0.27), plan.V(W / 2, (1, 0, 0)), np.array([0, 1.0, 0]), lh * len(nm) * 1.02 + 0.3, neon, vertical=True, font=P.get("font", "BebasNeue-Regular"), px=48, seed=sid + 0.02)
    if gas2:      # the pylon drawn in light, and the edge of the roof
        st.tube(m, [plan.P(px0 + 0.08, g + 0.3, 0.29), plan.P(px0 + 0.08, ptop - 0.1, 0.29), plan.P(px1 - 0.08, ptop - 0.1, 0.29), plan.P(px1 - 0.08, g + 0.3, 0.29)], gas2, sid + 0.05)
        if T["ribs"]: st.tube(m, [plan.P(bx0, par + 0.02, 0.1), plan.P(bx1, par + 0.02, 0.1)], gas2, sid + 0.06)
    m.lod = (0, 1)
    for q in range(3): F.rib(px0 + (px1 - px0) * (q + 1) / 4, par + 0.3, ptop - 0.2, 0.1, 0.3, trim)
    # ground floor: glass shops, sign band, the hotel door under an angular canopy on thin legs
    ent = nb // 2; cx = bx0 + (ent + 0.5) * bw
    for j in range(nb):
        c = bx0 + (j + 0.5) * bw
        if j == ent: F.door(c - 1.3, c + 1.3, 2.75, 2, base=0.0, col=CHROME, rev=0.3)
        else:
            F.win(c - bw / 2 + 0.12, c + bw / 2 - 0.12, 0.4, g - 1.25, cols=3, bars=0, kind=0.5, sill=False, open_=False)
            if r.random() < 0.7:
                m.lod = (0, 1); st.lettering(m, S.signs, r.choice(SHOPS), plan.P(c, g - 0.78, 0.075), plan.V(c, (1, 0, 0)), np.array([0, 1.0, 0]), 0.3, lin("#fff1d8"), neon=False, style=rnd(S.key, "shop sign", j).choice([None, st.ACRYLIC, st.HALO]), font="BebasNeue-Regular", px=40)
    F.band(bx0, bx1, g - 1.1, 0.65, 0.06, dark(acc, 0.8)); m.lod = (0, 3)
    co = min(4.4, max(2.5, S.gap - 6.5)); ch = g - 0.45
    m.deck(flat, "stucco", [(cx - 3.4, 0.0), (cx + 3.0, 0.0), (cx + 4.4, co), (cx - 2.2, co + 0.5)], ch, ch + 0.2, trim, "ts"); m.deck(flat, "stucco", [(cx - 3.4, 0.0), (cx + 3.0, 0.0), (cx + 4.4, co), (cx - 2.2, co + 0.5)], ch, ch + 0.2, dark(trim, 0.7), "b")
    m.lod = (0, 2)
    for x, d in ((cx + 3.6, co - 0.5), (cx - 1.8, co - 0.1)):       # legs lean outwards
        m.tube("metal", [flat.P(x - 0.35, 0.0, d - 0.2), flat.P(x, ch, d)], 0.045, ALU, 6); m.tube("metal", [flat.P(x + 0.35, 0.0, d - 0.2), flat.P(x, ch, d)], 0.045, ALU, 6)
    st.tube(m, [flat.P(cx + 4.4, ch + 0.1, co + 0.03), flat.P(cx - 2.2, ch + 0.1, co + 0.53)], neon, sid + 0.01)
    st.lettering(m, S.signs, nm, flat.P(cx + 1.1, ch + 0.62, co + 0.25), flat.V(cx, (0.99, 0, -0.14)), np.array([0, 1.0, 0]), 0.62, neon, font=P.get("script", "Yellowtail-Regular"), px=64, seed=sid)
    for q in range(4): c = flat.P(cx - 1.5 + q * 1.4, ch - 0.01, co * 0.5); m.lod = (0, 1); m.cyl("lamp", c - (0, 0.04, 0), c, 0.1, 0.12, lin("#fff0d0"), 8, (1, 0), uv2=(0.8, 0))
    st.shade(m, flat.P(cx + 0.4, 0.0, co * 0.5), 3.6, co * 0.55, 0.3, flat.yaw(cx), True)
    if P.get("cafe"):       # Ocean Drive: the hotel's cafe fills the pavement either side of the door, under rows of square umbrellas
        cf = P["cafe"]; kerb = S.gap - P.get("half_road", 6.5)
        for x0, x1 in ((bx0 + 0.6, cx - 4.6), (cx + 5.4, bx1 - 0.6)):
            if x1 - x0 > 3.4: st.cafe_rows(m, S, flat, x0, x1, 1.6, min(kerb - 1.1, 1.6 + cf.get("rows", 2) * 3.0), [lin(c) for c in cf["canvas"]], (S.key, x0), cloth=lin(cf.get("cloth", "#f4f1ea")))
        m.lod = (0, 3)
    def paint(s, h):
        if h < 0.38: return lin("#4a4a48")
        if h > g and any(a < s < b for a, b in getattr(S, "fields", ())): return acc2
        if px0 <= s <= px1 and h > g - 1.2: return acc
        if ((face == "ribbon" and bx0 <= s <= bx1) or (side and side[0] <= s <= side[1])) and h > g:
            if (h - g) % fh < 0.95: return acc2
        return body
    F.cs += [px0, px1, bx0, bx1]; F.ch += [0.38, g - 1.2, g] + [g + fh * i + 0.95 for i in range(n - 1)] + [g + fh * i for i in range(1, n - 1)]
    _sides(F, S, P, r, n, g, fh, par, top); _finish(F, S, m, plan, W, g, par, top, paint, body, trim, r)
    m.box("stucco", plan.P(W * 0.5, top + 1.7, -7.0), (min(W * 0.4, 9.0), 3.4, 5.0), body, 0.0)
    if P.get("roof_sign", True):     # the name on the roof, on a frame
        m.lod = (0, 2); hgt = min(1.6, W * 0.55 / max(len(nm), 1) / 0.6)
        st.lettering(m, S.signs, nm, plan.P((bx0 + bx1) / 2, par + 0.5 + hgt / 2, -0.4), plan.V(W / 2, (1, 0, 0)), np.array([0, 1.0, 0]), hgt, neon, font=P.get("font", "BebasNeue-Regular"), px=64, spacing=6, seed=sid + 0.03, style=P.get("roof_style"))
        m.lod = (0, 1)
        for q in range(5): x = bx0 + (bx1 - bx0) * (0.2 + 0.15 * q); m.tube("metal", [plan.P(x, par, -0.45), plan.P(x, par + 0.5 + hgt, -0.45)], 0.03, lin("#555555"), 4); m.tube("metal", [plan.P(x, par, -1.6), plan.P(x, par + 0.4 + hgt, -0.47)], 0.025, lin("#555555"), 4)
    # street: palms and planters in front, the light of the shops on the pavement
    kerb = max(2.0, S.gap - P.get("half_road", 6.5)); m.lod = (0, 3)
    for j in range(max(1, round(W / 11.0))):
        x = W * (j + 0.5) / max(1, round(W / 11.0)) + r.uniform(-1.5, 1.5)
        if abs(x - cx) < 4.5: x = cx + 5.0 * (1 if x > cx else -1)
        if 0.8 < x < W - 0.8: S.obj("palm_coconut_tall" if r.random() < 0.5 else "palm_date", flat.P(x, 0.0, kerb - 0.7), r.uniform(0, 6.28), r.uniform(0.6, 0.95))
    for sg in (-1, 1): st.planter(m, flat.P(cx + sg * 2.0 - 0.2, 0.0, 0.5), 1.2, 0.45, 0.55, lin("#d9d4c6"), 0.6, flat.yaw(cx), (S.key, sg))
    fl = lin(T["flood"] if T["mode"] in ("both", "wash") else "#fff0d8"); S.flood = [fl[0], fl[1], fl[2], max(T["power"] * 0.8, 0.12)]; S.flood_geo = [g + 0.2, bw, 5.0, 0.0]; S.cover = [ch, co, cx - 3.2, cx + 3.6]
    S.panels = [[0.6, W - 0.6, 0.4, g - 1.0, 0.0, *[v * 4.0 for v in lin("#ffdcae")[:3]]]]      # nits: the glass ground floor as the pavement sees it


def shop_row(S, P):
    m, plan, W = S.m, S.plan, S.W; r = rnd(S.key, "shops"); flat = S.flat
    n = min(P["storeys"], 2); g = P.get("ground", 4.2); fh = 3.2; top = g + fh * (n - 1); par = top + 0.8
    body, trim = lin(P["body"]), lin(P["trim"]); F = Front(m, plan, S.key, trim=trim, frame=ALU)
    nb = max(1, round(W / P.get("bay", 5.4))); bw = W / nb; cols = [lin(r.choice(SHOPCOL)) for _ in range(nb)]; kerb = max(2.0, S.gap - P.get("half_road", 6.5))
    for j in range(nb):
        x0, x1 = j * bw + 0.3, (j + 1) * bw - 0.3; dl = r.random() < 0.5; da, db = (x0, x0 + 1.05) if dl else (x1 - 1.05, x1); wa, wb = (x0 + 1.25, x1) if dl else (x0, x1 - 1.25)
        F.win(wa, wb, 0.5, g - 1.25, cols=max(2, round((wb - wa) / 1.3)), bars=0, kind=0.5, sill=False, open_=False); F.door(da, db, 2.5, 1, base=0.04, col=ALU, rev=0.2)
        nm = r.choice(SHOPS); m.lod = (0, 1); r3 = rnd(S.key, "shop sign", j); sk = r3.choice([None, st.ACRYLIC, st.ACRYLIC, st.HALO, st.TUBE]); sc = "#f6f4ec" if sk is None else r3.choice(["#fff1d8", "#fff1d8", "#ff4a3c", "#4fb8ff", "#ffc23a", "#58e08a", "#ff6fb8"])
        st.lettering(m, S.signs, nm, plan.P((x0 + x1) / 2, g - 0.72, 0.075), plan.V(W / 2, (1, 0, 0)), np.array([0, 1.0, 0]), min(0.42, (x1 - x0) * 0.8 / max(len(nm), 1) / 0.45), lin(sc), neon=False, style=sk, font=r.choice(["BebasNeue-Regular", "Oswald", "Limelight-Regular"]), px=48)
        if r.random() < 0.55:
            m.lod = (0, 3); st.awning(m, plan, x0 - 0.1, x1 + 0.1, g - 1.18, min(1.4, kerb - 0.8), 0.6, lin(r.choice(SHOPCOL)), (S.key, j), r.choice([0.0, 0.0, 1.5]), frame=True)
            st.shade(m, flat.P((x0 + x1) / 2, 0.0, 0.7), (x1 - x0) / 2, 0.9, 0.25, flat.yaw(W / 2), True)
        else:           # lamps over the sign
            for q in range(max(2, int((x1 - x0) / 1.6))):
                c = plan.P(x0 + (x1 - x0) * (q + 0.5) / max(2, int((x1 - x0) / 1.6)), g - 0.2, 0.3); m.lod = (0, 0); m.tube("metal", [plan.P(x0 + (x1 - x0) * (q + 0.5) / max(2, int((x1 - x0) / 1.6)), g - 0.15, 0.0), c], 0.012, lin("#333333"), 4)
                m.lod = (0, 1); m.cyl("lamp", c - (0, 0.07, 0), c, 0.06, 0.03, lin("#fff0d0"), 6, (1, 0), uv2=(0.7, 0))
        m.lod = (0, 2); q4 = [plan.P(x0, g - 1.1, 0.07), plan.P(x1, g - 1.1, 0.07), plan.P(x1, g - 0.3, 0.07), plan.P(x0, g - 0.3, 0.07)]; m.quad("glow", q4, lin("#ffe6c0"), ((-1, -1), (1, -1), (1, 1), (-1, 1)), uv2=(0.5, 1))
        if n == 2:
            for q in range(2): c = x0 + (x1 - x0) * (q + 0.5) / 2; F.win(c - 0.75, c + 0.75, g + 0.95, g + 2.3, cols=2, bars=1, ac=r.random() < 0.4)
        if r.random() < 0.3: S.obj("board_aframe", flat.P((x0 + x1) / 2 + r.uniform(-1, 1), 0.0, 1.3), r.uniform(-0.5, 0.5))
        step = r.choice([0.0, 0.0, 0.35, 0.6]); m.lod = (0, 3)        # each shop its own piece of parapet
        if step: m.slab(plan, "stucco", j * bw + 0.05, (j + 1) * bw - 0.05, par - 0.02, par + step, -0.25, 0.0, body, "ftek", drip=par + step); F.drips.append((j * bw, (j + 1) * bw, par + step))
        if r.random() < 0.5: F.pipe((j + 1) * bw - 0.12, 0.0, par - 0.1)
    def paint(s, h):
        if h < 0.4: return lin("#55524c")
        if 0 <= s <= W and g - 1.15 < h < g - 0.3: return cols[min(int(s / bw), nb - 1)]
        return body
    F.cs += [j * bw for j in range(1, nb)]; F.ch += [0.4, g - 1.15, g - 0.3, g]
    _sides(F, S, P, r, n, g, fh, par, top); _finish(F, S, m, plan, W, g, par, top, paint, body, trim, r)
    if r.random() < 0.6: S.obj("bin_metal_can", flat.P(r.uniform(1, W - 1), 0.0, kerb - 0.5), r.uniform(0, 6))
    S.flood = [1.0, 0.85, 0.65, 0.02]; S.flood_geo = [g, bw, 3.0, 0.0]
    S.panels = [[0.3, W - 0.3, 0.5, g - 1.0, 0.0, *[v * 5.0 for v in lin("#ffdcae")[:3]]]]
