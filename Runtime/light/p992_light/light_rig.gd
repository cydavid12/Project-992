class_name P992Light
extends Node3D
## Sky, air, clouds, sun, moon, exposure and picture for Project 992. See Runtime/light/API.md.
## One node per scene: it creates WorldEnvironment, two DirectionalLight3D and the compositor. World axes: +X east, -Z north.

signal lamps_changed(level: float)   ## 0 day .. 1 night, for street lamps and windows


const TOA := 128.0
const RG := 6360e3
const RT := 6460e3
const RAY := Vector3(7.326e-6, 14.262e-6, 33.1e-6)   # fitted to a spectral sky, see tools/fit_spectrum.py
const OZ := Vector3(2.567e-6, 1.716e-6, 0.085e-6)
const SUNC := Vector3(1.1084, 0.9762, 0.9174)        # sunlight above the air
const AIR_G := 13.558e-6
const LUMA := Vector3(0.2126, 0.7152, 0.0722)

@export_enum("test", "low", "medium", "high", "photo") var quality := "high"
@export var altitude_offset := 0.0   ## height above the sea of world y = 0
@export var use_meter := false       ## true: the exposure follows the light at the car (shaders/meter.glsl), by day only: opens under crowns and between towers, closes a little on a pale open causeway
@export var grade_on := true         ## false: contrast, veil and exposure as they were before (day_lift 1.05, AgX 1.25)

var place := {}
var slug := "miami"
var date := {"year": 2026, "month": 12, "day": 25}
var hour := 13.0
var weather := {}                    ## the blended weather now shown
var utc := -1.0                      ## unix time; when set it replaces date and hour for the sky
var physical := true                 ## follows the project setting use_physical_light_units
var manual := false                  ## true: the owner calls step(dt) itself
var air_fx := true                   ## false: no haze reads (before-pictures, measurements)
var clock := 0.0                     ## seconds of simulated weather motion
var world_origin := Vector3.ZERO     ## where the scene's zero lies in the world, for an owner that moves its origin
var ev := 15.0                       ## exposure value now used by the camera
var ev_target := 15.0
var eye := 0.0                       ## stops the meter opens (+) or closes (-) now
var eye_target := 0.0
var _ev_open := 15.0                 # exposure for open ground, without the eye
var _eye_direct := 0                 # answers of the meter still to be taken at once (after a jump)
var _met_n := 0
var _split := PackedFloat32Array()   # the split tone now in the colour table
var _split_tex: ImageTexture
var _eye_soft := 0.0                 # the wish, smoothed once more: trees passing twice a second must not make the picture breathe
var ev_bias := 0.0                   ## stops, plus = brighter picture
var day_lift := 1.0                   ## stops, by day only
var unlit_grey := 0.78               ## after dark: how far moon and sky, as light on things, follow the camera's balance; 0 = off (cobalt roads), 1 = quite grey
var night_k := 0.0                   ## white balance after dark in kelvin, 0 = by place
var city_glow := 1.0                 ## share of the sky glow in places.json
var moon_picture := 3.0              ## the moon on clouds and in the air, times nature: a long exposure shows them so. The light on the ground stays 1
var night_lift := 0.85                ## stops, after dusk
var vis := 30000.0                   ## visibility now, metres
var evening := 1.0                   ## strength of the sky's colour on this day (app_rig.gd evening_of): about 0.75 quiet .. 1.15 glorious
var sun_gap := 0.0                   ## share of a low sun that finds a gap between the clouds whatever stands over the road
var enclosed := 0.0                  ## 0 open road .. 1 inside a tunnel; set by the director
var lamp_level := 0.0
var car_lamps := 0.0                 ## 0 day .. 1: cars drive with their lamps on, from sunset on (a car's own sensor), ten minutes before the street lamps
var sun_klux := Vector3.ZERO         ## direct sun on a square surface at the camera now
var sky_klux := Vector3.ZERO         ## sky light on level ground, estimate used for exposure and cloud shade
var white_k := 6500.0
var state := {}                      ## sun_dir, moon_dir and so on, from P992Almanac.at()

var gpu := P992AtmoGPU.new()
var env := Environment.new()
var attributes := CameraAttributesPhysical.new()
var sun := DirectionalLight3D.new()
var moon := DirectionalLight3D.new()
## A twin of the sun that only reflection probes see, without highlights: one window glinting in a probe would light the whole street.
var sun_for_probes := DirectionalLight3D.new()
const LAYER_EYE := 1 << 18           ## the real sun: cameras yes, probes no
const LAYER_PROBE := 1 << 17         ## its twin: probes yes, cameras no
var sky_mat := ShaderMaterial.new()
var air := P992AirEffect.new()
var lens := P992LensEffect.new()
var overlay := CanvasLayer.new()     ## vignette and grain; hide for measurements
var finish := ShaderMaterial.new()
var world_env := WorldEnvironment.new()

var _tables := {}
var _from := {}
var _to := {}
var _blend := 1.0
var _blend_s := 1.0
var _frame := 0
var _air_key := PackedFloat32Array()
var _phases := 64
var _phase := 0
var _maps := [2, 1, 0]               # older, newer, being written
var _meta := [{}, {}, {}]
var _low_wind := Vector2.ZERO
var _high_wind := Vector2.ZERO
var _snap := 3
## Where the road will lead while the map begun now is shown (radians, NAN: unknown, the camera's own heading counts). The map is fine round one heading and coarse beside it: behind a corner the clouds
## stood smeared sideways for some four seconds, until the next map had been made.
var heading_soon := NAN
var _cw := {}                        # the weather of the cloud map being written: one map, one weather, or its interleaved pixels show a comb while the weather turns
var _age := -1.0                     # growth of the clouds, in feature sizes
var _clock_was := 0.0
var _shade := 1.0                    # cloud shade at the camera now in use
var _shade_direct := 0               # frames left in which the measured shade is taken as it is (after a jump)
var _steps := 48
var _glow_uniform := []
var _sky: Sky
var _attach := false

