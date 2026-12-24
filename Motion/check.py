"""Numeric check of a track: python3 Motion/check.py spec.json ...   Exit code 1 if a requirement fails."""
import json, os, sys
import numpy as np
from constants import C, CAM, DRV, DT, V, WHEELS
from track import build, PRE, TUN, CAM_KEYS, SPRUNG

HULL = np.array([[x * s, y, z] for y, x, z in C["silhouette"] for s in (-1, 1)])
TYRE = np.array([[-V["track_rear"] / 2, 0, 0], [V["track_rear"] / 2, 0, 0]])
F = 0.5 / np.tan(np.radians(CAM["hfov_deg"]) / 2)
ASPECT = CAM["aspect"][0] / CAM["aspect"][1]


def project(c, i, pts):
    """Image x, y in 0..1 (y down) of car points for the samples i."""
    cy, sy, p = np.cos(c["yaw"][i])[:, None], np.sin(c["yaw"][i])[:, None], c["road_pitch"][i][:, None]
    X, Y = pts[:, 0] * cy - pts[:, 1] * sy, pts[:, 0] * sy + pts[:, 1] * cy
    d = np.stack([X + (c["x"] - c["cam_x"])[i][:, None], Y + (c["y"] - c["cam_y"])[i][:, None],
                  pts[:, 2] + pts[:, 1] * np.tan(p) + (c["z"] - c["cam_z"])[i][:, None]])
    a, q = c["cam_yaw"][i][:, None], c["cam_pitch"][i][:, None]
    r, f = d[0] * np.cos(a) + d[1] * np.sin(a), -d[0] * np.sin(a) + d[1] * np.cos(a)
    f, u = f * np.cos(q) + d[2] * np.sin(q), d[2] * np.cos(q) - f * np.sin(q)
    return 0.5 + F * r / f, 0.5 - (F * u / f - CAM["shift_y"]) * ASPECT


