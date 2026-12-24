"""Skeleton, footstep-planned walking, idle poses and crowd planning. Pure numpy, no bpy.

Walking is planned as footfalls in world space, so a stance foot never slides, whatever the
speed profile or path curvature. Gait phase advances with distance travelled.
"""
import numpy as np
import people_core as K

BONES = ("pelvis", "spine", "chest", "neck", "head",
         "uarm_R", "farm_R", "hand_R", "uarm_L", "farm_L", "hand_L",
         "thigh_R", "shin_R", "foot_R", "toe_R", "thigh_L", "shin_L", "foot_L", "toe_L", "prop")
SIDES = (("R", 1.0), ("L", -1.0))
ARM_REST = np.radians(24)
WALK_RATIO = 0.0064 * 60          # step length / cadence, m*s; near constant across human walking
STANCE = 0.62                     # fraction of a stride each foot is on the ground


def skeleton(v):
    """Rest joints (metres, +Y forward) for a variant with 'height' and 'kind'."""
    H, child = v["height"], v["kind"] == "child"
    leg = (.505 if child else .528) * H
    sh = v.get("shoulder", 1.0) * H
    J = {"pelvis": (0, 0, leg + .025*H), "spine": (0, -.004*H, .612*H), "chest": (0, -.008*H, .700*H),
         "neck": (0, -.014*H, (.815 if child else .832)*H), "head": (0, -.004*H, (.850 if child else .872)*H)}
    d = lambda s: np.array([s*np.sin(ARM_REST), 0, -np.cos(ARM_REST)])
    for n, s in SIDES:
        a = np.array([s*.099*sh, -.012*H, (.782 if child else .798)*H])
        e = a + d(s)*.172*H; w = e + d(s)*.148*H
        J.update({f"uarm_{n}": a, f"farm_{n}": e, f"hand_{n}": w})
        x = s*.050*H
        J.update({f"thigh_{n}": (x, 0, leg), f"shin_{n}": (x, 0, .283*H*leg/(.528*H)),
                  f"foot_{n}": (x, 0, .047*H), f"toe_{n}": (x, .078*H, .012*H)})
    J["prop"] = J["hand_R"] + d(1)*.045*H
    return {k: np.asarray(p, float) for k, p in J.items()}


# ---------- batched rotations ----------
def rx(a):
    a = np.asarray(a, float); c, s, o, z = np.cos(a), np.sin(a), np.ones_like(a), np.zeros_like(a)
    return np.stack([np.stack([o, z, z], -1), np.stack([z, c, -s], -1), np.stack([z, s, c], -1)], -2)


def ry(a):
    a = np.asarray(a, float); c, s, o, z = np.cos(a), np.sin(a), np.ones_like(a), np.zeros_like(a)
    return np.stack([np.stack([c, z, s], -1), np.stack([z, o, z], -1), np.stack([-s, z, c], -1)], -2)


def rz(a):
    a = np.asarray(a, float); c, s, o, z = np.cos(a), np.sin(a), np.ones_like(a), np.zeros_like(a)
    return np.stack([np.stack([c, -s, z], -1), np.stack([s, c, z], -1), np.stack([z, z, o], -1)], -2)


def app(R, p):
    return np.einsum("...ij,...j->...i", R, p)


def limb_R(d, hinge):
    """Orientation whose -Z is the limb direction and whose X is the hinge axis."""
    z = -K.unit(d)
    x = K.unit(hinge - (hinge*z).sum(-1, keepdims=True)*z)
    return np.stack([x, np.cross(z, x), z], -1)


def two_bone(A, T, l1, l2, pole):
    """Mid joint and reached end for A->T; the joint bends toward `pole`."""
    v = T - A; L = np.linalg.norm(v, axis=-1, keepdims=True)
    u = v / np.maximum(L, 1e-9)
    Lc = np.clip(L, abs(l1-l2) + 1e-4, (l1+l2)*.9995)
    a = (l1*l1 - l2*l2 + Lc*Lc) / (2*Lc)
    h = np.sqrt(np.maximum(l1*l1 - a*a, 0))
    p = K.unit(pole - (pole*u).sum(-1, keepdims=True)*u)
    return A + a*u + h*p, A + Lc*u, (L - Lc)[..., 0]


