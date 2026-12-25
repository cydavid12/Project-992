class_name TrafficCar extends Node3D
## One traffic vehicle. drive(state, delta) as for the Porsche; state.id and state.seed choose paint, plate and dirt, so a node can become another car.
## Equal kinds share meshes and materials; everything that differs is an instance uniform, so the renderer draws them together.
## A level is one mesh, wheels and people included: the shader turns the wheels and leaves out whoever is not in the car. Shadows come from one coarse mesh.
const DIR := "res://vehicle/assets/traffic/"
const PAINTS := {"white": Color(0.62, 0.62, 0.60), "pearl": Color(0.55, 0.54, 0.50), "silver": Color(0.36, 0.37, 0.38), "grey": Color(0.085, 0.09, 0.095), "graphite": Color(0.035, 0.037, 0.04), "black": Color(0.008, 0.008, 0.009), "navy": Color(0.01, 0.022, 0.06),
	"blue": Color(0.02, 0.075, 0.22), "red": Color(0.26, 0.012, 0.012), "maroon": Color(0.075, 0.01, 0.014), "green": Color(0.018, 0.05, 0.032), "sand": Color(0.32, 0.26, 0.18), "cream": Color(0.60, 0.52, 0.36), "taxi": Color(0.72, 0.33, 0.012), "orange": Color(0.62, 0.13, 0.01), "teal": Color(0.02, 0.12, 0.13), "lime": Color(0.30, 0.60, 0.03),
	"yellow": Color(0.62, 0.36, 0.008), "purple": Color(0.10, 0.014, 0.17), "sky": Color(0.17, 0.37, 0.42), "mint": Color(0.24, 0.43, 0.33), "coral": Color(0.50, 0.15, 0.13)}
const USUAL := ["white", "white", "white", "pearl", "silver", "silver", "grey", "grey", "grey", "graphite", "graphite", "black", "black", "navy", "blue", "red", "green", "sand", "maroon"]
const FIXED := {"taxi_yellow": ["taxi"], "taxi_suv": ["taxi"], "taxi_white": ["white"], "taxi_cream": ["cream"], "taxi_black": ["graphite", "navy", "black"], "van": ["white", "white", "silver", "grey"], "delivery_van": ["white"], "box_truck": ["white"], "city_bus": ["white", "teal", "red"], "coach": ["white", "silver", "navy"],
	"snowplough": ["orange"],
	"wedge": ["orange", "yellow", "white", "black", "red", "lime", "purple", "graphite"], "hyper": ["graphite", "white", "black", "blue", "orange", "silver"], "gt": ["black", "silver", "graphite", "navy", "white", "maroon", "green"],
	"roadster": ["red", "silver", "white", "black", "blue", "green", "graphite", "sand"], "cruiser": ["sky", "mint", "coral", "cream", "red", "white", "black", "maroon"], "classic": ["red", "green", "navy", "silver", "white"]}
const LOUD := {"wedge": [10, 8200.0, 1.0], "hyper": [12, 8800.0, 1.0], "gt": [8, 6800.0, 0.9], "roadster": [6, 7000.0, 0.7], "cruiser": [8, 4200.0, 0.6], "classic": [6, 7600.0, 1.0]}      # cylinders, highest revs, loudness beside a sports car
@export var kinds: PackedStringArray = ["sedan"]      # more than one: chosen by id
static var _solid: ShaderMaterial
static var _glass: ShaderMaterial
static var _reach := [12.0, 32.0, 85.0, 0.0]
static var plate_style := 0              # 0 American, 1 European, 2 Japanese, 3 Gulf: set once per place
static var beams_near := 45.0           # real head-lamp light only this near to the camera
var _cars := {}
var _now := {}
var _who := -1
var _turn := 0.0
var _moved := false             # it has driven, so somebody sits in it
var _guest := false
var _sent := {}
var _clock := 0.0
var _paint := Color.WHITE
var _beam: SpotLight3D

