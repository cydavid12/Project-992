"""Small test sets for the preview sheet, one per event. Not for use in locations."""
import math

import numpy as np

import celebrations_sheet as CS
import incidents_fx as X
import showpieces as S
import showpieces_fx as F

plane, mat, wet, water, ridge = CS.plane, CS.mat, CS.wet_road, CS.water, CS.ridge


def street(slug, styles, half, y0, y1, hour, floors=(4, 7), seed=7, wetness=.6, lamps=8, gain=1., extra=None, name="set", keep=None, **k):
    import buildings as B
    from mathutils import Vector
    kit = B.Kit("show_" + name, seed=seed, route=[(0, y0, 0), (0, y1, 0)])
    for sd, x in (("right", half), ("left", -half)):
        kit.street([(x, y0, 0), (x, y1, 0)], side=sd, styles=styles, floors=floors, **k)
    if extra:
        extra(kit)
    kit.build(); B.set_env(hour=hour, wet=wetness, snow=0., grime=.5); plane("pave", -90, 90, y0 - 40, y1 + 120, -.02, mat("stone", (.10, .10, .10), .7, .3, 5.)); plane("road", -half + 3, half - 3, y0 - 40, y1 + 120, .0, wet())
    for i, q in enumerate(sorted(kit.lights(), key=lambda q: abs(q["pos"][1] - y0 - 18))[:lamps]):
        o = F.lamp(f"kl{i}", "AREA", None, None, q["color"][:3], .8, q["watts"] * .7 * gain, q["pos"]); o.rotation_euler = Vector([-v for v in q["dir"]]).to_track_quat("Z", "Y").to_euler()
    return kit


def posts(xs, ys, z=8.5, w=420., color=(1., .74, .44)):
    m = F.K.Mesh(); [m.cyl((x, y, 0), (x, y, z), .08, .05, "P", 10).box((x - math.copysign(.8, x), y, z), (1.6, .18, .10), "P", .02) for x in xs for y in ys]; g = F.K.Mesh(); [g.box((x - math.copysign(1.4, x), y, z - .07), (.5, .2, .05), "L", .01) for x in xs for y in ys]; F.mesh_ob("posts", m, dict(P=F.surface("Post", (.05, .055, .05), .5, .5))); o = F.mesh_ob("post_l", g, dict(L=F.light_mat("PostLamp", color, (.5, .5, .5), 22.))); o["lit"] = 1.
    [F.lamp(f"post{x}{y}", "SPOT", None, None, color, .15, w * 14, (x - math.copysign(1.4, x), y, z - .15), (x - math.copysign(1.4, x), y, 0), spot_size=2.5, spot_blend=.6) for x in xs for y in ys]


def robot(sc, cam, sky):
    street("tokyo", {"warehouse": 1, "granite_block": 2, "press_building": 1}, 12., 10, 88, 20.5, (5, 8), wetness=.7); posts((-9.4, 9.4), (22, 52, 80)); plane("plaza", -40, 40, 88, 170, .02, mat("paving", (.16, .155, .15), .5, .2, 1.2)); CS.lit_skyline(260, 420, 16, 4, 120, 200.); return S.add("robot_statue", sc, cam, at=(-1.5, 112, 0))


def neon(sc, cam, sky):
    street("tokyo", {"tenement": 1, "warehouse": 1, "granite_block": 1}, 8., -6, 150, 21.5, (3, 6), seed=12, wetness=.9, lamps=6, gain=.6); return S.add("neon_wave", sc, cam)


def drift(sc, cam, sky):
    plane("road", -90, 90, -60, 34, 0, wet()); plane("pave", -90, 90, 34, 90, -.02, mat("stone", (.10, .10, .10), .7, .3, 5.)); posts((-16, 14), (31.,)); CS.lit_skyline(90, 190, 14, 9, 70, 130.); return S.add("drift_meet", sc, cam, at=(0, 38, 0))


