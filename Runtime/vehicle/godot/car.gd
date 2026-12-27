class_name PorscheCar extends Node3D
## The Porsche: detail levels, wheels, steering, springs, lamps, weather states and spray. Interface: Runtime/vehicle/API.md.
## Origin on the road between the axles, front to -Z. drive(state, delta) once per frame with the director's ego dictionary plus night and wetness.
const CAR := 2                    # render layer of the car: the app's reflection probe leaves it out
const Headlamps := preload("headlamps.gd")
const DIR := "res://vehicle/assets/"
const WB := 2.457
const RADIUS := {"F": 0.342, "R": 0.359}          # rolling radius: wheel turns = road covered / this
const NITS := 4000.0                # one unit of lamp power (Vehicle/lights_mats.py) in cd/m2, used when the project works in physical light units
const KINDS := {"solid": 0, "paint": 1, "carbon": 2, "tyre": 3, "rotor": 4}
const REACH := [0.0, 16.0, 55.0, 0.0]              # a detail level is used up to this distance (metres). Level 0 is not loaded: no camera of the app comes nearer than level 1 is made for; set_lod(0) fetches it
## Channels 0..1 that a caller may set; NAN leaves the choice to drive().
@export var probe := false          # own reflection probe; the app brings one, the test stage does not
@export var silver := 1.0           # the one knob for the paint: below 1 darker, above 1 lighter (0.7 to 1.3 is sensible)
@export var emitters := true
var force_lod := -1
var lamp_gain := 1.0
var eye := 0.0                      ## picture units per cd/m2 of the camera now (main.gd); 0: the bench, where 4000 cd/m2 are 1
var physical := bool(ProjectSettings.get_setting("rendering/lights_and_shadows/use_physical_light_units"))
var wet := 0.0
var rain := 0.0
var dirt := 0.04
var snow := 0.0
var channels := {"running": 0.0, "head": 0.0, "brake": 0.0, "high_stop": 0.0, "indicator_l": 0.0, "indicator_r": 0.0, "plate": 0.0, "fog": 0.0}
var body: Node3D
var hubs := {}
var spins := {}
var _rest := {}
var _tree: Node3D
var _cache := {}
var _have := []
var _mats: Array[ShaderMaterial] = []
var _tyres: Array[ShaderMaterial] = []
var _discs: Array[ShaderMaterial] = []
var _lamp: Array[ShaderMaterial] = []
var _glow := PackedVector4Array()
var _info := {}
var _beams: Array[SpotLight3D] = []
var _patch: Decal
var _small := {}
var _angle := {"FL": 0.0, "FR": 0.0, "RL": 0.0, "RR": 0.0}
var _spring := {"heave": Vector2.ZERO, "pitch": Vector2.ZERO, "roll": Vector2.ZERO}
var _wheel_z := {}
var _clock := 0.0
var _heat := 0.0
var _speed := 0.0
var _probe: ReflectionProbe
var _probe_at := 0.0
var _spray: Array[GPUParticles3D] = []
var _shade: Array[MeshInstance3D] = []
var _wipe := 0.0
var _wiping := false
var _noise := FastNoiseLite.new()      # the unevenness every road has, felt by the springs
var _metres := 0.0
var habits := CarHabits.new()
var _flash: Array = []                 # exhaust: one light, two sprites
var _no_ssr: Array = []
var _look := Vector2.ZERO               # the driver's head: turn, lean
var _breath: GPUParticles3D
var _travel := {"FL": 0.0, "FR": 0.0, "RL": 0.0, "RR": 0.0}

func _init() -> void: set_meta("own_beams", true)

func _ready() -> void:
	_info = JSON.parse_string(FileAccess.get_file_as_string(DIR + "car.json"))
	var first := 0 if force_lod == 0 else 1; var tree: Node3D = (load(DIR + "car_L%d.glb" % first) as PackedScene).instantiate(); add_child(tree); _tree = tree
	for lod in range(first, 4): _fetch(lod, first)
	body = tree.find_child("P992_Body", true, false)
	for w: String in _angle:
		hubs[w] = tree.find_child("P992_Hub_" + w, true, false); spins[w] = tree.find_child("P992_Spin_" + w, true, false); _rest[w] = (hubs[w] as Node3D).transform
	for n: String in ["P992_WingHinge", "P992_SteeringWheel", "P992_Details_WiperPivot_L", "P992_Details_WiperPivot_R", "P992_Head"]:
		var k := tree.find_child(n, true, false) as Node3D
		if k: _rest[n] = k.transform; hubs[n] = k
	_rest["body"] = body.transform
	_noise.noise_type = FastNoiseLite.TYPE_SIMPLEX; _noise.frequency = 0.16; _noise.fractal_octaves = 2; _noise.seed = 992;
	_lights(); _shadow(); _flames()
	if emitters: _make_spray()
	if probe: _make_probe()
	set_lod(force_lod); _push()

