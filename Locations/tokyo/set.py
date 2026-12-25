"""Tokyo signature approach set.

    import set as tokyo            # Locations/tokyo on sys.path
    cols = tokyo.build("draft")    # {'road','buildings','rail','props','people','tunnel','far','lamps'} -> collections
    tokyo.anchors, tokyo.set_signal("green"), tokyo.road_z(y)

World frame: rear axle at the red-light rest = origin, +Y travel, +X right. Timing lives in signature.json.
Assets: run fetch_assets.py and gen_signs.py with system python first (build() does it when the cache is empty).
"""
import os, random, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bpy
import kit, street, buildings, rail, props
from street import road_z, set_signal, FL, FR
from kit import M, Vector

anchors = {}
# shopfronts that turn the junction corner: plot name -> buildings.building(corner=...)
CORNERS = {"R10": (1, [("cafe", 4.6, "h04"), ("flower", 2.7, "h10")], [("g1", 2.6, 1)]), "L11": (0, [("books", 4.4, "h06"), ("shutter", 2.8, None)], [("h12", 3.8, 0)])}
PI = 3.14159265

# side, start y, width, floors, wall, style, shops[(kind, fraction, sign)], blades[(face, local y, width)]
PLOTS = [
    ("L", -75., 9.0, 5, "TK_W_white", "mansion", [("shutter", .5, "h15"), ("lobby", .5, None)], [("v10", .4, .7)]),
    ("L", -65.6, 7.6, 6, "TK_W_tilegrey", "office", [("cafe", 1., "h04")], [("v04", .4, .75)]),
    ("L", -57.6, 6.4, 4, "TK_W_plaster", "zakkyo", [("ramen", 1., "h01")], [("v01", .4, .8)]),
    ("L", -50.8, 9.2, 8, "TK_W_mosaic", "mansion", [("flower", .6, "h10"), ("lobby", .4, None)], [("v11", .4, .7)]),
    ("L", -41.2, 6.0, 3, "TK_W_sheet", "old", [("shutter", 1., "h14")], []),
    ("L", -34.8, 8.4, 7, "TK_Concrete", "office", [("books", 1., "h06")], [("v18", .4, .72), ("v05", .4, .72)]),
    ("L", -26.0, 6.8, 5, "TK_W_tilebrown", "zakkyo", [("bar", .62, "h13"), ("lobby", .38, None)], [("v12", .4, .75), ("v09", .4, .7)]),
    ("L", -18.8, 5.6, 4, "TK_W_plaster", "old", [("ramen", 1., "h07")], [("v14", .4, .78)]),
    ("L", -13.18, 8.2, 6, "TK_W_tilegrey", "zakkyo", [("hero:drugstore", 1., None)], [("v02", .4, .9), ("d0", 7.8, .8)]),
    ("L", -4.95, 5.95, 5, "TK_W_mosaic", "zakkyo", [("izakaya", .66, "h00"), ("lobby", .34, None)], [("v00", .5, .82), ("v04", .5, .7)]),
    ("L", 1.2, 8.4, 7, "TK_W_plaster", "zakkyo", [("shutter", .32, None), ("bar", .68, "h03")], [("v03", .5, .75), ("v13", .5, .66), ("d2", 8.0, .8)]),
    ("L", 23.4, 5.4, 6, "TK_W_tilebrown", "zakkyo", [("shutter", .42, None), ("ramen", .58, "h01")], [("v15", .4, .8), ("v09", .4, .7)]),
    ("L", 29.0, 6.0, 4, "TK_W_white", "old", [("izakaya", 1., "h12")], [("v16", .4, .75)]),
    ("L", 46.6, 6.4, 7, "TK_Concrete", "office", [("cafe", 1., "h04")], [("v07", .4, .8)]),
    ("L", 53.2, 6.4, 5, "TK_W_tilegrey", "mansion", [("shutter", 1., None)], [("v10", .4, .7)]),
    ("R", -72., 9.6, 6, "TK_W_tilebrown", "office", [("drug", 1., "h02")], [("v02", 9., .9)]),
    ("R", -62.0, 7.0, 4, "TK_W_plaster", "old", [("shutter", 1., "h09")], []),
    ("R", -54.6, 8.0, 8, "TK_W_panel", "office", [("cafe", .6, "h04"), ("lobby", .4, None)], [("d1", 7.4, .8)]),
    ("R", -46.2, 6.6, 5, "TK_W_mosaic", "zakkyo", [("izakaya", 1., "h05")], [("v06", 6.1, .8)]),
    ("R", -39.2, 8.8, 7, "TK_W_white", "mansion", [("books", .65, "h06"), ("lobby", .35, None)], [("v18", 8.3, .7)]),
    ("R", -30.0, 6.2, 4, "TK_W_sheet", "zakkyo", [("shutter", 1., "h15")], [("v08", 5.8, .75)]),
    ("R", -23.4, 7.8, 6, "TK_W_tilegrey", "zakkyo", [("ramen", .55, "h07"), ("bar", .45, "h13")], [("v14", 7.3, .8), ("v13", 7.3, .7)]),
    ("R", -15.2, 6.6, 9, "TK_W_plaster", "office", [("drug", 1., "h02")], [("v02", 6.1, .85), ("v05", 6.1, .7)]),
    ("R", -8.2, 7.4, 5, "TK_W_mosaic", "mansion", [("flower", .55, "h10"), ("cafe", .45, "h04")], [("v04", 6.9, .75), ("v11", 6.9, .7)]),
    ("R", -.4, 10.0, 6, "TK_W_tilebrown", "zakkyo", [("izakaya", .5, "h11"), ("shutter", .24, None), ("lobby", .26, None)], [("v12", 9.5, .82), ("v09", 9.5, .72), ("d3", .5, .8)]),
    ("R", 23.4, 6.6, 8, "TK_W_tilegrey", "office", [("drug", .62, "h02"), ("shutter", .38, None)], [("v06", 6.1, .85), ("v17", 6.1, .7), ("v13", 6.1, .7)]),
    ("R", 30.2, 5.0, 5, "TK_W_plaster", "old", [("ramen", 1., "h01")], [("v01", 4.6, .8)]),
    ("R", 46.6, 7.0, 6, "TK_W_white", "mansion", [("shutter", 1., None)], [("v15", 6.6, .8)]),
    ("R", 54.0, 5.6, 8, "TK_Concrete", "office", [("cafe", 1., "h04")], [("v11", 5.2, .7)]),
]


