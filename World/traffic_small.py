"""Three-wheeled carrier, scooter and motorcycle with riders (traffic2). numpy only. Original, unbranded.

Two-wheelers have one wheel per axle on the centreline; Vehicle reads `wheel_x` (front axle first) and `make_wheel` from the sheet.
Lean a two-wheeler with the roll argument of Vehicle.place."""
import numpy as np
from traffic_geo import Mesh, grid, blob, lathe, tube, rot, unit, rounded, side_field, front_field, smooth_line, fix_out
from traffic_shell import CarBody, Skin
from traffic_parts import _out, _disc, _slab, lamp, pane, grille, wheel, strip
import traffic_large as tl
from traffic_large import box, boxes, rect


def sweep(path, a, b, mat, e=2.3, n=20, k=26, x=0., cap=True):
    """Closed form along a path in the (y, z) plane: half width a across the car, half thickness b in the plane."""
    path = np.asarray(path, float); q = np.column_stack([path, np.broadcast_to(a, len(path)), np.broadcast_to(b, len(path))]); q = smooth_line(q, k)
    T = unit(np.gradient(q[:, :2], axis=0)); r = q[:, 2:].clip(1e-4)
    if cap:                                                  # rounded ends
        c = np.array([1., .92, .70, .38]); w = np.sqrt(1 - c ** 2)
        pre = np.column_stack([q[0, :2] - T[0] * r[0, 1] * c[:, None], r[0] * w[:, None].clip(1e-3)]); post = np.column_stack([q[-1, :2] + T[-1] * r[-1, 1] * c[::-1, None], r[-1] * w[::-1, None].clip(1e-3)])
        q = np.vstack([pre, np.column_stack([q[:, :2], r]), post]); T = np.vstack([np.tile(T[0], (4, 1)), T, np.tile(T[-1], (4, 1))])
    t = np.linspace(0, 2 * np.pi, n, endpoint=False); sp = lambda v: np.sign(v) * np.abs(v) ** (2 / e); N = np.stack([-T[:, 1], T[:, 0]], 1)
    P = np.stack([x + q[:, 2:3] * sp(np.cos(t)), q[:, 0:1] + N[:, :1] * q[:, 3:4] * sp(np.sin(t)), q[:, 1:2] + N[:, 1:] * q[:, 3:4] * sp(np.sin(t))], -1)
    m = grid(P, mat, closed_v=True); c = np.column_stack([np.full(len(q), x), q[:, :2]])
    if ((P - c[:, None]).reshape(-1, 3) * m.N[:len(P) * n]).sum() < 0 if len(m.N) == P.shape[0] * n else False:
        m.N, m.F = -m.N, m.F[:, ::-1]
    return fix_out(m)


def bike_wheel(R, w, rim, lod, disc=.12, spokes=5, wide=.018):
    """Round-shouldered tyre on a cast wheel, the same from both sides."""
    n = {0: 80, 1: 32, 2: 14}[lod]; m = Mesh(); h = R - rim; a = np.linspace(-.62 * np.pi, .62 * np.pi, {0: 17, 1: 9, 2: 5}[lod])
    m.add(_out(lathe(np.stack([w / 2 * np.sin(a) * 1.04, R - w * .46 + w * .46 * np.cos(a)], 1), "Tyre", n)))
    m.add(_out(lathe([(-w * .36, rim + .004), (-w * .37, rim - .006), (-w * .30, rim - .016), (-w * .10, rim - .026), (w * .10, rim - .026), (w * .30, rim - .016), (w * .37, rim - .006), (w * .36, rim + .004)][::-1], "Rim", n)))
    i = _out(lathe([(-w * .36, rim - .004), (-w * .12, rim - .028), (w * .12, rim - .028), (w * .36, rim - .004)], "Rim", n)); i.N *= -1; i.F = i.F[:, ::-1]; m.add(i)
    if lod == 2:
        m.add(_disc(0, rim * .9, "RimDark", n)); return m
    q = (8, 14) if lod == 0 else (5, 8)
    m.add(blob((0, 0, 0), (.045, .034, .034), "RimDark", 4, q))
    for k in range(spokes):
        t = 2 * np.pi * k / spokes
        for s in (-1, 1):
            d = np.array([0, np.cos(t), np.sin(t)]); u = np.array([0, -np.sin(t), np.cos(t)])
            m.add(tube([d * .03 + u * s * .012, d * rim * .55 + u * s * wide, d * (rim - .02) + u * s * wide * 1.6], [.011, .009, .009], "Rim", 8, k=6, e=2.6))
    for x in (-.048, .048) if disc else ():
        m.add(_out(lathe([(x - .0025, disc * .62), (x + .0025, disc * .62), (x + .0025, disc), (x - .0025, disc)][::-1], "Disc", n)), _disc(x + .0026, disc, "Disc", n), _disc(x + .0026, disc, "Disc", n).moved((0, 0, 0), rot("z", np.pi)).moved((2 * x, 0, 0)))
    return m


