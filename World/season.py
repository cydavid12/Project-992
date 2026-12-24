"""Season profiles, climate suppression and calendar dressing for all ten places. numpy-free, deterministic. See SKY_API.md."""
import datetime as _dt
import json
import math
import os
import random
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
_RULES = None


def _p(**k):
    return k


# Monthly lists run January..December. Temperatures C, visibility km (clear air), snow 0..1 on the ground beside the road.
# Longitude/utc/dst give each place its own true solar noon; the Mac wall clock is used unconverted.
# glow: (compass bearing deg, half width deg, strength in display units at night_ev, linear rgb)
PROFILES = {
    "nocturne": _p(agent="07", slot=(0, 144), lat=48.0, lon=15.0, utc=1, dst="EU", alt_m=40, fictional=True,
        tmin=[-2, -1, 1, 5, 9, 13, 15, 14, 11, 7, 3, 0], tmax=[4, 6, 10, 15, 20, 23, 25, 25, 21, 15, 9, 5],
        vis=[16, 16, 20, 24, 26, 28, 28, 26, 22, 16, 14, 14], snow=[.25, .2, .05, 0, 0, 0, 0, 0, 0, 0, .02, .15], snow_line=[300, 400, 900] + [3000] * 7 + [900, 400],
        sea=[4, 4, 5, 8, 12, 16, 19, 19, 17, 13, 9, 6], humidity=.82, wind=5, wind_from=250, leaves=(100, 288, 322),
        cloud_tint=(.98, .99, 1.02), haze_tint=(.92, .96, 1.0), albedo=(.09, .09, .095), night_ev=3.5, art_lux=8,
        glow=[(20, 70, .05, (1, .58, .28)), (200, 90, .035, (1, .66, .4))],
        weather=dict(rain=40, overcast=30, broken=20, storm=10),
        tags=["window", "square", "bridge", "waterfront", "skyline", "park", "residential"]),
    "norway": _p(agent="08", slot=(144, 288), lat=68.2, lon=14.5, utc=1, dst="EU", alt_m=15, fictional=False,
        tmin=[-4, -4, -4, -1, 3, 7, 10, 10, 7, 2, -1, -3], tmax=[1, 1, 2, 5, 9, 13, 16, 15, 11, 6, 3, 2],
        vis=[45, 45, 50, 55, 60, 60, 55, 50, 50, 45, 45, 45], snow=[.8, .85, .8, .5, .1, 0, 0, 0, 0, .08, .4, .7], snow_line=[0, 0, 0, 150, 450, 800, 1100, 1200, 900, 400, 100, 0],
        sea=[5, 4, 4, 5, 7, 9, 12, 12, 11, 9, 7, 6], humidity=.76, wind=7, wind_from=230, leaves=(142, 252, 278),
        cloud_tint=(.96, .99, 1.04), haze_tint=(.88, .95, 1.05), albedo=(.07, .08, .1), night_ev=.0, art_lux=.4,
        glow=[(60, 16, .012, (1, .62, .32))],
        weather=dict(clear=35, cloudy=30, drizzle=20, snow=15),
        tags=["window", "village", "harbour", "waterfront", "residential", "roadside", "bridge", "meadow"]),
    "iceland": _p(agent="09", slot=(288, 432), lat=63.6, lon=-19.0, utc=0, dst=None, alt_m=40, fictional=False,
        tmin=[-3, -3, -3, 0, 3, 7, 9, 8, 5, 2, -1, -3], tmax=[3, 3, 4, 6, 9, 12, 14, 13, 10, 7, 4, 3],
        vis=[55, 55, 60, 65, 65, 60, 55, 55, 55, 55, 55, 55], snow=[.55, .6, .5, .25, .05, 0, 0, 0, 0, .05, .25, .5], snow_line=[0, 0, 100, 300, 600, 900, 1100, 1100, 900, 500, 200, 0],
        sea=[6, 6, 6, 7, 8, 10, 12, 12, 11, 9, 8, 7], humidity=.8, wind=9, wind_from=110, leaves=(145, 255, 280),
        cloud_tint=(.96, .99, 1.03), haze_tint=(.9, .96, 1.04), albedo=(.05, .055, .055), night_ev=.4, art_lux=.2,
        glow=[(285, 14, .008, (1, .6, .3))],
        weather=dict(broken=35, mist=30, rain=25, snow_shower=10),
        tags=["farm", "window", "roadside", "meadow", "bridge", "waterfront"]),
    "swiss-alps": _p(agent="10", slot=(432, 576), lat=46.6, lon=8.5, utc=1, dst="EU", alt_m=1900, fictional=False,
        tmin=[-11, -11, -8, -4, 1, 4, 6, 6, 3, 0, -6, -9], tmax=[-2, -2, 1, 5, 10, 14, 17, 16, 12, 8, 2, -1],
        vis=[80, 80, 75, 65, 60, 60, 55, 55, 65, 75, 80, 80], snow=[1, 1, 1, .9, .5, .15, .05, .03, .06, .2, .7, .95], snow_line=[600, 600, 900, 1400, 1900, 2500, 2900, 3000, 2700, 2300, 1400, 800],
        sea=[1, 1, 2, 4, 7, 11, 14, 14, 12, 8, 4, 2], humidity=.65, wind=4, wind_from=290, leaves=(140, 268, 300),
        cloud_tint=(1, 1, 1.01), haze_tint=(.9, .96, 1.05), albedo=(.14, .15, .13), night_ev=.6, art_lux=.5,
        glow=[(330, 18, .008, (1, .68, .42))],
        weather=dict(clear=35, snow=30, cloudy=25, mist=10),
        tags=["village", "window", "square", "residential", "meadow", "roadside", "bridge"]),
    "amalfi": _p(agent="11", slot=(576, 720), lat=40.63, lon=14.6, utc=1, dst="EU", alt_m=110, fictional=False,
        tmin=[7, 7, 9, 11, 15, 19, 22, 22, 19, 15, 11, 8], tmax=[13, 13, 16, 18, 23, 27, 30, 30, 26, 22, 17, 14],
        vis=[40, 40, 35, 32, 28, 24, 20, 20, 26, 32, 38, 40], snow=[0] * 12, snow_line=[1300, 1300, 1600, 2300] + [4000] * 6 + [2200, 1500],
        sea=[14, 14, 14, 15, 18, 22, 25, 26, 24, 21, 18, 16], humidity=.68, wind=4, wind_from=240, leaves=(85, 300, 335),
        cloud_tint=(1.02, 1, .98), haze_tint=(.98, .98, 1.0), albedo=(.17, .15, .11), night_ev=2, art_lux=3,
        glow=[(300, 40, .03, (1, .62, .32))],
        weather=dict(clear=55, haze=25, shower=15, cloudy=5),
        tags=["village", "window", "square", "marina", "waterfront", "roadside", "bridge", "hotel"]),
    "elysium": _p(agent="12", slot=(720, 864), lat=36.0, lon=0.0, utc=0, dst=None, alt_m=2600, fictional=True,
        tmin=[4, 4, 6, 8, 11, 14, 16, 16, 14, 11, 7, 5], tmax=[12, 13, 15, 18, 21, 24, 26, 26, 23, 19, 15, 12],
        vis=[70, 70, 65, 60, 55, 50, 48, 48, 55, 60, 65, 70], snow=[0] * 12, snow_line=[3400] * 3 + [4200] * 7 + [3600] * 2,
        sea=[14] * 12, humidity=.78, wind=5, wind_from=270, leaves=(90, 295, 335),
        cloud_tint=(1, 1, 1), haze_tint=(.9, .97, 1.05), albedo=(.11, .13, .08), night_ev=.0, art_lux=.3,
        glow=[], weather=dict(clear=40, broken=30, mist=20, shower=10),
        tags=["bridge", "roadside", "meadow"]),
    "miami": _p(agent="13", slot=(864, 1008), lat=25.78, lon=-80.15, utc=-5, dst="US", alt_m=8, fictional=False,
        tmin=[16, 17, 18, 21, 23, 25, 26, 26, 25, 23, 20, 18], tmax=[24, 25, 27, 28, 30, 32, 33, 33, 32, 30, 27, 25],
        vis=[32, 32, 30, 28, 24, 20, 20, 19, 19, 24, 28, 32], snow=[0] * 12, snow_line=[9000] * 12,
        sea=[23, 23, 24, 26, 28, 29, 30, 31, 30, 28, 26, 24], humidity=.74, wind=5, wind_from=105, leaves=None,
        cloud_tint=(1.01, 1, .995), haze_tint=(.96, .99, 1.02), albedo=(.2, .19, .165), night_ev=3.5, art_lux=8,
        glow=[(270, 80, .05, (1, .7, .45))],
        weather=dict(clear=40, broken=30, shower=25, storm=5),
        tags=["marina", "hotel", "residential", "waterfront", "storefront", "park", "harbour", "skyline", "bridge"]),
    "dubai": _p(agent="14", slot=(1008, 1152), lat=25.2, lon=55.27, utc=4, dst=None, alt_m=10, fictional=False,
        tmin=[15, 16, 18, 21, 25, 28, 30, 31, 28, 25, 21, 17], tmax=[24, 25, 28, 33, 38, 40, 41, 41, 39, 35, 30, 26],
        vis=[16, 15, 13, 12, 11, 10, 9, 9, 11, 13, 16, 17], snow=[0] * 12, snow_line=[9000] * 12,
        sea=[23, 22, 23, 26, 30, 32, 33, 34, 33, 31, 28, 25], humidity=.55, wind=5, wind_from=310, leaves=None,
        cloud_tint=(1.02, 1, .97), haze_tint=(1.06, .98, .86), albedo=(.33, .26, .175), night_ev=4, art_lux=12,
        glow=[(45, 75, .06, (1, .72, .46)), (225, 40, .03, (1, .7, .42))],
        weather=dict(clear=50, haze=25, dust=20, rain=5),
        tags=["skyline", "hotel", "bridge", "marina", "residential", "roadside", "waterfront"]),
    "new-york": _p(agent="15", slot=(1152, 1296), lat=40.75, lon=-73.98, utc=-5, dst="US", alt_m=12, fictional=False,
        tmin=[-3, -2, 2, 7, 13, 18, 21, 21, 17, 11, 6, 0], tmax=[4, 6, 10, 17, 22, 27, 29, 29, 25, 18, 12, 6],
        vis=[28, 28, 26, 24, 20, 17, 16, 16, 20, 24, 26, 28], snow=[.3, .35, .12, 0, 0, 0, 0, 0, 0, 0, .02, .18], snow_line=[0, 0, 300] + [3000] * 7 + [800, 200],
        sea=[4, 3, 5, 9, 14, 20, 24, 24, 21, 16, 11, 7], humidity=.63, wind=5, wind_from=290, leaves=(103, 295, 328),
        cloud_tint=(1, .995, 1), haze_tint=(.96, .98, 1.02), albedo=(.13, .125, .12), night_ev=4.5, art_lux=20,
        glow=[(270, 90, .09, (1, .72, .5)), (100, 70, .05, (1, .66, .42))],
        weather=dict(clear=30, recent_rain=30, rain=25, snow=15),
        tags=["storefront", "window", "hotel", "residential", "square", "waterfront", "park", "bridge", "skyline", "harbour"]),
    "tokyo": _p(agent="16", slot=(1296, 1440), lat=35.68, lon=139.7, utc=9, dst=None, alt_m=20, fictional=False,
        tmin=[1, 2, 5, 10, 15, 19, 23, 24, 21, 15, 9, 4], tmax=[10, 10, 14, 19, 24, 26, 30, 31, 27, 22, 17, 12],
        vis=[30, 28, 22, 18, 17, 14, 13, 14, 16, 22, 26, 30], snow=[.02, .02] + [0] * 10, snow_line=[500, 500, 900] + [4000] * 7 + [2000, 900],
        sea=[12, 11, 12, 15, 19, 22, 25, 27, 25, 21, 18, 14], humidity=.68, wind=4, wind_from=190, leaves=(92, 315, 345),
        cloud_tint=(1, .99, 1), haze_tint=(.98, .98, 1.0), albedo=(.12, .12, .12), night_ev=4.5, art_lux=20,
        glow=[(320, 95, .085, (1, .76, .58)), (90, 70, .05, (.95, .8, .72))],
        weather=dict(rain=35, heavy_rain=20, recent_rain=30, clear=15),
        tags=["storefront", "square", "waterfront", "park", "residential", "hotel", "bridge", "skyline"]),
}
SLUGS = list(PROFILES)


