extends Node3D
## What a hit looks like; Runtime/app/director/solids.gd only reports it. A few short particles and the real post leaning over: no pass, no new mesh.
var hits: Array = []                    # kinds that were shown, the newest last
var _die: Array = []
var _shake: Array = []
var _lean: Array = []                   # posts on their way down: {d: what draws it, from: Transform3D list, axis, to: rad, t}
var _bent := {}                         # tile node -> rows that lean already
var _last := []                         # [place, when]: a wreck that lies against a trunk reports it in every picture
var _clock := 0.0
var _on := false
const LEAST := {"tree": 900.0, "post": 700.0, "rail": 1500.0, "wall": 2500.0, "parked": 6000.0}     # joules: parking gently at a kerb throws no glass

func strike(kind: String, pos: Vector3, energy: float, dir: Vector3) -> void:
	if energy < float(LEAST.get(kind, 900.0)): return
	for l: Array in _last: if _clock - l[1] < 1.2 and (l[0] as Vector3).distance_squared_to(pos) < 4.0: return
	_last.append([pos, _clock]); if _last.size() > 12: _last.pop_front()
	hits.append(kind); if hits.size() > 32: hits.pop_front()
	var hard := clampf(energy / 60000.0, 0.15, 1.0)
	if kind == "tree":
		_shake.append({"x": pos.x, "z": pos.z, "t": 0.0, "k": hard})
		if _shake.size() > 4: _shake.pop_front()
	elif kind == "post": _tip(pos, energy, dir)
	var host = get_parent()
	if host and host.get("quiet"): return
	var at := pos - _origin(); var many := int(lerpf(8.0, 26.0, hard))
	match kind:
		"tree":
			_puff(at + Vector3(0, 3.4, 0), {"color": Color(0.20, 0.27, 0.09), "size": 0.075, "grow": 1.0, "n": many * 2, "life": 3.4, "speed": Vector3(dir.x * 0.5, -0.4, dir.z * 0.5), "spread": 70.0, "gravity": Vector3(0, -1.5, 0), "drag": 1.4, "alpha": 0.95, "once": true, "box": Vector3(1.5, 0.7, 1.5)})
			_puff(at, {"color": Color(0.20, 0.13, 0.08), "size": 0.04, "grow": 1.0, "n": many, "life": 0.9, "speed": dir * -2.6 + Vector3(0, 1.8, 0), "spread": 48.0, "gravity": Vector3(0, -9.8, 0), "alpha": 1.0, "once": true})
		"rail", "post":
			_puff(at, {"glow": Color(3.4, 1.5, 0.45), "dot": true, "size": 0.03, "grow": 1.0, "n": many, "life": 0.4, "speed": dir * -4.5 + Vector3(0, 1.6, 0), "spread": 32.0, "gravity": Vector3(0, -9.8, 0), "alpha": 1.0, "once": true})
		"parked":
			_puff(at + Vector3(0, 0.5, 0), {"color": Color(0.62, 0.72, 0.74), "size": 0.022, "grow": 1.0, "n": many, "life": 0.9, "speed": dir * 2.4 + Vector3(0, 1.8, 0), "spread": 50.0, "gravity": Vector3(0, -9.8, 0), "alpha": 0.9, "once": true})
		"wall":
			_puff(at, {"color": Color(0.46, 0.43, 0.39), "size": 0.9, "n": many, "life": 1.5, "speed": dir * -1.3 + Vector3(0, 0.6, 0), "spread": 45.0, "gravity": Vector3(0, -0.4, 0), "drag": 1.4, "alpha": 0.28, "once": true})

## The post itself leans away from the car and stays so until its tile leaves. Its real mesh, in every level and in its shadow.
func _tip(pos: Vector3, energy: float, dir: Vector3) -> void:
	var cast = get_parent(); if cast == null or cast.get("_held") == null or not ResourceLoader.exists("res://streets/street_tile.gd"): return
	var st: GDScript = load("res://streets/street_tile.gd"); var size: float = cast.main.tiles.tile_size; var k := Vector2i(floori(pos.x / size), floori(pos.z / size)); var node: Node = cast._held.get(k)
	if node == null: return
	var row: int = st.nearest(node, pos.x - k.x * size, pos.z - k.y * size); var had: Array = _bent.get_or_add(node.get_instance_id(), [])
	if row < 0 or row in had: return
	had.append(row); if _bent.size() > 24: _bent.erase(_bent.keys()[0])
	var w: PackedFloat32Array = node.get_meta("solids"); var stout := w[row * 9 + 7]; var d: Array = st.drawn(node, row); if d.is_empty(): return
	_lean.append({"d": d, "from": d.map(func(q: Array) -> Transform3D: return q[0].get_instance_transform(q[1])), "axis": Vector3.UP.cross(Vector3(dir.x, 0.0, dir.z)).normalized(), "to": clampf(energy / 18000.0, 0.12, 1.0) * lerpf(0.95, 0.10, clampf((stout - 0.05) / 0.15, 0.0, 1.0)), "t": 0.0, "of": node.get_instance_id()})

func _process(delta: float) -> void:
	_clock += delta
	for i in range(_lean.size() - 1, -1, -1):
		var l: Dictionary = _lean[i]; l.t += delta; var u := minf(l.t / 0.55, 1.0); var a: float = l.to * (1.0 - pow(1.0 - u, 3.0) * cos(u * 5.0))      # quick, a little too far, and back
		if not is_instance_id_valid(l.of): _lean.remove_at(i); continue
		for j in l.d.size(): var f: Transform3D = l.from[j]; l.d[j][0].set_instance_transform(l.d[j][1], Transform3D(Basis(l.axis, a) * f.basis, f.origin))
		if u >= 1.0: _lean.remove_at(i)
	for i in range(_shake.size() - 1, -1, -1):
		_shake[i].t += delta
		if _shake[i].t > 2.2: _shake.remove_at(i)
	if _on or not _shake.is_empty(): _push()
	for i in range(_die.size() - 1, -1, -1):
		_die[i].t -= delta
		if _die[i].t <= 0.0: _die[i].n.queue_free(); _die.remove_at(i)

## Four hits at most for the plant shaders. Nothing is sent while nothing shakes.
func _push() -> void:
	if not ResourceLoader.exists("res://nature/scripts/nature_lib.gd"): return
	load("res://nature/scripts/nature_lib.gd").globals()
	var c := [Vector4.ZERO, Vector4.ZERO, Vector4.ZERO, Vector4.ZERO]; _on = not _shake.is_empty()
	for i in _shake.size(): c[i] = Vector4(_shake[i].x, _shake[i].z, _shake[i].t, _shake[i].k * pow(1.0 - _shake[i].t / 2.2, 2.0))
	RenderingServer.global_shader_parameter_set("nature_shake", Projection(c[0], c[1], c[2], c[3])); RenderingServer.global_shader_parameter_set("nature_shake_on", 1.0 if _on else 0.0)

func _origin() -> Vector3:
	var host = get_parent()
	if host == null or host.get("main") == null or host.main.get("origin") == null: return Vector3.ZERO
	return Vector3(host.main.origin[0], host.main.origin[1], host.main.origin[2])

func _puff(at: Vector3, o: Dictionary) -> void:
	var p := CastFx.cloud(o); p.position = at; add_child(p); _die.append({"n": p, "t": float(o.get("life", 1.0)) + 0.35})