def signal(sc, cam, sky):
    street("new-york", {"tenement": 3, "prewar": 1}, 13., 10, 170, 22.5, (4, 6)); posts((-10., 10.), (24, 60, 96, 130)); CS.lit_skyline(1150, 1700, 60, 5, 170, 700.); return S.add("signal_light", sc, cam, at=(20, 1500, 0))


def sparks(sc, cam, sky):
    street("new-york", {"tenement": 3, "rowhouse": 1}, 12., 6, 62, 21.5, (4, 6), extra=lambda k: k.street([(12, 80, 0), (12, 190, 0)], side="right", styles={"tenement": 1}, floors=(4, 6)) and k.street([(-12, 80, 0), (-12, 190, 0)], side="left", styles={"tenement": 1}, floors=(4, 6))); posts((-9.6, 9.6), (28, 56)); return S.add("elevated_sparks", sc, cam, at=(0, 71, 0))


def chase(sc, cam, sky):
    street("new-york", {"tenement": 3, "warehouse": 1}, 9.5, 8, 138, 22.5, (4, 7), extra=lambda k: k.street([(-60, 166, 0), (60, 166, 0)], side="left", styles={"prewar": 1, "tenement": 2}, floors=(5, 8))); plane("avenue", -90, 90, 140, 163, .01, wet()); posts((-6.8, 6.8), (30, 70, 110)); posts((-14., 1., 14.), (164.,), w=700.); return S.add("villain_chase", sc, cam, at=(0, 151, .01))


def steam(sc, cam, sky):
    street("new-york", {"tenement": 3, "prewar": 1}, 11., 4, 150, 21.5, (4, 7)); posts((-8.6, 8.6), (20, 46, 74, 110)); return S.add("steam_burst", sc, cam, at=(-3.2, 34, 0))


def clock(sc, cam, sky):
    street("nocturne", {"granite_block": 2, "press_building": 1, "rowhouse": 1}, 11., 8, 118, 23.5, (4, 6)); posts((-8.6, 8.6), (24, 56, 90)); CS.lit_skyline(260, 520, 26, 5, 80, 300.); return S.add("clock_strike", sc, cam, at=(-2, 150, 0))


N = dict(haze=True)
SCENES = {
    "robot_statue": dict(set=robot, slug="tokyo", when="2026-11-14T20:30", wx="cloudy", t=(0., 3.0, 5.5, 9., 12., 18.), crop=(.36, .60, .38, .80), tilt=4, key=3),
    "neon_wave": dict(set=neon, slug="tokyo", when="2026-11-14T21:30", wx="recent_rain", t=(0., 2., 4.2, 7.2, 8.8, 14.4), crop=(0, 1, 0, 1), tilt=5, key=9),
    "drift_meet": dict(set=drift, slug="tokyo", when="2026-11-14T23:30", wx="cloudy", t=(1., 5., 8., 11., 15., 21.9), crop=(.12, .88, .36, .66), tilt=2),
    "signal_light": dict(set=signal, slug="new-york", when="2026-11-14T22:30", wx="cloudy", t=(0., 1.5, 4., 6.5, 10., 14.), crop=(.32, .72, .42, 1.), tilt=8),
    "elevated_sparks": dict(set=sparks, slug="new-york", when="2026-11-14T21:30", wx="recent_rain", t=(1., 3.95, 5.72, 6.2, 6.8, 16.4), crop=(.26, .74, .36, .62), tilt=1.5),
    "villain_chase": dict(set=chase, slug="new-york", when="2026-11-14T22:30", wx="recent_rain", t=(2.3, 2.9, 4.3, 4.8, 5.2, 6.2), crop=(.42, .58, .43, .53), tilt=1.5),
    "steam_burst": dict(set=steam, slug="new-york", when="2026-11-14T21:30", wx="cloudy", t=(0., 1., 2.2, 4., 7., 12.), crop=(.18, .72, .31, .91), tilt=4),
    "clock_strike": dict(set=clock, slug="nocturne", when="2026-11-14T23:00", wx="mist", t=(0., 2.15, 3.2, 4.25, 6., 18.), crop=(.28, .66, .42, .98), tilt=7),
}