## Hand over the compositor of the view: the engine's screen reflections then leave the car alone (no_ssr.gd). Without this call nothing changes.
func no_ssr(c: Compositor) -> void: _no_ssr = CarNoSSR.add_to(c, _mats)

func _fetch(lod: int, first: int) -> void:
	var src: Node3D = _tree if lod == first else (load(DIR + "car_L%d.glb" % lod) as PackedScene).instantiate()
	for m: MeshInstance3D in src.find_children("*_Mesh", "MeshInstance3D", true, false):
		var put := m
		if lod == first: m.name = "%s_L%d" % [m.name, lod]
		else:
			put = MeshInstance3D.new(); put.mesh = m.mesh; put.transform = m.transform; put.name = "%s_L%d" % [m.name, lod]; _tree.find_child(String(m.get_parent().name), true, false).add_child(put)
		_dress(put, lod, _cache)
	if lod != first: src.free()
	_have.append(lod)

func _dress(m: MeshInstance3D, lod: int, cache: Dictionary) -> void:
	m.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC; m.layers = CAR; m.set_meta("lod", lod)
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if lod < 2 or "Wiper" in String(m.get_parent().name) else GeometryInstance3D.SHADOW_CASTING_SETTING_ON      # a moving blade made every lamp near it draw its whole shadow again
	if lod == 2 and not String(m.get_parent().name) in ["P992_Head", "P992_Hand_L", "P992_Hand_R", "P992_SteeringWheel", "P992_Details_WiperPivot_L", "P992_Details_WiperPivot_R"]:
		var sh := CarShade.make(m.mesh, 0.005)          # shadows of the near levels come from this one: a quarter of the triangles in one draw per part
		if sh: sh.transform = m.transform; sh.name = "Shade_" + m.name; sh.layers = m.layers; m.get_parent().add_child(sh); _shade.append(sh)
	for i in m.mesh.get_surface_count():
		var tag: String = m.mesh.surface_get_material(i).resource_name
		var key := "%d|%s" % [lod, tag]
		if not cache.has(key): cache[key] = _material(tag, lod)
		m.set_surface_override_material(i, cache[key])

func _material(tag: String, lod: int) -> ShaderMaterial:
	var kind := tag.get_slice("|", 0); var atlas := tag.get_slice("|", 1); var s := ShaderMaterial.new(); var base := DIR + "car_L%d_%s_" % [lod, atlas]
	s.shader = load("res://vehicle/shaders/%s.gdshader" % ("glass" if kind == "glass" else "lamp" if kind == "lamp" else "body"))
	if kind == "glass":
		var t := PackedVector4Array(); t.resize(96); var i := 0
		for m: Dictionary in _info.materials: t[i] = _tint(m); i += 1
		s.set_shader_parameter("tints", t); s.set_shader_parameter("tail_id", _number("P992_Lamp_TailCover")); s.render_priority = 1 if atlas == "body" else 0
	else:
		s.set_shader_parameter("t_color", load(base + "color.png")); s.set_shader_parameter("t_orm", load(base + "orm.png"))
		if kind == "lamp":
			var c := PackedFloat32Array(); c.resize(96); var j := 0
			for m: Dictionary in _info.materials: c[j] = float(m.get("transmission", 0.0)); j += 1
			s.set_shader_parameter("clear_", c); _lamp.append(s)
			for id: String in ["line", "line_out"]: s.set_shader_parameter(id + "_id", _number({"line": "P992_Lamp_Line", "line_out": "P992_Lamp_LineOut"}[id]))
		else:
			for id: String in ["mirror", "latch", "script", "side", "lip", "black"]: s.set_shader_parameter(id + "_id", _number({"black": "P992_Lamp_GlossBlack", "lip": "P992_ExhaustLip", "mirror": "MirrorGlass", "latch": "P992_LatchRed", "script": "P992_Lamp_Script", "side": "P992_Lamp_LineSide"}[id]))
			s.set_shader_parameter("turning", atlas != "body"); if _info.has("paint"): s.set_shader_parameter("paint_color", Vector3(_info.paint[0], _info.paint[1], _info.paint[2]))
			s.set_shader_parameter("kind", KINDS.get(kind, 0)); var n := base + "normal.png"
			if ResourceLoader.exists(n): s.set_shader_parameter("t_normal", load(n)); s.set_shader_parameter("has_normal", true)
			if kind == "tyre": _tyres.append(s)
			if kind == "rotor": _discs.append(s)
	if not _no_ssr.is_empty(): s.set_shader_parameter("t_pass", _no_ssr[0].texture); s.set_shader_parameter("two_pass", true)
	_mats.append(s); return s

