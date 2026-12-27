"""The Ocean Drive hotel as a kit: three-part front, rounded corners with ribbon windows, eyebrows, racing stripes, a centre bay with ribs and a fin
or blade that carries the name, balconies with ship's rails, a porch or open terrace with terrazzo steps, and the cafe in front of it.
Every building is one dictionary of choices (places/<slug>.py); sizes come from the map."""
import math
import numpy as np
from fx.mesh import lin, mixc
from fx.flank import flank
from fx.parts import Front, coping, roof, railing, rnd, dark, CHROME
from fx import street as st, neon as nn


def deco_hotel(S, P):
    m, plan, W = S.m, S.plan, S.W; r = rnd(S.key, "hotel")
    n = P["storeys"]; g = P.get("ground", 3.8); parh = P.get("parapet", 0.9); fh = P.get("floor") or max(2.75, min(3.3, (S.H - parh - g) / max(n - 1, 1)))
    top = g + fh * (n - 1); par = top + parh
    body, trim, acc, acc2 = (lin(P[k]) for k in ("body", "trim", "accent", "accent2")); frame = lin(P.get("frame", "#e6e4dc")); plinth = lin(P.get("plinth", "#8d9a94"))
    centre = P.get("centre", "fin"); cx = W / 2; cw = P.get("centre_w", 6.0 if centre != "plain" else 3.0); rad = P.get("corners", [0, 0]); pf = P.get("porch_floor", 0.55); dep = P.get("porch_depth", 3.0)
    F = Front(m, plan, S.key, trim=trim, frame=frame); e = plan.edges; per = plan.per
    a0, a1 = plan.arcs[0] or (0.0, 0.0); b0, b1 = plan.arcs[1] or (W, W)
    med = P.get("style") == "med"      # Mediterranean revival: no eyebrows or stripes, arched heads, tile eaves, arcade
    sill, wh = P.get("sill", 0.85), P.get("win_h", 1.35); eb = 0 if med else P.get("eyebrow", 0.75); balc = P.get("balcony", False)
    tile = lin("#a8532f")
    vcols = P.get("centre_cols", 3 if centre != "plain" else 1); vw = P.get("centre_win", 0.85 if centre != "plain" else 1.5); vx = [cx + (i - (vcols - 1) / 2) * (cw - 1.0) / vcols for i in range(vcols)]
    T = P.get("lights") or nn.lights(rnd(S.key, "lights")); neon = lin(T["sign"]); gas = T["storeys"] and lin(T["storeys"]); gas2 = T["crown"] and lin(T["crown"]); sid = 0.03 + 0.9 * rnd(S.key, "sign").random(); roofed = P.get("porch", "porch") == "porch"; roof_h = g - 0.12

    # ---- upper floors
    for i in range(1, n):
        h = g + fh * (i - 1); lo, hi = h + sill, h + sill + wh
        for side in (-1, 1):
            R = rad[0] if side < 0 else rad[1]
            if R > 0:      # ribbon window round the corner
                ca, cb = (a0 - 1.0, a1 + 1.5) if side < 0 else (b0 - 1.5, b1 + 1.0); F.win(ca, cb, lo, hi, cols=max(3, round((cb - ca) / 0.75)), bars=P.get("bars", 2), open_=False)
                x0, x1 = (a1 + 1.5 + 0.55, cx - cw / 2 - 0.45) if side < 0 else (cx + cw / 2 + 0.45, b0 - 1.5 - 0.55)
            else: x0, x1 = (0.75, cx - cw / 2 - 0.45) if side < 0 else (cx + cw / 2 + 0.45, W - 0.75)
            k = P.get("bay_windows") or max(1, round((x1 - x0) / 3.0)); ww = min(P.get("win_w", 1.7), (x1 - x0) / k - 0.5); bl = balc and (i % 2 == 1 or balc == "all")
            for j in range(k):
                c = x0 + (x1 - x0) * (j + 0.5) / k
                if bl: F.win(c - ww / 2, c + ww / 2, h + 0.06, h + 2.12, cols=2, bars=3, sill=False)
                else:
                    F.win(c - ww / 2, c + ww / 2, lo, hi, cols=2 if ww < 2 else 3, bars=P.get("bars", 2), ac=r.random() < P.get("ac", 0.3))
                    if med:      # blind arch over the window, sill on brackets
                        m.lod = (0, 2); m.prism(plan, "stucco", [(c - ww / 2 - 0.08, hi + 0.04)] + [(c + (ww / 2 + 0.08) * math.cos(u), hi + 0.04 + (ww / 2 + 0.08) * 0.62 * math.sin(u)) for u in np.linspace(math.pi, 0, 11)][1:-1] + [(c + ww / 2 + 0.08, hi + 0.04)], 0.0, 0.05, acc2); m.lod = (0, 3)
            if bl:         # balcony: slab, solid front with stripes, ship's rail
                if gas: st.tube(m, [plan.P(x0 - 0.2, h - 0.07, 1.18), plan.P(x1 + 0.2, h - 0.07, 1.18)], gas, sid + 0.001 * i, edge=True)
                m.lod = (0, 3); m.slab(plan, "stucco", x0 - 0.2, x1 + 0.2, h - 0.14, h, 0.0, 1.15, trim, "ftbe"); F.drips.append((x0 - 0.2, x1 + 0.2, h - 0.14))
                m.slab(plan, "stucco", x0 - 0.2, x1 + 0.2, h, h + 0.5, 1.03, 1.15, body, "ftek")
                for ee in (x0 - 0.2, x1 + 0.08): m.slab(plan, "stucco", ee, ee + 0.12, h, h + 0.5, 0.0, 1.05, body, "ftek")
                m.lod = (0, 1)
                for q in range(2): m.slab(plan, "stucco", x0 - 0.2, x1 + 0.2, h + 0.14 + q * 0.16, h + 0.2 + q * 0.16, 1.15, 1.17, acc, "ftb")
                railing(m, plan, x0 - 0.15, x1 + 0.15, h + 0.5, 1.09, lin("#dcdad2"), 0.5, 2)
                if r.random() < 0.6 and x1 - x0 > 1.0:      # a beach towel over the rail
                    ts = r.uniform(x0, x1 - 0.6); tc = lin(r.choice(["#e9483c", "#2a7fc9", "#f2c230", "#f4f1ea", "#2fa58c", "#f08ab0"]))
                    Pg = np.array([[plan.P(ts + u * 0.55, hh, dd) for u in (0, 0.5, 1)] for hh, dd in ((h + 0.72, 1.06), (h + 1.03, 1.09), (h + 0.5 + r.uniform(0, 0.15), 1.125))])
                    m.lod = (0, 1); m.grid("cloth", Pg, tc, uv2=(r.choice([0.0, 5.0]), 0.8))
                m.lod = (0, 3)
            ea, ebb = (a0 - 1.5 if R else 0.0, cx - cw / 2 - 0.12) if side < 0 else (cx + cw / 2 + 0.12, b1 + 1.5 if R else W)
            if eb and not bl:
                F.eyebrow(ea, ebb, hi + 0.14, eb, P.get("eyebrow_th", 0.09), ends="e", stepped=P.get("eyebrow_stepped", False))
                if gas: st.tube(m, [plan.P(s, hi + 0.14 + 0.045, eb + 0.03) for s in plan.breaks(ea, ebb)], gas, sid + 0.001 * i, edge=True)      # a neon tube along the edge of every eyebrow
            elif eb: F.eyebrow(x0 - 0.2, x1 + 0.2, h + 2.26, eb * 0.8, ends="e")
            if P.get("stripes", True) and not med:    # three racing stripes at each end, running round the corner
                sa, sb = (a0 - 1.5 if R else 0.0, a1 + 3.4) if side < 0 else (b0 - 3.4, b1 + 1.5 if R else W)
                if bl: sa, sb = (sa, min(sb, x0 - 0.3)) if side < 0 else (max(sa, x1 + 0.3), sb)
                if sb - sa > 0.4:
                    for q in range(3): F.band(sa, sb, h + 0.2 + q * 0.17, 0.07, 0.03, acc)
        for x in vx: F.win(x - vw / 2, x + vw / 2, lo - 0.25, hi + 0.2, cols=1 if vw < 1.2 else 2, bars=3, sill=False)
    # ---- centre bay: ribs from the porch roof to above the parapet, stepped crown, fin or blade with the name
    crown = P.get("crown", 2.4 if centre != "plain" else 0.7); ribs = [cx - cw / 2, cx + cw / 2] + [(vx[i] + vx[i + 1]) / 2 for i in range(vcols - 1)]
    if centre != "plain":
        for x in ribs: F.rib(x, g - 0.1, par + crown * (0.45 if abs(x - cx) > cw / 4 else 0.8), 0.22, 0.1, trim)
    steps = ((1.0, 0.45), (0.68, 0.75), (0.36, 1.0)) if centre != "plain" else ((1.0, 1.0),)
    for wf, hf in steps:
        m.slab(plan, "stucco", cx - cw / 2 * wf, cx + cw / 2 * wf, par - 0.02, par + crown * hf, -0.32, 0.0, body, "ftek", drip=par + crown * hf)
        m.slab(plan, "stucco", cx - cw / 2 * wf - 0.04, cx + cw / 2 * wf + 0.04, par + crown * hf, par + crown * hf + 0.07, -0.36, 0.05, trim, "ftbek")
        F.drips.append((cx - cw / 2 * wf, cx + cw / 2 * wf, par + crown * hf))
    if centre != "plain" and crown > 1.4:      # relief on the crown: three chevrons either side of the middle
        wv = cw * 0.36 / 2 - 0.12; m.lod = (0, 1)
        for k in range(3):
            y0 = par + crown * 0.78 - 0.5 + k * 0.2 - crown * 0.3
            m.prism(plan, "stucco", [(cx - wv, y0), (cx, y0 + 0.3), (cx + wv, y0), (cx + wv, y0 + 0.09), (cx, y0 + 0.39), (cx - wv, y0 + 0.09)], 0.0, 0.045, acc)
        m.lod = (0, 3)
    m.lod = (0, 2)
    if gas2:         # the outline against the sky: parapet and crown; and the two ribs beside the middle bay
        for sa, sb in ((a0 - 1.5 if rad[0] else 0.1, cx - cw / 2 - 0.1), (cx + cw / 2 + 0.1, b1 + 1.5 if rad[1] else W - 0.1)):
            if sb - sa > 0.6: st.tube(m, [plan.P(s, par + (0.36 if med else 0.0), 0.12 if not med else 0.0) for s in plan.breaks(sa, sb)], gas2, sid + 0.012)
        st.tube(m, nn.crown_line(plan, cx, cw, par, crown, steps), gas2, sid + 0.013, light=False)
        if T["ribs"] and centre != "plain":
            for x in (cx - cw / 2, cx + cw / 2): st.tube(m, [plan.P(x, g + 0.35, 0.14), plan.P(x, par - 0.1, 0.14)], gas2, sid + 0.014)
        if T["porch"] and roofed: q0, q1 = max(rad[0] * 0.6, 0.4), W - max(rad[1] * 0.6, 0.4); st.tube(m, [S.flat.P(q0, roof_h - 0.14, dep + 0.34), S.flat.P(q1, roof_h - 0.14, dep + 0.34)], gas or gas2, sid + 0.015)
    m.lod = (0, 3)
    if centre in ("fin", "blade"):
        blade = centre == "blade"; fin_out = P.get("fin_out", 1.0 if not blade else 1.15); fin_w = 0.34 if not blade else 0.16
        fin_top = par + crown + P.get("fin_over", 1.6) if not blade else par - 0.3; fin_lo = g + (0.35 if not blade else 0.9); fc = lin(P["fin"]) if "fin" in P else acc
        for k, (ho, do) in enumerate(((0.0, 0.0), (0.5, 0.22), (1.0, 0.45)) if not blade else ((0.0, 0.0),)):      # the fin steps back towards its top
            m.slab(plan, "stucco" if not blade else "metal", cx - fin_w / 2, cx + fin_w / 2, fin_lo, fin_top - ho, -0.3 if not blade else 0.25, fin_out - do, fc, "ftbe", drip=fin_top - ho)
        if blade:
            for hh in (fin_lo + 0.3, fin_top - 0.3): m.slab(plan, "metal", cx - 0.03, cx + 0.03, hh, hh + 0.05, 0.0, 0.3, lin("#55554f"), "ftbe")
        nm = P["name"]; span = fin_top - fin_lo - (1.6 if not blade else 0.4); lh = min(0.62, span / len(nm) / 1.02); cc = fin_lo + (0.5 if not blade else 0.2) + span / 2
        for sg in (-1, 1):
            c = plan.P(cx + sg * (fin_w / 2 + 0.01), cc, (fin_out + (0.25 if blade else -0.3)) / 2); m.lod = (0, 2)
            st.lettering(m, S.signs, nm, c, plan.V(cx, (0, 0, -sg)), np.array([0, 1.0, 0]), lh * 1.02 * len(nm) + 0.3, neon, vertical=True, font=P.get("font", "Limelight-Regular"), px=48, seed=sid + 0.01)
        m.lod = (0, 1)
        for sg in (-1, 1):       # neon tubes up the edges
            st.tube(m, [plan.P(cx + sg * fin_w * 0.3, fin_lo + 0.1, fin_out + 0.02), plan.P(cx + sg * fin_w * 0.3, fin_top - (0.1 if blade else 1.05), fin_out + 0.02)], neon, sid + 0.02)
        m.lod = (0, 3)
    # ---- ground floor behind the porch
    dh = pf + 2.55; F.door(cx - 1.15, cx + 1.15, dh, 2, base=pf, transom=0.42, col=lin(P.get("door", "#b9a06a")))
    bays = []
    for side in (-1, 1):
        R = rad[0] if side < 0 else rad[1]
        x0, x1 = (max(R, 0.6) + 0.4, cx - 1.9) if side < 0 else (cx + 1.9, W - max(R, 0.6) - 0.4); k = max(1, round((x1 - x0) / 4.2))
        for j in range(k):
            c = x0 + (x1 - x0) * (j + 0.5) / k; hw = (x1 - x0) / k / 2 - 0.35; bays.append(c); F.win(c - hw, c + hw, pf + 0.5, pf + 2.55, cols=max(2, round(hw * 2 / 0.95)), bars=0, kind=0.5, sill=True, open_=False)
    for x in (cx - 1.36, cx + 1.36): F.rib(x, pf, pf + 2.95, 0.24, 0.09, acc)      # stepped door surround
    F.band(cx - 1.5, cx + 1.5, pf + 2.95, 0.18, 0.11, acc); F.band(cx - 1.25, cx + 1.25, pf + 3.13, 0.1, 0.07, trim)
    for x in (cx - 1.75, cx + 1.75):      # sconces beside the door
        c = plan.P(x, pf + 2.0, 0.06); m.lod = (0, 1); m.box("metal", c, (0.12, 0.34, 0.08), CHROME, plan.yaw(x)); m.box("lamp", c + plan.V(x, (0, 0, 0.05)), (0.09, 0.28, 0.05), lin("#ffd9a8"), plan.yaw(x), uv2=(0.7, 0))
        m.lod = (0, 2); q = [plan.P(x - 1.2, pf + 0.6, 0.02), plan.P(x + 1.2, pf + 0.6, 0.02), plan.P(x + 1.2, pf + 3.2, 0.02), plan.P(x - 1.2, pf + 3.2, 0.02)]; m.quad("glow", q, lin("#ffd9a8"), ((-1, -1), (1, -1), (1, 1), (-1, 1)), uv2=(0.9, 0))
    m.lod = (0, 3)
    # ---- side walls: plain rooms, bathroom portholes near the front, pipes and cables
    for (ea_, eb_), sgn in ((e[1], 1), ((e[3][0] - per, e[3][1] - per), -1)):
        L = eb_ - ea_; front_end = ea_ if sgn > 0 else eb_; k = max(2, int((L - 4.0) / 3.7))
        for i in range(1, n):
            h = g + fh * (i - 1)
            F.port(front_end + sgn * 2.6, h + 1.55, 0.3, kind=1.0)
            for j in range(k):
                c = front_end + sgn * (4.6 + j * (L - 6.0) / max(k - 1, 1)); F.win(c - 0.6, c + 0.6, h + sill + 0.05, h + sill + wh - 0.05, cols=2, bars=1, ac=r.random() < 0.45, simple=abs(c - front_end) > 12.0)
        F.pipe(front_end + sgn * 3.5, 0.0, par - 0.2); F.pipe(front_end + sgn * (L * 0.6), 0.0, par - 0.2)
        F.pipe(front_end + sgn * 3.75, 0.4, top + 0.3, 0.012, lin("#2a2a2a"))
        if L > 9 and getattr(S, "free", (False, False))[0 if sgn > 0 else 1]: flank(F, S, P, front_end, sgn, L, n, g, fh, top, par)
        else:
            for j in range(2): c = front_end + sgn * (6 + j * 9.0); F.win(c - 0.5, c + 0.5, 1.4, 2.5, cols=2, bars=1, kind=1.0, simple=j > 0)
    # ---- the back, seen from car parks and side streets: rooms in rows. The sheet of the wall is joined in the middle of it, no window lies there
    if getattr(S, "free_back", False):
        q0, q1 = e[2]; mid = (q0 + q1) / 2; k = max(2, int((q1 - q0 - 1.5) / 3.6)); r3 = rnd(S.key, "back")
        for j in range(k):
            c = q0 + 1.6 + (q1 - q0 - 3.2) * j / (k - 1)
            if abs(c - mid) < 0.9: continue
            c -= per if c > mid else 0.0
            for i in range(n):
                h = g + fh * (i - 1) if i else 0.0; F.win(c - 0.6, c + 0.6, h + (sill + 0.05 if i else 1.2), h + (sill + wh - 0.05 if i else min(2.4, g - 0.5)), cols=2, bars=1, ac=i > 0 and r3.random() < 0.4, simple=True)
        F.pipe(q0 + (q1 - q0) * 0.25, 0.0, par - 0.2)
    def paint(s, h):
        if h < 0.42: return plinth
        if 0 <= s <= W and h > g:
            if abs(s - cx) < cw / 2 and any(abs(s - x) < vw / 2 for x in vx): return acc2      # spandrels between the centre windows
            if P.get("frieze") and top + 0.15 < h < top + 0.55: return acc                        # painted band under the parapet
        return body
    F.cs += [cx - cw / 2, cx + cw / 2] + [x + sg * vw / 2 for x in vx for sg in (-1, 1)]; F.ch += [0.42, g, top + 0.15, top + 0.55]
    if not roofed: F.eyebrow(0.0, W, g - 0.2, 0.9, 0.11)
    sb = (e[2][0] + e[2][1]) / 2; m.lod = (0, 3); F.build(sb - per, sb, 0.0, par, paint, fine=(-6.0, W + 6.0), split=g)
    coping(m, plan, "stucco", sb - per, sb, par, trim)
    if med:      # tiled eave along the street front, with a board under it
        m.lod = (0, 3); m.strip(plan, "roofing", (0.0, par - 0.4, 0.7), (W, par - 0.4, 0.7), (0.0, par + 0.3, -0.25), (W, par + 0.3, -0.25), tile, (0, 0.75, 0.66))
        m.strip(plan, "stucco", (0.0, par - 0.4, 0.0), (W, par - 0.4, 0.0), (0.0, par - 0.4, 0.7), (W, par - 0.4, 0.7), dark(body, 0.6), (0, -1, 0)); m.slab(plan, "metal", 0.0, W, par - 0.46, par - 0.38, 0.66, 0.72, lin("#5a3a26"), "ftb")
        for q in range(int(W / 0.9)): m.lod = (0, 1); m.slab(plan, "metal", 0.45 + q * 0.9 - 0.04, 0.45 + q * 0.9 + 0.04, par - 0.52, par - 0.4, 0.0, 0.66, lin("#5a3a26"), "fbe")
        m.lod = (0, 3)
    m.strip(plan, "stucco", (sb - per, top, -0.22), (sb, top, -0.22), (sb - per, par, -0.22), (sb, par, -0.22), dark(body, 0.9), (0, 0, -1))
    roof(m, plan, top + 0.02, lin("#8f8b82")); m.lod = (0, 2)
    for i in range(4):
        c = plan.P(W * (0.2 + 0.2 * i) + r.uniform(-1, 1), top + 0.55, -6 - r.uniform(0, 14)); m.box("metal", c, (1.2, 1.0, 0.9), lin("#a9a79f"), r.uniform(0, 0.3))
    m.box("stucco", plan.P(W * 0.7, top + 1.4, -9.0), (3.2, 2.8, 4.2), body, 0.0)
    # ---- porch or terrace, and the cafe on the pavement in front of it
    plan = S.flat; m.lod = (0, 3); pa, pb = max(rad[0] * 0.6, 0.4), W - max(rad[1] * 0.6, 0.4); sw = P.get("steps_w", 3.4)
    st.porch(m, plan, pa, pb, dep, pf, roof_h, body, trim, S.key, steps=(cx, sw), posts=P.get("posts", "round"), tint=lin(P.get("terrazzo", "#c9b9a3")), motif=P.get("motif", "rings"),
             lamp_col=lin(P.get("porch_lamp", "#ffd6a0")), roofed=roofed)
    S.cover = [roof_h - 0.28 if roofed else 0.0, dep, pa, pb]
    kerb = S.gap - P.get("half_road", 5.65); cafe = P.get("cafe", {}); palm_d = dep + 3.25; cloth = lin(cafe.get("cloth", "#f4f1ea")); can = lin(cafe.get("canvas", "#f3f1ea")); can2 = lin(cafe.get("canvas2", cafe.get("canvas", "#f3f1ea")))
    for x0, x1 in ((pa, cx - sw / 2 - 0.5), (cx + sw / 2 + 0.5, pb)):
        k = max(1, int((x1 - x0) / 1.75))
        for j in range(k):      # tables on the porch
            c = x0 + (x1 - x0) * (j + 0.5) / k; p = plan.P(c, pf, dep * 0.52); m.lod = (0, 1); st.table(m, p, (S.key, "pt", c), cloth if j % 3 else None)
            for sg in (-1, 1):
                q = plan.P(c + sg * 0.62, pf, dep * 0.52 + r.uniform(-0.12, 0.12))
                if r.random() < 0.5: S.obj("chair_wood", q, plan.yaw(c) + sg * math.pi / 2 + r.uniform(-0.3, 0.3))
                else: st.chair(m, q, plan.yaw(c) + sg * math.pi / 2 + r.uniform(-0.3, 0.3), key=(c, sg))
        if not roofed:          # open terrace: umbrellas stand on it
            ku = max(1, round((x1 - x0) / 3.1))
            for j in range(ku): m.lod = (0, 3); st.umbrella(m, plan.P(x0 + (x1 - x0) * (j + 0.5) / ku, pf, dep * 0.5), 1.5, 2.6 + r.uniform(-0.08, 0.08), can2 if j % 2 else can, (S.key, "tu", x0, j), n=cafe.get("ribs", 8), stripes=cafe.get("stripes", 0.0))
        if cafe.get("rows"):      # rows of square umbrellas from the porch out towards the kerb, as on the real street; nothing else on the pavement
            palm_d = st.cafe_rows(m, S, plan, x0 - 0.3, x1 + 0.3, dep + 0.1, min(kerb - 1.1, dep + 0.1 + cafe["rows"] * 3.0), [can, can2], (S.key, x0), cloth=cloth) + 0.45; continue
        if cafe.get("awning", True) and roofed:
            st.shade(m, plan.P((x0 + x1) / 2, 0.0, dep + 0.45 + 1.1), (x1 - x0) / 2 + 0.3, 1.5, 0.28, plan.yaw(cx), True)
            m.lod = (0, 3); st.awning(m, plan, x0 - 0.2, x1 + 0.2, roof_h - 0.06, min(kerb - dep - 1.3, 2.3), 0.85, can, (S.key, x0), cafe.get("stripes", 0.0), d=dep + 0.45)
        else:
            ku = max(1, round((x1 - x0) / 3.2))
            for j in range(ku): m.lod = (0, 3); st.umbrella(m, plan.P(x0 + (x1 - x0) * (j + 0.5) / ku, 0.0, dep + 1.55), 1.45, 2.5 + r.uniform(-0.08, 0.08), can if j % 2 else can2, (S.key, "u", x0, j), n=cafe.get("ribs", 8), stripes=cafe.get("stripes", 0.0))
        k2 = max(1, int((x1 - x0) / 1.55))
        for j in range(k2):     # pavement tables under the canvas
            c = x0 + (x1 - x0) * (j + 0.5) / k2 + r.uniform(-0.15, 0.15); p = plan.P(c, 0.0, dep + 1.35 + r.uniform(-0.1, 0.1)); m.lod = (0, 1)
            if r.random() < 0.35: S.obj("ph_cafe_set", p, plan.yaw(c) + r.uniform(-0.2, 0.2) + (math.pi / 2 if r.random() < 0.5 else 0))
            else:
                st.table(m, p, (S.key, "st", c), cloth if r.random() < 0.7 else None)
                for sg in (-1, 1):
                    if r.random() < 0.3: st.chair(m, plan.P(c + sg * 0.58, 0.0, dep + 1.35 + r.uniform(-0.1, 0.1)), plan.yaw(c) + sg * math.pi / 2 + r.uniform(-0.5, 0.5), key=(c, sg, 3))
                    q = plan.P(c + r.uniform(-0.1, 0.1), 0.0, dep + 1.35 + sg * 0.6)
                    if r.random() < 0.6: S.obj("chair_wood", q, plan.yaw(c) + (math.pi if sg > 0 else 0) + r.uniform(-0.4, 0.4))
                    else: st.chair(m, q, plan.yaw(c) + (math.pi if sg > 0 else 0) + r.uniform(-0.4, 0.4), key=(c, sg, 2))
        # planters with hedges close the cafe off from the walkway, with gaps
        x = x0; hc = lin(cafe.get("planter", "#d9d4c6"))
        while x < x1 - 1.0:
            L = min(r.uniform(1.4, 2.1), x1 - x); c = plan.P(x + L / 2, 0.0, dep + 2.45); m.lod = (0, 2)
            if r.random() < 0.75: st.planter(m, c, L - 0.15, 0.42, 0.5, hc, r.uniform(0.45, 0.75), plan.yaw(x), (S.key, x), lin(cafe.get("plant", "#3b5f22")))
            else: S.obj("planter_urn" if r.random() < 0.5 else "planter_flowers", c, r.uniform(0, 6))
            x += L + (r.uniform(0.9, 1.3) if r.random() < 0.3 else 0.08)
    m.lod = (0, 1); st.menu_stand(m, S.signs, plan.P(cx - sw / 2 - 0.75, 0.0, dep + 1.9), plan.yaw(cx) + 0.5, S.key, P.get("menu", "MENU"))
    S.obj("board_aframe", plan.P(cx + sw / 2 + 0.9, 0.0, dep + 2.3), plan.yaw(cx) - 0.6)
    for sg in (-1, 1): S.obj("planter_urn", plan.P(cx + sg * (sw / 2 + 0.2), pf + 0.87 + 0.22, dep - 0.09), r.uniform(0, 6), 0.7)
    # small things: pot plants on the porch wall, cactus by the door, a bin and a big planter at the ends
    for x0, x1 in ((pa, cx - sw / 2 - 0.5), (cx + sw / 2 + 0.5, pb)):
        x = x0 + r.uniform(0.6, 1.5)
        while x < x1 - 0.3:
            if r.random() < 0.6: S.obj("plant_red", plan.P(x, pf + 0.87, dep - 0.09), r.uniform(0, 6), r.uniform(0.9, 1.3))
            x += r.uniform(1.6, 2.8)
    for sg in (-1, 1):
        if r.random() < 0.7: S.obj("cactus_tree", plan.P(cx + sg * 1.55, pf, 0.45), r.uniform(0, 6), r.uniform(1.4, 1.9))
    if r.random() < 0.7: S.obj("bin_metal_can", plan.P(pa + r.uniform(0.2, 1.0), 0.0, min(kerb - 0.5, dep + 3.4)), r.uniform(0, 6))
    if r.random() < 0.6: S.obj("planter_hexagon_double", plan.P(pb - r.uniform(0.2, 0.8), 0.0, dep + 3.1), r.uniform(0, 6))
    for j in range(max(1, round(W / 9.0))):      # the hotel's own palms at the edge of its cafe (scanned trees)
        x = W * (j + 0.5) / max(1, round(W / 9.0)) + r.uniform(-1.5, 1.5)
        if abs(x - cx) < sw / 2 + 0.8: x = cx + (sw / 2 + 1.2) * (1 if x > cx else -1)
        kind = "palm_coconut_tall" if r.random() < 0.65 else "palm_date"; pp = plan.P(min(max(x, 0.8), W - 0.8), 0.0, palm_d + r.uniform(-0.1, 0.5 if palm_d < dep + 3.3 else 0.15)); sc = r.uniform(0.6, 0.95)
        yw = r.uniform(0, 6.28); S.obj(kind, pp, yw, sc)
        if kind == "palm_date" and r.random() < 0.8:      # string lights wound round the trunk, as on the real street at night: few small warm bulbs, five turns
            ph = r.uniform(0, 6.28); nb = 30; cy, sy = math.cos(yw), math.sin(yw)
            for q in range(nb):      # the scanned trunk leans: its middle (measured on the scan, metres at scale 1) is followed, 0.19 m out (trunk and leaf stubs reach 0.15 to 0.2)
                t = (q + r.uniform(-0.25, 0.25)) / nb; h = 0.3 + t * 3.7; lean = float(np.interp(h, (0.25, 0.75, 1.25, 1.75, 2.25, 2.75, 3.25, 3.75, 4.25), (0.0, 0.02, 0.05, 0.105, 0.165, 0.225, 0.32, 0.395, 0.48)))
                x = lean + math.cos(t * 31.4 + ph) * 0.19; z = math.sin(t * 31.4 + ph) * 0.19; st.bulb(m, pp + np.array([x * cy + z * sy, h, -x * sy + z * cy]) * sc, r=0.075)
    # ---- name over the porch and the lamps of the night
    r2 = rnd(S.key, "picture"); x_pic = r2.choice(bays) if bays else None
    m.lod = (0, 2); name_h = min(0.72, (W - 6) / max(len(P["name"]), 1) / 0.75)
    if roofed:
        st.lettering(m, S.signs, P["name"], plan.P(cx, roof_h + 0.55, dep + 0.3), plan.V(cx, (1, 0, 0)), np.array([0, 1.0, 0]), name_h, neon, font=P.get("font", "Limelight-Regular"), px=56, spacing=6, seed=sid)
        m.lod = (0, 1)
        for x in (cx - 2.6, cx + 2.6): m.tube("metal", [plan.P(x, roof_h, dep + 0.27), plan.P(x, roof_h + 0.95, dep + 0.27)], 0.02, lin("#555555"), 5)
        m.tube("metal", [plan.P(cx - 2.6, roof_h + 0.18, dep + 0.27), plan.P(cx + 2.6, roof_h + 0.18, dep + 0.27)], 0.015, lin("#555555"), 5)
    else: st.lettering(m, S.signs, P["name"], plan.P(cx, g + 0.42, 0.93), plan.V(cx, (1, 0, 0)), np.array([0, 1.0, 0]), name_h, neon, font=P.get("font", "Limelight-Regular"), px=56, spacing=6, seed=sid)
    if gas and eb: S.edges = [*gas[:3], *((n - 1, g + sill + wh + 0.185, fh, eb + 0.03) if not balc else (n - 1, g - 0.07, fh, 1.18) if balc == "all" else (n // 2, g - 0.07, 2 * fh, 1.18)), 0.0]      # tubes along the eyebrows or balconies: the wall shader lights the wall from them
    pic = P.get("picture") or r2.choice(["flamingo", "palm", "cocktail", "sun", "fish", "star", None, None])
    if pic and x_pic is not None: m.lod = (0, 2); st.picture(m, S.signs, pic, plan.P(x_pic, pf + 1.75, 0.02), plan.V(x_pic, (1, 0, 0)), np.array([0, 1.0, 0]), 0.85, seed=sid + 0.03)
    power = T["power"]; wash = power > 0.2; fl = lin(T["flood"]); S.flood = [fl[0], fl[1], fl[2], power]; S.flood_geo = [roof_h + 0.3, P.get("flood_step", 3.2), P.get("flood_reach", T["reach"]), 0.0]      # wash: lamps at the foot of the front
    if wash: st.flood_lamps(m, plan, pa + 0.5, pb - 0.5, roof_h if roofed else g - 0.09, S.flood_geo[1], fl, d=0.55)
    x0, x1 = max(pa - 0.5, 0.3), min(pb + 0.5, W - 0.3)
    S.panels = [[x0, x1, 0.4, roof_h - 0.4, dep * 0.6, *[v * (2.2 if T["mode"] == "dark" else 4.5) for v in lin("#ffcf98")[:3]]]]      # nits: the lit ground floor (doors, lamps, windows) as the ground sees it
    if wash: S.panels.append([x0, x1, roof_h, min(roof_h + S.flood_geo[2] * 1.1, par), 0.0, *[a * b * 3.6 * power for a, b in zip(fl[:3], body[:3])]])      # the flooded wall throws its colour back