func _init() -> void:
	_tables = {"places": JSON.parse_string(FileAccess.get_file_as_string(_here("data/places.json"))), "weather": JSON.parse_string(FileAccess.get_file_as_string(_here("data/weather.json")))}
	set_place("miami")
	set_weather("clear", 0.0)

func _here(f: String) -> String:
	return (P992Presets as Script).resource_path.get_base_dir().path_join(f)   # not get_script(): app_rig.gd may be extended from elsewhere

func set_place(s: String) -> void:
	slug = s
	place = _tables.places[s]
	_snap = 1

func set_time(d: Dictionary, h: float) -> void:
	date = d
	hour = h

## Moves to another weather over `seconds`. Every number is blended, so nothing steps. 0 = at once.
func set_weather(id: String, seconds := 120.0) -> void:
	id = id.to_lower().replace("-", "_").replace(" ", "_")
	id = _tables.weather.alias.get(id, id)
	set_weather_values(_tables.weather.weather[id], seconds)

func set_weather_values(w: Dictionary, seconds := 120.0) -> void:
	_from = weather.duplicate() if not weather.is_empty() else w.duplicate()
	_to = w.duplicate()
	for q in [_from, _to]: q.merge({"fog_h": 500.0, "heap": 1.0, "dry": 1.0})   # heap: share of the layer that ordinary heaps fill, the rest is for towers; dry: 0 sea air .. 1 the air behind a cold front
	# A layer that is absent takes the shape of the one that replaces it, so cover alone fades.
	if _from.cover <= 0.0: for k in ["base", "top", "heap", "scale", "layered", "ext"]: _from[k] = _to[k]
	if _to.cover <= 0.0: for k in ["base", "top", "heap", "scale", "layered", "ext"]: _to[k] = _from[k]
	_blend = 0.0 if seconds > 0.0 else 1.0
	_blend_s = maxf(seconds, 0.001)
	if seconds <= 0.0: _snap = 1
	_mix_weather()

func _mix_weather() -> void:
	var t := smoothstep(0.0, 1.0, _blend)
	for k in _to:
		if k == "vis_km": weather[k] = 1.0 / lerpf(1.0 / _from[k], 1.0 / _to[k], t)
		else: weather[k] = lerpf(_from[k], _to[k], t)

## Finish the cloud maps in the coming frames instead of spreading them (stills, jumps in time).
func snap() -> void:
	_snap = 1

func apply_quality(q: String) -> void:
	quality = q
	var c: Dictionary = P992Presets.TABLE[q]
	gpu.map_size = c.cloud_map   # map by map: each takes the new size and steps when its turn comes to be written (_update)
	P992Presets.apply(self, c)

func _ready() -> void:
	var c: Dictionary = P992Presets.TABLE[quality]
	gpu.setup(c.cloud_map)
	air.gpu = gpu
	sky_mat.shader = load(_here("sky.gdshader"))
	sky_mat.set_shader_parameter("sky_lut", gpu.sky_tex)
	sky_mat.set_shader_parameter("trans_lut", gpu.trans_tex)
	var img := Image.create_from_data(128, 128, false, Image.FORMAT_RGBAH, FileAccess.get_file_as_bytes(_here("data/stars.bin")))
	sky_mat.set_shader_parameter("star_grid", ImageTexture.create_from_image(img))
	var sky := Sky.new()
	sky.sky_material = sky_mat
	sky.process_mode = Sky.PROCESS_MODE_INCREMENTAL
	sky.radiance_size = Sky.RADIANCE_SIZE_256
	env.background_mode = Environment.BG_SKY
	_sky = sky   # attached once the tables exist: the engine builds the first reflection map in one go
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	attributes.exposure_aperture = 4.0
	attributes.exposure_shutter_speed = 60.0
	attributes.frustum_far = 60000.0
	world_env.environment = env
	physical = ProjectSettings.get_setting("rendering/lights_and_shadows/use_physical_light_units")
	if physical: world_env.camera_attributes = attributes   # otherwise the rig exposes its own lights and lamps keep picture units
	world_env.compositor = Compositor.new()
	world_env.compositor.compositor_effects = [air, lens]
	add_child(world_env)
	for l in [sun, moon, sun_for_probes]:
		l.shadow_enabled = true
		l.sky_mode = DirectionalLight3D.SKY_MODE_LIGHT_ONLY
		add_child(l)
	sun.light_angular_distance = 0.53
	sun.layers = LAYER_EYE
	sun_for_probes.layers = LAYER_PROBE
	sun_for_probes.light_specular = 0.0
	sun_for_probes.shadow_contact_shadows_allow = false
	sun_for_probes.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
	sun_for_probes.directional_shadow_max_distance = 160.0
	moon.light_angular_distance = 0.52
	var layer := overlay
	layer.layer = -1
	var rect := ColorRect.new()
	rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	finish.shader = load(_here("finish.gdshader"))
	rect.material = finish
	layer.add_child(rect)
	add_child(layer)
	apply_quality(quality)
	_update(0.0)
	_ev_open = ev_target
	ev = ev_target

func _exit_tree() -> void:
	air.gpu = null
	world_env.compositor = null
	gpu.free_all()

