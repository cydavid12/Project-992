extends Node3D
## What stands on Miami's roofs: machinery, tanks, stairs, aerials, terraces, building sites, cranes that turn, cradles that climb. Data: rooftops.bin (build.py).
## Vertices are metres from their tile's middle; follow() carries the floating origin. One material, no texture, no shadow maps.
const T := 256.0
const REACH := {"big": 1500.0, "mid": 600.0, "small": 330.0}      # as in build.py: TIER
const HYST := 40.0
var enabled := true
var head := {}
var reach_scale := 1.0       # under 1: things shrink away earlier (speed)
var working := true          # what the last follow() decided: people at work, cranes turning
var _path := ""
var _data := 0               # where the blocks begin
var _mat: ShaderMaterial
var _main: Node
var _cells := {}             # Vector2i -> {info, big, mid, small, busy_*}
var _jobs := {}              # task id -> [cell, which, result]
var _cranes: Array = []
var _cradles: Array = []
var _tick := 0
var _time := 0.0

func setup(main: Node = null, file := "") -> bool:
	_main = main
	var dir: String = (get_script() as Script).resource_path.get_base_dir()
	if dir == "": dir = "res://rooftops" if FileAccess.file_exists("res://rooftops/rooftops.bin") else ProjectSettings.globalize_path("res://").path_join("../rooftops").simplify_path()
	_path = file if file != "" else dir.path_join("rooftops.bin")
	var f := FileAccess.open(_path, FileAccess.READ)
	if f == null: push_warning("rooftops: no pack (Runtime/rooftops/build.py)"); return false
	if f.get_buffer(4).get_string_from_ascii() != "RTP1": return false
	var n := f.get_32(); var j: Variant = JSON.parse_string(f.get_buffer(n).get_string_from_utf8())
	if not j is Dictionary: return false
	head = j; _data = 8 + n
	var sh: Shader
	if ResourceLoader.exists(dir.path_join("roof.gdshader")): sh = load(dir.path_join("roof.gdshader"))
	else: sh = Shader.new(); sh.code = FileAccess.get_file_as_string(dir.path_join("roof.gdshader"))
	_mat = ShaderMaterial.new(); _mat.shader = sh
	for c: Dictionary in head.cells: _cells[Vector2i(int(c.x), int(c.y))] = {"info": c, "big": null, "mid": null, "small": null, "busy_big": false, "busy_mid": false, "busy_small": false}
	if head.sites: _node(_mesh(head.sites), self).position = Vector3(-2700, 0, 0)
	for c: Dictionary in head.cranes:
		var base := Node3D.new(); add_child(base); base.position = _v(c.p); _node(_mesh(c.mast), base)
		var top := _node(_mesh(c.top), base); top.position.y = float(c.h) + .5
		_cranes.append({"node": top, "seed": _cranes.size() * 1.7 + 1.0, "speed": 0.0}); top.rotation.y = _cranes.size() * 1.3
	var basket := _mesh(head.cradle); var rope := _rope()
	for c: Dictionary in head.cradles:
		var base := Node3D.new(); add_child(base); base.position = _v(c.p); base.rotation.y = float(c.yaw)
		var b := _node(basket, base); var r := _node(rope, base)
		for q: MeshInstance3D in [b, r]: q.visibility_range_end = 900.0
		_cradles.append({"basket": b, "rope": r, "drop": float(c.drop), "phase": float(c.phase), "at": 0.0})
	_climb(0.0)
	return true

func _v(a: Array) -> Vector3: return Vector3(a[0], a[1], a[2])

func _node(mesh: Mesh, parent: Node3D) -> MeshInstance3D:
	var m := MeshInstance3D.new(); m.mesh = mesh; m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; m.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; m.extra_cull_margin = 3.0
	parent.add_child(m); return m

## Runs on a worker thread too.
func _mesh(b: Dictionary) -> ArrayMesh:
	var f := FileAccess.open(_path, FileAccess.READ); f.seek(_data + int(b.at))
	var raw := f.get_buffer(int(b.size)).decompress(int(b.raw), FileAccess.COMPRESSION_DEFLATE)
	var n := int(b.nv); var o := 0; var a := []; a.resize(Mesh.ARRAY_MAX)
	if raw.size() != int(b.raw): push_error("rooftops: damaged block"); return ArrayMesh.new()
	a[Mesh.ARRAY_VERTEX] = raw.slice(o, o + n * 12).to_vector3_array(); o += n * 12
	a[Mesh.ARRAY_NORMAL] = raw.slice(o, o + n * 12).to_vector3_array(); o += n * 12
	a[Mesh.ARRAY_TEX_UV] = raw.slice(o, o + n * 8).to_vector2_array(); o += n * 8
	a[Mesh.ARRAY_CUSTOM0] = raw.slice(o, o + n * 8); o += n * 8
	a[Mesh.ARRAY_CUSTOM1] = raw.slice(o, o + n * 4); o += n * 4
	a[Mesh.ARRAY_INDEX] = raw.slice(o).to_int32_array()
	return _surface(a)

