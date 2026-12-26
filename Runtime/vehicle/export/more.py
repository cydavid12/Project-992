"""Kinds the live world needs beyond World/traffic*.py, made with the same tools: a crew-cab pickup and an older saloon. Imported by vehicles.py, so the Blender side stays as it is.
Also: plates in the American format everywhere (the shader widens them for other places), and options (names that begin with Opt) that only some cars of a kind carry."""
import numpy as np
import traffic as tr, traffic_cars as tc, traffic_parts as tp, traffic_large as tl, traffic_small, traffic_geo as tg  # noqa: F401
from traffic_geo import blob, tube, rounded, rot, side_field, front_field
from traffic_parts import strip, _slab, surf_point
from traffic_shell import smax as jn

PW, PH = .1524, .0762                                            # half a plate, 12 by 6 inches


def plate(sh, z, end="tail", w=.26, h=.055, y=None, sink=0.):
    if sh.lod == 2:
        return
    if hasattr(sh, "front"):
        q, _ = sh.front(np.array([0., PW * .9]), np.array([z, z]), end); yy = q[:, 1].mean() if y is None else y
    else:
        yy = surf_point(sh, 0, z, end)[0][1] if y is None else y
    sg = 1 if end == "nose" else -1; bike = w < .2; k = .60 if bike else 1.
    sh.mesh.add(_slab(PW * k, PH * k, .003, "Plate").moved((0, yy + sg * (.010 - sink), z), rot("z", 0 if sg > 0 else np.pi)))


for mod in (tp, tc, tl, traffic_small):
    if hasattr(mod, "plate"):
        mod.plate = plate


# ---- crew-cab pickup ------------------------------------------------------------------------------
BED = (-1.13, .34, .735)                                         # tail end, cab end, half width


def _pickup():
    return tc._sp(5.35, 1.93, 1.80, 3.23, .385, .90, .255, arch=.058, flare=.030, flare_w=.07, spine=(.82, .60, .85), tuck_z=.14, tuck=.26, tumble=.24, kick=.010,
                  pw=[(-1.22, .915), (-.5, .935), (0, .945), (1.5, .930), (3.23, .945), (3.8, .915), (4.13, .880)], zu=[(-1.22, 1.10), (1.5, 1.08), (3.2, 1.05), (4.13, .98)], zl=[(-1.22, .62), (4.13, .58)],
                  zt=[(-1.22, 1.265), (0, 1.262), (.45, 1.258), (1.6, 1.235), (2.55, 1.265), (3.1, 1.260), (3.7, 1.225), (4.0, 1.18), (4.13, 1.12)], crown=.030, floor=[(-1.22, .52), (-.6, .36), (3.3, .33), (4.13, .40)], scallop=[(.2, 0), (.7, .014), (2.4, .014), (2.8, 0)], bon=(.56, .030, 2.8),
                  nose=[(.28, .20), (.42, .06), (.50, .0), (.70, .0), (.755, .035), (.82, .040), (1.04, .048), (1.13, .070), (1.21, .13), (1.30, .27)], nose_plan=(.050, .165, 5.5),
                  tail=[(.30, .16), (.46, .02), (.54, .0), (.70, .0), (.745, .055), (.80, .062), (1.10, .060), (1.22, .066), (1.35, .085)], tail_plan=(.012, .055, 8), zb=1.215, gb=[(-1.2, .80), (.4, .826), (1.6, .838), (2.7, .80)], lean=.24, lean2=.10, crown_r=.034,
                  zr=[(-.4, 1.72), (.4, 1.745), (1.0, 1.795), (1.5, 1.80), (1.9, 1.765), (2.6, 1.60)], ws=((2.62, 1.235), (1.80, 1.735)), ws_bow=.03, kw=.15, rs=((.42, 1.225), (.50, 1.735)), rs_bow=.008, kr=.03, k_top=.040, k_nose=.040, k_tail=.022, k_roof=.075, k_ws=.045, k_rs=.045, k_belt=.040)


