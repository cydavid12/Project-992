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
var probes := P992StreetProbes.new()
var lamps := P992StreetLamps.new()
var neon := P992Neon.new()
var _origin := Vector3.INF
var _seen := {}
var _new_posts: Array = []           # found, not lit yet: a tile stands at the new origin already while the other lamps still wait for shift()
var _posts := {}                     # lamp posts found in the tiles, by instance id
var _tiles_seen: Node
var _poll := 0
var _called := false                 # the app calls travel() itself
var cities: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(_here("data/cities.json")))
var city: Dictionary = cities.miami
const GLOBALS := ["p992_lit_home", "p992_lit_office", "p992_lit_shop"]   # share of windows lit now; see API.md

func _init() -> void:
	super()
	manual = true
	use_meter = true
	for g in GLOBALS:
		if not ProjectSettings.has_setting("shader_globals/" + g): RenderingServer.global_shader_parameter_add(g, RenderingServer.GLOBAL_VAR_TYPE_FLOAT, 0.0)
	if OS.has_environment("P992_LIGHT"): quality = OS.get_environment("P992_LIGHT")   # test runs without a GPU: P992_LIGHT=test

func shadow_distance(m: float) -> void:
	P992Presets.shadows(self, m)

## The director's numbers (cloud, rain, snowfall, fog, humidity, optional dust) as a weather of this rig. Continuous, so slow changes stay slow.
static func from_director(d: Dictionary) -> Dictionary:
	var cloud: float = d.get("cloud", 0.3)
	var wet := maxf(d.get("rain", 0.0), 0.8 * float(d.get("snowfall", d.get("snowing", 0.0))))
	var wetness := float(d.get("wetness", d.get("wet", 0.0)))
	var fog: float = d.get("fog", 0.0)
	var dust: float = d.get("dust", 0.0)
	var lay := maxf(smoothstep(0.62, 0.95, cloud), smoothstep(0.1, 0.5, wet) * cloud)
	var vis := 1.0 / (1.0 / lerpf(95.0, 25.0, pow(float(d.get("humidity", 0.5)), 2.0)) + 5.0 * pow(fog, 1.8) + 0.25 * wet + 0.5 * dust)
	if d.get("visibility_m", 0.0) > 0.0: vis = maxf(d.visibility_m / 1000.0 * lerpf(1.0, 1.0 if fog > 0.05 or wet > 0.05 else 2.0, 1.0 - lay), 0.05)   # the director knows; a dry clear day sees farther than its table
	# Over Miami heaps start at about 900 m: seen from the road they are twice as large as from the 1300 m of the first version. Towers (before a storm) grow out of the strongest cells.
	# size, deep, ice, dry, puffs, towers: the character of the day, see day_look().
	var base := lerpf(900.0 + float(d.get("lift", 0.0)), 550.0, maxf(wet, 0.5 * lay))
	var heaps := lerpf(lerpf(base + 1900.0 * float(d.get("deep", 1.0)), 2100.0, lay), 3900.0, wet * lay)
	var top := lerpf(heaps, 9500.0, float(d.get("towers", 0.0)) * (1.0 - lay))
	cloud = maxf(cloud, cloud + 0.30 * float(d.get("puffs", 0.0)) * smoothstep(0.55, 0.2, cloud))   # a "clear" hour over warm land still grows small heaps
	var ice := float(d.get("ice", 1.0))
	return {"base": base, "top": top, "heap": (heaps - base) / (top - base), "cover": clampf(cloud, 0.0, 1.0), "ext": lerpf(0.025, 0.016, lay), "scale": lerpf(2000.0 * float(d.get("size", 1.0)), 2600.0, lay),
		"layered": lay, "ci_cover": (0.12 + 0.3 * cloud) * ice, "ci_od": float(d.get("veil", 0.28)), "dry": d.get("dry", 1.0), "ci_scale": 5200.0, "direct": 1.0 - lay, "trans": lerpf(1.0, 0.22, lay) * lerpf(1.0, 0.45, wet),
		"vis_km": vis, "rain": d.get("rain", 0.0), "snow": d.get("snowfall", 0.0), "wind": 0.0, "dust": dust, "fog_h": lerpf(lerpf(500.0, 200.0, wet), 120.0, smoothstep(0.2, 0.8, fog) * (1.0 - wet)),
		"wet": maxf(wet, wetness), "temp_c": float(d.temperature) if d.has("temperature") else -100.0}