static func _shared() -> void:
	if _solid: return
	var d: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(DIR + "traffic.json")); var a := PackedVector4Array(); var b := PackedVector4Array(); var c := PackedVector4Array()
	for x: PackedVector4Array in [a, b, c]: x.resize(128)
	a.resize(128); b.resize(128); c.resize(128); var i := 0
	for m: Dictionary in d.materials:
		a[i] = Vector4(m.base[0], m.base[1], m.base[2], m.rough); b[i] = Vector4(m.lit[0], m.lit[1], m.lit[2], m.power); c[i] = Vector4(m.metal, m.coat, m.mode, m.channel); i += 1
	_reach = d.reach; _solid = ShaderMaterial.new(); _glass = ShaderMaterial.new(); if ProjectSettings.get_setting("rendering/lights_and_shadows/use_physical_light_units"): _solid.set_shader_parameter("lamp_gain", 4000.0)       # radiance units to cd/m2, as in car.gd
	_solid.shader = load("res://vehicle/shaders/traffic.gdshader"); _glass.shader = load("res://vehicle/shaders/traffic_glass.gdshader")
	for s: ShaderMaterial in [_solid, _glass]: s.set_shader_parameter("base_rough", a); s.set_shader_parameter("lit_power", b); s.set_shader_parameter("look", c); s.set_shader_parameter("letters", load(DIR + "text.png"))

func _ready() -> void:
	_shared()
	for k in kinds: if not _cars.has(k): _cars[k] = _build(k)      # a kind named twice only comes up more often
	for k: String in _cars: (_cars[k].root as Node3D).visible = false
	_choose(0, 0)

func _build(k: String) -> Dictionary:
	var info: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(DIR + k + ".json")); var src: Node = (load(DIR + k + ".glb") as PackedScene).instantiate(); var root := Node3D.new(); root.name = k; add_child(root)
	var car := {"root": root, "info": info, "parts": [] as Array[MeshInstance3D], "wheels": [], "group": info.group}; var mesh := {}
	for m: MeshInstance3D in src.find_children("*", "MeshInstance3D", true, false): mesh[String(m.name)] = m.mesh
	src.free()
	for l in 4: if mesh.has("body_L%d" % l): _part(mesh["body_L%d" % l], l, root, car)
	if mesh.has("body_L2"):
		var sh := CarShade.make(mesh["body_L2"], 0.012); sh.name = "Shade"; sh.visibility_range_end = _reach[2]; root.add_child(sh); car.shade = sh
	return car

func _part(mesh: Mesh, l: int, up: Node3D, car: Dictionary) -> MeshInstance3D:
	var m := MeshInstance3D.new(); m.mesh = mesh; m.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC; m.name = "L%d" % l; up.add_child(m)
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if l == 3 else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for i in mesh.get_surface_count(): m.set_surface_override_material(i, _glass if mesh.surface_get_material(i).resource_name.begins_with("glass") else _solid)
	m.visibility_range_begin = 0.0 if l == 0 else _reach[l - 1]; m.visibility_range_end = _reach[l]       # no margins: a car that appears inside one would show no level at all
	m.set_meta("lod", l); car.parts.append(m); return m

func set_lod(l: int) -> void:
	for c: Dictionary in _cars.values():
		for m: MeshInstance3D in c.parts: m.visible = m.get_meta("lod") == l; m.visibility_range_begin = 0.0; m.visibility_range_end = 0.0

func _choose(id: int, sd: int) -> void:
	_who = id; _moved = false; _pace = 0.0; _push = 0.0; _sent.clear(); var r := RandomNumberGenerator.new(); r.seed = hash([id, sd, 992]); var k := kinds[r.randi() % kinds.size()]
	if not _now.is_empty(): (_now.root as Node3D).visible = false
	_now = _cars[k]; (_now.root as Node3D).visible = true
	var list: Array = FIXED.get(k, USUAL); var n: String = list[r.randi() % list.size()]; _paint = PAINTS[n]
	var metal := 0.0 if _paint.r > 0.5 and _paint.b > 0.4 or n == "taxi" or k == "cruiser" or r.randf() < 0.3 else 0.45; var second: Color = PAINTS[["navy", "teal", "maroon", "green", "orange"][r.randi() % 5]]; if k == "snowplough": second = Color(0.55, 0.12, 0.01)
	_put("roll", Vector4.ZERO); _put("paint", Vector4(_paint.r, _paint.g, _paint.b, metal)); _put("accent", Vector4(second.r, second.g, second.b, float(plate_style))); _guest = r.randf() < 0.35; _look = r.randf(); _film = lerpf(0.02, 0.16, r.randf() * r.randf())

