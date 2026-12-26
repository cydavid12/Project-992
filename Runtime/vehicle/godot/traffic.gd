class_name TrafficCar extends Node3D
## One traffic vehicle. drive(state, delta) as for the Porsche; state.id and state.seed choose paint, plate and dirt, so a node can become another car.
## Equal kinds share meshes and materials; everything that differs is an instance uniform, so the renderer draws them together.
## A level is one mesh, wheels and people included: the shader turns the wheels and leaves out whoever is not in the car. Shadows come from one coarse mesh.
const DIR := "res://vehicle/assets/traffic/"
const PAINTS := {"white": Color(0.70, 0.70, 0.685), "pearl": Color(0.60, 0.59, 0.55), "silver": Color(0.36, 0.37, 0.38), "grey": Color(0.085, 0.09, 0.095), "graphite": Color(0.035, 0.037, 0.04), "black": Color(0.008, 0.008, 0.009), "navy": Color(0.01, 0.022, 0.06),
	"blue": Color(0.02, 0.075, 0.22), "red": Color(0.26, 0.012, 0.012), "maroon": Color(0.075, 0.01, 0.014), "green": Color(0.018, 0.05, 0.032), "sand": Color(0.32, 0.26, 0.18), "cream": Color(0.60, 0.52, 0.36), "taxi": Color(0.72, 0.33, 0.012), "orange": Color(0.62, 0.13, 0.01), "teal": Color(0.02, 0.12, 0.13), "lime": Color(0.30, 0.60, 0.03), "steel": Color(0.10, 0.15, 0.20), "chalk": Color(0.27, 0.275, 0.27), "brown": Color(0.055, 0.030, 0.018), "yellow": Color(0.62, 0.40, 0.02),
	"mint": Color(0.27, 0.47, 0.37), "rose": Color(0.56, 0.27, 0.27), "sky": Color(0.20, 0.40, 0.47), "butter": Color(0.62, 0.50, 0.22), "coral": Color(0.52, 0.17, 0.13), "racing": Color(0.008, 0.045, 0.022), "purple": Color(0.10, 0.014, 0.17), "olive": Color(0.055, 0.060, 0.030)}      # pastels of the fifties, and what rare cars wear
## Share of each colour on the road, per hundred: the makers' figures for North America, a little whiter for the sun. Orange, lime and yellow stay rare.
const USUAL := {"white": 25.0, "pearl": 7.0, "black": 19.0, "grey": 13.0, "graphite": 6.0, "chalk": 2.0, "silver": 10.0, "blue": 4.0, "navy": 3.0, "steel": 1.5, "red": 5.0, "maroon": 1.5, "sand": 1.0, "brown": 0.8, "green": 1.0, "orange": 0.5, "yellow": 0.3, "teal": 0.4}
const FIXED := {"taxi_yellow": ["taxi"], "taxi_suv": ["taxi"], "taxi_white": ["white"], "taxi_cream": ["cream"], "taxi_black": ["graphite", "navy", "black"], "van": ["white", "white", "white", "silver", "grey"], "delivery_van": ["white"], "box_truck": ["white"], "city_bus": ["white", "teal", "red"], "coach": ["white", "silver", "navy"],
	"snowplough": ["orange"], "exotic": ["orange", "lime", "white", "red", "navy", "silver", "graphite", "sand", "blue"],
	"wedge": ["orange", "yellow", "white", "black", "red", "lime", "purple", "graphite"], "gt": ["black", "silver", "graphite", "navy", "white", "maroon", "racing"], "tourer": ["white", "pearl", "silver", "navy", "black", "maroon", "cream", "graphite"],
	"cruiser": ["mint", "rose", "sky", "butter", "mint", "rose", "sky", "coral", "cream", "white", "red"], "limo": ["black", "black", "black", "white", "white"], "trail": ["olive", "orange", "white", "sand", "black", "chalk", "red", "yellow", "steel"]}