# ------------------------------------------------------------------------------------------------ open land
def field(name, f, x, y, m, smooth=True):
    X_, Y_ = np.meshgrid(x, y, indexing="ij"); V = np.stack([X_, Y_, f(X_, Y_)], -1); i = np.arange(X_.size).reshape(X_.shape); return X.obj(name, X.raw_mesh(name, V.reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4), [m], smooth=smooth))


def bumps(x, y, scale, seed=2, oct_=5):
    r = 0.
    for k in range(oct_):
        f = 2 ** k / scale; r = r + np.sin(x * f * 6.28 + 1.7 * np.sin(y * f * 4.1 + k + seed)) * np.sin(y * f * 5.3 + 1.3 * np.sin(x * f * 3.7 + 2 * k)) * .5 ** k
    return r


def sand(name="sand"):
    m, n = X._new(name)
    if n:
        p = n("NewGeometry", _out="Position"); w = n("TexWave", _out="Fac", Vector=p, Scale=.9, Distortion=5., Detail=3., Detail_Scale=1.2); a = n("TexNoise", Vector=p, Scale=.05, Detail=6.); d = n("CameraData", _out="View Distance"); n.out(n("BsdfPrincipled", Base_Color=n.mix(a, (.56, .36, .19), (.45, .27, .14)), Roughness=.95, Normal=n("Bump", Strength=n.ramp(d, 160., 20.), Distance=.05, Height=w)))
    return m


def road(m=None):
    plane("road", -3.6, 3.6, -30, 900, .03, m or mat("asphalt", (.055, .055, .058), .75, .3, 90.))


def fountain(sc, cam, sky):
    plane("quay", -300, 300, -20, 60, 0, mat("stone", (.16, .15, .14), .6, .3, 2.)); road(); plane("lake", -400, 400, 60, 640, -.6, water()); CS.lit_skyline(660, 1000, 34, 6, 230, 420.); return S.add("fountain_show", sc, cam, at=(10, 390, -.6))


def storm(sc, cam, sky):
    m = sand(); field("land", lambda x, y: 7 * bumps(x, y, 900.) * np.clip((np.abs(x) - 8) / 120, 0, 1) - .1, np.concatenate([np.linspace(-4500, -60, 160), np.linspace(-50, 50, 21), np.linspace(60, 4500, 160)]), np.linspace(-60, 9000, 420), m); road(); return S.add("sandstorm_wall", sc, cam, at=(-300, 6800, -20), t0=0.)


def dune_z(x, y):
    c = 150 + 14 * np.sin(x / 47.) + 5 * np.sin(x / 19. + 1); h = 13.5 + 3.5 * np.sin(x / 61. + .8); d = y - c; return np.maximum(np.where(d < 0, h * np.exp(-np.maximum(-d - 1., 0) / 34.) - .4 * np.exp(-(d / 1.6) ** 2), h * (1 - d / 24.)), 0) * np.clip((y - 12) / 50, 0, 1)


def camels(sc, cam, sky):
    m = sand(); field("dune", dune_z, np.linspace(-190, 190, 500), np.linspace(10, 215, 420), m); plane("flat", -4000, 4000, -60, 9000, -.05, m); road(); c = lambda x: 150 + 14 * np.sin(x / 47.) + 5 * np.sin(x / 19. + 1); at = (-10., 0., 0.); return S.add("camels", sc, cam, at=(at[0], float(c(at[0])) - 2.2, 0), ground=lambda x, y: dune_z(np.asarray(x) + at[0], np.asarray(y) + float(c(at[0])) - 2.2), start=8., line=lambda x: float(c(x + at[0]) - c(at[0])))