def _pickup_extra(sh):
    """Bed with liner, steel bumpers, tailgate handle, steps, tow bar; a tool chest across the bed on some."""
    m, s = sh.mesh, sh.s; a, b, w = BED
    if sh.lod == 2:
        return
    top = lambda e: (lambda P: np.where(P[:, 2] < sh.F.zt(P[:, 1]) - .055, .3, jn(np.abs(P[:, 0]) - w - e, np.abs(P[:, 1] - (a + b) / 2) - (b - a) / 2 - e, .04)))
    m.paint(top(.075), "Trim", only=("Paint",)); k = m.cut(top(0.)) & (m.M == "Trim") & (m.centres()[:, 2] > 1.12); k = m.recess(k, (0, 0, -.52), "Trim"); m.M[k] = "Liner"
    for y in np.linspace(a + .12, b - .10, 9):                   # ribs of the liner
        m.add(tube([(-w + .03, y, .745), (w - .03, y, .745)], .016, "Trim", 5))
    for sg in (1, -1):                                           # wheel boxes
        m.add(blob((sg * (w - .10), 0, .84), (.13, .42, .13), "Trim", 5, (8, 14)))
    bar = lambda P: np.where(P[:, 1] > -.9, .3, jn(np.abs(P[:, 2] - .625) - .105, -9. - P[:, 1], .01)); m.paint(bar, "Chrome", only=("Paint", "Trim"))
    m.add(tl.box((0, s["y0"] + .03, .735), (.66, .055, .008), "Trim", .004))         # tread on the bumper
    P, _ = sh.front(np.array([0.]), np.array([1.115]), "tail"); y = P[0, 1]; m.add(blob((0, y - .004, 1.115), (.095, .012, .030), "Trim", 5, (8, 16)), blob((0, y - .014, 1.122), (.075, .008, .012), "TrimGloss", 5, (6, 12)))
    m.add(tl.box((0, s["y0"] + .02, .505), (.032, .16, .032), "Trim", .006), blob((0, s["y0"] - .11, .575), (.026, .026, .026), "Chrome", 2, (10, 14)))
    m.add(tube([(.90, .62, .43), (.945, .74, .43), (.945, 2.36, .43), (.90, 2.50, .43)], .042, "Trim", 10, k=18, e=3.2, flat=1.7).both())
    z = 1.262; yc = b - .27                                      # tool chest
    m.add(tl.box((0, yc, z + .035), (w + .07, .235, .075), "OptAlu", .012), tl.box((0, yc, z - .12), (w - .03, .215, .10), "OptAlu", .01)); m.add(blob((.55, yc - .238, z + .04), (.055, .008, .022), "OptTrim", 4, (6, 10)).both())


PICKUP = dict(
    spec=_pickup, lower=[(-1.3, .55), (-.6, .47), (.5, .455), (2.8, .455), (3.6, .50), (4.2, .53)], cladding=.050, bpillar=(1.52, .048), blean=.05, cline=((.62, 1.24), (.68, 1.66)), pillars=[], dlo=(.020, .062, .062), dlo_r=.05, rear_kw=dict(lo=.045, hi=-.065, m=.10), chrome=False,
    lamps=[dict(poly=[(.60, .895), (.98, .880), (1.12, .905), (1.13, 1.055), (.96, 1.085), (.60, 1.075)], r=[.03, .04, .03, .03, .05, .03], units=[(.70, .985, .036, "Head"), (.83, .985, .036, "Head")], guides=[("Drl", [(.63, 1.052), (.80, 1.058), (.96, 1.060)], .008), ("Drl", [(.625, 1.05), (.622, .98), (.625, .920)], .007), ("Turn", [(.95, .915), (1.00, .98), (.995, 1.04)], .012)], depth=.06),
           dict(poly=[(.775, .815), (1.00, .815), (1.02, 1.215), (.795, 1.215)], r=.03, end="tail", depth=.045, zones=[("Brake", tc._bar(.82, .985, 1.07, 1.18)), ("Reverse", tc._bar(.82, .985, .945, 1.045)), ("Turn", tc._bar(.82, .985, .84, .925))], guides=[("Tail", [(.80, 1.195), (.90, 1.198), (1.00, 1.195)], .007), ("Tail", [(.795, 1.18), (.785, 1.02), (.785, .84)], .007)])],
    grilles=[dict(poly=[(-.7, .815), (.545, .815), (.565, .90), (.565, 1.075), (-.7, 1.095)], r=[0, .05, .02, .04, 0], bars=(.062, .34, 0), bar_mat="TrimGloss", rim=("Chrome", .018), depth=.06), dict(poly=[(-.7, .415), (.62, .415), (.58, .520), (-.7, .520)], r=[0, .04, .03, 0], bars=(.034, .3, 0), depth=.06), dict(poly=[(.68, .575), (.83, .575), (.83, .665), (.68, .665)], r=.03, depth=.045)],
    cap_gaps=[([(-.70, .775), (.745, .775), (.752, 1.40), (-.70, 1.40)], [0, .02, 0, 0], "tail")], cap_depth=.14, bumpers=[(.745, .0, 3.62, 4.2)], fuel=[(-.72, 1.02, .085, .085)], hood=(.76, .07),
    handles=[(1.72, 1.075), (.72, 1.085)], handle_mat="Paint", mirror=(2.28, 1.325, (.120, .062, .100)), mirror_mat="Trim", plates=[(.640, "tail", .26, .0575, None, .004), (.690, "nose", .26, .0575)], ydoor=2.50, yrear=.62, sill=.50, exhaust=((.70,), .485, .034), wiper_kw=dict(up=.04),
    cabin=(.50, (2.12, 1.215), [(.40, 1.24), (-.40, 1.24)]), cabin_kw=dict(bench=.92), extra=[_pickup_extra])


