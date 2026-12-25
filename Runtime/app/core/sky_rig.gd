class_name SkyRig extends Node3D
## The app's side of Runtime/light (P992Light): place, clock, weather and preset go in; sun direction and lamp level come out.
const TIER := {"battery": "low", "balanced": "medium", "high": "high", "ultra": "photo"}
const STATE := {"clear": "clear", "broken-cloud": "broken", "overcast": "overcast", "mist": "mist", "rain": "rain", "heavy-rain": "heavy_rain", "storm": "storm", "snow": "snow", "dust": "dust"}
var rig: Node3D
var env: Environment
var sun: DirectionalLight3D
var moon: DirectionalLight3D
var sun_dir := Vector3.UP
var night := 0.0
var _weather := ""
var _hour := -1.0

func _init() -> void:
	rig = (load("res://light/light_rig.gd") as GDScript).new(); env = rig.env; sun = rig.sun; moon = rig.moon

func place(slug: String) -> void:
	if rig._tables.places.has(slug): rig.set_place(slug)
	_weather = ""; _hour = -1.0
	if not rig.is_inside_tree(): add_child(rig)

func quality(preset: String, software: bool) -> void: rig.apply_quality("test" if software else TIER[preset])

func update(clock: Dictionary, w: Dictionary, _delta: float) -> void:
	var t := Time.get_datetime_dict_from_unix_time(int(clock.civil_unix)); var hour: float = float(clock.second_of_day) / 3600.0
	rig.set_time({"year": t.year, "month": t.month, "day": t.day}, hour)
	if _hour >= 0.0 and absf(angle_difference(hour / 24.0 * TAU, _hour / 24.0 * TAU)) > 0.02: rig.snap()
	_hour = hour
	var s: String = STATE.get(w.get("state", "clear"), "clear")
	if s != _weather:
		var id: String = rig._tables.weather.alias.get(s, s)
		if not rig._tables.weather.weather.has(id): push_warning("light has no weather " + s); id = "cloudy"
		rig.set_weather(id, 0.0 if _weather == "" else 180.0); _weather = s
	if not rig.state.is_empty(): sun_dir = rig.state.sun_dir
	night = rig.lamp_level
	RenderingServer.global_shader_parameter_set("p992_night", night)
	RenderingServer.global_shader_parameter_set("p992_wind", Vector2(w.get("wind_x", 0.0), w.get("wind_z", 0.0)))
	for k: String in ["wetness", "rain", "snow"]: RenderingServer.global_shader_parameter_set("p992_" + k, float(w.get(k, 0.0)))

## Picture value of a white thing in open shade now, for unlit rain and snow.
func grey_card() -> Color:
	var v: Vector3 = rig.sky_klux * rig.kcd_to_picture() / PI
	return Color(v.x, v.y, v.z)
