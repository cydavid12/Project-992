"""Sun, moon, exposure and the full sky state for every place. numpy only, no bpy. See SKY_API.md."""
import datetime as _dt
import json
import math
import os

import numpy as np

import season as _season
from season import as_date, as_datetime, profile, rng, smooth

HERE = os.path.dirname(os.path.abspath(__file__))
D2R, R2D = math.pi / 180, 180 / math.pi
TUNNEL_EV = 6.0      # shared dark section, identical for all ten seams
LAMP_REF_EV = 4.0
OBLIQUITY = 23.4366 * D2R

# Cloud layer: (name, base m, top m, cover 0..1, extinction per m, feature size m). Heights are above the road.
_CI, _CU, _SC = ("cirrus", 8500, 9300), ("cumulus", 1300, 2500), ("stratocumulus", 1200, 1900)
WEATHER = {
    # direct: mean sun through cloud gaps. trans: share of horizontal daylight kept. vis: visibility cap km. wind: added m/s.
    "clear":       dict(layers=[(*_CU, .06, .02, 1500), (*_CI, .16, .0006, 5200)], direct=1.0, trans=.98, vis=999, rain=0, snow=0, wind=0),
    "haze":        dict(layers=[(*_CI, .24, .0006, 6000)], direct=1.0, trans=.9, vis=9, rain=0, snow=0, wind=-1),
    "broken":      dict(layers=[(*_CU, .48, .025, 1900), (*_CI, .3, .0007, 5200)], direct=.8, trans=.72, vis=60, rain=0, snow=0, wind=2),
    "cloudy":      dict(layers=[(*_SC, .8, .02, 1700), (*_CI, .4, .0008, 6000)], direct=.22, trans=.42, vis=35, rain=0, snow=0, wind=1),
    "overcast":    dict(layers=[("stratus", 800, 1700, 1.0, .016, 2400)], direct=0, trans=.22, vis=14, rain=0, snow=0, wind=1),
    "mist":        dict(layers=[("stratus", 220, 560, .88, .012, 900), (*_SC, .5, .012, 1700)], direct=.12, trans=.35, vis=1.2, rain=0, snow=0, wind=-2),
    "drizzle":     dict(layers=[("stratus", 500, 1500, 1.0, .018, 1900)], direct=0, trans=.18, vis=7, rain=.18, snow=0, wind=2),
    "rain":        dict(layers=[("nimbostratus", 600, 3400, 1.0, .014, 2600)], direct=0, trans=.12, vis=6, rain=.5, snow=0, wind=3),
    "heavy_rain":  dict(layers=[("nimbostratus", 450, 4600, 1.0, .018, 3000)], direct=0, trans=.07, vis=2.6, rain=1, snow=0, wind=5),
    "shower":      dict(layers=[("cumulus_congestus", 750, 4800, .5, .022, 3200), (*_CI, .3, .0007, 5200)], direct=.55, trans=.5, vis=16, rain=.6, snow=0, wind=4),
    "storm":       dict(layers=[("cumulonimbus", 650, 8200, .94, .02, 4200)], direct=0, trans=.06, vis=5, rain=.9, snow=0, wind=7),
    "snow":        dict(layers=[("nimbostratus", 500, 2300, .99, .012, 2200)], direct=.03, trans=.28, vis=2.8, rain=0, snow=.6, wind=1),
    "snow_shower": dict(layers=[("cumulus", 700, 2600, .68, .018, 2300), (*_CI, .3, .0007, 5200)], direct=.3, trans=.45, vis=7, rain=0, snow=.45, wind=4),
    "dust":        dict(layers=[(*_CI, .2, .0005, 6000)], direct=.95, trans=.75, vis=1.8, rain=0, snow=0, wind=6),
    "recent_rain": dict(layers=[(*_SC, .52, .02, 1700), (*_CI, .35, .0007, 5200)], direct=.65, trans=.6, vis=28, rain=0, snow=0, wind=1),
}
_ALIAS = dict(marine_cloud="cloudy", damp_overcast="overcast", broken_clouds="broken", broken_cloud="broken", steady_rain="rain", thunderstorm="storm",
              thunderstorms="storm", light_snow="snow", valley_fog="mist", bright_sun="clear", sun_snowbanks="clear", sea_haze="haze", thin_sea_haze="haze",
              passing_rain="shower", low_coastal_cloud="cloudy", high_sun="clear", clear_high_sun="clear", drifting_mist="mist", warm_shower="shower",
              humid_broken="broken", tropical_shower="shower", distant_storm="storm", dry_clear="clear", high_haze="haze", windblown_dust="dust",
              brief_rain="rain", dry_evening="clear", dry="clear", light_rain="rain", recently_wet="recent_rain", snow_showers="snow_shower",
              wind_driven_rain="rain", cloud="cloudy", sleet="rain", fog="mist")