def _rider(lod, seed, hip, hands, feet, lean, helmet="full", **k):
    import traffic_people as tp
    return tp.seated(seed, hip, hands, feet, lean=lean, lod={0: 1, 1: 2, 2: 4}[lod], helmet=helmet, gloves=True, reach=True, season="autumn", **k)


class Frame:
    """Plain holder with the interface Library expects."""

    def __init__(self, s, lod):
        self.s, self.lod, self.mesh, self.y0, self.y1 = s, lod, Mesh(), s["y0"], s["y1"]


def _round_lamp(m, c, r, lod, mat="Head", ring="Chrome", d=.05):
    """Round headlamp facing +y: shell, reflector, light source, domed lens."""
    n = 32 if lod == 0 else 12; T = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.]]); u = Mesh()
    u.add(blob((-.012, 0, 0), (d, r * 1.06, r * 1.06), "TrimGloss", 2.2, (10, n))); u.drop(u.cut(lambda P: .002 - P[:, 0]))
    b = _out(lathe([(-.02, .004), (-.014, r * .55), (.004, r * .98)], "LampBowl", n), axial=True); b.N[b.N[:, 0] < 0] *= -1; u.add(fix_out(b))
    u.add(_out(lathe([(-.004, r * 1.07), (.006, r * 1.06), (.010, r * 1.0), (.004, r * .97)], ring, n)), blob((-.004, 0, 0), (.010, r * .46, r * .46), mat, 2, (8, n)))
    a = np.linspace(0, 2 * np.pi, 24, endpoint=False); u.add(tube([(.004, r * .84 * np.cos(q), r * .84 * np.sin(q)) for q in a], .0045, "Drl", 6, closed=True))
    L = blob((0, 0, 0), (.022, r * .99, r * .99), "LensClear", 2, (10, n)); L.drop(L.cut(lambda P: .003 - P[:, 0])); u.add(L)
    m.add(u.moved(c, T))


def _bar_kit(m, lod, y, z, half, rise=.03, back=.06, mat="Trim", mirrors=True):
    """Handlebar with grips, levers, indicators and round mirrors."""
    n = 10 if lod == 0 else 6; m.add(tube([(0, y, z), (.10, y, z + rise), (half * .6, y - back * .5, z + rise), (half, y - back, z + rise)], .012, mat, n, k=16).both())
    for s in (1, -1):
        d = unit(np.array([s * 1., -back / half * 1.2, 0])); e = np.array([s * half, y - back, z + rise])
        m.add(tube([e - d * .13, e], .0175, "Rubber", n), blob(e + d * .004, (.012, .020, .020), "Chrome2", 2.4, (8, 12)))
        m.add(tube([e - d * .15 + [0, .03, .0], e - d * .06 + [0, .062, -.004], e + [0, .055, -.008]], .0055, "Chrome2", 6, k=8), blob(e - d * .165 + [0, .012, .005], (.028, .026, .022), "Trim", 3, (8, 12)))
        if mirrors:
            c = e - d * .10 + [s * .055, .035, .165]; m.add(tube([e - d * .16 + [0, .01, .02], c + [-s * .02, .012, -.03]], .0055, "Trim", 6)); b = blob((0, 0, 0), (.062, .020, .042), "Trim", 2.8, (10, 20)); m.add(b.moved(c, rot("z", s * .15)), _slab(.054, .035, .002, "Mirror", r=.02).moved(c + [0, -.021, 0], rot("z", np.pi + s * .15)))