func _number(n: String) -> int:
	for i in _info.materials.size(): if String(_info.materials[i].name) == n: return i
	return -1

func _tint(m: Dictionary) -> Vector4:
	match String(m.name):
		"GlassTint": return Vector4(0.36, 0.38, 0.39, 0.02)          # both faces of a pane at once
		"GlassLamp": return Vector4(0.90, 0.92, 0.93, 0.02)
		"P992_Lamp_TailCover": return Vector4(0.80, 0.21, 0.17, 0.02)          # the rear lamps lie in a dark red lens
	if float(m.get("transmission", 0.0)) > 0.3: return Vector4(0.80, 0.82, 0.84, 0.02)
	var v: Array = m.view if m.view else [0.9, 0.9, 0.9]
	return Vector4(v[0], v[1], v[2], 0.02)

func set_lod(lod: int) -> void:
	force_lod = lod; if lod == 0 and _tree and not 0 in _have: _fetch(0, -1); _seen.clear()
	for m: MeshInstance3D in find_children("*_Mesh*", "MeshInstance3D", true, false):
		var l: int = m.get_meta("lod", 0); m.visible = lod < 0 or l == lod
		if String(m.name).begins_with("Shade_"): continue
		m.visibility_range_begin = 0.0 if lod >= 0 or l <= 1 else REACH[l - 1]; m.visibility_range_end = 0.0 if lod >= 0 else REACH[l]

	for s in _shade: s.visible = lod < 2; s.visibility_range_end = REACH[1] if lod < 0 else 0.0

## Level 1 is made for the chase camera and has no nose: what that camera never sees is left out (export/chase.py). Any other camera near the car gets level 2, which is whole.
var _whole := false
func _look_from() -> void:
	if force_lod >= 0 or not is_inside_tree(): return
	var c := get_viewport().get_camera_3d(); if c == null: return
	var p := to_local(c.global_position) if c.is_inside_tree() else Vector3(0, 1.75, 6.6); var on := p.z < (4.3 if _whole else 3.9) or absf(p.x) > p.z * (0.60 if _whole else 0.68) or p.y > 4.5
	if on == _whole: return
	_whole = on
	for m: MeshInstance3D in find_children("*_Mesh*", "MeshInstance3D", true, false):
		if String(m.name).begins_with("Shade_"): continue
		if m.get_meta("lod", 0) < 2: m.visible = not on
		elif m.get_meta("lod", 0) == 2: m.visibility_range_begin = 0.0 if on else REACH[1]
	for q in _shade: q.visible = not on

func _lights() -> void:
	var b: SpotLight3D = Headlamps.spot(CAR, physical); b.position.z = -(3.02 - WB / 2); body.add_child(b); b.position -= (_rest["body"] as Transform3D).origin; _beams.append(b)
	_patch = Headlamps.patch(3.02 - WB / 2, CAR); add_child(_patch)
	for d: Array in [["tail", Vector3(0, 0.74, 2.42), Color(1, 0.03, 0.02), 2.6], ["indicator_l", Vector3(-0.80, 0.70, 2.05), Color(1, 0.42, 0.03), 3.0], ["indicator_r", Vector3(0.80, 0.70, 2.05), Color(1, 0.42, 0.03), 3.0], ["plate", Vector3(0, 0.52, 2.30), Color(1, 0.89, 0.76), 0.5]]:
		var o := OmniLight3D.new(); o.position = d[1] - (_rest["body"] as Transform3D).origin; o.light_color = d[2]; o.omni_range = d[3]; o.omni_attenuation = 1.6; o.light_specular = 0.0 if d[0] in ["tail", "plate"] else 0.3;       # a lamp strip and a plate lamp mirrored as one dot give themselves away
		if d[0] == "tail": o.light_cull_mask = 0xFFFFFFFF & ~CAR           # the bar lies flush and shines backwards: it reddens the road, not its own panels
		body.add_child(o); _small[d[0]] = o