def profile(slug):
    if slug not in PROFILES:
        raise ValueError(f"unknown slug {slug!r}; expected one of {SLUGS}")
    return PROFILES[slug]


def rules():
    global _RULES
    if _RULES is None:
        with open(os.path.join(HERE, "calendar_rules.json"), encoding="utf-8") as f:
            _RULES = json.load(f)
    return _RULES


def as_datetime(when):
    if isinstance(when, str):
        when = _dt.datetime.fromisoformat(when)
    if isinstance(when, _dt.datetime):
        return when.replace(tzinfo=None)  # wall clock only
    if isinstance(when, _dt.date):
        return _dt.datetime(when.year, when.month, when.day)
    raise TypeError(f"expected ISO text, date or datetime, got {type(when).__name__}")


def as_date(when):
    return as_datetime(when).date()


def rng(*key):
    return random.Random(zlib.crc32("|".join(map(str, key)).encode()))


def smooth(a, b, x):
    if a == b:
        return float(x >= b)
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def monthly(values, date):
    """Interpolate a January..December list centred on mid month."""
    m = date.month - 1 + (date.day - 15.5) / 30.5
    i = math.floor(m)
    f = m - i
    return values[i % 12] * (1 - f) + values[(i + 1) % 12] * f


def temperature(slug, when):
    """Hour-of-day curve around the monthly range with one deterministic daily anomaly."""
    p, w = profile(slug), as_datetime(when)
    lo, hi = monthly(p["tmin"], w.date()), monthly(p["tmax"], w.date())
    h = w.hour + w.minute / 60
    diurnal = .5 + .5 * math.cos((h - 15) / 24 * 2 * math.pi)
    anomaly = max(-5, min(5, rng("temp", slug, w.date()).gauss(0, 2.0)))
    return lo + (hi - lo) * diurnal + anomaly


