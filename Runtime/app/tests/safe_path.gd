extends SceneTree
## Logic tests for SafePath and WorldSource path safety.
var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)

func _init() -> void:
	var SP := preload("res://core/safe_path.gd")
	# inside(): safe relative paths
	ok(SP.inside("user://worlds", "miami/world.json").begins_with("user://worlds/miami/world.json"), "plain relative path ok")
	ok(SP.inside("user://worlds", "sub/dir/file.scn").begins_with("user://worlds/sub/dir/file.scn"), "subdirectory path ok")
	# rejections
	ok(SP.inside("user://worlds", "../etc/passwd") == "", "parent traversal rejected")
	ok(SP.inside("user://worlds", "/etc/passwd") == "", "absolute path rejected")
	ok(SP.inside("user://worlds", "res://world/world.json") == "", "res:// rejected")
	ok(SP.inside("user://worlds", "user://worlds/x") == "", "user:// rejected")
	ok(SP.inside("user://worlds", "tile\\x.scn") == "", "backslash rejected")
	ok(SP.inside("user://worlds", "~file") == "", "tilde rejected")
	ok(SP.inside("user://worlds", "") == "", "empty rejected")
	var long := ""
	for i in 201: long += "a"
	ok(SP.inside("user://worlds", long) == "", "over 200 chars rejected")
	ok(SP.inside("user://worlds", "C:x.scn") == "", "drive letter rejected")
	ok(SP.inside("user://worlds", "a\tb") == "", "tab rejected")
	ok(SP.inside("user://worlds", "a\nb") == "", "newline rejected")
	ok(SP.inside("user://worlds", "a\rb") == "", "carriage return rejected")
	ok(SP.inside("user://worlds", "miami/../world.json") == "", "dotdot segment rejected")

	# WorldSource with temporary folders under user://
	var base := "user://safe_path_test"
	var good := base.path_join("good")
	var broken := base.path_join("broken")
	var traversal := base.path_join("traversal")
	DirAccess.make_dir_recursive_absolute(good)
	DirAccess.make_dir_recursive_absolute(broken)
	DirAccess.make_dir_recursive_absolute(traversal)

	var j := FileAccess.open(good.path_join("world.json"), FileAccess.WRITE)
	j.store_string(JSON.stringify({"schema": 1, "slug": "good", "tile_size": 256, "tiles": [
		{"x": 0, "y": 0, "lods": [{"file": "tile.scn", "max_distance": 100.0, "bytes": 10000}]}
	]}))
	j.close()

	j = FileAccess.open(broken.path_join("world.json"), FileAccess.WRITE)
	j.store_string("{ not valid json")
	j.close()

	j = FileAccess.open(traversal.path_join("world.json"), FileAccess.WRITE)
	j.store_string(JSON.stringify({"schema": 1, "slug": "traversal", "tile_size": 256, "tiles": [
		{"x": 0, "y": 0, "lods": [{"file": "../../etc/passwd", "max_distance": 100.0, "bytes": 10000}]}
	]}))
	j.close()

	var WS := preload("res://core/world_source.gd")
	var wg := WS.find("good", base); ok(wg != null, "good world loads")
	var wb := WS.find("broken", base); ok(wb == null, "broken json refused")
	var wt := WS.find("traversal", base); ok(wt == null, "traversal path refused")

	print("safe_path tests: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)