const OPEN := ["tourer", "cruiser"]       # nobody drives these alone
const LOUD := {"wedge": [10, 8200.0, 1.0], "concept": [8, 8400.0, 1.0], "gt": [8, 6800.0, 0.9], "tourer": [12, 5600.0, 0.3], "cruiser": [8, 4200.0, 0.6], "classic": [6, 7600.0, 1.0], "trail": [8, 5200.0, 0.5]}      # cylinders, highest revs, loudness beside a sports car
const GONE := {"hyper": "wedge", "roadster": "tourer"}      # names that events still ask for, and the car they get
@export var kinds: PackedStringArray = ["sedan"]      # more than one: chosen by id
static var _solid: ShaderMaterial
static var _glass: ShaderMaterial
static var _lib := {}            # kind: numbers, meshes and shadow caster, read once and shared by every car of the kind
static var _layer := {}          # kind: number of its lines in the array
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
	var box := PackedVector4Array(); var mark := PackedVector4Array(); var more_ := PackedVector4Array(); for x: PackedVector4Array in [box, mark, more_]: x.resize(40)
	box.resize(40); mark.resize(40); more_.resize(40)
	for k: String in d.layers: var l: Dictionary = d.layers[k]; var q: Array = l.marks; i = int(l.at); _layer[k] = i; box[i] = Vector4(l.box[0], l.box[1], l.box[2], l.box[3]); mark[i] = Vector4(q[0], q[1], q[2], q[3]); more_[i] = Vector4(q[4], l.flank, 0.0, 0.0)
	for s: ShaderMaterial in [_solid, _glass]:
		s.set_shader_parameter("base_rough", a); s.set_shader_parameter("lit_power", b); s.set_shader_parameter("look", c); s.set_shader_parameter("noise", load(DIR + "noise.png"))
	_solid.set_shader_parameter("letters", load(DIR + "text.png")); _solid.set_shader_parameter("marks", load(DIR + "marks.png")); _solid.set_shader_parameter("lines", load(DIR + "lines.png")); _solid.set_shader_parameter("box", box); _solid.set_shader_parameter("mark_at", mark); _solid.set_shader_parameter("mark_too", more_)

static func _kind(k: String) -> Dictionary:
	k = GONE.get(k, k)
	if _lib.has(k): return _lib[k]
	var info: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(DIR + k + ".json")); var src: Node = (load(DIR + k + ".glb") as PackedScene).instantiate(); var mesh := {}
	for m: MeshInstance3D in src.find_children("*", "MeshInstance3D", true, false): mesh[String(m.name)] = m.mesh
	src.free(); var out := {"info": info, "mesh": mesh, "shade": CarShade.hull(mesh.get("body_L3", mesh.get("body_L2")), 0.03)}; _lib[k] = out
	if info.group == "bike": out.shade_empty = CarShade.hull(mesh.get("body_L3", mesh.get("body_L2")), 0.01, false)          # parked: the rider throws no shadow either
	return out

func _ready() -> void:
	_shared()
	for k in kinds: _kind(k)
	_choose(0, 0)

## Kept for good for every kind that has been shown or asked for (_kind). Making a shadow caster reads the mesh back from the graphics chip, which stops the picture until
## everything in flight is drawn: so main.gd asks for all kinds behind the first picture.
static func prepare(k: String) -> Dictionary:
	return _kind(k) if ResourceLoader.exists(DIR + GONE.get(k, k) + ".glb") else {}