## The character of a day, drawn from its date: the same day always looks the same, no two days alike. Passes into the next one between 1 and 5 in the morning. `days`: local days.
## size: how wide the heaps are; deep: how tall; lift: base in metres above the usual 900; ice: high thin cloud; dry: how far one sees; puffs, towers: what the sun makes of them.
static func day_look(days: float, month: int) -> Dictionary:
	var out := {}
	var k := smoothstep(1.0 / 24.0, 5.0 / 24.0, days - floorf(days))
	var i := 0
	for q in [["size", 0.72, 1.35], ["deep", 0.45, 1.35], ["lift", -150.0, 300.0], ["ice", 0.0, 1.9], ["dry", 0.0, 1.0], ["puffs", -0.15, 1.0], ["towers", -0.4, 1.0]]:
		i += 1
		out[q[0]] = lerpf(q[1], q[2], lerpf(_dice(floorf(days) - 1.0, i), _dice(floorf(days), i), k))
	var h := (days - floorf(days)) * 24.0
	var warm := 0.5 - 0.5 * cos(TAU * (month - 1) / 12.0)      # 0 January .. 1 July, northern
	out.puffs = maxf(out.puffs, 0.0) * smoothstep(8.5, 11.5, h) * smoothstep(20.0, 17.5, h)
	out.towers = maxf(out.towers, 0.0) * lerpf(0.55, 1.0, warm) * smoothstep(12.0, 15.5, h) * smoothstep(21.5, 19.0, h)
	return out

## How the sky goes down on this day, 0 quiet .. 1 glorious: about one evening in three is above a half, one in five nearly 1.
static func evening_of(days: float) -> float:
	var k := smoothstep(1.0 / 24.0, 5.0 / 24.0, days - floorf(days))
	return smoothstep(0.38, 0.88, lerpf(_dice(floorf(days) - 1.0, 8), _dice(floorf(days), 8), k))

## A sky burns when high thin cloud covers much of it and the way to the sun is free: heaps give way a little, ice spreads. On a quiet evening the ice is thin and the heaps stay as they are.
func _dusk(look: Dictionary, glory: float, alt: float) -> void:
	var cloud: float = look.get("cloud", 0.3)
	var dry := smoothstep(0.80, 0.55, cloud) * smoothstep(0.1, 0.0, float(look.get("rain", 0.0)) + float(look.get("snowfall", 0.0)))   # a storm stays a storm
	var k := smoothstep(16.0, 6.0, alt) * smoothstep(-16.0, -9.0, alt) * dry
	look.ice = lerpf(look.ice, lerpf(look.ice * 0.7, 2.3, glory), k)
	look.veil = lerpf(0.28, lerpf(0.22, 0.42, glory), k)
	look.cloud = lerpf(cloud, minf(cloud, 0.34), k * glory)
	sun_gap = 0.65 * k * lerpf(0.4, 1.0, glory)

static func _dice(day: float, i: int) -> float:
	return float(hash(Vector2i(int(day), i * 7919)) % 10007) / 10006.0

