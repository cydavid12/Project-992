class_name TrafficCar extends Node3D
## One traffic vehicle. drive(state, delta) as for the Porsche; state.id and state.seed choose paint, plate and dirt, so a node can become another car.
## Equal kinds share meshes and materials; everything that differs is an instance uniform, so the renderer draws them together.
## A level is one mesh, wheels and people included: the shader turns the wheels and leaves out whoever is not in the car. Shadows come from one coarse mesh.
const DIR := "res://vehicle/assets/traffic/"
const PAINTS := {"white": Color(0.62, 0.62, 0.60), "pearl": Color(0.55, 0.54, 0.50), "silver": Color(0.36, 0.37, 0.38), "grey": Color(0.085, 0.09, 0.095), "graphite": Color(0.035, 0.037, 0.04), "black": Color(0.008, 0.008, 0.009), "navy": Color(0.01, 0.022, 0.06),
	"blue": Color(0.02, 0.075, 0.22), "red": Color(0.26, 0.012, 0.012), "maroon": Color(0.075, 0.01, 0.014), "green": Color(0.018, 0.05, 0.032), "sand": Color(0.32, 0.26, 0.18), "cream": Color(0.60, 0.52, 0.36), "taxi": Color(0.72, 0.33, 0.012), "orange": Color(0.62, 0.13, 0.01), "teal": Color(0.02, 0.12, 0.13), "lime": Color(0.30, 0.60, 0.03)}
const USUAL := ["white", "white", "white", "pearl", "silver", "silver", "grey", "grey", "grey", "graphite", "graphite", "black", "black", "navy", "blue", "red", "green", "sand", "maroon"]
const FIXED := {"taxi_yellow": ["taxi"], "taxi_suv": ["taxi"], "taxi_white": ["white"], "taxi_cream": ["cream"], "taxi_black": ["graphite", "navy", "black"], "van": ["white", "white", "silver", "grey"], "delivery_van": ["white"], "box_truck": ["white"], "city_bus": ["white", "teal", "red"], "coach": ["white", "silver", "navy"],
	"snowplough": ["orange"], "exotic": ["orange", "lime", "white", "red", "navy", "silver", "graphite", "sand", "blue"]}
@export var kinds: PackedStringArray = ["sedan"]      # more than one: chosen by id
static var _solid: ShaderMaterial
static var _glass: ShaderMaterial
static var _reach := [12.0, 32.0, 85.0, 0.0]
static var plate_style := 0              # 0 American, 1 European, 2 Japanese, 3 Gulf: set once per place
const Headlamps := preload("headlamps.gd")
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
	for k in kinds: _cars[k] = _build(k); (_cars[k].root as Node3D).visible = false
	_choose(0, 0)

## Kept for good, for every kind that has been shown or asked for: the file read, the description parsed, the shadow caster made. Making a caster reads the mesh back from the
## graphics chip (surface_get_arrays), which stops the picture until everything in flight is drawn: so main.gd asks for all kinds behind the first picture.
static var _made := {}
static func prepare(k: String) -> Dictionary:
	if _made.has(k) or not ResourceLoader.exists(DIR + k + ".glb"): return _made.get(k, {})
	var info: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(DIR + k + ".json")); var src: Node = (load(DIR + k + ".glb") as PackedScene).instantiate(); var mesh := {}
	for m: MeshInstance3D in src.find_children("*", "MeshInstance3D", true, false): mesh[String(m.name)] = m.mesh
	src.free(); _made[k] = {"info": info, "mesh": mesh}
	if mesh.has("body_L2"): CarShade.hull(mesh["body_L2"], 0.012)
	return _made[k]

func _build(k: String) -> Dictionary:
	var made := prepare(k); var info: Dictionary = made.info; var mesh: Dictionary = made.mesh; var root := Node3D.new(); root.name = k; add_child(root)
	var car := {"root": root, "info": info, "parts": [] as Array[MeshInstance3D], "wheels": [], "group": info.group}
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
	_who = id; _moved = false; _sent.clear(); var r := RandomNumberGenerator.new(); r.seed = hash([id, sd, 992]); var k := kinds[r.randi() % kinds.size()]
	if not _now.is_empty(): (_now.root as Node3D).visible = false
	_now = _cars[k]; (_now.root as Node3D).visible = true
	var list: Array = FIXED.exotic if _now.group == "super" else FIXED.get(k, USUAL); var n: String = list[r.randi() % list.size()]; _paint = PAINTS[n]
	var metal := 0.0 if _paint.r > 0.5 and _paint.b > 0.4 or n == "taxi" or r.randf() < 0.3 else 0.45; var second: Color = PAINTS[["navy", "teal", "maroon", "green", "orange"][r.randi() % 5]]; if k == "snowplough": second = Color(0.55, 0.12, 0.01)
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
	_clock += delta; var v := float(s.get("speed", 0.0)); _turn = fposmod(_turn + v * delta, 6283.0); _moved = _moved or absf(v) > 0.3 or s.has("brake"); var full := bool(s.get("occupied", _moved)); var info: Dictionary = _now.info
	_put("roll", Vector4(snappedf(fposmod(_turn / info.RF, TAU), 0.004), snappedf(fposmod(_turn / info.RR, TAU), 0.004), snappedf(float(s.get("steer", 0.0)), 0.004), (2.0 if _guest else 1.0) if full else 0.0))
	var lit := snappedf(maxf(clampf(float(s.get("night", 0.0)) * 2.0, 0.0, 1.0), 1.0 if bool(s.get("lights", false)) else 0.0), 0.01); var ind := int(s.get("indicator", 0)); var blink := 1.0 if fposmod(_clock * 1.5 + _look, 1.0) < 0.5 else 0.0
	var brake := 1.0 if float(s.get("brake", 0.0)) > 0.05 else 0.0
	_put("lamps_a", Vector4(lit, 1.0 - 0.6 * lit, lit, brake)); _put("lamps_b", Vector4(blink if ind == -1 or ind == 2 else 0.0, blink if ind == 1 or ind == 2 else 0.0, 1.0 if v < -0.1 else 0.0, lit)); _put("state", Vector4(snappedf(float(s.get("dirt", _film)), 0.005), snappedf(float(s.get("wetness", 0.0)), 0.01), _look, blink if _now.root.name == "snowplough" else 0.0))
	_light(lit)

func _light(lit: float) -> void:
	var cam := get_viewport().get_camera_3d() if is_inside_tree() else null; var near := lit > 0.1 and cam != null and cam.global_position.distance_to(global_position) < beams_near
	if near and _beam == null:
		_beam = Headlamps.plain(_look, ProjectSettings.get_setting("rendering/lights_and_shadows/use_physical_light_units")); add_child(_beam)
	if _beam:
		_beam.visible = near; var h: Array = _now.info.heads; _beam.position = Vector3(0, h[1], h[2] - 0.05)