static func _aerosol(vis: float, dust: float) -> Dictionary:
	var v := maxf(11000.0, 1.6 * vis if vis < 20000.0 else vis)
	var ext := maxf(3.912 / v - AIR_G, 3e-6)
	var tint := Vector3(0.97, 1.0, 1.04).lerp(Vector3(1.0, 0.86, 0.62), dust)
	return {"ext": ext, "sca": tint * ext * 0.93, "h": lerpf(750.0, 1300.0, smoothstep(18000.0, 32000.0, v)), "g": lerpf(0.70, 0.76, smoothstep(18000.0, 24000.0, v))}

## Share of sunlight left at height h, for a body at sine `mu` of altitude (rgb). Same integral as transmittance.glsl.
func _to_space(h: float, mu: float, a: Dictionary, fog: float, fog_h: float) -> Vector3:
	var r := RG + maxf(h, 1.0)
	var d := -r * mu + sqrt(maxf(0.0, r * r * (mu * mu - 1.0) + RT * RT))
	var od := Vector3.ZERO
	for i in 40:
		var m := (i + 0.5) / 40.0
		var s := m * m * d
		var y := maxf(sqrt(r * r + s * s + 2.0 * r * mu * s) - RG, 0.0)
		var e: float = a.ext * exp(-y / a.h) + fog * exp(-y / fog_h)
		od += (RAY * exp(-y / 8000.0) + Vector3(e, e, e) + OZ * maxf(0.0, 1.0 - absf(y - 25000.0) / 15000.0)) * (2 * i + 1) / 1600.0 * d
	var mh := -sqrt(maxf(0.0, 1.0 - RG * RG / (r * r)))
	return SUNC * Vector3(exp(-od.x), exp(-od.y), exp(-od.z)) * smoothstep(-0.0046, 0.0046, mu - mh)

const _LUX := [[20, 3.74, 3.97, -4.07, 1.47], [5, 3.05, 13.28, -45.98, 64.33], [-0.8, 2.88, 22.26, -207.64, 1034.30], [-5, 2.88, 21.81, -258.11, -858.36], [-12, 2.70, 12.17, -431.69, -1899.83], [-18, 13.84, 262.72, 1447.42, 2797.93]]
## Clear-sky light on level ground in lux (Explanatory Supplement fit), as in World/sky.py
static func daylight_lux(alt_deg: float) -> float:
	for r in _LUX:
		if alt_deg >= r[0]:
			var x := alt_deg / 90.0
			return pow(10.0, r[1] + r[2] * x + r[3] * x * x + r[4] * x * x * x)
	return 0.0

var slow_clouds := false             ## under a mostly closed sky, and after dark under any, each cloud map is spread over 144 frames instead of 64: there the march is the dearest work outside the picture and single clouds are least seen
func _process(dt: float) -> void:
	if not manual: _update(dt)

func step(dt: float) -> void:
	if is_node_ready(): _update(dt)

var wind := Vector2.ZERO             ## m/s towards +X, +Z; zero = the place's usual wind
var _wind := Vector2.ZERO
func _ease_winds(dt: float) -> void:
	var want := wind
	if want == Vector2.ZERO:
		var to := deg_to_rad(place.wind_from + 180.0)
		want = Vector2(sin(to), -cos(to)) * maxf(1.0, place.wind + weather.wind)
	_wind = want if _wind == Vector2.ZERO else _wind.lerp(want, 1.0 - exp(-dt / 60.0))

