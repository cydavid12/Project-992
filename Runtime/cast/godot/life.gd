class_name CastLife extends Node3D
## Small life: cyclists in the lane towards us, flags at the fronts, leaves and paper in the gutter that answer the wind and the passing car.
const LEAVES := 260
const Miami = preload("res://cast/miami.gd")
var _bikes: Array = []; var _wait := 3.0; var _r := RandomNumberGenerator.new(); var _t := 0.0
var _miami: Node3D
var _flags := {}; var _flag_mesh: Mesh; var _look := 0.0
var _litter := MultiMeshInstance3D.new(); var _spots := {}; var _free: Array = []

func _init() -> void:
	_r.seed = 77; var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.use_colors = true; var q := PlaneMesh.new(); q.size = Vector2(0.11, 0.08); q.subdivide_width = 3; mm.mesh = q; mm.instance_count = LEAVES; _litter.multimesh = mm; var m := ShaderMaterial.new(); m.shader = load("res://cast/shaders/litter.gdshader"); _litter.material_override = m; _litter.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; _litter.custom_aabb = AABB(Vector3.ONE * -9000.0, Vector3.ONE * 18000.0); add_child(_litter)
	for i in LEAVES: _free.append(i); mm.set_instance_transform(i, Transform3D(Basis(), Vector3(0, -999, 0)))
	_miami = Miami.new(); add_child(_miami)

func clear() -> void:
	for b: Dictionary in _bikes: b.n.queue_free()
	for f: Node in _flags.values(): f.queue_free()
	_bikes = []; _flags = {}
	for k: Variant in _spots: _free.append(_spots[k][0])
	_spots = {}
	if _miami != null: _miami.clear()

func step(delta: float, c: Dictionary, ev: CastEvents, people: CastPeople, amount: float) -> void:
	_t += delta; _cyclists(delta, c, ev, amount); _look -= delta
	if _look <= 0.0 or c.cut: _look = 0.7; _place(c, ev, people, amount)
	for k: int in _flags: _flags[k].position = ev.rel(ev._ledges[k])
	(_litter.material_override as ShaderMaterial).set_shader_parameter("car", Vector4(c.x - c.origin[0], c.y - c.origin[1], c.z - c.origin[2], c.speed)); _litter.position = Vector3.ZERO
	for k: Vector2i in _spots: var s: Array = _spots[k]; if c.cut or s[3] != c.origin[0]: s[3] = c.origin[0]; _put(s[0], ev.rel(s[1]), s[2])
	if c.slug == "miami" and _miami != null: _miami.step(delta, c, ev, amount)

func _put(i: int, p: Vector3, h: int) -> void:
	_litter.multimesh.set_instance_transform(i, Transform3D(Basis(Vector3.UP, (h % 628) * 0.01).scaled(Vector3.ONE * (0.7 + (h >> 7) % 10 * 0.12)), p)); _litter.multimesh.set_instance_custom_data(i, Color((h % 97) / 97.0, (h >> 5) % 89 / 89.0, 0, 0))
	_litter.multimesh.set_instance_color(i, [Color(0.21, 0.13, 0.05), Color(0.30, 0.22, 0.09), Color(0.12, 0.10, 0.03), Color(0.62, 0.60, 0.54)][(h >> 9) % 4])

func _place(c: Dictionary, ev: CastEvents, people: CastPeople, amount: float) -> void:
	for k: int in _flags.keys(): if ev.along(ev._ledges[k]) < -30.0 or ev.far(ev._ledges[k]) > 190.0: _flags[k].queue_free(); _flags.erase(k)
	for i in range(0, ev._ledges.size()):
		if _flags.size() >= 14: break
		if _flags.has(i) or hash([i, 5]) % 6 != 0: continue
		var p := ev._ledges[i]; var h: float = p.y - ev._ledge_a[i * 2 + 1]
		if ev.far(p) > 170.0 or ev.along(p) < 0.0 or h > 30.0: continue
		_flags[i] = _flag(ev._ledge_a[i * 2], hash([i, 9]) & 0x7fffffff); add_child(_flags[i]); _flags[i].position = ev.rel(p)
	for k: Vector2i in _spots.keys(): if ev.along(_spots[k][1]) < -12.0 or ev.far(_spots[k][1]) > 60.0: _free.append(_spots[k][0]); _spots.erase(k)
	for x in range(-1, 2):
		for y in range(-1, 2):
			for q: Vector2i in people._cells.get(CastPeople._cell(Vector3(c.x + x * 48.0, 0, c.z + y * 48.0)), []):
				for j in 3:
					var key := Vector2i(q.x, q.y * 4 + j); var h := hash(key) & 0x7fffffff
					if _free.is_empty() or _spots.has(key) or (h % 100) * 0.01 > 0.7 * amount: continue
					var a := people._p[people._from[q.x] + mini(q.y + (h >> 3) % 8, people._len[q.x] - 1)] + Vector3(((h >> 6) % 100) * 0.024 - 1.2, 0.012, ((h >> 13) % 100) * 0.024 - 1.2)
					if ev.far(a) > 52.0 or ev.along(a) < -6.0: continue
					var i: int = _free.pop_back(); _spots[key] = [i, a, h, c.origin[0]]; _put(i, ev.rel(a), h)

