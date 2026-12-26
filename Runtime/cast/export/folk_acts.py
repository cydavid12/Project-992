"""What people do at a street show, on the avatars' own skeleton. The acts themselves (where hands, feet, hips and head are at each moment, in shares of the height) come from acts.py; here every body reaches for them with its own lengths: two-bone arms and legs, feet flat on the ground, elbows kept outside the chest."""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path += [os.path.join(HERE, "..", "..", "..", "World")]
import acts, folk_move as M
# who learns what: few bodies each, because every motion needs room in the table of poses
VOLLEY = ("ready", "dig", "set", "spike")
KNOWS = {"Sports_Male_01": VOLLEY, "Sports_Female_01": VOLLEY, "Sports_Male_04": (*VOLLEY, "yoga"), "Male_Adult_01": (*VOLLEY, "drum"), "Female_Adult_17": (*VOLLEY, "yoga"), "Sports_Female_02": ("yoga",), "Female_Adult_08": ("yoga",), "Male_Adult_16": ("yoga", "guitar"),
         "Male_Adult_04": ("guitar", "sax"), "Male_Adult_12": ("guitar", "sax"), "Male_Adult_09": ("guitar", "drum"), "Business_Male_06": ("sax",), "Female_Party_02": ("vows",), "Female_Adult_15": ("vows",), "Business_Male_05": ("vows",),
         "Business_Male_07": ("write",), "Police_Male_06": ("write",), "Delivery_Male_01": ("camera", "boom"), "Male_Adult_18": ("camera", "boom"), "Male_Adult_20": ("camera", "boom"), "Male_Adult_14": ("serve",), "Female_Adult_01": ("serve",)}
ROLL = {"guitar": (95, -25), "sax": (50, -10), "drum": (-70, 70), "dig": (35, -35), "ready": (0, 0), "write": (75, -35), "vows": (30, -30), "serve": (-30, 30), "camera": (60, -20)}      # palms: turn of the left and right forearm about itself, degrees


def rz(a): c, s, o, i = np.cos(a), np.sin(a), 0 * a, 0 * a + 1; return np.stack([np.stack([c, -s, o], -1), np.stack([s, c, o], -1), np.stack([o, o, i], -1)], -2)
def ry(a): c, s, o, i = np.cos(a), np.sin(a), 0 * a, 0 * a + 1; return np.stack([np.stack([c, o, s], -1), np.stack([o, i, o], -1), np.stack([-s, o, c], -1)], -2)
def rx(a): c, s, o, i = np.cos(a), np.sin(a), 0 * a, 0 * a + 1; return np.stack([np.stack([i, o, o], -1), np.stack([o, c, -s], -1), np.stack([o, s, c], -1)], -2)
def about(axis, a): x, y, z = M.unit(axis).T; o = 0 * x; K = np.stack([np.stack([o, -z, y], -1), np.stack([z, o, -x], -1), np.stack([-y, x, o], -1)], -2); a = np.broadcast_to(a, x.shape)[:, None, None]; return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * (K @ K)