func _update(dt: float) -> void:
	_frame += 1
	if _attach:
		env.sky = _sky
		_attach = false
	clock += dt
	if _age >= 0.0: _age += (clock - _clock_was) / float(weather.scale)   # also when an owner sets the clock
	_clock_was = clock
	if _blend < 1.0:
		_blend = minf(1.0, _blend + dt / _blend_s)
		_mix_weather()
	state = P992Almanac.at_days(place, utc / 86400.0 - 10957.5) if utc >= 0.0 else P992Almanac.at(place, date, hour)
	_ease_winds(dt)
	var w := weather
	var cam := get_viewport().get_camera_3d()
	var pos := cam.global_position if cam else Vector3.ZERO
	pos += world_origin   # clouds stand over the land: when the app moves its origin the sky must not jump
	var height := pos.y + altitude_offset
	var month: int = date.month - 1
	# The monthly table is an average; a dry clear day sees much farther.
	vis = minf(place.vis[month] * (1.0 + 1.2 * w.direct * (1.0 - w.rain) * w.dry), w.vis_km) * 1000.0
	var a := _aerosol(vis, w.dust)
	var fog := maxf(0.0, 3.912 / vis - a.ext - AIR_G)
	var alt := rad_to_deg(state.sun_alt)
	var closed: float = w.cover * w.layered
	# Light under a closed deck: the share of clear daylight that the table lets through, spread evenly over the deck.
	var ts := _to_space(height, state.sun_dir.y, a, fog, w.fog_h)
	var clear := daylight_lux(alt) / 1000.0
	var tone := (ts * maxf(state.sun_dir.y, 0.0) * TOA + Vector3(0.55, 0.85, 1.35) * maxf(clear, 1e-8) * 0.25)   # never 0: with the sun below -18 degrees and the deck fully closed, sky_tone below was 0 / 0
	tone = tone / tone.dot(LUMA)
	tone = tone.lerp(Vector3(0.97, 1.0, 1.05), 0.8 * smoothstep(-4.0, 6.0, alt) * closed)   # a closed deck mixes sun and sky to neutral grey
	var deck: Vector3 = tone * clear * w.trans * closed / PI
	var under := lerpf(1.0, w.direct, smoothstep(0.3, 1.0, w.cover))
	var moon_top: float = 0.00032 * pow(state.moon_illum, 1.6) * smoothstep(-0.02, 0.05, state.moon_dir.y)
	var city := 0.0
	var city_rgb := Vector3(1e-6, 0.74e-6, 0.5e-6)
	_glow_uniform.clear()
	for g in place.glow:
		var k: float = g[2] * (1.0 + 2.6 * w.cover) * smoothstep(1.0, -5.0, alt) * 0.022 * city_glow   # sky.py strength is relative; 0.05 becomes 0.2 cd/m2 at the horizon
		_glow_uniform.append([deg_to_rad(g[0]), deg_to_rad(g[1]), k, Vector3(g[3][0], g[3][1], g[3][2])])
		city += k * 2.0
		city_rgb += k * Vector3(g[3][0], g[3][1], g[3][2])
	_low_wind += _wind * (1.0 + w.base / 3500.0) * dt
	_high_wind += _wind.rotated(0.3) * 3.2 * dt
	var c: Dictionary = P992Presets.TABLE[quality]
	var ground := Vector3(place.albedo[0], place.albedo[1], place.albedo[2]).lerp(Vector3(0.78, 0.8, 0.82), place.snow[month])

	var ground_m: float = place.get("alt_m", 0.0)   # table heights are above the road
	# Clouds: one map is written over `_phases` frames with everything frozen, then the two finished ones are cross-faded.
	var heading := 0.0
	if cam and get_viewport() is Window: sky_mat.set_shader_parameter("probe_px", maxf(0.0025, 2.2 * tan(deg_to_rad(cam.fov) * 0.5) / maxf(get_viewport().size.y * get_viewport().scaling_3d_scale, 1.0)))
	if cam: heading = atan2(-cam.global_basis.z.x, cam.global_basis.z.z)
	if is_finite(heading_soon): heading = heading_soon
	var jumped := _snap > 0      # before the burst below spends it: a jump of the clock takes the new exposure at once
	var burst := _snap > 0 and gpu.ready
	if burst and _high_wind.length() > 1e6:   # Vector2 holds 32 bits: after some days of wind a frame's step is lost in the rounding and the clouds stand. All maps are new here anyway.
		_low_wind = Vector2.ZERO; _high_wind = Vector2.ZERO
	if _phase == 0 or burst:
		_phases = 144 if slow_clouds and (w.cover > 0.6 or lamp_level >= 1.0) and c.cloud_phases == 64 else c.cloud_phases      # always a square number: clouds.glsl writes every 12th pixel each way instead of every 8th
		_steps = c.cloud_steps
		gpu.resize_map(_maps[2])
		if _age < 0.0: _age = clock / w.scale
		elif w.scale != _cw.scale:   # clouds grow or shrink around the car. Around the zero point of the wind, 100 km away, the whole field raced over the sky while the weather turned.
			var mv: Vector2 = (Vector2(pos.x, pos.z) - _low_wind) * (1.0 - w.scale / _cw.scale)
			_low_wind += mv
			for q in _meta: if not q.is_empty(): q.low += mv
		_cw = w.duplicate()
		_meta[_maps[2]] = {"cam": Vector3(pos.x, height, pos.z), "low": _low_wind, "high": _high_wind, "az": heading, "t": _age * w.scale}
	var m: Dictionary = _meta[_maps[2]]
	var cw := _cw
	var sd: Vector3 = state.sun_dir
	var md: Vector3 = state.moon_dir
	var ms: Vector3 = a.sca
	var p := PackedFloat32Array([sd.x, sd.y, sd.z, TOA if alt > -18.5 else 0.0, md.x, md.y, md.z, moon_top * moon_picture, pos.x, maxf(height, 1.0), pos.z, _glow_uniform[0][0] if not _glow_uniform.is_empty() else 0.0,
		ms.x, ms.y, ms.z, a.h, a.ext, a.g, fog, w.fog_h, deck.x, deck.y, deck.z, under, cw.base + ground_m, cw.top + ground_m, cw.cover, cw.ext, cw.scale, cw.layered, _low_wind.x, _low_wind.y,
		cw.ci_cover, cw.ci_od, cw.ci_scale, 9000.0 + ground_m, _high_wind.x, _high_wind.y, city * 0.25, city_rgb.y / city_rgb.x, _phase, _phases, m.az, cw.heap, gpu.map_sizes[_maps[2]].x, gpu.map_sizes[_maps[2]].y, _steps, 8000.0,
		ground.x, ground.y, ground.z, city_rgb.z / city_rgb.x, m.cam.x, m.cam.y, m.cam.z, m.t, m.low.x, m.low.y, m.high.x, m.high.y])
	var key := PackedFloat32Array([ms.x, ms.y, a.h, a.ext, a.g, fog, w.fog_h, ground.x])
	var any_cloud: bool = w.cover > 0.0 or w.ci_cover > 0.0
	if burst:
		_snap -= 1
		_shade_direct = 2 * c.shadow_every + 8
		_air_key = key
		gpu.frame(p, true, true, true, -1)
		if any_cloud:
			for q in _phases:
				p[40] = q
				gpu.frame(p, false, false, false, _maps[2])
		_maps = [_maps[2], _maps[2], (_maps[2] + 1) % 3]
		_phase = 0
		if env.sky == null: _attach = true
	elif gpu.ready:
		var remade := false
		for i in key.size(): if _air_key.is_empty() or absf(key[i] - _air_key[i]) > 0.004 * absf(key[i]) + 1e-9: remade = true
		if remade: _air_key = key
		gpu.frame(p, remade, remade or _frame % c.sky_every == 0, _frame % c.shadow_every == 1, _maps[2] if any_cloud else -1)
		_phase += 1
		if _phase >= _phases:
			_phase = 0
			_maps = [_maps[1], _maps[2], 3 - _maps[1] - _maps[2]]

	# Direct light. The cloud shade at the camera is measured on the GPU and followed softly.
	var measured := gpu.shade_at_camera if any_cloud else 1.0   # new only every `shadow_every` frames: used raw, the sun moved in steps
	_shade = measured if dt <= 0.0 or _shade_direct > 0 else lerpf(measured, _shade, exp(-dt / 0.5))
	_shade_direct = maxi(_shade_direct - 1, 0)
	var shade := _shade
	shade = lerpf(shade, 1.0, sun_gap * smoothstep(12.0, 6.0, alt))
	shade = lerpf(shade, 0.0, smoothstep(0.75, 1.0, closed) * (1.0 - w.direct))
	var esun := ts * TOA
	_set_light(sun, sd, esun * maxf(shade, 0.02), alt > -1.0)
	_set_light(sun_for_probes, sd, esun * maxf(shade, 0.02), alt > -1.0)
	if cam: cam.cull_mask &= ~LAYER_PROBE
	var tm := _to_space(height, md.y, a, fog, w.fog_h)
	sun_klux = esun * shade
	var esky_lum := clear * lerpf(1.0, w.trans, closed)
	var sky_tone := Vector3(0.94, 1.0, 1.22).lerp(tone, closed)   # open sky as integrated from the table; under a deck the light of the deck
	sky_klux = sky_tone / sky_tone.dot(LUMA) * maxf(esky_lum - esun.dot(LUMA) * maxf(sd.y, 0.0) * lerpf(1.0, 0.0, closed), 0.12 * esky_lum) + Vector3.ONE * (city + tm.dot(LUMA) * moon_top * 0.2) * 2.0

	if not sky_klux.is_finite():   # guard: exposure, white balance and air all start from this value
		push_error("P992 light: sky light is not a number")
		sky_klux = Vector3.ONE * 1e-7

	# Exposure: light on level ground and on upright things facing the sun, and never below what street lamps give at night.
	var level := (sky_klux.dot(LUMA) + sun_klux.dot(LUMA) * maxf(sd.y, 0.0)) * 1000.0
	var square := sun_klux.dot(LUMA) * 1000.0 * (1.0 - maxf(sd.y, 0.0))
	var e := log(maxf(level + 0.3 * square, 1e-6) / 2.5) / log(2.0)
	e += 0.10 * maxf(0.0, 12.0 - e) + 0.5 * place.snow[month] * smoothstep(4.0, 12.0, e)
	e = log(pow(2.0, maxf(e, place.night_ev - 8.0)) + pow(2.0, place.night_ev)) / log(2.0)
	e += lerpf(0.2, 0.55, w.direct) * smoothstep(-7.0, -2.0, alt) * smoothstep(10.0, 3.0, alt)
	# Real cameras place sunlit surfaces brighter than an incident meter would (Shared/PHOTOREAL.md rule 2).
	e -= (day_lift if grade_on else 1.05) * smoothstep(-6.0, 8.0, alt) * (1.0 - 0.9 * closed)   # under a closed deck the sky itself is the brightest thing: keep its tone
	e += 0.4 * w.rain * closed * smoothstep(-6.0, 8.0, alt)   # a rain deck stays dark: exposed as an even white sky it lost its threat
	e -= night_lift * smoothstep(0.0, -8.0, alt)
	var look := hour_look(alt) if grade_on else PackedFloat32Array([0, 1, 1, 1])
	e -= look[0] * (1.0 - 0.5 * closed)
	var seen := lerpf(look[1], 1.0, 0.7 * closed); var rose := smoothstep(-8.0, -3.0, alt) * smoothstep(14.0, 5.0, alt) * (1.0 - closed) if grade_on else 0.0; var blue := smoothstep(-4.0, -10.0, alt) * (1.0 - 0.5 * closed) if grade_on else 0.0      # after dark the sky one sees keeps the blue of the hour; under the town's glow it came out grey
	sky_mat.set_shader_parameter("show_filter", Vector3(1.0 + 0.07 * rose, 1.0 - 0.11 * rose, 1.0 + 0.06 * rose) * seen * Vector3.ONE.lerp(Vector3(0.88, 0.95, 1.28), blue))
	sky_mat.set_shader_parameter("show", Vector4(0.35 * rose, lerpf(1.0, look[2], lerpf(1.0, 0.4, closed) * evening), look[3], smoothstep(0.5, -3.5, alt) * smoothstep(-13.0, -8.0, alt) * pow(1.0 - closed, 2.0) * minf(evening, 1.0) if grade_on else 0.0)); air.seen = seen
	ev_target = lerpf(e, 6.0, enclosed) - ev_bias
	_ev_open = ev_target if dt <= 0.0 or jumped else ev_target + (_ev_open - ev_target) * exp(-dt / (0.7 if ev_target > _ev_open else 1.6))
	_look_round(level + 0.3 * square, alt, dt, jumped)
	ev = _ev_open - eye
	attributes.exposure_sensitivity = 100.0 * 16.0 * 60.0 / pow(2.0, ev)
	white_k = 5500.0 + 700.0 * w.cover + 500.0 * smoothstep(12.0, 4.0, alt) * (1.0 - w.cover)
	white_k = lerpf(white_k, night_k if night_k > 0.0 else 4400.0 if place.night_ev >= 2.0 else 5000.0, maxf(smoothstep(-4.0, -10.0, alt), enclosed))
	# By day the balance follows the light itself, as a camera's does; a low sun keeps two thirds of its warmth, lamps are only partly corrected.
	# In deep shade only skylight is left: the balance goes half of the way there, or the street under trees comes out blue.
	var total := sky_klux + sun_klux * maxf(sd.y, 0.15) * (1.0 - 0.6 * smoothstep(0.2, 1.8, eye)) + Vector3.ONE * 1e-9   # a place without city glow has no light at all on a moonless night
	total /= total.dot(LUMA)
	var auto_k := 0.75 * smoothstep(2.0, 25.0, alt) + (lerpf(0.42, 0.12, smoothstep(-2.5, 3.0, alt)) if grade_on else 0.32) * (1.0 - smoothstep(2.0, 25.0, alt))
	var day := Vector3(pow(total.x, -auto_k), pow(total.y, -auto_k), pow(total.z, -auto_k))
	day.y *= 1.0 - (0.03 if grade_on else 0.045) * smoothstep(20.0, 5.0, alt) * (smoothstep(-4.0, 3.0, alt) if grade_on else smoothstep(-8.0, -2.0, alt))   # cameras take out the green of a low sun
	day /= day.dot(LUMA * total)
	lens.balance = day.lerp(white_gains(white_k), maxf(lamp_level, enclosed))
	var dark := lamp_level * smoothstep(-2.0, -7.0, alt)      # not at sunset: that blue is the hour's own
	_set_light(moon, md, unlit(tm, lens.balance, unlit_grey) * moon_top * shade, alt < -6.0 and moon_top > 1e-6)
	var low := unlit(Vector3.ONE, lens.balance, 1.0) * Vector3(1.03, 1.02, 0.90); var high := unlit(Vector3.ONE, lens.balance, unlit_grey) * Vector3(0.96, 1.01, 1.0)      # by the horizon the city's lamps, a warm grey; above it a trace of blue
	low /= low.dot(LUMA)
	sky_mat.set_shader_parameter("unlit_low", Vector4(low.x, low.y, low.z, dark * minf(unlit_grey * 1.1, 1.0))); sky_mat.set_shader_parameter("unlit_high", high)
	var g := grade(alt, closed, w.rain, vis, eye) if grade_on else {"contrast": 1.25, "veil": 0.035, "colour": 1.25}
	env.tonemap_agx_contrast = lerpf(g.contrast, 1.25, lamp_level)   # inside the engine's own tone curve, so it costs nothing; night stays as it was measured
	_tint(split(alt, closed) if grade_on else PackedFloat32Array([0, 0, 0, 0, 0, 0]))
	env.tonemap_agx_white = lerpf(6.0 if grade_on else 16.29, 16.29, lamp_level)   # by day whites are reached sooner: bright cloud rims; lamps need the room
	lens.colour = lerpf(g.colour, 1.15, lamp_level)   # by day the real pictures carry more colour than ours did (13 against 10)
	env.glow_mix = lerpf(g.veil, 0.05, lamp_level)   # the veil round lamps in night pictures of real cameras is stronger: open aperture, front glass never clean
	finish.set_shader_parameter("grain", lerpf(0.6, 0.8, lamp_level))
	finish.set_shader_parameter("seed", float(_frame % 211))
	var natural := level - city * 2000.0       # lamps answer to the sky, not to the glow of their own city under cloud
	car_lamps = 1.0 - smoothstep(120.0, 600.0, natural)
	var lamps := clampf(1.0 - smoothstep(15.0, 60.0, natural), 0.0, 1.0)
	if absf(lamps - lamp_level) > 0.01 or (lamps != lamp_level and (lamps == 0.0 or lamps == 1.0)):
		lamp_level = lamps
		lamps_changed.emit(lamps)

	# Godot 4.8 bakes the exposure into the sky's reflection map and multiplies by it again (sky.cpp: baked_exposure holds only the
	# luminance multiplier). So the engine's factor is held at exactly 1 and the sky shader applies the exposure itself.
	var norm := kcd_to_picture() / 1000.0
	env.background_intensity = 1.0 / norm if physical else 1.0
	sky_mat.set_shader_parameter("exposure", kcd_to_picture())
	air.esun = Color(esun.x, esun.y, esun.z, maxf(shade, 0.02))
	air.esky = Color(maxf(sky_klux.x, 1e-7), maxf(sky_klux.y, 1e-7), maxf(sky_klux.z, 1e-7), kcd_to_picture())
	air.sun_dir = sd if alt > -1.0 else md
	air.shade = 1.0 if any_cloud and c.cloud_shade else 0.0
	_sky_uniforms(sd, md, moon_top, height, any_cloud, pos)
	_haze(alt)

