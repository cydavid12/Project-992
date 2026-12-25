class_name FleetCar extends TrafficCar
## Service vehicles: police, ambulance, fire engine, recovery truck, bin lorry, street sweeper, road crew and its works at the kerb. A TrafficCar in everything, and more:
## letters, reflecting stripes and warning lamps from <kind>_marks.glb, one drawn piece of two surfaces; nothing of it is worked out here but the beat of one light.
## drive(state): the keys of TrafficCar, and `call`: 0 lamps off, 1 amber, 2 on a call, 3 standing at the scene. Without it amber kinds light up by themselves when slow.
## Sound: read `siren` (true while on a call) and `call_mode`; nothing plays here.
const WEAR := {"police": ["white", "navy"], "police_car": ["white", "navy"], "ambulance": ["white", "red"], "fire_engine": ["red", "white"], "tow_truck": ["white", "navy"], "bin_lorry": ["white", "green"], "street_sweeper": ["white", "orange"], "works_truck": ["orange", "graphite"], "works_site": ["orange", "white"]}
const AMBER := ["tow_truck", "bin_lorry", "street_sweeper", "works_truck", "works_site"]
const FIRE_RED := Color(0.36, 0.010, 0.009)
## What a kind of the simulation may turn into: [name, share, from hour, to hour]. Equal in length and width, so the simulation needs no change. The shares are rare on purpose.
const AMONG := {"suv_large": [["police", 0.09, 0, 24]], "sedan": [["police_car", 0.022, 0, 24]], "delivery_van": [["ambulance", 0.09, 0, 24]], "city_bus": [["fire_engine", 0.09, 0, 24]],
	"box_truck": [["bin_lorry", 0.26, 5, 15], ["tow_truck", 0.17, 0, 24], ["works_truck", 0.13, 6, 18], ["street_sweeper", 0.25, 3, 7]]}
static var _marks: ShaderMaterial
static var _ink: ShaderMaterial
static var _store := {}                 # what a kind needs, kept once loaded
static var _asked := {}
static var lights_near := 90.0          # a warning light falls on the street only this near to the camera
var call_mode := 0
var siren := false
var cargo: TrafficCar                   # the car on a recovery truck
var _beat := 0.0
var _light: OmniLight3D

static func has(k: String) -> bool: return WEAR.has(k)

## True once everything of a kind is in memory; starts to fetch it beside the pictures otherwise, so that no first ambulance costs a frame.
static func ready_for(k: String) -> bool:
	if _store.has(k): return true
	var files := [DIR + k + ".glb", DIR + k + "_marks.glb"]
	if not _asked.has(k):
		if not ResourceLoader.exists(files[0]) or not ResourceLoader.exists(files[1]): return false
		_asked[k] = true; for f: String in files: ResourceLoader.load_threaded_request(f)
		return false
	for f: String in files: if ResourceLoader.load_threaded_get_status(f) == ResourceLoader.THREAD_LOAD_IN_PROGRESS: return false
	_store[k] = files.map(func(f: String) -> Resource: return ResourceLoader.load_threaded_get(f)); return true

## The kind to draw for a car of the simulation. The same car stays the same as long as it lives, because its picture is chosen once, when it appears.
static func dress(kind: String, id: int, hour: float) -> String:
	var u := float(absi(hash([id, 1992])) % 10000) * 0.0001
	for r: Array in AMONG.get(kind, []):
		if u < float(r[1]): return String(r[0]) if hour >= float(r[2]) and hour < float(r[3]) and ready_for(r[0]) else kind
		u -= float(r[1])
	return kind

## Who passes on a call: mostly police, sometimes an ambulance or the fire engine.
static func on_call(sd: int) -> String:
	var n := absi(hash([sd, 911])) % 10
	return "police" if n < 4 else "police_car" if n < 6 else "ambulance" if n < 9 else "fire_engine"

static func make(k: String) -> FleetCar:
	var c := FleetCar.new(); c.kinds = PackedStringArray([k]); return c

static func _fleet() -> void:
	if _marks: return
	_marks = ShaderMaterial.new(); _marks.shader = load("res://vehicle/shaders/fleet.gdshader"); _ink = ShaderMaterial.new(); _ink.shader = load("res://vehicle/shaders/fleet_ink.gdshader"); _ink.set_shader_parameter("letters", load(DIR + "fleet.png"))
	for m: ShaderMaterial in [_marks, _ink]: m.set_shader_parameter("unit", 1.0 if ProjectSettings.get_setting("rendering/lights_and_shadows/use_physical_light_units") else 1.0 / 4000.0)

func _build(k: String) -> Dictionary:
	_fleet(); var car := super(k); var src: Node = (load(DIR + k + "_marks.glb") as PackedScene).instantiate(); var n := MeshInstance3D.new(); n.name = "Marks"
	for m: MeshInstance3D in src.find_children("*", "MeshInstance3D", true, false): n.mesh = m.mesh
	src.free(); n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; n.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; n.visibility_range_end = 320.0; (car.root as Node3D).add_child(n)
	for i in n.mesh.get_surface_count(): n.set_surface_override_material(i, _ink if n.mesh.surface_get_material(i).resource_name.begins_with("ink") else _marks)
	car.marks = n; return car

