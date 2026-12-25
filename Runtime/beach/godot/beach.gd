extends Node3D
## The sea side of Ocean Drive: coral wall, walks, showers, courts, dune grass, lifeguard towers, umbrellas. Built by Runtime/beach/bake.py, one file, one material.
##   setup(world_dir) -> bool        false when this world has no measured ground (<world>/nature/x_y.h, 129 x 129 heights in 2 m steps); the file is read on a worker thread
##   follow(origin, tiles, now, at_once)   every frame; tiles: the streamer's loaded ones; now: {hour, rain, wind}; at_once: a start or jump
## A chunk of 160 m shows only while its ground tile is loaded. Switch off: --no-beach.
const FILE := "res://beach/beach.bin"
const NEAR := 300.0; const FAR := 1300.0; const TILE := 256.0
var head := {}                        # what the file holds: meshes, towers
var shown := 0
var _raw := PackedByteArray(); var _high := {}; var _dir := ""; var _job := -1; var _ready_rows: Array = []; var _nodes: Array = []; var _images: Array[Image] = []; var _mat: ShaderMaterial; var _open := {}; var _flag := -1

func setup(dir: String) -> bool:
	if not FileAccess.file_exists(FILE) or not DirAccess.dir_exists_absolute(dir.path_join("nature")): return false
	_dir = dir.path_join("nature"); _mat = ShaderMaterial.new(); _mat.shader = load("res://beach/beach.gdshader")
	_job = WorkerThreadPool.add_task(_read, false, "beach"); return true

func _read() -> void:                 # worker thread: no nodes, no graphics
	var f := FileAccess.open(FILE, FileAccess.READ)
	if f == null or f.get_buffer(4).get_string_from_ascii() != "BCH1": push_warning("beach: not a beach file"); return
	head = JSON.parse_string(f.get_buffer(f.get_32()).get_string_from_utf8()); _raw = f.get_buffer(f.get_length() - f.get_position()).decompress(int(head.bytes), FileAccess.COMPRESSION_DEFLATE)
	var n := int(head.texture.size); var o := int(head.texture.at)
	for i in int(head.texture.layers): var im := Image.create_from_data(n, n, false, Image.FORMAT_RGBA8, _raw.slice(o + i * n * n * 4, o + (i + 1) * n * n * 4)); im.generate_mipmaps(); _images.append(im)
	for m: Dictionary in head.meshes: var a := _arrays(m); if not a.is_empty(): _ready_rows.append([m, a])
	_raw = PackedByteArray()

## Height of the real ground, or NAN where this world has none.
func ground(x: float, z: float) -> float:
	var k := Vector2i(floori(x / TILE), floori(z / TILE))
	if not _high.has(k): var b := FileAccess.get_file_as_bytes(_dir.path_join("%d_%d.h" % [k.x, k.y])); _high[k] = b.to_float32_array() if b.size() == 129 * 129 * 4 else PackedFloat32Array()
	var h: PackedFloat32Array = _high[k]
	if h.is_empty(): return NAN
	var u := (x - k.x * TILE) / 2.0; var v := (z - k.y * TILE) / 2.0; var i := mini(int(u), 127); var j := mini(int(v), 127); u -= i; v -= j; var q := j * 129 + i
	return lerpf(lerpf(h[q], h[q + 1], u), lerpf(h[q + 129], h[q + 130], u), v)

func _arrays(m: Dictionary) -> Array:
	var nv := int(m.vertices); var at := [int(m.at)]; var take := func(bytes: int) -> PackedByteArray: at[0] += bytes; return _raw.slice(at[0] - bytes, at[0])      # a list: a lambda keeps its own copy of a number
	var p: PackedVector3Array = (take.call(nv * 12) as PackedByteArray).to_vector3_array(); var n: PackedVector3Array = (take.call(nv * 12) as PackedByteArray).to_vector3_array(); var uv: PackedVector2Array = (take.call(nv * 8) as PackedByteArray).to_vector2_array(); var c: PackedColorArray = (take.call(nv * 16) as PackedByteArray).to_color_array()
	var who: PackedInt32Array = (take.call(nv * 4) as PackedByteArray).to_int32_array(); var tri: PackedInt32Array = (take.call(int(m.triangles) * 12) as PackedByteArray).to_int32_array(); var foot: PackedVector2Array = (take.call(int(m.anchors) * 8) as PackedByteArray).to_vector2_array()
	var h := PackedFloat32Array(); h.resize(foot.size()); var found := false
	for i in foot.size():
		var y := ground(foot[i].x, foot[i].y); h[i] = -60.0 if is_nan(y) else y                 # no ground there: out of sight, below the sea floor
		found = found or not is_nan(y)
	if not found: return []
	for i in nv: p[i].y += h[who[i]]
	var a := []; a.resize(Mesh.ARRAY_MAX); a[Mesh.ARRAY_VERTEX] = p; a[Mesh.ARRAY_NORMAL] = n; a[Mesh.ARRAY_TEX_UV] = uv; a[Mesh.ARRAY_COLOR] = c; a[Mesh.ARRAY_INDEX] = tri; return a