## Stops to open for a measured mean `lum` (kcd/m2 of the things ahead) when open ground gets `lux`. An open street answers like a grey of 0.09 (15 of the Mac's
## pictures: 0.07 to 0.10; pale causeways 0.21 and 0.28; under trees and between towers 0.02 to 0.05). Shade is opened by most of what it lacks, not all: shade must stay shade.
static func eye_stops(lum: float, lux: float) -> float:
	var m := log(maxf(lum * PI * 1000.0 / maxf(lux, 1e-3), 1e-5) / 0.09) / log(2.0)
	if m < 0.0: return minf((-m - 0.5 * (1.0 - exp(m))), 2.2)
	return -minf(0.25 * maxf(0.0, m - 0.25), 0.4)

## After dark the lamps' own exposure holds. Only where hardly a lamp stands does the eye open, up to 1.5 stops, so that moon and city glow show the shapes.
## `pic`: mean picture value without the eye; lit streets on the Mac give 0.018 to 0.047 and stay as they are.
static func night_stops(pic: float) -> float:
	return clampf(-0.6 * log(maxf(pic, 1e-6) / 0.014) / log(2.0), 0.0, 1.5)

func _look_round(lux: float, alt: float, dt: float, jumped: bool) -> void:
	air.meter_on = use_meter
	if jumped: _eye_direct = 6
	var day := smoothstep(-5.0, 4.0, alt)
	if not air.meter_on:
		eye_target = 0.0
		if dt <= 0.0: eye = 0.0
	elif air.met_n != _met_n:
		_met_n = air.met_n
		if air.met.z >= 40.0: eye_target = lerpf(night_stops(pow(2.0, air.met.x) * 1000.0 / (1.2 * pow(2.0, _ev_open))), eye_stops(pow(2.0, air.met.x), lux), day) * (1.0 - enclosed)   # too few points: the car looks at sky or water only, keep what was
		if _eye_direct > 0: _eye_direct -= 1; _eye_soft = eye_target; eye = eye_target
	if dt > 0.0:   # a second or two, faster into the light than into shade; never more than 0.9 stops a second
		_eye_soft = lerpf(eye_target, _eye_soft, exp(-dt / 0.8))
		var want := _eye_soft
		eye += clampf((want - eye) * (1.0 - exp(-dt / (2.2 if want > eye else 1.2))), -0.9 * dt, 0.9 * dt)