def smooth(x, sigma):
    """Gaussian filter along axis 0, edge-held; sigma in samples."""
    if sigma < .3 or len(x) < 3:
        return x
    r = int(np.ceil(3*sigma)); k = np.exp(-.5*(np.arange(-r, r+1)/sigma)**2); k /= k.sum()
    y = x.reshape(len(x), -1)
    y = np.vstack([np.repeat(y[:1], r, 0), y, np.repeat(y[-1:], r, 0)])
    return np.stack([np.convolve(y[:, i], k, "valid") for i in range(y.shape[1])], 1).reshape(x.shape)


# ---------- travel along the path ----------
def natural_stride(v, H):
    """Two-step length from walking speed (constant walk ratio, scaled to stature)."""
    return 2*np.sqrt(max(v, .3)*WALK_RATIO*(H/1.72)**1.5)


def travel(actor, t):
    """Distance and speed along the path at times t for a trapezoidal speed profile."""
    v, ts, L = actor["speed"], actor["t_start"], actor["length"]
    t = np.asarray(t, float) - ts
    if v <= 0:
        return np.zeros_like(t), np.zeros_like(t)
    a = actor.get("ramp_in", 0.); b = actor.get("ramp_out", 0.)
    tc = (L - .5*v*(a+b)) / v
    if tc < 0:
        raise ValueError("path too short for the speed ramps")
    s = np.where((t < a) & (a > 0), .5*v*np.maximum(t, 0)**2/max(a, 1e-9), .5*v*a + v*(t-a))
    r = np.clip(t - a - tc, 0, b if b else 0)
    if b:
        s = np.where(t > a+tc, .5*v*a + v*tc + v*r - .5*v*r*r/b, s)
    sp = np.where(t < 0, 0 if a else v, np.minimum(v, v*np.maximum(t, 0)/max(a, 1e-9)))
    if b:
        sp = np.where(t > a+tc, v*(1-r/b), sp)
    return s, sp


def duration(actor):
    return actor["length"]/actor["speed"] + .5*(actor.get("ramp_in", 0) + actor.get("ramp_out", 0))


def path_at(actor, s):
    u, p = actor["path"]
    q = np.stack([np.interp(s, u, p[:, k]) for k in range(3)], -1)
    e0, e1 = K.unit(p[1]-p[0]), K.unit(p[-1]-p[-2])
    q = q + np.minimum(s, 0)[..., None]*e0 + np.maximum(s-u[-1], 0)[..., None]*e1
    d = np.interp(s, u, actor["heading"])
    return q, d


def make_actor(variant, points, speed, t_start=0., **kw):
    """Actor record. ramp_in/ramp_out seconds of acceleration; 0 = already walking through."""
    pts = np.asarray(points, float)
    u, p = K.arclen_path(pts)
    g = np.gradient(p, axis=0)
    h = np.unwrap(np.arctan2(-g[:, 0], g[:, 1]))
    a = dict(variant=variant, path=(u, p), heading=h, length=float(u[-1]), speed=float(speed),
             t_start=float(t_start), pose="walk", phase0=0., ramp_in=0., ramp_out=0.)
    a.update(kw)
    a["stride"] = float(natural_stride(speed, variant["height"]))
    if a["ramp_out"]:                         # land the final step in double support
        c = (PLANT - (START if a["ramp_in"] else a["phase0"])) % .5
        a["stride"] = a["length"]/(c + max(1, round((a["length"]/a["stride"]-c)*2))/2)
    return a


def idle_actor(variant, pos, heading, pose="wait", phase0=0.):
    p = np.asarray(pos, float); d = np.array([-np.sin(heading), np.cos(heading), 0])
    return dict(variant=variant, path=(np.array([0, 1.]), np.array([p, p+d])), heading=np.array([heading]*2),
                length=1., speed=0., t_start=0., pose=pose, phase0=phase0, ramp_in=0., ramp_out=0.,
                stride=natural_stride(1.2, variant["height"]))


LOOP = 60.                        # seconds; all idle motion repeats with this period


def habits(v):
    """How this person moves: the same skeleton walks differently from seed to seed."""
    r = np.random.default_rng([v["seed"], 77]); u = r.uniform; f = v["fem"]
    return dict(arm=u(.65, 1.30), left=u(.75, 1.15), lean=u(-1.5, 2.5), head=u(-3, 7), toe=u(1, 11)-3*f, width=u(.72, 1.25)-.22*f, elbow=u(6, 22), hip=u(.75, 1.2)+.45*f, turn=u(.75, 1.3), nod=u(.5, 1.5), out=u(-1.5, 3.5))


