"""times_square.json: the Times Square set as engine-independent data. Tools/bl light Locations/new-york/export_layout.py
Builds the street in Blender once without the film-only underpass and writes down what stands where."""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
import ny_plan as plan, ny_square as sq, ny_facade as fa, ny_street as street
bpy.ops.wm.read_factory_settings(use_empty=True); col = bpy.data.collections.new("set"); bpy.context.scene.collection.children.link(col)
P = sq.Place(); S, bl = sq.build(P, col, cut=False); f2 = lambda v, n=2: [round(float(q), n) for q in v]
hand = {(tuple(np.round(p0[0] if p1 is None else p0, 2)), round(z[0], 2)) for p0, p1, st in sq.SCREENS for z in st}
screens = []
for nm, changes, phase in S.items:
    me = bpy.data.objects[nm].data; v = np.array([tuple(q.co) for q in me.vertices]); path = [v[0]] + [v[i * 4 + 1] for i in range(len(me.polygons))]; imgs = [n.image.name for n in bpy.data.materials[nm].node_tree.nodes if n.type == "TEX_IMAGE"]
    z0, z1 = float(v[0][2]), float(v[2][2]); key = (tuple(np.round(path[0][:2], 2)), round(z0, 2))
    h = any(abs(key[0][0] - k[0][0]) < .02 and abs(key[0][1] - k[0][1]) < .02 and abs(key[1] - k[1]) < .02 for k in hand)
    screens.append(dict(path=[f2(p[:2]) for p in path], z=[round(z0, 2), round(z1, 2)], area_m2=round(sum(math.dist(a[:2], b[:2]) for a, b in zip(path, path[1:])) * (z1 - z0), 1), adverts=[os.path.splitext(i)[0] for i in imgs], changes_per_minute=changes * 2, phase=round(phase, 3), kind="landmark" if h else "infill"))
KIND = {"NY_stack": "steam_stack", "NY_basket": "litter_basket", "NY_news": "news_box", "NY_cone": "cone", "NY_bollard": "bollard", "NY_post": "mailbox", "NY_pipe": "standpipe", "NY_kiosk": "info_kiosk", "NY_table": "cafe_table", "NY_LampPole": "street_lamp", "NY_Cover": "manhole", "NY_Cart": "food_cart"}
objects = []
for o in col.objects:
    if o.name.startswith("NY_Cart_"): objects.append(dict(kind="food_cart", at=f2(o.location), yaw=round(o.rotation_euler.z, 3), measured=False)); continue
    k = next((v for q, v in KIND.items() if o.name.startswith(q) and o.location.length > 0), None)
    if k: objects.append(dict(kind=k, at=f2(o.location), yaw=round(o.rotation_euler.z, 3), measured=False))
objects += [dict(kind="hydrant", at=[x, y, .15], yaw=0., measured=True) for x, y in P.d["hydrants"]] + [dict(kind="tree", at=[x, y, .15], yaw=0., measured=True) for x, y in P.d["trees"]] + [dict(kind="subway_entrance", at=[q[0], q[1], .15], yaw=0., measured=True) for q in P.d["subway"]] + [dict(kind="flagpole", at=[q[0], q[1], .15], yaw=0., measured=True) for q in P.d["flags"]]
J = []
for j, y in plan.CROSS.items():
    h = sq.HALF[j]; yp = y + h + 5.2
    J.append(dict(street=f"West {j}{'rd' if j == 43 else 'nd' if j == 42 else 'st' if j == 41 else 'th'} Street", y=y, half_width=h, direction="both" if j == 42 else "east" if j % 2 == 0 else "west", crosswalks_y=[round(y - h - 3, 2), round(y + h + 3, 2)], crosswalk_length=3.2, stop_line_y=round(y - h - 6.6, 2), poles=[f2((P.R(yp) + .7, yp)), f2((P.L(yp) - .7, yp))], mast_arm_heads_x=[0., 3.2 if P.R(yp) > 7 else 2.4, -3.2], head_height=5.32))
ys = np.arange(-376, 656, 4.); B_ = {}
for b in P.d["buildings"]:
    s = fa.style(b); B_[b["bin"]] = dict(style=s, name=b["name"], chosen="by hand" if b["bin"] in fa.BY else "by year and height")
doc = dict(frame="as place.json: X west, Y south, Z up, metres; see place_loader.py", credit=P.d["credit"], screens_note="path runs with the outside on its right; pictures: python3 ny_ads.py writes cache/new-york/ads/<advert>.jpg (original, invented names)",
           kerbs=dict(y=f2(ys, 1), east_x=f2([P.L(y) for y in ys]), west_x=f2([P.R(y) for y in ys])), lanes=dict(centres_x=[plan.LEFT, 0., plan.RIGHT, plan.RIGHT2], width=3.2, direction="south", dash=[3.05, 9.14]), junctions=J,
           screens=screens, objects=objects, shops=[dict(p=f2(p), q=f2(q), bin=b) for p, q, d, n, L, dm, b in bl.shops], facade_styles=fa.ST, building_styles=B_, overrides={"1083718": P.b["1083718"]["tiers"]},
           red_steps=dict(outline=P.d["steps"][0]["ring"], rises="north", steps=27, top=4.85), landmark_solids=dict(time_ball=dict(at=[-18., 217., 129.], radius=3.), booth_recruiting=[[-15.2, 128.3], [-10.8, 139.6], 4.6]))
json.dump(doc, open(HERE + "/times_square.json", "w"), separators=(",", ":")); print("LAYOUT", {k: len(v) for k, v in doc.items() if isinstance(v, (list, dict))}, os.path.getsize(HERE + "/times_square.json"))
