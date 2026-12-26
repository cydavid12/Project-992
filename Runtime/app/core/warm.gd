extends Node
## Makes every program of the graphics chip that this place can need ready before it is seen. A material whose program is not there yet stops the picture until it is built
## (pipeline_hash_map_rd.h, get_pipeline with wait); the shaders of a mural, a bridge, rain drops or a show came only when the car was already in front of them.
## Files are read by threads; each shader then gets an unseen triangle, which makes the engine build its programs in the background. Three a frame in the first seconds, while
## the still picture stands before everything; what is left later, one a second. Off: P992_NO_WARM=1.
const BURST_S := 6.0
const DIRS := ["res://shaders", "res://cast/shaders", "res://venue/shaders", "res://vehicle/shaders", "res://nature/shaders", "res://streets", "res://light", "res://skyline"]
var main: Node3D
var kept: Array[Shader] = []           # for good: a shader nobody holds is forgotten with its programs
var _files: Array[String] = []; var _asked: Array[String] = []; var _nodes: Array[MeshInstance3D] = []; var _mesh: ArrayMesh
var _began := 0; var _next := 0; var _place := ""

func _init() -> void: name = "Warm"; process_priority = 90
func _ready() -> void: if OS.has_environment("P992_NO_WARM"): set_process(false)

static func shaders(world: String) -> Array[String]:
	var out: Array[String] = []
	for d: String in DIRS + ([world.path_join("shared"), world.path_join("facades")] if world != "" else []):
		if not DirAccess.dir_exists_absolute(d) and not d.begins_with("res://"): continue
		for f in ResourceLoader.list_directory(d): if f.ends_with(".gdshader") or f.ends_with("_shader.res") or d.ends_with("facades") and f.begins_with("s_") and f.ends_with(".res"): out.append(d.path_join(f))
	return out

func _process(_d: float) -> void:
	var now := Time.get_ticks_msec()
	if main.slug != _place:                    # start, or another place
		_place = main.slug; _began = now; var src: Object = main.tiles.source; _files = shaders(src.dir if src is WorldSource else ""); var have := {}
		for s in kept: have[s.resource_path] = true
		for s: Shader in main.tiles._shaders: have[s.resource_path] = true
		_files = _files.filter(func(f: String) -> bool: return not have.has(f))
	while _nodes.size() > 24: _nodes.pop_front().queue_free()
	if _files.is_empty() and _asked.is_empty():
		if not _nodes.is_empty(): _nodes.pop_front().queue_free()
		return
	while not _files.is_empty() and _asked.size() < 6:
		var f: String = _files.pop_back()
		if ResourceLoader.has_cached(f): var s := load(f) as Shader; if s: kept.append(s); _show(s)      # in memory already; asking a thread for it would also leave the engine's ticket behind
		elif ResourceLoader.load_threaded_request(f) == OK: _asked.append(f)
	var burst := now - _began < BURST_S * 1000.0
	if not burst and now < _next: return
	_next = now + 1000
	for i in 3 if burst else 1:
		for f in _asked:
			var st := ResourceLoader.load_threaded_get_status(f)
			if st == ResourceLoader.THREAD_LOAD_IN_PROGRESS: continue
			_asked.erase(f)
			var s := ResourceLoader.load_threaded_get(f) as Shader
			if s: kept.append(s); _show(s)
			break

## Unseen, but a part of the scene: that is enough for the engine to build what drawing it would need.
func _show(s: Shader) -> void:
	if s.get_mode() != Shader.MODE_SPATIAL: return
	if _mesh == null: _mesh = triangle()
	var n := MeshInstance3D.new(); n.mesh = _mesh; var m := ShaderMaterial.new(); m.shader = s; n.material_override = m; n.visible = false; add_child(n); _nodes.append(n)

## With everything a mesh of ours may carry.
static func triangle() -> ArrayMesh:
	var a := []; a.resize(Mesh.ARRAY_MAX); a[Mesh.ARRAY_VERTEX] = PackedVector3Array([Vector3.ZERO, Vector3.RIGHT, Vector3.UP]); a[Mesh.ARRAY_NORMAL] = PackedVector3Array([Vector3.BACK, Vector3.BACK, Vector3.BACK]); a[Mesh.ARRAY_TANGENT] = PackedFloat32Array([1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1])
	a[Mesh.ARRAY_COLOR] = PackedColorArray([Color.WHITE, Color.WHITE, Color.WHITE]); a[Mesh.ARRAY_TEX_UV] = PackedVector2Array([Vector2.ZERO, Vector2.RIGHT, Vector2.DOWN]); a[Mesh.ARRAY_TEX_UV2] = a[Mesh.ARRAY_TEX_UV]; a[Mesh.ARRAY_CUSTOM0] = PackedFloat32Array([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
	a[Mesh.ARRAY_INDEX] = PackedInt32Array([0, 1, 2]); var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT); return m

## The engine keeps what was asked for until somebody takes it, also at the very end.
func _exit_tree() -> void:
	for f in _asked: ResourceLoader.load_threaded_get(f)
	_asked.clear(); kept.clear()