def weather_id(name):
    k = str(name).lower().replace("-", "_").replace(" ", "_")
    k = _ALIAS.get(k, k)
    if k not in WEATHER:
        raise ValueError(f"unknown weather {name!r}; expected one of {sorted(WEATHER)} or an alias")
    return k


# ---------------------------------------------------------------- time

def _nth_sunday(year, month, n):
    if n > 0:
        d = _dt.date(year, month, 1)
        return d + _dt.timedelta(days=(6 - d.weekday()) % 7 + 7 * (n - 1))
    d = _dt.date(year, month, 31)
    return d - _dt.timedelta(days=(d.weekday() + 1) % 7)


def dst_hours(slug, date):
    """The place's own summer-time shift. Independent of the Mac's timezone."""
    kind = profile(slug)["dst"]
    if kind == "EU":
        a, b = _nth_sunday(date.year, 3, -1), _nth_sunday(date.year, 10, -1)
    elif kind == "US":
        a, b = _nth_sunday(date.year, 3, 2), _nth_sunday(date.year, 11, 1)
    else:
        return 0
    return int(a <= date < b)


def julian(slug, date, hour):
    """Days from J2000 (TT-UT ignored) for local wall-clock hour, scalar or array."""
    p = profile(slug)
    return date.toordinal() - 730120 - .5 + (np.asarray(hour, float) - p["utc"] - dst_hours(slug, date)) / 24


def _hour(w):
    return w.hour + w.minute / 60 + w.second / 3600 + w.microsecond / 3.6e9


# ---------------------------------------------------------------- astronomy (low precision almanac, sun ~0.01 deg, moon ~0.3 deg)

def _ecl_to_eq(lon, lat):
    ce, se = math.cos(OBLIQUITY), math.sin(OBLIQUITY)
    x, y, z = np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)
    return np.arctan2(y * ce - z * se, x), np.arcsin(np.clip(y * se + z * ce, -1, 1))


def _sun_eq(n):
    L, g = (280.460 + .9856474 * n) * D2R, (357.528 + .9856003 * n) * D2R
    lon = L + (1.915 * np.sin(g) + .020 * np.sin(2 * g)) * D2R
    ra, dec = _ecl_to_eq(lon, np.zeros_like(lon))
    return ra, dec, lon


def _moon_eq(n):
    s = lambda a, b: np.sin((a + b * n) * D2R)
    lon = 218.316 + 13.176396 * n + 6.289 * s(134.963, 13.064993) - 1.274 * s(-100.737, -11.316494) + .658 * s(235.700, 24.381498) \
        + .214 * s(269.926, 26.129986) - .186 * s(357.529, .985600) - .114 * s(186.544, 26.458700)
    lat = 5.128 * s(93.272, 13.229350) + .281 * s(228.235, 26.294343) + .278 * s(41.691, -.164357) + .173 * s(142.428, 11.152148)
    ra, dec = _ecl_to_eq(lon * D2R, lat * D2R)
    return ra, dec, lon * D2R


def sidereal(slug, n):
    return (280.46062 + 360.98564737 * n + profile(slug)["lon"]) * D2R


