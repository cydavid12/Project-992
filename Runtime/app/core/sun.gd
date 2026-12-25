class_name Sun extends RefCounted
## Sun and moon directions (NOAA low-precision solar position; short lunar series, about 1 degree) and the colour of
## sunlight after the same atmosphere as shaders/atmosphere.gdshaderinc. Godot axes: X east, -Z north.

static func days_j2000(unix_utc: float) -> float: return unix_utc / 86400.0 - 10957.5

static func _horizontal(ra: float, dec: float, d: float, lat: float, lon: float) -> Vector3:
	var gmst := fposmod(280.46061837 + 360.98564736629 * d, 360.0)
	var h := deg_to_rad(gmst + lon) - ra
	var la := deg_to_rad(lat)
	var up := sin(la) * sin(dec) + cos(la) * cos(dec) * cos(h)
	var north := cos(la) * sin(dec) - sin(la) * cos(dec) * cos(h)
	var east := -cos(dec) * sin(h)
	return Vector3(east, up, -north).normalized()

static func _equatorial(lambda: float, beta: float, d: float) -> Vector2:
	var e := deg_to_rad(23.439 - 0.00000036 * d)
	return Vector2(atan2(sin(lambda) * cos(e) - tan(beta) * sin(e), cos(lambda)),
		asin(sin(beta) * cos(e) + cos(beta) * sin(e) * sin(lambda)))

static func sun_longitude(d: float) -> float:
	var g := deg_to_rad(357.529 + 0.98560028 * d)
	return deg_to_rad(280.459 + 0.98564736 * d + 1.915 * sin(g) + 0.020 * sin(2.0 * g))

static func direction(unix_utc: float, lat: float, lon: float) -> Vector3:
	var d := days_j2000(unix_utc)
	var q := _equatorial(sun_longitude(d), 0.0, d)
	return _horizontal(q.x, q.y, d, lat, lon)

static func moon_direction(unix_utc: float, lat: float, lon: float) -> Vector3:
	var d := days_j2000(unix_utc)
	var l := deg_to_rad(218.316 + 13.176396 * d)
	var m := deg_to_rad(134.963 + 13.064993 * d)
	var f := deg_to_rad(93.272 + 13.229350 * d)
	var q := _equatorial(l + deg_to_rad(6.289) * sin(m), deg_to_rad(5.128) * sin(f), d)
	return _horizontal(q.x, q.y, d, lat, lon)

## Lit share of the moon's disc, 0 to 1.
static func moon_lit(unix_utc: float) -> float:
	var d := days_j2000(unix_utc)
	var l := deg_to_rad(218.316 + 13.176396 * d) + deg_to_rad(6.289) * sin(deg_to_rad(134.963 + 13.064993 * d))
	return 0.5 * (1.0 - cos(l - sun_longitude(d)))

## Share of light left after the air along a direction from the ground, per colour. Zero below the horizon.
static func transmittance(dir: Vector3, haze := 1.0) -> Color:
	var r0 := 6360.05
	var b := r0 * dir.y
	if dir.y < 0.0 and b * b - r0 * r0 + 6360.0 * 6360.0 > 0.0: return Color(0, 0, 0)
	var t_end := -b + sqrt(b * b - r0 * r0 + 6460.0 * 6460.0)
	var od := Vector3.ZERO
	for i in 40:
		var a := pow(float(i) / 40.0, 2.0) * t_end
		var c := pow(float(i + 1) / 40.0, 2.0) * t_end
		var t := (a + c) * 0.5
		var h := sqrt(r0 * r0 + t * t + 2.0 * b * t) - 6360.0
		od += (Vector3(5.802e-3, 13.558e-3, 33.1e-3) * exp(-h / 8.0) + Vector3.ONE * 4.44e-3 * haze * exp(-h / 1.2)
			+ Vector3(0.650e-3, 1.881e-3, 0.085e-3) * maxf(0.0, 1.0 - absf(h - 25.0) / 15.0)) * (c - a)
	return Color(exp(-od.x), exp(-od.y), exp(-od.z))