func _shadow() -> void:
	var d := Decal.new(); d.texture_albedo = load(DIR + "ground.png"); d.size = Vector3(3.4, 0.5, 6.4); d.position = Vector3(0, 0.0, 0); d.cull_mask = 0xFFFFFFFF & ~CAR; d.upper_fade = 0.01; d.lower_fade = 0.01; d.albedo_mix = 0.92; d.name = "GroundShade"; add_child(d)

func _make_probe() -> void:
	_probe = ReflectionProbe.new(); _probe.size = Vector3(120, 60, 120); _probe.origin_offset = Vector3(0, 1.0, 0); _probe.position = Vector3(0, 0.0, 0); _probe.cull_mask = 0xFFFFFFFF & ~CAR; _probe.reflection_mask = CAR
	_probe.max_distance = 300.0; _probe.enable_shadows = false; _probe.blend_distance = 1.0; _probe.update_mode = ReflectionProbe.UPDATE_ONCE; _probe.ambient_mode = ReflectionProbe.AMBIENT_ENVIRONMENT
	add_child(_probe)          # its ambient light: the road, not the lower half of the sky, lights the car from below

func _make_spray() -> void:
	for w: String in ["FL", "FR", "RL", "RR"]:
		var p := GPUParticles3D.new(); p.amount = 90 if w[0] == "R" else 45; p.lifetime = 0.9; p.fixed_fps = 0; p.local_coords = false; p.emitting = false; p.visibility_aabb = AABB(Vector3(-4, -1, -4), Vector3(8, 5, 16)); p.layers = CAR
		var m := ParticleProcessMaterial.new(); m.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX; m.emission_box_extents = Vector3(0.13, 0.03, 0.05); m.direction = Vector3(0, 0.45, 1); m.spread = 14.0; m.gravity = Vector3(0, -3.5, 0); m.damping_min = 1.0; m.damping_max = 3.0
		m.scale_min = 0.5; m.scale_max = 1.3; var c := CurveTexture.new(); var k := Curve.new(); k.add_point(Vector2(0, 0.2)); k.add_point(Vector2(1, 1)); c.curve = k; m.scale_curve = c
		var a := GradientTexture1D.new(); var g := Gradient.new(); g.set_color(0, Color(1, 1, 1, 0.0)); g.add_point(0.12, Color(1, 1, 1, 0.55)); g.set_color(g.get_point_count() - 1, Color(1, 1, 1, 0)); a.gradient = g; m.color_ramp = a; p.process_material = m
		var q := QuadMesh.new(); q.size = Vector2(0.55, 0.55); var s := ShaderMaterial.new(); s.shader = load("res://vehicle/shaders/spray.gdshader"); q.material = s; p.draw_pass_1 = q
		p.position = Vector3((-1.0 if w[1] == "L" else 1.0) * 0.79, 0.06, (-WB / 2 if w[0] == "F" else WB / 2) + 0.28); add_child(p); _spray.append(p)

## One spring: x value, y speed. Critically damped enough to settle in one swing, like a stiff car.
static func _pull(s: Vector2, goal: float, hz: float, damp: float, dt: float) -> Vector2:
	var w := TAU * hz; var n := maxi(1, ceili(dt / 0.008)); var h := dt / n
	for i in n: s.y += (w * w * (goal - s.x) - 2.0 * damp * w * s.y) * h; s.x += s.y * h
	return s