# ---------- pose evaluation ----------
PLANT = .40*STANCE                # body travel (strides) from heel strike until it is over the foot
START = .75                       # phase of standing feet: right foot loaded, left foot about to lift


def feet(actor, t, S):
    """World ankle, pitch, yaw and toe angles for each foot from planned footfalls."""
    H = actor["variant"]["height"]; stride = actor["stride"]
    s, sp = travel(actor, t)
    moving, rest0 = actor["speed"] > 0, bool(actor["ramp_in"])
    start = START if rest0 or not moving else actor["phase0"]
    phi = start + s/stride
    end = actor["length"]/stride if actor["ramp_out"] else np.inf
    ha, heel, ball = S["foot_R"][2], -.034*H, .078*H
    g_ = habits(actor["variant"])
    halfw, toe_out = (.034*H*g_["width"], np.radians(g_["toe"])) if moving else (.060*H*(.8+.3*g_["width"]), np.radians(8+g_["toe"]))
    out = {}
    for name, side in SIDES:
        base = 0. if name == "L" else .5
        n0 = int(np.floor(phi.min()-base))-1; n1 = int(np.ceil(phi.max()-base))+1
        plants = []                          # (q strides, strike, off, din, dout, P, heading)
        for n in range(n0, n1+2):
            strike = base+n; q = strike+PLANT-start
            if rest0 or not moving:
                if strike <= start:
                    if strike+1 <= start:
                        continue
                    q, strike = 0., -np.inf
                elif not moving:
                    break
            if q >= end-1e-6:                # final placement; a foot only takes it once
                if plants and plants[-1][0] >= end-1e-6:
                    break
                if q > end+1e-6:
                    q, strike = end, start+end-.01
            plants.append([q, strike])
        rec = []
        for i, (q, strike) in enumerate(plants):
            din = plants[i][0]-plants[i-1][0] if i else (0. if strike == -np.inf else 1.)
            last = i+1 == len(plants)
            dout = .55 if strike == -np.inf and name == "L" else 1.   # first lift from standing barely rolls
            off = np.inf if last else (strike+STANCE if strike > -np.inf else
                                       max(start+.02, (0. if name == "L" else .5)+STANCE))
            if q >= end-1e-6 and strike > start+end-.02:
                din = 0.                     # settles flat beside the other foot
            P, h = path_at(actor, np.array(q*stride)); h = float(h)
            P = P + side*halfw*np.array([np.cos(h), np.sin(h), 0])
            dn0 = strike+.52*STANCE if strike > -np.inf else max(start, off-.48*STANCE)
            rec.append(dict(q=q, strike=strike, off=off, din=min(din, 1.), dout=min(dout, 1.), P=P,
                            h=h-side*toe_out, dn0=dn0))

        def stance(r, f_):
            """Ankle, pitch and toe pitch at phase f_ (contact point fixed in the world)."""
            up = np.radians(19)*r["din"]*(1-np.clip((f_-r["strike"])/(.17*STANCE), 0, 1))**2 \
                if r["strike"] > -np.inf else np.zeros_like(f_)
            dn = np.radians(58)*r["dout"]*np.clip((f_-r["dn0"])/(r["off"]-r["dn0"]), 0, 1)**1.25 \
                if r["off"] < np.inf else np.zeros_like(f_)
            pit = up-dn; piv = np.where(up > 0, heel, ball); h = r["h"]
            c, sn = np.cos(pit), np.sin(pit)
            y = piv*(1-c) - ha*sn; z = -piv*sn + ha*c      # pivot - R*(piv,-ha), relative to the flat ankle
            return (r["P"] + y[..., None]*np.array([-np.sin(h), np.cos(h), 0]) + z[..., None]*np.array([0, 0, 1.]),
                    pit, dn)

        T = len(t)
        A, pit, toe, yaw, con = np.zeros((T, 3)), np.zeros(T), np.zeros(T), np.zeros(T), np.zeros(T, bool)
        done = np.zeros(T, bool)
        for i, r in enumerate(rec):
            m = (phi >= r["strike"]) & (phi < r["off"])
            if m.any():
                A[m], pit[m], toe[m] = stance(r, phi[m]); yaw[m] = r["h"]; con |= m; done |= m
            if i+1 == len(rec):
                break
            r2 = rec[i+1]; w = r2["strike"]-r["off"]
            m = (phi >= r["off"]) & (phi < r2["strike"])
            if m.any():
                u = (phi[m]-r["off"])/w; e = 1e-4
                a = stance(r, r["off"]-np.array([e, 0.])); b = stance(r2, r2["strike"]+np.array([0., e]))
                span = np.linalg.norm(b[0][0]-a[0][1])
                m0, m1 = (a[0][1]-a[0][0])/e*w, (b[0][1]-b[0][0])/e*w
                m0 = m0*min(1, 1.1*span/max(np.linalg.norm(m0), 1e-9))
                m1 = m1*min(1, .6*span/max(np.linalg.norm(m1), 1e-9))
                U = u[:, None]
                A[m] = ((2*U**3-3*U*U+1)*a[0][1] + (U**3-2*U*U+U)*m0 + (3*U*U-2*U**3)*b[0][0] + (U**3-U*U)*m1)
                A[m, 2] += .030*H*(2.1-1.1*min(1, span/stride))*np.sin(np.pi*u)**2
                g = K.smoothstep(0, .82, u)
                pit[m] = a[1][1]*(1-g) + b[1][0]*g
                toe[m] = a[2][1]*(1-K.smoothstep(0, .35, u))
                yaw[m] = r["h"] + (r2["h"]-r["h"])*K.smoothstep(0, 1, u)
                done |= m
        if not done.all():
            raise RuntimeError("footstep plan has a gap")
        out[name] = (A, pit, toe, yaw, con)
    return out, phi, s, sp


