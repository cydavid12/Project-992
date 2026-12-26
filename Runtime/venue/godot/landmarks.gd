extends Node3D
## Landmarks a place track has set down: <world>/<slug>/landmarks.json {"landmarks": [{"kind", "x", "y", "z", "yaw", "scale"}]} (positions as in tiles).
## Kinds, sizes and places: assets/landmarks/catalogue.json. The place removes the ordinary house that stood there.
const DIR := "res://venue/assets/landmarks/"
var main: Node3D
var venue: Node3D
var items: Array = []
## The far skyline (Runtime/skyline) draws its own rough shape of these buildings until their tile is there: only one of the two may show.
static func shown(loaded: Dictionary, x: float, z: float, tile: float, has_skyline: bool, sky: Node = null) -> bool:
	if sky != null and sky.has_method("gives_way"): return sky.gives_way(Vector2i(floori(x / tile), floori(z / tile)))      # a tile at its far level leaves these houses to the skyline
	return not has_skyline or loaded.has(Vector2i(floori(x / tile), floori(z / tile)))
var _src: Object = null
func frame(e: Dictionary, _w: Dictionary, _d: float) -> void:
	if main.tiles.source != _src:
		_src = main.tiles.source
		for q: Dictionary in items: if q.get("node") != null: q.node.queue_free()
		items = []; var p: String = _src.dir.path_join("landmarks.json") if _src is WorldSource else ""
		if p != "" and FileAccess.file_exists(p): items = JSON.parse_string(FileAccess.get_file_as_string(p)).landmarks.filter(func(q: Dictionary) -> bool: return ResourceLoader.exists(DIR + q.kind + ".scn"))
	for q: Dictionary in items:
		var far := Vector2(q.x - e.x, q.z - e.z).length() > 6000.0; var f: String = DIR + q.kind + ".scn"
		if q.get("node") == null and not far:
			if not q.has("asked"): q.asked = true; Loads.ask(f)
			elif Loads.here(f) or ResourceLoader.has_cached(f): q.node = (Loads.take(f) as PackedScene).instantiate(); add_child(q.node); for i: Node in q.node.get_children(): (i as MeshInstance3D).set_instance_shader_parameter("house", fposmod(q.x * 0.013, 5.0))
		if q.get("node") != null: q.node.transform = main.pose({"x": q.x, "y": q.y, "z": q.z, "yaw": q.get("yaw", 0.0)}).scaled_local(Vector3.ONE * float(q.get("scale", 1.0))); q.node.visible = shown(main.tiles.loaded, q.x, q.z, main.tiles.tile_size, main.get("skyline") != null, main.get("skyline"))