## state: speed m/s, accel m/s2, steer rad (+ left), brake 0..1, lamps (dictionary of channels, or absent), night, wetness; optional dirt, snow, yaw_rate, wing,
## wipers 0..1, indicator -1 left / +1 right / 2 both, travel {FL,FR,RL,RR} road height under each wheel in metres (+ up).
func drive(s: Dictionary, delta: float) -> void:
	_look_from(); _clock += delta; _speed = float(s.get("speed", 0.0)); var steer := float(s.get("steer", 0.0)); var brake := float(s.get("brake", 0.0)); var acc := float(s.get("accel", 0.0))
	var curve := tan(steer) / WB; var lat := clampf(_speed * _speed * curve, -14.0, 14.0)      # + to the left
	# The road under each corner, a few millimetres: the rear wheels meet the same wave as the front ones 2.46 m later. The tyres swallow it, the body on its springs follows.
	_metres = fposmod(_metres + _speed * delta, 100000.0); var deep := 0.011 * smoothstep(0.5, 9.0, _speed) * float(s.get("rough", 1.0)); var fl := _noise.get_noise_2d(_metres + WB, -4.0) * deep; var fr := _noise.get_noise_2d(_metres + WB, 4.0) * deep; var rl := _noise.get_noise_2d(_metres, -4.0) * deep; var rr := _noise.get_noise_2d(_metres, 4.0) * deep
	# Bodywork: 1.5 degrees per g of roll, 1 of pitch, stiff springs.
	_spring.roll = _pull(_spring.roll, -lat / 9.81 * deg_to_rad(1.5) + (fr + rr - fl - rl) / 3.2, 2.1, 0.75, delta); _spring.pitch = _pull(_spring.pitch, acc / 9.81 * deg_to_rad(1.0) + (fl + fr - rl - rr) / (2.0 * WB), 2.0, 0.75, delta)
	var road: Dictionary = s.get("travel", {}); var mean := (fl + fr + rl + rr) * 0.25
	for w: String in _angle: mean += float(road.get(w, 0.0)) * 0.25
	_spring.heave = _pull(_spring.heave, mean + clampf(-(_speed / 83.0) * (_speed / 83.0) * 0.012, -0.015, 0.0), 2.2, 0.6, delta)
	var turn := Transform3D(Basis.from_euler(Vector3(_spring.pitch.x, 0, _spring.roll.x)), Vector3.ZERO); var pivot := Vector3(0, 0.30, 0); var rest: Transform3D = _rest["body"]
	var moved := Transform3D(Basis(), pivot + Vector3(0, _spring.heave.x, 0)) * turn * Transform3D(Basis(), -pivot) * rest; var shake: Vector3 = s.get("shake", Vector3.ZERO); if shake != Vector3.ZERO: moved = Transform3D(Basis(Vector3.BACK, shake.x / 0.6), shake) * moved      # the engine at idle; the wheels stay on the road
	body.transform = moved; var back := moved.affine_inverse() * rest
	for w: String in _angle:
		var front := w[0] == "F"; var side := -1.0 if w[1] == "L" else 1.0; var up := float(road.get(w, 0.0)); var hub: Node3D = hubs[w]; var half := 0.806 if front else 0.782
		# Ackermann: each front wheel aims at the common centre on the rear axle's line; every wheel rolls on its own circle.
		var a := atan(WB * curve / (1.0 + side * half * curve)) if front else 0.0
		var path := _speed * (1.0 + side * half * curve) * (1.0 / cos(a) if front else 1.0)
		_angle[w] = fposmod(_angle[w] + path * delta / RADIUS[w[0]], TAU)
		var home: Transform3D = _rest[w]; hub.transform = back * Transform3D(Basis(Vector3.UP, a) * home.basis, home.origin + Vector3(0, up, 0)); (spins[w] as Node3D).rotation = Vector3(-_angle[w], 0, 0); _travel[w] = up
	# The driver looks into the bend a little before the car turns, and his helmet leans against it.
	_look = _look.lerp(Vector2(clampf(steer * 1.7, -0.38, 0.38), clampf(lat * 0.006, -0.05, 0.05)), 1.0 - exp(-delta * 3.5)); if hubs.has("P992_Head"): (hubs.P992_Head as Node3D).transform = (_rest.P992_Head as Transform3D) * Transform3D(Basis.from_euler(Vector3(0.0, _look.x, _look.y)), Vector3.ZERO)
	_pose("P992_SteeringWheel", Vector3.UP, steer * 13.0); _pose("P992_WingHinge", Vector3.RIGHT, (float(s.wing) if s.has("wing") else habits.blade(_speed, acc, brake, lat, delta)) * 0.30); _crackle(habits.crackle(_speed, acc, delta))
	wet = float(s.get("wetness", wet)); rain = float(s.get("rain", 0.0)); dirt = float(s.dirt) if s.has("dirt") else habits.soil(_speed, wet, rain, delta); snow = float(s.get("snow", snow)); _wipers(float(s.get("wipers", 0.0)), delta)
	var night := float(s.get("night", 0.0)); var given: Variant = s.get("lamps"); var blink := 1.0 if fposmod(_clock * 1.5, 1.0) < 0.5 else 0.0; var ind := int(s.get("indicator", 0)); if s.has("indicator_lit"): blink = 1.0 if s.indicator_lit else 0.0
	channels.running = 1.0 if not given is Dictionary else float(given.get("running", 1.0)); channels.head = maxf(clampf(night * 2.0, 0.0, 1.0), 1.0 if bool(s.get("lights", false)) else 0.0); channels.plate = channels.head
	channels.brake = 1.0 if brake > 0.05 else 0.0; channels.indicator_l = blink if ind == -1 or ind == 2 else 0.0; channels.indicator_r = blink if ind == 1 or ind == 2 else 0.0
	if given is Dictionary: channels.merge(given, true)
	channels.high_stop = channels.brake
	_heat = clampf(_heat + (brake * _speed * 0.0009 - _heat * (0.05 + _speed * 0.002)) * delta, 0.0, 1.0)
	_push(night); _emit(s); _vapour(float(s.get("temperature", 22.0)))
	if _probe:
		_probe_at -= delta
		if _probe_at <= 0.0: _probe_at = 0.5 if _speed > 1.0 else 2.0; _probe.position.y = 0.0 if _probe.position.y != 0.0 else 0.001        # moving it asks for a new picture