def wander(t, seed, period):
    """Smooth zero-mean noise in about -1..1. Every period divides LOOP, so idle people repeat exactly each loop."""
    r = np.random.default_rng(seed); a = r.uniform(0, 2*np.pi, 3)
    k = [2*np.pi*max(1, round(LOOP/(period*q)))/LOOP for q in (1, .43, .21)]
    return (np.sin(k[0]*t+a[0]) + .6*np.sin(k[1]*t+a[1]) + .35*np.sin(k[2]*t+a[2]))/1.6


def evaluate(actor, t):
    """World pose at times t: {'J':{bone:[T,3]}, 'R':{bone:[T,3,3]}, 'reach':[T], 'contact':...}"""
    t = np.atleast_1d(np.asarray(t, float)); var = actor["variant"]; S = var["_skel"] = skeleton(var)
    if actor.get("ride"):
        import people_ride
        return people_ride.evaluate(actor, t)
    H, seed, pose = var["height"], var["seed"], actor["pose"]; g = habits(var); mate = actor.get("mate", 0.)
    ft, phi, s, sp = feet(actor, t, S)
    root, head = path_at(actor, s)
    dt = float(np.median(np.diff(t))) if len(t) > 1 else 1/60
    w = np.clip(sp/max(actor["speed"], 1e-6), 0, 1) if actor["speed"] > 0 else np.zeros(len(t))
    w = smooth(w, .12/dt)
    vf = np.clip(actor["speed"]/1.35, .4, 1.5); wi = 1-w
    c1, s1 = np.cos(2*np.pi*(phi-.04)), np.sin(2*np.pi*(phi-.04))      # left strike at phase 0
    shift = np.tanh(2.2*wander(t, seed+1, 13.))*wi                     # idle weight shift
    look = wander(t, seed+2, 9.); br = np.sin(2*np.pi*t/4.+seed)
    age = 1.0 if var["kind"] == "senior" else 0.

    B = rz(head)                                                       # travel frame
    right, fwd = B[..., :, 0], B[..., :, 1]
    # Left stance is centred near phase .31, so the body sways left (-X) there.
    sway = -.013*H*w*np.sin(2*np.pi*(phi-.06)) + .030*H*shift
    turn = np.radians(6.0)*vf*w*c1*g["turn"]                                 # left strike: left hip leads
    lst = -np.radians(3.4)*g["hip"]*w*np.sin(2*np.pi*(phi-.06)) + np.radians(4.8)*shift
    lean = np.radians(1.5 + 2.0*vf + g["lean"])*w + np.radians(9)*age + np.radians(9 if pose == "poles" else 0)
    PR = B @ rz(-turn) @ ry(-lst) @ rx(-lean*.35)
    hipoff = {n: S[f"thigh_{n}"]-S["pelvis"] for n, _ in SIDES}
    l1, l2 = S["thigh_R"][2]-S["shin_R"][2], S["shin_R"][2]-S["foot_R"][2]
    P = root + sway[:, None]*right + (-.012*H*wi)[:, None]*fwd
    # Highest pelvis both legs allow, smoothed in time (a loaded foot may then miss its mark by a few mm), gives the natural inverted-pendulum vault.
    lim = []
    for n, _ in SIDES:
        d = ft[n][0]-(P + app(PR, hipoff[n]))
        lim.append(ft[n][0][:, 2] + np.sqrt(np.maximum(((l1+l2)*(.9985*w+.9988*wi))**2-d[:, 0]**2-d[:, 1]**2, 1e-4))
                   - app(PR, hipoff[n])[:, 2])
    env = np.minimum(*lim)
    z = smooth(env, .050/dt) - (.0030*w+.0006*wi)*H
    P = P.copy(); P[:, 2] = z
    J, R = {"pelvis": P}, {"pelvis": PR}
    reach = np.zeros(len(t))
    for n, _ in SIDES:
        A, pit, toe, yaw, _c = ft[n]
        hip = P + app(PR, hipoff[n]); FR = rz(yaw) @ rx(pit)
        pole = K.unit(rz(yaw)[..., :, 1] + fwd)
        knee, end, over = two_bone(hip, A, l1, l2, pole)
        reach = np.maximum(reach, over)
        hinge = np.cross(pole, np.array([0, 0, 1.]))
        J.update({f"thigh_{n}": hip, f"shin_{n}": knee, f"foot_{n}": end})
        R.update({f"thigh_{n}": limb_R(knee-hip, hinge), f"shin_{n}": limb_R(end-knee, hinge), f"foot_{n}": FR})
        J[f"toe_{n}"] = end + app(FR, S[f"toe_{n}"]-S[f"foot_{n}"]); R[f"toe_{n}"] = FR @ rx(toe)

    chest_turn = np.radians(5.5)*vf*w*c1*g["turn"] - np.radians(9)*mate*(.4+.6*wi)
    CR = B @ rz(chest_turn + np.radians(3)*look*wi) @ ry(lst*.60) @ rx(-lean - np.radians(.7)*br*wi)
    SR = B @ rz((chest_turn-turn)*.5) @ ry(-lst*.2) @ rx(-lean*.7)
    J["spine"] = P + app(PR, S["spine"]-S["pelvis"]); R["spine"] = SR
    J["chest"] = J["spine"] + app(SR, S["chest"]-S["spine"]); R["chest"] = CR
    J["neck"] = J["chest"] + app(CR, S["neck"]-S["chest"])
    down = {"phone": 30, "chat": 3, "vendor": 14, "poles": 12}.get(pose, 4) + (g["head"] if pose != "phone" else 0)
    say = K.smoothstep(-.25, .45, wander(t, actor.get("talk", seed)+40, 5.)*(1 if actor.get("first", True) else -1))      # turns at speaking
    hy = np.radians({"look": 38, "wait": 20, "chat": 16, "phone": 4}.get(pose, 14))*look*(.35+.65*wi)
    if mate or pose == "chat":                                         # eyes go to the companion and away again
        hy = hy*.35 - np.radians(46)*mate*K.smoothstep(-.5, .3, wander(t, seed+9, 7.)+.5*(1-say))
    HR = B @ rz(hy) @ rx(-np.radians(down) + np.radians(3)*wander(t, seed+3, 6.) + np.radians(1.6)*g["nod"]*w*np.cos(4*np.pi*(phi-.10)) + (np.radians(3)*say*np.sin(2*np.pi*t/1.25+seed) if mate or pose == "chat" else 0))
    R["neck"] = B @ rz(hy*.5) @ rx(-lean*.5-np.radians(down)*.45); R["head"] = HR
    J["head"] = J["neck"] + app(R["neck"], S["head"]-S["neck"])

    ab = np.radians(4.5 + g["out"] + 5*max(var.get("weight", 0), 0) + 4*var.get("bulk", 0))
    la, lf = .172*H, .148*H
    umb = var.get("umbrella"); hold = var.get("hold", 1.0)
    J["prop"], R["prop"] = J["pelvis"], PR
    for n, side in SIDES:
        sh = J["chest"] + app(CR, S[f"uarm_{n}"]-S["chest"])
        amp = np.radians(18)*vf*(.55 if age or pose == "pockets" else 1.)*g["arm"]*(g["left"] if side < 0 else 1)*(.45 if var.get("bag") in ("tote", "cross") and side < 0 else 1)
        sw = side*amp*w*c1 - np.radians(1)*w + np.radians(2)*wander(t, seed+5, 7.)*wi
        el = np.radians(g["elbow"]) + np.radians(9)*vf*w*(1+side*c1)*.9 + np.radians(4)*wi
        D = np.stack([np.full_like(sw, side*np.sin(ab)), np.sin(sw)*np.cos(ab), -np.cos(sw)*np.cos(ab)], -1)
        e = np.stack([np.full_like(sw, side*np.sin(ab*.2)), np.sin(sw+el), -np.cos(sw+el)], -1)
        elbow = sh + la*app(CR, K.unit(D)); wrist = elbow + lf*app(CR, K.unit(e))
        hinge = CR[..., :, 0]; target = None; roll = None
        if umb and side == hold:
            target = np.array([side*.080*H, .150*H, .735*H]); roll = "grip"
        elif pose == "phone" and side == (-hold if umb else hold):
            target = np.array([side*.035*H, .185*H, .705*H]); roll = "palm"
        elif pose == "coffee" and side == (-hold if umb else hold):
            sip = K.smoothstep(.55, .95, wander(t, seed+7, 10.))[:, None]; target = np.array([side*.075*H, .165*H, .655*H])*(1-sip)+np.array([side*.030*H, .125*H, .835*H])*sip; roll = "grip"
        elif pose == "strap" and side == -1 and var.get("bag") in ("tote", "cross", "backpack"):
            target = np.array([side*.080*H, .095*H, .735*H])
        elif pose == "crossed" and not umb:
            target = np.array([-side*.055*H, (.115 if side > 0 else .098)*H, (.665 if side > 0 else .680)*H])
        elif pose == "hips" and side == (1 if seed % 2 else -1) and not umb:
            target = np.array([side*.105*H, .020*H, .585*H])
        elif pose == "cane" and side == 1:
            target = np.array([.135*H, .080*H, .470*H])
        elif pose == "vendor":
            a_ = 2*np.pi*(t/3.75+(.0 if side > 0 else .37))+seed; rr = K.smoothstep(-.6, .6, wander(t, seed+12+int(side), 6.)); target = np.stack([side*.10*H+.10*rr*np.sin(a_*.5*2), .20*H+.12*rr+.035*np.sin(a_), .565*H+.055*rr*(1+np.cos(a_))], 1)
        elif pose == "poles":                                           # the hand rides above a planted tip
            c_ = side*np.cos(2*np.pi*(phi-.04)); target = np.stack([np.full(len(t), side*.150*H), .140*H+.085*H*c_, .600*H+.030*H*c_], 1); roll = "grip"
        elif pose == "pockets" or (pose == "wait" and seed % 3 == 0):
            target = np.array([side*.118*H, .040*H, .535*H])
        elif (pose == "chat" or pose == "talk") and side == (1 if seed % 2 or umb and hold < 0 else -1):      # one hand talks while its owner does
            q = (say*(.65+.35*np.tanh(3*wander(t, seed+8, 4.5))))[:, None]; b_ = np.stack([.030*H*np.sin(2*np.pi*t/1.5+seed), .025*H*np.sin(2*np.pi*t/1.25), .035*H*np.sin(2*np.pi*t/.9375+seed)], 1)
            rest_ = np.array([side*.128*H, .045*H+0, .500*H])+(np.array([0, .055*H, .010*H])*(side*w*c1)[:, None]); target = rest_*(1-q)+(np.array([side*.105*H, .150*H, .640*H])+b_)*q
        if target is not None:
            loc = np.broadcast_to(target, (len(t), 3)) - S["chest"]
            T = J["chest"] + app(CR, loc) + (.004*H*np.sin(4*np.pi*phi)*w)[:, None]*np.array([0, 0, 1.])
            pole = app(CR, np.array([side*.55, -.6, -.75]))
            elbow, wrist, _o = two_bone(sh, T, la, lf, pole)
            hinge = np.cross(wrist-elbow, elbow-sh); hinge = K.unit(hinge)
            hinge = hinge*np.sign((hinge*CR[..., :, 0]).sum(-1, keepdims=True)+1e-9)
        J.update({f"uarm_{n}": sh, f"farm_{n}": elbow, f"hand_{n}": wrist})
        R0 = limb_R(S[f"farm_{n}"]-S[f"uarm_{n}"], np.array([1., 0, 0]))
        for b, d in ((f"uarm_{n}", elbow-sh), (f"farm_{n}", wrist-elbow)):
            R[b] = limb_R(d, hinge) @ R0.T
        R[f"hand_{n}"] = R[f"farm_{n}"] @ (R0 @ rx(np.full(len(t), np.radians(24 if roll == "palm" else 7 if roll else 10))) @ R0.T)
        if umb and side == hold:
            sax = R0 @ np.array([0, 0, -1.])
            J["prop"] = wrist + app(R[f"hand_{n}"], sax*.052*H)
            R["prop"] = B @ rx(-np.radians(5)*w*vf) @ ry(np.radians(-3*side) + np.radians(1.5)*wander(t, seed+6, 3.1))
    if not umb:
        J["prop"] = J["hand_R"]; R["prop"] = R["hand_R"]
    hn = "R" if (-hold if umb else hold) > 0 else "L"; sd = 1 if hn == "R" else -1; R0 = limb_R(S[f"farm_{hn}"]-S[f"uarm_{hn}"], np.array([1., 0, 0])); fin = R[f"hand_{hn}"] @ (R0 @ np.array([0, 0, -1.]))
    if pose == "phone":                                                # screen squarely toward the eyes
        o = J[f"hand_{hn}"] + fin*.055*H + app(B, np.array([0., -.012, .030])); eye = J["head"] + app(HR, np.array([0, .05*H, .065*H])); f_ = K.unit(o-eye); x_ = K.unit(np.cross(f_, np.array([0, 0, 1.]))); J["phone"], R["phone"] = o, np.stack([x_, f_, np.cross(x_, f_)], -1)
    elif pose == "coffee":
        J["cup"] = J[f"hand_{hn}"] + fin*.045*H + app(B, np.array([-sd*.030, .012, .0])); R["cup"] = B @ rx(np.radians(28)*sip[:, 0])
    elif pose == "cane":
        J["cane"] = J["hand_R"] + fin_(R["hand_R"], S)*.040*H; R["cane"] = B @ rx(np.radians(9)*w*c1)
    elif pose == "poles":
        for n, side in SIDES:                                          # tip stays behind the hand and swings through off the ground
            c_ = side*np.cos(2*np.pi*(phi-.04)); J[f"pole_{n}"] = J[f"hand_{n}"] + fin_(R[f"hand_{n}"], S, n)*.035*H; R[f"pole_{n}"] = B @ rx(-np.radians(16)+np.radians(13)*c_) @ ry(np.radians(4*side)*np.ones(len(t)))
    return dict(J=J, R=R, reach=reach, contact={n: ft[n][4] for n, _ in SIDES}, feet=ft, root=root,
                heading=head, phase=phi)


