class_name CastTrains extends Node3D
## Trains on tracks the city really has: people mover and elevated railway on their guideways (director/ambient.gd), the coast railway with its level crossings (director/rail.gd). Every car comes with its own place and
## direction (`cars`). Shapes from rail_shapes.gd, one material, one draw call a car or mast, two a moving arm; nothing is drawn beyond REACH or behind the camera.
const REACH := 900.0; const KEEP := 16; const MAST := 260.0
const Shapes := preload("rail_shapes.gd")
var _mat: ShaderMaterial; var _mesh := {}; var _on := {}; var _free: Array[MeshInstance3D] = []; var _masts := {}; var _t := 0.0

func clear() -> void:
	for n: Node in get_children(): n.queue_free()
	_on = {}; _free.clear(); _masts = {}

func step(delta: float, ctx: Dictionary, list: Array) -> void:
	_t += delta; var k := 0; var seen := {}
	for m: Dictionary in list:
		if m.what != "train" or not m.has("cars"): continue
		var last: int = m.cars.size() - 1; var mover: bool = m.kind == "metromover"; var coast: bool = m.kind in ["commuter", "freight"]
		for i in last + 1:
			var p: Vector3 = m.cars[i][0]; var v := Vector2(p.x - ctx.x, p.z - ctx.z)
			if v.length() > REACH or v.dot(ctx.fwd) < -60.0 or k >= KEEP: continue
			var key := int(m.id) * 32 + i; k += 1; seen[key] = true      # a car keeps its node: another car's node would leave a smear in the temporal filter
			if not _on.has(key): _on[key] = _new() if _free.is_empty() else _free.pop_back()
			var n: MeshInstance3D = _on[key]; var tail := i == last and i > 0; var d: Vector3 = -m.cars[i][1] if tail else m.cars[i][1]; var seed_ := float((int(m.id) + i) % 17) / 17.0; var what := "mover" if mover else "cab" if i == 0 or tail else "mid"
			if coast: what = m.cars[i][2]; if what == "well": what = "well%d" % ((i * 7 + int(m.id)) % 4)
			n.mesh = mesh(what); n.visible = true; n.transform = Transform3D(Basis.looking_at(d, Vector3.UP), p - Vector3(ctx.origin[0], ctx.origin[1], ctx.origin[2]))
			n.set_instance_shader_parameter("look", Vector4(0.02, 0.16, 0.30, seed_) if mover else Vector4(0.55, 0.36, 0.03, seed_) if coast else Vector4(0.02, 0.11, 0.24, seed_))
			n.set_instance_shader_parameter("lamps", Vector4(1.0, 0.0, -1.0 if tail else 1.0, 0.25 + 0.75 * ctx.night))
	for key: int in _on.keys(): if not seen.has(key): _on[key].visible = false; _free.append(_on[key]); _on.erase(key)
	_cross(ctx)

## Masts, blinking lamps and arms of the level crossings near the drive.
func _cross(ctx: Dictionary) -> void:
	var rail: Variant = ctx.core.get("rail") if ctx.get("core") else null
	if rail == null or rail.masts.is_empty(): return
	for i: int in rail.masts.size():
		var m: Dictionary = rail.masts[i]; var p := Vector3(m.at[0], m.at[1], m.at[2]); var near: bool = Vector2(p.x - ctx.x, p.z - ctx.z).length() < MAST and int(m.gate) < rail.gates.size()
		if not near:
			if _masts.has(i): _masts[i][0].visible = false; _masts[i][1].visible = false
			continue
		if not _masts.has(i): _masts[i] = [_new(), _new()]; _masts[i][0].mesh = mesh("mast2" if int(m.get("tracks", 1)) > 1 else "mast"); _masts[i][1].mesh = _arm(float(m.arm))
		var q: Dictionary = rail.gates[int(m.gate)]; var pole: MeshInstance3D = _masts[i][0]; var arm: MeshInstance3D = _masts[i][1]; var at := p - Vector3(ctx.origin[0], ctx.origin[1], ctx.origin[2]); var b := Basis.looking_at(-Vector3(m.dir[0], 0, m.dir[1]), Vector3.UP)      # it faces the cars that come
		pole.visible = true; arm.visible = true; pole.transform = Transform3D(b, at)
		var up: float = 1.0 - q.arm; arm.transform = Transform3D(b * Basis(Vector3.UP, PI) * Basis(Vector3.BACK, -up * 1.48), at + b * Vector3(0, 1.15, 0.34))      # the pivot of the shape points along -X: over the road, on the left of the cars
		var on := 0.0 if not q.lit else 1.0; var blink := fposmod(_t, 1.2) < 0.6; var l := Vector4(on if blink else 0.0, 0.0 if blink else on, 0.0, 0.0)
		pole.set_instance_shader_parameter("lamps", l); arm.set_instance_shader_parameter("lamps", l)

## Cars of one kind that are drawn now (events.gd: sparks).
func shown(kind: String) -> Array: return _on.values().filter(func(n: MeshInstance3D) -> bool: return n.visible and (n.mesh == _mesh.get("mover")) == (kind == "metromover"))

func _new() -> MeshInstance3D:
	if not _mat: _mat = ShaderMaterial.new(); _mat.shader = load("res://cast/shaders/rail.gdshader")
	var n := MeshInstance3D.new(); n.material_override = _mat; n.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF; add_child(n); return n

func mesh(what: String) -> ArrayMesh:
	if not _mesh.has(what):
		var s := Shapes.new()
		match what:
			"mast": _mesh[what] = s.mast(1)
			"mast2": _mesh[what] = s.mast(2)
			"well0", "well1", "well2", "well3": _mesh[what] = s.well(int(what[4]))
			_: _mesh[what] = s.call(what)
	return _mesh[what]

func _arm(l: float) -> ArrayMesh:
	var k := "arm%.1f" % l
	if not _mesh.has(k): _mesh[k] = Shapes.new().arm(l)
	return _mesh[k]