def eq_to_altaz(ra, dec, lst, lat):
    H = lst - ra
    sl, cl = math.sin(lat), math.cos(lat)
    alt = np.arcsin(np.clip(np.sin(dec) * sl + np.cos(dec) * cl * np.cos(H), -1, 1))
    az = np.arctan2(-np.cos(dec) * np.sin(H), np.sin(dec) * cl - np.cos(dec) * np.cos(H) * sl)
    return alt, np.mod(az, 2 * math.pi)


def _refract(alt):
    d = np.maximum(np.asarray(alt) * R2D, -2)
    r = 1.02 / np.tan((d + 10.3 / (d + 5.11)) * D2R) / 60
    return alt + np.where(np.asarray(alt) * R2D > -2, np.maximum(r, 0), 0) * D2R


def direction(alt, az, north_deg=0.0):
    a = az - north_deg * D2R
    return [math.cos(alt) * math.sin(a), math.cos(alt) * math.cos(a), math.sin(alt)]


def sun_altitudes(slug, date, hours):
    """Vectorised apparent altitude in radians for an array of local hours."""
    n = julian(slug, date, hours)
    ra, dec, _ = _sun_eq(n)
    return _refract(eq_to_altaz(ra, dec, sidereal(slug, n), profile(slug)["lat"] * D2R)[0])


def sun_position(slug, when, north_deg=0.0):
    w = as_datetime(when)
    n = julian(slug, w.date(), _hour(w))
    ra, dec, _ = _sun_eq(n)
    alt, az = eq_to_altaz(ra, dec, sidereal(slug, n), profile(slug)["lat"] * D2R)
    alt = float(_refract(alt))
    return {"alt": alt, "az": float(az), "dir": direction(alt, float(az), north_deg), "ra": float(ra), "dec": float(dec)}


def moon_position(slug, when, north_deg=0.0):
    w = as_datetime(when)
    n = julian(slug, w.date(), _hour(w))
    ra, dec, lon = _moon_eq(n)
    sra, sdec, slon = _sun_eq(n)
    alt, az = eq_to_altaz(ra, dec, sidereal(slug, n), profile(slug)["lat"] * D2R)
    alt = float(_refract(alt - .0166 * np.cos(alt)))  # horizontal parallax
    age = float(np.mod(lon - slon, 2 * math.pi))
    cos_e = float(np.sin(dec) * np.sin(sdec) + np.cos(dec) * np.cos(sdec) * np.cos(ra - sra))
    # Position angle of the lit limb in the sky frame, from screen-up towards the sun.
    s = sun_position(slug, w)
    limb = math.atan2(math.cos(s["alt"]) * math.sin(s["az"] - float(az)),
                      math.sin(s["alt"]) * math.cos(alt) - math.cos(s["alt"]) * math.sin(alt) * math.cos(s["az"] - float(az)))
    return {"alt": alt, "az": float(az), "dir": direction(alt, float(az), north_deg), "ra": float(ra), "dec": float(dec),
            "illum": (1 - cos_e) / 2, "phase": age / (2 * math.pi), "bright_limb": limb}


def band_of(alt_deg):
    for limit, name in ((8, "day"), (2, "golden"), (-.833, "sunset"), (-6, "civil"), (-12, "nautical"), (-18, "astronomical")):
        if alt_deg >= limit:
            return name
    return "night"


def day_info(slug, date):
    """Rise, set and twilight times for one local calendar day. None means the crossing never happens that day."""
    date = as_date(date)
    h = np.arange(0, 24 + 1e-9, 1 / 60)
    a = sun_altitudes(slug, date, h) * R2D
    out = {"slug": slug, "date": date.isoformat(), "min_alt_deg": round(float(a.min()), 2), "max_alt_deg": round(float(a.max()), 2),
           "day_length_h": round(float((a[:-1] > -.27).mean() * 24), 2)}  # apparent centre at -0.27 deg = upper limb touching

    def cross(level):
        up = down = None
        for i in np.nonzero(np.diff(np.sign(a - level)))[0]:
            t = float(h[i] + (level - a[i]) / (a[i + 1] - a[i]) / 60)
            if a[i + 1] > a[i]:
                up = round(t, 3)
            else:
                down = round(t, 3)
        return up, down

    for name, level in (("sun", -.27), ("civil", -6), ("nautical", -12), ("astronomical", -18)):
        out[name + ("rise" if name == "sun" else "_dawn")], out[name + ("set" if name == "sun" else "_dusk")] = cross(level)
    m = out["min_alt_deg"]
    out["night_kind"] = "midnight_sun" if m > -.27 else "white_night" if m > -6 else "nautical_twilight" if m > -12 else "astronomical_twilight" if m > -18 else "dark"
    out["polar_night"] = out["max_alt_deg"] < -.27
    out["solar_noon"] = round(float(h[int(a.argmax())]), 2)
    return out