def reindeer(sc, cam, sky):
    sn = mat("snowy", (.62, .66, .72), .8, .3, .25, noise=.45); gz = lambda x, y: .16 * bumps(x, y, 26.) + 1.25 * F.K.smooth(42, 73, y) - 2.2 * F.K.smooth(78, 96, y) - .1; field("shore", gz, np.linspace(-120, 120, 300), np.linspace(4, 110, 160), sn); plane("fjord", -6000, 6000, 80, 9000, -.75, water()); plane("near", -400, 400, -60, 30, -.02, sn); road(); ridge(2600, 700, 6000, 3, sn, -20); ridge(4200, 1100, 8000, 5, sn, -20); return S.add("reindeer", sc, cam, at=(6, 74.5, 0), ground=lambda x, y: gz(np.asarray(x) + 6, np.asarray(y) + 74.5), start=4.)


def lava(sc, cam, sky):
    g = mat("lavafield", (.030, .029, .028), .92, .6, .02, noise=.7); z = lambda x, y: np.clip((y - 1300) / 1900, 0, 1) * 105 + 6 * bumps(x, y, 700.) * np.clip((y - 40) / 300, 0, 1) - .1; field("land", z, np.linspace(-3500, 3500, 300), np.concatenate([np.linspace(-60, 1000, 90), np.linspace(1020, 4600, 260)]), g); road(); ridge(5200, 480, 7000, 8, g, 60); at = (-260, 3230, z(np.array(-260.), np.array(3230.)) + 2); return S.add("lava_fissure", sc, cam, at=tuple(map(float, at)), ground=lambda x, y: z(np.asarray(x) + at[0], np.asarray(y) + at[1]) - at[2] + 1.5)


def geyser(sc, cam, sky):
    g = mat("moss", (.10, .085, .045), .95, .5, .35, noise=.7); field("land", lambda x, y: .5 * bumps(x, y, 45.) * np.clip((np.hypot(x - 8, y - 95) - 13) / 20, 0, 1) * np.clip((np.abs(x) - 5) / 12, 0, 1) - .1, np.linspace(-300, 300, 240), np.linspace(-30, 520, 220), g); road(); ridge(900, 190, 2500, 4, g); ridge(2600, 520, 5000, 7, mat("far", (.12, .12, .11), .95)); return S.add("geyser_burst", sc, cam, at=(8, 95, -.05))


def calving(sc, cam, sky):
    g = mat("black", (.05, .048, .046), .9, .5, .6); plane("beach", -400, 400, -40, 55, 0, g); road(); plane("lag", -3000, 3000, 50, 400, -1.6, water()); ridge(1500, 420, 3200, 6, mat("snowpeak", (.55, .58, .62), .9, .4, .01), 10); e = S.add("calving_glacier", sc, cam, at=(20, 420, -1.5)); import bpy; bpy.data.objects["lag"].data.materials[0] = bpy.data.materials["SHOW_Lagoon"]; bpy.data.objects["lag"].location.z = .06; return e


def cave(sc, cam, sky):
    g = mat("gravel", (.075, .072, .07), .9, .8, 2.2); field("ground", lambda x, y: .25 * bumps(x, y, 9.) * np.clip((np.abs(x) - 4) / 5, 0, 1) - .12, np.linspace(-90, 90, 240), np.linspace(-20, 120, 200), g); road(); ridge(420, 150, 900, 5, mat("snowpeak", (.50, .53, .57), .9, .4, .01), 2); return S.add("ice_cave", sc, cam, at=(5, 58, -.1), heading=.12)