func _crackle(pop: float) -> void:
	var on := pop > 0.02; if not on and not _flash[0].visible: return
	for n: Node3D in _flash: n.visible = on
	if on: _shine(_flash[0], 0.5, 260.0, pop); for i in [1, 2]: (_flash[i] as MeshInstance3D).set_instance_shader_parameter("level", pop * (900.0 if physical else 2.0) * lamp_gain); _flash[i].scale = Vector3.ONE * (0.6 + 0.55 * pop)

func _flames() -> void:
	var o := OmniLight3D.new(); o.position = Vector3(0, 0.27, 2.36) - (_rest["body"] as Transform3D).origin; o.omni_range = 1.8; o.light_color = Color(1.0, 0.55, 0.22); o.light_specular = 0.2; o.visible = false; body.add_child(o); _flash.append(o)
	var q := QuadMesh.new(); q.size = Vector2(0.17, 0.17); var m := ShaderMaterial.new(); m.shader = load("res://vehicle/shaders/pop.gdshader"); q.material = m
	for x: float in [-0.0605, 0.0605]: var f := MeshInstance3D.new(); f.mesh = q; f.position = Vector3(x, 0.277, 2.285) - (_rest["body"] as Transform3D).origin; f.layers = CAR; f.visible = false; f.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; body.add_child(f); _flash.append(f)

func _pose(n: String, axis: Vector3, a: float) -> void:
	if hubs.has(n): (hubs[n] as Node3D).transform = (_rest[n] as Transform3D) * Transform3D(Basis(axis, a), Vector3.ZERO)

func _wipers(on: float, delta: float) -> void:
	if on > 0.01: _wiping = true
	if _wiping:
		_wipe += delta * (0.75 + 0.5 * on)
		if _wipe >= 1.0: _wipe = 0.0; _wiping = on > 0.01
	var a := (0.5 - 0.5 * cos(_wipe * TAU)) * 1.65
	_pose("P992_Details_WiperPivot_L", Vector3.UP, a); _pose("P992_Details_WiperPivot_R", Vector3.UP, a)

## True when a value differs from the one last sent to the graphics card (materials are written only then).
var _seen := {}
func _new(k: String, v: Variant) -> bool:
	if _seen.has(k) and _seen[k] == v: return false
	_seen[k] = v.duplicate() if v is PackedVector4Array else v; return true

## A red lamp as the film keeps it: past about 0.8 of a white card the picture's curve turns pure red into pink, so the picture value rises softly towards `most` instead of clipping.
## `least`: what a lamp that is lit always shows, also against the sun. Takes and gives units of lamp power (NITS).
var _cd := 1.0
func _red(power: float, on: float, least: float, most: float) -> float:
	return maxf(most * (1.0 - exp(-power * _cd / most)), least * on) / _cd

