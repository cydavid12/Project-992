"""Street furniture, original designs. python3 furniture.py -> cache/streets/furniture/<name>.glb with nodes <name>_LOD0..2, and furniture.json (size, triangles, LOD ranges, collision).
Every asset stands on z = 0 at its origin. Local +y (Godot -Z) looks at the road or at the driver who must read it; local +x points left for that driver."""
import json, os, sys, numpy as np
from parts import *
from streetmesh import glb
ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(ROOT, "cache", "streets", "furniture"); A = {}
GALV, BLK, DKG, YEL, CONC, ALU, IRON, WOOD, WHT, BRZ = (.58, .60, .61), (.045, .045, .048), (.03, .13, .085), (.90, .56, .04), (.66, .63, .57), (.70, .71, .71), (.10, .10, .105), (.42, .30, .20), (.86, .86, .83), (.15, .115, .09)
def asset(f): A[f.__name__] = (f, {}); return f
def variant(name, f, **k): A[name] = (f, k)
def bolts(a, r, z, n=4, s=.018, x=0, y=0):
    for i in range(n): t = 2 * pi * (i + .5) / n; a.cyl("galv", GALV, x + r * cos(t), y + r * sin(t), z, z + .035, s, lod=0, n=6)
def base(a, r, w=None, cls="galv", c=GALV, x=0, y=0):
    w = w or r * 2.7; a.box("concrete", CONC, (x, y, .01), (w * 1.5, w * 1.5, .06), .015, lod=1); a.box(cls, c, (x, y, .055), (w, w, .03), .004, lod=1); bolts(a, w * .55, .07, x=x, y=y)
def head(a, c, kinds=("red", "amber", "green"), horiz=False, col=BLK, inner=(.80, .52, .05), size=.30, R=None, back=True, hood=True, lenses=True):
    """3-section head facing +y, centre c."""
    R = np.eye(3) if R is None else R; n = len(kinds); s = size * 1.14; L = lambda v: np.array(c) + R @ np.array(v, float); ax = (lambda k: (-(k - (n - 1) / 2) * s, 0, 0)) if horiz else (lambda k: (0, 0, -(k - (n - 1) / 2) * s)); full = (s * n, .2, s) if horiz else (s, .2, s * n)
    if back: b = .13; a.box("paint", BLK, L((0, -.02, 0)), (full[0] + 2 * b, .008, full[2] + 2 * b), .002, R)
    for k, kd in enumerate(kinds):
        p = np.array(ax(k)); a.box("plastic", col, L(p), (s * .985, .2, s * .985), .025, R, lod=1); 
        if lenses: a.lens(kd, L(p + [0, .106, 0]), size * .47, R)
        if hood and a.q < 2:
            m = 12 if a.q == 0 else 6; t = np.radians(np.linspace(-35, 215, m)); r0, r1 = size * .5, size * .505; P, N, U, T = [], [], [], []
            for j, th in enumerate(t):
                d = np.array([cos(th), 0, sin(th)]); ln = .24 if sin(th) > -.2 else .15
                for rr, sg in ((r0, -1), (r1, 1)):
                    for y in (.1, .1 + ln): P.append(d * rr + [0, y, 0]); N.append(d * sg); U.append((j * .05, y))
            for j in range(m - 1):
                for o in (0, 2): k0 = j * 4 + o; T += [(k0, k0 + 1, k0 + 5), (k0, k0 + 5, k0 + 4)]
            P = np.array(P); N = np.array(N); T = np.array(T); a.add((P, N, np.array(U), T), "plastic", col, L(p), R)
    if a.q == 2: a.box("plastic", col, L((0, 0, 0)), full, 0, R)
def pedhead(a, c, R=None):
    """Walk signal, 18 x 16 in: ribbed housing with a domed door at the back, latches, visor, two clamps to the pole behind it."""
    R = np.eye(3) if R is None else R; at = lambda *v: np.array(c) + R @ np.array(v, float); K = (.055, .057, .06)
    a.box("plastic", K, at(0, 0, 0), (.47, .17, .42), .03, R); a.box("plastic", tuple(k * 1.5 for k in K), at(0, .088, 0), (.485, .022, .435), .008, R, lod=1); a.lens("dont", at(0, .1005, 0), 0, R, (.36, .32))
    a.box("plastic", K, at(0, .19, .21), (.47, .19, .01), 0, R, lod=1); [a.box("plastic", K, at(x, .175, .05), (.01, .16, .32), 0, R, lod=1) for x in (-.23, .23)]
    a.lathe("plastic", K, [(0, -.13), (.09, -.122), (.15, -.1), (.17, -.075)], at(0, 0, 0), R @ rot(0, -90), lod=0, n=12); [a.box("plastic", K, at(x, -.09, 0), (.014, .02, .36), 0, R, lod=0) for x in (-.2, .2)]
    [a.box("alu", ALU, at(.24, .05, z), (.018, .05, .05), 0, R, lod=0) for z in (-.13, .13)]
def pedclamp(a, z, y0, y1): [a.box("alu", ALU, (0, (y0 + y1) / 2, z + k), (.05, y1 - y0, .045), 0, lod=1) for k in (-.15, .15)]; [a.lathe("alu", ALU, [(.062, z + k - .03), (.07, z + k - .03), (.07, z + k + .03), (.062, z + k + .03)], lod=0, n=10) for k in (-.15, .15)]
def pushbutton(a, c, face="us_ped"): a.box("alu", ALU, c, (.13, .06, .20), .02, lod=1); a.lathe("alu", ALU, [(0, .03), (.03, .03), (.03, .045), (0, .05)], (c[0], c[1], c[2] - .03), rot(0, -90), lod=0)
def polesign(a, faces, h=2.1, x=0, pole="u", c=GALV):
    tot = sum(SIGN[f]["size"][1] * (1.3 if SIGN[f]["shape"] == "diamond" else 1) for f in faces) + .03 * len(faces); H = h + tot
    if pole == "u" and a.q: a.cyl("galv", c, x, -.03, -.1, H + .05, .028, n=5)      # from about 25 m the channel is thinner than two pixels: a round post that the shader can keep whole
    elif pole == "u": a.box("galv", c, (x, -.03, H / 2 - .1), (.065, .008, H + .15), .002); [a.box("galv", c, (x + k * .028, -.014, H / 2 - .1), (.008, .035, H + .15), .002, lod=1) for k in (-1, 1)]; [a.cyl("iron", (.12, .12, .12), x, -.024, z, z + .008, .006, lod=0, n=6) for z in np.arange(.4, h - .1, .15)]
    else: a.cyl("galv", c, x, -.045, -.2, H + .02, .03); a.lathe("galv", c, [(0, H + .02), (.033, H + .02), (.03, H + .05), (0, H + .055)], (x, -.045, 0), lod=0); a.cyl("concrete", CONC, x, -.045, -.05, .015, .16, .15, lod=1)
    z = H
    for f in faces:
        s = SIGN[f]["size"][1] * (1.3 if SIGN[f]["shape"] == "diamond" else 1); a.plate(f, (x, .0, z - s / 2)); [a.lathe("galv", GALV, [(0, 0), (.009, 0), (.007, .006), (0, .007)], (x, .005, z - s / 2 + k * s * .36), rot(0, -90), lod=0, n=8) for k in (-1, 1)]; z -= s + .03
    a.hit("cyl", x, 0, 0, H, .05)