# ---- older saloon: square shoulders, low belt, matt bumpers ----------------------------------------
def _old():
    return tc._sp(4.58, 1.74, 1.41, 2.66, .310, .90, .195, arch=.052, flare=.006, spine=(.60, .72, .82), tumble=.36, kick=.004,
                  pw=[(-1.02, .845), (-.5, .865), (0, .870), (1.4, .868), (2.66, .866), (3.2, .845), (3.56, .815)], zu=[(-1.02, .84), (0, .83), (1.4, .815), (2.66, .775), (3.56, .69)], zl=[(-1.02, .46), (3.56, .42)],
                  zt=[(-1.02, .955), (-.7, .965), (0, .945), (1.5, .915), (2.0, .935), (2.6, .895), (3.2, .820), (3.45, .765), (3.56, .70)], floor=[(-1.02, .30), (-.6, .20), (2.8, .18), (3.56, .22)], crown=.040, bon=(.58, .010, 2.1),
                  nose=[(.12, .16), (.24, .03), (.32, .0), (.52, .0), (.56, .030), (.70, .045), (.80, .11), (.90, .24)], nose_plan=(.050, .150, 6), tail=[(.12, .18), (.28, .04), (.36, .0), (.54, .0), (.58, .030), (.90, .035), (.98, .05), (1.05, .10)], tail_plan=(.028, .085, 7),
                  zb=[(-1, .915), (0, .895), (2.1, .875)], gb=[(-1, .735), (0, .765), (1.4, .768), (2.2, .735)], lean=.40, zr=[(-.75, 1.24), (-.2, 1.365), (.5, 1.41), (1.0, 1.402), (1.5, 1.35), (2.1, 1.22)], ws=((1.98, .925), (1.18, 1.370)), rs=((-.62, .955), (-.10, 1.370)), k_nose=.045, k_tail=.045, k_top=.055)


OLD = dict(
    spec=_old, lower=[(-1.1, .33), (-.5, .235), (.4, .225), (2.5, .215), (3.1, .24), (3.6, .30)], chrome=False, cpil=.12, bpillar=(.72, .040), blean=.12, pillars=[(-.18, .016, .16)], dlo=(.018, .056, .058),
    lamps=[dict(poly=[(.46, .580), (.80, .575), (1.02, .590), (1.02, .690), (.80, .695), (.46, .690)], r=.018, units=[(.62, .636, .040, "Head2")], guides=[("Turn", [(.86, .600), (.93, .605), (.985, .612)], .012), ("Turn", [(.86, .630), (.93, .634), (.985, .640)], .012)], depth=.06),
           dict(poly=[(.44, .700), (.80, .690), (1.02, .700), (1.02, .845), (.80, .850), (.44, .845)], r=.022, end="tail", depth=.035, zones=[("Brake", tc._bar(.62, .80, .715, .775, .006)), ("Reverse", tc._bar(.47, .59, .715, .765, .006)), ("Turn", tc._bar(.83, .98, .715, .770, .006))], guides=[("Tail", [(.47, .825), (.80, .828), (.98, .825)], .008), ("Tail", [(.47, .800), (.80, .803), (.98, .800)], .006)])],
    grilles=[dict(poly=[(-.6, .595), (.415, .595), (.415, .685), (-.6, .695)], r=[0, .02, .02, 0], bars=(.024, .36, 0), depth=.04, rim=("Chrome2", .007)), dict(poly=[(-.6, .275), (.56, .275), (.52, .355), (-.6, .355)], r=[0, .03, .03, 0], bars=(.030, .30, 0), depth=.05)],
    cap_gaps=[([(-.6, .580), (.405, .580), (.425, .865), (.62, .88), (.66, 1.2), (-.6, 1.2)], [0, .04, .02, .02, 0, 0], "tail")], bumpers=[(.565, .0, 2.95, 3.6), (.570, .0, -1.1, -.36)], fuel=[(-.52, .790, .070, .068)],
    strips=[("Trim", [(-.70, .470), (0, .472), (.70, .470)], .022, "tail", .008), ("Trim", [(-.70, .470), (0, .472), (.70, .470)], .022, "nose", .008)],
    handles=[(.88, .800), (-.08, .812)], handle_mat="Trim", mirror=(1.62, .975, (.100, .052, .062)), mirror_mat="Paint", plates=[(.655, "tail", .26, .0575, None, .004), (.415, "nose", .26, .0575)], exhaust=((.50,), .255, .024), ydoor=1.82, yrear=-.36, hood=(.68, .11),
    cabin=(.20, (1.50, .885), [(.35, .66), (-.35, .66)]), cabin_kw=dict(bench=.02))


tc.SHEETS.update(pickup=PICKUP, sedan_old=OLD)
tr.STYLES.update(pickup=("five",), sedan_old=("multi",)); tr.RIMS.update(pickup=.60, sedan_old=.60)
MORE = ("pickup", "sedan_old")