# ---------------------------------------------------------------- light and exposure

_LUX = ((20, 3.74, 3.97, -4.07, 1.47), (5, 3.05, 13.28, -45.98, 64.33), (-.8, 2.88, 22.26, -207.64, 1034.30),
        (-5, 2.88, 21.81, -258.11, -858.36), (-12, 2.70, 12.17, -431.69, -1899.83), (-18, 13.84, 262.72, 1447.42, 2797.93))


def daylight_lux(alt_deg):
    """Clear-sky horizontal illuminance, Explanatory Supplement fit. Zero contribution below -18 degrees."""
    for limit, a, b, c, d in _LUX:
        if alt_deg >= limit:
            x = alt_deg / 90
            return 10 ** (a + b * x + c * x * x + d * x ** 3)
    return 0.0


def camera_ev(lux, night_ev, snow_cover=0.0):
    """Incident metering with a soft floor at the place's night level and a gentle low-key bias in dim light."""
    ev = math.log2(max(lux, 1e-6) / 2.5)
    ev += .10 * max(0.0, 12 - ev)          # twilight renders darker than a meter would ask for
    ev += .5 * snow_cover * smooth(4, 12, ev)  # keep sunlit snow under clipping
    ev = max(ev, night_ev - 8)
    return math.log2(2 ** ev + 2 ** night_ev)


def ev_multiplier(ev):
    return 1000 / (1.2 * 2 ** ev)


def _light(slug, w, weather, snow=None):
    p = profile(slug)
    alt = float(sun_altitudes(slug, w.date(), _hour(w))) * R2D
    lux = daylight_lux(alt) * WEATHER[weather]["trans"]
    if snow is None:
        snow = _season.monthly(p["snow"], w.date())
    # A low sun strikes walls and the car far harder than the road, so the meter also sees part of it square on.
    square = 0.0
    if alt > -.3 and WEATHER[weather]["direct"] > 0:
        import sky_atmosphere
        vis = min(_season.monthly(p["vis"], w.date()), WEATHER[weather]["vis"]) * 1000
        t = sky_atmosphere.transmittance_to_space({"fog": {"visibility_m": vis}, "alt_m": p["alt_m"], "weather": weather}, math.sin(alt * D2R))
        square = 1000 * sky_atmosphere.SUN_KLUX * WEATHER[weather]["direct"] * float(t @ np.array([.2126, .7152, .0722])) * (1 - max(0, math.sin(alt * D2R)))
    ev = camera_ev(lux + p["art_lux"] + .3 * square, p["night_ev"], snow)
    return alt, lux, ev + (1.25 if WEATHER[weather]["direct"] > .5 else .3) * smooth(-7, -2, alt) * smooth(10, 3, alt)  # expose a low-sun sky for its colour


def exposure_curve(slug, date, weather="clear", minutes=None):
    d, weather = as_date(date), weather_id(weather)
    a, b = profile(slug)["slot"]
    out = []
    for m in (range(a, b + 1, 6) if minutes is None else minutes):
        w = _dt.datetime(d.year, d.month, d.day) + _dt.timedelta(minutes=min(m, 1439))
        alt, lux, ev = _light(slug, w, weather)
        out.append({"hour": round(m / 60, 3), "sun_alt_deg": round(alt, 2), "band": band_of(alt), "ev100": round(ev, 2), "lux": float(f"{lux:.4g}")})
    return out


