class_name WorldSource extends RefCounted
## Tiles of a built world on disk: <root>/<slug>/world.json and binary scenes (see API.md).
var info := {}
var dir := ""
var tile_size := 256.0
var _tiles := {}
var _bad := {}
var _scenery := {}      # far tiles without ground: drawn, never driven on
const SafePath := preload("res://core/safe_path.gd")

static func roots() -> Array[String]:
	return ["user://worlds", "res://world"]

## Places with a built world, in clock order.
static func installed(extra := "") -> Array:
	return Places.ORDER.filter(func(s: String) -> bool:
		return (roots() + ([extra] if extra != "" else [])).any(func(r: String) -> bool: return FileAccess.file_exists(r.path_join(s).path_join("world.json"))))

static func find(slug: String, extra := "") -> WorldSource:
	for r: String in ([extra] if extra != "" else []) + roots():
		if FileAccess.file_exists(r.path_join(slug).path_join("world.json")):
			var w := WorldSource.new()
			if w._open(r.path_join(slug)): return w
	return null

func _open(d: String) -> bool:
	var j: Variant = JSON.parse_string(FileAccess.get_file_as_string(d.path_join("world.json")))
	if not j is Dictionary or int(j.get("schema", 0)) != 1: push_error("bad world.json in " + d); return false
	info = j; dir = d; tile_size = float(j.tile_size)
	for t: Dictionary in j.tiles:
		var fine: bool = t.get("lods") is Array
		if fine:
			for l: Variant in t.lods: fine = fine and l is Dictionary and SafePath.inside(dir, str(l.get("file", ""))) != ""
		if not fine: push_error("bad world.json in " + d); _tiles.clear(); _scenery.clear(); return false
		_tiles[Vector2i(int(t.x), int(t.y))] = t.lods
		if t.get("scenery", false): _scenery[Vector2i(int(t.x), int(t.y))] = true
	return not _tiles.is_empty()

func wanted(x: float, z: float, r: float) -> Array[Vector2i]:
	var out: Array[Vector2i] = []
	for j in range(floori((z - r) / tile_size), floori((z + r) / tile_size) + 1):
		for i in range(floori((x - r) / tile_size), floori((x + r) / tile_size) + 1):
			if _tiles.has(Vector2i(i, j)) and not _bad.has(Vector2i(i, j)): out.append(Vector2i(i, j))
	return out

## Tiles to the nearest gap in the built world, 0 when there is no ground here.
func depth(x: float, z: float) -> int:
	var t := Vector2i(floori(x / tile_size), floori(z / tile_size))
	for r in 6:
		for j in range(-r, r + 1):
			for i in range(-r, r + 1):
				if not _tiles.has(t + Vector2i(i, j)) or _scenery.has(t + Vector2i(i, j)): return r
	return 6

func middle() -> Vector2:
	var best := Vector2.ZERO; var deep := -1
	for t: Vector2i in _tiles:
		var c := (Vector2(t) + Vector2(0.5, 0.5)) * tile_size; var d := depth(c.x, c.y)
		if d > deep: deep = d; best = c
	return best

func lods(t: Vector2i) -> Array: return _tiles.get(t, [])
func _path(t: Vector2i, lod: int) -> String: return SafePath.inside(dir, _tiles[t][lod].file)

func begin(t: Vector2i, lod: int) -> bool:
	var p := _path(t, lod)
	if p == "": _bad[t] = true; return false
	return ResourceLoader.load_threaded_request(p, "PackedScene", false, ResourceLoader.CACHE_MODE_REUSE) == OK      # the streamer asks again later

func poll(t: Vector2i, lod: int) -> int:
	var p := _path(t, lod)
	if p == "": _bad[t] = true; return -1
	match ResourceLoader.load_threaded_get_status(p):
		ResourceLoader.THREAD_LOAD_IN_PROGRESS: return 0
		ResourceLoader.THREAD_LOAD_LOADED: return 1
		ResourceLoader.THREAD_LOAD_FAILED: ResourceLoader.load_threaded_get(p)      # hands the failed request back; without it a second try only repeats the first answer
	return -1

## The world is changed while this tile still loads: the engine keeps a loaded scene for ever until somebody takes it.
func forget(t: Vector2i, lod: int) -> void:
	var p := _path(t, lod)
	if p != "" and ResourceLoader.load_threaded_get_status(p) != ResourceLoader.THREAD_LOAD_INVALID_RESOURCE: ResourceLoader.load_threaded_get(p)

func take(t: Vector2i, lod: int) -> Node3D:
	var p := _path(t, lod)
	if p == "": return null
	var s := ResourceLoader.load_threaded_get(p) as PackedScene
	return s.instantiate() as Node3D if s else null