def fin_(Rh, S, n="R"):
    """Direction of the fingers for a posed hand."""
    R0 = limb_R(S[f"farm_{n}"]-S[f"uarm_{n}"], np.array([1., 0, 0])); return Rh @ (R0 @ np.array([0, 0, -1.]))


def matrices(actor, t):
    """Per-bone rotation quaternion and rest-to-pose offset; [T,B,4], [T,B,3] in world space."""
    E = evaluate(actor, t); S = actor["variant"]["_skel"]
    q = np.stack([K.quat_track(E["R"][b]) for b in BONES], 1)
    loc = np.stack([E["J"][b]-S[b] for b in BONES], 1)
    return q, loc


# ---------- crowd planning ----------
def _variants():
    from people_body import variant
    return variant


def plan_crosswalk(a, b, width=4., n=8, t_green=0., t_clear=12., seed=0, season="autumn", umbrella=0.,
                   both_ways=True, exit_run=8.):
    """People wait at both kerbs, start after t_green and are clear of the a-b line by t_clear."""
    variant = _variants(); r = np.random.default_rng([seed, 11])
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.linalg.norm((b-a)[:2])); f = (b-a)/np.linalg.norm(b-a)
    side = np.array([f[1], -f[0], 0.])
    gap = 1.12 if umbrella else .78
    lanes = int((width/2 if both_ways else width)//gap)
    if lanes < 1:
        raise ValueError(f"crosswalk width {width} m is too narrow for {gap} m spacing")
    groups = [(n+1)//2, n//2] if both_ways else [n, 0]
    out = []
    for g, cnt in enumerate(groups):
        if not cnt:
            continue
        rows = -(-cnt//lanes)
        slots = [(k//lanes, k % lanes) for k in range(cnt)]
        lane_v = np.clip(r.normal(1.36, .10, lanes), 1.15, 1.6)
        p0, d, sd = (a, f, side) if g == 0 else (b, -f, -side)
        for row, lane in slots:
            back = .35 + 1.25*row
            react = .35 + .30*row + r.uniform(0, .35)
            t0 = t_green + react; ramp = .8
            avail = t_clear - t0 - .5*ramp
            dist = L + back + .45
            need = dist/avail if avail > 0 else np.inf
            if need > 2.0:
                raise ValueError(f"{n} people cannot clear {L:.1f} m by t={t_clear}: needs {need:.2f} m/s")
            v = max(lane_v[lane]*(1-.012*row), need*1.02)
            off = (lane+.5)*gap if both_ways else (lane-(lanes-1)/2)*gap
            j = r.uniform(-.06, .06)
            q0 = p0 + sd*(off+j) - d*back; q0[2] = p0[2]
            q1 = q0 + d*(L+back+back+exit_run)
            kz = f[2]*(1 if g == 0 else -1)
            q1[2] = q0[2] + kz*(L)
            var = variant(int(r.integers(1 << 30)), season, umbrella=bool(r.random() < umbrella))
            act = make_actor(var, [q0, q1], v, t0, ramp_in=ramp,
                             pose=r.choice(["wait", "wait", "look", "pockets", "phone"]))
            act["clear"] = float(t0 + dist/v + .5*ramp); act["visible"] = (-np.inf, t0+duration(act))
            out.append(act)
    return out


def clear_time(actors):
    """Latest time any crosswalk actor leaves the carriageway."""
    return max(x["clear"] for x in actors if "clear" in x)


def arclen(points):
    return float(K.arclen_path(points)[0][-1])


def offset_path(points, off):
    u, p = K.arclen_path(points); g = K.unit(np.gradient(p, axis=0)*[1, 1, 0])
    return p + off*np.stack([g[:, 1], -g[:, 0], np.zeros(len(g))], 1)


def plan_sidewalk(points, width=3., per_100m=6., t0=0., t1=60., seed=0, season="autumn", umbrella=0.,
                  both_ways=True):
    """Steady through-walkers. Lanes share a speed, so nobody walks through anybody."""
    variant = _variants(); r = np.random.default_rng([seed, 12])
    gap = 1.12 if umbrella else .8
    lanes = max(1, int(width//gap)); out = []
    for k in range(lanes):
        back = both_ways and k >= (lanes+1)//2
        P = offset_path(points, (k-(lanes-1)/2)*gap)
        P = P[::-1] if back else P
        L = K.arclen_path(P)[0][-1]; v = float(np.clip(r.normal(1.3, .13), .95, 1.6))
        mean = 100*lanes/max(per_100m, 1e-6)
        x = L - r.uniform(0, mean)
        while x > -v*(t1-t0):
            ts = t0 - x/v
            var = variant(int(r.integers(1 << 30)), season, umbrella=bool(r.random() < umbrella))
            act = make_actor(var, P, v, ts, phase0=r.random(), pose=r.choice(["walk", "walk", "walk", "pockets", "phone"],
                                                                            p=[.3, .3, .22, .13, .05]))
            act["visible"] = (ts, ts+L/v)
            out.append(act)
            x -= max(1.7, r.exponential(mean))
    return out


def plan_idle(spots, t0=0., t1=60., seed=0, season="autumn", umbrella=0., poses=("wait", "phone", "chat", "pockets")):
    variant = _variants(); r = np.random.default_rng([seed, 13]); out = []
    for x, y, z, h in spots:
        a = idle_actor(variant(int(r.integers(1 << 30)), season, umbrella=bool(r.random() < umbrella)),
                       (x, y, z), h, str(r.choice(poses)), r.random())
        a["visible"] = (t0, t1); out.append(a)
    return out


def plan_hikers(points, n=2, t0=0., t1=8., seed=0, season="autumn"):
    """Hikers in file, spaced along the trail, moving through the whole interval."""
    variant = _variants(); r = np.random.default_rng([seed, 14])
    L = K.arclen_path(points)[0][-1]; v = .95
    if v*(t1-t0) + 2.4*(n-1) > L:
        raise ValueError(f"trail of {L:.1f} m is too short for {n} hikers over {t1-t0:.1f} s")
    out = []
    for i in range(n):
        x = 2.4*(n-1-i) + r.uniform(0, .5)*(i == 0)
        a = make_actor(variant(int(r.integers(1 << 30)), season, kind="hiker"), points, v, t0-x/v, phase0=r.random())
        a["visible"] = (t0, t1); out.append(a)
    return out
