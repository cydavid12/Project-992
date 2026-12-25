extends SceneTree
## Files that do not belong together must stop the director, never let the car drive where no road is.
##   godot --headless --path Runtime/app --script <repo>/Runtime/director/tests/mixups.gd -- [place=miami] [dir=/tmp/p992_mixups]
## Makes small world folders out of cache/director/<place>.* and spoils one thing in each.
var bad := 0
var slug := "miami"
var from := ""
var tmp := "/tmp/p992_mixups"


func _init() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("place="): slug = a.substr(6)
		if a.begins_with("dir="): tmp = a.substr(4)
	from = ProjectSettings.globalize_path("res://").path_join("../../cache/director").simplify_path()
	var G = load("res://director/road_graph.gd").new()
	G.load_file(from.path_join(slug + ".p9g"))
	var md5 := String(G.meta.get("network", {}).get("md5", ""))
	if md5 == "":
		print("the graph carries no network checksum: build it with cache/worldgen/", slug, "/network.json there"); quit(1); return
	_try("matching files", _world("ok", md5), true)
	_try("world without a checksum (older pack): drives, with a warning", _world("old_pack", ""), true)
	_try("no built world shown", "", true)
	_try("world built from other roads", _world("other_world", "0123456789abcdef0123456789abcdef"), false)
	var w := _world("no_city", md5)                             # graph built before the city was: no checksum in its header
	_header(w, func(m): m.erase("network"))
	_redrive(w, "")
	_try("graph built without the city's roads", w, false)
	w = _world("other_graph", md5)
	_header(w, func(m): m.network.md5 = "f".repeat(32))
	_redrive(w, "f".repeat(32))
	_try("graph and drive from another build of the roads", w, false)
	w = _world("stale_graph", md5)
	_header(w, func(m): m["note"] = "x")
	_try("drive beside another graph file", w, false)
	w = _world("drive_roads", md5)
	_redrive(w, "a".repeat(32))
	_try("drive made on other roads than its graph", w, false)
	w = _world("no_drive", md5)
	DirAccess.remove_absolute(w.path_join("director.ambient.json"))
	_header(w, func(m): m["note"] = "y")
	_try("drive file missing, the app's own copy is for another graph", w, false)
	w = _world("broken", md5)
	var f := FileAccess.open(w.path_join("director.p9g"), FileAccess.WRITE); f.store_string("not a graph"); f.close()
	_try("graph file damaged", w, false)
	print("ALL AS EXPECTED" if bad == 0 else "%d WRONG" % bad)
	quit(1 if bad > 0 else 0)


func _world(n: String, md5: String) -> String:
	var d := tmp.path_join(n)
	DirAccess.make_dir_recursive_absolute(d)
	DirAccess.copy_absolute(from.path_join(slug + ".p9g"), d.path_join("director.p9g"))
	DirAccess.copy_absolute(from.path_join(slug + ".ambient.json"), d.path_join("director.ambient.json"))
	var w := {"schema": 1, "slug": slug, "tiles": []}
	if md5 != "": w["network_md5"] = md5
	var f := FileAccess.open(d.path_join("world.json"), FileAccess.WRITE); f.store_string(JSON.stringify(w)); f.close()
	return d


func _header(d: String, change: Callable) -> void:
	var b := FileAccess.get_file_as_bytes(d.path_join("director.p9g"))
	var n := b.decode_u32(8)
	var m: Dictionary = JSON.parse_string(b.slice(12, 12 + n).get_string_from_utf8())
	change.call(m)
	var j := JSON.stringify(m).to_utf8_buffer()
	while j.size() % 4 != 0: j.append(32)
	var h := b.slice(0, 8)
	h.resize(12)
	h.encode_u32(8, j.size())
	var f := FileAccess.open(d.path_join("director.p9g"), FileAccess.WRITE); f.store_buffer(h); f.store_buffer(j); f.store_buffer(b.slice(12 + n)); f.close()


func _redrive(d: String, net: String) -> void:
	var p := d.path_join("director.ambient.json")
	var j: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(p))
	j.drives[""].graph["md5"] = FileAccess.get_md5(d.path_join("director.p9g"))
	j.drives[""].graph["network_md5"] = net
	var f := FileAccess.open(p, FileAccess.WRITE); f.store_string(JSON.stringify(j)); f.close()


func _try(what: String, dir: String, good: bool) -> void:
	var d = load("res://director/director.gd").new()
	var ok: bool = d.setup({"slug": slug, "world_dir": dir, "seed": 5, "civil_unix": 1.8e9})
	var a: Dictionary = d.ego()
	for k in 40: d.step(0.1, {"civil_unix": 1.8e9 + k * 0.1})
	var b: Dictionary = d.ego()
	var moved := Vector2(a.x, a.z).distance_to(Vector2(b.x, b.z))
	var fine: bool = ok == good and (moved > 1.0) == good and (good or d.failed != "")
	if not fine: bad += 1
	print("ok    " if fine else "WRONG ", what, ": ", "drives, %.0f m in 4 s" % moved if ok else "refused: " + d.failed)
	d.free()