SCENES.update({
    "fountain_show": dict(set=fountain, slug="dubai", when="2026-12-10T19:30", wx="clear", t=(1.2, 3.6, 6.4, 9., 11.8, 16.), crop=(.26, .80, .30, .84), tilt=5, key=4),
    "sandstorm_wall": dict(set=storm, slug="dubai", when="2027-04-10T16:45", wx="haze", north=60., t=(0., 3., 7., 11., 15., 20.), crop=(.10, .90, .38, .62), tilt=3),
    "camels": dict(set=camels, slug="dubai", when="2026-12-10T17:05", wx="clear", north=215., t=(0., 3., 6., 9., 13., 18.), crop=(.38, .62, .54, .74), tilt=3),
    "reindeer": dict(set=reindeer, slug="norway", when="2027-03-05T17:10", wx="clear", north=250., t=(0., 3., 6., 9., 13., 17.), crop=(.38, .68, .38, .60), tilt=2),
    "lava_fissure": dict(set=lava, slug="iceland", when="2026-10-20T19:10", wx="broken", north=60., t=(0., 2., 5., 8., 12., 18.), crop=(.28, .74, .33, .76), tilt=5),
    "geyser_burst": dict(set=geyser, slug="iceland", when="2027-06-10T18:30", wx="broken", north=250., t=(0., 1.95, 2.45, 3.4, 5.2, 9.), crop=(.36, .84, .30, .90), tilt=5),
    "calving_glacier": dict(set=calving, slug="iceland", when="2027-06-10T12:30", wx="broken", north=30., t=(0., 3.4, 4.6, 6., 9., 16.), crop=(.30, .76, .36, .60), tilt=3),
    "ice_cave": dict(set=cave, slug="iceland", when="2027-01-20T16:10", wx="overcast", t=(0., 2.5, 5., 8., 12., 16.), crop=(.24, .82, .34, .84), tilt=3, key=3),
})


# ------------------------------------------------------------------------------------------------ Miami, Alps, Norway, Elysium
def hotels(sc, cam, sky):
    import buildings as B
    kit = B.Kit("show_hotels", seed=5, route=[(0, 0, 0), (0, 200, 0)]); g = np.random.default_rng(4); fr = []; y = 8.
    for i in range(9):
        w = float(g.uniform(14, 19)); b = kit.add("deco_hotel", at=(-15.5, y + w / 2, 0), yaw=B.face(-15.5, 0, 0, 0), width=w, floors=int(g.integers(3, 5))); fr.append((-15.5, y + w / 2, B.face(-15.5, 0, 0, 0), b.width, b.height)); y += w + 2.5
    kit.build(); B.set_env(hour=19.0, wet=.2, snow=0., grime=.35); plane("pave", -60, 9, -40, 400, -.02, mat("stone", (.30, .28, .25), .7, .3, 5.)); plane("beach", 9, 90, -40, 400, -.03, mat("sandy", (.42, .36, .28), .95, .4, .8)); plane("sea", 90, 6000, -400, 9000, -.6, water()); plane("road", -8, 5, -40, 400, .0, mat("asphalt", (.055, .055, .058), .55, .3, 90.)); posts((6.6,), (22, 58, 96)); return S.add("hotel_wave", sc, cam, fronts=fr)


def heat(sc, cam, sky):
    plane("road", -5, 5, -30, 30, .0, wet()); plane("rail", -400, 400, 30, 34, .4, mat("stone", (.20, .19, .18), .7, .3, 5.)); plane("sea", -40000, 40000, 34, 40000, -3., water()); return S.add("heat_lightning", sc, cam, at=(1500, 45000, -150))


def aground(sc, cam, sky):
    plane("road", -5, 5, -30, 30, .0, mat("asphalt", (.055, .055, .058), .75, .3, 90.)); plane("quay", -400, 400, -30, 36, -.05, mat("stone", (.30, .28, .25), .7, .3, 5.)); plane("sea", -9000, 9000, 36, 9000, -1.2, water()); return S.add("boat_aground", sc, cam, at=(0, 100, -1.2))


