class_name P992AppRig
extends P992Light
## Drop-in for Runtime/app/core/environment.gd. That file then holds one line: class_name SkyRig extends "res://light/app_rig.gd"

var sun_dir := Vector3.UP
var moon_dir := Vector3.DOWN
var night := 0.0
var glow_level := 0.6
var _at := Vector2(999, 999)
var _w := {}
var _last_utc := -1.0

func _init() -> void:
	super()
	manual = true
	if OS.has_environment("P992_LIGHT"): quality = OS.get_environment("P992_LIGHT")   # test runs without a GPU: P992_LIGHT=test

func shadow_distance(m: float) -> void:
	P992Presets.shadows(self, m)

## The director's numbers (cloud, rain, snowfall, fog, humidity, optional dust) as a weather of this rig. Continuous, so slow changes stay slow.
static func from_director(d: Dictionary) -> Dictionary:
	var cloud: float = d.get("cloud", 0.3)
	var wet := maxf(d.get("rain", 0.0), 0.8 * float(d.get("snowfall", d.get("snowing", 0.0))))
	var fog: float = d.get("fog", 0.0)
	var dust: float = d.get("dust", 0.0)
	var lay := maxf(smoothstep(0.62, 0.95, cloud), smoothstep(0.1, 0.5, wet) * cloud)
	return {"base": lerpf(1300.0, 700.0, maxf(wet, 0.5 * lay)), "top": lerpf(lerpf(2500.0, 1900.0, lay), 4200.0, wet * lay), "cover": clampf(cloud, 0.0, 1.0), "ext": lerpf(0.025, 0.016, lay), "scale": lerpf(1600.0, 2500.0, lay),
		"layered": lay, "ci_cover": 0.12 + 0.3 * cloud, "ci_od": 0.28, "ci_scale": 5200.0, "direct": 1.0 - lay, "trans": lerpf(1.0, 0.22, lay) * lerpf(1.0, 0.45, wet),
		"vis_km": 1.0 / (1.0 / lerpf(70.0, 18.0, float(d.get("humidity", 0.5))) + 5.0 * pow(fog, 1.8) + 0.25 * wet + 0.5 * dust), "rain": d.get("rain", 0.0), "snow": d.get("snowfall", 0.0), "wind": 0.0, "dust": dust, "fog_h": lerpf(500.0, 120.0, smoothstep(0.2, 0.8, fog) * (1.0 - wet))}

func update(unix_utc: float, lat: float, lon: float, d: Dictionary, delta: float) -> void:
	if Vector2(lat, lon) != _at:
		_at = Vector2(lat, lon)
		var best := 1e9
		for s in _tables.places:
			var q: Dictionary = _tables.places[s]
			var gap := absf(q.lat - lat) + absf(q.lon - lon)
			if gap < best: best = gap; slug = s
		place = _tables.places[slug].duplicate()
		place.lat = lat; place.lon = lon
		_w = {}
		snap()
	if absf(unix_utc - _last_utc) > 240.0: snap()
	_last_utc = unix_utc
	utc = unix_utc
	var g := Time.get_datetime_dict_from_unix_time(int(unix_utc))
	date = {"year": g.year, "month": g.month, "day": g.day}
	var to := from_director(d)
	if _w.is_empty() or delta <= 0.0: _w = to
	else:
		var k := 1.0 - exp(-delta / 15.0)
		for n in to: _w[n] = lerpf(_w[n], to[n], k) if n != "vis_km" else 1.0 / lerpf(1.0 / _w[n], 1.0 / to[n], k)
	weather = _w
	_blend = 1.0
	wind = Vector2(d.get("wind_x", 0.0), d.get("wind_z", 0.0))
	step(delta)
	if state.is_empty(): state = P992Almanac.at_days(place, utc / 86400.0 - 10957.5)
	sun_dir = state.sun_dir
	moon_dir = state.moon_dir
	night = lamp_level
	var rs := RenderingServer
	rs.global_shader_parameter_set("p992_night", night)
	rs.global_shader_parameter_set("p992_wind", _wind)
	for k in ["wetness", "rain", "snow"]: rs.global_shader_parameter_set("p992_" + k, float(d.get(k, 0.0)))