var _look := 0.5
var _film := 0.05
func _put(n: String, v: Vector4) -> void:          # sent only when it differs from what the renderer has
	if _sent.get(n) == v: return
	_sent[n] = v; for m: MeshInstance3D in _now.parts: m.set_instance_shader_parameter(n, v)

## A car is empty until it moves, or until its state speaks of a brake, as every car of the director does. `occupied` (bool) decides otherwise.
func drive(s: Dictionary, delta: float) -> void:
	var id := int(s.get("id", 0))
	if id != _who: _choose(id, int(s.get("seed", 0)))
	_clock += delta; var v := float(s.get("speed", 0.0)); if delta > 0.0: _push = lerpf(_push, clampf((absf(v) - _pace) / delta / 4.0 + 0.004 * absf(v), 0.0, 1.0), minf(delta * 3.0, 1.0)); _pace = absf(v)
	_turn = fposmod(_turn + v * delta, 6283.0); _moved = _moved or absf(v) > 0.3 or s.has("brake"); var full := bool(s.get("occupied", _moved)); var info: Dictionary = _now.info
	_put("roll", Vector4(snappedf(fposmod(_turn / info.RF, TAU), 0.004), snappedf(fposmod(_turn / info.RR, TAU), 0.004), snappedf(float(s.get("steer", 0.0)), 0.004), (2.0 if _guest else 1.0) if full else 0.0))
	var lit := snappedf(maxf(clampf(float(s.get("night", 0.0)) * 2.0, 0.0, 1.0), 1.0 if bool(s.get("lights", false)) else 0.0), 0.01); var ind := int(s.get("indicator", 0)); var blink := 1.0 if fposmod(_clock * 1.5 + _look, 1.0) < 0.5 else 0.0
	var brake := 1.0 if float(s.get("brake", 0.0)) > 0.05 else 0.0
	_put("lamps_a", Vector4(lit, 1.0 - 0.6 * lit, lit, brake)); _put("lamps_b", Vector4(blink if ind == -1 or ind == 2 else 0.0, blink if ind == 1 or ind == 2 else 0.0, 1.0 if v < -0.1 else 0.0, lit)); _put("state", Vector4(snappedf(float(s.get("dirt", _film)), 0.005), snappedf(float(s.get("wetness", 0.0)), 0.01), _look, blink if _now.root.name == "snowplough" else 0.0))
	_light(lit)

## What this car's engine does, for whoever plays it (Runtime/venue): empty for ordinary cars, whose tyres are louder. No sound is made here.
## {"cylinders", "rpm", "load" 0..1, "gain"}: six gears by road speed; standing with people inside it idles, parked it is silent.
func engine() -> Dictionary:
	var k: Array = LOUD.get(_now.root.name if not _now.is_empty() else "", [])
	if k.is_empty() or _sent.get("roll", Vector4.ZERO).w < 0.5: return {}
	var idle := 750.0 if k[1] < 5000.0 else 1000.0; var gear := 0; const TOP := [15.0, 24.0, 34.0, 45.0, 58.0, 90.0]
	while gear < 5 and _pace > TOP[gear] * (0.45 + 0.35 * _push): gear += 1
	return {"cylinders": k[0], "rpm": clampf(k[1] * _pace / TOP[gear], idle, k[1]), "load": _push, "gain": k[2]}
var _pace := 0.0               # m/s, eased
var _push := 0.0               # how hard it pulls, 0..1

func _light(lit: float) -> void:
	var cam := get_viewport().get_camera_3d() if is_inside_tree() else null; var near := lit > 0.1 and cam != null and cam.global_position.distance_to(global_position) < beams_near
	if near and _beam == null:
		_beam = SpotLight3D.new(); _beam.spot_range = 38.0; _beam.spot_angle = 38.0; _beam.spot_attenuation = 1.3; _beam.light_color = Color(1.0, 0.95, 0.87); _beam.rotation.x = deg_to_rad(-6.0); _beam.light_energy = 6.0; if ProjectSettings.get_setting("rendering/lights_and_shadows/use_physical_light_units"): _beam.light_energy = 1.0; _beam.light_intensity_lumens = 25000.0; _beam.spot_attenuation = 2.0
		_beam.light_specular = 0.4; add_child(_beam)
	if _beam:
		_beam.visible = near; var h: Array = _now.info.heads; _beam.position = Vector3(0, h[1], h[2] - 0.05)