def _bike_tail(m, y, z, yp, zp, w=.045, tilt=.35):
    """Tail lamp, indicators, plate and its hanger."""
    m.add(blob((0, y, z), (w, .020, .022), "Tail", 3, (10, 20)), blob((0, y - .012, z - .004), (w * .5, .012, .010), "Brake", 3, (8, 14)), blob((0, y + .004, z), (w + .008, .022, .027), "TrimGloss", 3, (10, 20)))
    for s in (1, -1):
        m.add(tube([(s * w * .8, y + .02, z - .045), (s * (w + .075), y + .01, z - .045)], .007, "Trim", 6), blob((s * (w + .095), y + .005, z - .045), (.026, .013, .014), "TurnR" if s > 0 else "TurnL", 2.6, (8, 12)))
    m.add(tube([(0, y + .05, z - .02), (0, (y + yp) / 2 + .03, (z + zp) / 2 + .02), (0, yp + .012, zp)], .016, "Trim", 8, k=8, flat=2.4))
    p = _slab(.100, .068, .0025, "Plate"); p.add(_slab(.106, .074, .0015, "Trim")); m.add(p.moved((0, 0, 0), rot("z", np.pi)).moved((0, yp, zp), rot("x", -tilt)))


def scooter(lod=0, box_=False):
    """125 cc step-through scooter and rider."""
    WB, R = 1.23, .235; s = dict(L=1.90, W=.74, H=1.75, WB=WB, R=R, tw=.11, y0=-.52, y1=1.46, wheel_x=((0.,), (0.,)), beam_x=(0.,), beam_y=1.14, beam_z=.98, make_wheel=lambda front: bike_wheel(R, .105, .150, lod, .095 if front else 0))
    o = Frame(s, lod); m = o.mesh; n, k = {0: (28, 34), 1: (14, 16), 2: (8, 8)}[lod]; P = dict(n=n, k=k)
    m.add(sweep([(-.44, .735), (-.24, .690), (.02, .600), (.24, .500), (.36, .400)], [.055, .125, .155, .150, .125], [.030, .085, .125, .110, .060], "Paint", 2.7, **P))                                    # rear body
    m.add(sweep([(-.40, .800), (-.24, .812), (-.02, .802), (.14, .775), (.30, .765), (.40, .735)], [.085, .125, .140, .125, .095, .060], [.022, .034, .040, .036, .034, .018], "Seat", 3., **P))                 # seat
    m.add(sweep([(-.30, .735), (-.05, .700), (.18, .640), (.31, .560)], [.085, .115, .105, .070], [.040, .065, .095, .090], "Trim", 3.4, **P))      # the box under the seat: without a rider one saw daylight there
    m.add(sweep([(.26, .330), (.45, .300), (.70, .300), (.86, .340)], [.135, .165, .165, .150], [.055, .040, .036, .040], "Trim", 4., **P))                                                          # floor
    m.add(sweep([(.84, .330), (.925, .480), (.975, .690), (1.000, .870), (1.020, .955)], [.150, .205, .215, .170, .105], [.030, .060, .075, .070, .050], "Paint", 3., **P))                                   # leg shield
    m.add(sweep([(.855, .470), (.905, .680), (.930, .840)], [.150, .165, .120], [.030, .035, .030], "Trim", 3., **P))                                                                                   # inner shield
    m.add(sweep([(1.000, .945), (1.045, 1.015), (1.030, 1.075)], [.110, .125, .100], [.050, .070, .045], "Paint", 2.8, **P))                                                                              # headset
    m.add(sweep([(1.045, .940), (1.105, .800), (1.140, .640), (1.150, .545)], [.070, .085, .078, .045], [.040, .055, .050, .025], "Paint", 2.6, **P))                                             # nose over the fork
    a = np.linspace(np.radians(18), np.radians(162), 9); m.add(sweep(np.stack([WB + .262 * np.cos(a), R + .262 * np.sin(a)], 1), [.040, .062, .070, .072, .072, .072, .070, .062, .040], .010, "Paint", 2.4, **P))   # front guard
    a = np.linspace(np.radians(60), np.radians(172), 7); m.add(sweep(np.stack([.265 * np.cos(a), R + .265 * np.sin(a)], 1), .060, .009, "Trim", 2.4, **P))
    if lod == 2:
        m.add(blob((0, 1.12, .985), (.07, .03, .06), "Head2", 2, (6, 10)), blob((0, -.475, .735), (.05, .02, .02), "Tail", 2, (5, 8))); m.add(_rider(2, 16, (0, .20, .90), [(s_ * .27, .81, 1.08) for s_ in (1, -1)], [(s_ * .13, .62, .40) for s_ in (1, -1)], .06)); return o
    _round_lamp(m, (0, 1.128, .992), .066, lod)
    for sg in (1, -1):
        m.add(blob((sg * .135, .995, .800), (.030, .030, .018), "TurnR" if sg > 0 else "TurnL", 2.6, (8, 14)))
    _bar_kit(m, lod, .985, 1.050, .310, .030, .170)
    m.add(tube([(.055, 1.02, .78), (.062, 1.16, .40), (.062, WB, R)], [.024, .024, .020], "Chrome2", 10, k=8).both(), blob((.062, WB, R), (.020, .030, .030), "Trim", 3, (8, 14)).both())
    m.add(blob((-.075, .10, R + .02), (.060, .20, .085), "Chrome2", 3.4, (12, 22)), blob((-.11, .02, R + .03), (.035, .235, .075), "Trim", 4, (12, 22)), tube([(-.09, -.03, R), (-.09, .30, R + .02)], .035, "Trim", 10))
    m.add(tube([(.095, .22, .20), (.115, .02, .245), (.120, -.12, .275), (.120, -.36, .335)], [.020, .036, .050, .046], "Trim", 14, k=18, flat=.85), tube([(.120, -.36, .335), (.120, -.385, .341)], .020, "Chrome", 10), blob((.158, -.17, .290), (.010, .14, .034), "Chrome2", 3.5, (8, 18)))
    m.add(tube([(.13, .0, R + .02), (.13, -.10, .56)], .020, "Trim", 8)); _bike_tail(m, -.468, .735, -.500, .545)
    sc = np.stack(np.meshgrid(np.linspace(-1, 1, 11), np.linspace(0, 1, 7), indexing="ij"), -1); G = np.stack([sc[..., 0] * (.17 - .05 * sc[..., 1]), 1.085 - .11 * sc[..., 1] - .05 * sc[..., 0] ** 2, 1.075 + .24 * sc[..., 1] * (1 - .12 * sc[..., 0] ** 2)], -1); g = grid(G, "Glass")
    m.add(fix_out(g)); m.add(tube([(.0, -.30, .84), (.10, -.42, .84), (0, -.50, .84)], .010, "Chrome2", 7, k=14).both())
    if box_:                                                 # delivery box, its lettering from the atlas
        m.add(box((0, -.40, 1.10), (.23, .22, .24), "Accent", .03)); boxes(m, [((0, -.40, 1.355), (.235, .225, .018), "Trim", .012)])
        for sg in (1, -1):
            Y, Z = np.meshgrid(np.linspace(-.58, -.22, 3), np.linspace(1.06, 1.15, 3), indexing="ij"); Q = np.stack([np.full(Y.shape, sg * .232), Y, Z], -1); N = np.zeros_like(Q); N[..., 0] = sg; m.add(fix_out(grid(Q, "LiveryBox" + ("R" if sg > 0 else "L"), N=N)))
    m.add(_rider(lod, 16 if not box_ else 4, (0, .20, .905), [(sg * .265, .805, 1.090) for sg in (1, -1)], [(sg * .125, .64, .395) for sg in (1, -1)], .13, "open" if not box_ else "full", head_pitch=.0, knees=(.25, .4, 1.)))
    return o