func update(unix_utc: float, lat: float, lon: float, d: Dictionary, delta: float) -> void:
	if Vector2(lat, lon) != _at:
		_at = Vector2(lat, lon)
		var best := 1e9
		for s in _tables.places:
			var q: Dictionary = _tables.places[s]
			var gap := absf(q.lat - lat) + absf(q.lon - lon)
			if gap < best: best = gap; slug = s
		place = _tables.places[slug].duplicate()
		city = cities.get(slug, cities.miami)
		night_k = city.balance_k
		city_glow = city.city_glow
		place.lat = lat; place.lon = lon
		if city.has("glow"): place.glow = city.glow   # azimuth, half width in degrees, strength, colour of the lamps that light the air
		_w = {}
		snap()
	if absf(unix_utc - _last_utc) > 240.0: snap()
	_last_utc = unix_utc
	utc = unix_utc
	var up := get_parent()
	if up and "origin" in up and up.origin is PackedFloat64Array: world_origin = Vector3(up.origin[0], up.origin[1], up.origin[2])   # before the sky is worked out: the car already stands at the new origin
	var g := Time.get_datetime_dict_from_unix_time(int(unix_utc))
	date = {"year": g.year, "month": g.month, "day": g.day}
	var local: float = unix_utc / 86400.0 + (place.utc + P992Almanac.dst_hours(place.dst, date.year, floorf(unix_utc / 86400.0))) / 24.0
	var look := day_look(local, date.month)
	var clean: Array = place.get("dry", [1.0, 1.0])
	look.dry = lerpf(clean[0], clean[1], look.dry)
	if place.lat < 23.0 or place.lat > 32.0: look.towers = 0.0      # storm towers on the horizon belong to the Everglades
	if _w.is_empty():   # each day begins under another part of the endless sky, not under the one that stood over the last start
		_low_wind = Vector2(_dice(floorf(local), 91), _dice(floorf(local), 92)) * 60000.0; _high_wind = _low_wind * 1.7
	look.merge(d, true)
	var low_sun: float = rad_to_deg((P992Almanac.at_days(place, utc / 86400.0 - 10957.5) if state.is_empty() or _snap > 0 else state).sun_alt)
	var glory := evening_of(local)
	evening = lerpf(0.72, 1.15, glory)
	_dusk(look, glory, low_sun)
	var to := from_director(look)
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
	# On a wet street the engine's own fades leave half of a hit at the foot of a car and a third of a lamp half a picture high; the march costs the same either way. Dry as before.
	var mirror := smoothstep(0.35, 0.9, float(d.get("wetness", 0.0))); var fade := Vector2(lerpf(0.15, 0.05, mirror), lerpf(2.0, 0.8, mirror))
	if absf(env.ssr_fade_out - fade.y) > 0.02 or (env.ssr_fade_out != fade.y and mirror in [0.0, 1.0]): env.ssr_fade_in = fade.x; env.ssr_fade_out = fade.y

	var h := fposmod(unix_utc / 3600.0 + place.utc + P992Almanac.dst_hours(place.dst, date.year, floorf(unix_utc / 86400.0)), 24.0)
	var dark := smoothstep(0.0, 0.5, lamp_level)
	rs.global_shader_parameter_set("p992_lit_home", by_hour(city.windows.home, h) * dark)
	rs.global_shader_parameter_set("p992_lit_office", by_hour(city.windows.office, h) * maxf(dark, 0.35))
	rs.global_shader_parameter_set("p992_hour", h)   # shop fronts keep their own hours (Runtime/venue/fronts.py)
	rs.global_shader_parameter_set("p992_lit_shop", 1.0 if h > 8.0 and h < city.shop_close or h + 24.0 < city.shop_close else 0.12)
	# The app's presets switch SDFGI on; it is replaced by the street probes. Fog in the volume is only for beams in thick air.
	env.sdfgi_enabled = false
	P992Presets.ssao(env)   # every frame, or the wide radius would come back; same numbers as presets.gd
	var murk: float = 3.912 / (weather.vis_km * 1000.0)
	env.volumetric_fog_enabled = murk > 0.0008
	env.volumetric_fog_density = murk * 0.3
	env.volumetric_fog_sky_affect = 0.0
	env.fog_enabled = false

	_follow(delta)