def _foliage(p, date):
    n = {"bud": 0.0, "green": 0.0, "turning": 0.0, "bare": 0.0}
    if p["leaves"] is None:
        n["green"] = 1.0
        return n
    leaf_out, turn, fall = p["leaves"]  # day of year: leaf out, first colour, bare
    d = date.timetuple().tm_yday
    out = smooth(leaf_out - 12, leaf_out + 16, d)
    gone = smooth((turn + fall) / 2, fall + 8, d)
    col = smooth(turn - 6, (turn + fall) / 2 + 2, d)
    alive = out * (1 - gone)
    n["bare"] = (1 - out) * (1 - .6 * smooth(leaf_out - 22, leaf_out - 4, d)) if d < 200 else gone
    n["turning"] = alive * col
    n["bud"] = max(0.0, 1 - out - n["bare"]) if d < 200 else 0.0
    n["green"] = max(0.0, 1 - n["bare"] - n["turning"] - n["bud"])
    return n


def _mmdd(year, text):
    m, d = map(int, text.split("-"))
    if (m, d) == (2, 29):
        try:
            return _dt.date(year, m, d)
        except ValueError:
            return _dt.date(year, 2, 28)
    return _dt.date(year, m, d)


def _span(date, start, end):
    """(start, end) dates of the MM-DD window containing `date`, or None. Handles wrap over New Year."""
    for y in (date.year - 1, date.year):
        a, b = _mmdd(y, start), _mmdd(y, end)
        if b < a:
            b = _mmdd(y + 1, end)
        if a <= date <= b:
            return a, b
    return None