def tunnel_ev(ev_in, ev_out, s):
    if s < .4:
        return ev_in + (TUNNEL_EV - ev_in) * smooth(.03, .4, s)
    return TUNNEL_EV + (ev_out - TUNNEL_EV) * smooth(.6, .97, s)


def adapt_ev(ev_now, ev_target, dt):
    tau = .7 if ev_target > ev_now else 1.6  # stopping down is quicker than opening up
    return ev_target + (ev_now - ev_target) * math.exp(-dt / tau)


# ---------------------------------------------------------------- full state

def _aurora(slug, w, alt, cover, seed):
    if slug not in ("norway", "iceland"):
        return {"allowed": False, "intensity": 0.0, "reason": "latitude"}
    dark = smooth(-10, -14, alt)
    if dark <= 0:
        return {"allowed": False, "intensity": 0.0, "reason": "sky too bright"}
    if cover > .6:
        return {"allowed": False, "intensity": 0.0, "reason": "cloud"}
    level = rng("aurora", slug, w.date(), seed).betavariate(2.2, 2.0)  # activity varies night to night
    return {"allowed": True, "intensity": round((.5 + .5 * level) * dark * (1 - cover), 3), "reason": "clear darkness"}


def sky_state(slug, when, weather="clear", seed=0, north_deg=0.0):
    import sky_atmosphere
    p, w, weather = profile(slug), as_datetime(when), weather_id(weather)
    wx, sea, g = WEATHER[weather], _season.season_state(slug, w), rng("sky", slug, w.date(), weather, seed)
    sun, moon = sun_position(slug, w, north_deg), moon_position(slug, w, north_deg)
    alt, lux, ev = _light(slug, w, weather, sea["snow_cover"])

    clouds, open_sky = [], 1.0
    prevailing, speed = p["wind_from"] + g.gauss(0, 18), max(1.0, p["wind"] + wx["wind"] + g.gauss(0, .8))
    layers = list(wx["layers"])
    if slug == "elysium":
        layers.insert(0, ("cloud_sea", -900, -420, .93, .02, 2600))
    for name, base, top, cover, dens, scale in layers:
        if cover < 1:
            cover = min(.99, max(.02, cover + g.uniform(-.06, .06) * (cover > .1)))
        aloft = speed * (1 + max(0, base) / 3500)
        to = (prevailing + 180 - north_deg + max(0, base) / 500) * D2R  # veers with height
        clouds.append({"name": name, "base_m": base, "top_m": top, "cover": round(cover, 3), "density": dens, "scale_m": scale,
                       "wind": [round(aloft * math.sin(to), 3), round(aloft * math.cos(to), 3)], "tint": list(p["cloud_tint"]), "seed": g.randrange(1 << 20)})
        if base > 0:
            open_sky *= 1 - cover * (.35 if name == "cirrus" else 1)
    cover = round(1 - open_sky, 3)

    vis = min(sea["visibility_km"], wx["vis"]) * 1000
    if weather == "snow" and not sea["freezing"]:
        vis *= 1.3
    if weather == "dust":
        fog_rgb = [.86, .62, .38]
    else:
        fog_rgb = [.9 * c for c in p["haze_tint"]]
    fog = {"visibility_m": round(vis), "density_per_m": 3.912 / vis, "height_m": 90 if vis < 2000 and weather == "mist" else 700 if vis < 15000 else 1200, "color": fog_rgb}

    st = {"slug": slug, "when": w.isoformat(), "date": w.date().isoformat(), "hour": round(_hour(w), 4), "weather": weather, "seed": seed, "north_deg": north_deg,
          "band": band_of(alt), "season": sea, "clouds": clouds, "cover": cover, "fog": fog, "lst": float(np.mod(sidereal(slug, julian(slug, w.date(), _hour(w))), 2 * math.pi)),
          "lat_deg": p["lat"], "alt_m": p["alt_m"], "wind_mps": round(speed, 2), "wind_from_deg": round((prevailing - north_deg) % 360, 1), "rain": wx["rain"], "snow": wx["snow"]}
    snow = sea["snow_cover"]
    st["ground_albedo"] = [round(a * (1 - snow) + .78 * snow, 3) for a in p["albedo"]]

    trans = sky_atmosphere.transmittance_to_space(st, sun["dir"][2])
    toa = sky_atmosphere.SUN_KLUX
    sun.update(alt_deg=round(alt, 3), az_deg=round(sun["az"] * R2D, 3), above=alt > -.27, direct=wx["direct"], angular_radius=.00465,
               klux=[float(t * toa * wx["direct"]) for t in trans])
    lit = smooth(-1, 4, moon["alt"] * R2D) * moon["illum"] ** 1.6
    tm = sky_atmosphere.transmittance_to_space(st, moon["dir"][2])
    gain = min(10, 3.6 * 2 ** p["night_ev"])  # artistic: moonlight must read at 1/60 s
    moon.update(alt_deg=round(moon["alt"] * R2D, 3), az_deg=round(moon["az"] * R2D, 3), above=moon["alt"] > -.004, gain=gain, angular_radius=.00452,
                klux=[float(t * c * .00032 * lit * gain * (wx["direct"] if wx["direct"] > .1 else 0) * smooth(-2, -9, alt)) for t, c in zip(tm, (.92, .97, 1.08))])

    st["sun"], st["moon"], st["day"] = sun, moon, day_info(slug, w.date())
    st["exposure"] = {"ev100": round(ev, 3), "multiplier": ev_multiplier(ev), "night_ev": p["night_ev"], "blender_exposure": 0.0,
                      "lamp_gain": round(2 ** (p["night_ev"] - ev), 6), "vehicle_lamp_gain": round(2 ** (.35 * (p["night_ev"] - ev)), 4)}
    moon["klux_open"] = float(.00032 * lit * gain * smooth(-2, -9, alt) * (.25 + .75 * max(wx["direct"], 1 - cover)))  # moonlight on top of the cloud, for the sky itself
    st["clear_klux"] = daylight_lux(alt) / 1000
    st["ambient_klux"] = float(f"{lux / 1000:.4g}")
    moonwash = 1 - .55 * moon["illum"] * smooth(0, 15, moon["alt"] * R2D)
    city = max([s[2] for s in p["glow"]], default=0)
    st["stars"] = {"visibility": round(smooth(-7, -15, alt) * (1 - cover) * moonwash * (1 - .92 * smooth(.01, .06, city)) * min(1, vis / 12000), 4), "moonwash": round(moonwash, 3)}
    st["aurora"] = _aurora(slug, w, alt, cover, seed)
    st["glow"] = [{"az": (az - north_deg) * D2R, "width": wd * D2R, "strength": round(s * (1 + 2.6 * cover) * smooth(1, -5, alt), 5), "color": list(c)} for az, wd, s, c in p["glow"]]
    st["lightning"] = {"per_minute": 2.4 if weather == "storm" else 0.0, "az": g.uniform(0, 2 * math.pi), "spread": .9}
    st["rainbow"] = rainbow(st)
    st["meteors"] = _meteor_state(st)
    # Low sun is shot near daylight balance, so it stays warm; city nights are corrected part of the way.
    night_k = 4400 if p["art_lux"] >= 3 else 5000
    day_k = 5500 + 700 * cover
    k = day_k + 500 * smooth(12, 4, alt) * (1 - cover)
    k += (night_k - k) * smooth(-4, -10, alt)
    st["white_balance_k"] = round(k)
    return st