func _surface(a: Array) -> ArrayMesh:
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, (Mesh.ARRAY_CUSTOM_RGBA_HALF << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT) | (Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT))
	m.surface_set_material(0, _mat); return m

## Two ropes, one metre long downward, stretched by the node's scale.
func _rope() -> ArrayMesh:
	var a := []; a.resize(Mesh.ARRAY_MAX); var P := PackedVector3Array(); var N := PackedVector3Array(); var U := PackedVector2Array(); var I := PackedInt32Array(); var c0 := PackedByteArray(); var c1 := PackedByteArray()
	for x: float in [-2.1, 2.1]:
		var s := P.size()
		for y: float in [0.0, -1.0]:
			for k in 4:
				var e := Vector3(cos(k * PI / 2.0), 0, sin(k * PI / 2.0)); P.append(Vector3(x, y, 0) + e * .012); N.append(e); U.append(Vector2(k * .02, y))
				var h := PackedByteArray(); h.resize(8); h.encode_half(0, e.x * .012); h.encode_half(2, 0.0); h.encode_half(4, e.z * .012); h.encode_half(6, -520.0); c0.append_array(h); c1.append_array([45, 47, 48, 3])
		for k in 4: I.append_array([s + k, s + (k + 1) % 4, s + 4 + (k + 1) % 4, s + k, s + 4 + (k + 1) % 4, s + 4 + k])
	a[Mesh.ARRAY_VERTEX] = P; a[Mesh.ARRAY_NORMAL] = N; a[Mesh.ARRAY_TEX_UV] = U; a[Mesh.ARRAY_CUSTOM0] = c0; a[Mesh.ARRAY_CUSTOM1] = c1; a[Mesh.ARRAY_INDEX] = I
	return _surface(a)

func _exit_tree() -> void:
	for id: int in _jobs: WorkerThreadPool.wait_for_task_completion(id)
	_jobs.clear()

## Every frame after the tiles. `eager`: a start or a jump, everything is there before the picture.
func follow(origin: PackedFloat64Array, loaded: Dictionary, delta := 0.0, eye := Vector3.INF) -> void:
	position = Vector3(-origin[0], -origin[1], -origin[2]); visible = enabled
	if not enabled or _mat == null: return
	_time += delta
	var cam: Camera3D = get_viewport().get_camera_3d() if is_inside_tree() else null
	var at := (eye if eye != Vector3.INF else cam.global_position if cam else Vector3.ZERO) - position      # absolute metres
	if _tick % 6 == 0 or delta <= 0.0:
		if cam:
			var size := get_viewport().get_visible_rect().size * get_viewport().scaling_3d_scale; var wide := cam.keep_aspect == Camera3D.KEEP_WIDTH
			_mat.set_shader_parameter("pixel", 2.0 * tan(deg_to_rad(cam.fov) * .5) / maxf(size.x if wide else size.y, 1.0))
		_mat.set_shader_parameter("reach_scale", reach_scale)
		for k: Vector2i in _cells: _cell(k, _cells[k], loaded, at, delta <= 0.0)
	_tick += 1
	for id: int in _jobs.keys():                          # at most one new mesh a frame
		if WorkerThreadPool.is_task_completed(id): WorkerThreadPool.wait_for_task_completion(id); _arrive(_jobs[id]); _jobs.erase(id); break
	_live(delta)

func _cell(k: Vector2i, c: Dictionary, loaded: Dictionary, at: Vector3, now: bool) -> void:
	var there := loaded.has(k); var lo := Vector2(k) * T; var p := Vector2(at.x, at.z); var d := p.distance_to(p.clamp(lo, lo + Vector2(T, T)))
	for part: String in REACH:
		var r: float = REACH[part] * reach_scale; var n: MeshInstance3D = c[part]
		if n:
			n.visible = there and d < r
			if not there or d > r + 3.0 * HYST: n.queue_free(); c[part] = null
		elif there and d < r + HYST and c.info[part] and not c["busy_" + part]:
			var job := [k, part, null]
			if now: job[2] = _mesh(c.info[part]); _arrive(job)
			else: c["busy_" + part] = true; _jobs[WorkerThreadPool.add_task(func() -> void: job[2] = _mesh(c.info[part]), false, "rooftops")] = job

func _arrive(job: Array) -> void:
	var k: Vector2i = job[0]; var c: Dictionary = _cells[k]; c["busy_" + job[1]] = false
	if c[job[1]]: return
	var n := _node(job[2], self); n.position = Vector3((k.x + .5) * T, 0, (k.y + .5) * T); c[job[1]] = n

