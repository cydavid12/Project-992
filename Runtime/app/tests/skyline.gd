extends SceneTree
## The far towers as a part of the app: godot --headless --path . -s tests/skyline.gd   (also with --main-pack <the exported .pck>)
func _init() -> void:
	var s: Node3D = (load("res://skyline/skyline.gd") as GDScript).new(); root.add_child(s)
	var why: String = "setup" if not s.setup(null) else str(s.prove()); if why == "" and s._dir() != "res://skyline": why = "read from " + s._dir()
	print("P992 skyline: ", "ok, %d towers" % s.buildings.size() if why == "" else "FAIL " + why); s.free(); quit(0 if why == "" else 1)
