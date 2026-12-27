class_name P992Almanac
extends RefCounted
## Sun, moon and star time for a place and its own wall clock. Same formulas as World/sky.py (checked in test/check_almanac.gd).
## Directions are Godot axes: +X east, +Y up, -Z north.

const OBL := deg_to_rad(23.4366)

static func _days(y: int, m: int, d: int) -> float:
	return Time.get_unix_time_from_datetime_dict({"year": y, "month": m, "day": d, "hour": 0, "minute": 0, "second": 0}) / 86400.0

static func _nth_sunday(y: int, m: int, n: int) -> float:
	if n > 0:
		var d := _days(y, m, 1)
		return d + posmod(3 - int(d), 7) + 7 * (n - 1)   # day 0 (1 Jan 1970) was a Thursday, so Sundays are 3 mod 7
	var l := _days(y, m, 31)
	return l - posmod(int(l) - 3, 7)

static func dst_hours(kind, y: int, day: float) -> int:
	if kind == "EU": return int(day >= _nth_sunday(y, 3, -1) and day < _nth_sunday(y, 10, -1))
	if kind == "US": return int(day >= _nth_sunday(y, 3, 2) and day < _nth_sunday(y, 11, 1))
	return 0

## date = {year, month, day}, hour = local clock 0..24 (may run past 24)
static func n_days(place: Dictionary, date: Dictionary, hour: float) -> float:
	var day := _days(date.year, date.month, date.day)
	return day - 10957.5 + (hour - place.utc - dst_hours(place.dst, date.year, day)) / 24.0

static func _eq(lon: float, lat: float) -> Vector2:
	var x := cos(lat) * cos(lon)
	var y := cos(lat) * sin(lon)
	var z := sin(lat)
	return Vector2(atan2(y * cos(OBL) - z * sin(OBL), x), asin(clampf(y * sin(OBL) + z * cos(OBL), -1, 1)))

static func _refract(alt: float) -> float:
	# Below the horizon the bending has no meaning for the eye, but it must end softly: cut off at -2 degrees the sun fell by 0.6 degrees in one picture and the light by a whole stop.
	var d := maxf(rad_to_deg(alt), -1.0)
	return alt + deg_to_rad(maxf(1.02 / tan(deg_to_rad(d + 10.3 / (d + 5.11))) / 60.0, 0.0)) * smoothstep(-4.3, -1.0, rad_to_deg(alt))

static func _altaz(eq: Vector2, lst: float, lat: float) -> Vector2:
	var h := lst - eq.x
	return Vector2(asin(clampf(sin(eq.y) * sin(lat) + cos(eq.y) * cos(lat) * cos(h), -1, 1)),
		fposmod(atan2(-cos(eq.y) * sin(h), sin(eq.y) * cos(lat) - cos(eq.y) * cos(h) * sin(lat)), TAU))

static func direction(alt: float, az: float) -> Vector3:
	return Vector3(cos(alt) * sin(az), sin(alt), -cos(alt) * cos(az))

static func at(place: Dictionary, date: Dictionary, hour: float) -> Dictionary:
	return at_days(place, n_days(place, date, hour))

## n = days since J2000 in universal time (unix / 86400 - 10957.5)
static func at_days(place: Dictionary, n: float) -> Dictionary:
	var lat := deg_to_rad(place.lat)
	var lst := deg_to_rad(fposmod(280.46062 + 360.98564737 * n + place.lon, 360.0))
	var g := deg_to_rad(357.528 + 0.9856003 * n)
	var slon := deg_to_rad(280.460 + 0.9856474 * n) + deg_to_rad(1.915 * sin(g) + 0.020 * sin(2 * g))
	var seq := _eq(slon, 0.0)
	var s := _altaz(seq, lst, lat)
	s.x = _refract(s.x)
	var k := func(a: float, b: float) -> float: return sin(deg_to_rad(a + b * n))
	var mlon := deg_to_rad(218.316 + 13.176396 * n + 6.289 * k.call(134.963, 13.064993) - 1.274 * k.call(-100.737, -11.316494) + 0.658 * k.call(235.700, 24.381498)
		+ 0.214 * k.call(269.926, 26.129986) - 0.186 * k.call(357.529, 0.985600) - 0.114 * k.call(186.544, 26.458700))
	var mlat := deg_to_rad(5.128 * k.call(93.272, 13.229350) + 0.281 * k.call(228.235, 26.294343) + 0.278 * k.call(41.691, -0.164357) + 0.173 * k.call(142.428, 11.152148))
	var meq := _eq(mlon, mlat)
	var m := _altaz(meq, lst, lat)
	m.x = _refract(m.x - 0.0166 * cos(m.x))
	var cos_e := sin(meq.y) * sin(seq.y) + cos(meq.y) * cos(seq.y) * cos(meq.x - seq.x)
	# Columns turn a sky direction (Godot axes) into star coordinates (x to the spring point, z to the pole).
	var east := Vector3(-sin(lst), cos(lst), 0)
	var up := Vector3(cos(lat) * cos(lst), cos(lat) * sin(lst), sin(lat))
	return {"sun_alt": s.x, "sun_az": s.y, "sun_dir": direction(s.x, s.y), "moon_alt": m.x, "moon_az": m.y, "moon_dir": direction(m.x, m.y),
		"moon_illum": (1.0 - cos_e) / 2.0, "stars": Basis(east, up, east.cross(up))}