def easter(year):
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    q = h + l - 7 * m + 114
    return _dt.date(year, q // 31, q % 31 + 1)


def islamic_date(date):
    """Tabular civil Hijri (year, month, day)."""
    n = date.toordinal() - 227015  # 1 Muharram AH 1 = 19 July 622 proleptic Gregorian, ordinal 227015
    year = (30 * n + 10646) // 10631
    start = (year - 1) * 354 + (3 + 11 * year) // 30
    month = min(12, math.ceil((n - 29 - start) / 29.5) + 1)
    month = max(1, month)
    return year, month, n - start - math.ceil(29.5 * (month - 1)) + 1


def _window(date, w, birthday=None):
    """(start, end) of the window that contains date, or None."""
    t, one = w["type"], _dt.timedelta(days=1)
    if t == "fixed":
        return _span(date, w["start"], w["end"])
    if t == "birthday":
        return _span(date, birthday, birthday) if birthday else None
    anchors = []
    if t == "nth_weekday":
        for y in (date.year - 1, date.year, date.year + 1):
            if w["n"] > 0:
                first = _dt.date(y, w["month"], 1)
                anchors.append(first + one * ((w["weekday"] - first.weekday()) % 7 + 7 * (w["n"] - 1)))
            else:
                last = _dt.date(y + w["month"] // 12, w["month"] % 12 + 1, 1) - one
                anchors.append(last - one * ((last.weekday() - w["weekday"]) % 7))
    elif t == "easter":
        anchors = [easter(date.year)]
    elif t == "table":
        anchors = [_dt.date.fromisoformat(d) for d in w["dates"]]
    elif t == "islamic_month":
        # Walk from just outside the padding to find the month itself.
        for k in range(-w["before"], w["after"] + 1):
            d = date - one * k
            _, m, day = islamic_date(d)
            if m == w["month"]:
                a = d - one * (day - 1)
                b = a
                while islamic_date(b + one)[1] == w["month"]:
                    b += one
                return a - one * w["before"], b + one * w["after"]
        return None
    else:
        raise ValueError(f"unknown calendar type {t!r}")
    for a in anchors:
        if a - one * w["before"] <= date <= a + one * w["after"]:
            return a - one * w["before"], a + one * w["after"]
    return None


def _ramp(date, span, ramp):
    a, b = span
    if not ramp:
        return 1.0
    return min(1.0, ((date - a).days + 1) / (ramp + 1), ((b - date).days + 1) / (ramp + 1))


def bloom(slug, date):
    out, date = {}, as_date(date)
    for r in rules()["bloom"]:
        if slug not in r["slugs"]:
            continue
        span = _span(date, r["start"], r["end"])
        if not span:
            continue
        a, b = span
        peak = _mmdd(a.year, r["peak"])
        if peak < a:
            peak = _mmdd(a.year + 1, r["peak"])
        # Warm or cold springs shift the peak a few days, fixed for the whole season.
        shift = rng("bloom", slug, r["plant"], a.year).uniform(-4, 4)
        x = (date - peak).days - shift
        half = max(3, ((peak - a) if x < 0 else (b - peak)).days)
        v = 1 - smooth(0, half, abs(x))
        if v > .01:
            out[r["plant"]] = {"amount": round(v, 3), "placement": [t for t in r["placement"] if t in profile(slug)["tags"]] or r["placement"],
                               "petal_fall": bool(r.get("petal_fall_after_peak") and x > 0)}
    return out


def season_name(date):
    # All ten places are in the northern hemisphere.
    md = (date.month, date.day)
    return "winter" if md < (3, 1) or md >= (12, 1) else "spring" if md < (6, 1) else "summer" if md < (9, 1) else "autumn"


def season_state(slug, when):
    p, w = profile(slug), as_datetime(when)
    d, t = w.date(), temperature(slug, w)
    fol, blooms = _foliage(p, d), bloom(slug, d)
    turn_to_bare = 0.0
    if p["leaves"]:
        _, turn, fall = p["leaves"]
        y = d.timetuple().tm_yday
        turn_to_bare = smooth(turn, fall, y) * (1 - smooth(fall + 10, fall + 45, y))
    return {
        "name": season_name(d), "temperature_c": round(t, 1), "freezing": t <= 0,
        "precip_phase": "snow" if t <= 0 else "sleet" if t <= 2 else "rain",
        "snow_cover": round(monthly(p["snow"], d), 3), "snow_line_m": round(monthly(p["snow_line"], d)),
        "visibility_km": round(monthly(p["vis"], d), 1), "sea_c": round(monthly(p["sea"], d), 1), "humidity": p["humidity"],
        "foliage": {k: round(v, 3) for k, v in fol.items()}, "leaf_litter": round(turn_to_bare, 3),
        "bloom": {k: v["amount"] for k, v in blooms.items()}, "bloom_detail": blooms,
        "steam_strength": round(smooth(18, -5, t), 3) if t < 18 else 0.0,
    }


def weather_weights(slug, when, base=None):
    """Seasonally possible weights, sum 100. Art-direction odds, never a forecast."""
    import sky
    w = {}
    for k, v in (base or profile(slug)["weather"]).items():
        k = sky.weather_id(k)
        w[k] = w.get(k, 0) + float(v)
    t, month = temperature(slug, when), as_datetime(when).month

    def move(src, **to):
        n = w.pop(src, 0)
        for k, f in to.items():
            if n:
                w[k] = w.get(k, 0) + n * f

    if t > 1:
        if slug == "norway":
            move("snow", rain=1)               # brief: cool rain above freezing
        elif slug == "swiss-alps":
            move("snow", clear=.5, shower=.5)  # residual high snow under sun, or rain
        elif slug == "new-york":
            move("snow", mist=1)               # the state is "seasonal mist or snow"
        else:
            w.pop("snow", None)
    if t > 2:
        w.pop("snow_shower", None)
    if slug == "dubai" and month in (6, 7, 8, 9):
        w.pop("rain", None)
    total = sum(w.values())
    if total <= 0:
        return {"cloudy": 100.0}
    out = {k: round(v * 100 / total, 3) for k, v in w.items() if v > 0}
    first = max(out, key=out.get)
    out[first] = round(out[first] + 100 - sum(out.values()), 3)
    return out


def pick_weather(slug, when, seed=0, previous=None, base=None):
    """One regime choice. An interval may keep its current state."""
    r = rng("weather", slug, as_datetime(when).isoformat(), seed)
    w = weather_weights(slug, when, base)
    pick = r.choices(list(w), weights=list(w.values()))[0]
    return {"weather": pick, "changed": previous is not None and pick != previous,
            "hold_s": round(r.uniform(12, 28) * 60), "blend_s": round(r.uniform(45, 120))}


def dressing(slug, when, seed=0, weather="clear", birthday=None):
    """Active calendar cues. Only place them on anchors carrying one of the returned placement tags."""
    import sky
    p, w = profile(slug), as_datetime(when)
    weather = sky.weather_id(weather)
    alt = math.degrees(sky.sun_position(slug, w)["alt"])
    lit = {"any": True, "dark": alt < -6, "dusk": alt < 2, "day": alt > 0}
    out = []
    for r in rules()["dressing"]:
        if slug not in r["slugs"] and r["slugs"] != ["*"]:
            continue
        span = _window(w.date(), r["when"], birthday)
        if not span or not lit[r["light"]] or weather in r.get("weather_block", ()):
            continue
        if "weekdays" in r and w.weekday() not in r["weekdays"]:
            continue
        h = w.hour + w.minute / 60
        if "hours" in r and not r["hours"][0] <= h < r["hours"][1]:
            continue
        tags = [t for t in r["placement"] if t in p["tags"]]
        if not tags:
            continue
        g = rng("dress", slug, r["id"], w.date(), seed)
        amount = _ramp(w.date(), span, r["when"].get("ramp_days", 0))
        out.append({"id": r["id"], "kind": r["kind"], "intensity": round(amount, 3), "placement": tags,
                    "props": r["props"], "density": round(r["density"] * amount * g.uniform(.85, 1.15), 3),
                    "variation": r.get("variation", ""), "lights_on": alt < 1, "seed": g.getrandbits(31)})
    return out


def fireworks_schedule(slug, when, duration, seed=0, weather="clear"):
    """Shells that burst inside [when, when + duration). Empty unless date, darkness and weather all allow it."""
    import sky
    w0, weather, rul = as_datetime(when), sky.weather_id(weather), rules()
    gate, out = rul["fireworks_gate"], []
    if weather in gate["weather_block"] or sky.WEATHER[weather]["wind"] + profile(slug)["wind"] > gate["max_wind_mps"]:
        return out
    if math.degrees(sky.sun_position(slug, w0)["alt"]) > gate["max_sun_alt_deg"]:
        return out
    for r in rul["fireworks"]:
        if slug not in r["slugs"] or w0.strftime("%m-%d") != r["date"]:
            continue
        day0 = _dt.datetime(w0.year, w0.month, w0.day)
        begin, end = (day0 + _dt.timedelta(hours=h) for h in r["hours"])
        g = rng("fireworks", slug, r["id"], w0.year, seed)  # whole show is fixed, clips read a slice of it
        base_az = math.radians(g.uniform(0, 360))
        length, t = (end - begin).total_seconds(), g.uniform(1, 5)
        offset = (begin - w0).total_seconds()
        while t < length:
            finale = 1.9 if t > length * .88 and r["shells_per_min"] > 10 else 1.0
            dist, rad = g.uniform(*r["dist_m"]), g.uniform(45, 130) * r["scale"]
            shell = {"t": round(t + offset, 3), "az": round(base_az + g.gauss(0, .07), 4), "dist_m": round(dist), "height_m": round(rad * 1.6 + g.uniform(90, 210) * r["scale"]),
                     "radius_m": round(rad), "color": g.choice([[1, .72, .32], [1, .86, .62], [1, .22, .12], [.3, .55, 1], [.35, 1, .5], [.85, .9, 1]]),
                     "kind": g.choices(["peony", "willow", "ring", "palm", "crossette"], [42, 24, 8, 16, 10])[0], "life_s": round(g.uniform(1.8, 3.8), 2),
                     "boom_delay": round(dist / 340, 2), "show": r["id"], "placement": r["placement"]}
            if 0 <= shell["t"] < duration:
                out.append(shell)
            t += max(.35, g.expovariate(r["shells_per_min"] * finale / 60))
    return sorted(out, key=lambda s: s["t"])
