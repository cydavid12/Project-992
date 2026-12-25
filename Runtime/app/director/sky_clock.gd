extends RefCounted
## The Mac's clock, the 24-hour tour of ten places, sun and moon. Pure functions; `local` is Unix time plus the Mac's zone offset.
const ORDER := ["nocturne", "norway", "iceland", "swiss-alps", "amalfi", "elysium", "miami", "dubai", "new-york", "tokyo"]
const SLOT := 8640.0
## latitude, longitude, standard zone offset in hours, summer time rule. The invented places borrow a position (as in climate.json).
const WHERE := {"nocturne": [55.95, -3.19, 0.0, "eu"], "norway": [67.947, 13.138, 1.0, "eu"], "iceland": [63.418, -18.975, 0.0, ""], "swiss-alps": [46.591, 8.327, 1.0, "eu"], "amalfi": [40.626, 14.499, 1.0, "eu"],
	"elysium": [36.42, 25.43, 2.0, "eu"], "miami": [25.777, -80.162, -5.0, "us"], "dubai": [25.182, 55.252, 4.0, ""], "new-york": [40.758, -73.986, -5.0, "us"], "tokyo": [35.692, 139.708, 9.0, ""]}


static func day_second(local: float) -> float:
	return fposmod(local, 86400.0)


static func slot(local: float) -> int:
	return mini(9, int(day_second(local) / SLOT))


static func place_at(local: float) -> String:
	return ORDER[slot(local)]


static func seconds_left(local: float) -> float:
	return SLOT - fposmod(day_second(local), SLOT)


static func month_of(local: float) -> int:
	return Time.get_date_dict_from_unix_time(int(local)).month


static func summer_time(rule: String, local: float) -> bool:
	if rule == "":
		return false
	var d := Time.get_date_dict_from_unix_time(int(local))
	var wd := func(m: int, day: int) -> int: return Time.get_datetime_dict_from_unix_time(Time.get_unix_time_from_datetime_dict({"year": d.year, "month": m, "day": day, "hour": 0, "minute": 0, "second": 0})).weekday
	var n: int = d.month * 100 + d.day
	if rule == "eu":
		return n >= 300 + 31 - wd.call(3, 31) and n < 1000 + 31 - wd.call(10, 31)
	var a: int = 1 + posmod(7 - wd.call(3, 1), 7) + 7
	var b: int = 1 + posmod(7 - wd.call(11, 1), 7)
	return n >= 300 + a and n < 1100 + b


## The place's clocks show what the Mac's clock shows; this is the matching instant in universal time.
static func place_utc(slug: String, local: float) -> float:
	var w: Array = WHERE[slug]
	return local - 3600.0 * (w[2] + (1.0 if summer_time(w[3], local) else 0.0))


static func _to_sky(ra: float, dec: float, t: float, lat: float, lon: float) -> Dictionary:
	var d := t / 86400.0 + 2440587.5 - 2451545.0
	var ha := deg_to_rad(fposmod(280.46061837 + 360.98564736629 * d + lon, 360.0)) - ra
	var el := asin(sin(lat) * sin(dec) + cos(lat) * cos(dec) * cos(ha))
	var az := atan2(-sin(ha) * cos(dec), sin(dec) * cos(lat) - cos(dec) * sin(lat) * cos(ha))
	return {"elevation": el, "azimuth": fposmod(az, TAU), "dir": Vector3(sin(az) * cos(el), sin(el), -cos(az) * cos(el))}


## elevation and azimuth (radians, clockwise from north), dir: unit vector towards it in Godot axes. Low-precision solar theory, about 0.01 degree.
static func sun(slug: String, local: float) -> Dictionary:
	var t := place_utc(slug, local)
	var d := t / 86400.0 + 2440587.5 - 2451545.0
	var g := deg_to_rad(357.529 + 0.98560028 * d)
	var l := deg_to_rad(280.459 + 0.98564736 * d + 1.915 * sin(g) + 0.020 * sin(2.0 * g))
	var e := deg_to_rad(23.439 - 0.00000036 * d)
	return _to_sky(atan2(cos(e) * sin(l), cos(l)), asin(sin(e) * sin(l)), t, deg_to_rad(WHERE[slug][0]), WHERE[slug][1])


## Moon with its largest terms (about 0.3 degree); `phase` 0 new, 0.5 full; `lit` share of the disc.
static func moon(slug: String, local: float) -> Dictionary:
	var t := place_utc(slug, local)
	var d := t / 86400.0 + 2440587.5 - 2451545.0
	var L := deg_to_rad(218.316 + 13.176396 * d)
	var M := deg_to_rad(134.963 + 13.064993 * d)
	var F := deg_to_rad(93.272 + 13.229350 * d)
	var D := deg_to_rad(297.850 + 12.190749 * d)
	var Ms := deg_to_rad(357.529 + 0.98560028 * d)
	var lon := L + deg_to_rad(6.289 * sin(M) + 1.274 * sin(2.0 * D - M) + 0.658 * sin(2.0 * D) + 0.214 * sin(2.0 * M) - 0.186 * sin(Ms) - 0.114 * sin(2.0 * F))
	var lat := deg_to_rad(5.128 * sin(F) + 0.281 * sin(M + F) + 0.278 * sin(M - F))
	var e := deg_to_rad(23.439)
	var dec := asin(sin(lat) * cos(e) + cos(lat) * sin(e) * sin(lon))
	var ra := atan2(sin(lon) * cos(e) - tan(lat) * sin(e), cos(lon))
	var r := _to_sky(ra, dec, t, deg_to_rad(WHERE[slug][0]), WHERE[slug][1])
	var el: float = r.elevation - deg_to_rad(0.95) * cos(r.elevation)      # seen from the ground, not from the middle of the Earth
	r["elevation"] = el
	r["dir"] = Vector3(sin(r.azimuth) * cos(el), sin(el), -cos(r.azimuth) * cos(el))
	var sl := deg_to_rad(280.459 + 0.98564736 * d + 1.915 * sin(Ms))
	r["phase"] = fposmod(lon - sl, TAU) / TAU
	r["lit"] = (1.0 - cos(fposmod(lon - sl, TAU))) * 0.5
	return r
