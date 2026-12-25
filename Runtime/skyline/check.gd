extends SceneTree
## godot --headless --path Runtime/skyline -s res://check.gd
func _init() -> void:
	var s: Node3D = (load("res://skyline.gd") as GDScript).new()
	root.add_child(s)
	var why: String = "setup" if not s.setup(null) else str(s.prove())
	print("skyline %s" % ("ok " + str(s.buildings.size()) + " tris " + str(s.tris) if why == "" else "FAIL " + why))
	quit(0 if why == "" else 1)