@asset
def signal_mast(a, arm=9., heads=(3.4, 7.6), blade="blade_03", H=6.1, sign=None, col=GALV, hcol=BLK, horiz=True, lamp=False, curve=.35):
    base(a, .19, .62, c=col); top = H + (3.2 if lamp else .45); a.lathe("galv", col, [(0, .06), (.2, .06), (.2, .1), (.185, .12), (.15 if not lamp else .13, top), (0, top + .06)]); a.box("galv", col, (0, .2, .5), (.13, .02, .22), .01, lod=1)
    z = lambda x: H - .1 + curve * (1 - (1 - x / arm) ** 2); xs = np.linspace(.1, arm, 12 if a.q < 2 else 4); a.tube("galv", col, [(x, 0, z(x)) for x in xs], np.linspace(.115, .055, len(xs)), n=max(6, a.seg * 2 // 3)); a.box("galv", col, (.19, 0, H - .08), (.05, .34, .42), .01, lod=1); bolts(a, .1, 0, 0); a.lathe("galv", col, [(0, 0), (.065, 0), (.06, .05), (0, .06)], (arm, 0, z(arm)), rot(0, 0, 90), lod=1)
    for x in heads: a.box("galv", GALV, (x, .04, z(x)), (.09, .22, .16), .01, lod=1); head(a, (x, .24, z(x) - (0 if horiz else .1)), ("red", "amber", "green")[::1 if arm > 0 else -1], horiz, hcol)
    if blade: a.plate(blade, (heads[-1] - 1.75 if len(heads) > 1 else 1.7, .12, z(2) - .02), back=GALV)
    if sign: a.plate(sign, ((heads[0] + heads[-1]) / 2 + .9, .12, z(5)))
    pedhead(a, (-.05, -.34, 2.75), rot(180)); pushbutton(a, (0, .21, 1.05)); a.hit("cyl", 0, 0, 0, top, .2)
    if lamp: cobra(a, top, 2.4, col)
def cobra(a, z, reach, col=GALV, side=1, r=(.045, .03)):
    """Bracket and luminaire reaching toward the road (+y)."""
    n = 10 if a.q == 0 else 5; t = np.linspace(0, 1, n); a.tube("galv", col, [(0, side * reach * k, z - .5 + .85 * sin(k * pi / 2)) for k in t], np.linspace(*r, n)); y, zz = side * (reach + .28), z + .36
    a.add(lathe([(0, 0), (.05, .0), (.115, .12), (.155, .34), (.14, .55), (.07, .66), (0, .68)], a.seg), "alu", (.62, .63, .63), (0, side * (reach - .06), zz), rot(0, -90 * side) @ np.diag([1, .55, 1]), 2); a.lens("lamp", (0, y + side * .03, zz - .09), 0, rot(0, -90), (.22, .36)); a.box("alu", (.6, .6, .6), (0, y + side * .03, zz - .07), (.25, .4, .03), .01, lod=1)
@asset
def lamp_cobra(a, H=9.5, reach=2.6, col=GALV):
    base(a, .11, .34, c=col); a.lathe("galv", col, [(0, .06), (.115, .06), (.115, .1), (.105, .12), (.055, H), (0, H + .04)], slim=True); a.box("galv", col, (0, -.115, .55), (.09, .02, .2), .008, lod=1); cobra(a, H - .1, reach, col); a.hit("cyl", 0, 0, 0, H, .12)
@asset
def lamp_led(a, H=9., reach=1.9, col=GALV):  # Miami Beach avenue: straight arm, flat head
    a.box("concrete", CONC, (0, 0, -.02), (.52, .52, .05), .015, lod=1); a.lathe("alu", (.62, .63, .63), [(0, .0), (.205, .0), (.205, .03), (.18, .05), (.165, .40), (.15, .44), (.118, .46), (.108, .50)], lod=1, n=8 if a.q else 12); a.box("alu", (.57, .58, .58), (0, .172, .22), (.13, .02, .22), .006, rot(0, 3), lod=1); bolts(a, .19, .0); a.lathe("galv", col, [(.1, 0), (.1, .4), (.055, H), (0, H + .03)], slim=True); a.box("alu", (.82, .82, .80), (0, .098, 1.75), (.05, .004, .13), .001, lod=0); [a.lathe("alu", ALU, [(.0, 0), (r + .006, 0), (r + .006, .03), (0, .03)], (0, 0, z), lod=0, n=12) for r, z in ((.092, 1.60), (.09, 1.88))]; a.tube("galv", col, [(0, 0, H - .35), (0, reach, H + .02)], [.04, .03]); a.box("alu", (.55, .56, .57), (0, reach + .25, H + .05), (.3, .66, .075), .025, rot(0, 7)); a.lens("lamp", (0, reach + .25, H + .008), 0, rot(0, -83), (.24, .5)); [a.box("alu", (.5, .51, .52), (x, reach + .25, H + .095), (.008, .4, .03), .002, rot(0, 7), lod=0) for x in np.linspace(-.1, .1, 7)]; a.hit("cyl", 0, 0, 0, H, .11)
@asset
def lamp_acorn(a, H=3.4, col=BLK, globe=True):
    fl = [(0, 0), (.24, 0), (.24, .10), (.215, .13), (.20, .3), (.155, .42), (.165, .47), (.12, .55), (.085, .62), (.065, 1.0), (.052, H - .3), (.075, H - .27), (.075, H - .22), (.055, H - .18), (.06, H - .08), (.13, H), (.13, H + .05), (0, H + .05)]
    a.lathe("iron", col, fl); a.lathe("lens", (5 / 255, .9, 0), [(.11, H + .05), (.17, H + .2), (.185, H + .32), (.15, H + .46), (.09, H + .55), (.0, H + .56)]); a.lathe("iron", col, [(.1, H + .54), (.105, H + .58), (.05, H + .63), (.02, H + .72), (0, H + .74)], lod=1); a.hit("cyl", 0, 0, 0, H, .14)
@asset
def lamp_double(a, H=11., col=(.74, .75, .75)):  # boulevard, Dubai and causeway medians
    base(a, .13, .4, c=col); a.lathe("galv", col, [(0, .06), (.13, .06), (.06, H), (0, H + .3)], slim=True); cobra(a, H, 2.4, col); cobra(a, H, 2.4, col, -1); a.hit("cyl", 0, 0, 0, H, .13)
@asset
def lamp_lantern(a, H=3.6, col=(.05, .07, .06)):  # Italian and old-town lantern
    a.lathe("iron", col, [(0, 0), (.17, 0), (.16, .2), (.1, .3), (.07, .5), (.045, .8), (.04, H - .2), (.07, H - .15), (.05, H - .05), (.12, H), (0, H + .01)]); a.add(lathe([(.10, H + .02), (.19, H + .4), (0, H + .4)], 4 if a.q else 4), "lens", (5 / 255, .9, 0)); a.add(lathe([(.23, H + .4), (.13, H + .55), (.03, H + .62), (0, H + .72)], 4), "iron", col); a.hit("cyl", 0, 0, 0, H, .12)
    [a.tube("iron", col, [(.10 * cos(t), .10 * sin(t), H + .02), (.195 * cos(t), .195 * sin(t), H + .41)], .009, lod=1, n=4) for t in np.arange(4) * pi / 2]
@asset
def signal_ped_post(a):
    a.lathe("alu", ALU, [(0, 0), (.19, 0), (.19, .02), (.165, .035), (.115, .30), (.10, .35), (.075, .37), (.075, .42), (0, .42)], n=8); a.box("alu", (.60, .61, .61), (0, .135, .17), (.11, .02, .15), .006, rot(0, 12), lod=1); bolts(a, .165, .012); a.cyl("galv", GALV, 0, 0, .3, 2.95, .055); a.lathe("galv", GALV, [(0, 2.95), (.068, 2.95), (.066, 2.985), (.04, 3.01), (0, 3.02)], lod=1)
    pedhead(a, (0, .24, 2.66)); pedclamp(a, 2.66, .05, .15); pushbutton(a, (0, .085, 1.07)); a.box("alu", (.86, .86, .84), (0, .066, 1.38), (.23, .006, .32), 0, lod=1); [a.box("plastic", BLK, (x, .0705, z), (w, .002, h), 0, lod=0) for x, z, w, h in ((0, 1.50, .17, .03), (-.04, 1.44, .06, .05), (.04, 1.44, .06, .05), (0, 1.385, .17, .012), (0, 1.36, .15, .012), (0, 1.335, .16, .012), (0, 1.27, .12, .03))]; a.hit("cyl", 0, 0, 0, 3, .12)
@asset
def signal_post(a, col=BLK, H=3.4, hcol=BLK, inner=None, side=True):  # pole-side vertical signal
    a.cyl(*(("paint", col) if col != GALV else ("galv", GALV)), 0, 0, -.1, H, .057); a.lathe("paint", col, [(0, H), (.065, H), (0, H + .05)], lod=1); head(a, (0, .2, H - .62), col=hcol, size=.21, back=False); a.box("paint", col, (0, .08, H - .3), (.05, .12, .05), .005, lod=1); a.box("paint", col, (0, .08, H - .95), (.05, .12, .05), .005, lod=1); a.box("concrete", CONC, (0, 0, .0), (.36, .36, .04), .01, lod=1); a.hit("cyl", 0, 0, 0, H, .08)
@asset
def signal_ny(a, arm=6.4, H=6.6, blade="blade_08"):  # New York: octagonal shaft, straight guyed arm, yellow heads
    c = (.42, .43, .43); a.lathe("galv", c, [(0, 0), (.24, 0), (.23, .55), (.15, .72), (.13, .75), (.09, H + 1.2), (0, H + 1.25)], n=8); a.tube("galv", c, [(0, 0, H - .9), (arm, 0, H - .25)], [.055, .035]); a.tube("galv", c, [(0, 0, H + 1.1), (arm * .72, 0, H - .42)], .012, lod=1, n=5)
    for x in (arm - .2, arm * .55): head(a, (x, .16, H - .55 - (arm - x) * .1), col=YEL, size=.27, back=False)
    head(a, (-.05, .30, 3.2), col=YEL, size=.21, back=False); pedhead(a, (-.32, 0, 2.6), rot(90)); a.plate(blade, (1.15, .1, H - 1.25), scale=.8); a.plate("us_one_way", (-.0, .17, 4.25)); a.hit("cyl", 0, 0, 0, H, .2)
@asset
def cabinet(a, w=1.12, d=.68, h=1.62, col=(.62, .62, .58), cls="alu"):
    a.box("concrete", CONC, (0, 0, .06), (w + .22, d + .22, .2), .02); a.box(cls, col, (0, 0, .16 + h / 2), (w, d, h), .012); a.box(cls, col, (0, 0, h + .175), (w + .06, d + .08, .035), .01)
    a.box(cls, tuple(x * .97 for x in col), (0, -d / 2 - .008, .16 + h / 2), (w - .09, .018, h - .12), .006, lod=1); a.box("iron", BLK, (w * .36, -d / 2 - .03, h * .56), (.03, .035, .16), .008, lod=1); [a.box("iron", (.2, .2, .2), (0, -d / 2 - .018, .34 + i * .028), (w * .5, .004, .010), .001, lod=0) for i in range(8)]; [a.box("alu", ALU, (-w / 2 + .05, -d / 2 - .02, z), (.02, .03, .12), .004, lod=0) for z in (.5, 1.0, 1.5)]; a.hit("box", 0, 0, h / 2, w, d, h)
variant("cabinet_small", cabinet, w=.62, d=.4, h=1.05, col=(.30, .36, .30), cls="paint")
@asset
def transformer_pad(a): cabinet(a, 1.6, 1.3, 1.25, (.16, .26, .17), "paint")
@asset
def hydrant(a, col=(.88, .50, .03), cap=None):
    cap = cap or col; a.lathe("paint", col, [(0, 0), (.165, 0), (.165, .035), (.105, .04), (.098, .09), (.098, .40), (.112, .43), (.112, .455), (.15, .46), (.15, .49), (.118, .495), (.115, .57), (.10, .63), (.066, .685), (.05, .695), (.03, .70), (.03, .745), (0, .75)]); bolts(a, .14, .035, 6, .012); bolts(a, .132, .487, 8, .010)
    for yaw, r in ((90, .055), (-90, .055), (0, .075)): a.lathe("paint", cap, [(r * .85, .08), (r * .95, .13), (r * 1.25, .135), (r * 1.25, .175), (r * .9, .195), (.02, .2), (.018, .235), (0, .235)], (0, 0, .365 if r > .06 else .40), rot(yaw, -90))
    [a.tube("iron", (.2, .2, .2), [(sx * .17, .03, .39), (sx * .16, .07, .30), (sx * .10, .09, .28), (.03 * sx, .105, .33)], .005, lod=0, n=5) for sx in (-1, 1)]; a.hit("cyl", 0, 0, 0, .75, .17)
variant("hydrant_ny", hydrant, col=(.05, .05, .052), cap=(.60, .60, .58))
@asset
def bollard(a, h=.95, r=.055, col=(.05, .05, .055), band=None, top="dome", cls="paint"):
    a.lathe(cls, col, [(0, 0), (r * 1.45, 0), (r * 1.45, .03), (r, .04), (r, h - r * .9), (r * .92, h - r * .45), (r * .6, h - r * .1), (0, h)]); a.lathe("paint", band or WHT, [(r + .001, h * .78), (r + .002, h * .78), (r + .002, h * .88), (r + .001, h * .88)], lod=1); a.hit("cyl", 0, 0, 0, h, r * 1.2)
variant("bollard_steel", bollard, h=1., r=.057, col=(.62, .63, .63), cls="alu"); variant("bollard_yellow", bollard, h=1.07, r=.085, col=(.90, .60, .05), band=(.9, .6, .05))
@asset
def flexpost(a): a.lathe("plastic", WHT, [(0, 0), (.1, 0), (.1, .025), (.045, .04), (.04, .07), (.038, .86), (.03, .9), (0, .905)]); [a.lathe("plastic", (.95, .95, .93), [(.0385, z), (.0405, z), (.0405, z + .075), (.0385, z + .075)], lod=1) for z in (.62, .75)]
@asset
def bin_slat(a, col=DKG):
    n = 26 if a.q == 0 else 12; a.lathe("paint", (.02, .03, .025), [(.0, .06), (.27, .06), (.27, .9), (0, .9)], n=12)
    [a.box("paint", col, (.30 * cos(t), .30 * sin(t), .50), (.012, .045, .82), .004, rot(np.degrees(t)), lod=1) for t in 2 * pi * np.arange(n) / n]; [a.lathe("paint", col, [(.295, z), (.32, z), (.32, z + .035), (.295, z + .035)], lod=2) for z in (.1, .48, .86)]
    a.lathe("paint", col, [(.33, .89), (.335, .93), (.30, .99), (.17, 1.05), (.15, 1.05), (.15, .95), (0, .93)]); a.cyl("iron", IRON, 0, 0, 0, .07, .12); a.hit("cyl", 0, 0, 0, 1, .33)
@asset
def bin_mesh(a, col=(.03, .10, .07)):  # New York wire basket
    n = 22 if a.q == 0 else 11; [a.tube("paint", col, [(.23 * cos(t), .23 * sin(t), .03), (.29 * cos(t + s), .29 * sin(t + s), .84)], .005, lod=1, n=4) for t in 2 * pi * np.arange(n) / n for s in (.35, -.35)]; [a.lathe("paint", col, [(r - .008, z), (r + .01, z), (r + .01, z + .03), (r - .008, z + .03)]) for r, z in ((.232, .02), (.262, .42), (.295, .83))]; a.lathe("plastic", (.16, .16, .17), [(0, .06), (.215, .06), (.26, .70), (.2, .73), (.08, .78), (0, .76)], lod=1); a.lathe("paint", (.05, .11, .08), [(0, .03), (.24, .03), (.29, .84), (0, .8)], lod=2 if a.q == 2 else -1); a.hit("cyl", 0, 0, 0, .85, .3)
@asset
def bench(a, w=1.8, col=WOOD, frame=BLK, back=True):
    for x in (-w / 2 + .15, 0, w / 2 - .15) if w > 1.7 else (-w / 2 + .12, w / 2 - .12):
        a.tube("iron", frame, [(x, .27, 0), (x, .25, .25), (x, .24, .42)], .024, n=6); a.tube("iron", frame, [(x, -.26, 0), (x, -.20, .25), (x, -.22, .44), (x, -.33, .86)], .024, n=6); a.box("iron", frame, (x, .01, .415), (.04, .5, .03), .006); a.tube("iron", frame, [(x, .23, .42), (x, .26, .62), (x, .1, .66), (x, -.26, .64)], .016, lod=1, n=6)
    [a.box("wood", tuple(c * (1 + .08 * ((i * 7) % 3 - 1)) for c in col), (0, .20 - i * .088, .45), (w, .072, .032), .007) for i in range(5)]; [a.box("wood", col, (0, -.245 - i * .032, .56 + i * .1), (w, .03, .08), .007, rot(0, 14)) for i in range(3) if back]; a.hit("box", 0, 0, .43, w, .6, .86)
@asset
def bus_shelter(a, w=4.2, d=1.5, h=2.45, col=(.34, .36, .37)):
    for x in (-w / 2 + .1, -w / 6, w / 6, w / 2 - .1): a.box("alu", col, (x, -d / 2 + .06, h / 2), (.07, .07, h), .008); a.box("alu", ALU, (x, -d / 2 + .06, .01), (.16, .16, .02), .003, lod=1)
    [a.box("alu", col, (x, d / 2 - .35, h / 2), (.07, .07, h), .008) for x in (-w / 2 + .1, w / 2 - .1)]; a.box("alu", col, (0, .06, h + .06), (w + .25, d + .25, .09), .02); a.box("alu", (.8, .8, .8), (0, .06, h + .005), (w, d, .02), .004, lod=1); a.lens("lamp", (0, .1, h - .008), 0, rot(0, -90), (w * .7, .09))
    [a.box("pane", (.55, .62, .60), (x, -d / 2 + .06, 1.22), (w / 3 - .1, .012, 1.9), .002) for x in (-w / 3 + .03, 0, w / 3 - .03)]; a.box("pane", (.55, .62, .60), (-w / 2 + .1, -.15, 1.22), (.012, 1.0, 1.9), .002); a.box("alu", col, (w / 2 - .1, -.1, 1.25), (.12, 1.24, 2.0), .012); a.plate("ad_tall_a", (w / 2 - .035, -.1, 1.25), rot(-90)); a.plate("ad_tall_b", (w / 2 - .165, -.1, 1.25), rot(90)); a.plate("transit_map", (-w / 3 + .03, -d / 2 + .08, 1.45), scale=.75)
    a.box("alu", (.5, .52, .53), (-.3, -d / 2 + .42, .47), (2.3, .36, .05), .015); [a.box("alu", col, (x, -d / 2 + .35, .24), (.05, .28, .46), .006) for x in (-1.2, .6)]; [a.box("alu", col, (x, -d / 2 + .42, .56), (.03, .34, .14), .008, lod=0) for x in (-.7, .1)]; a.hit("box", 0, -d / 2 + .06, h / 2, w, .1, h); a.hit("box", w / 2 - .1, -.1, 1.2, .14, 1.3, 2.2)
@asset
def pay_station(a, col=(.10, .16, .24)): a.box("paint", col, (0, 0, .75), (.36, .26, 1.5), .03); a.box("paint", col, (0, .02, 1.56), (.38, .32, .16), .05, rot(0, 18)); a.box("alu", ALU, (0, .131, 1.13), (.28, .01, .5), .004, lod=1); a.lens("screen", (0, .138, 1.26), 0, None, (.17, .11)); [a.box("rubber", BLK, (x, .14, 1.12 - j * .035), (.022, .01, .022), .003, lod=0) for x in (-.04, 0, .04) for j in range(4)]; a.box("iron", BLK, (.09, .138, 1.1), (.05, .012, .09), .003, lod=0); a.box("iron", BLK, (0, .135, .84), (.18, .015, .07), .004, lod=0); a.box("alu", (.3, .4, .7), (0, -.02, 1.69), (.26, .2, .012), .003, rot(0, -25), lod=1); a.plate("park_pay", (0, .0, 1.98)); a.cyl("galv", GALV, 0, -.01, 1.6, 2.2, .018); a.hit("box", 0, 0, .8, .36, .3, 1.6)
@asset
def meter_single(a): a.cyl("galv", GALV, 0, 0, -.05, 1.1, .03); a.lathe("iron", (.24, .25, .26), [(0, 1.08), (.045, 1.08), (.075, 1.16), (.085, 1.3), (.075, 1.42), (.04, 1.5), (0, 1.52)]); a.lens("screen", (0, .083, 1.36), 0, None, (.07, .05)); a.hit("cyl", 0, 0, 0, 1.5, .05)
@asset
def mailbox(a, col=(.09, .13, .20)):
    a.box("paint", col, (0, 0, .62), (.56, .54, .86), .02); m = 12 if a.q == 0 else 6; t = np.linspace(0, pi, m); P = np.array([(x, .27 * cos(k), 1.05 + .22 * sin(k)) for x in (-.28, .28) for k in t]); N = np.array([(0, cos(k), sin(k)) for x in (0, 1) for k in t]); a.add((P, N, P[:, :2], np.array([(i, i + 1, m + i + 1) for i in range(m - 1)] + [(i, m + i + 1, m + i) for i in range(m - 1)])), "paint", col)
    for x in (-.28, .28): Q = np.array([(x, .27 * cos(k), 1.05 + .22 * sin(k)) for k in t]); a.add((Q, np.tile([np.sign(x), 0, 0], (m, 1)), Q[:, 1:], np.array([(0, i, i + 1) for i in range(1, m - 1)])), "paint", col)
    a.box("paint", tuple(c * .8 for c in col), (0, .245, 1.12), (.42, .05, .10), .012, lod=1); a.box("alu", ALU, (0, .285, 1.11), (.2, .02, .018), .006, lod=0); [a.box("paint", col, (x, y, .1), (.05, .05, .2), .006) for x in (-.24, .24) for y in (-.23, .23)]; a.box("sign", (1, 1, 1), (0, 0, -9), (.001,) * 3, 0, lod=-1); a.hit("box", 0, 0, .6, .56, .54, 1.2)
@asset
def news_boxes(a): [(a.box("plastic", c, (x, 0, .80), (.42, .40, .56), .03), a.box("glass", (.2, .22, .23), (x, .202, .88), (.34, .01, .28), .004), a.box("iron", BLK, (x, .22, .70), (.16, .03, .025), .006, lod=1), a.box("plastic", tuple(k * .8 for k in c), (x, 0, 1.1), (.44, .42, .05), .015, lod=1), a.box("iron", IRON, (x, 0, .27), (.09, .09, .5), .01), a.box("iron", IRON, (x, 0, .02), (.34, .34, .035), .008)) for x, c in ((-.47, (.62, .07, .06)), (0, (.08, .16, .42)), (.47, (.80, .56, .08)))]; a.hit("box", 0, 0, .55, 1.4, .42, 1.1)
@asset
def bike_rack(a, col=GALV): [(a.tube("galv", col, [(x, -.35, -.05), (x, -.35, .55)] + [(x, -.35 * cos(t), .55 + .30 * sin(t)) for t in np.linspace(.2, pi - .2, 9)] + [(x, .35, .55), (x, .35, -.05)], .025), [a.lathe("galv", col, [(0, 0), (.06, 0), (.06, .008), (0, .01)], (x, y, 0), lod=0) for y in (-.35, .35)]) for x in (0,)]; a.hit("box", 0, 0, .42, .06, .76, .85)
@asset
def planter(a, r=.52, h=.62, col=CONC): a.lathe("concrete", col, [(0, 0), (r * .74, 0), (r * .8, .04), (r * .97, h * .82), (r * 1.04, h * .86), (r * 1.04, h), (r * .93, h + .005), (r * .90, h - .07), (0, h - .05)]); a.lathe("fabric", (.10, .075, .05), [(r * .9, h - .065), (r * .5, h - .03), (0, h - .02)]); a.hit("cyl", 0, 0, 0, h, r)
@asset
def cone(a): a.box("rubber", (.03, .03, .03), (0, 0, .02), (.36, .36, .04), .012); a.lathe("plastic", (.92, .24, .03), [(.135, .04), (.13, .06), (.095, .27)]); a.lathe("plastic", WHT, [(.096, .27), (.072, .42)]); a.lathe("plastic", (.92, .24, .03), [(.0715, .42), (.028, .69), (.026, .71), (0, .71)]); a.hit("cyl", 0, 0, 0, .7, .15)
@asset
def drum(a): z = [.0, .09, .30, .46, .62, .78, .93]; a.lathe("rubber", (.03, .03, .03), [(0, 0), (.33, 0), (.32, .07), (.26, .09)]); [a.lathe("plastic", c, [(.262 - .06 * z0, z0), (.268 - .06 * z0, z0 + .012), (.268 - .06 * z1, z1 - .012), (.262 - .06 * z1, z1)]) for z0, z1, c in zip(z[1:-1], z[2:], [(.92, .26, .03), WHT, (.92, .26, .03), WHT, (.92, .26, .03)])]; a.lathe("plastic", (.92, .26, .03), [(.205, .93), (.18, .97), (.0, .98)]); a.box("plastic", (.92, .26, .03), (0, 0, 1.0), (.2, .03, .07), .012, lod=1); a.hit("cyl", 0, 0, 0, 1, .27)
@asset
def barricade(a):
    for x in (-.52, .52): a.tube("galv", GALV, [(x, -.28, 0), (x, 0, 1.05), (x, .28, 0)], .02, n=5)
    for z, y in ((.82, .075), (.45, .17)): [a.box("plastic", (.92, .30, .03) if i % 2 else WHT, (-.52 + i * .13 + .0, y, z), (.131, .02, .2), .002) for i in range(9)]
    a.lens("amber", (-.45, .06, 1.12), .06); a.box("plastic", (.8, .5, .05), (-.45, .03, 1.1), (.13, .05, .16), .01, lod=1); a.hit("box", 0, 0, .5, 1.2, .5, 1.05)
@asset
def scaffold_bay(a, w=2.4, d=1.6, h=2.7):  # sidewalk shed module; repeat along x every w
    c = (.33, .35, .35); [a.cyl("galv", c, x, y, 0, h, .038) for x in (-w / 2,) for y in (-d / 2, d / 2)]; [a.box("wood", (.35, .27, .18), (-w / 2, y, .02), (.24, .24, .04), .004, lod=1) for y in (-d / 2, d / 2)]; [a.tube("galv", c, [(-w / 2, y, h - .75), (w / 2, y, h - .05)], .02, lod=1, n=5) for y in (-d / 2,)]; [a.box("iron", (.18, .19, .2), (0, y, h + .07), (w, .09, .16), .006) for y in (-d / 2, d / 2)]; [a.box("wood", (.48, .37, .24), (0, -d / 2 + (i + .5) * d / 6, h + .18), (w - .008, d / 6 - .008, .045), .004) for i in range(6)]
    a.box("wood", (.04, .15, .10), (0, d / 2 + .06, h + .62), (w - .01, .02, .95), .003); a.box("wood", (.04, .15, .10), (0, d / 2 + .045, h + .2), (w, .05, .09), .004, lod=1); a.lens("lamp", (0, 0, h - .03), .07, rot(0, -90)); a.hit("cyl", -w / 2, -d / 2, 0, h, .05); a.hit("cyl", -w / 2, d / 2, 0, h, .05)
@asset
def utility_pole(a, H=11.5, transformer=True, col=(.36, .27, .19)):
    a.lathe("wood", col, [(0, -.3), (.165, -.3), (.15, 1), (.105, H), (0, H + .02)]); a.box("wood", col, (0, .11, H - .5), (2.4, .10, .12), .008); [a.tube("galv", GALV, [(x, .12, H - .52), (0, .11, H - 1.15)], .014, lod=1, n=4) for x in (-.7, .7)]
    [a.lathe("plastic", (.30, .17, .12), [(.012, 0), (.012, .1), (.05, .11), (.03, .14), (.055, .15), (.03, .2), (0, .21)], (x, .11, H - .44), lod=1, n=8) for x in (-1.1, -.6, .6, 1.1)]
    if transformer: a.lathe("galv", (.50, .52, .53), [(0, 0), (.24, 0), (.25, .04), (.25, .82), (.27, .84), (.2, .92), (0, .94)], (0, -.40, H - 2.5)); [a.lathe("plastic", (.30, .17, .12), [(0, 0), (.05, 0), (.03, .08), (.05, .1), (.02, .25), (0, .25)], (x, -.4, H - 1.6), lod=1, n=8) for x in (-.1, .1)]; [a.box("galv", GALV, (0, -.17, H - z), (.1, .2, .06), .004, lod=1) for z in (1.75, 2.3)]
    a.tube("plastic", BLK, [(.16, 0, 0), (.15, 0, 2.6), (.13, .02, H - 2.2)], .022, lod=1, n=5); a.box("alu", ALU, (0, .15, 1.65), (.1, .003, .16), .001, lod=0); a.hit("cyl", 0, 0, 0, H, .17)
@asset
def billboard(a, face="ad_wide_a", H=9.):
    a.lathe("galv", (.38, .39, .40), [(0, -.2), (.45, -.2), (.45, H), (0, H)]); a.box("iron", (.25, .26, .27), (0, 0, H + .1), (12., .4, .4), .02); a.box("iron", (.2, .2, .21), (0, 0, H + 2.5), (14.9, .5, 4.6), .03); a.plate(face, (0, .27, H + 2.5), cls="sign"); a.box("galv", GALV, (0, 1.05, H + .12), (14.6, .7, .04), .01, lod=1); [(a.tube("galv", GALV, [(x, .3, H + .1), (x, 1.9, H + .15)], .03, lod=1, n=4), a.box("alu", ALU, (x, 1.95, H + .2), (.5, .2, .14), .02, rot(0, 30), lod=1)) for x in (-5, -1.7, 1.7, 5)]; a.hit("cyl", 0, 0, 0, H, .45)
@asset
def gantry(a, span=18., H=6.2, faces=("us_gantry_a", "us_gantry_b")):  # span along +x from the origin
    [a.tube("galv", GALV, [(x, 0, -.1), (x, 0, H + 2.9)], .16) for x in (0, span)]; n = int(span / 1.5)
    for y, z in ((-.35, H + 1.), (.35, H + 1.), (-.35, H + 2.1), (.35, H + 2.1)): a.tube("galv", GALV, [(0, y, z), (span, y, z)], .06, n=6)
    for i in range(n): x0, x1 = span * i / n, span * (i + 1) / n; z0, z1 = (H + 1, H + 2.1) if i % 2 else (H + 2.1, H + 1); [a.tube("galv", GALV, [(x0, y, z0), (x1, y, z1)], .03, lod=1, n=4) for y in (-.35, .35)]; a.tube("galv", GALV, [(x0, -.35, z0), (x0, .35, z0)], .03, lod=0, n=4)
    [a.plate(f, (span * (k + .5) / len(faces), .52, H + 1.45)) for k, f in enumerate(faces)]; [a.box("concrete", CONC, (x, 0, .35), (.9, .9, .9), .04) for x in (0, span)]; [a.hit("box", x, 0, 2, .9, .9, 4) for x in (0, span)]
@asset
def jersey(a, L=3.05, h=.81):
    pr = [(.305, 0), (.305, .075), (.18, .33), (.085, h - .02), (.065, h)]; Y = [(-y, z) for y, z in pr] + [(y, z) for y, z in pr[::-1]]; P, N, U, T = [], [], [], []
    for (y0, z0), (y1, z1) in zip(Y[:-1], Y[1:]): n = np.array([0, -(z1 - z0), y1 - y0]); n = n / np.linalg.norm(n); k = len(P); P += [(-L / 2 + .012, y0, z0), (L / 2 - .012, y0, z0), (L / 2 - .012, y1, z1), (-L / 2 + .012, y1, z1)]; N += [n] * 4; U += [(0, z0 + abs(y0)), (L, z0 + abs(y0)), (L, z1 + abs(y1)), (0, z1 + abs(y1))]; T += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    a.add((np.array(P, float), np.array(N), np.array(U, float), np.array(T)), "concrete", CONC)
    for sg in (-1, 1): Q = np.array([(sg * (L / 2 - .012), y, z) for y, z in Y]); a.add((Q, np.tile([sg, 0, 0.], (len(Q), 1)), Q[:, 1:], np.array([(0, i, i + 1) for i in range(1, len(Q) - 1)])), "concrete", CONC)
    a.hit("box", 0, 0, h / 2, L, .5, h)
@asset
def balustrade(a, L=3.0, h=1.07, col=(.74, .71, .64)):  # causeway parapet with openings
    a.box("concrete", col, (0, 0, .2), (L, .34, .44), .02); a.box("concrete", col, (0, 0, h - .1), (L, .34, .2), .03); [a.box("concrete", col, (-L / 2 + (i + .5) * L / 5, 0, .64), (.24, .25, .5), .025) for i in range(5)]; a.hit("box", 0, 0, h / 2, L, .34, h)
GREY = (.40, .365, .315)      # timber after twenty summers
def rail(a, x0, x1, h, lap=.15, lift=None):
    """W-shaped steel rail 31 cm high facing +y; lift(x) bends it toward the ground or away from the road: (dy, dz)."""
    y = [0, .02, .072, .083, .072, .012, 0, .012, .072, .083, .072, .02, 0]; z = np.linspace(-.156, .156, 13); s = [0, 3, 6, 9, 12] if a.q == 1 else [0, 6, 12] if a.q == 2 else range(13); y, z = np.array(y)[s], z[s]; dy, dz = np.gradient(y), np.gradient(z); m = np.hypot(dy, dz); X = [x0 - lap, x1] if lift is None else np.linspace(x0, x1, 5); P, N, U, T = [], [], [], []; k = len(y)
    for x in X: b0, c0 = lift(x) if lift else (0, 0); P += [(x, .11 + b + b0, h - .156 + c + c0) for b, c in zip(y, z)]; N += [(0, v / q, -u / q) for u, v, q in zip(dy, dz, m)]; U += [(x, c) for c in z]
    for e in range(len(X) - 1): T += [(e * k + i, e * k + i + 1, e * k + k + i + 1) for i in range(k - 1)] + [(e * k + i, e * k + k + i + 1, e * k + k + i) for i in range(k - 1)]
    P, N, U, T = map(np.array, (P, N, U, T)); a.add((P, N, U, T), "galv", GALV); a.add((P - [0, .004, 0], -N, U, T), "galv", GALV)
def rail_post(a, x, h, post, dy=0., dz=0.):
    if post == "wood": a.box("wood", GREY, (x, .02 + dy, h - .16 + dz), (.15, .18, .36), .008, lod=1); a.box("wood", tuple(c * .92 for c in GREY), (x, -.165 + dy, (h + dz) / 2 - .06), (.18, .19, h + dz + .16), .012)
    else: a.box("galv", GALV, (x, .06 + dy, h - .16 + dz), (.10, .10, .34), 0, lod=1); [a.box("galv", tuple(c * .92 for c in GALV), (x, -.05 + k + dy, (h + dz) / 2 - .1), (.10, .008, h + dz + .1), 0, lod=1) for k in (-.07, .07)]; a.box("galv", tuple(c * .88 for c in GALV), (x, -.05 + dy, (h + dz) / 2 - .1), (.008 if a.q < 2 else .08, .14, h + dz + .1), 0)
@asset
def wbeam(a, L=3.81, h=.74, post="galv"):  # rail faces the road (+y); the lap of each joint lies toward -x
    rail(a, -L / 2, L / 2, h); [rail_post(a, x, h, post) for x in (-L / 4, L / 4)]; [a.lathe("galv", (.40, .39, .37), [(0, 0), (.018, 0), (.014, .012), (0, .014)], (-L / 2 + sx, .125, h - .156 + sz), rot(0, -90), lod=0, n=6) for sx in (.02, -.1) for sz in (-.1, .1)]; [a.lathe("galv", (.36, .33, .30), [(0, 0), (.02, 0), (.014, .012), (0, .014)], (x, .118, h - .156), rot(0, -90), lod=0, n=6) for x in (-L / 4, L / 4)]; a.box("plastic", (.9, .6, .06), (L / 4, .2, h - .156), (.008, .06, .08), 0, lod=0); a.hit("box", 0, .0, h / 2, L, .3, h)
def wbeam_end(a, side=1, L=3.4, h=.74, post="galv"):
    """Start of a rail on the approach: the last posts, the rail turned out a little, a square impact head with a striped marker looking at the traffic. Runs from the origin toward side * x."""
    out = lambda x: (-.28 * (abs(x) / L) ** 2, -.02 * abs(x) / L); rail(a, *((0, L) if side > 0 else (-L, 0)), h, lift=out); [rail_post(a, side * x, h, post, *out(x)) for x in (.95, 2.6)]; x, (dy, dz) = side * (L + .17), out(L)
    a.box("galv", (.50, .51, .51), (x - side * .3, .10 + dy, h - .16 + dz), (.62, .16, .40), .01, lod=1); a.box("galv", (.55, .56, .56), (x, .11 + dy, h - .16 + dz), (.10, .36, .50), .012); a.plate("us_object", (x + side * .056, .11 + dy, h - .16 + dz), rot(-90 * side), scale=.55); a.hit("box", side * L / 2, -.1, h / 2, L, .5, h)
@asset
def wbeam_far(a, L=15.24, h=.74):  # four pieces of rail for tiles beyond 170 m
    q, a.q = a.q, 2; rail(a, -L / 2, L / 2, h, 0.); a.q = q
    for x in (np.arange(8) - 3.5) * 1.905: P = np.array([(x - .07, -.05, 0), (x + .07, -.05, 0), (x + .07, -.05, h - .25), (x - .07, -.05, h - .25)]); T = np.array([(0, 1, 2), (0, 2, 3)]); [a.add((P, np.tile([0, k, 0], (4, 1)), P[:, [0, 2]], T), "galv", tuple(c * .7 for c in GALV)) for k in (1., -1.)]
    a.hit("box", 0, 0, h / 2, L, .3, h)
def fshape(a, L, h, half=(.30, .30, .17, .095, .085), col=(.64, .62, .57)):
    """Cast barrier, the same on both sides: foot, two slopes, a small bevel at the top."""
    z = (-.12, .075, .33, h - .02, h); Y = [(-y, q) for y, q in zip(half, z)] + [(y, q) for y, q in zip(half[::-1], z[::-1])]; P, N, U, T = [], [], [], []; d = 0.
    for (y0, z0), (y1, z1) in zip(Y[:-1], Y[1:]):
        n = np.array([0, -(z1 - z0), y1 - y0]); q = np.linalg.norm(n); n = n / q; k = len(P); P += [(-L / 2, y0, z0), (L / 2, y0, z0), (L / 2, y1, z1), (-L / 2, y1, z1)]; N += [n] * 4; U += [(0, d), (L, d), (L, d + q), (0, d + q)]; T += [(k, k + 1, k + 2), (k, k + 2, k + 3)]; d += q
    a.add((np.array(P, float), np.array(N), np.array(U, float), np.array(T)), "concrete", col); return Y
@asset
def barrier_median(a, L=6.1, h=.97):  # concrete between two carriageways where there is no room for grass
    Y = fshape(a, L, h)
    if a.q == 0: a.box("concrete", (.30, .29, .27), (L / 2, 0, h / 2 - .02), (.012, .205, h + .045), 0); [a.box("plastic", (.9, .6, .06) if s > 0 else (.85, .85, .82), (0, s * .045, h + .045), (.006, .07, .09), 0) for s in (-1, 1)]      # joint, small reflectors for both directions
    for s in (-1, 1): Q = np.array([(s * L / 2, y, z) for y, z in Y]); a.add((Q, np.tile([s, 0, 0.], (len(Q), 1)), Q[:, 1:], np.array([(0, i, i + 1) for i in range(1, len(Q) - 1)])), "concrete", CONC, lod=1)
    a.hit("box", 0, 0, h / 2, L, .6, h)
@asset
def barrier_median_far(a, L=24.4, h=.97): fshape(a, L, h, (.30, .24, .17, .095, .085)); a.hit("box", 0, 0, h / 2, L, .6, h)
@asset
def sand_barrels(a):  # crash cushion before the end of a concrete barrier: yellow drums with black lids, from the origin toward +x
    for x, y, h in ((.5, 0, .92), (1.5, -.42, .92), (1.5, .42, .92), (2.5, -.42, .92), (2.5, .42, .92), (3.5, 0, .92)): a.lathe("plastic", (.86, .62, .05), [(0, 0), (.36, 0), (.385, .30), (.395, .32), (.40, h - .09), (.43, h - .08), (.43, h - .03)], (x, y, 0), n=(18, 10, 7)[a.q]); a.lathe("plastic", (.05, .05, .05), [(.43, h - .03), (.41, h), (.2, h + .025), (0, h + .03)], (x, y, 0), n=(18, 10, 7)[a.q])
    a.hit("box", 2, 0, .46, 3.8, 1.6, .9)
@asset
def lamp_causeway(a, H=10.6, reach=3.3, col=(.60, .615, .62)):  # plain galvanised pole, one thin curved arm, far apart (Runtime/recon/FACTS_miami.md)
    base(a, .115, .36, c=col); a.lathe("galv", col, [(0, .06), (.118, .06), (.118, .1), (.106, .13), (.052, H), (0, H + .05)], slim=True); a.box("galv", tuple(c * .9 for c in col), (0, -.112, .6), (.09, .02, .22), .008, lod=1); a.box("alu", (.85, .85, .82), (0, .098, 1.7), (.06, .004, .16), .001, lod=0); cobra(a, H - .12, reach, col, r=(.040, .024)); a.lathe("galv", col, [(.056, H - .68), (.066, H - .68), (.066, H - .55), (.056, H - .55)], lod=0, n=10); a.hit("cyl", 0, 0, 0, H, .12)
def panels(a, faces, x, y, z0, lod=2):
    """Guide signs side by side with their feet at z0, uprights behind, centred on x."""
    W = [SIGN[f]["size"] for f in faces]; gap = .5; u = x + (sum(w for w, _ in W) + gap * (len(W) - 1)) / 2      # +x is the left of the reader
    for f, (w, h) in zip(faces, W):
        c = u - w / 2; a.plate(f, (c, y, z0 + h / 2)); u -= w + gap; [a.box("alu", ALU, (c + k * w * .3, y - .07, z0 + h / 2 + .1), (.08, .12, h + .5), 0, lod=1) for k in (-1, 1)]; [a.box("alu", (.52, .53, .54), (c, y - .02, z0 + h * k), (w, .035, .05), 0, lod=0) for k in (.12, .5, .88)]
def lattice(a, x0, x1, ys, zs, r=.055, web=.026, step=1.35):
    """Box truss of steel tube along x."""
    n = max(3, int(round(abs(x1 - x0) / step))); X = np.linspace(x0, x1, n + 1); k = (7, 5, 3)[a.q]; [a.tube("galv", GALV, [(x0, y, z), (x1, y, z)], r, n=max(4, k)) for y in ys for z in zs]
    for i in range(n):
        u, v = (zs if i % 2 else zs[::-1]); [a.tube("galv", GALV, [(X[i], y, u), (X[i + 1], y, v)], web, n=max(3, k - 2), cap=False) for y in (ys if a.q < 2 else ys[-1:])]
        if a.q < 2: [a.tube("galv", GALV, [(X[i], ys[0] if i % 2 else ys[1], z), (X[i + 1], ys[1] if i % 2 else ys[0], z)], web * .8, lod=1, n=max(3, k - 3), cap=False) for z in zs]
def gantry_road(a, span=18., faces=("us_guide_a", "us_guide_b"), clear=5.5):  # over a whole carriageway; right post at the origin, the other at +x
    zt = clear + .55; Z, D = (zt, zt + 1.5), (-.62, .62)
    for x in (0, span): [a.lathe("galv", GALV, [(0, .5), (.13, .5), (.13, Z[1] + .15), (0, Z[1] + .2)], (x, y, 0), n=(14, 8, 5)[a.q], slim=True) for y in D]; m = 5; q = np.linspace(.8, Z[0], m + 1); [a.tube("galv", GALV, [(x, D[i % 2], q[i]), (x, D[1 - i % 2], q[i + 1])], .035, lod=1, n=5) for i in range(m)]; a.box("concrete", CONC, (x, 0, .2), (.75, 1.9, .75), .03); a.hit("box", x, 0, 2, .75, 1.9, 4)
    lattice(a, 0, span, D, Z); panels(a, faces, span * .46, D[1] + .24, clear)
@asset
def sign_cantilever(a, faces=("us_guide_g",), reach=8.4, clear=5.5):  # one post behind the barrier, two arms over the right lanes
    zt = clear + .7; Z = (zt, zt + 1.35); a.lathe("galv", GALV, [(0, .3), (.21, .3), (.17, Z[1] + .5), (0, Z[1] + .55)], n=(18, 10, 6)[a.q], slim=True); a.box("concrete", CONC, (0, 0, .1), (1.0, 1.0, .5), .03); a.box("galv", GALV, (0, 0, .36), (.62, .62, .04), 0, lod=1); bolts(a, .27, .38, 8, .02)
    lattice(a, .15, reach, (-.18, .18), Z, .06, .028, 1.3); w = SIGN[faces[0]]["size"][0]; panels(a, faces, reach - w / 2 - .1, .45, clear); a.hit("cyl", 0, 0, 0, Z[1], .24)
# overhead lines: every pole carries its wires at the same places, so any two poles fit together. WIRES: (toward the road, height, radius, sag at mid span)
WIRES = ((-1.02, 11.36, .008, .42), (.46, 11.36, .008, .40), (1.02, 11.36, .008, .44), (.16, 9.75, .009, .52), (.20, 7.30, .026, .66), (.22, 6.92, .018, .80), (.21, 6.62, .032, .74))
def insulator(a, y, z): a.lathe("plastic", (.36, .37, .38), [(.014, 0), (.014, .06), (.05, .07), (.03, .10), (.055, .11), (.03, .15), (.045, .16), (.02, .2), (0, .2)], (0, y, z), lod=1, n=(10, 7, 5)[a.q])
def line_gear(a, face, wood):
    """Cross arm toward the road, insulators, brackets of the lower cables, the riser on the pole."""
    a.box("wood" if wood else "galv", GREY if wood else GALV, (.10, 0, 11.12), (.09, 2.35, .11), .006); [a.tube("galv", GALV, [(.12, y, 11.08), (.10, 0, 10.45)], .012, lod=1, n=4) for y in (-.75, .75)]; [insulator(a, y, 11.17) for y, *_ in WIRES[:3]]
    for y, z, *_ in WIRES[3:]: a.box("galv", GALV, (0, y - .05, z), (.05, .16, .05), 0, lod=1)
    a.tube("plastic", (.07, .07, .07), [(-face, -.05, 0), (-face, -.05, 3.2), (-face * .85, 0, 6.8)], .024, lod=1, n=5); a.box("galv", (.62, .63, .62), (.0, .26, 6.62), (.55, .13, .15), .04, lod=1); a.box("alu", ALU, (0, face + .004, 1.8), (.06, .004, .14), 0, lod=0)
@asset
def line_pole_wood(a, H=11.35, can=False):
    a.lathe("wood", GREY, [(0, -.2), (.165, -.2), (.155, 1), (.105, H), (0, H + .03)], slim=True); line_gear(a, .155, True)
    if can: a.lathe("galv", (.56, .575, .58), [(0, 0), (.22, 0), (.235, .04), (.235, .80), (.25, .82), (.19, .89), (0, .92)], (0, -.42, 8.55), n=(18, 10, 7)[a.q]); [a.lathe("plastic", (.33, .34, .35), [(0, 0), (.045, 0), (.03, .07), (.05, .09), (.02, .24), (0, .24)], (x, -.42, 9.43), lod=1, n=8) for x in (-.09, .09)]; [a.box("galv", GALV, (0, -.17, z), (.1, .2, .06), .004, lod=1) for z in (8.75, 9.2)]; a.tube("plastic", BLK, [(.09, -.42, 9.66), (.05, -.2, 10.4), (.02, .46, 11.3)], .009, lod=1, n=4)
    a.hit("cyl", 0, 0, 0, H, .17)
variant("line_pole_can", line_pole_wood, can=True)
@asset
def line_pole_square(a, H=11.35):  # square tapered concrete pole, the usual one on Miami's wider streets
    w0, w1 = .17, .10; q = [(s * w, t * w, z) for z, w in ((-.2, w0), (H, w1)) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; P, N, T = [], [], []
    for i in range(4): j = (i + 1) % 4; n = np.array([(0, -1, .01), (1, 0, .01), (0, 1, .01), (-1, 0, .01)][i], float); k = len(P); P += [q[i], q[j], q[4 + j], q[4 + i]]; N += [n] * 4; T += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    P = np.array(P); a.add((P, np.array(N), np.c_[P[:, 0] + P[:, 1], P[:, 2]], np.array(T)), "concrete", (.60, .585, .545)); a.box("concrete", (.58, .57, .53), (0, 0, H + .01), (.21, .21, .03), .004); line_gear(a, .15, False); a.hit("cyl", 0, 0, 0, H, .18)
@asset
def wire_span(a):
    """The lines between two poles, one unit long toward +x; street_tile.gd stretches it to the distance (the scale of the row)."""
    m = (12, 8, 5)[a.q]; t = np.linspace(0, 1, m + 1)
    for i, (y, z, r, sag) in enumerate(WIRES if a.q < 2 else WIRES[:3] + WIRES[4:6]): a.tube("rubber", (.10, .10, .105) if i < 4 else (.035, .035, .037), [(x, y, z - 4 * sag * x * (1 - x)) for x in t], r, n=3, cap=False)
    # the frame of a tube bends with its slope, which stretching would exaggerate: all offsets lie across the line
    V = a.V; [v.__setitem__((slice(None), 0), np.round(v[:, 0] * m) / m) for v in V]; [v.__setitem__((slice(None), 3), 0) for v in V]
@asset
def fence_picket(a, L=2.4, h=1.5, col=BLK): [a.box("paint", col, (0, 0, z), (L, .035, .035), .003) for z in (.12, h - .18)]; [a.box("paint", col, (-L / 2 + .05 + i * .1, 0, h / 2 + .02), (.016, .016, h - .04), 0) for i in range(int(L / .1)) if a.q < 2 or i % 2 == 0]; a.box("paint", col, (-L / 2, 0, h / 2), (.06, .06, h + .06), .006); a.hit("box", 0, 0, h / 2, L, .06, h)
@asset
def guard_pipe(a, L=2.0, h=.8, col=WHT): [a.tube("paint", col, [(-L / 2, 0, z), (L / 2, 0, z)], .024, n=6) for z in (.3, .54, h)]; a.cyl("paint", col, -L / 2, 0, -.05, h + .1, .036); a.hit("box", 0, 0, .4, L, .06, h)
@asset
def parapet_stone(a, L=2.5, h=.85, col=(.62, .56, .46)): a.box("concrete", col, (0, 0, h / 2 - .1), (L, .42, h + .1), .03); a.box("concrete", tuple(c * 1.1 for c in col), (0, 0, h), (L, .5, .1), .03); a.hit("box", 0, 0, h / 2, L, .45, h)
@asset
def edge_post(a, col=WHT, band=BLK, refl=(.95, .55, .08)): a.box("plastic", col, (0, 0, .5), (.12, .05, 1.0), .02); a.box("plastic", band, (0, 0, .80), (.123, .053, .22), .02, rot(0, 0, 0)); a.box("plastic", refl, (0, .027, .80), (.05, .006, .16), .003); a.box("plastic", refl, (0, -.027, .80), (.05, .006, .16), .003)
variant("edge_post_yellow", edge_post, col=(.88, .66, .06), band=(.88, .66, .06), refl=(.92, .92, .9))
@asset
def snow_pole(a, h=2.4): a.cyl("plastic", (.93, .32, .04), 0, 0, -.1, h, .02, .016, n=8); a.cyl("plastic", WHT, 0, 0, h - .5, h - .3, .022, n=8)
@asset
def mirror_convex(a): a.cyl("paint", (.90, .36, .05), 0, 0, -.05, 2.7, .038); a.lathe("paint", (.90, .36, .05), [(0, 0), (.42, 0), (.43, .03), (.40, .05)], (0, .08, 2.45), rot(0, -90)); a.lathe("alu", (.86, .88, .89), [(.40, .045), (.3, .085), (.15, .11), (0, .118)], (0, .08, 2.45), rot(0, -90)); a.hit("cyl", 0, 0, 0, 2.7, .05)
@asset
def pole_concrete(a, H=11.): # Japanese distribution pole
    c = (.55, .54, .51); a.lathe("concrete", c, [(0, -.2), (.17, -.2), (.1, H), (0, H)]); [a.box("galv", GALV, (0, .1, H - z), (1.7, .075, .075), .004) for z in (.3, .9, 2.4)]; [a.lathe("plastic", WHT, [(.02, 0), (.05, .02), (.03, .05), (.055, .07), (.02, .13), (0, .13)], (x, .1, H - z + .04), lod=1, n=8) for z in (.3, .9) for x in (-.75, -.3, .3, .75)]; [a.lathe("galv", (.56, .58, .58), [(0, 0), (.25, 0), (.25, .7), (.2, .76), (0, .78)], (x, -.32, H - 2.5)) for x in (-.33, .33)]; a.lathe("plastic", YEL, [(.166, .5), (.17, .5), (.167, 2.), (.163, 2.)], lod=1); [a.tube("galv", GALV, [(-.1, 0, z), (-.26, 0, z)], .009, lod=0, n=4) for z in np.arange(2.4, 7, .45)]; a.box("alu", ALU, (.05, .17, 4.0), (.28, .16, .4), .02, lod=1); a.hit("cyl", 0, 0, 0, H, .18)
@asset
def vending(a, col=(.86, .86, .84)): a.box("paint", col, (0, 0, .95), (1.0, .72, 1.82), .02); a.box("glass", (.75, .8, .82), (0, .362, 1.32), (.86, .012, .86), .004); [a.box("plastic", c, (-.36 + (i % 8) * .103, .366, 1.02 + (i // 8) * .28), (.055, .02, .15), .01, lod=1) for i, c in enumerate([(.7, .1, .08), (.1, .3, .6), (.8, .6, .1), (.1, .45, .25), (.85, .85, .8), (.35, .18, .1), (.8, .35, .1), (.15, .15, .2)] * 3)]; a.lens("screen", (0, .373, 1.79), 0, None, (.86, .06)); a.box("iron", BLK, (0, .365, .34), (.62, .02, .2), .01, lod=1); a.box("alu", ALU, (.33, .37, .74), (.16, .02, .3), .006, lod=1); a.hit("box", 0, 0, .95, 1, .72, 1.85)
@asset
def kiosk_screen(a): a.box("alu", (.22, .23, .24), (0, 0, 1.45), (.28, .9, 2.9), .03); a.plate("ad_tall_a", (.145, 0, 1.75), rot(-90), scale=.66); a.plate("ad_tall_b", (-.145, 0, 1.75), rot(90), scale=.66); a.box("alu", ALU, (0, .455, 1.2), (.2, .01, .5), .004, lod=1); a.hit("box", 0, 0, 1.45, .28, .9, 2.9)
@asset
def shed_newsstand(a): a.box("alu", (.30, .32, .33), (0, 0, 1.3), (3.4, 1.5, 2.6), .03); a.box("alu", (.25, .26, .27), (0, .25, 2.68), (3.7, 2.2, .1), .02); a.box("iron", (.08, .08, .08), (0, .752, 1.45), (2.2, .02, 1.2), .004); [a.box("plastic", [(.45, .22, .18), (.62, .60, .55), (.22, .28, .36), (.55, .48, .30), (.70, .68, .64), (.30, .34, .28), (.16, .15, .16)][(i * 5 + j * 3 + i * j) % 7], (-.98 + i * .115, .775, 1.0 + j * .25), (.1, .012, .17 + .04 * ((i * 3 + j) % 3)), .002, lod=1) for i in range(18) for j in range(4)]; a.box("alu", ALU, (0, .95, .86), (2.3, .42, .05), .01); a.hit("box", 0, 0, 1.3, 3.4, 1.5, 2.6)
@asset
def trash_bags(a):
    r = np.random.default_rng(3)
    for i in range(6 if a.q == 0 else 4): x, y, s = r.uniform(-.6, .6), r.uniform(-.22, .22), r.uniform(.8, 1.15); a.add(lathe([(0, 0), (.24, .01), (.30, .14), (.27, .32), (.13, .46), (.04, .52), (.07, .60), (0, .59)], a.seg), "plastic", (.03, .03, .035) if i % 3 else (.72, .74, .76), (x, y, .0 if i < 4 else .3), rot(r.uniform(0, 360), r.uniform(-14, 14), r.uniform(-14, 14)) @ np.diag([s, s * .85, s * .9]))
    a.hit("box", 0, 0, .3, 1.6, .9, .6)
@asset
def sandwich_board(a): [a.box("wood", (.07, .07, .075), (0, sg * .17, .5), (.6, .025, 1.0), .006, rot(0, sg * 13)) for sg in (-1, 1)]; [a.box("wood", WOOD, (x, sg * .19, .5), (.04, .03, 1.02), .005, rot(0, sg * 13), lod=1) for sg in (-1, 1) for x in (-.29, .29)]
@asset
def stud(a, col=(.90, .62, .06)): a.box("plastic", col, (0, 0, .008), (.10, .10, .02), .008); a.box("plastic", tuple(min(1, c * 1.15) for c in col), (0, .038, .012), (.085, .02, .012), .003, rot(0, -40), lod=0)
@asset
def hump_zebra(a):
    """Lane separator of recycled rubber, 82 x 21 x 13 cm, black with white bands (Ocean Drive's cycle track). Long axis along the lane."""
    k = (9, 5, 3)[a.q]; e = np.array([-.41, -.385, -.33, -.27, -.19, -.13, -.04, .04, .13, .19, .27, .33, .385, .41]) if a.q < 2 else np.array([-.41, -.33, -.27, -.19, -.13, -.04, .04, .13, .19, .27, .33, .41])
    t = np.linspace(0, pi, k); f = lambda y: np.sqrt(max(0., 1 - abs(y / .41) ** 2.6)); S = lambda y: np.c_[.105 * np.cos(t) * (.55 + .45 * f(y)) * min(1, f(y) * 1.6), np.full(k, y) + .035 * np.cos(t) * f(y), .13 * np.sin(t) * f(y)]
    for i, (p, q) in enumerate(zip(e, e[1:])):
        P = np.vstack([S(p), S(q)]); N = np.vstack([np.c_[np.cos(t), np.full(k, y * 1.1), np.sin(t) * .9 + .12] for y in (p, q)]); N /= np.linalg.norm(N, axis=1, keepdims=True); m = (p + q) / 2; white = any(abs(abs(m) - w) < .02 for w in (.0, .16, .30))
        a.add((P, N, P[:, :2], np.array([v for j in range(k - 1) for v in ((j, j + 1, k + j + 1), (j, k + j + 1, k + j))])), "rubber", (.62, .62, .60) if white else (.05, .05, .05))
@asset
def stud_scar(a):  # glue rounds of lost studs, flat on the road
    r = np.random.default_rng(5)
    for i in range(3): x, y, q = r.uniform(-.11, .11), -.16 + i * .15 + r.uniform(-.03, .03), r.uniform(.05, .075); n = 14 if a.q == 0 else 8; t = 2 * pi * np.arange(n) / n; rr = q * (1 + .16 * np.sin(t * 2 + i) + .10 * np.sin(t * 5 + 2 * i)); P = np.c_[x + rr * np.cos(t), y + rr * np.sin(t), np.full(n, .003 + i * .0004)]; a.add((P, np.tile([0, 0, 1.], (n, 1)), P[:, :2], np.array([(0, k, k + 1) for k in range(1, n - 1)])), "rubber", (.10, .10, .10))
@asset
def leaf_litter(a, n=46, cols=((.33, .24, .12), (.44, .33, .15), (.24, .25, .10), (.38, .20, .10))):
    r = np.random.default_rng(9); P, T, C = [], [], []
    for i in range(n if a.q == 0 else n // 2):
        d, t, y, L, w = abs(r.normal(0, .55)), r.uniform(0, 2 * pi), r.uniform(0, 2 * pi), r.uniform(.05, .11), r.uniform(.018, .04); c = np.array([d * cos(t) * 1.5, d * sin(t) * .6, r.uniform(.003, .012)]); u, v = np.array([cos(y), sin(y), 0]), np.array([-sin(y), cos(y), 0]); h = r.uniform(.0, .018)
        a.add((np.array([c - u * L / 2, c + v * w / 2 + [0, 0, h], c + u * L / 2, c - v * w / 2 + [0, 0, h * .6]]), np.tile([0, 0, 1.], (4, 1)), np.zeros((4, 2)), np.array([(0, 1, 2), (0, 2, 3)])), "wood", cols[r.integers(len(cols))])
variant("stud_white", stud, col=(.86, .86, .84))
for n, f in dict(speed_25=["us_speed_25"], speed_30=["us_speed_30"], speed_35=["us_speed_35"], speed_45=["us_speed_45"], one_hour=["us_one_hour", "us_tow"], no_parking=["us_no_parking"], one_way=["us_one_way"], bus=["us_bus"], stop=["us_stop"], ped=["us_ped"], signal=["us_signal_ahead"], merge=["us_merge"], right_only=["us_right_turn_only"], work=["us_work"], yield_=["us_yield"], no_entry=["us_no_entry"], chevron=["chevron_y"], speed_55=["us_speed_55"], mile=["us_mile_5"], bridge=["us_bridge"], no_stop=["us_no_stop"]).items(): variant("sign_us_" + n.strip("_"), polesign, faces=f)
for n in ("eu_speed_30", "eu_speed_50", "eu_speed_60", "eu_speed_80", "eu_speed_90", "eu_no_entry", "eu_no_parking", "eu_keep_right", "eu_curve", "eu_ped", "eu_rockfall", "eu_priority", "eu_crossing", "chevron", "jp_stop", "jp_speed_40", "jp_speed_60"): variant("sign_" + n, polesign, faces=[n], pole="round", h=1.0 if n == "chevron" else 2.1)
for i, j in ((0, 6), (2, 3), (4, 7), (9, 5)): variant(f"street_names_{i}", (lambda a, i=i, j=j: (polesign(a, ["us_stop"], pole="round"), a.plate(f"blade_{i:02d}", (0, -.045, 3.06), scale=.5), a.plate(f"blade_{j:02d}", (0, -.045, 3.29), rot(90), scale=.5), a.plate(f"blade_{j:02d}", (-.012, -.045, 3.29), rot(-90), scale=.5), a.plate(f"blade_{i:02d}", (0, -.057, 3.06), rot(180), scale=.5))))
variant("signal_mast_short", signal_mast, arm=6., heads=(5.4,), blade="blade_05"); variant("signal_mast_long", signal_mast, arm=13.5, heads=(4.6, 8.4, 12.8), blade="blade_01", H=6.4, curve=.6); variant("signal_mast_lamp", signal_mast, lamp=True, sign="us_no_left"); variant("signal_mast_eu", signal_mast, arm=6.5, heads=(6.1,), blade=None, horiz=False, col=(.50, .52, .52)); variant("signal_mast_jp", signal_mast, arm=-5.2, heads=(-4.2,), blade=None, H=5.6, col=(.62, .62, .60), hcol=(.62, .62, .60), curve=.1); variant("signal_post_yellow", signal_post, hcol=YEL, col=(.12, .13, .13)); variant("lamp_highway", lamp_double, H=15.5); variant("lamp_black", lamp_cobra, H=8.5, reach=1.8, col=BRZ); variant("lamp_ny", lamp_cobra, H=9.1, reach=2.4, col=(.46, .47, .47)); variant("billboard_b", billboard, face="ad_wide_b"); variant("bench_concrete", bench, back=False, w=1.5, col=(.55, .50, .42)); variant("wbeam_wood", wbeam, post="wood"); [variant(f"wbeam_{p}end_{n}", wbeam_end, side=k, post=q) for p, q in (("", "galv"), ("wood_", "wood")) for n, k in (("a", 1), ("b", -1))]; [variant(f"gantry_{n}_{w}", gantry_road, span=float(w), faces=f) for n, f in (("west", ("us_guide_a", "us_guide_b")), ("east", ("us_guide_d", "us_guide_e"))) for w in (18, 22)]; variant("sign_cantilever_c", sign_cantilever, faces=("us_guide_c",)); variant("sign_cantilever_e", sign_cantilever, faces=("us_guide_e",)); variant("sign_cantilever_f", sign_cantilever, faces=("us_guide_f",)); variant("utility_pole_plain", utility_pole, transformer=False)
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True); M = {}; only = sys.argv[1:]
    for n, (f, k) in A.items():
        if only and n not in only: continue
        L = {}; tri = []
        for q in range(3):
            a = Asset(n, q); f(a, **k); V, T = a.arrays(); L[f"{n}_LOD{q}"] = (V, T); tri.append(len(T)); g = a.arrays(True)[1]; g.size and L.update({f"{n}_LOD{q}_pane": (V, g)})
            if q == 0: col, lamps, lo, hi = a.col, a.lamps or {'lamp_acorn': [[0, 0, 3.7]], 'lamp_lantern': [[0, 0, 3.8]]}.get(n, []), V[:, :3].min(0), V[:, :3].max(0)
        glb(os.path.join(OUT, n + ".glb"), L); d = float(np.linalg.norm(hi - lo)); r = float(np.clip(d * 9, 14, 60)); M[n] = dict(tris=tri, min=np.round(lo, 3).tolist(), max=np.round(hi, 3).tolist(), lod=[round(r), round(r * 3), round(float(np.clip(d * 90, 120, 900)))], collision=col, lamps=lamps, bytes=os.path.getsize(os.path.join(OUT, n + ".glb")))
    if not only: json.dump(M, open(os.path.join(HERE, "furniture.json"), "w"), indent=0)
    print(len(M), "assets, triangles LOD0", sum(m["tris"][0] for m in M.values())); print({n: m["tris"] for n, m in M.items()}); print("below ground:", [n for n, m in M.items() if m["min"][2] < -.35])