NL = sum(p[0] == "L" for p in PLOTS)


def _assets():
    if not os.path.exists(os.path.join(kit.CACHE, "tex")):
        subprocess.run(["python3", os.path.join(HERE, "fetch_assets.py")], check=True)
    if not os.path.exists(os.path.join(kit.GEN, "signs.json")):
        subprocess.run(["python3", os.path.join(HERE, "gen_signs.py")], check=True)


def _buildings(c, loop=False):
    rnd = random.Random(2136)
    for i, (side, y, w, fl, wall, style, shops, blades) in enumerate(PLOTS):
        z = street.pave_h(y + w / 2)
        same = [p for p in PLOTS if p[0] == side]
        def exposed(edge, end):  # neighbour whose far edge touches ours decides where the flank emerges
            n = [p for p in same if abs((p[1] + p[2] if end else p[1]) - edge) < 1.6 and p[1] != y]
            if not n:
                return 0
            return n[0][3] if n[0][3] < fl else None
        a, b = exposed(y, True), exposed(y + w, False)
        L = side == "L"
        buildings.building(c, rnd, f"{side}{i}", (FL, y, z) if L else (FR, y + w, z), 0. if L else PI, w, fl, wall=wall, style=style,
                           shops=shops, blades=blades, sides=(a, b) if L else (b, a), detail=y > -45, corner=CORNERS.get(f"{side}{i - (0 if L else NL)}"))
    # blocks along the side road and behind the frontage close every gap in the street wall
    for i, (x, y, rot, w, fl, wall, style) in enumerate((
            (-14.4, 9.8, PI / 2, 8., 5, "TK_W_plaster", "zakkyo"), (-22.6, 9.8, PI / 2, 9., 7, "TK_W_tilegrey", "office"),
            (-22.6, 23.4, -PI / 2, 8., 6, "TK_W_mosaic", "mansion"), (-31., 23.4, -PI / 2, 8., 4, "TK_W_white", "zakkyo"),
            (26.8, 9.8, PI / 2, 8., 6, "TK_W_mosaic", "mansion"), (35., 9.8, PI / 2, 8., 8, "TK_W_panel", "office"),
            (18.6, 23.4, -PI / 2, 8., 5, "TK_W_plaster", "zakkyo"), (27., 23.4, -PI / 2, 8., 7, "TK_W_tilegrey", "office"))):
        buildings.building(c, rnd, f"S{i}", (x, y, .03), rot, w, fl, wall=wall, style=style,
                           shops=[(("cafe", "shutter", "ramen", "drug")[i % 4], 1., ("h04", "h08", "h01", "h02")[i % 4])], detail=False, sides=(0, 0))
    for i, (x, y, rot, w, fl, wall) in enumerate(((-58., 26., 0., 20., 8, "TK_W_white"), (62., 6., PI, 20., 9, "TK_W_tilegrey"), (-40., 9.8, PI / 2, 16., 6, "TK_W_white"),
                                                  (-40.4, 23.4, -PI / 2, 16., 9, "TK_W_plaster"), (54., 9.8, PI / 2, 18., 7, "TK_W_plaster"), (36., 23.4, -PI / 2, 18., 9, "TK_W_mosaic"))):
        at = (x, 6., .03) if rot == 0. else (x, 26., .03) if rot == PI else (x, y, .03)  # side road ends turn a corner here
        buildings.building(c, rnd, f"E{i}", at, rot, w, fl, wall=wall, style="mansion", shops=[("drug", .5, "h02"), ("cafe", .5, "h04")], detail=False)
    if not loop:  # closes the view behind the still camera; the lap drives through here
        buildings.building(c, rnd, "Z", (19., -90., .03), PI / 2, 34., 9, wall="TK_W_mosaic", style="mansion", shops=[("drug", .3, "h02"), ("cafe", .3, "h04"), ("ramen", .4, "h01")], detail=False)
    for i, (x, w, fl, wall, style) in enumerate(((-34., 11., 6, "TK_W_mosaic", "mansion"), (-22., 9., 9, "TK_W_tilegrey", "office"), (17., 10., 7, "TK_W_plaster", "mansion"),
                                                (28., 9., 10, "TK_W_panel", "office"), (-12., 8., 3, "TK_W_plaster", "zakkyo"), (40., 9., 5, "TK_W_white", "zakkyo"))):
        buildings.building(c, rnd, f"P{i}", (x, 71., 5.3), -PI / 2, w, fl, wall=wall, style=style, shops=[("shutter", 1., None)], detail=False)