## The app needs no call for this: the rig sits under the app's main node and reads the car, the route and the moving origin there.
func _follow(delta: float) -> void:
	var m := get_parent()
	if m == null or not ("director" in m and "car" in m and "origin" in m) or m.director == null or m.car == null: return
	if "tiles" in m and m.tiles != _tiles_seen:
		_tiles_seen = m.tiles
		if _tiles_seen.has_signal("entered"): _tiles_seen.entered.connect(func(n, _t = null, _l = null): _tile_in(n))
		for n in _tiles_seen.get_children(): _tile_in(n)
	if not _called: _travel(m.car.position, m.director.route_ahead(260.0, 10.0), m.origin, delta)
	if "standins" in m and "world" in m.standins: standin_lamps(m.car.position, m.director.route_ahead(1500.0, 20.0), m.origin)

static func by_hour(t: Dictionary, h: float) -> float:   # {"hour": value}, closed over midnight
	var k := []
	for x in t: k.append(float(x))
	k.sort()
	var get_v := func(x): for y in t: if is_equal_approx(float(y), x): return float(t[y])
	for i in k.size():
		var a: float = k[i]
		var b: float = k[i + 1] if i + 1 < k.size() else k[0] + 24.0
		if h >= a and h < b: return lerpf(get_v.call(a), get_v.call(k[(i + 1) % k.size()]), (h - a) / (b - a))
	return get_v.call(k[0])

## A tile has arrived. Its lamp globes are for the eye only: inside a reflection probe they would light the street a second time.
func _tile_in(tile: Node) -> void:
	neon.adopt(tile)
	var announced := false
	for c in tile.get_children(): announced = announced or c.is_in_group("p992_lamps")
	_poll = mini(_poll, 1)   # its lamps are lit with the next picture. Up to 45 pictures later before: at the start, and behind each tile that changed its level, the street lay black under lit globes
	for n: MultiMeshInstance3D in tile.find_children("*lamp_*", "MultiMeshInstance3D", true, false):
		n.layers = LAYER_EYE
		var kind := _kind(String(n.name).trim_prefix("st_").trim_prefix("f_").rstrip("0123456789_-"))
		var glass := P992StreetLamps.kelvin(P992StreetLamps.KIND[kind].k)
		if n.material_override is ShaderMaterial:   # a camera sees a lamp's glass warm at the rim, not as a white disc
			n.material_override.set_shader_parameter("lamp_color", Color(glass.r, glass.g * 0.86, glass.b * 0.62).linear_to_srgb())
			n.material_override.set_shader_parameter("lamp_nits", P992StreetLamps.glass_nits(String(n.name), kind))
		if announced or String(n.name).ends_with("_1") or String(n.name).ends_with("_2"): continue   # the app lit it, or the same posts again, coarser
		_new_posts.append(n)

## Once a frame. route: the director's points ahead (x, y, z triplets, world), origin: the app's moving origin.
## From the first call on the rig no longer calls it by itself: twice a frame halved the time a probe has to be drawn (six faces in five frames) and,
## with the car's place of the frame before, moved all probe stations by 120 m whenever the origin moved.
func travel(car: Vector3, route: PackedFloat64Array, origin: PackedFloat64Array, dt: float) -> void:
	_called = true
	_travel(car, route, origin, dt)