## The look of the hour as numbers, all of them continuous in sun, weather and shade. contrast: slope of the tone curve at middle grey (engine: 1.25);
## veil: share of all light a lens spreads over the picture; colour: strength of colour before the curve (a steeper curve adds its own).
static func grade(alt: float, closed: float, rain: float, vis_m: float, shade: float) -> Dictionary:
	var high := smoothstep(6.0, 30.0, alt)
	var c := lerpf(1.42, 1.50, high)
	c = lerpf(c, 1.36, closed)                                   # under a deck the light itself is soft
	c = lerpf(c, 1.30, maxf(0.6 * rain, smoothstep(9000.0, 2000.0, vis_m)))   # thick air must stay milky
	c = lerpf(c, 1.28, smoothstep(0.2, 1.8, shade))              # crowns and doorways stay readable once the eye is open
	c = lerpf(1.25, c, smoothstep(-6.0, 2.0, alt))
	return {"contrast": c, "veil": lerpf(0.026, 0.013, high), "colour": lerpf(1.12, 1.20, high)}

## The hour as a photographer would set it, by sun height: [degrees, stops opened, depth of the sky one sees, strength of its colour, the sky's light on things].
## A sunset is exposed for the street and the sky is held back by a graduated filter; the light the sky gives stays whole. By day the same filter makes the blue deeper. At night the lamps' exposure stays
## as it was measured and only the sky's faint light is stronger: what a town sends back from walls, haze and windows, and what no lamp here counts.
const HOUR := [[-90.0, [0.0, 1.0, 1.45, 1.7]], [-13.0, [0.0, 1.0, 1.45, 1.7]], [-7.5, [0.50, 0.78, 1.38, 1.25]], [-4.0, [0.75, 0.55, 1.34, 1.0]], [-1.0, [0.38, 0.55, 1.20, 1.0]], [3.0, [0.20, 0.66, 1.14, 1.0]], [9.0, [0.0, 0.80, 1.14, 1.0]], [25.0, [0.0, 0.84, 1.14, 1.0]], [90.0, [0.0, 0.84, 1.14, 1.0]]]
static func hour_look(alt: float) -> PackedFloat32Array:
	for i in HOUR.size() - 1:
		if alt <= HOUR[i + 1][0]:
			var t := smoothstep(HOUR[i][0], HOUR[i + 1][0], alt); var o := PackedFloat32Array()
			for k in 4: o.append(lerpf(HOUR[i][1][k], HOUR[i + 1][1][k], t))
			return o
	return PackedFloat32Array(HOUR[-1][1])