def build(quality="draft", parts=("road", "buildings", "rail", "tunnel", "props", "people", "far")):
    """Create the set in the current scene; returns {part: collection}. parts limits the work for previews."""
    _assets()
    top = bpy.data.collections.new("TK_Set")
    bpy.context.scene.collection.children.link(top)
    out = {}
    for p in parts:
        out[p] = bpy.data.collections.new("TK_" + p)
        top.children.link(out[p])
    if "road" in out:
        street.build(out["road"], quality)
    if "buildings" in out:
        _buildings(out["buildings"])
    if "rail" in out:
        rail.build_rail(out["rail"], quality)
        tr = bpy.data.collections.new("TK_train")
        top.children.link(tr)
        out["train"] = tr
        anchors["train"] = rail.train(tr)
    if "tunnel" in out:
        rail.tunnel(out["tunnel"])
    if "props" in out:
        props.clutter(out["props"])
    if "people" in out:
        anchors["pedestrians"] = props.pedestrians(out["people"])
    if "far" in out:
        rail.build_far(out["far"], quality)
    anchors["animate_people"] = props.animate
    ob = lambda n: bpy.data.objects.get(n)
    anchors.update(
        car_path=[(0., y, road_z(y)) for y in range(-60, 151, 2)], lane_centre_x=0., opposing_lane_x=4.4,
        car_rest=(0., 0., 0.), stop_line=dict(x=(-1.72, 1.6), y=(4.7, 5.15)), near_crosswalk_y=(7.5, 11.5), far_crosswalk_y=(21.5, 24.5),
        train_path=dict(y=rail.TRACKS[0], z=rail.RT, root="TK_Train", front_x_at="signature.json train_front_x_m"),
        signal_heads={k: ob("TK_Signal_" + k) for k in ("ego_near", "ego_far", "oppose")},
        tunnel=dict(mouth_y=rail.TUN[0], tiled_until_y=rail.TUN[1], end_y=rail.TUN[3]),
        camera_rest=dict(location=(0., -7.4, 1.45), hfov=.95993),
        lamps=[o for o in bpy.data.objects if o.get("p992_light")])
    return out