func follow(origin: PackedFloat64Array, tiles: Dictionary, now: Dictionary, at_once := false) -> void:
	position = Vector3(-origin[0], -origin[1], -origin[2])
	if _job >= 0:
		if not at_once and not WorkerThreadPool.is_task_completed(_job): return
		WorkerThreadPool.wait_for_task_completion(_job); _job = -1
		if not _images.is_empty(): var tex := Texture2DArray.new(); tex.create_from_images(_images); _mat.set_shader_parameter("t", tex); _images.clear()
	while not _ready_rows.is_empty():
		_add(_ready_rows.pop_back())
		if not at_once: break                # one a frame
	var cam := get_viewport().get_camera_3d() if is_inside_tree() else null
	var rain := float(now.get("rain", 0.0)); var wind := float(now.get("wind", 0.0)); var hour := float(now.get("hour", 12.0)); var out := hour >= 8.5 and hour < 17.8 and rain < 0.05 and wind < 13.0
	var flag := 2 if wind > 11.0 or rain > 0.4 else 1 if wind > 6.5 else 0
	if flag != _flag: _flag = flag; _mat.set_shader_parameter("flag_c", [Vector3(0.05, 0.33, 0.09), Vector3(0.78, 0.50, 0.03), Vector3(0.58, 0.03, 0.02)][flag])
	shown = 0
	for q: Dictionary in _nodes:                                  # umbrellas go out and in, a whole chunk at a time, while nobody looks: hidden, or behind the camera and far
		if q.layer != "day" or _open.get(q.chunk, not out) == out: continue
		var at: Vector3 = position + q.mid
		if at_once or cam == null or not _open.has(q.chunk) or not tiles.has(q.tile) or at.distance_to(cam.global_position) > 160.0 and -cam.global_basis.z.dot(at - cam.global_position) < 0.0: _open[q.chunk] = out
	for q: Dictionary in _nodes:
		var n: MeshInstance3D = q.node; var on: bool = tiles.has(q.tile)
		if q.layer == "day" or q.layer == "late": on = on and bool(_open.get(q.chunk, out)) == (q.layer == "day")
		n.visible = on; shown += int(on)

func _add(row: Array) -> void:
	var m: Dictionary = row[0]; var mesh := ArrayMesh.new(); mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, row[1]); mesh.surface_set_material(0, _mat)
	var n := MeshInstance3D.new(); n.mesh = mesh; n.name = "%s_%d_%d" % [m.layer, m.chunk, m.level]; n.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if m.layer == "solid" and int(m.level) == 0 else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if m.layer == "solid":
		if int(m.level) == 0: n.visibility_range_end = NEAR; n.visibility_range_end_margin = 8.0
		else: n.visibility_range_begin = NEAR; n.visibility_range_begin_margin = 8.0; n.visibility_range_end = FAR
	else: n.visibility_range_end = 700.0 if m.layer == "grass" else 900.0
	var mid := mesh.get_aabb().get_center(); add_child(n)
	_nodes.append({"node": n, "layer": m.layer, "tile": Vector2i(floori(mid.x / TILE), floori(mid.z / TILE)), "mid": mid, "chunk": int(m.chunk)})

func _exit_tree() -> void:
	if _job >= 0: WorkerThreadPool.wait_for_task_completion(_job); _job = -1

## For the tests, after follow(..., true): empty when all is well.
func prove() -> String:
	if head.is_empty() or _nodes.size() < 20: return "meshes %d" % _nodes.size()
	var tri := 0; var kinds := {}
	for q: Dictionary in _nodes: tri += (q.node as MeshInstance3D).mesh.surface_get_array_index_len(0) / 3; kinds[q.layer] = true
	if tri > 110000: return "triangles %d" % tri
	if kinds.size() != 4: return "layers %s" % [kinds]
	if (head.towers as Array).size() < 7: return "towers"
	return ""
