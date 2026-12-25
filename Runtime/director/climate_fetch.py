"""Real hourly weather (ten years for miami, norway, swiss-alps, nocturne, elysium; five years, 2020-2024, for the rest, because of the service limit) (Open-Meteo archive, ERA5) -> month tables and 1-hour transition chances for the runtime. Writes Runtime/app/director/climate.json."""
import json, math, os, time, urllib.request
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
AT = {"miami": (25.777, -80.162), "new-york": (40.758, -73.986), "tokyo": (35.692, 139.708), "dubai": (25.182, 55.252), "amalfi": (40.626, 14.499), "norway": (67.947, 13.138), "iceland": (63.418, -18.975), "swiss-alps": (46.591, 8.327),
      "nocturne": (55.95, -3.19), "elysium": (36.42, 25.43)}                     # invented places borrow a climate: Edinburgh and Santorini
STATES = ["clear", "broken-cloud", "overcast", "mist", "rain", "heavy-rain", "storm", "snow", "dust"]


def one(slug):
    la, lo = AT[slug]; H = "temperature_2m,relative_humidity_2m,precipitation,snowfall,cloud_cover,wind_speed_10m,wind_gusts_10m,wind_direction_10m,weather_code,dew_point_2m"
    f = os.path.join(HERE, "..", "..", "cache", "director", f"climate_{slug}.json")
    if not os.path.exists(f):
        time.sleep(70)                                                            # the free service limits requests per minute: stay under it
        b = urllib.request.urlopen(f"https://archive-api.open-meteo.com/v1/archive?latitude={la}&longitude={lo}&start_date=2020-01-01&end_date=2024-12-31&hourly={H}&wind_speed_unit=ms&timezone=auto", timeout=170).read()
        open(f, "wb").write(b)
    h = json.load(open(f))["hourly"]; g = lambda k: np.array([x if x is not None else np.nan for x in h[k]], float)
    T, RH, P, SN, CC, W, G, WD, TD = (np.nan_to_num(g(k)) for k in ("temperature_2m", "relative_humidity_2m", "precipitation", "snowfall", "cloud_cover", "wind_speed_10m", "wind_gusts_10m", "wind_direction_10m", "dew_point_2m"))
    mon = np.array([int(t[5:7]) for t in h["time"]]) - 1; hr = np.array([int(t[11:13]) for t in h["time"]])
    s = np.where(CC < 25, 0, np.where(CC < 75, 1, 2))
    s = np.where((T - TD < 0.7) & (W < 4.0) & (P < 0.1), 3, s)                    # near-saturated and calm: our stand-in for fog, which ERA5 does not report
    s = np.where(P >= 0.2, 4, s); s = np.where(P >= 3.0, 5, s); s = np.where((P >= 4.0) & ((T > 21) | (G > 20)), 6, s); s = np.where((SN > 0.05) & (T < 2.0), 7, s)
    if slug == "dubai": s = np.where((W > 8.0) & (P < 0.1) & (RH < 45), 8, s)    # strong dry wind: blowing dust
    out = []
    for m in range(12):
        k = np.flatnonzero((mon[:-1] == m)); N = np.zeros((9, 9)); np.add.at(N, (s[k], s[k + 1]), 1)
        q = mon == m; d = [T[q & (hr == x)].mean() for x in range(24)]
        out.append(dict(share=np.round(np.bincount(s[q], minlength=9) / q.sum(), 4).tolist(), next=[[round(v, 4) for v in r / r.sum()] if r.sum() else None for r in N], temp=[round(v, 1) for v in d], temp_sd=round(float(T[q].std()), 1),
                        wind=[[round(float(W[q & (s == x)].mean()), 1), round(float(W[q & (s == x)].std()), 1), round(float(G[q & (s == x)].mean()), 1)] if (q & (s == x)).any() else None for x in range(9)],
                        rain=[round(float(P[q & (s == x)].mean()), 2) if (q & (s == x)).any() else 0 for x in range(9)], wind_from=int(math.degrees(math.atan2(np.sin(np.radians(WD[q])).mean(), np.cos(np.radians(WD[q])).mean())) % 360)))
    return slug, dict(at=[la, lo], invented=slug in ("nocturne", "elysium"), months=out)


R = dict(map(one, AT))
json.dump(dict(schema="p992.climate/1", states=STATES, credit="Weather statistics from the Open-Meteo historical archive (CC BY 4.0), built on ERA5 (Copernicus Climate Change Service).", places=R), open(os.path.join(HERE, "..", "app", "director", "climate.json"), "w"), separators=(",", ":"))
for k, v in R.items(): print(k, "Jan", v["months"][0]["share"], "Jul", v["months"][6]["share"])