## Split tone: what the hour adds to shade (first three, rgb) and to lights (last three), in shares of the finished picture. Black, white and the exposure stay.
## High sun: cool shade, warm lights. Low sun: peach in the lights. After sunset: pink in sky and reflections, shade only a little cool, asphalt and silver paint near neutral. A closed deck takes most of it away.
const SPLIT := [[-90.0, [.0, .0, .010, .010, .0, -.004]], [-9.0, [.0, .0, .010, .010, .0, -.004]], [-3.0, [-.002, .0, .010, .034, -.010, .016]], [2.0, [.0, -.002, .012, .042, -.008, .010]], [8.0, [.002, -.002, .014, .034, .0, .0]], [25.0, [-.008, .004, .014, .014, .008, -.006]], [90.0, [-.008, .004, .014, .014, .008, -.006]]]
static func split(alt: float, closed: float) -> PackedFloat32Array:
	var o := PackedFloat32Array([0, 0, 0, 0, 0, 0])
	for i in SPLIT.size() - 1:
		if alt >= SPLIT[i][0] and alt <= SPLIT[i + 1][0]:
			var t := smoothstep(SPLIT[i][0], SPLIT[i + 1][0], alt)
			for k in 6: o[k] = lerpf(SPLIT[i][1][k], SPLIT[i + 1][1][k], t) * lerpf(1.0, 0.35, closed)
			break
	return o

## Writes the split tone into the engine's colour table (one curve for each channel, three texture reads a pixel in the tone pass that runs anyway).
func _tint(v: PackedFloat32Array) -> void:
	var same := _split.size() == 6
	if same: for k in 6: same = same and absf(v[k] - _split[k]) < 0.0004
	if same: return
	_split = v
	var img := Image.create_empty(128, 1, false, Image.FORMAT_RGBAH)
	for i in 128:
		var x := i / 127.0; var a := 6.75 * x * (1.0 - x) * (1.0 - x); var b := 9.48 * x * x * x * (1.0 - x)   # lights peak at three quarters: sky and reflections, not asphalt or paint
		img.set_pixel(i, 0, Color(x + a * v[0] + b * v[3], x + a * v[1] + b * v[4], x + a * v[2] + b * v[5]))
	if _split_tex: _split_tex.update(img)
	else:
		_split_tex = ImageTexture.create_from_image(img)
		env.adjustment_color_correction = _split_tex
		env.adjustment_enabled = true

