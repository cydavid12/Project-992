"""Rare events of Norway, each a patch of the 60 s loop (render_events.json). Imported only when an event is built."""
import json, os
import bpy
import dress

F0 = {e["id"]: e for e in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "render_events.json")))}
SEA = {"two-whales": ("two_whales", 648., 84., .5), "orca-pod": ("orca_pod", 660., 76., .5)}     # hero, station, metres out from the road, start in s


def add(X, events):
    for i in events:
        f0, f1 = F0[i]["f0"], F0[i]["f1"]
        if i == "fireball":
            import celebrations as C
            # low over the fjord, ahead to the left; its own light on the land is left out, so that only this part of the picture changes
            fire = C.SkyFire(X.sc, X.info["camera"], fireball=C.Fireball((-.40, .90, .31), (-.27, .96, .16), t0=.3, dur=4.2, seed=5), collection=X.col, brightness=1., light=0., frame0=f0 + 1)

            def pose(f, fire=fire, f0=f0, f1=f1):
                k = min(max((f1 - 4 - f) / 50., 0.), 1.) * (f0 + 3 <= f); fire.b = k; fire.rib_hidden = k == 0; fire.pose(f + 1)
            X.extra.append(pose)
        else:
            import heroes
            name, s, w, t = SEA[i]; x, y, yaw = dress.at(X.surf, s, w); heroes.add_event(name, X.col, anchor=dict(pos=(x, y, 0.), heading=yaw - 1.25), t0=f0 / 30. + t, fps=30, frame_start=1, seed=1)
            for n in ("HX_Mist", "HX_Foam"):                                   # breath hangs in full moonlight; thin puffs scatter far more of it forwards than a surface does
                m = bpy.data.materials.get(n)
                if m:
                    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Emission Color"].default_value = (.62, .74, .88, 1.); b.inputs["Emission Strength"].default_value = .30 if n == "HX_Mist" else .10; m.cycles.emission_sampling = "NONE"
            import sky_blender
            sky_blender.apply_haze([m for o in X.col.all_objects if o.name.startswith("HX_") and o.type == "MESH" for m in o.data.materials if m])