## Working hours: Monday to Friday 7 to 18 for cranes, 8 to 16 for the window cleaners; no work in rain or strong wind. Off duty a jib swings freely downwind and a cradle hangs at the roof.
func _live(delta: float) -> void:
	var hour := 12.0; var day := 3; var wind := Vector2(2, 0); var rain := 0.0
	if _main and _main.has_method("civil_unix"):
		var u: float = _main.civil_unix(); hour = fposmod(u, 86400.0) / 3600.0; day = int(posmod(int(floor(u / 86400.0)) + 4, 7))
		var w: Dictionary = _main.weather_fixed if not _main.weather_fixed.is_empty() else _main.director.weather() if _main.director else {}
		wind = Vector2(w.get("wind_x", 2.0), w.get("wind_z", 0.0)); rain = w.get("rain", 0.0)
	life(delta, hour, day, wind, rain)

func life(delta: float, hour: float, day: int, wind: Vector2, rain: float) -> void:
	var week := day >= 1 and day <= 5; working = week and hour >= 7.0 and hour < 18.0 and wind.length() < 14.0
	for c: Dictionary in _cranes:
		var s: float = c.seed; var goal := atan2(-wind.y, wind.x) + .12 * sin(_time * .05 + s)
		if working: var leg := floorf(_time / 75.0 + s); goal = s * 2.0 + 1.35 * sin(leg * 2.4 + s)     # a load, a pause, the way back
		var diff := angle_difference(c.node.rotation.y, goal)
		c.speed = lerpf(c.speed, clampf(diff * .12, -.055, .055), 1.0 - exp(-delta * .5)); c.node.rotation.y = wrapf(c.node.rotation.y + c.speed * delta, -PI, PI)
	var clean := week and hour >= 8.0 and hour < 16.0 and wind.length() < 9.0 and rain < .02
	for c: Dictionary in _cradles:
		var goal := 0.0
		if clean:                                          # floor by floor down, and up again: twelve seconds of travel, a minute of work
			var floors := maxf(1.0, floorf(c.drop / 3.5)); var x: float = _time / 70.0 + c.phase * 2.0 * floors; var i := floorf(x); goal = pingpong(i, floors) * 3.5
		c.at = move_toward(c.at, goal, delta * .3) if delta > 0.0 else goal
	_climb(delta)

func _climb(_delta: float) -> void:
	for c: Dictionary in _cradles:
		var y: float = -1.0 - c.at; c.basket.position.y = y; c.rope.scale.y = maxf(-y + .6, .1)
		c.rope.position.y = .6

## Empty: the pack is whole. Runs without a picture.
func prove() -> String:
	if head.get("schema", "") != "p992.rooftops/1": return "schema"
	if not "OpenStreetMap" in str(head.get("credit", "")): return "credit"
	if _cranes.size() < 3 or _cranes.size() > 12: return "cranes %d" % _cranes.size()
	var most := 0
	for k: Vector2i in _cells:
		var c: Dictionary = _cells[k].info; var n := 0
		for p: String in REACH:
			if c[p]: n += int(c[p].ni) / 3
			if c[p] and (c[p].lo[1] < 1.0 or c[p].hi[1] > 330.0): return "height %s %s" % [k, c[p]]
		most = maxi(most, n)
	if most > 90000: return "tile of %d triangles" % most
	var some: Vector2i = _cells.keys()[0]; var o := PackedFloat64Array([some.x * T + 128.0, 0.0, some.y * T + 128.0])
	follow(o, {some: true}, 0.0, Vector3(0, 2, 0))
	if _cells[some].big == null and _cells[some].mid == null and _cells[some].small == null: return "tile did not come"
	for part: String in REACH:
		var n: MeshInstance3D = _cells[some][part]
		if n:
			var a := n.mesh.surface_get_arrays(0); var box := n.mesh.get_aabb()
			if a[Mesh.ARRAY_INDEX].size() != int(_cells[some].info[part].ni) or box.size.y > 330.0 or box.size.x > 420.0: return "mesh %s" % box
	follow(o, {}, 0.0, Vector3(0, 2, 0))
	if _cells[some].big != null: return "stayed without its tile"
	# a weekday noon turns cranes and lowers cradles; at night the jibs lie in the wind and the cradles are up
	for i in 200: _time += 5.0; life(5.0, 12.0, 2, Vector2(2, 0), 0.0)
	var down := 0.0
	for c: Dictionary in _cradles: down += c.at
	if not _cradles.is_empty() and down <= 0.0: return "cradles do not work"
	for i in 600: _time += 5.0; life(5.0, 23.0, 2, Vector2(0, 5), 0.0)
	for c: Dictionary in _cradles: if c.at > 0.0: return "cradle left hanging at night"
	for c: Dictionary in _cranes: if absf(angle_difference(c.node.rotation.y, -PI / 2.0)) > .35: return "jib not in the wind"
	return ""