def act(B, H, name, seed, rest, sole):
    """rest: rotations of a quiet stand (one frame per bone) for hands, head and shoulders. -> rotations, places, frames a second, both wrists frame by frame (Godot axes)."""
    T, fps, *_ = acts.ACTS[name]; n = round(T * fps); t = np.arange(n) / n * T; p = acts.frame({"seed": seed, "height": H}, name, t); q = lambda x: np.broadcast_to(np.asarray(x, float), (n,)); d = lambda x: np.radians(q(x)); xyz = lambda a: np.stack([q(k) * H for k in a], 1); seat = p["seat"]
    CR = rz(d(p["yaw"])) @ ry(d(p["roll"]) * .8) @ rx(-d(p["pitch"])); PR = rz(-d(p["yaw"]) * .5) @ ry(-d(p["roll"])) @ rx(-d(p["pitch"]) * .55); SR = rx(-d(p["pitch"]) * .8); R = {b: np.broadcast_to(rest[b], (n, 3, 3)).copy() for b in M.CHAIN}
    level = {b: B["R"][b] for b in ("Pelvis", "Spine", "Spine1", "Spine2")}      # the trunk starts from the upright body, not from the stand that leans on one leg
    for b, D in (("Pelvis", PR), ("Spine", SR), ("Spine1", (SR + CR) / 2), ("Spine2", CR)): R[b] = M.ortho(D) @ level[b]
    look, nod = d(p["look"]), d(p["nod"]); R["Neck"] = rz(look * .5) @ rx(-(nod + d(p["pitch"])) * .5) @ B["R"]["Neck"]; R["Head"] = rz(look) @ rx(-nod) @ B["R"]["Head"]
    for b in M.CHAIN:
        if b[2:] in ("Clavicle", "UpperArm", "Forearm", "Hand", "Finger2", "Finger21", "Finger0"): R[b] = CR @ R[b]
    pel = np.stack([q(p["dx"]) * H, q(p["dy"]) * H - .19 * np.sin(d(p["pitch"])) * H * (not seat) + (.0 if not seat else -.02), (B["P"]["Pelvis"][2] - .004 - q(p["drop"]) * H if not seat else q(.46 + .052 * H)) + q(p["air"]) * H], 1); P = M.fk(B, R, pel)
    grip = {}
    for i, s in enumerate(M.SIDE):
        sg = -1. if s == "L" else 1.; sh = P[f"{s} UpperArm"]; mid = P["Spine2"]; W = mid + M.app(CR, xyz(p["hands"][i]) - (B["P"]["Spine2"] * [0, 0, 1])); o = d(p["out"]); pole = M.app(CR, np.stack([sg * (.35 + 1.1 * np.sin(o)), -.6 + 0 * o, -.75 * np.cos(o)], 1)); l1, l2 = np.linalg.norm(B["off"][f"{s} Forearm"]), np.linalg.norm(B["off"][f"{s} Hand"])
        E, Wr = M.reach(sh, W, l1, l2, pole); u0, f0 = P[f"{s} Forearm"] - sh, P[f"{s} Hand"] - P[f"{s} Forearm"]; hand = M.T(R[f"{s} Forearm"]) @ R[f"{s} Hand"]; finger = {b: M.T(R[f"{s} Hand"]) @ R[f"{s} {b}"] for b in ("Finger2", "Finger21", "Finger0")}
        up = M.swing(R[f"{s} UpperArm"], u0, E - sh); turn = up @ M.T(R[f"{s} UpperArm"]); fore = M.swing(turn @ R[f"{s} Forearm"], M.app(turn, f0), Wr - E); fore = about(Wr - E, np.radians(ROLL.get(name, (0, 0))[i])) @ fore; R[f"{s} UpperArm"], R[f"{s} Forearm"] = up, fore; R[f"{s} Hand"] = fore @ hand
        for b, D in finger.items(): R[f"{s} {b}"] = R[f"{s} Hand"] @ D
        grip[s] = Wr
        hip = P[f"{s} Thigh"]; g = p["feet"][i] if not seat else [sg * .085, .24, 0.]; low = B["P"][f"{s} Foot"][2] - min(0, (B["P"][f"{s} Foot"] + B["R"][f"{s} Foot"] @ sole[s][0])[2]); A = xyz(g) + [0, B["P"][f"{s} Foot"][1], 0]; A[:, 2] += low + q(p["air"]) * H; out = d(p.get("turnout", [-9, 9])[i]); FR = rz(-out) @ rx(-q(p["air"]) * 2.)
        l1, l2 = np.linalg.norm(B["off"][f"{s} Calf"]), np.linalg.norm(B["off"][f"{s} Foot"]); K, F = M.reach(hip, A, l1, l2, M.app(rz(-out), np.array([0, 1., .15]))); base = rz(-out * .8); a0, b0 = B["P"][f"{s} Calf"] - B["P"][f"{s} Thigh"], B["P"][f"{s} Foot"] - B["P"][f"{s} Calf"]
        R[f"{s} Thigh"] = M.swing(base @ B["R"][f"{s} Thigh"], M.app(base, a0), K - hip); R[f"{s} Calf"] = M.swing(base @ B["R"][f"{s} Calf"], M.app(base, b0), F - K); R[f"{s} Foot"] = FR @ B["R"][f"{s} Foot"]; R[f"{s} Toe0"] = FR @ B["R"][f"{s} Toe0"]
    P = M.fk(B, R, pel); g = np.concatenate([grip["L"], grip["R"]], 1)[:, [0, 2, 1, 3, 5, 4]] * [1, 1, -1, 1, 1, -1]; low = min((P[f"{s} Foot"] + M.app(R[f"{s} Foot"], sole[s][0]))[:, 2].min() for s in M.SIDE)
    return R, P, n / T, np.round(g, 3).tolist(), low