func _build(k: String) -> Dictionary:
	var lib := _kind(k); var info: Dictionary = lib.info; var mesh: Dictionary = lib.mesh; var root := Node3D.new(); root.name = k; add_child(root)
	var car := {"root": root, "info": info, "parts": [] as Array[MeshInstance3D], "wheels": [], "group": info.group}
	for l in 4: if mesh.has("body_L%d" % l): _part(mesh["body_L%d" % l], l, root, car)
	if lib.shade:                 # the shadow comes from the coarsest mesh: at the distances where it is thrown nobody sees a difference, and it is drawn once per shadow map
		var sh := MeshInstance3D.new(); sh.mesh = lib.shade; sh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY; sh.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; sh.name = "Shade"; sh.visibility_range_end = _reach[2]; root.add_child(sh); car.shade = sh; car.shades = [lib.shade, lib.get("shade_empty")]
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
	_who = id; _moved = false; _pace = 0.0; _push = 0.0; _sent.clear(); var r := RandomNumberGenerator.new(); r.seed = hash([id, sd, 992]); var k: String = kinds[r.randi() % kinds.size()]; k = GONE.get(k, k)
	var before := _now
	if not _now.is_empty(): (_now.root as Node3D).visible = false
	if not _cars.has(k):
		_cars[k] = _build(k)
		if has_meta("bodies"):        # the app's shadow plan has already looked at this node: let it look again
			for m: Variant in get_meta("bodies"): if is_instance_valid(m): m.layers = 1
			for q: String in ["bodies", "shades", "in_lamps", "light"]: if has_meta(q): remove_meta(q)
	if before.is_empty() or before.root != _cars[k].root: if has_meta("foot"): remove_meta("foot")
	_now = _cars[k]; (_now.root as Node3D).visible = true
	var list: Array = FIXED.get(k, FIXED.exotic if _now.group == "super" else []); var n: String = _usual(r.randf()) if list.is_empty() else list[r.randi() % list.size()]; _paint = PAINTS[n]
	var metal := 0.0 if _paint.r > 0.5 and _paint.b > 0.4 or n == "taxi" or n == "chalk" or k == "cruiser" or r.randf() < 0.3 else 0.45; var second: Color = PAINTS[["navy", "teal", "maroon", "green", "orange"][r.randi() % 5]]; if k == "snowplough": second = Color(0.55, 0.12, 0.01)
	for q in ["crush_a", "crush_b", "sway"]: _put(q, Vector4.ZERO)
	_put("roll", Vector4.ZERO); _put("paint", Vector4(_paint.r, _paint.g, _paint.b, metal)); _put("accent", Vector4(second.r, second.g, second.b, float(plate_style))); _guest = r.randf() < (0.9 if k in OPEN else 0.35); _look = r.randf(); 
	# Age 0 new .. 1 twenty years: it decides dust, dull plastic, brake dust, chalky paint. Supercars are washed, vans and pickups worked with.
	_age = pow(r.randf(), 1.25); if k == "sedan_old": _age = 0.55 + 0.45 * _age
	elif _now.group == "super" or k == "limo": _age *= 0.15
	_film = lerpf(0.015, 0.10, r.randf() * r.randf()) + (0.16 if k in ["pickup", "van", "delivery_van", "box_truck", "sedan_old"] else 0.09) * _age * r.randf()
	_put("more", Vector4(_layer.get(k, 0) if _layer.has(k) else -1.0, _age, r.randf(), 0.0))

static func _usual(x: float) -> String:
	x *= 101.0; for n: String in USUAL: x -= USUAL[n]; if x <= 0.0: return n
	return "white"

var _look := 0.5
var _film := 0.05
var _age := 0.3
func _put(n: String, v: Vector4) -> void:          # sent only when it differs from what the renderer has
	if _sent.get(n) == v: return
	_sent[n] = v; for m: MeshInstance3D in _now.parts: m.set_instance_shader_parameter(n, v)
	if n in ["crush_a", "crush_b", "sway"] and _now.has("shade") and _now.shade: _now.shade.set_instance_shader_parameter(n, v)       # its shadow is dented too

