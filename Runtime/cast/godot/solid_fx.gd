extends Node3D
## What a solid hit looks like. The hash only reports it. No full-screen pass: a few short particles, and one bent post.
var hits: Array = []
var _die: Array = []
var _shake: Array = []
var _gl := false

func strike(kind: String, pos: Vector3, energy: float, dir: Vector3) -> void:
	hits.append(kind)
	if kind == "tree":
		_shake.append({"x": pos.x, "z": pos.z, "t": 0.0})
		if _shake.size() > 4: _shake.pop_front()
	_push()
	if kind == "post" and ResourceLoader.exists("res://streets/street_tile.gd"):
		load("res://streets/street_tile.gd").conceal_near(pos.x, pos.z)
	var host = get_parent()
	if host and host.get("quiet"): return
	var at := pos - _origin()
	var n := clampf(energy / 40000.0, 0.35, 1.0)
	if kind == "tree":
		_puff(at, {"color": Color(0.22, 0.36, 0.14), "size": 0.11, "n": int(16 * n), "life": 1.7, "speed": Vector3(dir.x, 1.4, dir.z) * 2.2, "spread": 38.0, "gravity": Vector3(0, -2.4, 0), "drag": 0.6, "alpha": 0.75, "once": true, "box": Vector3(0.4, 0.8, 0.4)})
		_puff(at + Vector3(0, 0.6, 0), {"color": Color(0.32, 0.20, 0.11), "size": 0.045, "n": int(10 * n), "life": 1.1, "speed": dir * 3.0 + Vector3(0, 1.2, 0), "spread": 50.0, "gravity": Vector3(0, -5.0, 0), "alpha": 0.9, "once": true})
	elif kind == "rail":
		_puff(at, {"glow": Color(1.0, 0.62, 0.22), "dot": true, "size": 0.035, "n": 14, "life": 0.35, "speed": dir * 4.0 + Vector3(0, 1.5, 0), "spread": 28.0, "gravity": Vector3(0, -3.0, 0), "alpha": 1.0, "once": true})
	elif kind == "post":
		_bent(at, dir)
	elif kind == "parked":
		_puff(at + Vector3(0, 0.7, 0), {"color": Color(0.78, 0.86, 0.9, 0.85), "size": 0.028, "n": 16, "life": 1.15, "speed": dir * 3.5 + Vector3(0, 2.0, 0), "spread": 46.0, "gravity": Vector3(0, -7.0, 0), "alpha": 0.8, "once": true})
	elif kind == "wall":
		_puff(at, {"color": Color(0.45, 0.42, 0.38), "size": 0.16, "n": 12, "life": 0.9, "speed": Vector3(dir.x, 0.8, dir.z) * 1.6, "spread": 40.0, "gravity": Vector3(0, -1.2, 0), "drag": 1.2, "alpha": 0.45, "once": true})

func _process(delta: float) -> void:
	var i := 0
	while i < _shake.size():
		_shake[i].t += delta
		if _shake[i].t > 1.4: _shake.remove_at(i)
		else: i += 1
	_push()
	var j := 0
	while j < _die.size():
		_die[j].t -= delta
		if _die[j].t <= 0.0:
			if is_instance_valid(_die[j].n): _die[j].n.queue_free()
			_die.remove_at(j)
		else: j += 1

func _push() -> void:
	if not _gl:
		_gl = true
		if ResourceLoader.exists("res://nature/scripts/nature_lib.gd"):
			load("res://nature/scripts/nature_lib.gd").call("globals")   # registers the mat4 once; a second add would fail
		else:
			var V := RenderingServer
			V.global_shader_parameter_add("nature_shake", V.GLOBAL_VAR_TYPE_MAT4, Projection())
			V.global_shader_parameter_add("nature_shake_on", V.GLOBAL_VAR_TYPE_FLOAT, 0.0)
	var p := Projection()
	var on := 0.0
	var cols := [p.x, p.y, p.z, p.w]
	for i in mini(_shake.size(), 4):
		var s: float = clampf(1.0 - _shake[i].t / 1.4, 0.0, 1.0)
		cols[i] = Vector4(_shake[i].x, _shake[i].z, 0.0, s)
		on = maxf(on, s)
	p.x = cols[0]; p.y = cols[1]; p.z = cols[2]; p.w = cols[3]
	RenderingServer.global_shader_parameter_set("nature_shake", p)
	RenderingServer.global_shader_parameter_set("nature_shake_on", on)

func _origin() -> Vector3:
	var host = get_parent()
	if host == null or host.get("main") == null or host.main == null or host.main.get("origin") == null: return Vector3.ZERO
	var o = host.main.origin
	return Vector3(o[0], o[1], o[2])

func _puff(at: Vector3, o: Dictionary) -> void:
	var p := CastFx.cloud(o); p.position = at; add_child(p); _die.append({n = p, t = float(o.get("life", 1.0)) + 0.35})

func _bent(at: Vector3, dir: Vector3) -> void:
	var root := Node3D.new(); root.position = at
	var yaw := atan2(dir.x, dir.z); root.rotation.y = yaw
	var mat := StandardMaterial3D.new(); mat.albedo_color = Color(0.34, 0.35, 0.33); mat.roughness = 0.82
	var low := CylinderMesh.new(); low.top_radius = 0.07; low.bottom_radius = 0.09; low.height = 1.05; low.radial_segments = 8
	var up := CylinderMesh.new(); up.top_radius = 0.045; up.bottom_radius = 0.07; up.height = 0.95; up.radial_segments = 8
	var a := MeshInstance3D.new(); a.mesh = low; a.material_override = mat; a.position = Vector3(0, 0.52, 0)
	var b := MeshInstance3D.new(); b.mesh = up; b.material_override = mat; b.position = Vector3(0.12, 1.45, 0); b.rotation.z = -0.55
	root.add_child(a); root.add_child(b); add_child(root); _die.append({n = root, t = 8.0})
