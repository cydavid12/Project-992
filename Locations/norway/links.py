"""Departure and arrival: the loop's own mouths, with a straight themed link tunnel behind them (World/TUNNEL_API.md)."""
import math
import numpy as np
import layout as P


def segment(role, surf, length):
    """Two lanes at the mouth; the oncoming one closes inside, so that the join has the single shared lane of every place."""
    s = P.M0 if role == "link_out" else P.M1; fr = surf.frame(float(s)); p = np.ravel(fr["pos"]); y = float(np.squeeze(fr["yaw"])); d = np.array([-math.sin(y), math.cos(y), 0.]); a = 30.; L = length + a; o = p - d * a if role == "link_out" else p - d * length
    m = a if role == "link_out" else length; w = [[0, 3.5], [m + 6, 3.5], [m + 44, 0.], [L, 0.]] if role == "link_out" else [[0, 0.], [m - 44, 0.], [m - 6, 3.5], [L, 3.5]]; q = P.segment(); [q.pop(k) for k in ("loop", "bridges", "barriers", "tunnels", "patches", "posts")]
    q.update(id="norway-" + role, control_points=[[float(v) for v in o + d * k] for k in np.linspace(0, L, 9)], lanes=[{"id": "L1", "width": w, "dir": -1, "use": .45}, {"id": "R1", "width": 3.5, "dir": 1, "use": .55}],
             tunnels=[dict({"from": "norway", "to": "iceland"} if role == "link_out" else {"from": "nocturne", "to": "norway"}, id="nor-" + role, role=role, s0=a if role == "link_out" else 0., s1=L if role == "link_out" else length, fans=0)])
    # the road's middle line moves over as the oncoming lane closes, so that the car's own lane runs dead straight to the join
    import road
    lane = road.Surface(road.Segment(q)); S = np.arange(0, L + 1e-6, L / round(L / 5.)); r = np.array([d[1], -d[0], 0.]); q["control_points"] = [[float(v) for v in o + d * k + r * (P.EGO - float(lane.lane_center("R1", min(k, L - .01))))] for k in S]
    return q, a


def build(clip, surf, info, col, materials):
    import road, tunnel_build
    meta = info["meta"]; total = meta["clips"][clip]["distance"]; role = "link_out" if clip == "departure" else "link_in"
    c = np.ravel(info["join"]); s = P.M0 if clip == "departure" else P.M1; fr = surf.frame(float(s)); p = np.ravel(fr["pos"]); y = float(np.squeeze(fr["yaw"])); length = abs(float((c[:2] - p[:2]) @ [-math.sin(y), math.cos(y)])); q, a = segment(role, surf, length); own = road.Surface(road.Segment(q))
    print("link", clip, "mouth to join %.1f m of %.1f" % (length, total), "problems", road.validate(own), flush=True)
    return tunnel_build.build_link(own, collection=col, materials=materials, s_range=(a, own.length) if clip == "departure" else (0., length), quality="draft")