def powder(sc, cam, sky):
    sn = mat("snowpeak", (.80, .83, .87), .85, .5, .012, noise=.25); rk = mat("rockface", (.10, .095, .09), .95, .8, .03); m, n = X._new("alpface")
    if n:
        nz = n("SeparateXYZ", _out="Z", Vector=n("NewGeometry", _out="Normal")); p = n("NewGeometry", _out="Position"); a = n("TexNoise", Vector=p, Scale=.011, Detail=9., Roughness=.65); f = n.ramp(n.m("ADD", nz, n.m("MULTIPLY", n.m("SUBTRACT", a, .5), .75)), .60, .72); n.out(n("BsdfPrincipled", Base_Color=n.mix(f, n.mix(a, (.05, .048, .046), (.17, .16, .15)), (.82, .85, .89)), Roughness=.85, Normal=n("Bump", Strength=.6, Distance=6., Height=a)))
    H = lambda x, y: (560 + 90 * np.sin(x / 260. + .6) + 50 * np.sin(x / 97.)) * np.clip((y - 1050) / 800, 0, 1) ** 1.15 + 26 * bumps(x, y, 520.) * np.clip((y - 900) / 500, 0, 1); hill = lambda x, y: np.where(y < 1850, H(x, y), H(x, np.full_like(y, 1850.)) - (y - 1850) * .6); field("face", hill, np.linspace(-2600, 2600, 520), np.linspace(700, 2300, 260), m); plane("valley", -6000, 6000, -60, 6000, -1., mat("snowy", (.62, .66, .72), .8, .3, .25, noise=.45)); road(); o = (150., 1790.); z0 = float(hill(np.array(o[0]), np.array(o[1]))); return S.add("powder_slide", sc, cam, at=(o[0], o[1], z0), ground=lambda x, y: hill(np.asarray(x, float) + o[0], np.asarray(y, float) + o[1]) - z0, slope=.7)


def alpen(sc, cam, sky):
    import bpy
    powder(sc, cam, sky); f = bpy.data.objects["face"]; return S.add("alpenglow_surge", sc, cam, peaks=[f], sun_az=math.radians(215), z0=60., z1=760.)


def bob(sc, cam, sky):
    sn = mat("snowy", (.62, .66, .72), .8, .3, .25, noise=.45); plane("land", -900, 900, -60, 900, -.05, sn); plane("road", -3.6, 3.6, -30, 900, .0, mat("packed", (.30, .32, .35), .55, .4, 3.)); ridge(700, 330, 2200, 9, mat("snowpeak", (.62, .66, .72), .9, .4, .01), -5); return S.add("bobsleigh_run", sc, cam, at=(8.2, 0, 0))


def icehotel(sc, cam, sky):
    sn = mat("snowy", (.72, .76, .82), .8, .3, .25, noise=.35); field("land", lambda x, y: .22 * bumps(x, y, 24.) * np.clip((np.abs(x) - 5) / 8, 0, 1) - .1, np.linspace(-300, 300, 300), np.linspace(-30, 420, 260), sn); plane("road", -3.6, 3.6, -30, 40, .02, mat("packed", (.40, .42, .45), .55, .4, 3.)); ridge(1500, 420, 5000, 3, sn); return S.add("ice_hotel_glow", sc, cam, at=(2, 62, -.1))


def rising(sc, cam, sky):
    g = mat("moss", (.045, .075, .022), .95, .6, .5, noise=.8); field("land", lambda x, y: .8 * bumps(x, y, 40.) * np.clip((np.abs(x) - 5) / 12, 0, 1) - .1, np.linspace(-200, 200, 260), np.linspace(-30, 126, 160), g); road(); plane("pool", -60, 60, 126, 152, -.5, water()); return S.add("rising_fall", sc, cam, at=(8, 150, -.5))


def temple(sc, cam, sky):
    g = mat("moss", (.045, .075, .022), .95, .6, .5, noise=.8); plane("land", -600, 600, -60, 260, -.05, g); road(); ridge(2200, 420, 6000, 4, mat("hill", (.05, .075, .04), .95), -60); return S.add("floating_temple", sc, cam, at=(70, 950, 135))


