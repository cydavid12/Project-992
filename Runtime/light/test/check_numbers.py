"""python3 check_numbers.py PREFIX...   Compares engine output with World/sky_atmosphere.py (independent numpy code)."""
import json, os, sys, math, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../World"))
import sky, sky_atmosphere as A
A.RAY, A.OZ, SUNC = np.array([7.326, 14.262, 33.1]) * 1e-6, np.array([2.567, 1.716, .085]) * 1e-6, np.array([1.1084, .9762, .9174])   # tools/fit_spectrum.py
_air = A.air
def air(st):
    keep, A.RAY = A.RAY, np.array([5.802, 13.558, 33.1]) * 1e-6; a = _air(st); A.RAY = keep; return a
A.air = air
for p in sys.argv[1:]:
    j = json.load(open(p + ".json")); G = np.fromfile(p + "_sky.bin", np.float16).reshape(192, 256, 4)[..., :3].astype(float)
    st = sky.sky_state(j["slug"], j["when"], j["weather"]); st["fog"]["visibility_m"] = j["vis"]; d = j["sun_dir"]; body = np.array([d[0], -d[2], d[1]])
    R = SUNC * A.sky_dome(st, body, 256, 192)                                   # rows -6..90 deg, columns azimuth -180..180
    el = A.EL0 + (np.arange(192) + .5) / 192 * 96; x = np.sign(el) * np.sqrt(abs(el) / 90); row = (x + .4) / 1.4 * 191
    i = np.minimum(row.astype(int), 190); f = (row - i)[:, None, None]; E = np.roll(G[i] * (1 - f) + G[i + 1] * f, 128, 1)
    ok = el > 1; r = E[ok] / R[ok]; l = np.log2(np.clip(r, 1e-6, None))
    irr = A.irradiance(E); card = np.array(j["card"]); expect = .18 / math.pi * (np.array(j["sun_klux"]) * max(d[1], 0) + irr)
    print(f'{j["slug"]} {j["when"]} {j["weather"]}: sky/reference median {np.median(r, (0,1)).round(3)} spread {l.std():.3f} stops, worst {abs(l).max():.2f}; sky klux {irr.round(2)} (reference {A.irradiance(R).round(2)}, rig estimate {np.round(j["sky_klux"],2)}); '
          f'grey card {card.round(4)} kcd/m2, expected {expect.round(4)}, ratio {(card / expect).round(3)}')