func _push(night := 0.0) -> void:
	if _glow.is_empty(): _glow.resize(96)
	var unit := NITS if physical else 1.0; _cd = pow(2.0, snappedf(log(eye if eye > 0.0 else 1.0 / NITS) / log(2.0), 0.02)) * lamp_gain * NITS          # steps of 1.4 %: no new numbers for the shader in every picture
	var i := 0; var dim := lerpf(1.0, 0.05, clampf(night * 1.6, 0.0, 1.0)); var run := float(channels.running); var stop := float(channels.brake)          # tail and running lamps are far weaker at night than the brake lamps
	for m: Dictionary in _info.materials:
		if m.glow:
			var lv := float(channels.get(m.channel, 0.0)) * float(m.power) * (dim if m.channel == "running" else lerpf(1.0, 0.6, night))
			match String(m.name).trim_prefix("P992_Lamp_"):
				"Line": lv = _red(lv, run, 0.42, lerpf(0.62, 0.80, night) + 0.75 * stop)
				"LineOut": lv = _red(lv, run, 0.42, lerpf(0.70, 0.90, night) + 0.85 * stop)
				"LineGlow": lv = _red(lv, run, 0.05, 0.16 + 0.3 * stop)
				"LineBrake": lv = maxf(_red(lv, stop, 1.2, 2.6), _red(1.0, run, 0.03, 0.05))
				"Brake": lv = maxf(_red(lv, stop, 0.9, 1.9), _red(dim, run, 0.04, 0.13))          # the blocks of the outer lamps: a dark ember while driving, bright when braking
				"HighStop": lv = _red(lv, stop, 1.2, 2.8)
				"Fog": lv = _red(lv, 1.0 if lv > 0.0 else 0.0, 0.4, 1.2)
			_glow[i] = Vector4(m.glow[0], m.glow[1], m.glow[2], lv)
		i += 1
	if _new("glow", _glow): for l in _lamp: l.set_shader_parameter("glow", _glow)
	var bar := _red(0.95 * dim * run, run, 0.42, lerpf(0.62, 0.80, night) + 0.75 * stop); var web := snappedf(0.55 * bar * lamp_gain * unit, 0.001)
	if _new("side_glow", web): for s in _mats: s.set_shader_parameter("side_glow", web)
	var shed := snappedf((bar * lerpf(1.0, 2.0, night) + _red(3.0 * stop, stop, 1.2, 2.6)) * lamp_gain * unit * 0.0076, 0.0001)      # bar 12 mm high: 2 / pi x height x its brightness
	if _new("tail_glow", shed): for s in _mats: s.set_shader_parameter("tail_glow", shed)
	if _new("gain", lamp_gain): for l in _lamp: l.set_shader_parameter("gain", lamp_gain * (NITS if physical else 1.0))
	var up := global_basis if is_inside_tree() else Basis()
	var now := {"silver": silver, "car_wet": wet, "car_rain": rain, "car_dirt": dirt, "car_snow": snow}
	for k: String in now: if _new(k, now[k]): for s in _mats: s.set_shader_parameter(k, now[k])
	if wet + dirt + snow > 0.0 and _new("body_up", up): for s in _mats: s.set_shader_parameter("body_up", up)
	var low := snappedf(global_position.y, 0.0005) if is_inside_tree() else 0.0
	if _new("contact_y", low): for t in _tyres: t.set_shader_parameter("contact_y", low)
	if _new("disc_heat", snappedf(_heat, 0.002)): for d in _discs: d.set_shader_parameter("disc_heat", _heat); d.set_shader_parameter("nits", 300.0 if physical else 1.0)
	for b in _beams: _shine(b, 23.0, Headlamps.PEAK * PI, channels.head); b.visible = channels.head > 0.01
	_patch.visible = channels.head > 0.01 and physical; _patch.emission_energy = Headlamps.patch_energy(channels.head * lamp_gain, wet)
	_shine(_small.tail, 0.12, 330.0, 0.14 * channels.running * night + channels.brake); _shine(_small.indicator_l, 0.10, 900.0, channels.indicator_l); _shine(_small.indicator_r, 0.10, 900.0, channels.indicator_r); _shine(_small.plate, 0.03, 25.0, channels.plate)
	for o: OmniLight3D in _small.values(): o.visible = float(o.get_meta("level", 0.0)) > 0.001