def check(path):
    with open(path) as f:
        spec = json.load(f)
    clips, meta = build(spec, os.path.dirname(os.path.abspath(path)))
    ok, lp = True, clips["loop"]
    N = meta["clips"]["loop"]["frames"] * 4

    def line(name, val, good=True, unit=""):
        nonlocal ok
        ok &= bool(good)
        print("  %-34s %s %s%s" % (name, val, unit, "" if good else "   <-- FAIL"))

    print("%s: %.1f m, %.0f s, pace %.2f" % (spec["id"], meta["loop_length"], N * DT, meta["pace"]))
    for n, c in clips.items():
        i = np.arange(PRE, PRE + meta["clips"][n]["frames"] * 4 + 1)
        j = c["j"][i]
        lim = 1.02
        line(n + " speed / accel / jerk", "%.1f..%.1f / %.2f..%.2f / %.2f..%.2f" % (c["v"][i].min(), c["v"][i].max(), c["a"][i].min(), c["a"][i].max(), j.min(), j.max()),
             -j.min() <= DRV["jerk_brake"] * lim and j.max() <= (DRV["jerk_drive"] if n == "loop" else DRV["jerk_brake"]) * lim and c["a"][i].min() > -2.5 and c["a"][i].max() < 2.05)
        kap = np.tan(c["steer"][i]) / V["wheelbase"]
        line(n + " lateral accel max", "%.2f" % np.abs(c["v"][i] ** 2 * kap).max(), np.abs(c["v"][i] ** 2 * kap).max() <= 1.15 * C["surfaces"][spec["surface"]]["lateral"], "m/s2")
        x, y = project(c, i, HULL)
        w = x.max(1) - x.min(1)
        t = project(c, i, TYRE)[1].max(1)
        line(n + " car width in frame", "%.1f%%..%.1f%%" % (100 * w.min(), 100 * w.max()), w.min() >= .22 and w.max() <= .35)
        line(n + " tyre contact height", "%.1f%%..%.1f%%" % (100 * t.min(), 100 * t.max()), t.min() >= .795 and t.max() <= .865)
        mid = project(c, i[::4], np.array([[0, 0, .6]]))[0][:, 0]
        line(n + " car centre in frame", "%.1f%%..%.1f%%; 2nd diff max %.3f px at 2560" % (100 * mid.min(), 100 * mid.max(), 2560 * np.abs(np.diff(mid, 2)).max()), .35 < mid.min() and mid.max() < .65)
        acc = np.gradient(np.gradient(c["cam_yaw"], DT), DT)[i]
        line(n + " camera yaw accel max", "%.2f" % np.degrees(np.abs(acc).max()), True, "deg/s2")
    a, b = PRE, PRE + N
    psi = meta["yaw_step"]
    worst = {}
    for k in ("v", "a", "steer", "heave", "pitch", "roll", *("road_" + w for w in WHEELS), "cam_yaw", "cam_pitch", "brake", "indicator_l", "indicator_r", "gear", "rpm"):
        worst[k] = abs(lp[k][b] - lp[k][a] - (psi if k == "cam_yaw" else 0))
    line("loop close: v, a, steer", "%.1e m/s, %.1e m/s2, %.1e rad" % (worst["v"], worst["a"], worst["steer"]), max(worst["v"], worst["a"], worst["steer"]) < 1e-4)
    line("loop close: heave, pitch, roll", "%.1e m, %.1e, %.1e rad" % tuple(worst[k] for k in SPRUNG), max(worst[k] for k in SPRUNG) < 1e-5)
    rel = lambda i: np.array([(lp["cam_x"] - lp["x"])[i] + 1j * (lp["cam_y"] - lp["y"])[i]]) * np.exp(-1j * lp["yaw"][i])
    e = abs(rel(a) - rel(b))[0]
    line("loop close: camera position, yaw", "%.1e m, %.1e rad" % (e, worst["cam_yaw"]), e < 1e-4 and worst["cam_yaw"] < 1e-5)
    s = [(lp["spin_" + w][b] - lp["spin_" + w][a]) / 2 / np.pi for w in WHEELS]
    line("wheel turns", ", ".join("%.6f" % t for t in s) + "; radius trim %.3f%%" % (100 * meta["radius_trim"]), max(abs(t - round(t)) for t in s) < 1e-6 and meta["radius_trim"] < .002)
    line("lamps and gear close", "max %.2f, rpm %.1f" % (max(worst[k] for k in ("brake", "indicator_l", "indicator_r", "gear")), worst["rpm"]), max(worst[k] for k in ("brake", "indicator_l", "indicator_r", "gear", "rpm")) < 1)
    M = meta["clips"]["arrival"]["frames"] * 4          # samples in a tunnel half
    E = int(round((TUN["transit_seconds"] - TUN["slot_seconds"]) % (N * DT) / DT))  # loop sample the arrival joins
    for n, c, i, r in (("departure frame 0", clips["departure"], PRE, PRE), ("arrival end = loop frame %d" % (E // 4), clips["arrival"], PRE + M, PRE + E)):
        # Compare value, and slope across the join with the loop's own slope there.
        res = {k: max(abs(c[k][i] - lp[k][r]), DT * abs((c[k][i + 1] - c[k][i - 1]) - (lp[k][r + 1] - lp[k][r - 1])) / 2 / DT) for k in
               ("x", "y", "z", "yaw", "v", "a", "steer", *SPRUNG, *CAM_KEYS, *("spin_" + w for w in WHEELS), "brake", "indicator_l", "indicator_r")}
        k = max(res, key=res.get)
        line(n + " worst channel", "%s %.1e" % (k, res[k]), res[k] < 2e-3)
    line("camera steps blended at the joins", {n: "%.3f m, %.2f deg" % (np.hypot(m["cam_x"], m["cam_y"]), np.degrees(m["cam_yaw"])) for n, m in meta["join_mismatch_before_blend"].items()})
    line("tunnel mouth from the join", ", ".join("%s %.0f m" % (n, v) for n, v in meta["mouth_from_join"].items()) + "; inside %.0f / %.0f m" % (
        meta["clips"]["departure"]["distance"] - meta["mouth_from_join"]["departure"], meta["clips"]["arrival"]["distance"] - meta["mouth_from_join"]["arrival"]))
    pose = []
    for n, i in (("departure", PRE + M), ("arrival", PRE)):
        c = clips[n]
        r = ((c["cam_x"] - c["x"])[i] + 1j * (c["cam_y"] - c["y"])[i]) * np.exp(-1j * c["yaw"][i])
        pose.append((r.real, r.imag, (c["cam_z"] - c["z"])[i], c["cam_yaw"][i] - c["yaw"][i], c["v"][i], c["steer"][i]))
    line("dark middle: departure vs arrival", "camera %.3f m, %.3f deg; speed %.4f m/s" % (np.linalg.norm(np.subtract(*pose)[:3]), np.degrees(abs(pose[0][3] - pose[1][3])), abs(pose[0][4] - pose[1][4])), np.linalg.norm(np.subtract(*pose)[:3]) < .05)
    for st in spec.get("stops", []):
        z = lp["v"][a:b] < 1e-6
        line("stop", "%.2f s still at s=%.4f (asked %.4f); wheel creep %.1e rad" % (z.sum() * DT, lp["s"][a:b][z].mean(), st["s"], np.ptp(lp["spin_FL"][a:b][z])), z.sum() > 60 and abs(lp["s"][a:b][z].mean() - st["s"]) < .15)
    line("gear at the joins", "arrival %d, loop %d" % (clips["arrival"]["gear"][PRE + M], lp["gear"][PRE + E]), clips["arrival"]["gear"][PRE + M] == lp["gear"][PRE + E])
    line("body motion max", "heave %.1f mm, pitch %.2f deg, roll %.2f deg" % (1e3 * np.abs(lp["heave"]).max(), np.degrees(np.abs(lp["pitch"]).max()), np.degrees(np.abs(lp["roll"]).max())))
    line("frames to render", {n: "%d of %d" % (c["rendered"], c["frames"]) for n, c in meta["clips"].items()})
    return ok


if __name__ == "__main__":
    sys.exit(0 if all([check(p) for p in sys.argv[1:]]) else 1)
