class_name SkyRig extends Node3D
## Sun, moon, sky, haze and exposure from a UTC time, a place and the director's weather.
var env := Environment.new()
var sun := DirectionalLight3D.new()
var moon := DirectionalLight3D.new()
var sun_dir := Vector3.UP
var moon_dir := Vector3.DOWN
var night := 0.0
var _sky := ShaderMaterial.new()
var _table := ShaderMaterial.new()
var _view := SubViewport.new()
var _drawn := Vector2(99, 99)
var _shift := Vector2.ZERO
var _settle := 0
var _last := 99.0
const SUN_POWER := 20.0

func _init() -> void:
	_view.size = Vector2i(192, 128); _view.use_hdr_2d = true; _view.disable_3d = true
	_view.render_target_update_mode = SubViewport.UPDATE_ONCE
	var r := ColorRect.new(); r.size = Vector2(192, 128)
	_table.shader = load("res://shaders/sky_view.gdshader"); r.material = _table
	_view.add_child(r); add_child(_view)
	_sky.shader = load("res://shaders/sky.gdshader")
	var s := Sky.new(); s.sky_material = _sky; s.radiance_size = Sky.RADIANCE_SIZE_256; s.process_mode = Sky.PROCESS_MODE_INCREMENTAL
	env.background_mode = Environment.BG_SKY; env.sky = s
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.fog_enabled = true; env.fog_aerial_perspective = 1.0; env.fog_sky_affect = 0.0; env.fog_light_energy = 1.0
	env.glow_enabled = true; env.glow_intensity = 0.35; env.glow_bloom = 0.0; env.glow_hdr_threshold = 1.4
	env.glow_blend_mode = Environment.GLOW_BLEND_MODE_MIX; env.glow_mix = 0.04
	env.volumetric_fog_albedo = Color(0.92, 0.95, 1.0); env.volumetric_fog_anisotropy = 0.55
	env.volumetric_fog_temporal_reprojection_enabled = true
	var w := WorldEnvironment.new(); w.environment = env; add_child(w)
	for l: DirectionalLight3D in [sun, moon]:
		l.shadow_enabled = true; l.shadow_contact_shadows_allow = true
		l.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS; l.directional_shadow_blend_splits = true
		l.light_angular_distance = 0.53; l.shadow_bias = 0.04; l.shadow_normal_bias = 1.2; add_child(l)
		l.sky_mode = DirectionalLight3D.SKY_MODE_LIGHT_ONLY
	moon.light_color = Color(0.80, 0.87, 1.0)

func _ready() -> void: _sky.set_shader_parameter("view_table", _view.get_texture())

func shadow_distance(m: float) -> void:
	for l: DirectionalLight3D in [sun, moon]:
		l.directional_shadow_max_distance = m
		l.directional_shadow_split_1 = 0.05; l.directional_shadow_split_2 = 0.15; l.directional_shadow_split_3 = 0.4

func update(utc: float, lat: float, lon: float, weather: Dictionary, delta: float) -> void:
	sun_dir = Sun.direction(utc, lat, lon); moon_dir = Sun.moon_direction(utc, lat, lon)
	var cloud: float = weather.get("cloud", 0.3); var fog: float = weather.get("fog", 0.0); var rain: float = weather.get("rain", 0.0)
	var haze: float = 1.0 + 2.0 * fog + 0.6 * float(weather.get("humidity", 0.4))
	var height := asin(clampf(sun_dir.y, -1.0, 1.0))
	if absf(height - _drawn.x) > 0.0012 or absf(haze - _drawn.y) > 0.05:
		_drawn = Vector2(height, haze)
		_table.set_shader_parameter("sun_height", height); _table.set_shader_parameter("haze", haze)
		_view.render_target_update_mode = SubViewport.UPDATE_ONCE
	# The reflection map follows slowly while driving. After a jump of the clock (start, wake, new place) it is rebuilt at once.
	if absf(height - _last) > 0.01: _settle = 6
	_last = height
	if _settle > 0:
		_settle -= 1
		env.sky.process_mode = Sky.PROCESS_MODE_QUALITY if _settle > 0 else Sky.PROCESS_MODE_INCREMENTAL
	var t := Sun.transmittance(sun_dir, haze)
	var overcast := smoothstep(0.55, 1.0, cloud)
	var peak := maxf(t.r, maxf(t.g, t.b))
	sun.visible = peak > 0.002
	if sun.visible:
		sun.light_color = Color(t.r / peak, t.g / peak, t.b / peak).linear_to_srgb()
		sun.light_energy = SUN_POWER * peak * lerpf(1.0, 0.04, overcast) / PI
		sun.look_at_from_position(Vector3.ZERO, -sun_dir, Vector3.UP if absf(sun_dir.y) < 0.99 else Vector3.RIGHT)
	var lit := Sun.moon_lit(utc)
	moon.visible = not sun.visible and moon_dir.y > 0.02
	if moon.visible:
		moon.light_energy = 0.045 * lit * smoothstep(0.02, 0.25, moon_dir.y) * lerpf(1.0, 0.1, overcast)
		moon.look_at_from_position(Vector3.ZERO, -moon_dir, Vector3.UP if absf(moon_dir.y) < 0.99 else Vector3.RIGHT)
	night = smoothstep(0.03, -0.09, sun_dir.y)
	var wind := Vector2(weather.get("wind_x", 2.0), weather.get("wind_z", 1.0))
	_shift += wind * delta * 0.00035
	for kv: Array in [["sun_dir", sun_dir], ["moon_dir", moon_dir], ["sun_colour", Vector3(t.r, t.g, t.b)], ["moon_lit", lit],
			["sun_power", SUN_POWER], ["cloud_cover", cloud], ["cloud_grey", maxf(overcast, rain) * 0.85], ["cloud_shift", _shift],
			["city_glow", float(weather.get("city_glow", 0.6)) * night], ["star_turn", fposmod(utc, 86164.0) / 86164.0 * TAU]]:
		_sky.set_shader_parameter(kv[0], kv[1])
	# A camera's exposure curve rather than eye adaptation: the same time always gives the same picture.
	var h := rad_to_deg(height)
	var stops := lerpf(0.0, 3.0, smoothstep(12.0, -2.0, h)) + lerpf(0.0, 2.0, smoothstep(-2.0, -10.0, h)) + 0.7 * overcast
	env.tonemap_exposure = 0.34 * pow(2.0, stops)
	env.fog_density = 0.00006 + 0.0035 * fog + 0.0011 * rain
	env.volumetric_fog_density = 0.0004 + 0.018 * fog + 0.004 * rain
	RenderingServer.global_shader_parameter_set("p992_night", night)
	RenderingServer.global_shader_parameter_set("p992_wind", wind)
	for k: String in ["wetness", "rain", "snow"]: RenderingServer.global_shader_parameter_set("p992_" + k, float(weather.get(k, 0.0)))