def motorcycle(lod=0):
    """Middleweight road motorcycle and rider."""
    WB, R = 1.44, .312; s = dict(L=2.10, W=.80, H=1.72, WB=WB, R=R, tw=.16, y0=-.55, y1=1.75, wheel_x=((0.,), (0.,)), beam_x=(0.,), beam_y=1.28, beam_z=.90, make_wheel=lambda front: bike_wheel(R, .120 if front else .165, .222, lod, .150 if front else .110, 5))
    o = Frame(s, lod); m = o.mesh; n, k = {0: (30, 34), 1: (14, 16), 2: (8, 8)}[lod]; P = dict(n=n, k=k)
    m.add(sweep([(.34, .800), (.46, .875), (.66, .925), (.86, .915), (.985, .850)], [.085, .125, .155, .145, .080], [.030, .070, .100, .100, .050], "Paint", 2.5, **P))                                      # tank
    m.add(sweep([(-.44, .905), (-.26, .885), (-.08, .850), (.12, .815), (.30, .815), (.42, .840)], [.050, .095, .115, .120, .095, .060], [.018, .030, .034, .036, .034, .020], "Seat", 3., **P))
    m.add(sweep([(-.52, .880), (-.32, .840), (-.05, .765), (.18, .725)], [.045, .085, .100, .090], [.018, .035, .045, .040], "Paint", 2.8, **P))
    a = np.linspace(np.radians(35), np.radians(165), 8); m.add(sweep(np.stack([WB + .330 * np.cos(a), R + .330 * np.sin(a)], 1), [.035, .060, .064, .066, .066, .064, .060, .040], .008, "Paint", 2.3, **P))
    hip, hd, ft = (0, .14, .955), [(sg * .325, .845, 1.075) for sg in (1, -1)], [(sg * .165, .28, .445) for sg in (1, -1)]
    if lod == 2:
        m.add(blob((0, .55, .52), (.16, .26, .22), "Trim", 3, (6, 10)), blob((0, 1.20, .92), (.08, .05, .08), "Head2", 2, (6, 10)), blob((0, -.55, .86), (.05, .02, .02), "Tail", 2, (5, 8)), _rider(2, 14, hip, hd, ft, .30, knees=(.45, .5, .8))); return o
    q = (12, 22) if lod == 0 else (8, 12)
    m.add(blob((0, .50, .435), (.155, .200, .130), "Chrome2", 4, q), blob((.150, .42, .430), (.040, .105, .100), "Trim", 2.6, q), blob((-.150, .46, .430), (.040, .090, .090), "Trim", 2.6, q))              # crankcase and covers
    for i in range(8):                                       # finned cylinders leaning forward
        t = i / 7; m.add(box((0, .62 + .075 * t, .555 + .135 * t), (.150 - .012 * (i % 2), .095 - .008 * (i % 2), .0075), "Chrome2" if i % 2 else "Trim", .003))
    m.add(blob((0, .73, .715), (.140, .085, .045), "Trim", 4, q), box((0, .895, .560), (.135, .022, .150), "Mesh", .01), box((0, .912, .560), (.142, .010, .158), "Trim", .008))
    m.add(tube([(.055, 1.055, .955), (.125, .86, .80), (.140, .50, .70), (.125, .22, .66), (.120, .20, .42)], [.026, .024, .022, .022, .024], "TrimGloss", 10, k=26).both(), tube([(.095, .22, .72), (.07, -.38, .84)], .012, "TrimGloss", 8).both())       # frame
    m.add(tube([(.120, .24, .405), (.115, 0, R)], [.030, .022], "Chrome2", 10, e=3, flat=.7).both(), tube([(0, .20, .70), (0, .06, .47)], .030, "Tape", 10), tube([(.13, .30, .39), (.13, 0, .37)], .006, "Steel", 6), tube([(.13, .30, .33), (.13, 0, .25)], .006, "Steel", 6))
    m.add(tube([(.105, 1.075, 1.010), (.105, 1.235, .690)], .027, "TrimGloss", 12).both(), tube([(.105, 1.235, .690), (.105, WB - .015, R)], .021, "Chrome", 12).both(), blob((.105, WB, R), (.022, .034, .040), "Trim", 3, q).both(), blob((.082, WB - .115, R + .105), (.026, .050, .036), "Trim", 3.5, q).both())
    boxes(m, [((0, 1.085, 1.000), (.135, .040, .014), "TrimGloss", .01), ((0, 1.150, .860), (.135, .036, .014), "TrimGloss", .01)])
    _round_lamp(m, (0, 1.245, .925), .084, lod); _bar_kit(m, lod, 1.030, 1.040, .375, .045, .160); m.add(blob((0, 1.105, 1.075), (.062, .024, .040), "Trim", 3.5, q, R=rot("x", .7)), blob((0, 1.084, 1.083), (.050, .006, .030), "Screen", 5, q, R=rot("x", .7)))
    for sg in (1, -1):
        m.add(tube([(sg * .10, 1.17, .870), (sg * .185, 1.17, .870)], .007, "Trim", 6), blob((sg * .205, 1.17, .870), (.026, .014, .016), "TurnR" if sg > 0 else "TurnL", 2.6, (8, 12)))
        m.add(tube([(sg * .06, .80, .665), (sg * .08, .945, .52), (sg * .075, .84, .315), (sg * .07, .55, .275), (.09, .28, .285)], .021, "Chrome2", 10, k=26)); m.add(tube([(sg * .11, .26, .385), (sg * .215, .26, .385)], .012, "Rubber", 8))
    m.add(tube([(.09, .30, .285), (.150, .12, .315), (.175, -.06, .385), (.180, -.32, .500)], [.024, .040, .054, .050], "Trim", 16, k=20, e=2.4), tube([(.180, -.32, .500), (.180, -.345, .511)], .030, "Chrome", 12), blob((.225, -.12, .420), (.010, .13, .032), "Chrome2", 3, (8, 16), R=rot("x", -.40)))
    _bike_tail(m, -.540, .868, -.600, .655, .040, .30); m.add(_rider(lod, 14, hip, hd, ft, .30, knees=(.45, .5, .8), head_pitch=.02))
    return o