def forest(sc, cam, sky):
    import bpy
    import vegetation as veg
    g = mat("moss", (.035, .055, .018), .95, .8, 1.4, noise=.8); gz = lambda x, y: .5 * bumps(x, y, 34.) * np.clip((np.abs(x) - 4.5) / 9, 0, 1) + np.clip((np.abs(x) - 8) * .10, 0, 9) - .05; field("land", gz, np.linspace(-130, 130, 300), np.linspace(-20, 220, 240), g); road(); R = [(0., float(y), 0.) for y in range(-20, 200, 10)]; P = veg.scatter_corridor(R, {"maple": 2, "birch": 1, "spruce": 1}, per_ha=330, offset=(7, 75), height_fn=gz, seed=3); veg.Library(quality="draft", season="summer", seed=1).place(P, camera_path=[(0, 0, 1.4)], name="Wood"); ms = [m for m in bpy.data.materials if m.use_nodes and not m.name.startswith(("asphalt", "SHOW", "Dots"))]; return S.add("forest_pulse", sc, cam, at=(16, 62, 0), materials=ms, ground=lambda x, y: gz(np.asarray(x) + 16, np.asarray(y) + 62))


def moon(sc, cam, sky):
    g = mat("moss", (.045, .075, .022), .95, .6, .5, noise=.8); plane("land", -600, 600, -60, 160, -.05, g); road(); plane("sea", -9000, 9000, 160, 9000, -3., water()); ridge(3600, 420, 5000, 4, mat("hill", (.05, .06, .05), .95), -10); return S.add("second_moon", sc, cam)


SCENES.update({
    "hotel_wave": dict(set=hotels, slug="miami", when="2027-03-10T19:05", wx="clear", north=200., t=(0., 3., 4.6, 6.6, 9., 14.), crop=(0., .62, .25, .87), tilt=3, pan=.10, key=3),
    "heat_lightning": dict(set=heat, slug="miami", when="2027-08-10T22:30", wx="clear", t=(0.0, 1.8, 4.72, 8.52, 11.13, 13.12), crop=(.18, .90, .32, .80), tilt=5),
    "boat_aground": dict(set=aground, slug="miami", when="2027-05-10T10:30", wx="clear", north=300., t=(2.6, 4.0, 4.7, 5.6, 7.5, 14.), crop=(.30, .76, .33, .56), tilt=2, key=1),
    "powder_slide": dict(set=powder, slug="swiss-alps", when="2027-02-10T10:40", wx="clear", north=62., t=(0., 3., 6., 10., 14., 19.), crop=(.34, .82, .46, .86), tilt=7),
    "alpenglow_surge": dict(set=alpen, slug="swiss-alps", when="2027-02-10T17:55", wx="broken", north=140., t=(0., 3., 6., 11., 14., 20.), crop=(0., 1., .20, .95), tilt=6),
    "bobsleigh_run": dict(set=bob, slug="swiss-alps", when="2027-02-10T11:30", wx="clear", north=330., t=(1.2, 2.1, 2.35, 2.6, 2.95, 3.6), crop=(.60, 1., .30, .54), tilt=1.5, key=2),
    "ice_hotel_glow": dict(set=icehotel, slug="norway", when="2027-02-20T18:40", wx="clear", north=250., t=(0., 3.5, 6., 9., 13.5, 18.), crop=(.20, .86, .34, .72), tilt=3, key=3),
    "rising_fall": dict(set=rising, slug="elysium", when="2027-06-10T08:30", wx="clear", north=225., t=(0., 4.5, 6.6, 8.6, 12., 17.), crop=(.32, .80, .33, .98), tilt=7),
    "floating_temple": dict(set=temple, slug="elysium", when="2027-06-10T19:30", wx="clear", north=60., t=(1., 4.5, 8., 12., 17., 22.), crop=(.36, .80, .40, .80), tilt=7, key=3),
    "forest_pulse": dict(set=forest, slug="elysium", when="2027-06-10T22:00", wx="clear", t=(0., 2.7, 3.6, 4.8, 6.4, 13.), crop=(.12, .95, .30, .85), tilt=4),
    "second_moon": dict(set=moon, slug="elysium", when="2027-06-10T20:40", wx="clear", north=90., t=(0., 2.5, 5., 10., 16., 20.), crop=(.46, .86, .42, .86), tilt=6, key=3),
})