## Rec.709 gains that make light of this colour temperature neutral, brightness kept (as World/sky_atmosphere.py).
static func white_gains(k: float) -> Vector3:
	var x := -4.6070e9 / (k * k * k) + 2.9678e6 / (k * k) + 99.11 / k + 0.244063
	var y := -3.0 * x * x + 2.87 * x - 0.275
	if k < 4000.0:   # daylight formula ends here; below it lamps follow the glowing-body line (Kim 2002)
		x = -0.2661239e9 / (k * k * k) - 0.2343589e6 / (k * k) + 877.6956 / k + 0.179910
		y = -0.9549476 * x * x * x - 1.37418593 * x * x + 2.09137015 * x - 0.16748867 if k > 2222.0 else -1.1063814 * x * x * x - 1.34811020 * x * x + 2.18555832 * x - 0.20219683
	var v := Vector3(x / y, 1.0, (1.0 - x - y) / y)
	var g := Vector3(1.0 / Vector3(3.2406, -1.5372, -0.4986).dot(v), 1.0 / Vector3(-0.9689, 1.8758, 0.0415).dot(v), 1.0 / Vector3(0.0557, -0.2040, 1.0570).dot(v))
	return g / g.dot(LUMA)

## Light `c` as it must fall on things so that the camera's balance leaves only (1 - share) of its cast. Strength stays.
static func unlit(c: Vector3, balance: Vector3, share: float) -> Vector3:
	var o := Vector3(c.x * pow(balance.x, -share), c.y * pow(balance.y, -share), c.z * pow(balance.z, -share))
	return o * (c.dot(LUMA) / maxf(o.dot(LUMA), 1e-9))

## Multiply kcd/m2 by this to get the value stored in the picture before tone mapping.
func kcd_to_picture() -> float:
	return 1000.0 / (1.2 * pow(2.0, ev))

## light_energy or lumens for a lamp of so many candela, whichever unit the project uses.
func set_candela(l: Light3D, cd: float) -> void:
	if physical: l.light_intensity_lumens = cd * (PI if l is SpotLight3D else 4.0 * PI)
	else: l.light_energy = cd * kcd_to_picture() / 1000.0 / PI

func _set_light(l: DirectionalLight3D, d: Vector3, e: Vector3, on: bool) -> void:
	var top := maxf(e.x, maxf(e.y, e.z))
	l.visible = on and top > 1e-7
	if not l.visible: return
	l.light_color = Color(e.x / top, e.y / top, e.z / top).linear_to_srgb()
	if physical: l.light_intensity_lux = top * 1000.0
	else: l.light_energy = top * kcd_to_picture() / PI
	l.global_basis = Basis.looking_at(-d, Vector3.UP if absf(d.y) < 0.99 else Vector3.RIGHT)

func _shift(m: Dictionary, pos: Vector3, height: float) -> Vector4:
	if m.is_empty(): return Vector4(0, 0, 0, 1000)
	var moved: Vector2 = Vector2(pos.x - m.cam.x, pos.z - m.cam.z) - (_low_wind - m.low if weather.cover > 0.02 else _high_wind - m.high)
	var h: float = (lerpf(weather.base, weather.top, 0.3 * weather.heap) if weather.cover > 0.02 else 9000.0) + place.get("alt_m", 0.0)
	return Vector4(moved.x, moved.y, m.az, maxf(h - height, 100.0))

func _sky_uniforms(sd: Vector3, md: Vector3, moon_top: float, height: float, any_cloud: bool, pos: Vector3) -> void:
	var u := {"map_a": gpu.cloud_tex[_maps[0]], "map_b": gpu.cloud_tex[_maps[1]], "map_mix": float(_phase) / _phases, "shift_a": _shift(_meta[_maps[0]], pos, height), "shift_b": _shift(_meta[_maps[1]], pos, height),
		"sun_dir": sd, "sun_klux": TOA, "moon_dir": md, "moon_klux": moon_top, "cam_height": maxf(height, 1.0), "star_basis": state.stars, "has_clouds": 1.0 if any_cloud else 0.0}
	for k in u: sky_mat.set_shader_parameter(k, u[k])
	var g4 := []
	var gc := PackedVector3Array()
	for i in 4:
		var on: bool = i < _glow_uniform.size()
		g4.append(Vector4(_glow_uniform[i][0], _glow_uniform[i][1], _glow_uniform[i][2], 0) if on else Vector4.ZERO)
		gc.append(_glow_uniform[i][3] if on else Vector3.ZERO)
	sky_mat.set_shader_parameter("glow", g4)
	sky_mat.set_shader_parameter("glow_color", gc)

## Heat haze over the far road: dry asphalt under a high sun.
func _haze(alt: float) -> void:
	var c: Dictionary = P992Presets.TABLE[quality]; var w := weather
	var dry := 1.0 - clampf(maxf(float(w.get("rain", 0.0)), maxf(float(w.get("wet", 0.0)), float(w.get("snow", 0.0)))), 0.0, 1.0)
	var sunheat := smoothstep(12.0, 36.0, alt) * float(w.get("direct", 1.0)) * dry
	lens.fx_time = clock
	lens.haze_road = 1.65 * sunheat * smoothstep(18.0, 36.0, _temp_c() + 18.0 * sunheat) if air_fx and c.haze else 0.0

## Director weather carries temperature; a table weather does not, so estimate it. Miami in December lands near 14 °C.
func _temp_c() -> float:
	if weather.has("temp_c") and float(weather.temp_c) > -80.0: return float(weather.temp_c)
	var lat := absf(float(place.get("lat", 25.0)))
	var season := cos((int(date.month) - 7) * PI / 6.0)
	if float(place.get("lat", 25.0)) < 0.0: season = -season
	return 30.0 - 0.35 * lat + 8.0 * season - 6.0 * float(weather.get("rain", 0.0))
