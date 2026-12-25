class_name NatureTerrain
extends Node3D
## Real mountains from Runtime/nature/terrain.py: setup(<world>/terrain), then follow(camera position, origin) every frame.
## Nodes load on a worker thread; a parent stays visible until all four of its children are there.
var I := {}
var dir := ""
var map := {}            # (level, x, z) -> index row
var live := {}           # (level, x, z) -> MeshInstance3D
var q := 1.65            # a node splits when the camera is closer than q times its size
var credits := []
var _grid: ArrayMesh
var _job := -1
var _got := {}
var _st := {}

func setup(d: String) -> bool:
	Nature.globals()
	if not FileAccess.file_exists(d.path_join("index.json")): return false
	dir = d
	I = JSON.parse_string(FileAccess.get_file_as_string(d.path_join("index.json")))
	for n in I.nodes: map[Vector3i(int(n[0]), int(n[1]), int(n[2]))] = n
	credits = I.credits
	var G: Dictionary = Nature.info()["_ground"]
	for k in ["rock", "rock2", "low", "high", "scree"]: _st["l_" + k] = int(G[I.style[k]].i)
	_st["l_snow"] = int(G["snow"].i); _st["snow_line"] = I.style.snow_line; _st["rock_tint"] = Color(I.style.tint)
	Nature.rock_layer = I.style.rock; Nature.foot_layer = I.style.low
	_make()
	return true

func _make() -> void:      # 64 x 64 quads with a skirt, shared by every node
	var v := PackedVector3Array(); var ix := PackedInt32Array(); var N := 65
	for z in N:
		for x in N: v.append(Vector3(x / 64., 0, z / 64.))
	for z in 64:
		for x in 64:
			var a := z * N + x
			if (x + z) % 2 == 0: ix.append_array([a, a + 1, a + N + 1, a, a + N + 1, a + N])
			else: ix.append_array([a, a + 1, a + N, a + 1, a + N + 1, a + N])
	var ring := []
	for i in 64: ring.append(i)
	for i in 64: ring.append(i * N + 64)
	for i in 64: ring.append(64 * N + 64 - i)
	for i in 64: ring.append((64 - i) * N)
	var b := v.size()
	for r in ring: v.append(v[r] - Vector3(0, 1, 0))
	for i in ring.size():
		var j := (i + 1) % ring.size()
		ix.append_array([ring[i], b + i, ring[j], ring[j], b + i, b + j])
	var A := []; A.resize(Mesh.ARRAY_MAX); A[Mesh.ARRAY_VERTEX] = v; A[Mesh.ARRAY_INDEX] = ix
	_grid = ArrayMesh.new(); _grid.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, A)

func follow(cam: Vector3, origin = Vector3.ZERO, wait := false) -> void:
	if I.is_empty(): return
	var p := Vector3(cam.x + origin[0], cam.y + origin[1], cam.z + origin[2])
	if not wait:
		_step(p, origin, false)
		return
	while _step(p, origin, true): pass

func _size(k: Vector3i) -> float: return I.leaf * (1 << k.x)

func _dist(k: Vector3i, p: Vector3) -> float:
	var s := _size(k); var n = map[k]; var x: float = I.x + k.y * s; var z: float = I.z + k.z * s
	return Vector3(maxf(maxf(x - p.x, p.x - x - s), 0.), maxf(maxf(n[3] - p.y, p.y - n[4]), 0.), maxf(maxf(z - p.z, p.z - z - s), 0.)).length()

func _step(p: Vector3, origin, wait: bool) -> bool:
	if _job >= 0 and (wait or WorkerThreadPool.is_task_completed(_job)):
		WorkerThreadPool.wait_for_task_completion(_job); _job = -1
	if _job < 0:
		for k in _got.keys():
			_enter(k, _got[k]); _got.erase(k)
			if not wait: break          # one node per frame: no hitch
	var want := {}; var need := []
	for k: Vector3i in map:
		if k.x < int(I.levels): continue
		_pick(k, p, want, need)
	for k: Vector3i in live:
		var s := _size(k); live[k].visible = want.has(k)
		live[k].position = Vector3(I.x + k.y * s - origin[0], -origin[1], I.z + k.z * s - origin[2])
	if live.size() > 420:
		for k: Vector3i in live.keys():
			if live[k].visible or _dist(k, p) < q * 3.2 * _size(k): continue
			live[k].queue_free(); live.erase(k)
	if need.is_empty(): return false
	if _job < 0 and _got.is_empty():
		need.sort_custom(func(a, b): return a[1] < b[1])
		_job = WorkerThreadPool.add_task(_read.bind(need.slice(0, 24).map(func(a): return a[0])))
	return true

func _pick(k: Vector3i, p: Vector3, want: Dictionary, need: Array) -> void:
	var s := _size(k); var d := _dist(k, p)
	if not live.has(k): need.append([k, d - s * 4.])
	if k.x > 0 and d < q * s:
		var ok := true; var ch := []
		for a in 2:
			for b in 2:
				var c := Vector3i(k.x - 1, k.y * 2 + a, k.z * 2 + b)
				if not map.has(c): continue
				ch.append(c)
				if not live.has(c): ok = false; need.append([c, _dist(c, p)])
		if ch.size() == 4:
			if ok:
				for c in ch: _pick(c, p, want, need)
			elif live.has(k): want[k] = true
			return
	if live.has(k): want[k] = true

func _read(L: Array) -> void:      # worker thread
	var f := FileAccess.open(dir.path_join("nodes.bin"), FileAccess.READ)
	for k in L:
		f.seek(int(map[k][5])); _got[k] = f.get_buffer(int(I.record))

func _enter(k: Vector3i, b: PackedByteArray) -> void:
	if live.has(k): return
	var a := 65 * 65 * 4; var px := int(I.px); var c := px * px * 4; var s := _size(k); var n = map[k]
	Nature.globals(); var m := ShaderMaterial.new(); m.shader = load("res://nature/shaders/terrain.gdshader")
	for t in _st: m.set_shader_parameter(t, _st[t])
	var h := Image.create_from_data(65, 65, false, Image.FORMAT_RF, b.slice(0, a))
	for t in [["h_t", ImageTexture.create_from_image(h)], ["n_t", _tex(b.slice(a, a + c), px)], ["c_t", _tex(b.slice(a + c, a + c * 2), px)], ["corner", Vector2(I.x + k.y * s, I.z + k.z * s)], ["size", s], ["morph_end", q * s * 2. if k.x < int(I.levels) else 1e9], ["ground_a", Nature.layers("a")], ["ground_n", Nature.layers("n")]]: m.set_shader_parameter(t[0], t[1])
	var g := MeshInstance3D.new(); g.mesh = _grid; g.material_override = m; g.custom_aabb = AABB(Vector3(0, n[3] - s * .03, 0), Vector3(s, n[4] - n[3] + s * .03 + 1., s))
	g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if k.x < 3 else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	g.visible = false; add_child(g); live[k] = g

func _tex(b: PackedByteArray, px: int) -> ImageTexture:
	var im := Image.create_from_data(px, px, false, Image.FORMAT_RGBA8, b); im.generate_mipmaps()
	return ImageTexture.create_from_image(im)

func _exit_tree() -> void:
	if _job >= 0: WorkerThreadPool.wait_for_task_completion(_job)