func _choose(id: int, sd: int) -> void:
	super(id, sd); var k := String(_now.root.name); var w: Array = WEAR.get(k, ["white", "navy"]); var a: Color = FIRE_RED if w[0] == "red" else PAINTS[w[0]]; var b: Color = FIRE_RED if w[1] == "red" else PAINTS[w[1]]
	_put("paint", Vector4(a.r, a.g, a.b, 0.0)); _put("accent", Vector4(b.r, b.g, b.b, float(plate_style))); _film = lerpf(0.03, 0.10, _look) if k in ["police", "police_car", "ambulance", "fire_engine"] else lerpf(0.10, 0.30, _look)
	if k == "tow_truck": _carry(hash([id, sd, 3]))

## Two of three recovery trucks bring a car: level, wheels on the deck, nobody in it.
func _carry(h: int) -> void:
	var full := absi(h) % 3 > 0
	if cargo == null and full: cargo = TrafficCar.new(); cargo.kinds = PackedStringArray(["sedan"]); (_now.root as Node3D).add_child(cargo); cargo.position = Vector3(0, 1.112, 1.79)
	if cargo: cargo.visible = full; cargo.set_meta("id", absi(h))

func drive(s: Dictionary, delta: float) -> void:
	super(s, delta); var k := String(_now.root.name); var v := absf(float(s.get("speed", 0.0))); var mode := int(s.get("call", 1 if k in AMBER and (v < 7.0 or k in ["street_sweeper", "works_site"]) else 0))
	call_mode = mode; siren = mode == 2; _beat = fmod(_beat + delta, 1400.0)
	if cargo and cargo.visible: cargo.drive({"id": cargo.get_meta("id"), "seed": 5, "speed": 0.0, "occupied": false, "wetness": s.get("wetness", 0.0), "dirt": 0.12}, delta)
	var night := clampf(float(s.get("night", 0.0)), 0.0, 1.0); var cam := get_viewport().get_camera_3d() if is_inside_tree() else null; var shine := 0.0; var far := 1e9
	if cam:                                                          # our head lamps: just before the camera, aimed along it
		var d := global_position - cam.global_position; far = d.length(); shine = night * smoothstep(0.55, 0.95, (-cam.global_basis.z).dot(d / maxf(far, 0.1))) * (1.0 - smoothstep(110.0, 160.0, far))
	_tell("car", Vector4(_look, snappedf(float(s.get("dirt", _film)), 0.01), snappedf(shine, 0.05), 0.0)); _tell("call", Vector4(mode, snappedf(_beat, 0.001) if mode > 0 else 0.0, snappedf(night, 0.02), snappedf(float(s.get("wetness", 0.0)), 0.02)))
	_shine(mode, night, far)

var _told := {}
func _tell(n: String, v: Vector4) -> void:
	var m: MeshInstance3D = _now.marks
	if _told.get(n) == [m, v]: return
	_told[n] = [m, v]; m.set_instance_shader_parameter(n, v)

## The light on street and walls: one lamp without shadow, only near and only when dark enough to see it. It sways softly between left and right colour; the short pulses stay in the lamps.
func _shine(mode: int, night: float, far: float) -> void:
	var on := mode > 0 and night > 0.15 and far < lights_near and String(_now.root.name) != "works_site"
	if on and _light == null: _light = OmniLight3D.new(); _light.omni_range = 24.0; _light.light_specular = 0.35; _light.shadow_enabled = false; add_child(_light)
	if _light == null: return
	_light.visible = on
	if not on: return
	var i: Dictionary = _now.info; var w := 0.5 + 0.5 * sin(TAU * _beat * {1: 0.95, 2: 1.25, 3: 0.7}[mode]); var two := mode > 1 and not String(_now.root.name) in ["ambulance", "fire_engine"]; var fade := 1.0 - smoothstep(lights_near * 0.7, lights_near, far)
	_light.position = Vector3(lerpf(-0.4, 0.4, w), float(i.H) + 0.35, -0.3); _light.light_color = Color(1.0, 0.55, 0.12) if mode == 1 else Color(1, 0.07, 0.05).lerp(Color(0.07, 0.20, 1.0), smoothstep(0.35, 0.65, w)) if two else Color(1, 0.08, 0.05)
	var power := (0.25 + 0.75 * absf(w * 2.0 - 1.0)) * fade * night * (0.35 if mode == 1 else 1.0)
	if ProjectSettings.get_setting("rendering/lights_and_shadows/use_physical_light_units"): _light.light_energy = 1.0; _light.light_intensity_lumens = 2600.0 * power
	else: _light.light_energy = 1.6 * power