func _travel(car: Vector3, route: PackedFloat64Array, origin: PackedFloat64Array, dt: float) -> void:
	if probes.get_parent() == null:
		if quality in ["test", "low"]: probes.ahead = 2; lamps.real_lights = 14
		add_child(probes); add_child(lamps); add_child(neon)
	var o := Vector3(origin[0], origin[1], origin[2])
	if _origin != Vector3.INF and o != _origin:
		probes.shift(_origin - o); lamps.shift(_origin - o)
	_origin = o
	for n: Variant in _new_posts:
		if is_instance_valid(n) and n.is_inside_tree() and lamps.adopt(n, city): _posts[n.get_instance_id()] = true
	_new_posts.clear()
	var way := PackedVector3Array()
	for i in range(0, route.size() - 2, 3): way.append(Vector3(route[i] - origin[0], route[i + 1] - origin[1], route[i + 2] - origin[2]))
	var up := get_parent(); var tiles_: Variant = up.get("tiles") if up else null; var sea: Variant = up.get("ocean") if up else null
	heading_soon = _road_soon(car, way, dt)
	probes.later = dt > 0.0 and (tiles_ is Object and not (tiles_.get("_entry") as Dictionary if tiles_.get("_entry") is Dictionary else {}).is_empty() or sea is Object and sea.get("_mtaken") == true)
	probes.update(car, way, dt)
	_poll -= 1
	if _poll <= 0:   # tiles announce lamps with a node in group "p992_lamps": meta "lamps" Array[Transform3D] in the node's space, meta "kind"
		_poll = 45
		var now := {}
		for n in get_tree().get_nodes_in_group("p992_lamps"):
			now[n.get_instance_id()] = true
			if not _seen.has(n.get_instance_id()):
				var at: Array[Transform3D] = []
				for t in n.get_meta("lamps"): at.append(n.global_transform * t)
				var post := P992StreetLamps.post_of(String(n.name), n.get_meta("height", 0.0))
				lamps.add_group(n.get_instance_id(), at, _kind(post if post != "" else n.get_meta("kind", "led")), P992StreetLamps.POST[post][0].y if post != "" else n.get_meta("height", 0.0))
		for k in _posts:
			if is_instance_id_valid(k): now[k] = true
		for k in _seen: if not now.has(k): lamps.remove_group(k)
		_seen = now
		for k in _posts.keys(): if not now.has(k): lamps.remove_group(k); _posts.erase(k)      # also a tile that came and went between two looks
	var cam := get_viewport().get_camera_3d()
	if cam: lamps.update(cam, lamp_level, self); neon.update(car, lamp_level, self)

## A cloud map is written over `_phases` pictures, fades in over as many and out again: the mean direction of the road over that time, at the speed of now.
var _car_was := Vector3.INF
var _pace := 0.0
func _road_soon(car: Vector3, way: PackedVector3Array, dt: float) -> float:
	var step := (car - _car_was).length() if _car_was != Vector3.INF else 0.0; _car_was = car
	if dt > 0.0 and step < 60.0 * dt: _pace = lerpf(_pace, step / dt, minf(dt * 4.0, 1.0))      # a longer step is a jump or a new origin
	if way.size() < 3 or (_phase > 0 and _phase < _phases - 1): return heading_soon if way.size() >= 3 else NAN
	var sum := Vector2.ZERO; var take := _phases / 30.0
	for k: float in [1.2, 1.6, 2.0, 2.4, 2.8]:
		var i := clampi(int(_pace * take * k / 10.0), 0, way.size() - 2); var d := way[i + 1] - way[i]; sum += Vector2(d.x, d.z).normalized()
	return atan2(sum.x, -sum.y) if sum.length() > 0.5 else NAN

## A lamp may be announced by its post's name; then the city decides its colour and strength (places/<slug>/light.json).
func _kind(k: String) -> String:
	return city.get("lamps", {}).get(k, k if P992StreetLamps.KIND.has(k) else "led")

func m_tiles() -> Node:
	var m := get_parent()
	return m.tiles if m and "tiles" in m and m.tiles is Node else null

func cut() -> void: probes.cut()

## For the stand-in world only, which has no lamps: light without poles along the route.
func standin_lamps(car: Vector3, route: PackedFloat64Array, origin: PackedFloat64Array) -> void:
	if lamps._groups.has("standin"): return
	var at: Array[Transform3D] = []
	var a := car
	var run := 0.0
	for i in range(0, route.size() - 2, 3):
		var b := Vector3(route[i] - origin[0], route[i + 1] - origin[1], route[i + 2] - origin[2])
		var l := a.distance_to(b)
		while run < l:
			var d := (b - a) / l
			var side := d.cross(Vector3.UP) * (8.0 if at.size() % 2 == 0 else -14.0)
			at.append(Transform3D(Basis.looking_at(d), a + d * run + side + Vector3.UP * 9.5))
			run += 19.0
		run -= l
		a = b
	if at.size() > 4: lamps.add_group("standin", at, "led_warm")