# ---------------------------------------------------------------- events

def rainbow(state):
    """Primary bow sits 42 deg from the antisolar point, so it vanishes once the sun is above 42 deg."""
    alt, wx = state["sun"]["alt_deg"], state["weather"]
    out = {"visible": False, "reason": "", "axis": [-c for c in state["sun"]["dir"]], "primary_deg": [40.6, 42.4], "secondary_deg": [50.3, 53.6],
           "top_alt_deg": round(42.0 - alt, 2), "strength": 0.0}
    if wx not in ("shower", "recent_rain"):
        out["reason"] = "needs sunlit rain"
    elif alt < 1.5:
        out["reason"] = "sun too low"
    elif alt > 39:
        out["reason"] = "sun too high, bow below horizon"
    elif state["sun"]["direct"] < .3:
        out["reason"] = "sun hidden"
    else:
        out.update(visible=True, reason="sun behind the viewer, rain ahead", strength=round((.9 if wx == "shower" else .4) * smooth(39, 30, alt) * smooth(1.5, 7, alt), 3))
    return out


def lightning_schedule(state, duration, seed=0):
    li, t, out = state["lightning"], 0.0, []
    if li["per_minute"] <= 0:
        return out
    g = rng("lightning", state["slug"], state["when"], seed)
    while True:
        t += max(4.0, g.expovariate(li["per_minute"] / 60))
        if t >= duration:
            return out
        dist = g.uniform(2800, 11000)
        kind = "ground" if g.random() < .3 else "cloud"
        out.append({"t": round(t, 3), "az": round((li["az"] + g.gauss(0, li["spread"])) % (2 * math.pi), 4), "dist_m": round(dist), "kind": kind,
                    "peak": round(g.uniform(.45, 1) * min(1, 5000 / dist), 3), "strokes": g.choice([1, 2, 2, 3]), "height_m": round(state["clouds"][-1]["base_m"] + g.uniform(300, 1800)),
                    "thunder_delay": round(dist / 340, 2), "seed": g.getrandbits(31)})


