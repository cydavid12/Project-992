"""Measures a clear Poly Haven sky and finds the visibility that explains it. python3 photo_sky.py HDR lat lon unixtime [vis...]
Prints the sun's place in the picture against the almanac, sky colour and brightness by direction, and sun against sky."""
import sys, os, math, datetime as dt, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../World"))
import sky, sky_dome, sky_atmosphere as A, season
L = np.array([.2126, .7152, .0722])
def load(f):
    H = np.asarray(sky_dome.read_hdr(f), float); return H if H.shape[0] < H.shape[1] else H.transpose(1, 0, 2)
def measure(H):
    h, w, _ = H.shape; Y = H @ L; i = np.unravel_index(Y.argmax(), Y.shape); el = 90 - (np.arange(h) + .5) / h * 180; om = (np.pi / h) * (2 * np.pi / w) * np.cos(np.radians(el))
    az = np.arange(w) / w * 360; near = np.abs((az - az[i[1]] + 180) % 360 - 180)[None] ** 2 * np.cos(np.radians(el[i[0]])) ** 2 + (el[:, None] - el[i[0]]) ** 2 < 2.5 ** 2
    bg = np.median(H[(near == 0) & (np.abs(el[:, None] - el[i[0]]) < 6)], 0) if (near == 0).any() else 0
    E_sun = ((H - bg) * om[:, None, None] * near[..., None]).sum((0, 1)); up = np.where(el > 0, np.sin(np.radians(el)), 0)
    E_sky = (np.where(near[..., None], bg, H) * (om * up)[:, None, None]).sum((0, 1)); return el[i[0]], az[i[1]], E_sun, E_sky
if __name__ == "__main__":
    f, lat, lon, t = sys.argv[1], *map(float, sys.argv[2:5]); H = load(f); el, az, Es, Ek = measure(H)
    w = dt.datetime.fromtimestamp(t, dt.UTC).replace(tzinfo=None); n = w.date().toordinal() - 730120 - .5 + (w.hour + w.minute / 60) / 24
    ra, dec, _ = sky._sun_eq(n); alt, saz = sky.eq_to_altaz(ra, dec, math.radians(280.46062 + 360.98564737 * n + lon), math.radians(lat)); alt = float(sky._refract(alt))
    print(f"{os.path.basename(f)}: sun in picture {el:.2f} deg, almanac {math.degrees(alt):.2f}; sun square/sky level light {Es @ L / (Ek @ L):.2f}; sun rgb {np.round(Es / (Es @ L), 3)}, sky rgb {np.round(Ek / (Ek @ L), 3)}")
    h, W, _ = H.shape; S = math.radians(el)
    for vis in map(float, sys.argv[5:] or [20, 40, 80]):
        st = {"fog": {"visibility_m": vis * 1000}, "alt_m": 1500, "weather": "clear"}; d = [0, math.cos(S), math.sin(S)]
        D = A.sky_dome(st, d, 256, 96); T = A.transmittance_to_space(st, d[2]) * A.SUN_KLUX; I = A.irradiance(D)
        rows = []; e2 = A.EL0 + (np.arange(96) + .5); 
        for e in (5, 15, 30, 50, 75):
            for a in (30, 90, 180):
                p = np.median(H[int((90 - e) / 180 * h) + np.arange(-6, 7)][:, (int((az + a) / 360 * W) + np.arange(-12, 13)) % W], (0, 1)) + np.median(H[int((90 - e) / 180 * h) + np.arange(-6, 7)][:, (int((az - a) / 360 * W) + np.arange(-12, 13)) % W], (0, 1))
                m = D[int(np.abs(e2 - e).argmin()), int((a / 360 + .5) * 256) % 256]; rows.append((e, a, p / 2 / (Ek @ L), m / (I @ L)))
        r = np.array([[np.log2((q @ L) / (p @ L)), *(np.log2(q / (q @ L)) - np.log2(p / (p @ L)))] for _, _, p, q in rows])
        print(f"  vis {vis:3.0f} km: sun/sky {T @ L / (I @ L):.2f}, sun rgb {np.round(T / (T @ L), 3)}, sky rgb {np.round(I / (I @ L), 3)}; pattern error rms {r[:, 0].std():.2f} stops, colour error mean rgb {r[:, 1:].mean(0).round(2)}; by elevation " + " ".join(f"{e}:{r[k*3:k*3+3, 0].mean():+.2f}" for k, e in enumerate((5, 15, 30, 50, 75))))