def three_wheeler(lod=0):
    """Tiny three-wheeled carrier with a drop-side bed of lemon crates."""
    WB, R = 1.62, .225; y1, y0 = WB + .44, -.60; W = 1.20
    s = dict(L=y1 - y0, W=W, H=1.60, WB=WB, R=R, tw=.125, y0=y0, y1=y1, wheel_x=((0.,), (.525, -.525)), beam_x=(-.38, .38), beam_z=.70, make_wheel=lambda front: wheel(R=R, w=.125, rim=.135, style="steel", lod=lod, disc=False, col="Steel"))
    c = dict(L=1.30, W=1.16, H=1.60, WB=WB, R=R, y1=y1, y0=.80, spine=(.92, .45, .50), pw=[(.8, .575), (1.5, .58), (y1, .50)], zu=.93, tumble=.13, zl=.45, kick=.006, tuck=.2, tuck_z=.10, zt=[(.8, 1.585), (1.3, 1.60), (1.7, 1.56), (y1, 1.40)], crown=.05, k_top=.16, floor=.285,
             nose=[(.28, .06), (.40, .012), (.55, .0), (.80, .014), (.92, .050), (1.0, .10), (1.45, .34), (1.6, .46)], nose_plan=(.10, .22, 3.6), k_nose=.10, tail=0., tail_plan=(0., 0.), k_tail=.05, gather=.14)
    sh = Skin(c, CarBody(c), lod); m = sh.mesh; g = dict(w=.0024, depth=.008, only=("Paint", "Trim"))
    pane(sh, front_field(rounded([(-.2, .985), (.46, .985), (.445, 1.455), (-.2, 1.475)], [0, .09, .09, 0], 8), ymin=y1 - .75), "Glass", .016, .012, "Rubber"); pane(sh, side_field(rounded([(.93, 1.00), (1.70, .98), (1.50, 1.45), (.93, 1.46)], .06), .3), "Glass", .014, .010, "Rubber")
    pane(sh, front_field(rect(-.40, .40, 1.05, 1.42, .06), ymax=.95), "Glass", .014, .010, "Rubber"); m.paint(lambda P: P[:, 2] - .36, "Trim", only=("Paint",))
    if lod == 0:
        m.groove(side_field(rounded([(.88, .36), (1.44, .36), (1.70, .62), (1.755, .96), (1.53, 1.50), (.88, 1.51)], .07), .3), **g)
        m.groove(front_field(rounded([(-.2, .60), (.24, .60), (.26, .90), (-.2, .90)], .05), ymin=y1 - .5), **g)
    lamp(sh, rounded([(.325 + .078 * np.cos(q), .655 + .078 * np.sin(q)) for q in np.linspace(0, 2 * np.pi, 24, endpoint=False)], 0.), "nose", depth=.05, units=[(.325, .655, .042, "Head")], guides=[("Drl", [(.325 + .064 * np.cos(q), .655 + .064 * np.sin(q)) for q in np.linspace(0, 2 * np.pi, 13)], .004)], bowl="LampBowl")
    lamp(sh, rounded([(.53, .62), (.62, .62), (.62, .69), (.53, .69)], .015), "nose", depth=.02, guides=[("Turn", [(.555, .655), (.60, .655)], .014)], bowl="LampBowl"); undertray(m)
    if lod < 2:
        strip(sh, [(-.52, .42), (0, .42), (.52, .42)], .026, "Trim", "nose", -.012); a = np.linspace(np.radians(10), np.radians(170), 9)
        m.add(sweep(np.stack([WB + .262 * np.cos(a), R + .262 * np.sin(a)], 1), .085, .010, "Trim", 2.6, n=16, k=16), tube([(.075, WB - .02, .52), (.075, WB, R)], .020, "Trim", 8).both())
        for sg in (1, -1):
            P, N = sh.side(np.array([1.02, 1.07, 1.17]), .90); m.add(tube((P + N * np.array([.004, .024, .020])[:, None]) * [sg, 1, 1], .010, "Chrome2", 7, k=8))
            q, _ = sh.side(1.66, 1.02); m.add(tube([(sg * (q[0, 0] - .02), 1.66, 1.02), (sg * (q[0, 0] + .13), 1.72, 1.10)], .008, "Trim", 6)); b = blob((0, 0, 0), (.055, .018, .075), "Trim", 3.4, (10, 18)); m.add(b.moved((sg * (q[0, 0] + .15), 1.72, 1.14)), _slab(.046, .064, .002, "Mirror").moved((sg * (q[0, 0] + .15), 1.701, 1.14), rot("z", np.pi)))
        t = np.linspace(0, 1, 7); x = .02 + .34 * t; P, N = sh.front(np.abs(x), 1.02 + .10 * t); m.add(tube(P + N * .010, .006, "Trim", 6)); boxes(m, [((0, 1.60, .93), (.48, .10, .06), "Dash", .03), ((0, 1.00, .50), (.42, .20, .09), "Seat", .05), ((0, .865, .80), (.42, .04, .24), "Seat", .04)])
        import traffic_people as tp
        m.add(tube([(-.21, 1.50, 1.03), (.21, 1.50, 1.03)], .012, "Trim", 7), tube([(0, 1.62, .55), (0, 1.52, 1.03)], .018, "Trim", 8), tp.seated(4, (0, 1.00, .665), [(sg * .19, 1.46, 1.05) for sg in (1, -1)], [(sg * .14, 1.42, .40) for sg in (1, -1)], lean=.02, lod=4 if lod else 2, cloth="Cloth2"))
    sh.y0 = y0; sh.s = s
    # bed
    b1 = .76; ym = (y0 + b1) / 2; hl = (b1 - y0) / 2; boxes(m, [((0, ym, .565), (.61, hl, .022), "Paint", .008), *[((sg * .32, ym, .48), (.035, hl, .055), "Under") for sg in (1, -1)], ((0, 0, R), (.46, .035, .035), "Under")])
    for sg in (1, -1):
        boxes(m, [((sg * .605, ym, .70), (.012, hl, .125), "Paint", .006), ((sg * .612, ym, .822), (.018, hl, .012), "Paint", .006)]); boxes(m, [((sg * .618, y, .70), (.008, .018, .118), "Paint", .004) for y in np.linspace(y0 + .06, b1 - .06, 5)])
        a = np.linspace(np.radians(5), np.radians(175), 9)
        if lod < 2:
            m.add(sweep(np.stack([.262 * np.cos(a), R + .262 * np.sin(a)], 1), .080, .009, "Trim", 2.6, n=14, k=14, x=sg * .525)); boxes(m, [((sg * .525, y0 + .055, .30), (.075, .006, .12), "Trim", .003)])
    boxes(m, [((0, y0 + .012, .70), (.595, .012, .125), "Paint", .006), ((0, y0 + .008, .822), (.60, .018, .012), "Paint", .006), ((0, b1 - .012, .80), (.595, .012, .225), "Paint", .006)])
    if lod < 2:
        boxes(m, [((0, b1 - .01, 1.34), (.52, .012, .012), "Trim", .006), *[((sg * .52, b1 - .01, 1.18), (.012, .012, .17), "Trim", .006) for sg in (1, -1)]]); r = np.random.default_rng(3)
        for i, (x, y) in enumerate([(sx, y) for y in (.50, .13, -.24) for sx in (-.29, .29)]):                                          # slatted crates of lemons
            z0, h = .59, .23; boxes(m, [*[((x, y + e * .155, z0 + .04 + j * .075), (.255, .008, .028), "Wood", .003) for e in (1, -1) for j in range(3)], *[((x + e * .247, y, z0 + .04 + j * .075), (.008, .15, .028), "Wood", .003) for e in (1, -1) for j in range(3)], *[((x + e * .235, y + f * .140, z0 + h / 2), (.014, .014, h / 2), "Wood", .003) for e in (1, -1) for f in (1, -1)]])
            for u in range(6):
                for v in range(4):
                    m.add(blob((x - .20 + u * .08 + r.normal(0, .006), y - .115 + v * .077 + r.normal(0, .006), z0 + h - .025 + r.uniform(-.012, .022)), (.040, .031, .031), "Lemon", 2, (7, 10) if lod == 0 else (4, 6), R=rot("z", r.uniform(0, 3.1))))
        for sg in (1, -1):
            boxes(m, [((sg * .44, y0 - .012, .485), (.115, .014, .050), "Trim", .01)]); m.add(blob((sg * .375, y0 - .028, .485), (.034, .010, .036), "Brake", 3, (8, 14)), blob((sg * .445, y0 - .028, .485), (.030, .010, .036), "Tail", 3, (8, 14)), blob((sg * .515, y0 - .028, .485), (.030, .010, .036), "TurnR" if sg > 0 else "TurnL", 3, (8, 14)))
            boxes(m, [((sg * .52, y0 - .004, .80), (.020, .012, .030), "Alu", .005)])
        p = _slab(.165, .0825, .003, "Plate"); m.add(p.moved((0, y0 - .012, .42), rot("z", np.pi)), box((0, y0 + .02, .45), (.17, .012, .10), "Trim"))
    else:
        boxes(m, [((0, .12, .80), (.55, .55, .06), "Lemon"), ((.44, y0 - .02, .485), (.09, .01, .04), "Tail"), ((-.44, y0 - .02, .485), (.09, .01, .04), "Tail")])
    return sh


def undertray(m):
    m.M[(m.fnormals()[:, 2] < -.7) & (m.centres()[:, 2] < .36)] = "Under"


tl.LARGE.update(three_wheeler=three_wheeler, scooter=scooter, scooter_box=lambda lod=0: scooter(lod, True), motorcycle=motorcycle)