## Has it somebody in the saddle or at the wheel right now?
func manned() -> bool: return (_sent.get("roll", Vector4.ZERO) as Vector4).w > 0.5
## A car is empty until it moves, or until its state speaks of a brake, as every car of the director does. `occupied` (bool) decides otherwise.
func drive(s: Dictionary, delta: float) -> void:
	var id := int(s.get("id", 0))
	if id != _who: _choose(id, int(s.get("seed", 0)))
	_clock += delta; var v := float(s.get("speed", 0.0)); if delta > 0.0: _push = lerpf(_push, clampf((absf(v) - _pace) / delta / 4.0 + 0.004 * absf(v), 0.0, 1.0), minf(delta * 3.0, 1.0)); _pace = absf(v)
	_turn = fposmod(_turn + v * delta, 6283.0); _moved = _moved or absf(v) > 0.3 or s.has("brake"); var full := bool(s.get("occupied", _moved)); var info: Dictionary = _now.info
	_put("roll", Vector4(snappedf(fposmod(_turn / info.RF, TAU), 0.004), snappedf(fposmod(_turn / info.RR, TAU), 0.004), snappedf(float(s.get("steer", 0.0)), 0.004), (2.0 if _guest else 1.0) if full else 0.0))
	if _now.group == "bike" and _now.has("shades") and _now.shades[1]: var h: Mesh = _now.shades[0 if full else 1]; if _now.shade.mesh != h: _now.shade.mesh = h
	var lit := snappedf(maxf(clampf(float(s.get("night", 0.0)) * 2.0, 0.0, 1.0), 1.0 if bool(s.get("lights", false)) else 0.0) + 1.5 * float(s.get("flash", 0.0)), 0.01); var ind := int(s.get("indicator", 0)); var blink := 1.0 if fposmod(_clock * 1.5 + _look, 1.0) < 0.5 else 0.0
	var brake := 1.0 if float(s.get("brake", 0.0)) > 0.05 else 0.0
	_put("lamps_a", Vector4(lit, maxf(1.0 - 0.6 * lit, 0.0), minf(lit, 1.0), brake)); _put("lamps_b", Vector4(blink if ind == -1 or ind == 2 else 0.0, blink if ind == 1 or ind == 2 else 0.0, 1.0 if v < -0.1 else 0.0, lit)); _put("state", Vector4(snappedf(float(s.get("dirt", _film)), 0.005), snappedf(float(s.get("wetness", 0.0)), 0.01), _look, blink if _now.root.name == "snowplough" else 0.0))
	_light(lit)
	if s.has("dents"):                                    # crash: up to two of (x, z, angle, depth), see crush.gdshaderinc
		var q: Array = s.dents; _put("crush_a", q[0] if q.size() > 0 else Vector4.ZERO); _put("crush_b", q[1] if q.size() > 1 else Vector4.ZERO)
	elif float(s.get("crumple", 0.0)) > 0.01: _put("crush_a", Vector4(0.25, -float(info.get("L", 4.6)) * 0.5, 0.0, 0.5 * float(s.crumple)))
	if s.has("lean"): _put("sway", s.lean)                # pitch, roll, heave

## What the engine of a rare car does, for whoever plays it (Runtime/venue): empty for ordinary cars, whose tyres are louder.
## {"cylinders", "rpm", "load" 0..1, "gain"}: six gears by road speed; with people inside it idles, parked it is silent.
func engine() -> Dictionary:
	var k: Array = LOUD.get(String(_now.root.name) if not _now.is_empty() else "", [])
	if k.is_empty() or (_sent.get("roll", Vector4.ZERO) as Vector4).w < 0.5: return {}
	var idle := 750.0 if k[1] < 6000.0 else 1000.0; var gear := 0; const TOP := [15.0, 24.0, 34.0, 45.0, 58.0, 90.0]
	while gear < 5 and _pace > TOP[gear] * (0.45 + 0.35 * _push): gear += 1
	return {"cylinders": k[0], "rpm": clampf(k[1] * _pace / TOP[gear], idle, k[1]), "load": _push, "gain": k[2]}
var _pace := 0.0               # m/s of the last picture
var _push := 0.0               # how hard it pulls, 0..1

func _light(lit: float) -> void:
	var cam := get_viewport().get_camera_3d() if is_inside_tree() else null; var near := lit > 0.1 and cam != null and cam.global_position.distance_to(global_position) < beams_near
	if near and _beam == null:
		_beam = Headlamps.plain(_look, ProjectSettings.get_setting("rendering/lights_and_shadows/use_physical_light_units")); add_child(_beam)
	if _beam:
		_beam.visible = near; var h: Array = _now.info.heads; _beam.position = Vector3(0, h[1], h[2] - 0.05)