def lightning_envelope(strike, t):
    """Fast rise, slow tail. Later return strokes only lengthen the tail, so brightness never dips and re-fires."""
    x = t - strike["t"]
    if x < 0 or x > 1.6:
        return 0.0
    hold = .05 * (strike["strokes"] - 1)
    return (smooth(0, .045, x) if x < .045 else 1.0 if x < .045 + hold else math.exp(-(x - .045 - hold) / .17)) * (1 - smooth(1.2, 1.6, x))


def lightning_bolt(strike):
    """Main channel plus branches as [{'points': [[x,y,z]...], 'radius': m}], observer at origin."""
    if strike["kind"] != "ground":
        return []
    g = np.random.default_rng(strike["seed"])
    centre = np.array([math.sin(strike["az"]) * strike["dist_m"], math.cos(strike["az"]) * strike["dist_m"]])
    side = np.array([math.cos(strike["az"]), -math.sin(strike["az"])])

    def channel(top, bottom, jag):
        pts = np.array([top, bottom], float)
        for _ in range(7):  # midpoint displacement
            seg = pts[1:] - pts[:-1]
            size = np.linalg.norm(seg, axis=1, keepdims=True)
            mid = (pts[1:] + pts[:-1]) / 2 + g.normal(0, 1, seg.shape) * size * jag * np.array([1, 1, .35])
            pts = np.insert(pts, np.arange(1, len(pts)), mid, axis=0)
        return pts

    lean = side * g.uniform(-350, 350)
    main = channel([*(centre + lean), strike["height_m"]], [*centre, 0], .11)
    out = [{"points": main.round(2).tolist(), "radius": .9}]
    for i in sorted(g.choice(np.arange(8, 90), size=int(g.integers(4, 9)), replace=False)):
        a = main[i]
        ln = a[2] * g.uniform(.2, .55)
        end = a + np.array([*(side * ln * g.uniform(.4, 1) * g.choice([-1, 1])), -ln * g.uniform(.5, .95)])
        out.append({"points": channel(a, end, .13)[::2].round(2).tolist(), "radius": round(float(g.uniform(.25, .5)), 2)})
    return out


