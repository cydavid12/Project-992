extends SceneTree
## First half of through.py: the real triangles of the packed city (finest tiles, facades, street furniture) that come within `near` metres of any lane of the drive and its surroundings, one file.
##   godot --headless --path Runtime/app -s <repo>/Runtime/director/tests/through.gd -- cells=<file: tile x, tile z, cell x, cell z .. as int32> out=<folder> worlds=<repo>/cache/worlds
## out/tile_NNNN: for every mesh: name length, name, number of points, points (float32 x y z, world metres).
const TILE := 256.0
const CELL := 8.0

func _init() -> void:
	var A := {}
	for a in OS.get_cmdline_user_args(): if "=" in a: A[a.get_slice("=", 0)] = a.get_slice("=", 1)
	DirAccess.make_dir_recursive_absolute(OS.get_user_data_dir())
	if not DirAccess.dir_exists_absolute(OS.get_user_data_dir().path_join("worlds")): DirAccess.open("user://").create_link(A.worlds, "worlds")
	_only = A.get("only", "")                                 # only=ground: just that (wheels_on_road.py)
	if _only != "": SKIP = []
	var raw := FileAccess.get_file_as_bytes(A.cells).to_int32_array()
	var tiles := {}
	for i in range(0, raw.size(), 2):
		var c := Vector2i(raw[i], raw[i + 1])
		var t := Vector2i(floori(c.x * CELL / TILE), floori(c.y * CELL / TILE))
		if not tiles.has(t): tiles[t] = {}
		tiles[t][c] = true
		_all[c] = true
	var n := 0
	var no := 0
	for t: Vector2i in tiles:
		while DirAccess.get_files_at(A.out).size() > 2: OS.delay_msec(100)      # the reader is slower: not the whole city on the disk
		_cells = tiles[t]
		var f := FileAccess.open(A.out.path_join("part"), FileAccess.WRITE)
		for q: Vector2i in [Vector2i.ZERO]:
			var p := "user://worlds/miami/tile_%d_%d_lod0.scn" % [t.x, t.y]
			if not ResourceLoader.exists(p): p = "user://worlds/miami/tile_%d_%d_lod1.scn" % [t.x, t.y]
			if not ResourceLoader.exists(p): print("no tile ", t); continue
			var s := load(p) as PackedScene
			var node: Node3D = s.instantiate()
			var o := Vector3(t.x * TILE, 0.0, t.y * TILE)
			n += _walk(node, Transform3D(Basis(), o), f)
			node.free()
		f.close()
		DirAccess.rename_absolute(A.out.path_join("part"), A.out.path_join("tile_%04d" % no))
		no += 1
	FileAccess.open(A.out.path_join("tile_done"), FileAccess.WRITE).store_8(0)
	print("P992 through: %d meshes of %d tiles" % [n, tiles.size()])
	quit()

var _cells := {}
var _all := {}
var SKIP := ["ground", "verge", "water", "sea"]      # what one drives on
var _only := ""
func _walk(x: Node, at: Transform3D, f: FileAccess) -> int:
	var n := 0
	var here := at * (x as Node3D).transform if x is Node3D else at
	if x is MeshInstance3D and x.mesh and x.visible and (_only == "" or String(x.name).begins_with(_only) or String(x.name).begins_with("bridge")) and not SKIP.any(func(q: String) -> bool: return String(x.name).begins_with(q)): _put(f, x.name, here * x.mesh.get_faces()); n += 1
	elif _only == "" and x is MultiMeshInstance3D and x.multimesh and x.multimesh.mesh and x.visible and not String(x.name).ends_with("_s"):
		var b: PackedFloat32Array = x.multimesh.buffer
		var m: MultiMesh = x.multimesh
		var step := 12 + (4 if m.use_colors else 0) + (4 if m.use_custom_data else 0)
		var faces := m.mesh.get_faces()
		for i in m.instance_count:
			var k := i * step
			if k + 12 > b.size(): break
			var w := here * Vector3(b[k + 3], b[k + 7], b[k + 11])
			if not _all.has(Vector2i(floori(w.x / CELL), floori(w.z / CELL))): continue
			_put(f, x.name, here * (Transform3D(Vector3(b[k], b[k + 4], b[k + 8]), Vector3(b[k + 1], b[k + 5], b[k + 9]), Vector3(b[k + 2], b[k + 6], b[k + 10]), Vector3(b[k + 3], b[k + 7], b[k + 11])) * faces)); n += 1
	for c in x.get_children(): n += _walk(c, here, f)
	return n

func _put(f: FileAccess, name: String, p: PackedVector3Array) -> void:
	if p.is_empty(): return
	var u := name.to_utf8_buffer()
	f.store_32(u.size()); f.store_buffer(u); f.store_32(p.size()); f.store_buffer(p.to_byte_array())
