"""Cyclists and scooter riders: seated pose, turning wheels, pedalling, steering, leaning into bends. Pure numpy."""
import numpy as np
import people_core as K
import people_motion as M
from people_props import BIKE, SCOOT


def saddle(v):
    """Saddle height that lets this person's leg reach the low pedal with a slight bend."""
    H = v["height"]; return round(BIKE["bb"][2]-BIKE["crank"]+.047*H+(.798*.6+.0)*H*.0+(.528-.047)*H*.965-.045*H, 2)


def evaluate(actor, t):
    var = actor["variant"]; S = var["_skel"] = M.skeleton(var); H = var["height"]; seed = var["seed"]; bike = actor["ride"] == "bicycle"; G = BIKE if bike else SCOOT
    s, sp = M.travel(actor, t); root, head = M.path_at(actor, s); n = len(t); one = np.ones(n)
    u, p = actor["path"]; kap = np.gradient(actor["heading"], u); kp = np.interp(s, u, M.smooth(kap, 2.)); wob = M.wander(t, seed+3, 5.)*(.010 if bike else .003)
    bank = np.clip(-np.arctan(sp**2*kp/9.81), -.5, .5)+wob; B = M.rz(head) @ M.ry(bank); A = lambda q: M.app(B, np.broadcast_to(np.asarray(q, float), (n, 3))); X = B[..., :, 0]; steer = np.clip(np.arctan(1.1*kp)+wob*2, -.6, .6)
    J, R = {"veh": root}, {"veh": B}; h0 = np.array(G["head"], float); hs = B @ M.rx(.30*one) @ M.rz(steer) @ M.rx(-.30*one); st = lambda q: root+A(h0)+M.app(hs, np.broadcast_to(np.asarray(q, float)-h0, (n, 3)))
    J["steer"], R["steer"] = st((0, 0, 0)), hs; roll = lambda R_: R_ @ M.rx(-(s/G["wheel"])); J["wheelF"], R["wheelF"] = st(G["front"]), roll(hs); J["wheelR"], R["wheelR"] = root+A(G["rear"]), roll(B)
    rng = np.random.default_rng([seed, 78]); lean = np.radians(rng.uniform(14, 26) if bike else rng.uniform(3, 9))
    if bike:
        psi = 2*np.pi*s/G["dev"]+rng.uniform(0, 6); bb = np.array(G["bb"], float); J["crank"], R["crank"] = root+A(bb), B @ M.rx(-psi); hip = np.array([0, -.300, saddle(var)+.045*H])
        ped = {}
        for name, sd, ph in (("R", 1, np.pi), ("L", -1, 0.)):
            q = np.stack([sd*G["pedal"]*one, bb[1]+G["crank"]*np.sin(psi+ph), bb[2]+G["crank"]*np.cos(psi+ph)], 1); J[f"ped{name}"], R[f"ped{name}"] = root+A(q), B; ped[name] = q
    else:
        hip = np.array([0, -.30, SCOOT["seat"]+.050*H])
    P = root+A(hip)+(.006*H*np.sin(psi) if bike else 0*one)[:, None]*X; PR = B @ M.rx(-lean*.7*one); J["pelvis"], R["pelvis"] = P, PR
    SR = B @ M.rx(-lean*1.15*one); CR = B @ M.rz((.02*np.sin(psi) if bike else 0*one)) @ M.rx(-lean*1.45*one); J["spine"] = P+M.app(PR, S["spine"]-S["pelvis"]); R["spine"] = SR; J["chest"] = J["spine"]+M.app(SR, S["chest"]-S["spine"]); R["chest"] = CR
    look = M.wander(t, seed+2, 8.); hy = .35*np.tanh(1.5*look)*(np.abs(look) > 0)+.5*steer; HR = B @ M.ry(-bank*.6) @ M.rz(hy) @ M.rx(-.05*one); R["neck"] = B @ M.rz(hy*.4) @ M.rx(-lean*.7*one); R["head"] = HR
    J["neck"] = J["chest"]+M.app(CR, S["neck"]-S["chest"]); J["head"] = J["neck"]+M.app(R["neck"], S["head"]-S["neck"])
    l1, l2 = S["thigh_R"][2]-S["shin_R"][2], S["shin_R"][2]-S["foot_R"][2]; la, lf = .172*H, .148*H; reach = np.zeros(n); hinge0 = np.array([1., 0, 0])
    for name, sd in M.SIDES:
        hp = P+M.app(PR, S[f"thigh_{name}"]-S["pelvis"])
        if bike:
            pit = -.12-.22*np.sin(psi+(np.pi if name == "R" else 0)); FR = B @ M.rx(pit); T = root+A(ped[name])+M.app(FR, np.broadcast_to([-sd*.012, -.070*H, .047*H+.010], (n, 3)))
        else:
            FR = B @ M.rz(-sd*.10*one); fx, fy, fz = SCOOT["foot"]; T = root+A((sd*fx, fy-.05*H, fz+.047*H+.02))
        knee, end, over = M.two_bone(hp, T, l1, l2, B[..., :, 1]+.35*B[..., :, 2]+sd*(.10 if bike else .22)*X); reach = np.maximum(reach, over); hinge = np.cross(B[..., :, 1], B[..., :, 2])
        J.update({f"thigh_{name}": hp, f"shin_{name}": knee, f"foot_{name}": end}); R.update({f"thigh_{name}": M.limb_R(knee-hp, hinge), f"shin_{name}": M.limb_R(end-knee, hinge), f"foot_{name}": FR})
        J[f"toe_{name}"] = end+M.app(FR, S[f"toe_{name}"]-S[f"foot_{name}"]); R[f"toe_{name}"] = FR
        sh = J["chest"]+M.app(CR, S[f"uarm_{name}"]-S["chest"]); gx, gy, gz = G["grip"]; W = st((sd*(gx-.005), gy-.060, gz+.040))
        el, wr, _ = M.two_bone(sh, W, la, lf, sd*.75*X-.75*B[..., :, 2]-.2*B[..., :, 1]); hg = K.unit(np.cross(wr-el, el-sh)); hg = hg*np.sign((hg*X).sum(-1, keepdims=True)+1e-9); R0 = M.limb_R(S[f"farm_{name}"]-S[f"uarm_{name}"], hinge0)
        J.update({f"uarm_{name}": sh, f"farm_{name}": el, f"hand_{name}": wr}); R[f"uarm_{name}"] = M.limb_R(el-sh, hg) @ R0.T; R[f"farm_{name}"] = M.limb_R(wr-el, hg) @ R0.T
        d = st((sd*gx, gy+.005, gz+.004))-wr; R[f"hand_{name}"] = M.limb_R(d, X) @ R0.T @ np.broadcast_to(R0 @ M.rz(np.array(sd*1.35)) @ R0.T, (n, 3, 3)) if False else M.limb_R(d, X) @ M.rz(sd*1.35*one) @ R0.T
    J["prop"], R["prop"] = J["hand_R"], R["hand_R"]
    return dict(J=J, R=R, reach=reach, contact={}, feet={}, root=root, heading=head, phase=s)