def _meteor_state(state):
    d, r = as_date(state["when"]), _season.rules()
    best = None
    for s in r["meteor_showers"]:
        if not _season._span(d, s["start"], s["end"]):
            continue
        peaks = [_season._mmdd(y, s["peak"]) for y in (d.year - 1, d.year, d.year + 1)]
        off = min(abs((d - q).days + state["hour"] / 24 - .1) for q in peaks)
        alt, az = eq_to_altaz(s["ra_deg"] * D2R, s["dec_deg"] * D2R, state["lst"], state["lat_deg"] * D2R)
        rate = s["zhr"] * math.exp(-.69 * off / s["half_width_days"]) * max(0, math.sin(float(alt)))
        if rate > .5 and (best is None or rate > best["zenith_rate"]):
            best = {"shower": s["id"], "zenith_rate": rate, "radiant": direction(float(alt), float(az), state["north_deg"]), "speed_kms": s["speed_kms"]}
    vis = state["stars"]["visibility"]
    base = r["meteor_sporadic_per_hour"]
    out = {"shower": None, "radiant": None, "speed_kms": 40, "zenith_rate": 0.0, **(best or {})}
    out["zenith_rate"] = round(out["zenith_rate"], 2)
    out["per_hour"] = round((out["zenith_rate"] + base) * vis, 2)
    return out


def meteor_schedule(state, duration, seed=0):
    m, out, t = state["meteors"], [], 0.0
    if m["per_hour"] <= .05:
        return out
    g = rng("meteor", state["slug"], state["when"], seed)
    share = m["zenith_rate"] / (m["zenith_rate"] + _season.rules()["meteor_sporadic_per_hour"])
    while True:
        t += g.expovariate(m["per_hour"] / 3600)
        if t >= duration:
            return out
        alt, az = math.asin(g.uniform(.26, .97)), g.uniform(0, 2 * math.pi)
        a = np.array(direction(alt, az))
        member = m["radiant"] is not None and g.random() < share
        away = a - np.array(m["radiant"]) if member else np.array([g.gauss(0, 1), g.gauss(0, 1), -abs(g.gauss(0, .7))])
        away = away - a * float(a @ away)  # tangent to the sky at the start point
        n = float(np.linalg.norm(away))
        if n < 1e-6:
            continue
        sep = math.acos(max(-1, min(1, float(a @ np.array(m["radiant"]))))) if member else 1.2
        length = g.uniform(5, 17) * D2R * max(.25, math.sin(sep))
        b = a * math.cos(length) + away / n * math.sin(length)
        if b[2] < .05:
            continue
        speed = m["speed_kms"] if member else g.uniform(20, 55)
        dur = max(.15, min(1.2, 95 / max(.25, float(a[2])) * length / speed))
        out.append({"t": round(t, 3), "dur": round(dur, 3), "start": a.round(5).tolist(), "end": b.round(5).tolist(),
                    "mag": round(3.2 - g.expovariate(.9), 2), "shower": m["shower"] if member else None})


# ---------------------------------------------------------------- app table

def write_light_table(path=None, step_days=5, year=2027):
    """Per place, every few days: light at slot start, middle and end. Year-to-year drift is under half a degree."""
    path = path or os.path.join(HERE, "calendar_light.json")
    d0, places = _dt.date(year, 1, 1), {}
    for slug in _season.SLUGS:
        a, b = profile(slug)["slot"]
        rows = []
        for k in range(0, 365, step_days):
            d = d0 + _dt.timedelta(days=k)
            c = exposure_curve(slug, d, "clear", (a, (a + b) // 2, b))
            i = day_info(slug, d)
            rows.append({"date": d.strftime("%m-%d"), "alt": [x["sun_alt_deg"] for x in c], "band": [x["band"] for x in c], "ev": [x["ev100"] for x in c],
                         "night": i["night_kind"], "sunrise": i["sunrise"], "sunset": i["sunset"], "summer_time": dst_hours(slug, d)})
        places[slug] = {"slot_min": [a, b], "latitude": profile(slug)["lat"], "rows": rows}
    doc = {"version": 1, "generated_by": "World/sky.py write_light_table", "fields": "alt, band, ev at slot start, middle, end under a clear sky; times are local hours, null when the sun does not cross",
           "nearest_row": "use the last row whose date is not after today; if summer_time differs from the row's, shift lookups by one hour or call sky.py offline", "places": places}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, separators=(",", ":"))
    return path