## A lamp in picture units, or in real lumens (headlamps.gd: candela at its brightest point times PI, as the engine wants it) when the project is physical.
func _shine(l: Light3D, energy: float, lumens: float, level: float) -> void:
	l.set_meta("level", level)
	if physical: l.light_intensity_lumens = lumens; l.light_energy = level * lamp_gain
	else: l.light_energy = energy * level * lamp_gain

## White breath at the two pipes on a cool morning: from 12 degrees down, thick at a red lamp, torn apart from walking pace on. Made only when it is that cold.
func _vapour(celsius: float) -> void:
	var much := breath(celsius, _speed) if emitters else 0.0
	if _breath == null:
		if much < 0.03: return
		var p := GPUParticles3D.new(); p.name = "Breath"; p.amount = 26; p.lifetime = 1.5; p.local_coords = false; p.layers = CAR; p.visibility_aabb = AABB(Vector3(-2, -1, -1), Vector3(4, 3, 7)); p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var m := ParticleProcessMaterial.new(); m.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX; m.emission_box_extents = Vector3(0.08, 0.02, 0.01); m.direction = Vector3(0, 0.12, 1); m.spread = 9.0; m.initial_velocity_min = 0.7; m.initial_velocity_max = 1.3; m.gravity = Vector3(0, 0.35, 0); m.damping_min = 0.5; m.damping_max = 1.0; m.scale_min = 0.7; m.scale_max = 1.2
		var c := CurveTexture.new(); var k := Curve.new(); k.add_point(Vector2(0, 0.22)); k.add_point(Vector2(1, 1)); c.curve = k; m.scale_curve = c
		var a := GradientTexture1D.new(); var g := Gradient.new(); g.set_color(0, Color(1, 1, 1, 0.0)); g.add_point(0.1, Color(1, 1, 1, 0.8)); g.add_point(0.45, Color(1, 1, 1, 0.35)); g.set_color(g.get_point_count() - 1, Color(1, 1, 1, 0)); a.gradient = g; m.color_ramp = a; p.process_material = m
		var q := QuadMesh.new(); q.size = Vector2(0.62, 0.62); var s := ShaderMaterial.new(); s.shader = load("res://vehicle/shaders/spray.gdshader"); s.set_shader_parameter("tint", Color(0.92, 0.94, 0.96)); q.material = s; p.draw_pass_1 = q
		p.position = Vector3(0, 0.277, 2.30); add_child(p); _breath = p
	_breath.emitting = much > 0.03; _breath.visible = much > 0.01
	if much > 0.03: ((_breath.draw_pass_1 as QuadMesh).material as ShaderMaterial).set_shader_parameter("thick", snappedf(0.34 * much, 0.01)); (_breath.process_material as ParticleProcessMaterial).initial_velocity_max = 1.3 + _speed * 0.2
static func breath(celsius: float, speed: float) -> float: return smoothstep(12.0, 5.0, celsius) * (1.0 - 0.9 * smoothstep(2.0, 13.0, speed))

func _emit(s: Dictionary) -> void:
	var fast := smoothstep(6.0, 28.0, _speed); var loose := float(s.get("loose", 0.0)); var kinds := [0.0 if has_meta("spray_elsewhere") else wet * fast, snow * smoothstep(3.0, 15.0, _speed), loose * smoothstep(3.0, 15.0, _speed)]; var n := kinds.find(kinds.max()); var v: float = kinds[n]
	for p in _spray:
		p.emitting = v > 0.03; p.amount_ratio = clampf(v, 0.02, 1.0)
		if v > 0.03:
			var m: ParticleProcessMaterial = p.process_material; m.initial_velocity_min = _speed * 0.10; m.initial_velocity_max = _speed * 0.30; m.gravity.y = [-3.5, -1.5, -0.6][n]
			var q: ShaderMaterial = (p.draw_pass_1 as QuadMesh).material; q.set_shader_parameter("tint", [Color(0.78, 0.82, 0.86), Color(0.92, 0.95, 1.0), Color(0.55, 0.47, 0.38)][n]); q.set_shader_parameter("thick", [0.10, 0.22, 0.20][n] * v)