func _flag(yaw: float, h: int) -> Node3D:
	var root := Node3D.new(); root.rotation.y = yaw; var pole := MeshInstance3D.new(); var cy := CylinderMesh.new(); cy.top_radius = 0.022; cy.bottom_radius = 0.03; cy.height = 2.6; cy.radial_segments = 8; pole.mesh = cy; var pm := StandardMaterial3D.new(); pm.albedo_color = Color(0.55, 0.55, 0.56); pm.metallic = 0.7; pm.roughness = 0.35; pole.material_override = pm; root.add_child(pole); pole.rotation.x = -0.85; pole.position = Vector3(0, 0.35, -0.95)
	if _flag_mesh == null: var q := PlaneMesh.new(); q.orientation = PlaneMesh.FACE_Z; q.size = Vector2(1.5, 0.95); q.subdivide_width = 18; q.subdivide_depth = 8; q.center_offset = Vector3(0.75, 0, 0); _flag_mesh = q
	var f := MeshInstance3D.new(); f.mesh = _flag_mesh; var m := ShaderMaterial.new(); m.shader = load("res://cast/shaders/flag.gdshader"); var tone := [Color(0.55, 0.05, 0.04), Color(0.03, 0.12, 0.35), Color(0.62, 0.60, 0.55), Color(0.02, 0.28, 0.25), Color(0.66, 0.34, 0.03)]; m.set_shader_parameter("a", tone[h % 5]); m.set_shader_parameter("b", tone[(h / 5 + 1 + h % 5) % 5]); m.set_shader_parameter("kind", (h >> 5) % 3); m.set_shader_parameter("phase", (h % 100) * 0.1); f.material_override = m; f.position = Vector3(0, 0.80, -1.75); f.rotation.y = -yaw; f.set_meta("cloth", true); root.add_child(f); return root

func _cyclists(delta: float, c: Dictionary, ev: CastEvents, amount: float) -> void:
	_wait -= delta
	if _wait <= 0.0 and _bikes.size() < 2 and CastActor.exists("cyclist0"):
		_wait = _r.randf_range(9.0, 34.0) / maxf(amount, 0.2); var side := ev.oncoming(200.0); var name_ := "cyclist%d" % (_r.randi() % 4)
		if c.rain < 0.1 and c.hour > 6.0 and c.hour < 23.0 and side != 0.0 and absf(side) < 9.0 and c.slug in ["miami", "new-york", "tokyo", "amalfi", "dubai"]:
			var a := CastActor.new(); add_child(a); a.open(name_); a.far_level = 26.0; _bikes.append({"n": a, "s": 205.0, "side": side + signf(side) * 0.95, "t": _r.randf() * 2.0})
	for b: Dictionary in _bikes.duplicate():
		var v := float(b.n.info.get("speed", 4.6)); b.s -= (v + c.speed) * delta; b.t += delta; var q := ev.way(b.s, b.side); b.n.position = ev.rel(q[0]); b.n.rotation.y = CastEvents.yaw_of(-q[1]); b.n.at(fmod(b.t, b.n.seconds))
		ev.also.append({"id": "bike", "x": q[0].x, "y": q[0].y, "z": q[0].z, "yaw": CastEvents.yaw_of(-q[1]), "speed": v, "length": 1.9, "width": 0.7, "hazard": false, "ahead_m": b.s})
		if b.s < -30.0: b.n.queue_free(); _bikes.erase(b)
